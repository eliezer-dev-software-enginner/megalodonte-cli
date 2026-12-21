<p align="center">

  <img src="docs/images/megalodonte-logo.png" width="180" alt="Megalodonte logo">

</p>

# Megalodonte CLI

Create desktop, Android, and Roku applications with Megalodonte. Desktop and Android use native Java screens and components. Roku uses Java-authored screens: Java runs at build time and produces SceneGraph XML and BrightScript for the TV. The CLI generates a Gradle build, wrapper, starter screen, GitHub Actions workflow, icon, and local Git repository. Desktop projects also receive AppImage, DEB, MSI and MSIX packaging.

## Install

Requires Python 3.11 or later and [pipx](https://pipx.pypa.io/).

### Install the CLI

Clone the repository and run from its root:

```bash
sudo apt update
sudo apt install pipx
pipx install --editable .

pipx ensurepath
```

Restart your terminal if `~/.local/bin` was newly added to `PATH`.

The editable installation automatically reflects changes to the Python source code. To install without editable mode:

```bash
pipx install .
```

Verify the installation:

```bash
command -v megalodonte

megalodonte --help
```

### Update an existing installation

For an existing editable installation, Python source changes are reflected automatically. If package metadata, dependencies or entry points change, reinstall from the repository root:

```bash
pipx reinstall megalodonte-cli
```

To install again using the current checkout when the existing installation is non-editable:

```bash
pipx uninstall megalodonte-cli

pipx install --editable .
```

### Troubleshooting: command not found or broken executable

If the command returns:

```text
bash: /home/user/.local/bin/megalodonte: cannot execute: required file not found
```

or `pipx` reports that the executable already exists and points to an unexpected location, check the launcher:

```bash
ls -l ~/.local/bin/megalodonte
```

This may happen when a previous installation used a different pipx environment, such as one inside an IDE sandbox or Flatpak application.

If the path is a stale symbolic link, remove it and reinstall:

```bash
rm ~/.local/bin/megalodonte

pipx reinstall megalodonte-cli

hash -r
```

Only remove the launcher after confirming that it is the stale link associated with this CLI.

If the package is not installed in the current pipx environment, run the following from the repository root instead:

```bash
pipx install --editable .
```

Finally, verify:

```bash
megalodonte --help
```

If the executable is still not found, confirm that `~/.local/bin` is included in your `PATH`.

### Why the `megalodonte` command exists

The command name is declared in `pyproject.toml`:

```toml
[project.scripts]

megalodonte = "megalodonte_cli.cli:main"
```

When `pipx` installs the package, it creates an executable launcher named `megalodonte`, normally in `~/.local/bin`.

The launcher imports `megalodonte_cli.cli.main`, which interprets the next argument as a command.

This is why commands such as `megalodonte dev`, `megalodonte skills sync`, and project-generation options use the same executable name.

A regular Python virtual environment with `pip install -e .` is also supported. In that case, the executable is available while the virtual environment is activated.

## Develop with live reload

From an existing native desktop application, use `megalodonte dev --project .`

(`--offline` uses cached dependencies). The CLI watches source and resource

changes, debounces saves, compiles incrementally with Gradle in a temporary world,

and sends complete successful generations to the running JVM. The first build

records a JSON manifest of project files, Java tokens/symbols and hashes; later

builds record only deltas. File contents use a local content-addressed store, so

binary resources are not inflated into JSON. Compiler responses contain status

and output artifact hashes rather than retransmitting the entire application.

The normal project

`build/` and running dependency JARs are not overwritten. All visible windows

registered through `Context` or `ScreenManager` rerender with the same screen

instances. Logs report applied class/window counts and failures.

Install matching updated `megalodonte-core`, `megalodonte-base-desktop`, and, if used,

`megalodonte-reactivity-desktop` artifacts first. This currently supports single-project,

non-modular native desktop applications using Gradle's `application` plugin.

Composite dependencies (`includeBuild`) are supported. The init script targets

only the supervised application's canonical directory; included libraries keep

their own build outputs and are frozen as dependencies when the app starts.

Gradle keeps its per-build `.gradle` caches; only the application's compiled

output and runtime generations move to the temporary world.

Library source changes are not watched automatically: stop/start the session to

rebuild and load them. The application itself must still be single-project. See

[docs/live-reload-known-limitations.md](docs/live-reload-known-limitations.md)

for the composite-build fix, validation and remaining limits.

Failed compilation keeps the application running. Compatible method-body edits

retain the JVM, screen instances and managed windows. Structural changes such as

new component factories, imports that introduce new classes, fields, methods or

signatures, and dependency changes automatically restart the application child so

the successful generation becomes visible. That fallback recreates windows and

loses in-memory state; use `--no-restart-on-incompatible` only when keeping the old

generation active is preferable. Ctrl+C ends the development session.

`--debounce 0.8` changes the quiet interval in seconds.

This does not copy raw memory, reinitialize existing objects, migrate arbitrary

state. For the full supported-change matrix and

rollback limits, see the [base live reload guide](https://github.com/eliezer-dev-software-enginner/megalodonte-base/blob/main/docs/LIVE_RELOAD.md).

Environment-file values are never placed in protocol JSON; changing `.env`

requires restarting the development session. Java token comparison detects the

smallest source difference, while javac still compiles class/source units and

affected dependents. Tokenization cannot bypass JVM class-shape restrictions.

![Incremental live reload architecture](src/megalodonte_cli/assets/live-reload-architecture-en.svg)

Validate the CLI with `PYTHONPATH=src python -m unittest discover -s tests`.

### Experimental persistent native windows

This is a separate experiment, not the project-to-compiler messaging described

above. It should not be inferred as automatic serialization of an existing app.

For Java workers explicitly using `NativeWorker.Application` from the updated

base library:

```sh
megalodonte dev --native-host --worker-main your.package.WorkerMain
```

This keeps a permanent JavaFX host and replaces worker JVMs after successful

builds, including class additions/removals and structural changes. It does not

adapt ordinary application Main classes or existing component trees automatically.

JSON is internal messaging; application code remains Java. The current prototype

supports text, buttons, inputs, rows and columns; stable input IDs retain edited

text, while arbitrary business state requires explicit migration.

Host runtime changes require a manual stop/start; this mode never automatically

restarts the host. Rejected candidates keep the previous worker and windows.

Generation files remain until the session ends. Closing any window ends the

prototype host session. See the [native messaging design and API](https://github.com/eliezer-dev-software-enginner/megalodonte-base/blob/main/docs/NATIVE_MESSAGING.md).

Explicit integration check (display and published artifacts required):

`PYTHONPATH=src python tests/integration_native_host.py`.

The opt-in `PYTHONPATH=src python tests/integration_live_reload.py` additionally

requires JDK 25, local artifacts, Gradle dependencies and a display, and exercises

a temporary generated consumer without touching user projects.

## Create an application

From the desired parent directory:

```sh
megalodonte my-app --display-name "My App"

megalodonte another-app --platform desktop

megalodonte phone-app --platform android

megalodonte roku-hello-world --platform roku --display-name "Megalodonte Roku Hello"

# Development-only: consume artifacts already published to Maven Local
megalodonte local-app --mavenLocal
```

Generated projects resolve Megalodonte libraries from JitPack by default, so
users do not need to clone or publish the ecosystem locally. Each library has
an independently pinned version in `JITPACK_VERSIONS`, the latest tag that built
on JitPack. Maintainers can increment one library without changing the others.
`megalodonte-roku` has no release yet, so Roku projects keep the `0.0.0`
placeholder until its first tag.
Pass `--mavenLocal` only when developing against artifacts published locally;
those coordinates and their independent versions live in `LOCAL_VERSIONS`.
See [JitPack releases](docs/jitpack-releases.md) for release order and version
updates.

On desktop, the CLI generates a Java screen composed from Megalodonte components. On Android, it generates a native `ScreenComponent` using the Android bridge. The project is created in `./my-app` (or the chosen `--output-root`). The CLI also runs `git init`, so Git must be available. Names must start with a lowercase letter and may contain lowercase letters, digits, and single hyphens between groups. Desktop builds target Java 25 and JavaFX 25.0.1. To test and launch a desktop project:

Native desktop starters register their bundled icon and use an application-specific JavaFX host, so Linux docks can match the running window to its own icon.

The native starter uses this pattern in `Main.java`:

```java
import megalodonte.application.MegalodonteApp;
import megalodonte.application.MegalodonteApplication;
import megalodonte.base.theme.ThemeManager;

public final class Main {

    public static final class AppHost extends *MegalodonteApplication* {}

    static void main(String[] *args*) {

        ThemeManager.setTheme(**new** MyTheme());
        MegalodonteApp.appName("My App");
        MegalodonteApp.appIcon("/icon.png");

        MegalodonteApp.run(AppHost.class, args, context -> {

            context.javafxStage().setMinWidth(980);
            context.javafxStage().setMinHeight(650);

            context.useView(**new** HomeScreen(), 1260, 780);
        });

    }
}
```

`MyTheme` and `HomeScreen` stand for your theme and screen classes; keep any

additional startup logic your application needs. The generated starter uses

`DefaultTheme` and can use its default window dimensions.

If Linux shows the wrong dock icon, check `appName`, `appIcon`, the application's

own `AppHost` and the `StartupWMClass` of its `.desktop` entry. On X11, run

`xprop WM_CLASS` and click the window to inspect its actual class. Development

entries are written under `~/.local/share/applications/` and refer to an icon

whose filename contains a content hash. Rebuild and restart after source changes;

rebuild and reinstall packaged applications. Dock behavior and Wayland

diagnostics vary by desktop environment.

```sh
cd my-app

./gradlew test

./gradlew run
```

Generated applications are proprietary to their author. Every desktop, Android,
and Roku project gets `PROPRIEDADE_INTELECTUAL.md` with the author's intellectual
property notice, in Portuguese, and the same notice at the end of its README, with
the copyright year of its creation. Generated applications do not include an MIT
`LICENSE`; the CLI itself and the Megalodonte libraries remain MIT-licensed.

## Releasing

`megalodonte` creates and runs projects; it does not build installers. That is
done by the separate
[`megalodonte-packaging`](https://github.com/eliezer-dev-software-enginner/megalodonte-packaging#readme)
Python library, which reads the generated `packaging.toml` and drives `jdeps`,
`jlink` and `jpackage`.

Inside the `megalodonte-world` workspace, the generated adapter loads the library
from `framework/megalodonte-packaging/src` and needs no installation. Elsewhere,
point `MEGALODONTE_PACKAGING_HOME` at a checkout or install the command once with
pipx:

```sh
pipx install --editable /path/to/megalodonte-packaging
```

Do not use `python -m pip install` with the system Python: on Debian and Ubuntu
it fails with `externally-managed-environment`.

Every generated desktop project contains `scripts/package.py`, a thin adapter
that loads that library. From the project root:

```sh
python3 scripts/package.py show
python3 scripts/package.py build app-image
python3 scripts/package.py build appimage --run
python3 scripts/package.py build deb
python3 scripts/package.py build msi
python3 scripts/package.py build msix
python3 scripts/package.py version patch
python3 scripts/package.py version release 1.2.0
```

MSIX needs a `[microsoft_store]` section in `packaging.toml`.

The adapter also resolves the library from a sibling
`framework/megalodonte-packaging/src` checkout or from the directory in
`MEGALODONTE_PACKAGING_HOME`, so projects inside `megalodonte-world` work
without a global installation. `show` prints the resolved configuration
without reading credentials, `--dry-run` prints the commands without building,
`--skip-build` reuses the Gradle output and `--smoke-test` briefly launches the
generated runtime. Outputs go to `dist/`, and building one format keeps the
others.

Packaging is host-specific and cross-packaging is not supported: Linux produces
AppImage, DEB, Flatpak and an application image, while Windows produces MSI with
the WiX Toolset and MSIX with `makeappx` (Windows SDK) or `makemsix`. Flatpak
also requires an existing manifest in `packaging.toml`, and MSIX requires a
`[microsoft_store]` product identity. To pack an already-built Windows
application image on Linux, run `build msix --app-image DIR`; this only packages
an existing image and does not cross-build the runtime. Each build needs a JDK
with JMODs and a JavaFX SDK matching `packaging.toml`, set through `javafx.sdk`
or `JAVAFX_MODULES_HOME` (not `JAVAFX_MODULES`). AppImage additionally needs
`appimagetool`, DEB needs `fakeroot`, and Flatpak needs `flatpak` and
`flatpak-builder`.

The generated `.github/workflows/package.yml` calls the shared
`megalodonte-packaging` workflow to build and attach AppImage, DEB, MSI and MSIX
to a GitHub Release on a `v*` tag or by manual dispatch; the tag must match the
version in `packaging.toml`. Configure a GitHub remote and `contents: write`
before pushing a tag.

## FAQ

### Do I need to install the JavaFX modules? When?

Not for normal development or execution. Generated desktop projects apply the

OpenJFX Gradle plugin, which resolves JavaFX 25.0.1 and the native artifacts for

the current operating system from the configured repositories. `./gradlew run`

uses that runtime classpath directly. `megalodonte dev` reads the same Gradle

classpath, moves the platform-specific JavaFX JARs to the JVM module path, and

adds `ALL-MODULE-PATH` automatically. The first build therefore needs repository

access, unless the artifacts are already in the Gradle cache; `--offline` only

works with cached dependencies.

An external JavaFX SDK is required when \*\*building a native runtime or

installer\*\* with `megalodonte-packaging`, because `jlink` and `jpackage` need the

SDK's modular JARs and native files. Configure it with `javafx.sdk` in

`packaging.toml` or with `JAVAFX_MODULES_HOME`. The variable is

`JAVAFX_MODULES_HOME`, not `JAVAFX_MODULES`. It is not needed on a machine that

only runs an already packaged application: the generated runtime contains the

required JavaFX modules.

## Agent skills

Every generated desktop, Android or Roku project includes `skills/megalodonte-native-ui/SKILL.md` for interfaces and `skills/criterioso/SKILL.md` for investigation, implementation and validation. `AGENTS.md` explains when to read each skill. Copies are versioned with the project; the CLI bundles the canonical versions, so new projects receive the installed CLI's skills.

To make the skills available in Codex and Claude Code, run from the project root:

```sh
megalodonte skills install --project .
```

This creates links to both project skills in `~/.codex/skills` (or `$CODEX_HOME/skills`) and in `~/.claude/skills` (or `$CLAUDE_CONFIG_DIR/skills`), and prints each link. Links to the same project or to the CLI's canonical skills are kept. If a name already points elsewhere in either agent, the CLI reports the conflict and changes nothing. After updating the CLI, refresh an existing project with `megalodonte skills sync --project .`; the links follow the updated files. Synchronization replaces the project copies, so keep project-specific customizations separately. Start a new conversation if the agent does not list the skills immediately.

### Share one source while maintaining the skills

To use the canonical files directly, run from the root of this repository instead of a generated project:

```sh
mkdir -p ~/.codex/skills ~/.claude/skills
ln -sn "$PWD/src/megalodonte_cli/assets/skills/criterioso" ~/.codex/skills/criterioso
ln -sn "$PWD/src/megalodonte_cli/assets/skills/criterioso" ~/.claude/skills/criterioso
```

Repeat for `megalodonte-native-ui` if needed. Keep the `-n` option: without it, repeating the command follows an existing link and creates another link inside the skill directory.

If `CODEX_HOME` or `CLAUDE_CONFIG_DIR` is set, use its `skills` directory instead of the default above. Both agents then read the same versioned `SKILL.md`, and edits need no copy or synchronization. Moving or deleting this checkout breaks the links.

### Check where a skill is installed

```sh
readlink -f ~/.codex/skills/criterioso/SKILL.md
readlink -f ~/.claude/skills/criterioso/SKILL.md
```

Compare the printed paths to see whether both agents use the same file. This checks the links, not whether a running session has loaded the skill.

### Invoke the skills

Use `criterioso` for general development and `megalodonte-native-ui` for UI work. Invoke them as `$criterioso` and `$megalodonte-native-ui` in Codex, or `/criterioso` and `/megalodonte-native-ui` in Claude Code. Instructions in `AGENTS.md` also make the appropriate skills applicable without explicit invocation.

Gradle needs a Java 25 toolchain. The wrapper may download Gradle, and the
default build resolves Megalodonte dependencies from JitPack. Projects created
with `--mavenLocal` resolve the ecosystem from Maven Local instead.

Inside `megalodonte-world`, pass `--output-root applications --workspace .` to
register the new app in `workspace.toml`. This does not change dependency
resolution; combine it with `--mavenLocal` when local artifacts are desired.

## Android projects

From a generated Android project, run `megalodonte dev --android-hot` to build
the debug APK, install it on a connected and authorized USB device, and launch
its launcher Activity. The command watches project sources and Gradle inputs;
after a change it rebuilds and redeploys the APK. Use `--device SERIAL` when
more than one ADB device is connected. Press Ctrl+C to stop watching. The
Android SDK must be configured through `ANDROID_HOME` or `local.properties`
(`sdk.dir`), and its platform tools and build tools must be installed. Each
deployment relaunches the Activity; it does not preserve in-memory UI state.

Android projects target API 35 and default to a minimum of API 35. For older TV boxes, pass `--min-sdk 25` (Android 7.1). The bridge handles legacy system insets and the generated app enables Java library desugaring and AndroidX in `gradle.properties`, which is required by the Material input renderer. They compile Java 17 source and use AGP 8.12.0 with Gradle 8.13. Install JDK 17 and Android SDK Platform 35, and configure Android Studio's Gradle JDK as 17. Native screens use the same reactive state, `ListState`/`Column.items(...)` lists and `UI.runOnUi` main-thread helper as the desktop; the [Android client API](https://github.com/eliezer-dev-software-enginner/megalodonte-android/blob/main/docs/CLIENT_API.md) documents their platform behavior. Generated Android projects resolve the bridge, base, core and theme artifacts from JitPack by default. From the generated project, run:

```sh
./gradlew :app:assembleDebug :app:lintDebug
```

The debug APK is `app/build/outputs/apk/debug/app-debug.apk`. The generated
workflow builds directly from pinned dependencies and uploads a debug APK.
Android projects do not use JavaFX or desktop packaging.

## Roku

`--platform roku` generates a Java `HomeScreen` using

`megalodonte-roku`. The generated build requires a Java 25 toolchain and resolves
the pinned library from JitPack. From the generated project directory, run

`./gradlew packageRoku`; the result is `build/roku/<project>.zip`, ready for Roku

Developer Mode sideloading. The starter demonstrates three routes, unprefixed

`Button`, `Text`, and `Counter` components, a build-time `Theme` palette, and a

runtime counter. `Image` is available for local PNG/JPEG assets. Arbitrary Java

code and desktop/Android component implementations cannot run on Roku. The

generated BrightScript can be checked with the BrighterScript CLI (`bsc`).

## Development

```sh
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

Keep the generated workflow aligned with `megalodonte-packaging/tools/configure_client_actions.py` when the shared packaging contract changes.

The repository's GitHub Actions workflow tests the installed command and checks that its bundled Gradle wrapper and packaging assets are present. A previous local end-to-end validation on 2026-10-15 compiled generated applications using workspace composite builds (`./gradlew test --offline`). This historical result does not validate the current CLI revision.

## License

This project is licensed under the [MIT License](LICENSE).
