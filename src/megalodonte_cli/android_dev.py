"""Build, install, and launch an Android app when project inputs change."""
from __future__ import annotations

import os
from pathlib import Path
import re
import shutil
import subprocess
import time

from .console import log
from .dev import SourceWatcher


def sdk_dir(project: Path) -> Path:
    """Find the Android SDK from the environment or project-local Gradle settings."""
    configured = os.environ.get('ANDROID_HOME') or os.environ.get('ANDROID_SDK_ROOT')
    if not configured:
        properties = project / 'local.properties'
        if properties.is_file():
            for line in properties.read_text(encoding='utf-8').splitlines():
                if line.startswith('sdk.dir='):
                    configured = line.partition('=')[2].replace('\\:', ':').replace('\\ ', ' ')
                    break
    if not configured or not Path(configured).is_dir():
        raise ValueError('Android SDK not found; set ANDROID_HOME or sdk.dir in local.properties')
    return Path(configured).resolve()


def launch_component(apk: Path, sdk: Path) -> str:
    """Read the final application ID and launcher Activity from the built APK."""
    tools = sorted((sdk / 'build-tools').glob('*/aapt'), reverse=True)
    if not tools:
        raise ValueError(f'Android SDK build-tools/aapt not found in {sdk}')
    output = subprocess.run([str(tools[0]), 'dump', 'badging', str(apk)],
                            text=True, capture_output=True, check=True).stdout
    package = re.search(r"^package: name='([^']+)'", output, re.MULTILINE)
    activity = re.search(r"^launchable-activity: name='([^']+)'", output, re.MULTILINE)
    if not package or not activity:
        raise ValueError(f'Cannot identify the launcher Activity in {apk}')
    return f'{package.group(1)}/{activity.group(1)}'


def device_serial(adb: Path, requested: str | None) -> str:
    """Select an authorized device, requiring a serial when several are connected."""
    output = subprocess.run([str(adb), 'devices'], text=True, capture_output=True,
                            check=True).stdout
    devices = [parts[0] for line in output.splitlines()[1:]
               if len(parts := line.split()) >= 2 and parts[1] == 'device']
    if requested:
        if requested not in devices:
            raise ValueError(f'ADB device {requested} is not connected and authorized')
        return requested
    if not devices:
        raise ValueError('No authorized ADB device found; connect a device and accept USB debugging')
    if len(devices) > 1:
        raise ValueError('Several ADB devices found; select one with --device SERIAL')
    return devices[0]


class AndroidDevelopmentSession:
    """Rebuild and deploy the latest saved Android sources to one USB device."""

    def __init__(self, project: Path, offline: bool, requested_device: str | None):
        """Prepare paths and source tracking without contacting Gradle or ADB."""
        self.project = project.resolve()
        self.offline = offline
        self.requested_device = requested_device
        self.watcher = SourceWatcher()
        self.watch = [self.project / 'app/src', self.project / 'app/build.gradle.kts',
                      self.project / 'app/build.gradle', self.project / 'build.gradle.kts',
                      self.project / 'build.gradle', self.project / 'settings.gradle.kts',
                      self.project / 'settings.gradle', self.project / 'gradle.properties',
                      self.project / 'gradle', self.project / 'local.properties']

    def deploy(self) -> bool:
        """Build a fresh debug APK, then install and start it on the selected device."""
        wrapper = self.project / ('gradlew.bat' if os.name == 'nt' else 'gradlew')
        if not wrapper.is_file() or not (self.project / 'app').is_dir():
            raise ValueError(f'Android Gradle project not found in {self.project}')
        command = [str(wrapper)] if os.name == 'nt' else ['bash', str(wrapper)]
        command += [':app:assembleDebug', '--console=plain']
        if self.offline:
            command.append('--offline')
        log('android-hot', f'Building {self.project}...')
        if subprocess.run(command, cwd=self.project).returncode:
            log('android-hot', 'Build failed; device was not changed.', 'error')
            return False
        apk = self.project / 'app/build/outputs/apk/debug/app-debug.apk'
        if not apk.is_file():
            raise ValueError(f'Gradle completed, but APK was not found: {apk}')
        sdk = sdk_dir(self.project)
        adb = sdk / 'platform-tools/adb'
        if not adb.is_file():
            found = shutil.which('adb')
            if not found:
                raise ValueError(f'adb not found in {sdk / "platform-tools"} or PATH')
            adb = Path(found)
        serial = device_serial(adb, self.requested_device)
        component = launch_component(apk, sdk)
        log('android-hot', f'Installing {apk} on {serial}...')
        subprocess.run([str(adb), '-s', serial, 'install', '-r', str(apk)], check=True)
        log('android-hot', f'Launching {component} on {serial}...')
        subprocess.run([str(adb), '-s', serial, 'shell', 'am', 'start', '-n', component], check=True)
        log('android-hot', f'Launched {component} on {serial}.', 'success')
        return True

    def run(self, debounce: float) -> int:
        """Deploy once, then rebuild after each settled source change until interrupted."""
        previous = self.watcher.scan(self.watch)
        self.deploy()
        previous = self.watcher.scan(self.watch)
        deadline = None
        while True:
            time.sleep(.2)
            current = self.watcher.scan(self.watch)
            if current != previous:
                previous = current
                deadline = time.monotonic() + debounce
            if deadline is not None and time.monotonic() >= deadline:
                try:
                    self.deploy()
                except (OSError, ValueError, subprocess.CalledProcessError) as error:
                    log('android-hot', str(error), 'error')
                previous = self.watcher.scan(self.watch)
                deadline = None
