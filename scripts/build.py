#!/usr/bin/env python3
import os
import subprocess
import sys
from pathlib import Path

arch = sys.argv[1]
fingerprint = os.environ["GPG_FINGERPRINT"]
repo, build = "repo", "_build"

manifests = []
for raw in Path("apps.txt").read_text(encoding="utf-8").splitlines():
    line = raw.strip()
    if line and not line.startswith("#"):
        name, _url, manifest = line.split()
        manifests.append(f"sources/{name}/{manifest}")

subprocess.run(["flatpak", "remote-add", "--if-not-exists", "flathub",
                "https://dl.flathub.org/repo/flathub.flatpakrepo"], check=True)

builder = ["flatpak-builder", f"--arch={arch}", "--ccache", "--disable-rofiles-fuse",
           "--force-clean", f"--repo={repo}", f"--gpg-sign={fingerprint}",
           "--install-deps-from=flathub"]
for manifest in manifests:
    subprocess.run([*builder, build, manifest], check=True)

subprocess.run(["flatpak", "build-update-repo", f"--gpg-sign={fingerprint}", repo], check=True)

armored = subprocess.run(["gpg", "--batch", "--armor", "--export", fingerprint],
                         check=True, capture_output=True, text=True).stdout
gpg_key = "".join(line for line in armored.splitlines()
                  if line and not line.startswith(("-----", "=")))

lines = [
    "[Flatpak Repo]",
    "Title=stabbys-flatpaks",
    "Description=Stabosa's flatpaks",
    "Url=https://flat.stab.ing/",
    "Homepage=https://flat.stab.ing/",
    "Icon=https://raw.githubusercontent.com/stabosa87/stabbys-flatpaks/refs/heads/master/assets/favicon.png",
    f"GPGKey={gpg_key}",
]
(Path(repo) / "index.flatpakrepo").write_text("\n".join(lines) + "\n", encoding="utf-8")
