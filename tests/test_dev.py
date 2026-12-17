import tempfile
import unittest
import os
from pathlib import Path
from unittest.mock import patch, Mock, call
import zipfile

from megalodonte_cli import android_dev, dev


class LiveReloadTests(unittest.TestCase):
    def test_android_deploy_builds_installs_and_launches_final_apk(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'app').mkdir()
            (root / 'gradlew').touch()
            apk = root / 'app/build/outputs/apk/debug/app-debug.apk'
            apk.parent.mkdir(parents=True)
            apk.touch()
            sdk = root / 'sdk'
            (sdk / 'platform-tools').mkdir(parents=True)
            (sdk / 'platform-tools/adb').touch()
            (sdk / 'build-tools/35.0.0').mkdir(parents=True)
            (sdk / 'build-tools/35.0.0/aapt').touch()
            (root / 'local.properties').write_text(f'sdk.dir={sdk}\n')
            commands = []

            def run(command, **kwargs):
                commands.append(command)
                if command[1:3] == ['dump', 'badging']:
                    return Mock(returncode=0, stdout=("package: name='example.app'\n"
                                                    "launchable-activity: name='example.app.MainActivity'\n"))
                if command[1:] == ['devices']:
                    return Mock(returncode=0, stdout='List of devices attached\nUSB123\tdevice\n')
                return Mock(returncode=0)

            with patch.dict(os.environ, {'ANDROID_HOME': '', 'ANDROID_SDK_ROOT': ''}), \
                 patch.object(android_dev.subprocess, 'run', side_effect=run):
                self.assertTrue(android_dev.AndroidDevelopmentSession(root, False, None).deploy())
            self.assertEqual(['bash', str(root / 'gradlew'), ':app:assembleDebug', '--console=plain'], commands[0])
            self.assertEqual([str(sdk / 'platform-tools/adb'), '-s', 'USB123', 'install', '-r', str(apk)], commands[3])
            self.assertEqual([str(sdk / 'platform-tools/adb'), '-s', 'USB123', 'shell', 'am', 'start', '-n',
                              'example.app/example.app.MainActivity'], commands[4])

    def test_android_device_selection_requires_an_authorized_unambiguous_device(self):
        with patch.object(android_dev.subprocess, 'run', return_value=Mock(
                stdout='List of devices attached\nUSB1\tdevice\nUSB2\tdevice\nUSB3\tunauthorized\n')):
            with self.assertRaisesRegex(ValueError, '--device SERIAL'):
                android_dev.device_serial(Path('adb'), None)
            self.assertEqual('USB2', android_dev.device_serial(Path('adb'), 'USB2'))
            with self.assertRaisesRegex(ValueError, 'not connected and authorized'):
                android_dev.device_serial(Path('adb'), 'USB3')

    def test_regular_dev_restarts_incompatible_generations_by_default(self):
        self.assertTrue(dev.restart_policy(False, None))
        self.assertFalse(dev.restart_policy(False, False))
        self.assertFalse(dev.restart_policy(True, None))

    def test_watcher_debounces_edits_and_builds_latest_content(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            session = dev.DevelopmentSession(root, root, True, False)
            session.process = Mock()
            session.process.poll.side_effect = [None, None, None, 0]
            session.process.returncode = 0
            original, intermediate, latest = {'code': 'a'}, {'code': 'b'}, {'code': 'c'}
            with patch.object(session.watcher, 'scan', side_effect=[original, intermediate, latest, latest]), \
                 patch.object(dev.time, 'sleep'), \
                 patch.object(dev.time, 'monotonic', side_effect=[0, .2, .3, .4, 1.5]), \
                 patch.object(session, 'build') as build:
                self.assertEqual(0, session.run(.6))
                self.assertEqual([call(original), call(latest)], build.call_args_list)

    def test_content_fingerprint_and_snapshot_are_independent_of_source_mutations(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            output = root / 'output'
            output.mkdir()
            file = output / 'App.class'
            file.write_bytes(b'first')
            before = dev.fingerprint([output])
            dev.snapshot([str(output)], root / 'world')
            file.write_bytes(b'later')
            self.assertNotEqual(before, dev.fingerprint([output]))
            self.assertEqual(b'first', (root / 'world/App.class').read_bytes())

    def test_duplicate_output_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name in ('java', 'resources'):
                (root / name).mkdir()
                (root / name / 'same').write_text(name)
            with self.assertRaisesRegex(ValueError, 'Duplicate'):
                dev.snapshot([str(root / 'java'), str(root / 'resources')], root / 'world')

    def test_dependencies_change_when_same_path_jar_changes(self):
        with tempfile.TemporaryDirectory() as directory:
            jar = Path(directory) / 'library.jar'
            jar.write_bytes(b'one')
            description = dict(outputs=[], classpath=[str(jar)], main='App')
            before = dev.runtime_signature(description)
            jar.write_bytes(b'two')
            self.assertNotEqual(before, dev.runtime_signature(description))

    def test_failed_build_and_stale_build_never_apply(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            session = dev.DevelopmentSession(root, root, True, False)
            with patch.object(session, 'prepare', return_value=None), patch.object(session, 'reload') as apply:
                self.assertFalse(session.build({}))
                apply.assert_not_called()
            with patch.object(session, 'prepare', return_value={'outputs': []}), \
                 patch.object(session.watcher, 'scan', return_value={'changed': 'new'}), \
                 patch.object(session, 'reload') as apply:
                self.assertFalse(session.build({'changed': 'old'}))
                apply.assert_not_called()

    def test_incompatible_change_follows_restart_policy(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            session = dev.DevelopmentSession(root, root, True, False)
            session.signature = 'old'
            with patch.object(dev, 'runtime_signature', return_value='new'), patch.object(session, 'start') as start:
                self.assertFalse(session.reload({}, root))
                start.assert_not_called()
                session.restart = True
                self.assertTrue(session.reload({}, root))
                start.assert_called_once()

    def test_start_requests_window_snapshot_before_stopping_running_child(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            session_dir = root / 'session'
            session_dir.mkdir()
            generation = root / 'generation'
            generation.mkdir()
            (generation / 'App.class').write_bytes(b'class')
            session = dev.DevelopmentSession(root, session_dir, True, True)
            session.process = Mock()
            session.process.poll.return_value = None
            description = {'outputs': [], 'classpath': [], 'workingDir': str(root), 'environment': {}}
            order = []
            with patch.object(dev, 'launch_command', return_value=['java']), \
                 patch.object(session, 'snapshot_windows', side_effect=lambda: order.append('snapshot')) as snapshot_windows, \
                 patch.object(session, 'stop', side_effect=lambda: order.append('stop')) as stop, \
                 patch.object(dev, 'dependencies', return_value=[]), \
                 patch.object(dev, 'runtime_signature', return_value=()), \
                 patch.object(dev.subprocess, 'Popen', return_value=Mock(pid=42)):
                session.start(description, generation)
                snapshot_windows.assert_called_once_with()
                stop.assert_called_once_with()
                self.assertEqual(['snapshot', 'stop'], order)

    def test_launch_uses_frozen_world_agent_and_javafx_modules(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            agent = root / 'base.jar'
            with zipfile.ZipFile(agent, 'w') as jar:
                jar.writestr('META-INF/MANIFEST.MF', 'Premain-Class: megalodonte.application.reload.ReloadAgent\n')
            fx = root / 'javafx-controls-25-linux.jar'
            description = dict(java='java', outputs=[str(root / 'build/classes')],
                               classpath=[str(root / 'build/classes'), str(agent), str(fx)],
                               jvmArgs=['-Xmx512m'], args=['hello'], main='App')
            command = dev.launch_command(description, root)
            self.assertIn(f'-javaagent:{agent}={root}', command)
            self.assertIn(str(fx), command)
            cp = command[command.index('-cp') + 1]
            self.assertIn(str(root / 'active'), cp)
            self.assertNotIn('build/classes', cp)
            self.assertEqual(['App', 'hello'], command[-2:])

    def test_watcher_caches_unchanged_files_and_detects_deletion(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / 'Home.java'
            source.write_text('before')
            watcher = dev.SourceWatcher()
            first = watcher.scan([root])
            with patch.object(Path, 'read_bytes', side_effect=AssertionError('Unchanged file reread')):
                self.assertEqual(first, watcher.scan([root]))
            source.write_text('after')
            self.assertNotEqual(first, watcher.scan([root]))
            source.unlink()
            self.assertEqual({}, watcher.scan([root]))


if __name__ == '__main__':
    unittest.main()
