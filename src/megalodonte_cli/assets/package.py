#!/usr/bin/env python3
"""Thin command adapter; the packaging implementation lives in the shared library."""
from pathlib import Path
import os
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parent.parent


def load_shared_library():
    override = os.environ.get("MEGALODONTE_PACKAGING_HOME")
    if override:
        candidates = [Path(override).resolve() / "src"]
    else:
        candidates = [candidate for parent in (ROOT, *ROOT.parents)
                      for candidate in (parent / "framework/megalodonte-packaging/src",)]
    source = next((p for p in candidates if (p / "megalodonte_packaging").is_dir()), None)
    if override and source is None:
        raise SystemExit("MEGALODONTE_PACKAGING_HOME does not contain the shared library")
    if source is not None:
        sys.path.insert(0, str(source))
    try:
        from megalodonte_packaging.cli import main as cli
    except ModuleNotFoundError as error:
        if error.name != "megalodonte_packaging":
            raise
        # pipx installs the library in its own environment, which this Python
        # cannot import; run the command it put on PATH instead.
        command = shutil.which("megalodonte-package")
        if command is None:
            raise SystemExit("megalodonte-packaging not found. Install it with "
                             "`pipx install --editable PATH/TO/megalodonte-packaging` "
                             "or set MEGALODONTE_PACKAGING_HOME to its checkout.") from None
        return lambda arguments: subprocess.run([command, *arguments]).returncode
    return cli


def main(arguments=None):
    return load_shared_library()(["--project", str(ROOT), *(sys.argv[1:] if arguments is None else arguments)])


if __name__ == "__main__":
    raise SystemExit(main())
