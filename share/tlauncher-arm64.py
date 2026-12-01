#!/usr/bin/env python3
"""aarch64 helpers for TLauncher.

TLauncher assumes an x86-64 Linux host in two places:

  * it downloads Mojang's x86-64 Java runtime for every Minecraft version and
    refuses to use anything else unless a custom Java is registered;
  * Mojang ships LWJGL natives for linux (x86-64 only), so the extracted
    natives in versions/<version>/natives are x86-64 shared objects.

Both are fixed from the outside, without patching TLauncher itself:

  register-java  register an aarch64 JRE as the launcher's "user java"
  fix-natives    download aarch64 LWJGL natives and drop them into place

Run without arguments to do both.
"""

from __future__ import annotations

import json
import os
import shutil
import sys
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

MAVEN = "https://repo1.maven.org/maven2"
# jtracy is a profiling-only agent with no Linux/arm64 build; the game runs
# fine without it (LWJGL only loads it when -Dorg.lwjgl.util.tracy is set).
SKIP = {("com.mojang", "jtracy")}
# Mojang publishes their own lwjgl-freetype fork with no arm64 build, but the
# upstream artifact with the same version is ABI compatible.
FREETYPE_UPSTREAM = "3.4.3"
MARKER = ".omarchy-arm64"


def home() -> Path:
    return Path.home()


def cache_dir() -> Path:
    base = os.environ.get("XDG_CACHE_HOME") or (home() / ".cache")
    return Path(base) / "tlauncher-omarchy" / "natives"


def java_home() -> Path:
    return Path(os.environ.get("TL_HOME") or (home() / ".local/share/tlauncher")) / "java-25"


def tlauncher_dir() -> Path:
    return home() / ".tlauncher"


def minecraft_dir() -> Path:
    return home() / ".minecraft"


def say(msg: str) -> None:
    print(msg, flush=True)


# --------------------------------------------------------------------------
# register-java
# --------------------------------------------------------------------------


def register_java() -> int:
    jh = java_home()
    java_bin = jh / "bin/java"
    if not os.access(java_bin, os.X_OK):
        print(f"error: {java_bin} is missing or not executable", file=sys.stderr)
        return 1

    tdir = tlauncher_dir()
    tdir.mkdir(parents=True, exist_ok=True)
    cfg_path = tdir / "minecraft_tlauncher_java_config.json"

    cfg = {"jvm": {}}
    if cfg_path.is_file():
        try:
            cfg = json.loads(cfg_path.read_text())
        except json.JSONDecodeError:
            cfg = {"jvm": {}}
    jvm = cfg.setdefault("jvm", {})

    entry_id = None
    for key, entry in jvm.items():
        if entry.get("path") == str(jh):
            entry_id = int(key)
            entry["name"] = "Temurin 25 (aarch64)"
            entry["args"] = entry.get("args") or []
            break
    if entry_id is None:
        ids = [int(k) for k in jvm if str(k).lstrip("-").isdigit()]
        entry_id = max(ids) + 1 if ids else 1
        jvm[str(entry_id)] = {
            "id": entry_id,
            "name": "Temurin 25 (aarch64)",
            "path": str(jh),
            "args": [],
        }

    cfg_path.write_text(json.dumps(cfg, indent=2) + "\n")

    # TLauncher keeps its selection in the main properties file, keyed by the
    # id above. 0 means "use the runtime Mojang ships" (x86-64), so it must not
    # be 0 here.
    props = tdir / "tlauncher-2.0.properties"
    lines = props.read_text().splitlines() if props.is_file() else []
    lines = [
        line
        for line in lines
        if not line.startswith(("minecraft.java.selected=", "minecraft.javadir="))
    ]
    lines.append(f"minecraft.java.selected={entry_id}")
    props.write_text("\n".join(lines) + "\n")

    say(f"registered aarch64 Java {entry_id}: {jh}")
    return 0


# --------------------------------------------------------------------------
# fix-natives
# --------------------------------------------------------------------------


def maven_coords(name: str) -> tuple[str, str, str] | None:
    parts = name.split(":")
    if len(parts) < 3:
        return None
    group, artifact, version = parts[0], parts[1], parts[2]
    if (group, artifact) in SKIP:
        return None
    if artifact.startswith("lwjgl-freetype"):
        version = FREETYPE_UPSTREAM
    return group, artifact, version


def jar_url(group: str, artifact: str, version: str) -> str:
    path = group.replace(".", "/")
    jar = f"{artifact}-{version}-natives-linux-arm64.jar"
    return f"{MAVEN}/{path}/{artifact}/{version}/{jar}"


def download(url: str, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    with urllib.request.urlopen(url, timeout=120) as resp, open(tmp, "wb") as fh:
        shutil.copyfileobj(resp, fh)
    tmp.replace(dest)


def version_manifests() -> list[Path]:
    root = minecraft_dir() / "versions"
    if not root.is_dir():
        return []
    out = []
    for child in sorted(root.iterdir()):
        if not child.is_dir():
            continue
        for manifest in child.glob("*.json"):
            out.append(manifest)
    return out


def natives_for(manifest: Path) -> list[tuple[str, str, str]]:
    try:
        data = json.loads(manifest.read_text())
    except (OSError, json.JSONDecodeError):
        return []
    libs = []
    for lib in data.get("libraries", []):
        name = lib.get("name", "")
        if not name.endswith(":natives-linux"):
            continue
        coords = maven_coords(name)
        if coords:
            libs.append(coords)
    return libs


def fix_version(manifest: Path) -> int:
    version_dir = manifest.parent
    natives = version_dir / "natives"
    if (natives / MARKER).is_file():
        return 0

    libs = natives_for(manifest)
    if not libs:
        return 0

    say(f"preparing aarch64 natives for {manifest.stem}...")
    targets = [natives, natives / "java", natives / "lwjgl"]
    for target in targets:
        target.mkdir(parents=True, exist_ok=True)

    failed = []
    for group, artifact, version in libs:
        url = jar_url(group, artifact, version)
        jar = cache_dir() / f"{artifact}-{version}-natives-linux-arm64.jar"
        if not jar.is_file():
            try:
                download(url, jar)
            except (urllib.error.URLError, urllib.error.HTTPError, OSError) as exc:
                failed.append(f"{artifact}: {exc}")
                continue
        with zipfile.ZipFile(jar) as zf:
            for member in zf.namelist():
                if not member.endswith(".so"):
                    continue
                blob = zf.read(member)
                for target in targets:
                    (target / Path(member).name).write_bytes(blob)
                os.chmod(target / Path(member).name, 0o755)

    if failed:
        for line in failed:
            print(f"warning: {line}", file=sys.stderr)
        # No marker: retry on the next run.
        return 1

    (natives / MARKER).write_text("aarch64\n")
    return 0


def fix_natives() -> int:
    manifests = version_manifests()
    if not manifests:
        say("no Minecraft versions installed yet — nothing to fix")
        return 0
    rc = 0
    for manifest in manifests:
        rc |= fix_version(manifest)
    if rc == 0:
        say("Minecraft natives are aarch64-ready")
    return rc


def main(argv: list[str]) -> int:
    command = argv[1] if len(argv) > 1 else "all"
    if command in ("register-java",):
        return register_java()
    if command in ("fix-natives",):
        return fix_natives()
    if command in ("all",):
        return register_java() | fix_natives()
    print(f"usage: {Path(argv[0]).name} [register-java|fix-natives|all]", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
