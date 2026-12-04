# JitPack releases

Megalodonte libraries are released independently with numeric tags such as
`0.0.0`, `0.0.1`, ..., `0.0.9`, then `0.1.0`. Creating and pushing a tag in a
library repository is the publication action; JitPack builds that immutable
revision on first request. Do not reuse a released tag.

The CLI pins each generated dependency separately in `JITPACK_VERSIONS` in
`src/megalodonte_cli/cli.py`. A library release changes only its own entry.
Android base and bridge are separate entries even though both artifacts are
built from tags in the `megalodonte-android` repository, so a generated project
may deliberately consume them from different repository revisions.

The first release order is:

1. `megalodonte-core`;
2. `megalodonte-theme` and `megalodonte-base`;
3. `megalodonte-components`, `megalodonte-reactivity`, and
   `megalodonte-router`;
4. `megalodonte-reactivity-portable`;
5. `megalodonte-android` and `megalodonte-roku`.
6. `pack-utilities`;
7. `disgust-components` after every Megalodonte and Pack Utilities version it
   declares has built successfully.

Before tagging `megalodonte-android`, update the independent checkout tags in
its `jitpack.yml` when core, theme, or reactivity changes. Before releasing a
desktop library, update any JitPack dependency declared in its Gradle build.
Before tagging `megalodonte-reactivity-portable`, update the independently
pinned reactivity tag in its `jitpack.yml`.
`pack-utilities` publishes `pack-utilities` and `pack-formatters` from one tag.
`disgust-components` publishes desktop components, icons, and Android modules
from one tag, while each consumer may pin a different repository tag per module.
After every release, update the corresponding CLI entry and generate a small
consumer project to resolve the complete runtime classpath.

`--mavenLocal` is intentionally separate. It uses `LOCAL_VERSIONS`, preserves
the existing `megalodonte:*` coordinates, and never changes because a JitPack
tag was created.
