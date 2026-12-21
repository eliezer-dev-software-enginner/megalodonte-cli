#!/usr/bin/env python3
"""Create Megalodonte desktop, Android, and Roku projects."""
from __future__ import annotations


import argparse
from datetime import date
from importlib.resources import files
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from xml.sax.saxutils import escape




ASSETS = files("megalodonte_cli").joinpath("assets")
JITPACK_OWNER = "eliezer-dev-software-enginner"
# Each value is an immutable Git tag from that library's own repository.
# Update only the released library after its tag builds successfully on JitPack;
# tests/test_jitpack_versions.py checks the pins, and with
# MEGALODONTE_ONLINE_TESTS=1 also that JitPack serves every generated coordinate.
# The Android modules share one tag of the megalodonte-android repository.
JITPACK_VERSIONS = {
    "megalodonte-base": "0.0.4",
    "megalodonte-base-android": "0.0.5",
    "megalodonte-bridge-android": "0.0.5",
    "megalodonte-components": "0.0.6",
    "megalodonte-core": "0.0.2",
    # Not released yet: the megalodonte-roku repository has no tag.
    "megalodonte-roku": "0.0.0",
    "megalodonte-theme": "0.0.1",
}
# Libraries still pinned to the 0.0.0 placeholder because they have no release.
JITPACK_UNRELEASED = frozenset({"megalodonte-roku"})
LOCAL_VERSIONS = {
    "megalodonte-base-android": "1.0.0-beta",
    "megalodonte-base-desktop": "1.0.0-beta",
    "megalodonte-bridge-android": "1.0.0-beta",
    "megalodonte-components-desktop": "1.0.0-beta",
    "megalodonte-roku": "0.1.0",
    "megalodonte-theme": "1.0.0-beta",
}
SKILL_NAME = "megalodonte-native-ui"
SKILL_NAMES = (SKILL_NAME, "criterioso")
ANDROID_GRADLE_PLUGIN_VERSION = "8.12.0"
ANDROID_GRADLE_VERSION = "8.13"




def sync_skills(project: Path) -> Path:

    """Copy the skills bundled with this CLI into an existing project."""
    project = project.resolve()

    if not (project / "AGENTS.md").is_file():

        raise ValueError(f"Not a Megalodonte project with AGENTS.md: {project}")

    for name in SKILL_NAMES:

        source = ASSETS / "skills" / name / "SKILL.md"

        destination = project / "skills" / name / "SKILL.md"

        write(destination, source.read_text(encoding="utf-8"))

    agents = project / "AGENTS.md"

    guidance = "\nPara investigação, implementação e validação de mudanças, leia `skills/criterioso/SKILL.md`.\n"

    if "skills/criterioso/SKILL.md" not in agents.read_text(encoding="utf-8"):

        with agents.open("a", encoding="utf-8") as stream:

            stream.write(guidance)

    return project / "skills" / SKILL_NAME / "SKILL.md"




def install_skills(project: Path, codex_home: Path | None = None,
                   claude_home: Path | None = None) -> list[Path]:
    """Register the project skills in Codex and Claude Code without duplicating them."""
    project = project.resolve()
    homes = (
        codex_home or Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex"),
        claude_home or Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude"),
    )
    links = []
    missing = []

    # Validate every destination first so a conflict leaves both agents unchanged.
    for home in homes:
        for name in SKILL_NAMES:
            source = project / "skills" / name
            if not (source / "SKILL.md").is_file():
                raise ValueError(f"Skill missing; run 'megalodonte skills sync --project {project}' first")

            destination = home.expanduser() / "skills" / name
            canonical = Path(str(ASSETS / "skills" / name)).resolve()
            if destination.is_symlink() and destination.resolve() in (source.resolve(), canonical):
                pass
            elif destination.exists() or destination.is_symlink():
                raise FileExistsError(f"Skill already installed at {destination}; remove it explicitly before changing its source")
            else:
                missing.append((destination, source))
            links.append(destination)

    for destination, source in missing:
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.symlink_to(source, target_is_directory=True)

    return links


INTELLECTUAL_PROPERTY_FILE = "PROPRIEDADE_INTELECTUAL.md"


def intellectual_property_notice(year: int | None = None) -> str:

    """Return the author's intellectual property notice for a generated application.

    The text is the asset ``legal/PROPRIEDADE_INTELECTUAL.md``; only the copyright
    year changes, to the year the project is created (for example ``© 2027`` for a
    project generated in 2027). Libraries keep the MIT license; this notice is for
    final applications only.

    :param year: copyright year; ``None`` uses the current year
    :return: the notice as Markdown, starting with its level-1 title
    """

    text = ASSETS.joinpath("legal", INTELLECTUAL_PROPERTY_FILE).read_text(encoding="utf-8")
    return text.replace("© 2026 ", f"© {year or date.today().year} ", 1)


def write_intellectual_property(root: Path) -> None:

    """Add the intellectual property notice to a generated application.

    Writes ``PROPRIEDADE_INTELECTUAL.md`` at the project root and appends the same
    notice to the end of ``README.md`` with every heading one level lower, so the
    notice's title becomes a section of the README ("# Aviso" turns into "## Aviso").

    :param root: root folder of the generated project, which already has a README.md
    """

    notice = intellectual_property_notice()
    write(root / INTELLECTUAL_PROPERTY_FILE, notice)
    section = re.sub(r"^(#+) ", r"#\1 ", notice, flags=re.M)
    readme = root / "README.md"
    readme.write_text(readme.read_text(encoding="utf-8").rstrip() + "\n\n" + section.rstrip() + "\n",
                      encoding="utf-8")


def write_skill_guidance(root: Path, platform: str) -> None:

    for name in SKILL_NAMES:

        source = ASSETS / "skills" / name / "SKILL.md"

        write(root / "skills" / name / "SKILL.md", source.read_text(encoding="utf-8"))

    write(root / "AGENTS.md", f'''# Megalodonte — {platform}


Antes de criar ou alterar interfaces, execute `megalodonte skills sync --project .`
quando o CLI estiver disponível e então leia `skills/{SKILL_NAME}/SKILL.md`.
Siga as regras comuns de composição, estado e tema; aplique as regras específicas
da plataforma indicada na skill. Se a skill ainda não estiver no catálogo do Codex,
ela continua obrigatória por esta instrução. Se o CLI não estiver instalado,
use a cópia versionada e informe que não foi possível sincronizar.''')

    with (root / "AGENTS.md").open("a", encoding="utf-8") as stream:

        stream.write("\n\nPara investigação, implementação e validação de mudanças, leia `skills/criterioso/SKILL.md`.\n")




SKILL_README = f'''


## Skills para agentes


Este projeto inclui [`skills/{SKILL_NAME}/SKILL.md`](skills/{SKILL_NAME}/SKILL.md)
para interface e [`skills/criterioso/SKILL.md`](skills/criterioso/SKILL.md)
para investigação e entrega de mudanças.
O `AGENTS.md` exige que agentes leiam as skills pertinentes; isso
funciona mesmo sem instalá-las no catálogo. Para usá-las no Codex e no Claude
Code, execute na raiz do projeto:


```sh
megalodonte skills install --project .
```


O comando cria vínculos para as duas skills em `~/.codex/skills` (ou
`$CODEX_HOME/skills`) e em `~/.claude/skills` (ou `$CLAUDE_CONFIG_DIR/skills`),
sem duplicar os arquivos. Se um nome já apontar para outro lugar, nada é alterado.
Use `$criterioso` e `${SKILL_NAME}` no Codex, ou `/criterioso` e
`/{SKILL_NAME}` no Claude Code. Inicie uma nova conversa se elas não aparecerem.


Após atualizar o Megalodonte CLI, sincronize as versões
mais recentes com:


```sh
megalodonte skills sync --project .
```


O projeto mantém cópias versionadas; a instalação nos dois agentes acompanha as
alterações dessas cópias automaticamente.
'''




def find_workspace(start: Path) -> Path | None:

    for candidate in (start, *start.parents):

        if (candidate / "workspace.toml").is_file() and (candidate / "framework").is_dir():

            return candidate

    return None




def workflow(name: str, dependencies: str) -> str:

    return f'''name: Package installers
on:

  workflow_dispatch:

  push:

    tags: ['v*']
permissions:

  contents: write
concurrency:

  group: ${{{{ github.workflow }}}}-${{{{ github.ref }}}}

  cancel-in-progress: false
jobs:

  package:

    uses: eliezer-dev-software-enginner/megalodonte-packaging/.github/workflows/package-javafx.yml@main

    with:

      project-directory: .

      artifact-name: {name}

      dependencies: '{dependencies}'

      release: true

      smoke-test: true
'''




def write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content.rstrip() + "\n", encoding="utf-8")




def create(name: str, display_name: str, output_root: Path,
           workspace: Path | None = None, platform: str = "desktop", min_sdk: int = 35,
           maven_local: bool = False) -> Path:

    if not re.fullmatch(r"[a-z][a-z0-9]*(?:-[a-z0-9]+)*", name):

        raise ValueError("Name must be lowercase kebab-case, for example my-app")

    if platform not in {"desktop", "android", "roku"}:

        raise ValueError("Platform must be desktop, android or roku")

    if not display_name.strip() or any(char in display_name for char in '\n\r"'):

        raise ValueError("Display name must be nonempty and contain no quotes or newlines")

    quoted_title = json.dumps(display_name, ensure_ascii=False)
    store_identity = "Example." + re.sub(r"[^A-Za-z0-9]", "", name.title())[:42]

    output_root = output_root.resolve()
    workspace = workspace.resolve() if workspace else find_workspace(output_root)

    if platform == "android":

        if not 25 <= min_sdk <= 35:

            raise ValueError("Android min SDK must be between 25 and 35")

        return create_android(name, display_name, output_root, workspace, min_sdk, maven_local)

    if min_sdk != 35:

        raise ValueError("--min-sdk applies only to Android projects")

    if platform == "roku":

        return create_roku(name, display_name, output_root, workspace, maven_local)

    destination = output_root / name

    if destination.exists():

        raise FileExistsError(f"Project already exists: {destination}")
    output_root.mkdir(parents=True, exist_ok=True)

    package = name.replace("-", "_")

    main_class = f"{package}.Main"

    if maven_local:
        repositories = "mavenLocal(); mavenCentral()"
        dependency_note = ("As bibliotecas Megalodonte são resolvidas do Maven Local. "
                           "Publique os artefatos do ecossistema antes do primeiro build.")
        dependencies = f'''implementation("megalodonte:megalodonte-components-desktop:{LOCAL_VERSIONS["megalodonte-components-desktop"]}")
    implementation("megalodonte:megalodonte-base-desktop:{LOCAL_VERSIONS["megalodonte-base-desktop"]}")
    implementation("megalodonte:megalodonte-theme:{LOCAL_VERSIONS["megalodonte-theme"]}")'''
    else:
        repositories = 'mavenCentral(); maven { url = uri("https://jitpack.io") }'
        dependency_note = ("As bibliotecas Megalodonte são resolvidas do JitPack em versões "
                           "fixadas por biblioteca; não é necessário publicá-las no Maven Local.")
        dependencies = f'''implementation("com.github.{JITPACK_OWNER}:megalodonte-components:{JITPACK_VERSIONS["megalodonte-components"]}") {{ exclude(group = "megalodonte") }}
    implementation("com.github.{JITPACK_OWNER}:megalodonte-base:{JITPACK_VERSIONS["megalodonte-base"]}") {{ exclude(group = "megalodonte") }}
    implementation("com.github.{JITPACK_OWNER}:megalodonte-theme:{JITPACK_VERSIONS["megalodonte-theme"]}") {{ exclude(group = "megalodonte") }}
    implementation("com.github.{JITPACK_OWNER}:megalodonte-core:{JITPACK_VERSIONS["megalodonte-core"]}")'''

    with tempfile.TemporaryDirectory(prefix="megalodonte-new-", dir=output_root) as temporary:

        root = Path(temporary)

        write(root / "settings.gradle.kts", f'rootProject.name = "{name}"')

        write(root / "build.gradle.kts", f'''plugins {{

    application

    id("org.openjfx.javafxplugin") version "0.1.0"
}}
group = "megalodonte"
version = providers.gradleProperty("appVersion").get()
repositories {{ {repositories} }}
java {{ toolchain {{ languageVersion.set(JavaLanguageVersion.of(25)) }} }}
javafx {{ version = "25.0.1"; modules("javafx.controls", "javafx.graphics") }}
dependencies {{

    {dependencies}

    testImplementation(platform("org.junit:junit-bom:5.10.0"))

    testImplementation("org.junit.jupiter:junit-jupiter")

    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}}
application {{

    mainClass.set("{main_class}")

    applicationDefaultJvmArgs = listOf("--enable-native-access=ALL-UNNAMED")
}}
tasks.test {{ useJUnitPlatform() }}
tasks.withType<JavaCompile>().configureEach {{ options.encoding = "UTF-8" }}''')

        write(root / "packaging.toml", f'''schema_version = 1


[app]
name = {quoted_title}
main_class = "{main_class}"
icon_linux = "src/main/resources/icon.png"


[build]
mode = "distribution"
tasks = ["installDist"]
jar = "build/install/{name}/lib/{name}-{{version}}.jar"


[javafx]
version = "25.0.1"


[runtime]
modules = ["javafx.controls", "java.logging", "java.xml", "jdk.charsets"]
exclude_natives = ["libjfxwebkit.so", "libjfxmedia.so", "jfxwebkit.dll"]


[linux]
package_name = "{name}"
menu_group = "Office"


# microsoft store - Product identity:
[microsoft_store]
identity_name = "{store_identity}"
publisher = "CN=00000000-0000-0000-0000-000000000000"
publisher_display_name = "Example Company"
language = "pt-BR"''')

        write(root / "gradle.properties", "appVersion=0.1.0")

        write(root / ".gitignore", ".gradle/\nbuild/\ndist/\n.packaging/\n.idea/\n*.iml\nstatic/windows/*/")

        write(root / "static/README.md", '''# Bases de empacotamento

Esta pasta guarda builds nativas usadas como base para empacotar em outro sistema
operacional. Os binários não são versionados; entra no Git apenas este arquivo.

## Windows

O fluxo MSIX reaproveita um app-image gerado pelo `jpackage` no Windows: a pasta
que contém `app/`, `runtime/` e `<Aplicativo>.exe`.

1. Coloque a base em `static/windows/<base>/`. Nomeie pela combinação de runtime,
   por exemplo `jdk25-javafx25.0.1`, e não pela versão do aplicativo: o payload em
   `app/` é substituído a cada release.
2. Gere o MSIX a partir da raiz do projeto:

   ```sh
   python3 scripts/package.py build msix \\
     --app-image static/windows/jdk25-javafx25.0.1 \\
     --refresh-app
   ```

`--refresh-app` recompila os JARs, substitui `app/`, regrava o `.cfg` e mantém
`runtime/` e o executável da base. O comando recusa uma base cujo Java major não
coincida com o JDK local ou cujo runtime não tenha `javafx.controls`.

Quando o JDK ou o JavaFX mudar, crie outra base em `static/windows/`; o runtime
é justamente o que não é reconstruído fora do Windows.

Para obter a base a partir de um MSI de release no Linux:

```sh
msiextract -C /tmp/minastex-base caminho/do/Aplicativo-X.Y.Z.msi
mv "/tmp/minastex-base/Aplicativo" static/windows/<base>
```

O primeiro app-image de um aplicativo novo precisa ser gerado no Windows ou no CI;
`--refresh-app` só acelera os releases seguintes.''')

        (root / "src/main/resources").mkdir(parents=True, exist_ok=True)

        (root / "docs/images").mkdir(parents=True, exist_ok=True)

        shutil.copy2(ASSETS / "starter-icon.png", root / "src/main/resources/icon.png")

        shutil.copy2(ASSETS / "starter-icon.png", root / "docs/images/megalodonte-logo.png")


        write(root / f"src/main/java/{package}/Main.java", f'''package {package};

import megalodonte.application.MegalodonteApp;
import megalodonte.application.MegalodonteApplication;
import megalodonte.base.theme.ThemeManager;
import megalodonte.theme.DefaultTheme;

public final class Main {{

    public static final class AppHost extends MegalodonteApplication {{}}

    static void main(String[] args) {{

        ThemeManager.setTheme(new DefaultTheme());
        MegalodonteApp.appName({quoted_title});
        MegalodonteApp.appIcon("/icon.png");
        MegalodonteApp.run(AppHost.class, args, context -> context.useView(new HomeScreen()));
    }}
}}''')

        write(root / f"src/main/java/{package}/HomeScreen.java", f'''package {package};

import megalodonte.base.components.Component;
import megalodonte.base.components.ScreenComponent;
import megalodonte.components.Text;
import megalodonte.components.layout_components.Container;
import megalodonte.props.ContainerProps;
import megalodonte.props.TextProps;

public final class HomeScreen implements ScreenComponent {{

    @Override public Component render() {{

        return new Container(new ContainerProps().paddingAll(28).fillWidth()).children(
                new Text({quoted_title}, new TextProps().fontSize(28))
        );
    }}
}}''')

        icon_help = '''No Linux, o ícone no dock pode depender do `WM_CLASS` da janela e da entrada `.desktop`, além do PNG da janela. Este projeto nativo já configura `MegalodonteApp.appName(...)`, `MegalodonteApp.appIcon("/icon.png")` e um `AppHost` exclusivo em `Main.java`. Substitua `src/main/resources/icon.png` pelo ícone desejado e mantenha o mesmo caminho em `packaging.toml`. Ao atualizar o ícone ou o host, reconstrua e reinicie a aplicação; para uma versão instalada, reconstrua e reinstale o pacote.


O padrão de inicialização é:


```java
import megalodonte.application.MegalodonteApp;
import megalodonte.application.MegalodonteApplication;
import megalodonte.base.theme.ThemeManager;


public final class Main {

    public static final class AppHost extends MegalodonteApplication {}



    static void main(String[] args) {

        ThemeManager.setTheme(new MyTheme());

        MegalodonteApp.appName("Minha aplicação");

        MegalodonteApp.appIcon("/icon.png");

        MegalodonteApp.run(AppHost.class, args, context -> {

            context.javafxStage().setMinWidth(980);

            context.javafxStage().setMinHeight(650);

            context.useView(new HomeScreen(), 1260, 780);

        });

    }
}
```


`MyTheme` e `HomeScreen` representam o tema e a tela do projeto; substitua-os pelas classes existentes. Mantenha qualquer outra inicialização necessária.


Em sessões X11, `xprop WM_CLASS` e um clique na janela mostram a classe real. Compare-a com `StartupWMClass` em `~/.local/share/applications/` e na entrada do aplicativo instalado. O framework cria uma entrada de desenvolvimento com o nome da aplicação e um arquivo de ícone cujo nome inclui um hash do conteúdo; confira se a entrada aponta para o PNG esperado. O dock pode aplicar regras próprias e o diagnóstico no Wayland pode ser diferente.'''

        write(root / "docs/images/live-reload.svg",

              ASSETS.joinpath("live-reload-architecture-pt.svg").read_text(encoding="utf-8"))

        write(root / "README.md", f'''<p align="center">

  <img src="docs/images/megalodonte-logo.png" width="180" alt="Megalodonte logo">
</p>


# {display_name}


Aplicação desktop Megalodonte com interface nativa. Este projeto inicial mostra uma tela nativa e serve como ponto de partida para a interface e as regras da aplicação.


## Executar


Requer JDK 25 e ambiente gráfico. Na raiz do repositório:

{dependency_note}


```sh
./gradlew test
./gradlew run
```


## Live reload


Para telas Java nativas, execute `megalodonte dev --project .` com o CLI e as
bibliotecas core/base atualizados (e reactivity, se usada). O build ocorre numa
área temporária. O primeiro envio ao mundo de compilação registra o manifesto do
projeto; os seguintes enviam deltas de arquivos, tokens e símbolos. Recursos são
armazenados por hash fora do JSON. Alterações em `.env` exigem reiniciar a sessão
e seu conteúdo não é gravado no protocolo. Mudanças compatíveis atualizam as janelas gerenciadas mantendo
o estado das telas. Erros de compilação conservam a versão em execução.
Mudanças estruturais (incluindo novos métodos `static`, campos, classes e assinaturas)
ou de dependências reiniciam automaticamente o processo da aplicação para aplicar a
geração compilada; nesse fallback, as janelas gerenciadas recriadas pelo startup
recuperam posição, tamanho, modo e intenção de foco, mas o estado em memória é
perdido. A ordem exata entre janelas de outros aplicativos depende do sistema
operacional e não é garantida pelo JavaFX. Use `--no-restart-on-incompatible` para manter a versão anterior ativa,
`--offline` para dependências já disponíveis no cache e Ctrl+C para
encerrar. 
Veja os [limites e exemplos do live reload](https://github.com/eliezer-dev-software-enginner/megalodonte-base/blob/main/docs/LIVE_RELOAD.md).


![Funcionamento do live reload](docs/images/live-reload.svg)


Há também um hospedeiro nativo experimental para workers Java que implementam
explicitamente `NativeWorker.Application`: `megalodonte dev --native-host
--worker-main seu.pacote.WorkerMain` (em uma única linha). Ele mantém as janelas
ao substituir o processo do worker. Não adapta automaticamente o `Main` gerado
ou os componentes existentes. Consulte a [API e as limitações](https://github.com/eliezer-dev-software-enginner/megalodonte-base/blob/main/docs/NATIVE_MESSAGING.md).
Esse protótipo é separado da mensageria incremental entre projeto e compilador.


## Ícone no Linux


{icon_help}


## Releasing


Os instaladores não são gerados pelo Gradle nem pelo CLI: AppImage, DEB, MSI e MSIX
vêm da biblioteca separada
[`megalodonte-packaging`](https://github.com/eliezer-dev-software-enginner/megalodonte-packaging#readme),
que lê o `packaging.toml` deste projeto e executa `jdeps`, `jlink` e `jpackage`.
Dentro do workspace `megalodonte-world`, o `scripts/package.py` carrega a biblioteca
de `framework/megalodonte-packaging/src` e não exige instalação. Fora dele, aponte
`MEGALODONTE_PACKAGING_HOME` para o checkout ou instale o comando uma vez com pipx:


```sh
pipx install --editable /caminho/para/megalodonte-packaging
```


Não use `python -m pip install` no Python do sistema: no Debian e no Ubuntu ele
falha com `externally-managed-environment`. Na raiz do projeto:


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


O MSIX exige a seção `[microsoft_store]` no `packaging.toml`, com a identidade do
produto usada no `AppxManifest.xml`; o CLI gera valores fictícios que devem ser
substituídos antes de publicar.


Para reaproveitar um app-image Windows já gerado, mantenha-o em
`static/windows/<base>/`, fora do Git, e rode:


```sh
python3 scripts/package.py build msix \\
  --app-image static/windows/<base> \\
  --refresh-app
```


A convenção e as validações estão em [`static/README.md`](static/README.md).


`show` mostra a configuração resolvida sem ler credenciais, `--dry-run` imprime os
comandos sem construir, `--skip-build` reaproveita a saída do Gradle e
`--smoke-test` abre o runtime gerado por alguns instantes. Os artefatos vão para
`dist/`, e gerar um formato preserva os demais. `build flatpak` também existe, mas
exige um manifesto declarado no `packaging.toml`.


O empacotamento roda no sistema de destino, sem cross-packaging: Linux gera
AppImage e DEB, Windows gera MSI com o WiX Toolset e MSIX com `makeappx` (Windows
SDK) ou `makemsix`. Para empacotar um app-image Windows já gerado no Linux, use
`build msix --app-image DIR`; isso não compila o runtime para Windows. Cada build
exige JDK com JMODs e um SDK JavaFX compatível com o `packaging.toml`, configurado
em `javafx.sdk` ou `JAVAFX_MODULES_HOME` (não `JAVAFX_MODULES`). AppImage também
requer `appimagetool`, DEB requer `fakeroot` e Flatpak requer `flatpak` e
`flatpak-builder`.


O workflow `.github/workflows/package.yml` chama o workflow compartilhado do
`megalodonte-packaging` para gerar e anexar AppImage, DEB, MSI e MSIX a uma release
do GitHub em tags `v*` ou por execução manual; a tag precisa corresponder à versão
do `packaging.toml`. Configure um remoto do GitHub e `contents: write` antes de
enviar a tag.


## JavaFX: quando preciso instalar os módulos?


Para `./gradlew run` e `megalodonte dev`, não é necessário instalar um SDK
JavaFX manualmente. O plugin OpenJFX do Gradle resolve a versão e os artefatos
nativos da plataforma; o CLI monta o module path automaticamente no live reload.
O primeiro build requer acesso aos repositórios configurados, salvo quando as
dependências já estiverem no cache. `--offline` depende desse cache.


Para *construir* AppImage, DEB ou MSI com `jlink`/`jpackage`, forneça o SDK
JavaFX completo por `javafx.sdk` no `packaging.toml` ou por
`JAVAFX_MODULES_HOME` (não `JAVAFX_MODULES`). Quem apenas executa o aplicativo já
empacotado não precisa dessa variável: o runtime gerado já contém os módulos.


## Código


A tela inicial está em `src/main/`.{SKILL_README}''')

        write_skill_guidance(root, "desktop")
        write_intellectual_property(root)

        for item in ("gradlew", "gradlew.bat"):

            shutil.copy2(ASSETS / item, root / item)

        shutil.copytree(ASSETS / "gradle/wrapper", root / "gradle/wrapper")

        (root / "scripts").mkdir()

        shutil.copy2(ASSETS / "package.py", root / "scripts/package.py")

        write(root / ".github/workflows/package.yml", workflow(name, ""))

        root.rename(destination)

    subprocess.run(["git", "init", "-q", "-b", "main", str(destination)], check=True)

    if workspace and output_root == (workspace / "applications").resolve():

        manifest = workspace / "workspace.toml"

        with manifest.open("a", encoding="utf-8") as stream:

            stream.write(f'\n[[repositories]]\npath = "applications/{name}"\nlocal_only = true\n')

    return destination




def create_android(name: str, display_name: str, output_root: Path,
           workspace: Path | None, min_sdk: int, maven_local: bool) -> Path:

    """Generate an Android client against the framework's Android bridge sources."""

    destination = output_root / name

    if destination.exists():

        raise FileExistsError(f"Project already exists: {destination}")
    output_root.mkdir(parents=True, exist_ok=True)

    package = "megalodonte.app." + name.replace("-", "_")

    package_path = package.replace(".", "/")

    java_title = json.dumps(display_name, ensure_ascii=False)

    xml_title = escape(display_name, {'"': '&quot;'})

    if maven_local:
        repositories = "google(); mavenLocal(); mavenCentral()"
        dependency_note = ("This project resolves Megalodonte libraries from Maven Local. "
                           "Publish the ecosystem artifacts before the first build.")
        dependencies = f'''implementation("megalodonte:megalodonte-base-android:{LOCAL_VERSIONS["megalodonte-base-android"]}")
    implementation("megalodonte:megalodonte-bridge-android:{LOCAL_VERSIONS["megalodonte-bridge-android"]}")
    implementation("megalodonte:megalodonte-theme:{LOCAL_VERSIONS["megalodonte-theme"]}")'''
    else:
        repositories = 'google(); mavenCentral(); maven { url = uri("https://jitpack.io") }'
        dependency_note = ("This project resolves Megalodonte libraries from JitPack at "
                           "versions pinned per library; no local publication is required.")
        android_group = f"com.github.{JITPACK_OWNER}.megalodonte-android"
        dependencies = f'''implementation("{android_group}:megalodonte-base-android:{JITPACK_VERSIONS["megalodonte-base-android"]}") {{ exclude(group = "megalodonte") }}
    implementation("{android_group}:megalodonte-bridge-android:{JITPACK_VERSIONS["megalodonte-bridge-android"]}") {{ exclude(group = "megalodonte") }}
    implementation("com.github.{JITPACK_OWNER}:megalodonte-theme:{JITPACK_VERSIONS["megalodonte-theme"]}") {{ exclude(group = "megalodonte") }}
    implementation("com.github.{JITPACK_OWNER}:megalodonte-core:{JITPACK_VERSIONS["megalodonte-core"]}")'''

    with tempfile.TemporaryDirectory(prefix="megalodonte-new-", dir=output_root) as temporary:

        root = Path(temporary)

        write(root / "settings.gradle.kts", f'''pluginManagement {{ repositories {{ google(); mavenCentral(); gradlePluginPortal() }} }}
dependencyResolutionManagement {{ repositories {{ {repositories} }} }}
rootProject.name = "{name}"
include(":app")''')

        write(root / "build.gradle.kts", f'''plugins {{

    id("com.android.application") version "{ANDROID_GRADLE_PLUGIN_VERSION}" apply false

    id("com.android.library") version "{ANDROID_GRADLE_PLUGIN_VERSION}" apply false
}}''')

        write(root / "app/build.gradle.kts", f'''plugins {{ id("com.android.application") }}
android {{

    namespace = "{package}"

    compileSdk = 35

    defaultConfig {{

        applicationId = "{package}"

        minSdk = {min_sdk}

        targetSdk = 35

        versionCode = 1

        versionName = "0.1.0"

    }}

    compileOptions {{

        sourceCompatibility = JavaVersion.VERSION_17

        targetCompatibility = JavaVersion.VERSION_17

        isCoreLibraryDesugaringEnabled = true

    }}
}}
dependencies {{

    {dependencies}

    coreLibraryDesugaring("com.android.tools:desugar_jdk_libs:2.1.5")
}}
val verifyAndroidDependencies = tasks.register("verifyAndroidDependencies") {{

    doLast {{

        configurations.getByName("debugRuntimeClasspath").incoming.resolutionResult.allComponents.forEach {{ component ->

            val module = component.moduleVersion ?: return@forEach

            check(module.group != "org.openjfx") {{ "JavaFX must not be packaged in Android: $module" }}

        }}

    }}
}}
tasks.named("check") {{ dependsOn(verifyAndroidDependencies) }}''')

        write(root / "gradle.properties", "org.gradle.jvmargs=-Xmx2048m -Dfile.encoding=UTF-8\nandroid.useAndroidX=true")

        write(root / ".gitignore", ".gradle/\nbuild/\napp/build/\nlocal.properties\n.idea/\n*.iml")

        write(root / "app/src/main/AndroidManifest.xml", f'''<manifest xmlns:android="http://schemas.android.com/apk/res/android">

    <application android:label="{xml_title}" android:icon="@drawable/ic_megalodonte"

        android:theme="@style/Theme.App" android:supportsRtl="true">

        <activity android:name="{package}.MainActivity" android:exported="true">

            <intent-filter>

                <action android:name="android.intent.action.MAIN" />

                <category android:name="android.intent.category.LAUNCHER" />

            </intent-filter>

        </activity>

    </application>
</manifest>''')

        # Light window theme with dark status and navigation bar icons: on Android 15 the bars sit
        # over the white window background, where the default light icons would disappear.
        write(root / "app/src/main/res/values/themes.xml", '''<?xml version="1.0" encoding="utf-8"?>
<resources>
    <!-- Light window without an action bar; the status bar and navigation bar icons are dark
         so they show over the white background. -->
    <style name="Theme.App" parent="@android:style/Theme.Material.Light.NoActionBar">
        <item name="android:windowLightStatusBar">true</item>
        <item name="android:windowLightNavigationBar">true</item>
        <item name="android:navigationBarColor">@android:color/white</item>
    </style>
</resources>''')

        (root / "app/src/main/res/drawable").mkdir(parents=True, exist_ok=True)

        (root / "docs/images").mkdir(parents=True, exist_ok=True)

        shutil.copy2(ASSETS / "starter-icon.png", root / "app/src/main/res/drawable/ic_megalodonte.png")

        shutil.copy2(ASSETS / "starter-icon.png", root / "docs/images/megalodonte-logo.png")

        java = root / "app/src/main/java" / package_path


        write(java / "MainActivity.java", f'''package {package};

import megalodonte.android.bridge.MegalodonteActivity;
import megalodonte.application.MegalodonteApp;
import megalodonte.base.theme.ThemeManager;
import megalodonte.theme.DefaultTheme;

public final class MainActivity extends MegalodonteActivity {{

    @Override protected void main() {{

        ThemeManager.setTheme(new DefaultTheme());
        MegalodonteApp.run(context -> context.useView(new HomeScreen()));
    }}
}}''')

        write(java / "HomeScreen.java", f'''package {package};

import megalodonte.base.components.Component;
import megalodonte.base.components.ScreenComponent;
import megalodonte.components.Text;
import megalodonte.components.layout_components.Container;
import megalodonte.props.ContainerProps;
import megalodonte.props.TextProps;

public final class HomeScreen implements ScreenComponent {{

    @Override public Component render() {{

        return new Container(new ContainerProps().paddingAll(24).fillWidth()).children(
                new Text({java_title}, new TextProps().fontSize(28))
        );
    }}
}}''')

        for item in ("gradlew", "gradlew.bat"):

            shutil.copy2(ASSETS / item, root / item)

        shutil.copytree(ASSETS / "gradle/wrapper", root / "gradle/wrapper")

        android_wrapper = (root / "gradle/wrapper/gradle-wrapper.properties")
        write(android_wrapper, android_wrapper.read_text(encoding="utf-8").replace(
            "gradle-9.2.0-bin.zip", f"gradle-{ANDROID_GRADLE_VERSION}-bin.zip"))

        write(root / "README.md", f'''<p align="center">

  <img src="docs/images/megalodonte-logo.png" width="180" alt="Megalodonte logo">
</p>


# {display_name}


Megalodonte Android application using native Java UI. It supports Android API {min_sdk} and later, and targets API 35.
Its screen uses Megalodonte components.
The [Android client API](https://github.com/eliezer-dev-software-enginner/megalodonte-android/blob/main/docs/CLIENT_API.md)
documents native screens, reactive state and lists, and `UI.runOnUi` for work that
returns from background threads.

Install JDK 17 and Android SDK Platform 35. Android projects use AGP
{ANDROID_GRADLE_PLUGIN_VERSION} with Gradle {ANDROID_GRADLE_VERSION}; configure
Android Studio's Gradle JDK as 17. Then run:

{dependency_note}


```sh
./gradlew :app:assembleDebug :app:lintDebug
```


The APK is `app/build/outputs/apk/debug/app-debug.apk`. Open this directory in
Android Studio to run on a compatible device or emulator. If its editor shows
an import or constructor error while Gradle builds successfully, use **Sync
Project with Gradle Files** to refresh the local framework modules.

To build, install, and launch on an authorized USB device, then repeat after
source changes, run `megalodonte dev --android-hot` from this directory. If
several ADB devices are connected, add `--device SERIAL`. Configure the Android
SDK through `ANDROID_HOME` or `sdk.dir` in `local.properties`; install its
platform tools and build tools. Press Ctrl+C to stop watching.{SKILL_README}''')

        write_skill_guidance(root, "android")
        write_intellectual_property(root)

        write(root / ".github/workflows/android.yml", '''name: Build Android APK
on:

  workflow_dispatch:

  push:

    branches: [main]
jobs:

  apk:

    runs-on: ubuntu-latest

    steps:

      - uses: actions/checkout@v4

      - uses: actions/setup-java@v4

        with:

          distribution: temurin

          java-version: '17'

      - uses: android-actions/setup-android@v4

      - run: sdkmanager "platforms;android-35" "build-tools;36.0.0"

      - run: ./gradlew :app:assembleDebug :app:lintDebug :app:check

      - uses: actions/upload-artifact@v4

        with:

          name: android-debug-apk

          path: app/build/outputs/apk/debug/*.apk''')

        root.rename(destination)

    subprocess.run(["git", "init", "-q", "-b", "main", str(destination)], check=True)

    if workspace and output_root == (workspace / "applications").resolve():

        with (workspace / "workspace.toml").open("a", encoding="utf-8") as stream:

            stream.write(f'\n[[repositories]]\npath = "applications/{name}"\nlocal_only = true\n')

    return destination




def create_roku(name: str, display_name: str, output_root: Path,
           workspace: Path | None, maven_local: bool) -> Path:

    """Generate a Java-authored SceneGraph app and a sideloadable ZIP build."""

    destination = output_root / name

    if destination.exists():

        raise FileExistsError(f"Project already exists: {destination}")
    output_root.mkdir(parents=True, exist_ok=True)

    package = "megalodonte.app." + name.replace("-", "_")

    package_path = package.replace(".", "/")

    java_title = json.dumps(display_name, ensure_ascii=False)

    if maven_local:
        repositories = "mavenLocal(); mavenCentral()"
        dependency_note = ("Requer que `megalodonte-roku` tenha sido publicado no Maven "
                           "Local antes do primeiro build.")
        dependency = f"megalodonte:megalodonte-roku:{LOCAL_VERSIONS['megalodonte-roku']}"
    else:
        repositories = 'mavenCentral(); maven { url = uri("https://jitpack.io") }'
        roku_version = JITPACK_VERSIONS["megalodonte-roku"]
        dependency_note = (f"A biblioteca `megalodonte-roku` é resolvida do JitPack na "
                           f"versão `{roku_version}`; não é necessário cloná-la.")
        dependency = f"com.github.{JITPACK_OWNER}:megalodonte-roku:{roku_version}"

    with tempfile.TemporaryDirectory(prefix="megalodonte-new-", dir=output_root) as temporary:

        root = Path(temporary)

        write(root / "settings.gradle.kts", f'rootProject.name = "{name}"')

        write(root / "build.gradle.kts", f'''plugins {{ java }}
group = "megalodonte.app"
version = "0.1.0"
repositories {{ {repositories} }}
java {{ toolchain {{ languageVersion.set(JavaLanguageVersion.of(25)) }} }}
dependencies {{ implementation("{dependency}") }}
tasks.register<JavaExec>("packageRoku") {{

    group = "distribution"

    description = "Generate a Roku sideload ZIP from the Java screen"

    classpath = sourceSets.main.get().runtimeClasspath

    mainClass.set("megalodonte.roku.RokuExporter")

    args("{package}.HomeScreen", {java_title}, "build/roku/{name}.zip")
}}''')

        write(root / f"src/main/java/{package_path}/HomeScreen.java", f'''package {package};

import java.util.List;
import megalodonte.application.Router;
import megalodonte.components.Button;
import megalodonte.components.Counter;
import megalodonte.components.Text;
import megalodonte.roku.RokuScene;
import megalodonte.roku.RokuScreen;
import megalodonte.theme.Theme;

public final class HomeScreen implements RokuScreen {{

    @Override public Theme theme() {{

        return new Theme("0x142536FF", "0x7CE0D6FF", "0xFFFFFFFF", "0x31566EFF", "0x237E9DFF");
    }}

    @Override public RokuScene render() {{

        return new RokuScene("home", {java_title},
                "Use as setas e OK do controle remoto para navegar.",
                new Text("Feito com Megalodonte", 100, 100, 800, 70),
                new Button("Sobre o projeto", "about"),
                new Button("Contador reativo", "counter")
        );
    }}

    @Override public List<RokuScene> pages() {{

        return new Router().route(render())
                .route(new RokuScene("about", "Criado em Java",
                        "O build Megalodonte gerou esta tela nativa SceneGraph.",
                        new Button("Voltar ao início", "home")))
                .route(new RokuScene("counter", "Estado na Roku",
                        "Pressione OK para mudar o valor sem reiniciar o aplicativo.",
                        new Counter("Cliques", 0), Button.increment("Incrementar"),
                        new Button("Voltar ao início", "home"))).pages();
    }}
}}''')

        (root / "src/main/resources").mkdir(parents=True, exist_ok=True)

        (root / "docs/images").mkdir(parents=True, exist_ok=True)

        shutil.copy2(ASSETS / "starter-icon.png", root / "src/main/resources/icon.png")

        shutil.copy2(ASSETS / "starter-icon.png", root / "docs/images/megalodonte-logo.png")

        write(root / "README.md", f'''<p align="center">

  <img src="docs/images/megalodonte-logo.png" width="180" alt="Megalodonte logo">
</p>


# {display_name}


A Megalodonte Roku example authored in Java. The Java screen runs **at build time**;
the output is native Roku SceneGraph XML and BrightScript, not a JVM on the TV.
It has Home, About, and Counter routes. Up/Down selects a button, OK activates
it, and Back returns to the previous page. The counter label updates at runtime.


Requires JDK 25. {dependency_note}


```sh
./gradlew packageRoku
```


Upload `build/roku/{name}.zip` in your Roku's Development Application Installer.
Enable developer mode first, open the device URL in a browser, and sign in as
`rokudev` with your developer password. The ZIP contains `manifest`, `source/`,
`components/`, and `images/` at its root. Only one sideloaded app can be installed
at a time. Edit `src/main/java/{package_path}/HomeScreen.java`, rebuild, and
upload the new ZIP to see changes.{SKILL_README}''')

        write_skill_guidance(root, "roku")
        write_intellectual_property(root)

        write(root / ".gitignore", ".gradle/\nbuild/\n.idea/\n*.iml")

        for item in ("gradlew", "gradlew.bat"):

            shutil.copy2(ASSETS / item, root / item)

        shutil.copytree(ASSETS / "gradle/wrapper", root / "gradle/wrapper")

        write(root / ".github/workflows/roku.yml", '''name: Build Roku ZIP
on: [push, workflow_dispatch]
jobs:

  build:

    runs-on: ubuntu-latest

    steps:

      - uses: actions/checkout@v4

      - uses: actions/setup-java@v4

        with:

          distribution: temurin

          java-version: '25'

      - run: ./gradlew packageRoku

      - uses: actions/upload-artifact@v4

        with:

          name: roku-sideload-zip

          path: build/roku/*.zip''')

        root.rename(destination)

    subprocess.run(["git", "init", "-q", "-b", "main", str(destination)], check=True)

    if workspace and output_root == (workspace / "applications").resolve():

        with (workspace / "workspace.toml").open("a", encoding="utf-8") as stream:

            stream.write(f'\n[[repositories]]\npath = "applications/{name}"\nlocal_only = true\n')

    return destination




def main() -> None:

    if len(sys.argv) >= 2 and sys.argv[1] == "dev":

        from .dev import main as develop

        raise SystemExit(develop(sys.argv[2:]))

    if len(sys.argv) >= 2 and sys.argv[1] == "skills":

        skills_parser = argparse.ArgumentParser(description="Manage bundled Megalodonte skills")

        skills_parser.add_argument("skills", choices=("skills",))

        skills_parser.add_argument("action", choices=("sync", "install"))

        skills_parser.add_argument("--project", type=Path, default=Path.cwd())

        skills_args = skills_parser.parse_args()

        try:

            if skills_args.action == "sync":
                print(sync_skills(skills_args.project))
            else:
                for link in install_skills(skills_args.project):
                    print(link)

        except (ValueError, FileExistsError, OSError) as error:

            skills_parser.exit(1, f"Skill operation failed: {error}\n")

        return

    parser = argparse.ArgumentParser(description=__doc__)

    parser.add_argument("name", help="Lowercase project name, for example my-app")


    parser.add_argument("--platform", choices=("desktop", "android", "roku"), default="desktop")

    parser.add_argument("--min-sdk", type=int, default=35, help="Minimum Android API level (25–35; default 35)")

    parser.add_argument("--display-name", help="Window and installer name (default: project name)")

    parser.add_argument("--output-root", type=Path, default=Path.cwd())

    parser.add_argument("--workspace", type=Path, help="Megalodonte workspace root for project registration")

    parser.add_argument("--mavenLocal", dest="maven_local", action="store_true",
                        help="Resolve Megalodonte libraries previously published to Maven Local")

    args = parser.parse_args()

    try:

        print(create(args.name, args.display_name or args.name,

                     args.output_root, args.workspace, args.platform, args.min_sdk,
                     args.maven_local))

    except (ValueError, FileExistsError, subprocess.CalledProcessError) as error:

        parser.exit(1, f"Project creation failed: {error}\n")




if __name__ == "__main__":

    main()
