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
4. `megalodonte-android` and `megalodonte-roku`;
5. `pack-utilities`;
6. `disgust-components` after every Megalodonte and Pack Utilities version it
   declares has built successfully.

Before tagging `megalodonte-android`, update the independent checkout tags in
its `jitpack.yml` when core, theme, or reactivity changes. Before releasing a
desktop library, update any JitPack dependency declared in its Gradle build.
`pack-utilities` publishes `pack-utilities` and `pack-formatters` from one tag.
`disgust-components` publishes desktop components, icons, and Android modules
from one tag, while each consumer may pin a different repository tag per module.
After every release, update the corresponding CLI entry and generate a small
consumer project to resolve the complete runtime classpath.

The tests in `tests/test_jitpack_versions.py` check that every entry is a
numeric tag, that only libraries listed in `JITPACK_UNRELEASED` keep the `0.0.0`
placeholder, and that generated desktop, Android, and Roku builds use exactly
the pinned versions. With network access, also confirm that JitPack serves every
coordinate a generated project declares:

```sh
MEGALODONTE_ONLINE_TESTS=1 PYTHONPATH=src python3 -m unittest tests.test_jitpack_versions
```

`--mavenLocal` is intentionally separate. It uses `LOCAL_VERSIONS`, preserves
the existing `megalodonte:*` coordinates, and never changes because a JitPack
tag was created.
