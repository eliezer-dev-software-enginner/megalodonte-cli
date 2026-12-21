"""Checks the JitPack versions the CLI pins in generated projects.

The offline tests make sure every pin is a real release tag and that generated
builds declare exactly those versions. The online test, enabled with
MEGALODONTE_ONLINE_TESTS=1, asks JitPack for every coordinate a generated
project declares, so a pin that never built fails before users hit it.
"""
from pathlib import Path
import os
import re
import tempfile
import unittest
import urllib.error
import urllib.request

from megalodonte_cli import cli as MODULE

OWNER = MODULE.JITPACK_OWNER
# A JitPack dependency in a generated build, for example
# "com.github.owner:megalodonte-core:0.0.2" or, for one module of a
# multi-module repository, "com.github.owner.megalodonte-android:megalodonte-base-android:0.0.2".
COORDINATE = re.compile(r'"(com\.github\.[^:"\s]+):([^:"\s]+):([^:"\s]+)"')
RELEASE_TAG = re.compile(r"^\d+\.\d+\.\d+$")
PLACEHOLDER = "0.0.0"


def jitpack_coordinates(build_text):
    """Returns the JitPack dependencies declared in a Gradle build.

    @param build_text contents of a generated build.gradle.kts
    @return (group, artifact, version) tuples, in declaration order
    """
    return COORDINATE.findall(build_text)


def generated_builds(root):
    """Generates one project per platform and reads the build that declares its dependencies.

    @param root empty folder that receives the generated projects
    @return platform name mapped to the text of its dependency build file
    """
    desktop = MODULE.create("pins-desktop", "Pins Desktop", root)
    android = MODULE.create("pins-android", "Pins Android", root, platform="android")
    roku = MODULE.create("pins-roku", "Pins Roku", root, platform="roku")
    return {
        "desktop": (desktop / "build.gradle.kts").read_text(),
        "android": (android / "app/build.gradle.kts").read_text(),
        "roku": (roku / "build.gradle.kts").read_text(),
    }


class JitpackVersionTests(unittest.TestCase):
    def test_every_pin_is_a_release_tag(self):
        for library, version in MODULE.JITPACK_VERSIONS.items():
            with self.subTest(library=library):
                self.assertRegex(version, RELEASE_TAG)

    def test_only_unreleased_libraries_keep_the_placeholder(self):
        placeholders = {library for library, version in MODULE.JITPACK_VERSIONS.items()
                        if version == PLACEHOLDER}
        self.assertEqual(placeholders, set(MODULE.JITPACK_UNRELEASED))
        self.assertLessEqual(set(MODULE.JITPACK_UNRELEASED), set(MODULE.JITPACK_VERSIONS))

    def test_generated_builds_use_exactly_the_pinned_versions(self):
        expected_groups = {
            "megalodonte-base-android": f"com.github.{OWNER}.megalodonte-android",
            "megalodonte-bridge-android": f"com.github.{OWNER}.megalodonte-android",
        }
        expected_artifacts = {
            "desktop": {"megalodonte-components", "megalodonte-base", "megalodonte-theme", "megalodonte-core"},
            "android": {"megalodonte-base-android", "megalodonte-bridge-android", "megalodonte-theme",
                        "megalodonte-core"},
            "roku": {"megalodonte-roku"},
        }
        with tempfile.TemporaryDirectory() as directory:
            builds = generated_builds(Path(directory))
        for platform, build in builds.items():
            coordinates = jitpack_coordinates(build)
            with self.subTest(platform=platform):
                self.assertEqual({artifact for _, artifact, _ in coordinates}, expected_artifacts[platform])
                for group, artifact, version in coordinates:
                    self.assertEqual(version, MODULE.JITPACK_VERSIONS[artifact], artifact)
                    self.assertEqual(group, expected_groups.get(artifact, f"com.github.{OWNER}"), artifact)

    def test_maven_local_builds_do_not_use_jitpack_pins(self):
        with tempfile.TemporaryDirectory() as directory:
            app = MODULE.create("pins-local", "Pins Local", Path(directory), maven_local=True)
            build = (app / "build.gradle.kts").read_text()
        self.assertEqual(jitpack_coordinates(build), [])
        self.assertIn("megalodonte:megalodonte-base-desktop:"
                      + MODULE.LOCAL_VERSIONS["megalodonte-base-desktop"], build)


@unittest.skipUnless(os.environ.get("MEGALODONTE_ONLINE_TESTS") == "1",
                     "set MEGALODONTE_ONLINE_TESTS=1 to query JitPack")
class JitpackAvailabilityTests(unittest.TestCase):
    def test_jitpack_serves_every_generated_coordinate(self):
        with tempfile.TemporaryDirectory() as directory:
            builds = generated_builds(Path(directory))
        checked = set()
        for platform, build in builds.items():
            for group, artifact, version in jitpack_coordinates(build):
                if artifact in MODULE.JITPACK_UNRELEASED or (group, artifact, version) in checked:
                    continue
                checked.add((group, artifact, version))
                # The Maven path turns the group's dots into folders:
                # com.github.owner.repo -> com/github/owner/repo.
                url = (f"https://jitpack.io/{group.replace('.', '/')}/{artifact}/{version}/"
                       f"{artifact}-{version}.pom")
                with self.subTest(platform=platform, coordinate=f"{group}:{artifact}:{version}"):
                    self.assertEqual(http_status(url), 200, url)
        self.assertTrue(checked, "no JitPack coordinate was checked")


def http_status(url):
    """Requests a URL and returns its HTTP status, following JitPack's own redirects.

    A first request can take a while because it starts the JitPack build of a tag.

    @param url address of the artifact's .pom
    @return the HTTP status code; 0 when the request fails without one
    """
    request = urllib.request.Request(url, headers={"User-Agent": "megalodonte-cli-tests"})
    try:
        with urllib.request.urlopen(request, timeout=180) as response:
            return response.status
    except urllib.error.HTTPError as error:
        return error.code
    except urllib.error.URLError:
        return 0


if __name__ == "__main__":
    unittest.main()
