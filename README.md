# tlauncher-omarchy

TLauncher for **aarch64 Linux**, packaged the Omarchy way.

Omarchy on ARM (Apple Silicon, Snapdragon laptops, Raspberry Pi 5, …) can't run
TLauncher out of the box: the official `.deb` ships an **x86-64** JRE, and the
JRE it downloads for Minecraft is x86-64 too. This project makes both work with
native aarch64 runtimes and native aarch64 Minecraft natives.

```
$ omarchy-launch-tlauncher
$ omarchy-launch-tlauncher --server mc.example.net
```

## Why not the AUR package?

`tlauncher-installer` in the AUR is `arch=('any')`, but it installs TLauncher's
x86-64 JRE, so it only works on x86_64. This project is aarch64-only and leaves
x86_64 users to the AUR package.

## Requirements

* aarch64 Arch/Omarchy (Arch Linux ARM)
* `bash`, `curl`, `python3`, `gtk3`, `hicolor-icon-theme`
* ~450 MB of downloads on first install, ~1.5 GB on disk
* No sudo, no system packages: everything lives in your home directory

## Install

```bash
git clone https://github.com/Natetgmaxwell/tlauncher-omarchy
cd tlauncher-omarchy
./install.sh
```

This downloads:

| component | size | where | why |
|---|---|---|---|
| TLauncher `.deb` (jar only) | ~1 MB | `~/.local/share/tlauncher` | the launcher itself |
| Zulu FX 21 aarch64 | ~320 MB | `~/.local/share/tlauncher/jre` | TLauncher's UI needs JavaFX, and Arch has no `java-openjfx` |
| Temurin 25 aarch64 | ~60 MB | `~/.local/share/tlauncher/java-25` | Minecraft 1.20.5+ needs Java 21+, 26.x needs 25 |

Everything is checksum-pinned. Nothing is vendored in this repo: upstream does
not permit redistribution of TLauncher's binaries.

## Usage

```bash
omarchy-launch-tlauncher                      # open the launcher
omarchy-launch-tlauncher --server mc.example.net   # join a server immediately
omarchy-launch-tlauncher --fix-minecraft      # re-apply the aarch64 game fixes
omarchy-launch-tlauncher --update             # update TLauncher itself
omarchy-remove-gaming-tlauncher               # uninstall (keeps game data)
omarchy-remove-gaming-tlauncher --purge       # uninstall and delete game data
```

TLauncher also appears in the app launcher as **TLauncher**.

## How it works

TLauncher makes two hard assumptions that break on aarch64. Both are worked
around from the outside; TLauncher's own files are never patched.

### 1. The launcher runtime

The starter verifies its bundled x86-64 JRE against per-file SHA-1 sums in
`jreConfig.json` and silently re-downloads the whole thing if a single byte
differs — a `bin/java` shim is detected and reverted. So the starter is used
**only as a downloader** (`--update`), and the real application
(`org.tlauncher.tlauncher.rmo.TLauncher`) is started directly on an aarch64
JavaFX runtime.

### 2. The Minecraft runtime

For every version it installs, TLauncher downloads Mojang's x86-64
`java-runtime-epsilon` into `~/.minecraft/runtime`. Replacing those files in
place doesn't last either: the same SHA-1 check re-downloads them on the next
Play. TLauncher does have a supported override — a "user Java" — which this
project fills in via its own settings:

* `~/.tlauncher/minecraft_tlauncher_java_config.json` — the Java list
* `~/.tlauncher/tlauncher-2.0.properties` — `minecraft.java.selected=<id>`

`omarchy-launch-tlauncher` re-registers the aarch64 runtime on every start, so
it survives TLauncher updates.

### 3. The Minecraft natives

Mojang ships LWJGL natives for `linux` (x86-64), `macos-arm64` and
`windows-arm64` — but **not** `linux-arm64`. `--fix-minecraft` reads each
installed version's manifest and rebuilds `versions/<version>/natives` with
arm64 builds from Maven Central:

| module | source |
|---|---|
| `lwjgl`, `jemalloc`, `openal`, `opengl`, `sdl`, `shaderc`, `spvc`, `stb`, `vma` | `org.lwjgl:*:natives-linux-arm64` |
| `lwjgl-freetype` | upstream `3.4.3` (Mojang's fork has no arm64 build) |
| `jtracy` | skipped — profiling agent, no arm64 build, not needed to play |

It runs automatically when you start the launcher and is cached, so a version
that was installed while TLauncher was open is fixed the next time you launch.

## Troubleshooting

**"Minecraft has not started because of an unknown error!"** — the game is
still running on an x86-64 runtime or x86-64 natives. Run
`omarchy-launch-tlauncher --fix-minecraft`, then check the launcher log at
`~/.tlauncher/logs/tlauncher/` for the `Full command:` line: the first word
must be `~/.local/share/tlauncher/java-25/bin/java`.

**"Outdated client!" / "Incompatible client!"** — the version you picked in
TLauncher doesn't match the server's protocol. TLauncher's version list is not
the same as Mojang's; pick the version the server reports.

**"Failed to verify username" / "Invalid session"** — TLauncher free (offline)
accounts can only join servers running with `online-mode=false`.

**No narrator voice** — Minecraft's narrator needs `flite`, which has no arm64
build. Everything else works; the narrator just stays silent.

**TLauncher phones home** — it is a third-party launcher and talks to
`stat.tlauncher.ru`, `securelogger.top` and `repo.tl.vg`. Use it with that in
mind, and prefer a real Microsoft account for servers you care about.

## Packaging

`packaging/PKGBUILD` builds an optional AUR-style package that installs the
scripts to `/usr/bin` and the aarch64 helper to
`/usr/share/tlauncher-omarchy`. Per-user data still lives in
`~/.local/share/tlauncher`, created by `omarchy-install-gaming-tlauncher` on
first run.

## License

MIT — see [LICENSE](LICENSE). TLauncher, Zulu, Temurin, Minecraft and LWJGL are
the property of their respective owners and are downloaded, not redistributed.
