from pathlib import Path
import tempfile
import tomllib
import unittest
from unittest.mock import patch
from megalodonte_cli import cli as MODULE


class NewApplicationTests(unittest.TestCase):
    def assert_java_spacing(self, source):
        self.assertNotIn("\n\n\n", source)
        self.assertNotRegex(source, r";\n\n[ \t]+")

    def test_desktop_escapes_backslashes_in_generated_formats(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for mode in ("native",):
                title = " \tPath \\ Demo"
                app = MODULE.create(f"escaped-{mode}", title, root)
                packaging = tomllib.loads((app / "packaging.toml").read_text())
                self.assertEqual(packaging["app"]["name"], title)
                self.assertNotIn("version", packaging["app"])
                self.assertEqual((app / "gradle.properties").read_text(), "appVersion=0.1.0\n")
                self.assertIn('version = providers.gradleProperty("appVersion").get()',
                              (app / "build.gradle.kts").read_text())
                if mode == "native":
                    main = (app / "src/main/java/escaped_native/Main.java").read_text()
                    self.assertIn("AppHost extends MegalodonteApplication", main)
                    self.assertIn('MegalodonteApp.appIcon("/icon.png")', main)
                    self.assertIn("static void main(String[] args)", main)
                    self.assertNotIn("public static void main", main)
                    self.assertIn("MegalodonteApp.run(AppHost.class, args", main)
                    screen = (app / "src/main/java/escaped_native/HomeScreen.java").read_text()
                    self.assert_java_spacing(main)
                    self.assert_java_spacing(screen)
                    self.assertIn("public final class Main {\n\n"
                                  "    public static final class AppHost", main)
                    self.assertIn("static void main(String[] args) {\n\n"
                                  "        ThemeManager.setTheme", main)
                    self.assertIn("ThemeManager.setTheme(new DefaultTheme());\n"
                                  "        MegalodonteApp.appName", main)
                    self.assertIn("HomeScreen implements ScreenComponent {\n\n"
                                  "    @Override public Component render() {\n\n"
                                  "        return new Container", screen)
                    self.assertIn("new ContainerProps().paddingAll(28).fillWidth()", screen)
                    self.assertIn("new Text(\" \\tPath \\\\ Demo\", new TextProps().fontSize(28))\n"
                                  "        );", screen)
                    self.assertNotIn("));", screen)
                    self.assertIn(r'" \tPath \\ Demo"', main)
                    self.assertIn(r'" \tPath \\ Demo"', screen)
                else:
                    properties = (app / "src/main/resources/application.properties").read_text()
                    self.assertIn(r"app.name=\ \tPath \\ Demo", properties)

    def test_desktop_includes_build_packaging_and_actions(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for mode, dependency in (("native", "megalodonte-base"),):
                app = MODULE.create(f"sample-{mode}", f"Sample {mode}", root)
                self.assertTrue((app / ".git").is_dir())
                self.assertTrue((app / "packaging.toml").is_file())
                self.assertIn('icon_linux = "src/main/resources/icon.png"',
                              (app / "packaging.toml").read_text())
                packaging = (app / "packaging.toml").read_text()
                self.assertIn("# microsoft store - Product identity:", packaging)
                self.assertIn("[microsoft_store]", packaging)
                self.assertIn('identity_name = "Example.SampleNative"', packaging)
                self.assertIn('publisher = "CN=00000000-0000-0000-0000-000000000000"', packaging)
                self.assertEqual((app / "src/main/resources/icon.png").read_bytes()[:8],
                                 b"\x89PNG\r\n\x1a\n")
                self.assertEqual((app / "src/main/resources/icon.png").read_bytes(),
                                 (MODULE.ASSETS / "starter-icon.png").read_bytes())
                self.assertEqual((app / "docs/images/megalodonte-logo.png").read_bytes(),
                                 (MODULE.ASSETS / "starter-icon.png").read_bytes())
                self.assertTrue((app / "scripts/package.py").is_file())
                self.assertTrue((app / "static/README.md").is_file())
                self.assertNotIn("bases.toml", (app / "static/README.md").read_text())
                self.assertIn("--refresh-app", (app / "static/README.md").read_text())
                self.assertIn("static/windows/*/", (app / ".gitignore").read_text())
                readme = (app / "README.md").read_text()
                self.assertIn("## Executar", readme)
                self.assertIn("## Releasing", readme)
                self.assertIn("pipx install --editable /caminho/para/megalodonte-packaging", readme)
                self.assertIn("python3 scripts/package.py build appimage --run", readme)
                self.assertIn("python3 scripts/package.py build msix", readme)
                self.assertIn("--refresh-app", readme)
                self.assertIn("static/README.md", readme)
                self.assertIn("[microsoft_store]", readme)
                self.assertIn("MEGALODONTE_PACKAGING_HOME", readme)
                self.assertIn("## Ícone no Linux", readme)
                self.assertIn("xprop WM_CLASS", readme)
                self.assertIn("ThemeManager.setTheme(new MyTheme())", readme)
                self.assertIn("context.javafxStage().setMinWidth(980)", readme)
                self.assertIn("context.useView(new HomeScreen(), 1260, 780)", readme)
                self.assertIn("docs/images/live-reload.svg", readme)
                self.assertIn("docs/images/megalodonte-logo.png", readme)
                self.assertIn("JAVAFX_MODULES_HOME", readme)
                self.assertIn("module path automaticamente", readme)
                diagram = app / "docs/images/live-reload.svg"
                self.assertTrue(diagram.is_file())
                diagram_text = diagram.read_text()
                self.assertIn("World", diagram_text)
                self.assertIn("COMPILATION_RESULT", diagram_text)
                self.assertIn("Scene.setRoot", diagram_text)
                if mode == "native":
                    self.assertIn("public static final class AppHost extends MegalodonteApplication {}", readme)
                    self.assertIn("MegalodonteApp.run(AppHost.class, args", readme)
                else:
                    self.assertIn("app.icon=/icon.png", readme)
                    self.assertIn("host JavaFX compartilhado", readme)
                self.assertNotIn("/home/", readme)
                self.assertIn("package-javafx.yml@main", (app / ".github/workflows/package.yml").read_text())
                self.assertIn(dependency, (app / "build.gradle.kts").read_text())
                build = (app / "build.gradle.kts").read_text()
                self.assertIn('maven { url = uri("https://jitpack.io") }', build)
                self.assertIn("com.github.eliezer-dev-software-enginner:megalodonte-components:"
                              + MODULE.JITPACK_VERSIONS["megalodonte-components"], build)
                self.assertNotIn("mavenLocal()", build)
                self.assertEqual((app / "src/main/resources/views/home.view.jsonc").exists(), mode == "jsonc")
            with self.assertRaises(FileExistsError):
                MODULE.create("sample-native", "Duplicate", root)

    def test_android_uses_android_bridge_without_javafx(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for mode in ("native",):
                app = MODULE.create(f"android-{mode}", f"Android {mode}", root, platform="android")
                settings = (app / "settings.gradle.kts").read_text()
                root_build = (app / "build.gradle.kts").read_text()
                build = (app / "app/build.gradle.kts").read_text()
                wrapper = (app / "gradle/wrapper/gradle-wrapper.properties").read_text()
                self.assertIn('include(":app")', settings)
                self.assertNotIn('framework.resolve("base-android")', settings)
                self.assertNotIn("megalodonte-reactivity-portable", settings)
                self.assertIn('version "8.12.0"', root_build)
                self.assertIn("gradle-8.13-bin.zip", wrapper)
                self.assertIn('id("com.android.application")', build)
                self.assertIn("com.github.eliezer-dev-software-enginner.megalodonte-android:megalodonte-base-android:"
                              + MODULE.JITPACK_VERSIONS["megalodonte-base-android"], build)
                self.assertIn('maven { url = uri("https://jitpack.io") }', settings)
                self.assertIn("android.useAndroidX=true", (app / "gradle.properties").read_text())
                self.assertNotIn('implementation("org.openjfx', build)
                self.assertFalse((app / "packaging.toml").exists())
                workflow = (app / ".github/workflows/android.yml").read_text()
                self.assertNotIn("MEGALODONTE_ANDROID_HOME", workflow)
                self.assertTrue((app / ".git").is_dir())
                self.assertEqual((app / "app/src/main/assets/views/home.view.jsonc").exists(), mode == "jsonc")
                self.assertEqual((app / "app/src/main/res/drawable/ic_megalodonte.png").read_bytes(),
                                 (MODULE.ASSETS / "starter-icon.png").read_bytes())
                self.assertFalse((app / "app/src/main/res/drawable/ic_megalodonte.xml").exists())
                manifest = (app / "app/src/main/AndroidManifest.xml").read_text()
                themes = (app / "app/src/main/res/values/themes.xml").read_text()
                self.assertIn('android:theme="@style/Theme.App"', manifest)
                self.assertIn('parent="@android:style/Theme.Material.Light.NoActionBar"', themes)
                self.assertIn('<item name="android:windowLightNavigationBar">true</item>', themes)
                self.assertIn('<item name="android:windowLightStatusBar">true</item>', themes)
                self.assertIn("docs/images/megalodonte-logo.png", (app / "README.md").read_text())
                self.assertIn("docs/CLIENT_API.md", (app / "README.md").read_text())
                if mode == "jsonc":
                    view = (app / "app/src/main/assets/views/home.view.jsonc").read_text()
                    activity = (app / "app/src/main/java/megalodonte/app/android_jsonc/MainActivity.java").read_text()
                    self.assertIn('"action": "start"', view)
                    self.assertIn('"bind": "message"', view)
                    self.assertIn('screen.setState("message", "Tudo pronto!")', activity)
                self.assertEqual((app / "app/src/main/java/megalodonte/app/android_native/HomeScreen.java").exists(),
                                 mode == "native")
                if mode == "native":
                    main = (app / "app/src/main/java/megalodonte/app/android_native/MainActivity.java").read_text()
                    screen = (app / "app/src/main/java/megalodonte/app/android_native/HomeScreen.java").read_text()
                    self.assert_java_spacing(main)
                    self.assert_java_spacing(screen)
                    self.assertIn("MainActivity extends MegalodonteActivity {\n\n"
                                  "    @Override protected void main() {\n\n"
                                  "        ThemeManager.setTheme", main)
                    self.assertIn("ThemeManager.setTheme(new DefaultTheme());\n"
                                  "        MegalodonteApp.run", main)
                    self.assertIn("HomeScreen implements ScreenComponent {\n\n"
                                  "    @Override public Component render() {\n\n"
                                  "        return new Container", screen)
                    self.assertIn("new ContainerProps().paddingAll(24).fillWidth()", screen)
                    self.assertIn("new Text(\"Android native\", new TextProps().fontSize(28))\n"
                                  "        );", screen)
                    self.assertNotIn("));", screen)

    def test_android_can_target_legacy_tv_box(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            app = MODULE.create("android-tv", "Android TV", root,
                                platform="android", min_sdk=25)
            build = (app / "app/build.gradle.kts").read_text()
            self.assertIn("minSdk = 25", build)
            self.assertIn("isCoreLibraryDesugaringEnabled = true", build)
            self.assertIn("coreLibraryDesugaring(", build)
            with self.assertRaises(ValueError):
                MODULE.create("too-old", "Too Old", root,
                              platform="android", min_sdk=24)

    def test_roku_native_generates_java_screen_and_sideload_build(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            app = MODULE.create("roku-hello", "Roku Hello", root, platform="roku")
            self.assertTrue((app / ".git").is_dir())
            screen = (app / "src/main/java/megalodonte/app/roku_hello/HomeScreen.java").read_text()
            self.assert_java_spacing(screen)
            self.assertIn("render() {\n\n        return new RokuScene", screen)
            self.assertIn('new Button("Contador reativo", "counter")\n        );', screen)
            self.assertIn("RokuScene", screen)
            self.assertIn('new Button("Contador reativo", "counter")', screen)
            self.assertIn('Button.increment("Incrementar")', screen)
            self.assertIn('new Counter("Cliques", 0)', screen)
            self.assertIn("packageRoku", (app / "build.gradle.kts").read_text())
            self.assertIn("com.github.eliezer-dev-software-enginner:megalodonte-roku:"
                          + MODULE.JITPACK_VERSIONS["megalodonte-roku"],
                          (app / "build.gradle.kts").read_text())
            self.assertNotIn("MEGALODONTE_ROKU_HOME", (app / ".github/workflows/roku.yml").read_text())
            self.assertNotIn("repository: eliezer-dev-software-enginner/megalodonte-roku",
                             (app / ".github/workflows/roku.yml").read_text())
            self.assertEqual((app / "src/main/resources/icon.png").read_bytes(),
                             (MODULE.ASSETS / "starter-icon.png").read_bytes())
            self.assertIn("docs/images/megalodonte-logo.png", (app / "README.md").read_text())
            with self.assertRaises(ValueError):
                MODULE.create("roku-old-mode", "Unsupported", root, platform="roku", min_sdk=25)

    def test_maven_local_is_explicit_for_every_platform(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            desktop = MODULE.create("local-desktop", "Local Desktop", root, maven_local=True)
            android = MODULE.create("local-android", "Local Android", root,
                                    platform="android", maven_local=True)
            roku = MODULE.create("local-roku", "Local Roku", root,
                                 platform="roku", maven_local=True)

            desktop_build = (desktop / "build.gradle.kts").read_text()
            android_settings = (android / "settings.gradle.kts").read_text()
            android_build = (android / "app/build.gradle.kts").read_text()
            roku_build = (roku / "build.gradle.kts").read_text()
            self.assertIn("mavenLocal()", desktop_build)
            self.assertIn("megalodonte:megalodonte-components-desktop:1.0.0-beta", desktop_build)
            self.assertIn("mavenLocal()", android_settings)
            self.assertIn("megalodonte:megalodonte-base-android:1.0.0-beta", android_build)
            self.assertIn("mavenLocal()", roku_build)
            self.assertIn("megalodonte:megalodonte-roku:0.1.0", roku_build)
            for project in (desktop, android, roku):
                self.assertNotIn("https://jitpack.io", "\n".join(
                    path.read_text() for path in project.rglob("*.gradle.kts")))

    def test_projects_bundle_skill_and_support_sync_and_install(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for platform in ("desktop", "android", "roku"):
                app = MODULE.create(f"skill-{platform}", "Skill Demo", root, platform=platform)
                skill = app / "skills/megalodonte-native-ui/SKILL.md"
                general = app / "skills/criterioso/SKILL.md"
                self.assertIn("name: megalodonte-native-ui", skill.read_text())
                self.assertIn("ErrorReporter.register", skill.read_text())
                self.assertIn("megalodonte dev --project .", skill.read_text())
                self.assertIn("init scripts se propagam aos builds incluídos", skill.read_text())
                self.assertIn("JAVA_HOME", skill.read_text())
                self.assertIn("ANDROID_HOME", skill.read_text())
                self.assertIn("name: criterioso", general.read_text())
                self.assertIn("formule perguntas concretas", general.read_text())
                self.assertIn("README principal em inglês", general.read_text())
                self.assertIn("skills/megalodonte-native-ui/SKILL.md", (app / "AGENTS.md").read_text())
                self.assertIn("skills/criterioso/SKILL.md", (app / "AGENTS.md").read_text())
                self.assertIn("megalodonte skills install --project .", (app / "README.md").read_text())
                self.assertIn("`$CLAUDE_CONFIG_DIR/skills`", (app / "README.md").read_text())
                self.assertIn("`$criterioso` e `$megalodonte-native-ui` no Codex", (app / "README.md").read_text())
                if platform == "desktop":
                    self.assertIn("recuperam posição, tamanho, modo e intenção de foco", (app / "README.md").read_text())
                skill.write_text("stale")
                general.write_text("stale")
                self.assertEqual(MODULE.sync_skills(app), skill)
                self.assertIn("name: megalodonte-native-ui", skill.read_text())
                self.assertIn("ErrorReporter.register", skill.read_text())
                self.assertIn("name: criterioso", general.read_text())
                self.assertIn("formule perguntas concretas", general.read_text())
                self.assertIn("README principal em inglês", general.read_text())
                self.assertEqual((app / "AGENTS.md").read_text().count("skills/criterioso/SKILL.md"), 1)
                codex_home = root / f"codex-{platform}"
                claude_home = root / f"claude-{platform}"
                links = MODULE.install_skills(app, codex_home, claude_home)
                self.assertEqual(links, [home / "skills" / name for home in (codex_home, claude_home)
                                         for name in MODULE.SKILL_NAMES])
                for link in links:
                    self.assertTrue(link.is_symlink())
                    self.assertEqual(link.resolve(), (app / "skills" / link.name).resolve())
                self.assertEqual(MODULE.install_skills(app, codex_home, claude_home), links)
                self.assertFalse((app / "skills/criterioso/criterioso").is_symlink())

    def test_skill_install_uses_environment_homes_and_keeps_canonical_links(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            app = MODULE.create("skill-env", "Skill Demo", root)
            canonical = Path(str(MODULE.ASSETS / "skills/criterioso")).resolve()
            existing = root / "claude/skills/criterioso"
            existing.parent.mkdir(parents=True)
            existing.symlink_to(canonical, target_is_directory=True)
            with patch.dict("os.environ", {"CODEX_HOME": str(root / "codex"),
                                           "CLAUDE_CONFIG_DIR": str(root / "claude")}):
                MODULE.install_skills(app)
            self.assertEqual(existing.resolve(), canonical)
            self.assertTrue((root / "codex/skills/criterioso").is_symlink())
            self.assertTrue((root / "claude/skills/megalodonte-native-ui").is_symlink())

    def test_skill_install_conflict_changes_neither_agent(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            app = MODULE.create("skill-conflict", "Skill Demo", root)
            for conflicting, other in (("claude", "codex"), ("codex", "claude")):
                homes = {name: root / f"{conflicting}-conflict" / name for name in ("codex", "claude")}
                existing = homes[conflicting] / "skills/criterioso"
                existing.mkdir(parents=True)
                with self.assertRaises(FileExistsError):
                    MODULE.install_skills(app, homes["codex"], homes["claude"])
                self.assertFalse(homes[other].exists())
                self.assertEqual(list((homes[conflicting] / "skills").iterdir()), [existing])


if __name__ == "__main__":
    unittest.main()
