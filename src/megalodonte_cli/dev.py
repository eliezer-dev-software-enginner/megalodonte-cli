"""Incremental shadow compilation and explicit JVM live-reload supervision."""
from __future__ import annotations

import argparse
import hashlib
from importlib.resources import files
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile

from .world import CompilationWorld
from .console import live, status_level


def fingerprint(paths: list[Path]) -> dict[str, str]:
    """Content hashes avoid recompiling on timestamp-only editor saves."""
    result = {}
    for root in paths:
        candidates = sorted(root.rglob('*')) if root.is_dir() else [root]
        for path in candidates:
            if path.is_file():
                result[str(path)] = hashlib.sha256(path.read_bytes()).hexdigest()
    return result


class SourceWatcher:
    """Cache content hashes between polls; an editor timestamp alone is not a change."""
    def __init__(self):
        self.cache = {}

    def scan(self, paths: list[Path]) -> dict[str, str]:
        result = {}
        fresh = {}
        for root in paths:
            candidates = sorted(root.rglob('*')) if root.is_dir() else [root]
            for path in candidates:
                if root.name == 'buildSrc' and set(path.relative_to(root).parts) & {'build', '.gradle'}:
                    continue
                try:
                    if not path.is_file():
                        continue
                    stat = path.stat()
                    stamp = (stat.st_mtime_ns, stat.st_ctime_ns, stat.st_size, stat.st_ino)
                    cached = self.cache.get(str(path))
                    digest = cached[1] if cached and cached[0] == stamp else hashlib.sha256(path.read_bytes()).hexdigest()
                except FileNotFoundError:
                    continue  # common during editor atomic-save rename
                fresh[str(path)] = (stamp, digest)
                result[str(path)] = digest
        self.cache = fresh
        return result


def snapshot(outputs: list[str], target: Path) -> None:
    """Freeze successful classes/resources; conflicting resource roots are rejected."""
    target.mkdir(parents=True)
    for directory in outputs:
        source = Path(directory)
        if not source.exists():
            continue
        for path in source.rglob('*'):
            if not path.is_file():
                continue
            destination = target / path.relative_to(source)
            if destination.exists():
                raise ValueError(f'Duplicate runtime output: {destination.relative_to(target)}')
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, destination)


def dependencies(description: dict) -> list[Path]:
    output = {Path(path).resolve() for path in description['outputs']}
    return [Path(path).resolve() for path in description['classpath'] if Path(path).resolve() not in output]


def agent_jar(description: dict) -> Path:
    for path in dependencies(description):
        if path.suffix != '.jar':
            continue
        with zipfile.ZipFile(path) as jar:
            if 'META-INF/MANIFEST.MF' not in jar.namelist():
                continue
            manifest = jar.read('META-INF/MANIFEST.MF').decode('utf-8')
            if 'Premain-Class: megalodonte.application.reload.ReloadAgent' in manifest:
                return path
    raise ValueError('Update/publish megalodonte-base-desktop locally: its JAR must contain ReloadAgent')


def launch_command(description: dict, session: Path) -> list[str]:
    jars = dependencies(description)
    # JavaFX native modules must be on the module path; application/framework code
    # uses the system class loader so JVM Instrumentation can redefine it in place.
    fx = [path for path in jars if path.name.startswith('javafx-') and path.suffix == '.jar'
          and any(part in path.name for part in ('-linux', '-win', '-mac'))]
    cp = [session / 'active', *(path for path in jars if path not in fx)]
    options = list(description['jvmArgs'])
    if any(arg == '--module-path' or arg.startswith('--module-path=') or arg == '-p' for arg in options):
        raise ValueError('Custom module paths are not supported by megalodonte dev')
    if fx:
        options += ['--module-path', os.pathsep.join(map(str, fx)), '--add-modules', 'ALL-MODULE-PATH']
    return [description['java'], *options, f'-javaagent:{agent_jar(description)}={session}',
            '-cp', os.pathsep.join(map(str, cp)), description['main'], *description['args']]


def runtime_signature(description: dict) -> tuple:
    """Detect changed JAR contents as well as dependency paths and launch settings."""
    return (json.dumps({key: value for key, value in description.items()
                        if key not in {'outputs', 'watch'}}, sort_keys=True), fingerprint(dependencies(description)))


def restart_policy(native_host: bool, configured: bool | None) -> bool:
    """Regular sessions adopt incompatible generations; persistent hosts never restart by default."""
    return not native_host if configured is None else configured


class DevelopmentSession:
    def __init__(self, project: Path, session: Path, offline: bool, restart: bool):
        self.project, self.session = project.resolve(), session
        self.offline, self.restart = offline, restart
        self.process = None
        self.description = None
        self.signature = None
        self.generation = 0
        self.last_good = None
        self.watcher = SourceWatcher()
        self.world = CompilationWorld(self.project, self.session)
        self.pending_world_request = None
        self.watch = [self.project / 'src', self.project / 'build.gradle.kts', self.project / 'build.gradle',
                      self.project / 'settings.gradle.kts', self.project / 'settings.gradle',
                      self.project / 'gradle.properties', self.project / 'gradle', self.project / 'buildSrc',
                      self.project / '.env', self.project / '.env.local', self.project / '.env.development',
                      self.project / '.env.production', self.project / '.env.test']

    def prepare(self) -> dict | None:
        request = self.world.update()
        self.pending_world_request = request
        delta = request['delta']
        changed = len(delta['added']) + len(delta['changed']) + len(delta['deleted'])
        live(f"Virtual world {request['type'].lower()}: {changed} changed inputs.")
        if request['requiresRestart'] and self.process is not None:
            self.world.response(request, 'RESTART_REQUIRED', detail='Environment file changed')
            live('Environment changed; restart is required. Secret contents were not copied.', 'warning')
            return None
        wrapper = self.project / ('gradlew.bat' if os.name == 'nt' else 'gradlew')
        if not wrapper.is_file():
            raise ValueError(f'Gradle wrapper not found in {self.project}')
        init = files('megalodonte_cli').joinpath('assets/live-reload.init.gradle')
        command = ([str(wrapper)] if os.name == 'nt' else ['bash', str(wrapper)])
        # Keep Gradle's per-build caches: overriding project-cache-dir can share
        # execution history between root tasks in nested composite builds.
        command += ['--console=plain',
                    f'-Dmegalodonte.live.project={self.project}',
                    f'-Dmegalodonte.live.session={self.session}', '--init-script', str(init),
                    'megalodonteLivePrepare']
        if self.offline:
            command.append('--offline')
        live('Compiling shadow world (Gradle incremental build)...')
        result = subprocess.run(command, cwd=self.project)
        if result.returncode:
            self.world.response(request, 'FAILED', detail='Gradle compilation failed')
            live('Build failed; running application was not changed.', 'error')
            return None
        description = json.loads((self.session / 'launch.json').read_text(encoding='utf-8'))
        return description

    def start(self, description: dict, generation: Path) -> None:
        # Validate launch support before stopping an existing process.
        command = launch_command(description, self.session)
        self.snapshot_windows()
        self.stop()
        active = self.session / 'active'
        if active.exists():
            shutil.rmtree(active)  # owned temporary mirror only, never project source/data
        shutil.copytree(generation, active)
        # Dependencies are frozen too: an unrelated Maven Local publication must
        # not silently replace code/resources beneath the running JVM.
        frozen = self.session / f'libraries-{self.generation}'
        frozen.mkdir()
        copied = []
        for index, source in enumerate(dependencies(description)):
            target = frozen / str(index) / source.name
            target.parent.mkdir()
            if source.is_dir():
                shutil.copytree(source, target)
            else:
                shutil.copy2(source, target)
            copied.append(str(target))
        launch = {**description, 'classpath': [*description['outputs'], *copied]}
        command = launch_command(launch, self.session)
        for marker in ('request', 'response'):
            (self.session / marker).unlink(missing_ok=True)
        self.process = subprocess.Popen(command, cwd=description['workingDir'],
                                        env={**os.environ, **description.get('environment', {})})
        self.description = description
        self.signature = runtime_signature(description)
        live(f'Application PID {self.process.pid}; world {self.session}', 'success')

    def snapshot_windows(self) -> bool:
        """Ask the running JavaFX child to persist window state before replacement."""
        if self.process is None or self.process.poll() is not None:
            return False
        request_id = f'snapshot:{time.time_ns()}'
        marker = self.session / 'request.tmp'
        marker.write_text(request_id, encoding='utf-8')
        marker.replace(self.session / 'request')
        deadline = time.monotonic() + 5
        while self.process.poll() is None and time.monotonic() < deadline:
            response = self.session / 'response'
            if response.exists():
                lines = response.read_text(encoding='utf-8').splitlines()
                if len(lines) >= 2 and lines[0] == request_id:
                    if lines[1] == 'SNAPSHOT':
                        live('Saved ' + ' '.join(lines[2:]) + ' for restart.', 'success')
                        return True
                    live('Window state was not saved: ' + ' '.join(lines[1:]), 'error')
                    return False
            time.sleep(.05)
        live('Window state snapshot timed out; restarting without restored placement.', 'warning')
        return False

    def stop(self) -> None:
        if self.process is not None and self.process.poll() is None:
            self.process.terminate()
            try:
                self.process.wait(timeout=8)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait()

    def reload(self, description: dict, generation: Path) -> bool:
        if self.signature != runtime_signature(description):
            status = 'RESTART_REQUIRED'
            live('Dependencies or launch configuration changed.', 'warning')
        else:
            marker = self.session / 'request.tmp'
            marker.write_text(str(self.generation), encoding='utf-8')
            marker.replace(self.session / 'request')
            started = time.monotonic()
            warned = False
            while self.process.poll() is None:
                response = self.session / 'response'
                if response.exists():
                    lines = response.read_text(encoding='utf-8').splitlines()
                    if len(lines) >= 2 and lines[0] == str(self.generation):
                        status = lines[1]
                        live(' '.join(lines[1:]), status_level(lines[1]))
                        break
                if not warned and time.monotonic() - started > 10:
                    live('Waiting for the application UI thread. Ctrl+C stops the session.', 'warning')
                    warned = True
                time.sleep(.1)
            else:
                raise RuntimeError('Application exited before acknowledging reload')
        if status == 'RESTART_REQUIRED':
            if self.restart:
                live('Structural or dependency change requires a fresh JVM. '
                     'Restarting automatically; window placement will be restored and in-memory state resets.', 'warning')
                self.start(description, generation)
                return True
            live('Old version remains active because automatic restart was disabled.', 'warning')
        if status == 'FATAL':
            raise RuntimeError('Agent could not roll back the reload; stopping this development session')
        return status == 'APPLIED'

    def build(self, expected: dict) -> bool:
        description = self.prepare()
        if description is None:
            return False
        if self.watcher.scan(self.watch) != expected:
            live('Source changed during compilation; discarding stale result.', 'warning')
            return False
        self.watch = list(dict.fromkeys([*self.watch, *(Path(path) for path in description['watch'])]))
        self.generation += 1
        generation = self.session / 'generations' / str(self.generation)
        snapshot(description['outputs'], generation)
        if self.process is None:
            self.start(description, generation)
            accepted = True
        else:
            accepted = self.reload(description, generation)
        if accepted:
            if self.pending_world_request is not None:
                self.world.response(self.pending_world_request, 'APPLIED', (Path(path) for path in description['outputs']))
            if self.last_good is not None:
                shutil.rmtree(self.last_good)
            self.last_good = generation
        else:
            if self.pending_world_request is not None:
                self.world.response(self.pending_world_request, 'REJECTED', detail='Runtime did not accept generation')
            shutil.rmtree(generation)
        return accepted

    def run(self, debounce: float) -> int:
        observed = self.watcher.scan(self.watch)
        self.build(observed)
        # Recompute after prepare discovers custom source sets.
        previous = observed
        deadline = None
        while self.process is None or self.process.poll() is None:
            time.sleep(.2)
            current = self.watcher.scan(self.watch)
            if current != previous:
                previous = current
                deadline = time.monotonic() + debounce
            if deadline is not None and time.monotonic() >= deadline:
                self.build(current)
                deadline = None
        return self.process.returncode


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description='Watch and run a Megalodonte desktop or Android project')
    parser.add_argument('--project', type=Path, default=Path.cwd())
    parser.add_argument('--offline', action='store_true')
    restart = parser.add_mutually_exclusive_group()
    restart.add_argument('--restart-on-incompatible', dest='restart_on_incompatible',
                         action='store_true', default=None,
                         help='Restart on structural/dependency changes (the default for regular dev sessions)')
    restart.add_argument('--no-restart-on-incompatible', dest='restart_on_incompatible',
                         action='store_false',
                         help='Keep the old application active when a structural/dependency change needs a restart')
    parser.add_argument('--native-host', action='store_true',
                        help='Experimental persistent-window host; requires the NativeWorker Java API')
    parser.add_argument('--android-hot', action='store_true',
                        help='Build, install, and launch Android debug APKs on a connected device')
    parser.add_argument('--device', help='ADB serial to use with --android-hot when several devices are connected')
    parser.add_argument('--worker-main', help='Java entry class implementing the experimental NativeWorker protocol')
    parser.add_argument('--debounce', type=float, default=.6, help='Quiet seconds before compiling (default .6)')
    args = parser.parse_args(argv)
    if not .1 <= args.debounce <= 30:
        parser.error('--debounce must be between .1 and 30 seconds')
    if args.native_host != bool(args.worker_main):
        parser.error('--native-host and --worker-main must be used together')
    if args.native_host and args.restart_on_incompatible is True:
        parser.error('--native-host never restarts the window host; omit --restart-on-incompatible')
    if args.android_hot and (args.native_host or args.worker_main):
        parser.error('--android-hot cannot be combined with --native-host or --worker-main')
    if args.android_hot and args.restart_on_incompatible is not None:
        parser.error('--android-hot does not use the desktop restart options')
    if args.device and not args.android_hot:
        parser.error('--device requires --android-hot')
    automatic_restart = restart_policy(args.native_host, args.restart_on_incompatible)
    try:
        if args.android_hot:
            from .android_dev import AndroidDevelopmentSession
            try:
                return AndroidDevelopmentSession(args.project, args.offline, args.device).run(args.debounce)
            except KeyboardInterrupt:
                print()
                live('Android session stopped.')
                return 0
        with tempfile.TemporaryDirectory(prefix='megalodonte-live-') as directory:
            if args.native_host:
                from .native_dev import NativeDevelopmentSession
                session = NativeDevelopmentSession(args.project, Path(directory), args.offline, args.worker_main)
            else:
                session = DevelopmentSession(args.project, Path(directory), args.offline, automatic_restart)
            try:
                return session.run(args.debounce)
            finally:
                session.stop()
    except KeyboardInterrupt:
        print()
        live('Session stopped.')
        return 0
    except (OSError, ValueError, RuntimeError, subprocess.CalledProcessError) as error:
        live(str(error), 'error', sys.stderr)
        return 1
