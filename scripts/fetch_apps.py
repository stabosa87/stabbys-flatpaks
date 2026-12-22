#!/usr/bin/env python3
import os
import shutil
import subprocess
import time
from pathlib import Path

env = {**os.environ, "OPENSSL_CONF": str(Path(__file__).with_name("openssl.cnf"))}

files = []
for raw in Path("apps.txt").read_text(encoding="utf-8").splitlines():
    line = raw.strip()
    if not line or line.startswith("#"):
        continue
    name, url, manifest = line.split()
    source = Path("sources") / name
    for attempt in range(3):
        shutil.rmtree(source, ignore_errors=True)
        if subprocess.run(["git", "clone", "--quiet", url, source], env=env).returncode == 0:
            break
        if attempt == 2:
            raise SystemExit(f"could not clone {url}")
        time.sleep(5)
    tag = subprocess.run(
        ["git", "-C", source, "describe", "--tags", "--abbrev=0"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()
    subprocess.run(["git", "-C", source, "checkout", "--quiet", tag], check=True)
    subprocess.run(
        ["git", "-C", source, "submodule", "update", "--init", "--recursive"],
        check=True,
        env=env,
    )
    files.append((source / manifest).as_posix())

with Path(os.environ["GITHUB_OUTPUT"]).open("a", encoding="utf-8") as handle:
    handle.write("files<<EOF\n" + "\n".join(files) + "\nEOF\n")
