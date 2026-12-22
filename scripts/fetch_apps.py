#!/usr/bin/env python3
import os
import shutil
import subprocess
from pathlib import Path

files = []
for raw in Path("apps.txt").read_text(encoding="utf-8").splitlines():
    line = raw.strip()
    if not line or line.startswith("#"):
        continue
    name, url, manifest = line.split()
    source = Path("sources") / name
    shutil.rmtree(source, ignore_errors=True)
    subprocess.run(["git", "clone", "--quiet", url, source], check=True)
    tag = subprocess.run(
        ["git", "-C", source, "describe", "--tags", "--abbrev=0"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()
    subprocess.run(["git", "-C", source, "checkout", "--quiet", tag], check=True)
    files.append((source / manifest).as_posix())

with Path(os.environ["GITHUB_OUTPUT"]).open("a", encoding="utf-8") as handle:
    handle.write("files<<EOF\n" + "\n".join(files) + "\nEOF\n")
