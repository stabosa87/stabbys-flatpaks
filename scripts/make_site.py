#!/usr/bin/env python3
import datetime
import gzip
import os
import random
import shutil
import subprocess
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

from jinja2 import Environment, FileSystemLoader


def run(*args):
    return subprocess.run(args, check=True, capture_output=True, text=True).stdout


def text(element, tag):
    child = element.find(tag)
    return " ".join(child.text.split()) if child is not None and child.text else ""


def parse_metadata(raw):
    sections = {}
    section = ""
    for line in raw.splitlines():
        line = line.strip()
        if not line:
            continue
        if line.startswith("[") and line.endswith("]"):
            section = line[1:-1]
            sections.setdefault(section, {})
        elif "=" in line and section:
            key, value = line.split("=", 1)
            sections[section][key.strip()] = value.strip()
    return sections


def describe_permission(key, value):
    labels = {
        ("shared", "network"): "Network access",
        ("shared", "ipc"): "Inter-process communication",
        ("sockets", "wayland"): "Wayland windowing system",
        ("sockets", "x11"): "X11 windowing system",
        ("sockets", "fallback-x11"): "X11 fallback",
        ("sockets", "pulseaudio"): "Audio (PulseAudio)",
        ("sockets", "alsa"): "Audio (ALSA)",
        ("sockets", "session-bus"): "Session D-Bus access",
        ("sockets", "system-bus"): "System D-Bus access",
        ("devices", "dri"): "GPU acceleration",
        ("devices", "all"): "All devices",
        ("devices", "kvm"): "Virtualization (KVM)",
        ("devices", "input"): "Input devices",
        ("devices", "usb"): "USB devices",
        ("filesystems", "home"): "Home folder",
        ("filesystems", "host"): "Full filesystem access",
        ("filesystems", "host:ro"): "Full filesystem (read-only)",
        ("features", "devel"): "Development tools",
        ("features", "multiarch"): "Multiarch support",
        ("persistent", "home"): "Persistent home folder",
        ("talk-name", value): f"Talk to {value}",
        ("own-name", value): f"Own {value}",
    }
    if (key, value) in labels:
        return labels[(key, value)]
    if key in ("env", "unset-env"):
        return ""
    names = {
        "shared": "Shared",
        "sockets": "Socket",
        "devices": "Device",
        "filesystems": "Filesystem",
        "features": "Feature",
        "persistent": "Persistent",
    }
    return f"{names.get(key, key)}: {value}"


def permissions(meta):
    result = []
    for key, raw in meta.get("Context", {}).items():
        for item in raw.split(";"):
            if item:
                label = describe_permission(key, item)
                if label:
                    result.append(label)
    for section, bus in (("Session Bus Policy", "session"), ("System Bus Policy", "system")):
        for name, policy in meta.get(section, {}).items():
            if policy == "talk":
                result.append(f"Talk to {name} on the {bus} bus")
            elif policy == "own":
                result.append(f"Own {name} on the {bus} bus")
            else:
                result.append(f"{name} ({policy}) on the {bus} bus")
    return result


repo = Path("repo")
refs = run("ostree", f"--repo={repo}", "refs").splitlines()
apps = {}
appstream_ref = None
for line in refs:
    name = line.split(":", 1)[-1]
    parts = name.split("/")
    if len(parts) == 4 and parts[0] == "app":
        app = apps.setdefault(parts[1], {"arches": [], "ref": line, "branch": parts[3]})
        if parts[2] not in app["arches"]:
            app["arches"].append(parts[2])
        if parts[2] == "x86_64":
            app["ref"] = line
            app["branch"] = parts[3]
    elif parts[0] == "appstream" and appstream_ref is None:
        appstream_ref = line

icons_dir = repo / "icons"
shutil.rmtree(icons_dir, ignore_errors=True)
icons_dir.mkdir(parents=True, exist_ok=True)

info = {}
if appstream_ref:
    with tempfile.TemporaryDirectory() as tmp_name:
        tmp = Path(tmp_name) / "appstream"
        run("ostree", f"--repo={repo}", "checkout", "--user-mode", appstream_ref, str(tmp))
        xml = tmp / "appstream.xml.gz"
        if xml.is_file():
            root = ET.fromstring(gzip.decompress(xml.read_bytes()))
            for component in root.findall("component"):
                app_id = text(component, "id")
                paragraphs = []
                for paragraph in component.findall(".//description/p"):
                    cleaned = " ".join("".join(paragraph.itertext()).split())
                    if cleaned and cleaned not in paragraphs:
                        paragraphs.append(cleaned)
                homepage = ""
                for url in component.findall("url"):
                    if url.get("type") == "homepage" and url.text:
                        homepage = url.text.strip()
                        break
                if not homepage:
                    homepage = text(component, "url")
                developer = text(component, "developer_name")
                if not developer:
                    developer_node = component.find("developer")
                    if developer_node is not None:
                        developer = text(developer_node, "name")
                release = component.find(".//releases/release")
                categories = [
                    (category.text or "").strip()
                    for category in component.findall("categories/category")
                    if (category.text or "").strip()
                ]
                info[app_id] = {
                    "name": text(component, "name") or app_id,
                    "summary": text(component, "summary"),
                    "description": "\n\n".join(paragraphs),
                    "homepage": homepage,
                    "developer": developer,
                    "version": release.get("version", "") if release is not None else "",
                    "categories": categories,
                    "license": text(component, "project_license"),
                }
        for app_id in apps:
            for size in ("128x128", "64x64"):
                source = tmp / "icons" / size / f"{app_id}.png"
                if source.is_file():
                    shutil.copy2(source, icons_dir / f"{app_id}.png")
                    break

for app_id in list(apps):
    if app_id not in info:
        print(f"skipping {app_id}: no AppStream metadata")
        del apps[app_id]
        continue
    app = apps[app_id]
    app.update(info[app_id])
    meta = parse_metadata(run("ostree", f"--repo={repo}", "cat", app["ref"], "metadata"))
    application = meta.get("Application", {})
    app["runtime"] = application.get("runtime", "")
    app["permissions"] = permissions(meta)

assets = Path(__file__).resolve().parent.parent / "assets"
updated = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
dictionary = Path(__file__).with_name("dictionary.txt")
words = dictionary.read_text(encoding="utf-8").split() if dictionary.is_file() else []
if words:
    count = min(random.randint(5, 7), len(words))
    sentence = " ".join(random.sample(words, count)) + random.choice(".!?")
else:
    sentence = ""
run("sassc", str(assets / "style.scss"), str(repo / "style.css"))
for name in ("stabbyflatpaks.png", "favicon.ico", "favicon.png", "icons.svg"):
    shutil.copy2(assets / name, repo / name)
shutil.copytree(assets / "fonts", repo / "fonts", dirs_exist_ok=True)
downloads_dir = repo / "downloads"
shutil.rmtree(downloads_dir, ignore_errors=True)
downloads_dir.mkdir(parents=True, exist_ok=True)
fingerprint = os.environ.get("GPG_FINGERPRINT", "").strip()
templates = Environment(loader=FileSystemLoader(assets), autoescape=True)
index_template = templates.get_template("template.html")
app_template = templates.get_template("app-template.html")

app_list = []
for app_id, app in sorted(apps.items(), key=lambda item: item[1]["name"].casefold()):
    install_id = app_id if app["branch"] == "master" else f"{app_id}//{app['branch']}"
    bundles = []
    for arch in sorted(app["arches"]):
        bundle_name = f"{app_id}-{arch}.flatpak"
        bundle_path = downloads_dir / bundle_name
        bundle_args = [
            "flatpak",
            "build-bundle",
            f"--arch={arch}",
            "--runtime-repo=https://flathub.org/repo/flathub.flatpakrepo",
        ]
        if fingerprint:
            bundle_args.append(f"--gpg-sign={fingerprint}")
        bundle_args += [str(repo), str(bundle_path), app_id, app["branch"]]
        run(*bundle_args)
        bundles.append(
            {"arch": arch, "name": bundle_name, "path": f"downloads/{bundle_name}"}
        )
    app_data = {
        "id": app_id,
        "name": app["name"],
        "summary": app["summary"],
        "version": app["version"],
        "icon": (icons_dir / f"{app_id}.png").is_file(),
        "developer": app["developer"],
        "categories": app["categories"],
        "arches": sorted(app["arches"]),
        "license": app["license"],
        "runtime": app["runtime"],
        "branch": app["branch"],
        "homepage": app["homepage"],
        "paragraphs": [p for p in app["description"].split("\n\n") if p],
        "permissions": app["permissions"],
        "install_cmd": f"flatpak install --user stabby {install_id}",
        "bundles": bundles,
    }
    app_list.append(app_data)
    page = app_template.render(app=app_data, updated=updated, sentence=sentence)
    (repo / f"{app_id}.html").write_text(page, encoding="utf-8")

index = index_template.render(apps=app_list, updated=updated, sentence=sentence)
(repo / "index.html").write_text(index, encoding="utf-8")
print(f"wrote {repo / 'index.html'} and {len(app_list)} app page(s)")
