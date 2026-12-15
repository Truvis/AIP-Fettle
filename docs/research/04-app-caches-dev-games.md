# Application caches: developer tools, games and GPU drivers

Research note for Fettle 1.5.2 (catalog of 447 items), written 2026-12-14. It covers caches left by developer tools, IDEs, game engines, game launchers, games and GPU drivers. Section numbers such as "REFERENCE section 3" point to `REFERENCE.md`.

Revised 2026-12-14 after an adversarial review. The review re-measured the test PC and re-read the sources. This revision fixes three wrong facts (VS Code `CachedData`, the uv data folder, a winapp2 rule that does not exist). It also replaces the folder rename as an in-use test (section 3.5), adds Dev Drive (section 3.11), Ruby, vcpkg and Git (sections 4.5 to 4.7), and adds guardrails in section 11.

**Tags.**
- `[VERIFIED: key]`: a primary source states it. The key is a row in the Sources table, which gives the URL.
- `[COMMUNITY: key]`: a forum, vendor community post, news site, blog, or the winapp2 rule file. Not authoritative.
- `[INFERENCE: why]`: reasoned, not stated by a source.
- `[ASSUMPTION: what]`: not confirmed.
- `[MEASURED: test PC, build 26300, what]`: observed on the test PC with read-only probes, or with experiments on scratch files and child processes started for the experiment.

**Paths** use environment variables only. `%LOCALLOWAPPDATA%` is Fettle's token for the LocalLow folder. `<Steam>` is the Steam install folder, `<library>` a Steam library folder, `<project>` a user's project folder, and `<DevDrive>` a Dev Drive volume.

**Classes** used in the inventories:
- **Cache**: the program rebuilds it, and deleting it loses no user work.
- **Logs**: diagnostics only.
- **Temp**: staging files that are worthless once the operation ends.
- **DATA**: never delete. Installed tools, settings, credentials, saves, models, disks, local history, unsaved-work backups, and everything inside a project.

## Summary

- **Coverage today.**
  - Developer caches: npm, pip, the NuGet HTTP and plugins caches, and the Go build cache.
  - GPU shader caches: `sys.d3dscache`, `sys.gpu.nvidia` (%LOCALAPPDATA%\NVIDIA\DXCache and GLCache), `sys.gpu.amd` (%LOCALAPPDATA%\AMD) and `sys.gpu.intel` (%LOCALLOWAPPDATA%\Intel\ShaderCache).
  - The Deep cleanup preset adds all four GPU items by id. Any path added to them therefore joins Deep.
  - No item for any game launcher, IDE or other package manager. Every other row in this note is a GAP.
- **Deleting is safe, rebuilding is costly.** Almost everything here is safe to delete. The cost comes afterwards: a re-download, a recompile, a re-index, or shader stutter. No new item should be pre-checked. All new items should be opt-in, low or moderate risk, and per-user where the path allows.
- **Do not run tool-native clean commands.** That means `npm cache clean`, `uv cache clean`, `go clean -modcache`, `docker system prune` and the like.
  - This is a new policy that this note proposes, not an existing rule. Today only `command` actions are limited to System32. `win32` actions already run vendor uninstallers that pass the user-writable check (section 2.1).
  - An elevated Fettle must never run a binary that a non-admin can change. On the test PC, `python`, `pip` and `code` are user-writable.
  - Even an admin-only binary reads user-writable config and startup settings (`.npmrc`, `NODE_OPTIONS`, `PYTHONPATH`). An elevated run would then execute code the user chose.

  Instead, Fettle should read the cache location as data, check for a marker, delete through SafeFs, and show the native command as a hint.
- **A folder rename is not an in-use test.**
  - Measured on the test PC: renaming a cache folder succeeded while one of its files was open through a hard link in another folder, while a data view of a file was mapped, and while a DLL was mapped as an image.
  - Restart Manager, which Fettle 1.5 already uses, named the holder in the hard-link and image cases. It did not see the data mapping.
  - Proposed in-use gate (section 3.5): any process whose image is under the cache, any process whose command line names the cache, and a Restart Manager query on the cache's code files.
  - The rename stays, but only to keep a tool from seeing a half-deleted cache. Renamed leftovers are tracked in the journal and never found by name.
- **Some caches need engine work first.**
  - Hard links: pnpm, Bun and uv link files from their caches into projects. uv uses hard links on Windows by default.
  - Stores that projects reach through symbolic links: pnpm's global virtual store, Bun's global store, conda soft links, and the Hugging Face hub with Developer Mode. Deleting such a store breaks projects.
  - Read-only files and folders: the Go module cache. SafeFs handles them. The path-based fallback does not clear read-only folders.
  - Caches that must never be changed in place: uv.
  - Build daemons that hold files open: Gradle (`gradle --stop`) and the .NET build servers (`dotnet build-server shutdown`).
- **Make "skip if running" unconditional.** Today `closeApps` skips an item while its program runs. It closes the program (2 seconds, then ends it) only when the user turns on "Close running apps". A new `skipIfRunning` list must skip even with that option on, because IDEs, builds and launchers must never be ended.
- **Dev Drive moves exactly these caches.** Microsoft recommends machine-wide variables (`setx /M`) that point the npm, NuGet, vcpkg, pip, Cargo, Maven and Gradle caches to a ReFS Dev Drive. The resolver must accept such admin-chosen locations outside the profile. The engine must handle ReFS: 128-bit file IDs and block clones.
- **Reuse the Chromium handler for Electron apps.** VS Code and other Electron apps keep their Chromium caches at the root of their user-data folder. Fettle's Chromium handler with `singleProfile` already targets exactly those folders; it is used today for Opera. On an Electron app on the test PC, those folders held 145 MB of the app's 485 MB.
- **Never touch:**
  - installed tools and toolchains, including %USERPROFILE%\.local\bin, %APPDATA%\uv\data and Ruby gem folders;
  - model files (Hugging Face hub, PyTorch hub, Ollama, LM Studio), Docker and WSL disks, and Android emulator images (AVDs);
  - game saves and screenshots;
  - IDE settings, local history and unsaved-file backups;
  - credentials and config: `.gitconfig`, `.git-credentials`, `.ssh`, `.gcm`, GitHub CLI `hosts.yml`, `.npmrc`, Cargo `credentials.toml`, Bundler `config`;
  - anything inside a project: `node_modules`, `.yarn\cache`, `target`, Unity `Library`, Unreal `DerivedDataCache` and `Intermediate`, `.vs`, a project's own `.gradle` folder, and `vendor\cache`.
- **GPU drivers.**
  - Extend `sys.gpu.nvidia` and `sys.gpu.amd` with the missing per-user shader caches: `NV_Cache`, the LocalLow folders and the app-container copies used by Store and Game Pass games. These paths join Deep through the existing items. The maintainer should confirm that (section 12).
  - Add the CUDA `ComputeCache` as a separate opt-in item outside Deep. Its rebuild cost differs from shader stutter.
  - Add driver installer leftovers as admin-only, moderate-risk items: `%SYSTEMDRIVE%\NVIDIA`, the NVIDIA Downloader folder, `%SYSTEMDRIVE%\AMD` and Intel DSA downloads. Each must warn that rolling back a driver then needs a new download.
  - These trees are writable by every user through inherited permissions (measured). The admin items must always go through SafeFs, never queue deletes for restart, and skip while an installer runs from the folder.
- **Keep refusing four direct deletes:** WSL disks, Docker disks, `%PROGRAMDATA%\Package Cache`, and the Visual Studio package cache. For Visual Studio, the supported route is the `KeepDownloadedPayloads` setting. That is a lasting, machine-wide change of installer behaviour, not a cleanup, and an undo cannot bring the payloads back.
- **winapp2 is uneven here.**
  - It covers game launchers and GPU caches well, but almost none of the modern developer caches.
  - Some of its rules delete DATA: Visual Studio backup files in Documents, VS Code Local Storage, JetBrains LocalHistory (old layout), Xbox PlayReady licences and whole Xbox app-container folders.
  - Do not import its rules for this area blindly.

## 1. Test PC and method

### 1.1 What the test PC has

| Fact | Value |
|---|---|
| Hardware | A virtual machine (QEMU). The display adapters are Microsoft Remote Display Adapter and Microsoft Basic Display Adapter, so there is no NVIDIA, AMD or Intel driver. [MEASURED: test PC, build 26300, Get-CimInstance Win32_ComputerSystem and Win32_VideoController] |
| Volumes | C: and the other fixed volumes are NTFS. There is no ReFS volume, so no Dev Drive. [MEASURED: test PC, build 26300, Get-Volume] |
| Developer tools, machine-wide (HKLM uninstall entries) | Git 2.56, GitHub CLI 2.106, Node.js 26.15 and WSL 3.0.5.0. [MEASURED: test PC, build 26300, reg query of the Uninstall keys] |
| Developer tools, per user (HKCU uninstall entries) | Python 3.13 and VS Code 1.149 (user setup). [MEASURED: same] |
| Games and launchers | None. The Xbox apps that came with the image are present: GamingApp, XboxGamingOverlay, Xbox.TCUI, XboxIdentityProvider, XboxSpeechToTextOverlay and XboxGameCallableUI. Gaming Services is not installed. The Xbl* and Xbox* services are stopped and set to Manual. [MEASURED: test PC, build 26300, Get-AppxPackage, Get-Service] |
| Not installed | uv, Go, Rust, the .NET SDK, Java, Ruby, vcpkg, Docker, JetBrains IDEs, Visual Studio, Unity, Unreal, Steam, Epic, EA, Ubisoft, Battle.net, GOG, Riot, Minecraft, Roblox and LM Studio. [MEASURED: test PC, build 26300, Get-Command and path probes] |
| WSL | WSLService is running. `wsl --list --verbose` reports no installed distributions. [MEASURED: test PC, build 26300] |

**Method.**
- Folder sizes came from a read-only walker in a scratch folder. It enumerates with `-Force`, never enters reparse points, and counts them separately.
- Permissions came from `Get-Acl`. Programs were located with `Get-Command`.
- Experiments ran only on files created in a scratch folder, with child processes started for the experiment.
- Nothing outside the scratch folder was changed.
- Most tools in this note are absent from the test PC. Their rows therefore describe documented behaviour, not measured sizes.

### 1.2 Sizes measured

| Path | Measured | Meaning |
|---|---|---|
| %LOCALAPPDATA%\npm-cache | 0 MB. Holds only `_logs` (one debug log) and `_update-notifier-last-checked`. | No `_cacache` folder yet, because npm has never installed a package here. |
| %APPDATA%\npm | 0 MB | npm global installs (DATA). |
| %LOCALAPPDATA%\pip\Cache | 2.6 MB, 15 files (`http-v2`, `selfcheck`) | Covered by `app.dev.pip`. |
| %APPDATA%\NuGet | 1 file, `NuGet.Config` | Config (DATA). |
| %LOCALAPPDATA%\NuGet, %USERPROFILE%\.nuget | absent | |
| %LOCALAPPDATA%\Package Cache | 29.3 MB, 12 entries | The per-user WiX Burn cache of the Python installer. Python's HKCU `UninstallString` runs `%LOCALAPPDATA%\Package Cache\{GUID}\python-3.13.17-amd64.exe /uninstall`, so deleting it breaks uninstall. Refused (REFERENCE section 6). |
| %LOCALAPPDATA%\Programs | 1,213 MB | Per-user installs of VS Code and Python (DATA). |
| %APPDATA%\Code | absent | VS Code is installed but has never been started. |
| %USERPROFILE%\.local | 589.7 MB: `bin`, `share` and `state` of one tool | One tool's self-installed binary and state (DATA). `%USERPROFILE%\.local\bin` is also where uv puts tool executables (section 4.2). |
| %USERPROFILE%\.cache | One tool's staging folder | Not a cache Fettle knows. Never treat `.cache` as a whole as a cache: LM Studio and PyTorch keep models there (section 4.2). |
| %LOCALAPPDATA%\D3DSCache | 0.7 MB, 27 files in 9 hashed folders | Covered by `sys.d3dscache`. |
| %WINDIR%\System32\config\systemprofile\AppData\Local\D3DSCache | 0.4 MB, 15 files | GAP. It sits inside the System32 deny zone. |
| %LOCALAPPDATA%\Microsoft\GameDVR | 1.8 MB | Game Bar working files. |
| %USERPROFILE%\Videos\Captures | 1 file | Game Bar captures (DATA). |
| %TEMP%\WinGet | 427.7 MB in 10 files | Installers downloaded by WinGet (one of about 299 MB, one of about 150 MB) plus `cache\V1_M` and `V2_PVD`. Covered by `sys.temp.user` once the files pass its age filter. |
| %LOCALAPPDATA%\Packages\Microsoft.DesktopAppInstaller_8wekyb3d8bbwe\LocalState | 16 MB, mostly `DiagOutputDir` | WinGet logs, which WinGet limits itself (section 7). |
| An Electron desktop app's user-data folder (%APPDATA%\<app>) | 485 MB in all. Chromium caches: `Cache` 140 MB (9,089 files), `GPUCache` 1.6 MB, `Code Cache` 0.8 MB, and 0.5 MB each for `ShaderCache`, `GrShaderCache`, `DawnGraphiteCache` and `DawnWebGPUCache`. Also `Shared Dictionary` 34 MB. | Shows the Electron layout that VS Code shares (section 3.9). |
| %PROGRAMFILES%\Git | 444.8 MB: `ucrt64` 244.7 MB, `usr` 188.9 MB, `etc` 1.4 MB, `cmd` 0.5 MB, the uninstaller files `unins000.*` about 8.5 MB. `tmp` is empty. | The installed tool (DATA). No cache inside (section 4.7). |
| %APPDATA%\GitHub CLI | `config.yml`, `hosts.yml` | GitHub CLI settings and sign-in records (DATA). |
| %LOCALAPPDATA%\GitHub CLI | Four small hashed folders, `device-id`, `refresh.lock` | GitHub CLI's cache, state and data share this folder (section 4.7). |
| %USERPROFILE%\.gitconfig | present | Git settings (DATA). |
| %SYSTEMDRIVE%\NVIDIA, %SYSTEMDRIVE%\AMD, %SYSTEMDRIVE%\Intel | absent | |
| About 80 other paths from sections 4 to 9 | absent | |

[MEASURED: test PC, build 26300, read-only folder walk skipping reparse points; reg read of the HKCU Uninstall key]

### 1.3 Who can write to the tools and the machine-wide trees

| Folder | Allow entries that can write | What it means |
|---|---|---|
| %PROGRAMFILES%\nodejs and its `node_modules\npm` | SYSTEM and Administrators | `node.exe` and `npm` are admin-only. |
| %PROGRAMFILES%\Git\cmd | SYSTEM, Administrators and TrustedInstaller | admin-only |
| %PROGRAMFILES%\GitHub CLI | SYSTEM, Administrators and TrustedInstaller (inherited from Program Files) | admin-only |
| %LOCALAPPDATA%\Programs\Python\Python313 | SYSTEM, Administrators, and the user (Full control) | `python.exe` and `pip.exe` are user-writable. |
| %LOCALAPPDATA%\Programs\Microsoft VS Code | SYSTEM, Administrators, CREATOR OWNER, and the user | `code.cmd` and `Code.exe` are user-writable. |
| %LOCALAPPDATA%\npm-cache | SYSTEM, Administrators, and the user | As expected for a cache. |
| %PROGRAMDATA% | SYSTEM and Administrators (Full control). BUILTIN\Users: Write, inherited by subfolders (container inherit). CREATOR OWNER: Full control on what a user creates (inherit only). | Any user can create a folder in ProgramData and fully controls it. Vendor subfolders that keep inheritance also let every user create files and folders in them. |
| %SYSTEMDRIVE%\ (the drive root) | SYSTEM and Administrators (Full control). Authenticated Users: create folders on the root, plus an inherit-only entry with generic read, write, execute and delete for everything created below. | A folder an installer creates at the drive root, such as %SYSTEMDRIVE%\NVIDIA, \AMD or \Intel, is modifiable by every signed-in user unless the installer resets its permissions. |
| HKLM\SYSTEM\CurrentControlSet\Control\Session Manager\Environment | SYSTEM, Administrators and CREATOR OWNER (Full control). Users: read. | Machine-wide environment variables can only be set by administrators (section 3.1). |

[MEASURED: test PC, build 26300, Get-Acl on each folder and key, Allow entries with write, modify or full rights]

Consequence: every proposed admin item under %PROGRAMDATA% or the drive root works in a tree that users can write. Those items must go through SafeFs and must never use the restart queue (section 11.2, E13).

Some binaries on PATH sit in user-writable folders: `python`, `pip`, `py` and `code`. `node`, `npm`, `git` and `gh` sit in admin-only folders. In PowerShell, `npm` resolves to %PROGRAMFILES%\nodejs\npm.ps1; `cmd.exe` uses `npm.cmd` in the same folder. `winget` and `pwsh` are WindowsApps app-execution aliases. [MEASURED: test PC, build 26300, Get-Command]

Config files that can move a cache, or change what a tool runs:
- `%USERPROFILE%\.npmrc`: absent.
- `%APPDATA%\npm\etc\npmrc` (npm's global config, `$PREFIX\etc\npmrc`): absent. npm's built-in config, %PROGRAMFILES%\nodejs\node_modules\npm\npmrc, sets `prefix=${APPDATA}\npm`.
- `NPM_CONFIG_USERCONFIG` and `npm_config_cache`: not set.
- `%APPDATA%\pip\pip.ini`: absent.
- `%APPDATA%\NuGet\NuGet.Config`: present.
- `%APPDATA%\go\env`: absent.

[MEASURED: test PC, build 26300, Test-Path, Get-Content of the built-in npmrc, environment read]

## 2. Native clean commands versus deleting files

Most developer tools ship their own clean command. The table lists each command, what it does, and what can move the cache folder. Every mechanism in the "What moves the cache" column can be changed by the user without elevation, except a machine-wide environment variable (section 3.1).

| Tool | Native command | What it does | What moves the cache | Evidence |
|---|---|---|---|---|
| npm | `npm cache clean --force`; `npm cache verify`; `npm cache npx rm --force` | `clean` deletes `<cache>\_cacache` only. `npx rm` deletes `<cache>\_npx` (or single keys). `verify` garbage-collects and checks the content cache. npm never removes cache data by itself. | `.npmrc` key `cache` (four npmrc files, section 2.1); `npm_config_cache` | [VERIFIED: npm-cache] [VERIFIED: npm-config] [VERIFIED: npm-cachejs] [VERIFIED: npm-defs] |
| pnpm | `pnpm store prune` | Removes store packages no project references. Also clears the metadata cache and expired dlx entries. Since v12.25.0 it also removes unused Python environments and Cargo crates in the store. With the global virtual store, it garbage-collects `links\` by walking the registered projects. pnpm calls it "not harmful". | Config `storeDir` and `cacheDir`; `PNPM_HOME` | [VERIFIED: pnpm-store-cli] [VERIFIED: pnpm-store-set] |
| Yarn 1 | `yarn cache clean` | Empties the global cache. | `.yarnrc` `cache-folder`; `YARN_CACHE_FOLDER` | [VERIFIED: yarn1-cache] |
| Yarn 2 and later | `yarn cache clean` (project), `--mirror` (global), `--all` | | `.yarnrc.yml` `cacheFolder`, `globalFolder`, `enableGlobalCache` | [VERIFIED: yarn-clean] [VERIFIED: yarn-rc] |
| Corepack | `corepack cache clean` | Empties the `COREPACK_HOME` cache. | `COREPACK_HOME` | [VERIFIED: corepack] |
| Bun | `bun pm cache rm` (`--dry-run`) | Deletes everything in the cache folder, including the global store at `<cache>\links`, and keeps the folder. Projects that use the global store must run `bun install` again. | `bunfig.toml` `[install.cache] dir`; `BUN_INSTALL_CACHE_DIR` | [VERIFIED: bun-pm] [VERIFIED: bun] |
| Deno | `deno clean` (`--dry-run`, `--except`) | Removes the global module cache. | `DENO_DIR` | [VERIFIED: deno-clean] |
| pip | `pip cache purge` | Empties the wheel and HTTP caches. | `pip.ini` `cache-dir`; `PIP_CACHE_DIR` | [VERIFIED: pip] |
| uv | `uv cache clean`; `uv cache prune` | `clean` removes every entry but keeps the folder and its lock file. `prune` removes unused entries and all centralized project environments, which uv recreates as needed; uv calls it safe to run periodically. Both wait up to 5 minutes for other uv processes; `UV_LOCK_TIMEOUT` changes the wait and `--force` skips the lock. | `uv.toml` and `pyproject.toml` `cache-dir`; `UV_CACHE_DIR`; `--cache-dir` | [VERIFIED: uv] |
| conda | `conda clean -a`, `-p`, `-t`, `-f` | `-t` removes tarballs. `-p` removes unused packages; environments that `conda info --envs` does not list are not checked for symbolic links back into the cache. `-f` can break environments that link into the cache. | `.condarc` `pkgs_dirs` | [VERIFIED: conda] |
| Hugging Face | `hf cache prune`, `hf cache rm`, `hf cache verify` | `prune` removes unreferenced revisions, `.incomplete` files and shared blobs no cached repo uses. | `HF_HOME`, `HF_HUB_CACHE`, `HF_XET_CACHE` | [VERIFIED: hf] |
| NuGet | `dotnet nuget locals all --clear` | Clears all NuGet caches, global packages included. | `NuGet.Config` `globalPackagesFolder`; `NUGET_PACKAGES`, `NUGET_HTTP_CACHE_PATH`; MSBuild `RestorePackagesPath` | [VERIFIED: nuget] [VERIFIED: devdrive] |
| NuGet, age-based | none: a documented procedure | Turn on the `updatePackageLastAccessTime` setting, wait a few days, then delete packages whose `.nupkg.metadata` is old, deleting that file first. Restores that find a project up to date do not update the timestamp. | | [VERIFIED: nuget] |
| .NET workloads | `dotnet workload clean [--all]` | Removes workload packs left behind by uninstalls. `--all` removes them for every SDK. | | [VERIFIED: dotnet-wl] |
| .NET build servers | `dotnet build-server shutdown` | Stops the MSBuild, Razor and VBCSCompiler servers, which can hold files in the NuGet folders. | | [VERIFIED: dotnet-bs] |
| Go | `go clean -modcache`, `-cache`, `-testcache`, `-fuzzcache` | `-modcache` removes the read-only module cache. Builds with `-modcacherw` leave its folders writable. | Go env file (`GOMODCACHE`, `GOCACHE`); environment | [VERIFIED: go-mod] [VERIFIED: go-cmd] |
| Cargo | none needed. Since Rust 1.88 Cargo deletes unused downloaded files itself, but not in `--offline` or `--frozen` runs. | | `CARGO_HOME`; `cache.auto-clean-frequency` | [VERIFIED: rust-188] [VERIFIED: cargo-home] |
| Gradle | `gradle --stop` (stops daemons) | Gradle cleans its user-home caches itself, at most once every 24 hours, when a daemon stops and at the end of `--no-daemon` builds. Init scripts configure it. | `GRADLE_USER_HOME` | [VERIFIED: gradle] |
| Composer | `composer clear-cache`; `--gc` | | `COMPOSER_CACHE_DIR`; config `cache-dir` | [VERIFIED: composer] |
| RubyGems | `gem cleanup` | Uninstalls old versions of installed gems. It is an uninstaller, not a cache clean. | `GEM_HOME`, `GEM_PATH` | [VERIFIED: rubygems-cleanup] |
| vcpkg | none found in the binary-caching page | | `VCPKG_DEFAULT_BINARY_CACHE` | [VERIFIED: vcpkg] |
| Playwright | `npx playwright uninstall --all` | | `PLAYWRIGHT_BROWSERS_PATH` | [VERIFIED: playwright] |
| Cypress | `cypress cache prune` (all but the current binary), `cypress cache clear` | | `CYPRESS_CACHE_FOLDER` | [VERIFIED: cypress] |
| Docker | `docker system prune [-a] [--volumes]`; Docker Desktop's Troubleshoot page, "Clean up data" | `prune` removes stopped containers, unused networks, dangling images and the build cache. `--volumes` adds anonymous volumes only; named volumes always stay. "Clean up data" destroys all containers and images and keeps settings. | Docker Desktop settings (disk image location) | [VERIFIED: docker-prune] [VERIFIED: docker-trouble] [VERIFIED: docker-settings] |

### 2.1 Why Fettle should not run these commands

**1. It would widen what Fettle runs. Not running them is a new policy.**
- Today the `command` action runs only System32 tools, and only the exact command lines in the embedded catalog (REFERENCE section 3, "Tools").
- The `win32` action already runs vendor uninstallers from Program Files when `Test-FettleUserWritablePath` passes. Unelevated runs also run per-user uninstall strings [VERIFIED: Fettle.ps1, Invoke-FettleWin32].
- So "never run a developer tool" is not an existing invariant. This note proposes it as a policy, for reasons 2 and 3.

**2. Elevated, every one of them is an elevation path.**
- Some binaries are user-writable. On the test PC, `python.exe`, `pip.exe` and VS Code's `code.cmd` are under %LOCALAPPDATA%, with full control for the user [MEASURED: test PC, build 26300, Get-Acl]. Fettle's elevation rule already refuses such binaries.
- Even an admin-only binary reads input the user controls:
  - **Startup settings that run code.** This is the strongest reason. Node honours `NODE_OPTIONS` (for example `--require`), and Python loads per-user `site-packages` and `PYTHONPATH`. These come from `HKCU\Environment` and `%APPDATA%\Python`, both of which the user can write. An elevated `npm` or `pip` would therefore run user-chosen code as administrator [INFERENCE: standard Node and Python startup behaviour; REFERENCE section 3 already treats `HKCU\Environment` as inherited by every program].
  - **Config that steers a privileged delete.** npm reads four config files: its built-in file, the global `$PREFIX\etc\npmrc`, the per-user `%USERPROFILE%\.npmrc` (or the file `NPM_CONFIG_USERCONFIG` names), and a project `.npmrc` [VERIFIED: npm-config]. On the test PC the global file would be %APPDATA%\npm\etc\npmrc, because the built-in file sets `prefix=${APPDATA}\npm` [MEASURED: test PC, build 26300, Get-Content]. All but the built-in file are user-writable. `npm cache clean --force` deletes `<cache>\_cacache`, not the folder the `cache` key names [VERIFIED: npm-cachejs] [VERIFIED: npm-defs]. A user who sets `cache` still chooses where an elevated recursive delete runs, inside a tree the user can change while it runs, for example by swapping a folder for a link [INFERENCE: npm's delete is a path-based recursive delete]. The same pattern applies to `pip.ini`, the Go env file, `uv.toml`, `NuGet.Config`, `.condarc` and the Docker CLI config.
  - **Project files that pick the binary.** Yarn 2 and later run the release named by `yarnPath` in the project's `.yarnrc.yml`, so the project decides which code runs [INFERENCE: yarnPath runs a project-local release, VERIFIED: yarn-rc].
- Microsoft's .NET guidance points the same way. Its Linux and macOS instructions say that tools needing elevation belong in a protected location, and that you should verify the restricted user cannot edit that folder [VERIFIED: dotnet-elev]. Its Windows tab asks you to check whether the Users group can write %ProgramFiles%\dotnet-tools, but its last sentence is worded the wrong way round, so it is not quoted here.

**3. Unelevated, they add no privilege risk but still do not fit Fettle.**
- No journal, no guardrails and no Analyze counts.
- They can block. uv waits up to 5 minutes for other uv processes [VERIFIED: uv].
- They can prompt, need the network, or behave differently by version.

**4. What the native commands know that file deletion does not.**
- `npm cache verify` and `pnpm store prune` know which entries are referenced. pnpm keeps a registry of projects in its store.
- uv has a locking protocol.
- conda knows which listed environments link into its cache.
- `hf` knows the refs and the shared-blob manifests.
- NuGet coordinates restores through lock files in `NuGetScratch` [VERIFIED: nuget].
- For caches where a half-done delete is harmful, the safe file-level equivalent is to delete the whole cache, and only when nothing is using it (section 3.5). Where only the tool knows the references, Fettle should report the size and print the native command for the user to run.

**Recommendation.**
- Fettle never runs a non-System32 tool to clean a cache, elevated or not.
- It resolves the cache location as data (section 3.1), checks a marker (section 3.2), and deletes through the normal files engine.
- Where only the tool can clean safely (the pnpm store, Bun's global store, conda's package folders, the Hugging Face and PyTorch hubs, Docker), the item is report-only. It shows the size and the command in the result's `fix` text.

## 3. Engine concerns shared by many caches

### 3.1 Moved caches: read the location as data

Most tools let the user move their cache through an environment variable or a config file. A fixed catalog path misses a moved cache. Following the config without care lets a user-writable file pick what Fettle deletes.

Proposed resolver: a `cacheRoot` field on a files action, read in order:
1. A named environment variable.
   - Unelevated: read it from the process environment.
   - Elevated: read it from the registry, not from the process environment. A child process inherits its parent's environment, so any parent can hand Fettle any value [VERIFIED: win-env].
   - A value in `HKCU\Environment` is **user-chosen**: the user can write that key.
   - A value only in `HKLM\SYSTEM\CurrentControlSet\Control\Session Manager\Environment` is **admin-chosen**: only SYSTEM and Administrators can write that key [MEASURED: test PC, build 26300, Get-Acl] [VERIFIED: win-env]. A user value of the same name takes precedence [INFERENCE: Windows builds the user's environment from the system key, then the user key].
   - For another profile, read nothing: use the default.
2. One key from one config file, read as text. Always **user-chosen**. The file must be under 64 KB. Only the simple `key=value` and `key: value` forms are accepted, without includes or variable expansion beyond Fettle's own tokens.
3. The catalog default.

A resolved path is used only if all of these hold:
- It normalizes cleanly. It is not a reparse point, and no folder on its path is one.
- It is not a protected root, not a drive root, and not inside %WINDIR% or %PROGRAMFILES%.
- It contains the item's marker.
- A user-chosen path is inside the current profile.
- An admin-chosen path may be outside the profile, for example on a Dev Drive (section 3.11), but must be on a fixed local volume.

Otherwise the item reports "cache moved to <path>: not cleaned". When elevated, SafeFs applies as usual; an admin-chosen folder is often user-writable, because users create and own it. The resolver is a pure function, so it can be mirrored in `dev/fettle_ref.py` and its test corpus. [INFERENCE: closes the redirection path of section 2.1 while still finding moved caches, including Microsoft's recommended Dev Drive layout]

### 3.2 Markers

A marker is a file or folder that must exist inside the resolved folder. It proves the folder is the tool's cache and not, for example, a project folder that someone named in a config file.

| Tool | Marker | Evidence |
|---|---|---|
| npm | `_cacache` | [VERIFIED: npm-cache] [VERIFIED: npm-defs] |
| pip | `http-v2` or `wheels` | [VERIFIED: pip] [MEASURED: test PC, build 26300, `http-v2` present] |
| Go module cache | `cache\download` | [VERIFIED: go-mod] |
| Cargo | `registry` or `git` under `CARGO_HOME` | [VERIFIED: cargo-home] |
| Hugging Face | `CACHEDIR.TAG` with the standard signature | [VERIFIED: hf] [VERIFIED: cachedir] |
| NuGet global packages | at least one `*.nupkg.metadata` one level down | [VERIFIED: nuget] |
| Gradle | `caches` under `GRADLE_USER_HOME` | [VERIFIED: gradle] |

Some markers do the opposite: they make an item report-only, because projects reach into the store through links.

| Tool | Report-only marker | Evidence |
|---|---|---|
| pnpm | `projects` or `links` in the store | [VERIFIED: pnpm-store-cli] |
| Bun | `links` in the cache (the global store) | [VERIFIED: bun-pm] [VERIFIED: bun-store] |
| Hugging Face | a top-level `blobs` folder with the hub's shared-blob marker file | [VERIFIED: hf] |

### 3.3 Hard links, clones and linked stores

How each tool puts cached files into projects on Windows:
- pnpm hard-links packages from its store into each project's `node_modules`. A store on a different disk is copied instead [VERIFIED: pnpm-store-set]. With the global virtual store, projects link to the store's `links\` folder, and the store's `projects\` folder holds symbolic links back to each project [VERIFIED: pnpm-store-cli].
- Bun hard-links by default on Windows, and Windows ignores `--backend=symlink` [VERIFIED: bun]. Bun's optional global store (off by default) puts symbolic links in `node_modules` that point into `<cache>\links` [VERIFIED: bun-store].
- uv's default link mode is hard links on Windows; current source uses copy-on-write clones on macOS and Linux [VERIFIED: uv-link]. uv advises keeping the cache and the environments on one file system [VERIFIED: uv]. `link-mode = symlink` is an option.
- conda can link environments into its package cache. Its `clean` page warns about symbolic links back to the package cache [VERIFIED: conda].

What this means:
- **Hard links, copies and clones:** deleting the store or cache does not break projects, because each project has its own name for the data. It also frees no space for files that projects still link to.
- **Symbolic links** (pnpm's global virtual store, Bun's global store, conda soft links, uv with `link-mode = symlink`, the Hugging Face hub with Developer Mode): deleting the store **breaks** the projects that point into it. These stores are report-only (section 3.2).
- A naive size count overstates what a delete frees. On the test PC, a 4 MB file and one hard link to it summed to 8 MB with `Get-ChildItem | Measure-Object`, and `fsutil hardlink list` showed both names [MEASURED: test PC, build 26300, experiment on scratch files].
- On ReFS (Dev Drive), block-cloned copies share clusters without being hard links. File-ID counting cannot see that sharing, so the "freed" figure is an upper bound there [VERIFIED: devdrive, block cloning on Dev Drive since Windows 11 24H2] [INFERENCE: clones have distinct file IDs].

Proposal for sizes (E6):
- Count each file once by volume serial number plus file ID.
- Use the 128-bit ID from `GetFileInformationByHandleEx(FileIdInfo)`. The 64-bit ID in `BY_HANDLE_FILE_INFORMATION` is not guaranteed unique on ReFS [VERIFIED: by-handle].
- `FileIdInfo` and the `FileIdExtdDirectoryInfo` enumeration are not supported before Windows 8 [VERIFIED: file-info-class]. On Windows 7 SP1, use the 64-bit ID, which is adequate on NTFS.
- To avoid opening every file, read IDs per folder with `FileIdExtdDirectoryInfo`, or open only files whose link count is above 1.
- Report "x MB is shared with other links and is freed only when they go".

Hard links are no privilege risk for deletes: deleting a link removes one name, not the data behind it [INFERENCE: NTFS link semantics]. Attribute changes are different (section 3.4).

### 3.4 Read-only files and folders

- The Go module cache makes its files and folders read-only, so ordinary recursive deletes fail. Builds with `-modcacherw` leave the folders writable. Several `go` commands can safely use one module cache at the same time [VERIFIED: go-mod].
- On the test PC, `[IO.File]::Delete` on a read-only scratch file failed with access denied, and `[IO.Directory]::Delete` on an empty read-only folder failed the same way [MEASURED: test PC, build 26300, experiments on scratch files].

What Fettle does today:
- **SafeFs** clears `FILE_ATTRIBUTE_READONLY` through the handle before it marks a file or folder for deletion [VERIFIED: Fettle.ps1, SafeFs.Delete]. Fettle uses SafeFs whenever it compiles, elevated or not.
- **The path-based fallback**, used only when SafeFs cannot load, clears read-only on files (`$fsi.IsReadOnly = $false`) but not on folders. Its `[IO.Directory]::Delete` then fails on a read-only folder, so Go module cache folders would stay [VERIFIED: Fettle.ps1, Invoke-FettleFilesInRoot fallback].

Hard links and attributes:
- File attributes belong to the file, not to one of its names. Clearing read-only through a cache-side link also clears it for every other link, including one outside the cache root.
- Microsoft states that the creator of a hard link must have WRITE_ATTRIBUTES access to the target file [VERIFIED: msrc-rg]. A standard user therefore cannot link a file they could not change themselves, which makes this a small risk. It has not been tested with a standard account [ASSUMPTION: applies to unsandboxed standard users too].
- If the delete then fails, the attribute stays changed.

Proposal:
- Fallback path: clear read-only on folders too. Add a corpus case with a read-only file inside a read-only folder, run both with SafeFs and with the fallback.
- SafeFs, elevated: when `NumberOfLinks` is above 1, do not change attributes. Skip the file with "read-only file with other links" instead (E12).

### 3.5 Caches that must not be half-deleted, and in-use checks

Tools differ on whether a partial delete is safe:
- npm says its cache is self-healing, so a partial delete of the content cache is harmless [VERIFIED: npm-cache]. npm's own `clean` touches only `_cacache`. `_npx` holds packages that `npx` runs, sometimes as long-running servers [VERIFIED: npm-cachejs] [VERIFIED: npm-defs].
- uv is explicit: "it's _never_ safe to modify the cache directly" [VERIFIED: uv].
- NuGet says a custom cleaner must delete each package's `.nupkg.metadata` first. Otherwise a half-deleted package looks complete to restore. NuGet also warns that a cleaner can collide with a restore that is extracting the same package, and coordinates its own processes through lock files [VERIFIED: nuget].
- A running Gradle daemon, `dotnet` build server or `uv` process holds files open. A file-by-file delete then leaves a partial cache.

**A folder rename is not an in-use test.** The first version of this note proposed renaming the cache root and skipping the item if the rename failed. Experiments show why that is not enough:

| Case | Rename of the cache folder | Restart Manager names the holder |
|---|---|---|
| A file in the cache folder is open, even with read, write and delete sharing | fails | yes |
| A cache file is open through a hard link in another folder (a project) | succeeds | yes |
| A data view of a cache file is mapped, and its file handle is closed | succeeds | no |
| A DLL in the cache is mapped as an image (as a resource, or loaded without running `DllMain`) | succeeds (tested with the resource mapping); deleting the DLL afterwards fails | yes, in both forms |
| A code file (JavaScript, Python source) was read and closed by a running program | succeeds | no: nothing holds it [INFERENCE] |

[MEASURED: test PC, build 26300, rename experiments by the reviewer and Restart Manager experiment in this revision; own scratch files, own child `powershell.exe` processes, Windows PowerShell 5.1, `RmRegisterResources` and `RmGetList`]

These cases are real for this topic:
- pnpm, Bun, uv and conda projects hold cache files through hard links.
- Programs run from caches: `npx` servers from `_npx`, `uvx` tools from the uv cache, Playwright and Cypress browsers, and native `.node` and `.pyd` modules. They read code files and close them, or keep only image sections.
- After a rename, a running program can fail at its next lazy load.

**Proposal: an in-use gate (E11), then an optional rename (E3).**
1. **Image paths.** Skip if any process has its image under the cache root. Per-user paths: the user's session. %PROGRAMDATA% and drive-root paths: all sessions. This catches Playwright, Cypress, `uvx` environments and installers running from a folder.
2. **Command lines.** Skip if any process's command line names a path under the cache root, case-insensitive and normalized. This catches interpreters such as `node.exe` running `npx` packages [ASSUMPTION: npx passes a path under `_npx` on the command line; open question].
3. **Restart Manager on code files.** Register the cache's `*.exe`, `*.dll`, `*.node` and `*.pyd` files with Restart Manager, in batches within Fettle's 200-file query cap, and skip if any holder is named. This catches image-loaded native modules and files open through hard links (measured above). If a cache holds more code files than the item's limit, skip with "too many code files to check" rather than guess.
4. **Then the rename, where the item sets `atomic`.** Open the parent by handle, rename the cache root to `<name>.fettle-del-<run id>` relative to that handle, and check the final path of the renamed folder. Record the run id, the new name and the folder's file ID in the journal. Delete the renamed tree through SafeFs. The tool sees an empty cache and rebuilds it.
5. **Leftovers.** A later run deletes only the renamed folders its journal lists, and only if the folder at that path still has the recorded file ID. It never deletes a folder because of its name: any process can plant a `*.fettle-del-*` folder.

What the gate still misses: a data mapping whose file handle was closed, and code files that were read and closed. The residual risk is a running program that fails later. That is why these items stay opt-in and name the programs in their descriptions.

For NuGet, an `order` field (`firstPatterns: ["*.nupkg.metadata"]`) does the same job as the rename. NuGet's own lock files cannot be honoured, because their format is internal to NuGet.Common [ASSUMPTION: format not documented]. Age filters belong only on logs and on caches documented as self-healing, and on NuGet's documented age-based route. [INFERENCE: from the sources above]

### 3.6 Running programs: skip, never close

What `closeApps` does today [VERIFIED: Fettle.ps1, Invoke-FettleItem]:
- If a listed program runs in the user's session and "Close running apps" (`-CloseApps`) is off, the default, the item is skipped with "<app> is running".
- Analyze only notes it.
- Only with the option on does Fettle ask the program to close, wait 2 seconds, end what is left, and wait another half second.

That fits browsers, which restore their sessions. It must never happen to the programs in this note:
- An IDE may hold unsaved work. Visual Studio has no hot exit.
- A build or package install would be cut off.
- A launcher may be in the middle of a download.

**Proposal: a `skipIfRunning` list (E4).**
- If a listed process runs, the item is skipped with "<name> is running", whatever the "Close running apps" option says. Analyze notes it.
- It never closes anything. The lint refuses `closeApps` on any `app.dev`, `app.ide`, `game` or GPU-installer item.
- Per-user paths: look in the user's session only. %PROGRAMDATA% and drive-root paths: look in all sessions.
- An item may also set `skipIfImageUnder: true`, which runs the image-path check of section 3.5 on its own paths. Driver installers and the NVIDIA app downloader run from the folders their items clean, so this is more robust than a list of names.
- Fix text can name a vendor command that stops a daemon: `gradle --stop`, `dotnet build-server shutdown`. Fettle never runs it.

The process names given in the inventories (for example `Code.exe`, `devenv.exe`, `idea64.exe`, `steam.exe`, `EpicGamesLauncher.exe`) are common knowledge, not taken from vendor documents [ASSUMPTION: process names]. Where a name is too generic (`java.exe` for Gradle, `node.exe` for npm, `python.exe` for Hugging Face tools), rely on the in-use gate of section 3.5 instead.

### 3.7 Symbolic links inside caches

- The Hugging Face hub stores files as blobs and links to them from `snapshots` when Windows allows symbolic links (Developer Mode or elevation). Without them, it stores files directly in `snapshots` and does not use `blobs` [VERIFIED: hf]. A newer shared-blob store keeps deduplicated files in a top-level `blobs` folder, identified by a marker file, with `.refs` manifests [VERIFIED: hf].
- conda warns that `clean -f` breaks environments that link back into the package cache [VERIFIED: conda].
- pnpm's store holds symbolic links to projects in `projects\` [VERIFIED: pnpm-store-cli].

Fettle never follows and never deletes reparse points (REFERENCE section 3). In the symbolic-link layout, deleting blobs would leave dangling links in `snapshots`, which is a broken cache. In the copy layout, there is no link problem, but the hub is still model DATA in practice.

Proposal:
- Items for these caches are report-only.
- Analyze counts the reparse points it skipped.
- A narrow exception for deleting links whose own path is inside the cache root is an open question. It would need its own SafeFs test.

### 3.8 CACHEDIR.TAG

- **The standard.** It marks a cache folder with a file named `CACHEDIR.TAG`. The file must be a regular file that begins with `Signature: 8a477f597d28d172789f06886806bc55`. The standard also says system software should not delete tagged contents on its own: the tag is a hint [VERIFIED: cachedir].
- **Who writes it.** Hugging Face creates one [VERIFIED: hf].
- **How Fettle should use it.** Only as a detection and marker signal for folders already in the catalog. It must never be a reason to delete a folder the catalog does not name.

### 3.9 Electron apps share Chromium's layout

Electron apps keep one Chromium profile directly in their user-data folder, so `Cache`, `Code Cache`, `GPUCache`, the Dawn caches, `ShaderCache` and `GrShaderCache` sit at its root. An Electron app on the test PC showed exactly that layout [MEASURED: test PC, build 26300, folder walk of an Electron app's user-data folder].

Fettle's Chromium handler with `singleProfile: true` and `part: cache` deletes `Cache`, `Code Cache`, `GPUCache`, `DawnCache`, `DawnGraphiteCache`, `DawnWebGPUCache`, `ShaderCache`, `GrShaderCache` and `GraphiteDawnCache` [VERIFIED: Fettle.ps1, $script:ChromiumParts and Invoke-FettleHandler_Chromium]. It is already used for Opera. VS Code needs no new handler: one handler action, plus a files action for VS Code's own cache folders (section 5.1).

The Electron app also had a 34 MB `Shared Dictionary` folder. Chromium's `cache` part does not list it. Whether it is a safe cache is an open question.

### 3.10 Project-local folders are DATA

Fettle never walks into projects. Some project folders look like caches but are not safe to treat as one:
- `.yarn\cache` is committed to version control in Yarn's zero-install setup [VERIFIED: yarn-rc].
- A project's `.gradle` folder is a project cache [VERIFIED: gradle], but it lives in the user's project.
- `node_modules`, `target`, Unity `Library`, Unreal `Intermediate` and project `DerivedDataCache`, `.vs`, and Bundler's `vendor\cache` all hold build state the user manages.

The lint should refuse any catalog path that contains these folder names outside the tool-home folders named in sections 4 to 6. [INFERENCE]

### 3.11 Dev Drive and ReFS

- **What it is.** A Dev Drive is a ReFS volume for development work. It needs Windows 11 build 22621.2338 or later, and C: cannot be one [VERIFIED: devdrive].
- **Microsoft moves these caches there.** Its page tells developers to create cache folders on the Dev Drive and point machine-wide variables at them with `setx /M`: `npm_config_cache`, `NUGET_PACKAGES`, `VCPKG_DEFAULT_BINARY_CACHE`, `PIP_CACHE_DIR`, `CARGO_HOME`, `MAVEN_OPTS` with `-Dmaven.repo.local=...`, and `GRADLE_USER_HOME` [VERIFIED: devdrive]. Its examples include a per-user NuGet folder such as `<DevDrive>\<user>\.nuget\packages`.
- **What breaks without a change.** A resolver that accepts only paths inside the profile turns Microsoft's recommended layout into "cache moved: not cleaned". Section 3.1 therefore accepts admin-chosen locations from the HKLM environment.
- **Two variables need care.** `CARGO_HOME` moves `bin` and `credentials.toml` along with the caches, so only the cache subfolders may be cleaned there. `MAVEN_OPTS` is a free-form string; Fettle should read only a single `-Dmaven.repo.local=` token from it, and report anything else.
- **ReFS changes engine assumptions:**
  - File IDs are 128-bit; use `FileIdInfo` (section 3.3).
  - Block cloning shares clusters between files that are not hard links, since Windows 11 24H2 [VERIFIED: devdrive].
  - Rename, Restart Manager and SafeFs behaviour on ReFS has not been tested here. The test PC has no ReFS volume [MEASURED: test PC, build 26300, Get-Volume]. Test on a Dev Drive VHD inside a test VM before any item accepts ReFS paths (section 12).

### 3.12 Windows 7 and 8.1

Fettle supports Windows 7 SP1 (build 7601) and Windows 8.1 (9600), and refuses Windows 8 (9200) [VERIFIED: Fettle.ps1, start-up checks]. This topic is mostly Windows 10 and 11:
- `FileIdInfo` needs Windows 8 or later (section 3.3).
- Dev Drive needs Windows 11 build 22621.2338 or later [VERIFIED: devdrive].
- App-container paths (`%LOCALAPPDATA%\Packages\*\AC`) exist only on Windows 8 and later, so items using them need `os.min` 9200, as `sys.temp.appx` has.
- Many tools no longer run on old Windows. Python 3.13 "cannot be used on Windows 7 or earlier" [VERIFIED: python-win7]. VS Code 1.71 and later do not run on Windows 7, and 1.80 and later not on 8 or 8.1 [VERIFIED: vscode-faq]. Current Node.js lists Windows 11 and Server 2022 or later as its supported x64 Windows [VERIFIED: node-building].

Rule: set `os.min` only where Windows itself limits the item (app containers, Dev Drive, `FileIdInfo`). Leave tool support to detection: an old tool's cache on Windows 7 still deserves cleaning, and an absent folder already hides the item [INFERENCE].

## 4. Inventory: package managers and language toolchains

Column notes:
- **Rebuild cost** is what happens after a delete.
- **Gate** is section 3.5 (in-use gate, `atomic`) or 3.6 (`skipIfRunning`).
- **Detect** is how Fettle can tell the item applies.
- **winapp2** names the rule in winapp2.ini version 261121 [COMMUNITY: winapp2-ini].

### 4.1 JavaScript and Node.js

| Item | Paths | Class | Rebuild cost | Gate | Detect | Size | Fettle | winapp2 | Evidence |
|---|---|---|---|---|---|---|---|---|---|
| npm content cache | %LOCALAPPDATA%\npm-cache (`_cacache`, `_tuf`, `_logs`) | Cache. `_logs` keeps at most 10 logs. | Re-download on the next install. Offline installs fail until then. | None needed (self-healing). | Path; `.npmrc` `cache`; `npm_config_cache` | Measured 0 MB (logs only). npm never deletes cache data by itself. | `app.dev.npm` | none | [VERIFIED: npm-cache] [VERIFIED: npm-config] [VERIFIED: npm-defs] [MEASURED: test PC, build 26300, folder walk] |
| npx packages | %LOCALAPPDATA%\npm-cache\_npx | Cache of packages that `npx` runs, sometimes as long-running servers | Re-download at the next `npx` run. A running server can fail at its next `require`. | In-use gate: command lines naming `_npx` | Path | absent | `app.dev.npm` deletes it today with no gate. Change: exclude it (section 11.3). | none | [VERIFIED: npm-cachejs] [VERIFIED: npm-defs] |
| npm global installs | %APPDATA%\npm (the `prefix`) | DATA (installed command-line tools) | Reinstall each tool | | | Measured 0 MB | Not touched (correct) | none | [MEASURED: test PC, build 26300, built-in npmrc sets `prefix=${APPDATA}\npm`] |
| Yarn 1 cache | %LOCALAPPDATA%\Yarn\Cache | Cache | Re-download | atomic | Path; `YARN_CACHE_FOLDER` | absent | GAP | none | [VERIFIED: yarn1-src] [VERIFIED: yarn1-cache] |
| Yarn 1 data and config | %LOCALAPPDATA%\Yarn\Data, %LOCALAPPDATA%\Yarn\Config | DATA (global installs, settings) | | | | absent | Never | none | [VERIFIED: yarn1-src] |
| Yarn 2+ global cache | %LOCALAPPDATA%\Yarn\Berry\cache (source code) or %USERPROFILE%\.yarn\berry\cache (documentation) | Cache | Re-download | atomic | Path (check both) | absent | GAP | none | [VERIFIED: yarn-src] [VERIFIED: yarn-rc]. The two sources disagree. |
| Yarn 2+ project cache | `<project>\.yarn\cache` | DATA when committed | | | | | Never | none | [VERIFIED: yarn-rc] |
| pnpm store | %LOCALAPPDATA%\pnpm\store, or `$PNPM_HOME\store`, or `<drive>\.pnpm-store` on other disks | Cache that projects hard-link into. With the global virtual store, projects link into its `links\`, and `projects\` holds symbolic links to projects. | Re-download. Hard-linked projects keep working; projects using the global virtual store break. | Report only | Path; `storeDir`; report-only markers `projects`, `links` | absent | GAP | none | [VERIFIED: pnpm-store-set] [VERIFIED: pnpm-store-cli] |
| pnpm metadata cache | %LOCALAPPDATA%\pnpm-cache | Cache (metadata, dlx) | Re-fetch metadata | atomic | Path; `cacheDir` | absent | GAP | none | [VERIFIED: pnpm-other] |
| Corepack | `COREPACK_HOME`, default %LOCALAPPDATA%\node\corepack | Cache of package-manager releases | Re-download on first use | atomic | Path | absent | GAP | none | [VERIFIED: corepack] |
| Bun cache | %USERPROFILE%\.bun\install\cache | Cache, hard-linked into `node_modules`. With `globalStore = true`, also the global store at `cache\links`, which projects reach through symbolic links. | Re-download. Projects using the global store must reinstall. | skipIfRunning `bun.exe`; report-only when `links` exists | Path; `BUN_INSTALL_CACHE_DIR` | absent | GAP | none | [VERIFIED: bun] [VERIFIED: bun-pm] [VERIFIED: bun-store] |
| Bun itself | %USERPROFILE%\.bun\bin | DATA (the tool) | | | | absent | Never | none | [ASSUMPTION: installer layout] |
| Deno cache | %LOCALAPPDATA%\deno (`DENO_DIR`) | Cache (remote modules, npm packages, compiled code) | Re-download and recompile | skipIfRunning `deno.exe` | Path; `DENO_DIR` | absent | GAP | none | [VERIFIED: deno-install] (from a search extract) [VERIFIED: deno-clean] |
| node-gyp headers | %LOCALAPPDATA%\node-gyp\Cache | Cache (Node headers for native builds) | Re-download on the next native build | atomic | Path | absent | GAP | none | [VERIFIED: node-gyp] (OS cache folder) [INFERENCE: env-paths gives %LOCALAPPDATA%\<name>\Cache, VERIFIED: env-paths] |
| Electron downloads | %LOCALAPPDATA%\electron\Cache | Cache (Electron archives) | Re-download | atomic | Path | absent | GAP | none (only one launcher's own rule) | [VERIFIED: electron-get] |
| electron-builder tools | %LOCALAPPDATA%\electron-builder\Cache | Cache | Re-download | atomic | Path | absent | GAP | none | [ASSUMPTION: not in documentation read] |
| Playwright browsers | %LOCALAPPDATA%\ms-playwright (`PLAYWRIGHT_BROWSERS_PATH`) | Cache. Playwright removes unused browsers itself. | Tests fail until `npx playwright install` | In-use gate (browsers run from here); atomic | Path | absent | GAP | none | [VERIFIED: playwright] |
| Puppeteer browsers | %USERPROFILE%\.cache\puppeteer | Cache | Re-download at the next `npm install` | In-use gate; atomic | Path | absent | GAP | none | [VERIFIED: puppeteer] |
| Cypress binary | %LOCALAPPDATA%\Cypress\Cache (`CYPRESS_CACHE_FOLDER`) | Cache | Tests fail until `cypress install` | In-use gate (Cypress runs from here) | Path | absent | GAP | none | [VERIFIED: cypress] |
| Project packages | `<project>\node_modules` | DATA (project) | | | | | Never | none | [INFERENCE] |

### 4.2 Python and machine learning

| Item | Paths | Class | Rebuild cost | Gate | Detect | Size | Fettle | winapp2 | Evidence |
|---|---|---|---|---|---|---|---|---|---|
| pip cache | %LOCALAPPDATA%\pip\Cache (`http-v2`, `wheels`, `selfcheck`) | Cache | Re-download; rebuild wheels from source | None needed | Path; `pip.ini` `cache-dir`; `PIP_CACHE_DIR` | Measured 2.6 MB, 15 files | `app.dev.pip` | Python | [VERIFIED: pip] [MEASURED: test PC, build 26300, folder walk] |
| uv cache | %LOCALAPPDATA%\uv\cache | Cache. Also holds throwaway tool environments (`uvx`) and centralized project environments. Hard-linked into virtual environments by default on Windows. | Re-download and rebuild; environments are recreated as needed | In-use gate (tool environments run from here), plus skipIfRunning `uv.exe`, `uvx.exe`; atomic | Path; `UV_CACHE_DIR` | absent | GAP | none | [VERIFIED: uv] [VERIFIED: uv-link] [VERIFIED: uv-storage] |
| uv tools and Pythons | %APPDATA%\uv\data\tools, %APPDATA%\uv\data\python (`UV_TOOL_DIR`, `UV_PYTHON_INSTALL_DIR`) | DATA (installed tools and interpreters) | | | | absent | Never | none | [VERIFIED: uv-storage] |
| uv executables | %USERPROFILE%\.local\bin | DATA (tool executables; other tools use this folder too) | | | | Measured: one tool's binary | Never | none | [VERIFIED: uv-storage] [MEASURED: test PC, build 26300, folder listing] |
| uv config | %APPDATA%\uv (`uv.toml`) | DATA (settings) | | | | absent | Never | none | [VERIFIED: uv-storage] |
| Poetry cache | %LOCALAPPDATA%\pypoetry\Cache, except `virtualenvs` | Cache | Re-download | atomic on the subfolders | Path; `POETRY_CACHE_DIR` | absent | GAP | none | [VERIFIED: poetry]. The page gives two Windows paths. |
| Poetry environments | %LOCALAPPDATA%\pypoetry\Cache\virtualenvs | DATA in practice (project environments) | `poetry install` per project | | | absent | Never by default | none | [VERIFIED: poetry] |
| conda tarballs | `*.conda`, `*.tar.bz2` in each `pkgs` folder of `pkgs_dirs` | Cache (archives; extracted copies remain) | Re-download only on reinstall | skipIfRunning `conda.exe` | `.condarc` `pkgs_dirs` | absent | GAP | none | [VERIFIED: conda] [ASSUMPTION: default `pkgs_dirs`] |
| conda extracted packages | `pkgs\<package>` folders | Cache that environments link into, possibly by symbolic link | Breaks environments if links are removed | Report only | | absent | GAP | none | [VERIFIED: conda] |
| conda environments | `<root>\envs`, %USERPROFILE%\.conda\envs | DATA | | | | absent | Never | none | [INFERENCE] |
| Hugging Face hub | %USERPROFILE%\.cache\huggingface\hub (`HF_HOME`, `HF_HUB_CACHE`) | Cache in form, DATA in practice: models and datasets, never deleted automatically, sometimes gated or withdrawn upstream. Symbolic-link layout with Developer Mode or elevation, copy layout otherwise. | Re-download, possibly tens of GB | Report only | `CACHEDIR.TAG` | absent | GAP | none | [VERIFIED: hf] |
| Hugging Face Xet shard cache | %USERPROFILE%\.cache\huggingface\xet\<environment>\shard-cache (`HF_XET_CACHE`) | Cache used when uploading. Soft limit 16 GB. `hf_xet` no longer keeps a local chunk cache for downloads. | Slower next upload | In-use gate | Path | absent | GAP | none | [VERIFIED: hf] |
| Hugging Face Xet staging | ...\xet\<environment>\staging | Temp with value: the state that lets an interrupted upload resume | An interrupted upload starts again | | | absent | Not by default. The guide says the whole `xet` folder can be removed. | none | [VERIFIED: hf] |
| PyTorch hub | %USERPROFILE%\.cache\torch\hub (`TORCH_HOME`; `checkpoints` and downloaded repos) | Cache in form, DATA in practice (model weights, downloaded code) | Re-download | Report only | Path | absent | GAP | none | [VERIFIED: torch-hub] |
| LM Studio models | %USERPROFILE%\.lmstudio\models; older builds %USERPROFILE%\.cache\lm-studio\models | DATA (downloaded models, often many GB) | | | | absent | Never | none | [COMMUNITY: lmstudio-c]. The two community paths disagree; the app shows the real one. |
| Ollama models and config | %USERPROFILE%\.ollama (`OLLAMA_MODELS`) | DATA | Re-pull, often GBs | | | absent | Never | none | [VERIFIED: ollama] |
| Ollama logs and updates | %LOCALAPPDATA%\Ollama (`app.log`, `server.log`, `upgrade.log`, downloaded updates) | Logs and cache | None | skipIfRunning `ollama.exe`, `ollama app.exe` | Path | absent | GAP | none | [VERIFIED: ollama] |
| Ollama binaries | %LOCALAPPDATA%\Programs\Ollama | DATA (user-writable binaries) | | | | absent | Never | none | [VERIFIED: ollama] |

### 4.3 .NET

| Item | Paths | Class | Rebuild cost | Gate | Detect | Size | Fettle | winapp2 | Evidence |
|---|---|---|---|---|---|---|---|---|---|
| NuGet HTTP cache | %LOCALAPPDATA%\NuGet\v3-cache (`NUGET_HTTP_CACHE_PATH`) | Cache | Re-fetch metadata | None needed | Path | absent | `app.dev.nuget` | Microsoft NuGet Package Cache | [VERIFIED: nuget] |
| NuGet plugins cache | %LOCALAPPDATA%\NuGet\plugins-cache | Cache | | | | absent | `app.dev.nuget` | Microsoft NuGet Package Cache | [VERIFIED: nuget] |
| NuGet global packages | %USERPROFILE%\.nuget\packages (`NUGET_PACKAGES`, `globalPackagesFolder`, `RestorePackagesPath`) | Cache that restored projects use in place. It may hold packages no feed still offers. | Full restore. Offline builds fail. Visual Studio may hold files. | skipIfRunning `devenv.exe`, `dotnet.exe`, `MSBuild.exe`, `VBCSCompiler.exe`; delete `*.nupkg.metadata` first; fix text names `dotnet build-server shutdown` | Path; marker | absent | GAP (left alone on purpose today) | none | [VERIFIED: nuget] [VERIFIED: dotnet-bs] |
| NuGet global packages, age-based | same folder, only packages whose `.nupkg.metadata` is older than N days | Cache not used recently | Restore of those packages only | same | Requires `updatePackageLastAccessTime` to have been on for some days | absent | GAP. Less disruptive than a full wipe. | none | [VERIFIED: nuget] |
| NuGet scratch | %TEMP%\NuGetScratch (`NUGET_SCRATCH`) | Temp; also the lock files NuGet uses between processes | None | | | absent | `sys.temp.user` (age filter) | none | [VERIFIED: nuget] |
| .NET workload packs | under %PROGRAMFILES%\dotnet | Installed components | | Report only: `dotnet workload clean` | | absent | GAP | none | [VERIFIED: dotnet-wl] |
| .NET SDKs and runtimes | %PROGRAMFILES%\dotnet\sdk, `shared` | DATA (installed) | | | | absent | Never. The .NET Uninstall Tool covers these; it needs admin rights and a write-protected install folder. | none | [VERIFIED: dotnet-uninst] |
| .NET CLI telemetry queue | %USERPROFILE%\.dotnet\TelemetryStorageService | Queue | None | skipIfRunning `dotnet.exe` | Path | absent | GAP | .NET Platform | [COMMUNITY: winapp2-ini] |

### 4.4 Go, Rust, Java and PHP

| Item | Paths | Class | Rebuild cost | Gate | Detect | Size | Fettle | winapp2 | Evidence |
|---|---|---|---|---|---|---|---|---|---|
| Go module cache | %USERPROFILE%\go\pkg\mod (`GOMODCACHE`; `GOPATH` defaults to %USERPROFILE%\go) | Cache. Files and folders are read-only unless built with `-modcacherw`. No size limit, and Go never trims it. Several `go` commands can share it safely. | Re-download every module; offline builds fail | skipIfRunning `go.exe`, `gopls.exe`; atomic | Path; marker `cache\download`; Go env file | absent | GAP | none | [VERIFIED: go-mod] [VERIFIED: go-cmd] |
| Go build cache | %LOCALAPPDATA%\go-build (`GOCACHE`) | Cache. Go trims unused entries itself. | Recompile | | Path | absent | `app.dev.gobuild` | none | [VERIFIED: go-cmd] |
| Go installed tools | %USERPROFILE%\go\bin | DATA | | | | absent | Never | none | [VERIFIED: go-cmd] |
| Cargo registry | %USERPROFILE%\.cargo\registry\cache (`.crate` files), `registry\src`, `registry\index` | Cache. Since Rust 1.88, Cargo deletes downloaded files unused for 3 months and local files unused for 1 month, except in `--offline` or `--frozen` runs. Cargo says any part of the cache can be removed, but its layout is not stabilized. | Re-download and re-extract | skipIfRunning `cargo.exe`, `rustc.exe`, `rust-analyzer.exe` | Path; `CARGO_HOME` | absent | GAP | none | [VERIFIED: cargo-home] [VERIFIED: rust-188] |
| Cargo git cache | %USERPROFILE%\.cargo\git\db, `git\checkouts` | Cache | Re-clone | same | Path | absent | GAP | none | [VERIFIED: cargo-home] |
| Cargo tools and settings | %USERPROFILE%\.cargo\bin, `config.toml`, `credentials.toml`, `.crates.toml`, `.crates2.json` | DATA. `credentials.toml` holds secrets. A moved `CARGO_HOME` (Dev Drive) moves these too. | | | | absent | Never | none | [VERIFIED: cargo-home] [VERIFIED: devdrive] |
| rustup toolchains | %USERPROFILE%\.rustup | DATA (installed toolchains) | | | | absent | Never | none | [ASSUMPTION: rustup docs not read] |
| Gradle caches | %USERPROFILE%\.gradle\caches (`GRADLE_USER_HOME`) | Cache. Gradle cleans it itself (entries unused for 7 or 30 days), at most once every 24 hours, when a daemon stops or a `--no-daemon` build ends. | Re-download dependencies; redo transforms | In-use gate; atomic. Idle daemons keep files open for a long time, so expect skips; fix text names `gradle --stop`. | Path; marker | absent | GAP | only `*.log` (Android Studio rule) | [VERIFIED: gradle] |
| Gradle distributions and JDKs | %USERPROFILE%\.gradle\wrapper\dists, `jdks` | Cache. Gradle deletes unused distributions itself. | Re-download | same | Path | absent | GAP | none | [VERIFIED: gradle] |
| Gradle daemon logs | %USERPROFILE%\.gradle\daemon\<version>\`*.log` | Logs, deleted by Gradle after 14 days | None | | Path | absent | GAP | Android Studio (`*.log`) | [VERIFIED: gradle] |
| Gradle settings | `gradle.properties`, `init.d` | DATA (may hold credentials) | | | | absent | Never | none | [VERIFIED: gradle] |
| Maven local repository | %USERPROFILE%\.m2\repository | Cache, plus artifacts installed locally and not yet released | Re-download everything; locally installed artifacts must be rebuilt | atomic | Path; `settings.xml` `localRepository`; `MAVEN_OPTS` `-Dmaven.repo.local` (HKLM only, section 3.11) | absent | GAP | none | [VERIFIED: maven-repo] [VERIFIED: maven-settings] [VERIFIED: devdrive] |
| Maven settings | %USERPROFILE%\.m2\settings.xml | DATA (may hold server credentials) | | | | absent | Never | none | [VERIFIED: maven-settings] |
| Composer cache | %LOCALAPPDATA%\Composer (`COMPOSER_CACHE_DIR`): `files`, `repo`, `vcs` | Cache | Re-download | atomic | Path | absent | GAP | Composer | [VERIFIED: composer] |
| Composer home | %APPDATA%\Composer (`COMPOSER_HOME`) | DATA: global packages, config; `auth.json` holds secrets | | | | absent | Never | none | [VERIFIED: composer] |
| Rust and Java project output | `<project>\target`, `<project>\build`, `<project>\.gradle` | DATA (project) | | | | | Never | none | [INFERENCE] |

### 4.5 Ruby (RubyGems and Bundler)

RubyGems resolves its folders from the user's home folder; on Windows Ruby takes that from `HOME` or `USERPROFILE` [INFERENCE: Ruby's `Dir.home` on Windows]. The paths below assume %USERPROFILE%.

| Item | Paths | Class | Rebuild cost | Gate | Detect | Size | Fettle | winapp2 | Evidence |
|---|---|---|---|---|---|---|---|---|---|
| Gem spec cache | %USERPROFILE%\.gem\specs if it exists, else %USERPROFILE%\.cache\gem\specs (`XDG_CACHE_HOME`) | Cache (remote gem index data) | Re-fetch metadata | skipIfRunning `ruby.exe`, `gem.cmd`; in-use gate | Path | absent | GAP | none | [VERIFIED: rubygems-defaults] |
| Global gem cache (opt-in) | %USERPROFILE%\.cache\gem\gems | Cache of `.gem` files shared by all Ruby installs, when `global_gem_cache` is on | Re-download | same | Path | absent | GAP | none | [VERIFIED: rubygems-defaults] [VERIFIED: bundler-config] |
| Gem archives of installed gems | `<GEM_HOME>\cache\*.gem` | Cache of downloaded archives; the installed gems stay | `gem pristine` may need a re-download | same | `GEM_HOME` | absent | GAP (low value) | none | [INFERENCE: RubyGems layout] [ASSUMPTION: pristine behaviour] |
| Installed gems | `<GEM_HOME>\gems`, `specifications`, `extensions`; user installs in %USERPROFILE%\.gem\ruby\<version> or %USERPROFILE%\.local\share\gem\ruby\<version> | DATA (installed libraries and tools) | | | | absent | Never. `gem cleanup` uninstalls old versions; it is the user's decision. | none | [VERIFIED: rubygems-defaults] [VERIFIED: rubygems-cleanup] |
| Bundler user cache | %USERPROFILE%\.bundle\cache (`BUNDLE_USER_CACHE`, or `BUNDLE_USER_HOME`\cache) | Cache | Re-fetch | same | Path | absent | GAP | none | [VERIFIED: bundler-config] (from a search extract) |
| Bundler config | %USERPROFILE%\.bundle\config | DATA (may hold credentials for private gem sources) | | | | absent | Never | none | [VERIFIED: bundler-config] (from a search extract) |
| Project gem cache | `<project>\vendor\cache` | DATA (project) | | | | | Never | none | [INFERENCE] |

### 4.6 C and C++ (vcpkg)

| Item | Paths | Class | Rebuild cost | Gate | Detect | Size | Fettle | winapp2 | Evidence |
|---|---|---|---|---|---|---|---|---|---|
| vcpkg binary cache | First valid of: `VCPKG_DEFAULT_BINARY_CACHE`, %LOCALAPPDATA%\vcpkg\archives, %APPDATA%\vcpkg\archives | Cache of built packages (zip archives) | Rebuild packages from source, which can take a long time | skipIfRunning `vcpkg.exe`; in-use gate | Path; variable (often HKLM, section 3.11) | absent | GAP | none | [VERIFIED: vcpkg] [VERIFIED: devdrive] |
| vcpkg clone | The user's vcpkg folder (`downloads`, `buildtrees`, `packages` inside it) | DATA in place: a git clone the user manages | | | | absent | Never | none | [INFERENCE: user-chosen clone location] |

### 4.7 Git and GitHub CLI

| Item | Paths | Class | Rebuild cost | Gate | Detect | Size | Fettle | winapp2 | Evidence |
|---|---|---|---|---|---|---|---|---|---|
| Git for Windows | %PROGRAMFILES%\Git (`ucrt64`, `usr`, `etc`, `cmd`, `unins000.*`) | DATA (the installed tool and its uninstaller). `Git\tmp` is empty on the test PC. | | | | Measured 444.8 MB | Never | none | [MEASURED: test PC, build 26300, folder walk] |
| Git settings | %USERPROFILE%\.gitconfig, %USERPROFILE%\.config\git | DATA | | | | `.gitconfig` present | Never | none | [MEASURED: test PC, build 26300, Test-Path] |
| Git credentials | %USERPROFILE%\.git-credentials (store helper), %USERPROFILE%\.gcm (`dpapi_store`, `store`), %USERPROFILE%\.ssh | DATA (secrets) | | | | absent | Never | none | [VERIFIED: gcm-store] [MEASURED: test PC, build 26300, absent] |
| Git Credential Manager | Uses Windows Credential Manager by default. Writes trace logs only where `GCM_TRACE` points. | No cache folder to clean | | | | | Not applicable | none | [VERIFIED: gcm-store] [VERIFIED: gcm-env] |
| Repositories | `<project>\.git` | DATA. `git gc` and `git maintenance` are the user's tools. | | | | | Never | none | [INFERENCE] |
| GitHub CLI settings | %APPDATA%\GitHub CLI (`config.yml`, `hosts.yml`) | DATA. `hosts.yml` records sign-ins and can hold a token. | | | | Measured: both files | Never | none | [MEASURED: test PC, build 26300, folder listing] [ASSUMPTION: token storage when no keyring] |
| GitHub CLI cache, state and data | %LOCALAPPDATA%\GitHub CLI | Mixed: go-gh uses this one folder for cache, state and data (extensions) on Windows | | | | Measured: four small hashed folders, `device-id`, `refresh.lock` | GAP. Not worth an item: the cache shares a folder with state. | none | [VERIFIED: gh-config] [MEASURED: test PC, build 26300, folder listing] |

## 5. Inventory: IDEs and game engines

### 5.1 Visual Studio Code

Paths come from the VS Code source (MIT licence). Only facts are used here. The user-data folder is %APPDATA%\Code; Insiders and VSCodium use sibling folders [ASSUMPTION: sibling folder names].

| Item | Paths | Class | Rebuild cost | Gate | Size | Fettle | winapp2 | Evidence |
|---|---|---|---|---|---|---|---|---|
| Chromium caches | `Cache`, `Code Cache`, `GPUCache`, the Dawn caches, `ShaderCache`, `GrShaderCache` in %APPDATA%\Code | Cache | Slower first start | skipIfRunning `Code.exe` | absent on the test PC (never started). On another Electron app: 145 MB of 485 MB. | GAP | Microsoft VS Code: `GPUCache` only | [INFERENCE: Electron uses Chromium's single-profile layout] [MEASURED: test PC, build 26300, Electron app folder walk] |
| Extension downloads | %APPDATA%\Code\CachedExtensionVSIXs | Cache | Re-download on the next update | skipIfRunning `Code.exe` | absent | GAP | none | [VERIFIED: vscode-env] |
| Profile cache | %APPDATA%\Code\CachedProfilesData | Cache | Rebuilt at start | same | absent | GAP | none | [VERIFIED: vscode-prof] |
| V8 code cache | %APPDATA%\Code\CachedData\<commit> | Cache. VS Code still creates it. Its own cleaner deletes other commits' folders after about 3 months on stable (1 week on Insiders), so the folder trims itself. | Slower first start | same | absent | GAP (low value) | none | [VERIFIED: vscode-main] [VERIFIED: vscode-ccc] |
| Logs and crash dumps | %APPDATA%\Code\logs, %APPDATA%\Code\Crashpad | Logs | None | same | absent | GAP | none | [VERIFIED: vscode-env] [VERIFIED: vscode-main] |
| Settings and state | %APPDATA%\Code\User (settings, keybindings, snippets, `globalStorage`, `workspaceStorage`, `History`) | DATA | | | absent | Never | Microsoft VS Code also deletes `Local Storage` and cookies, which are DATA: do not import. | [VERIFIED: vscode-env] [ASSUMPTION: `History` is local file history] |
| Unsaved editors | %APPDATA%\Code\Backups | DATA (hot exit) | | | absent | Never | none | [VERIFIED: vscode-env] |
| Extensions | %USERPROFILE%\.vscode\extensions | DATA (installed) | | | absent | Never | none | [ASSUMPTION: default extensions folder] |

### 5.2 Visual Studio

| Item | Paths | Class | Rebuild cost | Gate | Size | Fettle | winapp2 | Evidence |
|---|---|---|---|---|---|---|---|---|
| MEF component cache | %LOCALAPPDATA%\Microsoft\VisualStudio\<version>_<instance>\ComponentModelCache | Cache. Deleting it is the documented fix for "No exports were found". | Rebuilt at the next start (slower) | skipIfRunning `devenv.exe` | absent | GAP | Microsoft Visual Studio | [VERIFIED: vs-mef] [COMMUNITY: vs-mef-c1, vs-mef-c2] |
| Other per-instance caches | `MEFCacheBackup`, `TextMateCache`, WebView2 cache and logs in the same folder | Cache and logs | Small | same | absent | GAP | Microsoft Visual Studio | [COMMUNITY: winapp2-ini] |
| Installer package cache | %PROGRAMDATA%\Microsoft\VisualStudio\Packages (`CachePath`) | Installer cache. Repair and modify need it when there is no internet connection. | Re-download at the next modify or repair | Settings route only | absent | GAP. Refuse a direct delete. | Microsoft Visual Studio Installation Packages deletes it directly, except `Packages\_Instances`: do not import. | [VERIFIED: vs-cache] [VERIFIED: vs-policy] [COMMUNITY: winapp2-ini] |
| Burn package caches | %PROGRAMDATA%\Package Cache, %LOCALAPPDATA%\Package Cache | Installer cache, needed to repair and uninstall | Breaks repair and uninstall | | Measured 29.3 MB per-user (Python); Python's uninstall entry runs from it | Refused (REFERENCE section 6) | only some vendor-specific `*.log` rules | [MEASURED: test PC, build 26300, folder walk and HKCU Uninstall key] |
| Backup files | %DOCUMENTS%\Visual Studio <version>\Backup Files | DATA (recovery copies) | | | absent | Never; inside a protected root | Microsoft Visual Studio Backups deletes it: do not import. | [COMMUNITY: winapp2-ini] |
| Solution state | `<solution>\.vs` | DATA (project) | | | | Never | none | [INFERENCE] |

**Visual Studio's own route.**
- `vs_installer.exe --nocache` removes the cached packages of a product at its next operation [VERIFIED: vs-cache].
- The `KeepDownloadedPayloads` value (REG_DWORD, default 1) set to 0 removes cached payloads when the instance is next repaired or modified [VERIFIED: vs-policy].
- The installer reads `HKLM\SOFTWARE\Policies\Microsoft\VisualStudio\Setup` first, then `HKLM\SOFTWARE\Microsoft\VisualStudio\Setup`, then the WOW6432Node key [VERIFIED: vs-policy].

**What the setting really is.** It is a lasting, machine-wide change to how the installer behaves, not a one-off cleanup:
- It frees nothing until the next modify or repair.
- Every later Visual Studio operation stops keeping payloads, so repair and modify need the network from then on [VERIFIED: vs-cache].
- `-Restore` brings back the value, but not the deleted payloads.
- A value under the Policies key silently overrides the plain key. The item must detect a Policies value and report it instead of writing.

### 5.3 JetBrains IDEs and Android Studio

| Item | Paths | Class | Rebuild cost | Gate | Size | Fettle | winapp2 | Evidence |
|---|---|---|---|---|---|---|---|---|
| JetBrains system folder | %LOCALAPPDATA%\JetBrains\<Product><Version>: `caches`, `log`, `tmp` | Cache and logs | Re-indexing, from minutes to much longer on big projects | skipIfRunning `idea64.exe`, `pycharm64.exe`, `webstorm64.exe`, `rider64.exe`, `clion64.exe`, `goland64.exe`, `phpstorm64.exe`, `rubymine64.exe`, `datagrip64.exe`, `jetbrains-toolbox.exe` | absent | GAP | IntelliJ, PyCharm and WebStorm rules cover only the layout used before 2020.1 | [VERIFIED: jetbrains] [ASSUMPTION: subfolder names other than `log`] |
| JetBrains local history | %LOCALAPPDATA%\JetBrains\<Product><Version>\LocalHistory | DATA | | | absent | Never | The old IntelliJ rule deletes it: do not import. | [VERIFIED: jetbrains] |
| Old-version folders | %LOCALAPPDATA%\JetBrains\<Product><OldVersion> | Caches of versions no longer used. The IDE deletes them after 180 days when a major version is installed, and offers Help, Delete Leftover IDE Directories. | None | | absent | GAP (prefer the IDE's own command) | none | [VERIFIED: jetbrains] |
| JetBrains settings and plugins | %APPDATA%\JetBrains\<Product><Version> | DATA | | | absent | Never | none | [VERIFIED: jetbrains] |
| Android Studio system | %LOCALAPPDATA%\Google\AndroidStudio<Version> (caches, `log`) | Cache and logs | Re-indexing | skipIfRunning `studio64.exe`; Gradle daemons hold files | absent | GAP | The Android Studio rule covers only the old %USERPROFILE%\.AndroidStudio* layout. | [VERIFIED: as-trouble] |
| Android Studio settings | %APPDATA%\Google\AndroidStudio<Version> | DATA | | | absent | Never | none | [VERIFIED: as-trouble] |
| Android user cache | %USERPROFILE%\.android\cache (`ANDROID_USER_HOME`) | Cache | Re-download | skipIfRunning `adb.exe` | absent | GAP | Android SDK Tools | [VERIFIED: android-vars] [COMMUNITY: winapp2-ini] |
| Android emulator images | %USERPROFILE%\.android\avd (`ANDROID_AVD_HOME`) | DATA (very large disk images) | | | absent | Never | none | [VERIFIED: android-vars] |
| Android SDK | `ANDROID_HOME`, usually %LOCALAPPDATA%\Android\Sdk | DATA (installed SDK) | | | absent | Never | Android SDK Tools (temp only) | [VERIFIED: android-vars] [ASSUMPTION: default path] |

### 5.4 Unity and Unreal Engine

| Item | Paths | Class | Rebuild cost | Gate | Size | Fettle | winapp2 | Evidence |
|---|---|---|---|---|---|---|---|---|
| Unity package cache | %LOCALAPPDATA%\Unity\cache\upm (`db`, `git-lfs`, `packages`; `packages` is obsolete since Unity 6) | Cache. Since 2023.2.0f1, the `db` cache (not `git-lfs`) is capped at 10 GB with least-recently-used eviction. | Re-download packages | skipIfRunning `Unity.exe`, `Unity Hub.exe` | absent | GAP | none (only per-game Unity rules) | [VERIFIED: unity-upm] |
| Unity package cache, system account | %ALLUSERSPROFILE%\Unity\cache\upm | Cache | Re-download | same | absent | GAP (admin) | none | [VERIFIED: unity-upm] |
| Unity Editor logs | %LOCALAPPDATA%\Unity\Editor\Editor.log, `upm.log`. Since Unity 6 the default log is per project. | Logs | None | same | absent | GAP | none | [VERIFIED: unity-log] (from a search extract) |
| Unity GI cache | In Unity's `Caches` folder, shared by all projects; commonly %LOCALAPPDATA%\Unity\Caches\GiCache | Cache of lighting intermediates. Unity advises clearing it only as a last resort, and says deleting it by hand while the Editor runs is not safe. | Longer next bake. Baked lightmaps stay in the project. | skipIfRunning `Unity.exe` | absent | GAP | none | [VERIFIED: unity-gi] [VERIFIED: unity-prefs] [ASSUMPTION: exact folder; the pages give none] [INFERENCE: baked results live in the project] |
| Unity Asset Store downloads | %APPDATA%\Unity\Asset Store-5.x (`ASSETSTORE_CACHE_PATH`) | DATA in practice: downloaded purchases | Re-download from the account | | absent | Never by default | none | [VERIFIED: unity-store] (from a search extract) |
| Unity project library | `<project>\Library` | DATA (project) | Full re-import | | | Never | none | [INFERENCE] |
| Unreal local DDC, per user, 5.3 and older | %LOCALAPPDATA%\UnrealEngine\Common\DerivedDataCache | Cache. Epic calls DDC content disposable. The old local DDC deletes files unused for 8 days. | Shaders and assets rebuild, which can take hours | skipIfRunning `UnrealEditor.exe` | absent | GAP | none | [VERIFIED: ue-ddc] [COMMUNITY: ue-ddc-c, the usual per-user path for launcher-installed engines] |
| Unreal local DDC in the engine folder | `<engine>\Engine\DerivedDataCache` of an installed engine, under %PROGRAMFILES% | Cache, but inside an installed program | Hours | | absent | Refuse: it sits in Program Files and would need admin rights | none | [VERIFIED: ue-ddc] [INFERENCE: launcher installs engines under Program Files] |
| Unreal Zen DDC, 5.4 and later | %PROGRAMDATA%\Epic\Zen\Data (Epic FAQ) or %LOCALAPPDATA%\UnrealEngine\Common\Zen\Data (community reports) | Cache served by `zenserver.exe` | Hours | Report only. `zenserver.exe` serves it, and its location is disputed. | absent | GAP | none | [VERIFIED: ue-ddc] [COMMUNITY: user reports] |
| Unreal Zen server | %PROGRAMDATA%\Epic\Zen\Install | DATA (binary) | | | absent | Never | none | [VERIFIED: ue-ddc] |
| Epic vault cache | %PROGRAMDATA%\Epic\EpicGamesLauncher\VaultCache (can be moved) | Cache of marketplace downloads | Re-download, often GBs | skipIfRunning `EpicGamesLauncher.exe` | absent | GAP | none | [COMMUNITY: epic-vault] |
| Unreal project folders | `<project>\DerivedDataCache`, `Intermediate`, `Saved`, `Binaries` | DATA (project) | | | | Never | none | [INFERENCE] |

## 6. Inventory: containers and virtual machines

| Item | Paths | Class | Rebuild cost | Gate | Size | Fettle | winapp2 | Evidence |
|---|---|---|---|---|---|---|---|---|
| Docker Desktop data disk | %LOCALAPPDATA%\Docker\wsl\disk\docker_data.vhdx (older: `wsl\data\ext4.vhdx`); the location can be changed in Settings | DATA: images, containers, volumes and the build cache | | Report only: show the size, point to `docker system prune` | absent | GAP (report only) | none | [VERIFIED: docker-settings] [COMMUNITY: docker-c1, docker-c2] |
| Docker build cache and dangling images | inside the disk | Cache inside DATA | | The user runs `docker system prune`. `--volumes` adds anonymous volumes only; named volumes always stay, so expect less space back than the disk size suggests. | | Never directly | none | [VERIFIED: docker-prune] |
| Docker Desktop logs | %LOCALAPPDATA%\Docker\log | Logs | None | skipIfRunning `Docker Desktop.exe`, `com.docker.backend.exe` | absent | GAP | none | [ASSUMPTION: folder name] |
| Docker CLI config | %USERPROFILE%\.docker\config.json | DATA (credential settings) | | | absent | Never | none | [ASSUMPTION] |
| WSL distributions | Each distribution's `ext4.vhdx` | DATA | | | WSL installed, no distributions | Refused (REFERENCE section 6) | none | [MEASURED: test PC, build 26300, wsl --list --verbose] |

## 7. Inventory: installer and update caches next to developer tools

| Item | Paths | Class | Rebuild cost | Size | Fettle | winapp2 | Evidence |
|---|---|---|---|---|---|---|---|
| WinGet downloads | %TEMP%\WinGet | Temp (downloaded installers) | Re-download | Measured 427.7 MB | `sys.temp.user` (with its age filter) | none | [MEASURED: test PC, build 26300, folder walk] |
| WinGet logs | %LOCALAPPDATA%\Packages\Microsoft.DesktopAppInstaller_8wekyb3d8bbwe\LocalState\DiagOutputDir | Logs. By default WinGet deletes logs older than 7 days or beyond 128 MB in total, and each log file wraps at 16 MB. | None | Measured about 16 MB | GAP. Little value, because WinGet limits them itself. | Windows Package Manager | [VERIFIED: winget] [MEASURED: test PC, build 26300, folder walk] |
| Squirrel installer temp | %LOCALAPPDATA%\SquirrelTemp | Temp and logs | None | Measured: one log | GAP (small) | Discord, GitHub Desktop, Microsoft Teams, Squirrel.Windows | [MEASURED: test PC, build 26300] [COMMUNITY: winapp2-ini] |

## 8. Inventory: game launchers and games

General rules for this section:
- Launchers are per-user. Some keep files in %PROGRAMDATA% or in their install folder.
- Steam's install folder has had loose permissions. NVD records that Steam 2.10.91.91 gave the Users group read and write access to its install folder, which let local users plant a Trojan `steam.exe` [VERIFIED: steam-cve] [COMMUNITY: steam-edb, steam-reg]. Forum users report Users Full control on fresh installs today, and say Steam offers to repair its folder when the rights are reduced [COMMUNITY: steam-perm]. There is no vendor statement.
- Fettle should therefore treat `<Steam>` as user-writable. The Steam folder comes from `HKCU\Software\Valve\Steam` and libraries from `steamapps\libraryfolders.vdf`, and the user can write both. Elevated runs use only the catalog default `<Steam>` through SafeFs and skip library paths with "run without elevation" (E9).
- No launcher binary may ever be run.

| Item | Paths | Class | Rebuild cost | Gate | Detect | Fettle | winapp2 | Evidence |
|---|---|---|---|---|---|---|---|---|
| Steam web caches | %LOCALAPPDATA%\Steam\htmlcache; `<Steam>\appcache\httpcache` | Cache (embedded browser and HTTP) | Slower store pages. May sign out of the web views. | skipIfRunning `steam.exe`, `steamwebhelper.exe` | `HKCU\Software\Valve\Steam`; default `<Steam>` is %PROGRAMFILES(X86)%\Steam | GAP | Steam | [COMMUNITY: winapp2-ini] [ASSUMPTION: sign-out effect] |
| Steam library artwork | `<Steam>\appcache\librarycache` | Cache (game artwork for the library view) | Artwork downloads again | same | same | GAP | none | [ASSUMPTION: role, from community descriptions; not in winapp2] |
| Steam app and package metadata | `<Steam>\appcache\appinfo.vdf`, `packageinfo.vdf` | Cache of metadata Steam fetches from its servers | Steam must fetch it again; offline mode may not start | | | Never by default | none | [ASSUMPTION: community reports say Steam rebuilds `appcache`; no vendor source read] |
| Steam depot cache | `<Steam>\depotcache` | Cache (manifests) | Re-download manifests | skipIfRunning `steam.exe`, `steamwebhelper.exe` | same | GAP | Steam | [COMMUNITY: winapp2-ini] |
| Steam logs and dumps | `<Steam>\logs`, `<Steam>\dumps` | Logs | None | same | same | GAP | Steam | [COMMUNITY: winapp2-ini] |
| Steam shader caches | `<library>\steamapps\shadercache\<appid>` | Cache (per-game compiled shaders) | Stutter, or a compile step at the next launch | skipIfRunning `steam.exe` | Libraries listed in `steamapps\libraryfolders.vdf` | GAP | Steam Games | [COMMUNITY: steam-shader, winapp2-ini] [ASSUMPTION: library list file] |
| Steam download staging | `<library>\steamapps\downloading`, `steamapps\temp`, `steamapps\workshop\downloads`, `workshop\temp` | Temp (unfinished downloads) | A paused download starts again | skipIfRunning `steam.exe` | same | GAP | Steam Games | [COMMUNITY: winapp2-ini]. Steam's own Settings, Downloads, Clear Download Cache is the vendor route; it restarts Steam [COMMUNITY: steam-faq, page not readable]. |
| Steam per-game files | `<library>\steamapps\common\<game>\Cache`, `_CommonRedist` | Unknown per game | | | | Never. winapp2 needs per-game exclusions here because some games keep data in `Cache`, and it warns to launch each game once before deleting redistributables. | Steam Games, Steam Installers | [COMMUNITY: winapp2-ini] |
| Steam user data | `<Steam>\userdata`, `<Steam>\config`, `steamapps\common`, `steamapps\workshop\content`, `*.acf` | DATA (local saves, settings, installed games and their records) | | | | Never | Steam deletes some caches inside `userdata` | [INFERENCE] |
| Epic web cache, legacy launcher | %LOCALAPPDATA%\EpicGamesLauncher\Saved\webcache, `webcache_4147`, `webcache_4430` | Cache | Slower launcher pages | skipIfRunning `EpicGamesLauncher.exe`, `EpicWebHelper.exe` | `HKCU\Software\Epic Games\EpicGamesLauncher` | GAP | Epic Games Launcher (`WebCache*`) | [VERIFIED: epic-web] (from a search extract) |
| Epic web cache, new launcher | not documented | Cache | | | | GAP. Epic's route is Settings, About, Cached data, Clear and restart. Fix text only. | none | [VERIFIED: epic-web] (from a search extract) |
| Epic logs and crashes | %LOCALAPPDATA%\EpicGamesLauncher\Saved\Logs, `Saved\Crashes` | Logs | None | same | same | GAP | Epic Games Launcher | [COMMUNITY: winapp2-ini] |
| Epic install records | `Manifests` under %PROGRAMDATA%\Epic\EpicGamesLauncher | DATA (the launcher forgets installed games without them) | | | | Never | none | [ASSUMPTION: folder role] |
| EA app caches and logs | %LOCALAPPDATA%\Electronic Arts\EA Desktop\`*Cache`, `Logs`; %LOCALAPPDATA%\EADesktop\cache; %PROGRAMDATA%\EA Desktop\Logs | Cache and logs | May need sign-in | skipIfRunning `EADesktop.exe`, `EABackgroundService.exe` | `HKLM\SOFTWARE\Electronic Arts\EA Desktop` | GAP | EA App | [COMMUNITY: winapp2-ini, ea-forum]. EA's vendor route is Help, App recovery, Clear cache [COMMUNITY: ea-help, page not read]. |
| Ubisoft Connect caches | `<Ubisoft Game Launcher>\Cache\assets`, `Cache\http*`, `Logs` | Cache and logs | Slower launcher | skipIfRunning `UbisoftConnect.exe`, `upc.exe` | Path; default under %PROGRAMFILES(X86)%\Ubisoft | GAP | Ubisoft Connect | [COMMUNITY: winapp2-ini]. No official article found. |
| Ubisoft saves | `<Ubisoft Game Launcher>\savegames` | DATA | | | | Never | none | [COMMUNITY: user reports] |
| Battle.net caches and logs | %LOCALAPPDATA%\Battle.net\`*Cache`, `BrowserCaches`, `Logs`; %LOCALAPPDATA%\Blizzard Entertainment\Battle.net\Cache; logs under %PROGRAMDATA%\Battle.net | Cache and logs | Slower client | skipIfRunning `Battle.net.exe`, `Agent.exe` | `HKCU\Software\Blizzard Entertainment\Battle.net` | GAP | Battle.net | [COMMUNITY: winapp2-ini]. Blizzard's own fix is to delete %PROGRAMDATA%\Battle.net with every Blizzard process closed, after which the app may forget install locations [VERIFIED: activision]. |
| GOG Galaxy | %PROGRAMDATA%\GOG.com\Galaxy\`logs`, `crashdumps`, `webcache`, `temp\desktop-galaxy-updater` | Cache and logs | Slower client | skipIfRunning `GalaxyClient.exe` | `HKCU\Software\GOG.com\Galaxy` | GAP | GOG Galaxy | [COMMUNITY: winapp2-ini] |
| Riot Client | %LOCALAPPDATA%\Riot Games\Riot Client\Logs, `Crashes` | Logs | None | skipIfRunning `RiotClientServices.exe`, `RiotClientUx.exe` | Path | GAP | Riot Client (also deletes cookies) | [VERIFIED: riot-logs] [COMMUNITY: winapp2-ini] |
| Riot Vanguard and replays | Vanguard install folder; Documents\League of Legends replays | DATA (anti-cheat driver; user recordings) | | | | Never | none | [VERIFIED: riot-uninst] |
| Minecraft Java logs | %APPDATA%\.minecraft\logs, `crash-reports`, `webcache2` | Logs and cache | None | skipIfRunning `MinecraftLauncher.exe`, `javaw.exe` | Path | GAP | Minecraft | [VERIFIED: mc-hopper] [COMMUNITY: mc-fabric, winapp2-ini] |
| Minecraft worlds | %APPDATA%\.minecraft\saves, `screenshots`, `resourcepacks`, `mods`, `options.txt` | DATA | | | | Never | none | [VERIFIED: mc-hopper] |
| Roblox | %LOCALAPPDATA%\Roblox\Logs, `Downloads`; %TEMP%\Roblox | Logs and cache | None | skipIfRunning `RobloxPlayerBeta.exe`, `RobloxStudioBeta.exe` | Path | GAP (`%TEMP%` part: `sys.temp.user`) | Roblox | [COMMUNITY: roblox-dev, winapp2-ini] [VERIFIED: roblox-help] |
| Roblox app | %LOCALAPPDATA%\Roblox\Versions | DATA (the installed app) | | | | Never | none | [COMMUNITY: roblox-dev] |
| Xbox app | `Microsoft.GamingApp` and `Microsoft.Xbox*` package folders | App state | Sign-in | `appxreset` (Reset-AppxPackage) | Appx | Reset not offered today. Debloat items exist (`bloat.ms.gamingapp`, `bloat.ms.xboxgamingoverlay`, and others). | Microsoft Xbox. It also deletes `LocalState\PlayReady` (DRM licences), every file in `Microsoft.Xbox*\AC` and `Microsoft.Gaming*\AC`, and the system profile's Gaming Services `LocalState`: do not import. | [MEASURED: test PC, build 26300, Get-AppxPackage] [COMMUNITY: winapp2-ini] |
| Xbox installed games | %SYSTEMDRIVE%\XboxGames, Gaming Services | DATA | | | | Never | Microsoft Xbox (Gaming Services cache) | [INFERENCE] |
| Game Bar captures | %USERPROFILE%\Videos\Captures | DATA | | | | Never | none | [MEASURED: test PC, build 26300, 1 file] |

## 9. Inventory: GPU drivers and shader caches

The test PC has no vendor GPU, so every vendor path below was absent there [MEASURED: test PC, build 26300, path probes].

Shader caches rebuild by themselves. The cost is stutter or longer loads the first time each game runs. A driver update usually invalidates them anyway [INFERENCE: caches are keyed per driver version, as NVIDIA's `PerDriverVersion` folder name suggests]. The existing items are correctly `safe`, not pre-checked, `perf: slower-short`, and part of the Deep preset.

Machine-wide GPU folders sit in trees that users can modify. %PROGRAMDATA% gives Users write access to subfolders that keep inheritance, and the drive root gives Authenticated Users modify-class access to folders created below it [MEASURED: test PC, build 26300, Get-Acl, section 1.3]. Unless an installer resets the permissions, every "Admin: yes" row below works in a user-writable tree.

| Item | Paths | Class | Rebuild cost | Admin | Fettle | winapp2 | Evidence |
|---|---|---|---|---|---|---|---|
| DirectX shader cache | %LOCALAPPDATA%\D3DSCache | Cache | Shader stutter | no | `sys.d3dscache` | Microsoft DirectX Shader Cache | [MEASURED: test PC, build 26300, 0.7 MB] |
| DirectX shader cache, system profile | %WINDIR%\System32\config\systemprofile\AppData\Local\D3DSCache | Cache | Small | yes | GAP. Do not add: it is inside the System32 deny zone and measured 0.4 MB. | Microsoft DirectX Shader Cache | [MEASURED: test PC, build 26300, 0.4 MB] |
| NVIDIA DX and GL caches | %LOCALAPPDATA%\NVIDIA\DXCache, `GLCache` | Cache | Stutter | no | `sys.gpu.nvidia` | NVIDIA Shader Cache (`%LocalAppData%\NVIDIA\*Cache`) | [COMMUNITY: winapp2-ini] |
| NVIDIA NV_Cache | %LOCALAPPDATA%\NVIDIA Corporation\NV_Cache | Cache | Stutter | no | GAP (extend `sys.gpu.nvidia`) | NVIDIA Shader Cache | [COMMUNITY: winapp2-ini] |
| NVIDIA LocalLow caches | %LOCALLOWAPPDATA%\NVIDIA\PerDriverVersion\DXCache, %LOCALLOWAPPDATA%\NVIDIA\DXCache | Cache | Stutter | no | GAP (extend `sys.gpu.nvidia`) | NVIDIA Shader Cache | [COMMUNITY: winapp2-ini] |
| GPU caches in app containers | %LOCALAPPDATA%\Packages\*\AC\NVIDIA Corporation\NV_Cache, `...\AC\*\NVIDIA Corporation\NV_Cache`, `...\AC\NVIDIA\DXCache`, `...\AC\AMD\DxCache`, `...\AC\*\AMD\DxCache` | Cache. Store and Game Pass games run in app containers, so their drivers write here. | Stutter | no | GAP. `sys.temp.appx` covers only `AC\Temp` and `AC\INetCache`. Extend `sys.gpu.nvidia` and `sys.gpu.amd` with `os.min` 9200 actions. | NVIDIA Shader Cache; AMD | [COMMUNITY: winapp2-ini] [INFERENCE: role of `AC` folders] |
| CUDA compute cache | %APPDATA%\NVIDIA\ComputeCache (`CUDA_CACHE_PATH`) | Cache of compiled CUDA kernels. Default limit 1 GiB on desktop, maximum 4 GiB; older binaries are evicted. | The first run of CUDA programs recompiles, which for machine-learning workloads can take a long time | no | GAP. A separate opt-in item, not part of `sys.gpu.nvidia`, so it stays out of Deep. | NVIDIA Shader Cache | [VERIFIED: cuda-env] |
| NVIDIA caches, machine-wide | %PROGRAMDATA%\NVIDIA Corporation\NV_Cache; system profile and LocalService copies | Cache | Stutter | yes | GAP | NVIDIA Shader Cache | [COMMUNITY: winapp2-ini] |
| NVIDIA driver downloads | %PROGRAMDATA%\NVIDIA Corporation\Downloader (keep its `config` folder and `status.json`) | Installer cache, 1.4 GB to over 4 GB | Re-download to reinstall or roll back | yes | GAP | NVIDIA Geforce Experience | [COMMUNITY: nv-htg] |
| NVIDIA extraction folder | %SYSTEMDRIVE%\NVIDIA (`DisplayDriver`) | Installer leftovers, not needed after install | Re-download to reinstall | yes | GAP | none. No winapp2 rule names %SystemDrive%\NVIDIA or `DisplayDriver`; NVIDIA Graphics Drivers has only %ProgramData% log and telemetry keys. | [COMMUNITY: nv-toms, nv-htg, winapp2-ini] |
| NVIDIA app caches and logs | %LOCALAPPDATA%\NVIDIA Corporation\NVIDIA App\CefCache (cache subfolders) and `*.log` | Cache and logs | None | no | GAP | NVIDIA App | [COMMUNITY: winapp2-ini] |
| AMD shader caches | %LOCALAPPDATA%\AMD\DxCache, `DxcCache`, `GLCache`, `VkCache` | Cache. AMD's ADLX API documents a "reset shader cache" operation that clears the disk cache. | Stutter | no | `sys.gpu.amd` | AMD | [VERIFIED: amd-adlx] [COMMUNITY: winapp2-ini] |
| AMD LocalLow shader cache | %LOCALLOWAPPDATA%\AMD\DxCache | Cache | Stutter | no | GAP (extend `sys.gpu.amd`) | AMD | [COMMUNITY: winapp2-ini] |
| AMD Radeon Software caches | %LOCALAPPDATA%\AMD\RadeonSoftware\Cache, `RadeonSoftware\vkcache`, the `*Cache*` folders in `RadeonSoftware\QtWebEngine\Default`; `*.log` in %LOCALAPPDATA%\AMD\CN | Cache (embedded browser, app cache) and logs | Slower panel start | no | GAP. Take only cache folders and logs; the QtWebEngine profile also holds cookies and site data. | AMD | [COMMUNITY: winapp2-ini] |
| AMD extraction folder | %SYSTEMDRIVE%\AMD | Installer leftovers. Newer chipset drivers may need it to uninstall. | Re-download | yes | GAP | AMD (`REMOVESELF`) | [COMMUNITY: amd-c1, amd-c2, winapp2-ini] |
| Intel shader cache | %LOCALLOWAPPDATA%\Intel\ShaderCache | Cache | Stutter | no | `sys.gpu.intel` | Intel Shader Cache | [COMMUNITY: winapp2-ini] |
| Intel shader cache, machine-wide | %PROGRAMDATA%\Intel\ShaderCache; the LocalService LocalLow copy | Cache | Stutter | yes | GAP | Intel Shader Cache | [COMMUNITY: winapp2-ini] |
| Intel installer leftovers | %SYSTEMDRIVE%\Intel (`Logs`, `*.log`, `GfxCPLBatchFiles`) | Logs and installer leftovers | None | yes | GAP (low value; absent on the test PC) | Intel; Intel Graphics Driver | [COMMUNITY: winapp2-ini] [MEASURED: test PC, build 26300, absent] |
| Intel DSA downloads | %PROGRAMDATA%\Intel\DSA\Downloads (the default). It can be moved, but the new location "cannot contain hard links, junction points, or symbolic links". | Installer cache | Re-download | yes | GAP | Intel DSA covers `Data` and `Logs`, not `Downloads` | [VERIFIED: intel-dsa] [COMMUNITY: intel-c1] |

## 10. winapp2 coverage for this area

winapp2.ini version 261121 has 4,068 entries and is licensed CC BY-SA 4.0 [COMMUNITY: winapp2, winapp2-lic]. Fettle imports it only on request with `-Winapp2`, and refuses user-data roots for it (REFERENCE section 2).

- **Covered well:**
  - launchers: Steam, Epic, EA, Ubisoft, Battle.net, GOG, Riot, Minecraft, Roblox;
  - GPU caches, including the app-container copies, AMD Radeon Software caches, and the NVIDIA, AMD and Intel machine-wide caches and logs;
  - driver leftovers: %SYSTEMDRIVE%\AMD, and logs in %SYSTEMDRIVE%\Intel;
  - the DirectX shader cache;
  - old-layout IDE caches;
  - Composer and the NuGet HTTP cache.
- **Not covered at all:**
  - JavaScript tools: npm, Yarn, pnpm, Bun, Deno, node-gyp, the Electron download cache, Playwright, Puppeteer, Cypress;
  - Python and machine-learning tools: uv, Poetry, conda, Hugging Face, PyTorch, Ollama;
  - other language toolchains: Maven, Gradle caches (it has only `*.log`), Cargo, Go, RubyGems, Bundler, vcpkg;
  - containers: Docker;
  - engines and IDEs: Unity editor caches, Unreal DDC, the Epic vault cache, VS Code's own cache folders, the JetBrains layout from 2020.1 on, `Google\AndroidStudio`;
  - Steam `appcache\librarycache`;
  - the NuGet global packages folder and %SYSTEMDRIVE%\NVIDIA.

  [COMMUNITY: winapp2-ini, searched in memory]
- **Rules that delete DATA and must not be imported:**
  - Visual Studio Backup Files in Documents (Fettle already refuses Documents);
  - VS Code `Local Storage` and cookies;
  - IntelliJ `LocalHistory` in the old layout;
  - Xbox `LocalState\PlayReady`, everything in the Xbox and Gaming packages' `AC` folders, and the system profile's Gaming Services `LocalState`;
  - a direct delete of `%PROGRAMDATA%\Microsoft\VisualStudio\Packages` (it keeps only `_Instances`).
- **Licence:** importing winapp2 entries into the embedded catalog would bring CC BY-SA 4.0 share-alike terms with them. Cite paths as facts and write Fettle's own items instead.

## 11. Recommendations for Fettle

### 11.1 Principles

1. Every new item in this area is opt-in (`default: false`), `admin: false` unless the path is machine-wide, and `risk` no higher than `moderate`.
2. Fettle never runs a developer tool, launcher or vendor utility to clean. This is a new policy (section 2.1). Where only the tool can clean safely, the item is report-only, and its `fix` text names the command for the user to run.
3. Nothing in this area closes a program, whatever "Close running apps" says. Items skip while their programs run (section 3.6).
4. Caches that programs run from, or that projects link into, pass the in-use gate before any delete (section 3.5). A rename is used only so tools never see a half-deleted cache.
5. A moved cache is followed only when its marker is present. A user-chosen location must be inside the current profile. An admin-chosen location from the HKLM environment may be outside it (sections 3.1, 3.2 and 3.11).
6. Machine-wide items in this area work in user-writable trees. They always go through SafeFs and never use the restart queue (E13).
7. Paths that the user can choose (HKCU, `.vdf` files, config files) are never cleaned by an elevated run outside the profile.
8. The never-touch list in section 11.5 is enforced by the lint, for any catalog.

### 11.2 Engine features

| # | Feature | What it does | Guardrail | Mirror and tests |
|---|---|---|---|---|
| E1 | `cacheRoot` resolver | Reads an environment variable (registry when elevated), then one key of one config file as text, then the default (section 3.1). Classifies the result as user-chosen or admin-chosen. | Marker required; not a reparse point; not a protected root, drive root, %WINDIR% or %PROGRAMFILES%. User-chosen: inside the profile. Admin-chosen: fixed local volume. Otherwise report only. When elevated, SafeFs as usual. | Pure function in `dev/fettle_ref.py`, with corpus cases for moved, outside-profile, HKLM versus HKCU, junction, drive-root and missing-marker paths. |
| E2 | `marker` and `reportIfMarker` | A relative path that must exist before anything is deleted; and markers that turn the item into a report (pnpm `projects` or `links`, Bun `links`, the Hugging Face shared-blob marker). | Missing marker: skip with a reason. | Corpus. |
| E3 | `atomic` rename | After E11 passes: opens the parent by handle, renames the cache root relative to it to `<name>.fettle-del-<run id>`, checks the final path, journals run id, name and file ID, then deletes the renamed tree through SafeFs. | Not an in-use test. Leftovers are deleted only from the journal, and only if the file ID still matches; never by name pattern. Never at or above a protected root. | Self-test: a planted `x.fettle-del-1` folder that is not in the journal survives the next run. A journaled leftover whose file ID changed is refused. |
| E4 | `skipIfRunning`, `skipIfImageUnder` | A list of process names, and an option to skip while any process image is under the item's paths. Session-only for per-user paths, all sessions for %PROGRAMDATA% and drive-root paths. Skips even when "Close running apps" is on. Never closes anything. | Lint: no `closeApps` on `app.dev`, `app.ide`, `game` or GPU-installer items. | Self-test with a process Fettle starts, run with and without `-CloseApps`: the item skips and the process survives. |
| E5 | `report` action | Measures size and the hard-link share, and prints a hint (a native command or a vendor menu path). Never changes anything. | Counted as "nothing to clean" for relevance only when the folder is absent. | Lint: a report action has no delete fields. |
| E6 | Hard-link-aware sizes | Counts each file once by volume serial number plus 128-bit file ID (`FileIdInfo`), with the 64-bit ID on Windows 7; shows bytes shared with other links (section 3.3). | Open only files whose link count is above 1, or read IDs per folder. On ReFS, label the figure an upper bound. | Corpus with a linked pair; self-test on NTFS. |
| E7 | `firstPatterns` | Deletes matching files before the rest (NuGet `*.nupkg.metadata`). | | Corpus. |
| E8 | CACHEDIR.TAG check | Validates the 43-byte signature when an item names it as its marker. | Never a reason to delete an unlisted folder. | Corpus. |
| E9 | Steam library discovery | Reads `libraryfolders.vdf` as text, for library paths. | Unelevated runs only: an elevated run skips library paths with "run without elevation". Each path must hold `steamapps`, must not be a drive root, and goes through E1's checks except the profile rule. Never queued for restart. | Corpus with a hostile `.vdf`; self-test that an elevated run skips. |
| E10 | Item flag `redownload` | Tells the GUI that the cost is network traffic, not lost work. | | Lint: allowed only on cache items. |
| E11 | In-use gate | Before any delete: skip if a process image is under the root; skip if a process command line names a path under the root; skip if Restart Manager names a holder of the root's `*.exe`, `*.dll`, `*.node` or `*.pyd` files, in batches within the 200-file cap. | Over the item's code-file limit: skip, do not guess. Names the programs in the result. | Self-test reproducing section 3.5: a child holding a cache DLL as an image, and a child holding a cache file through a hard link, both make the item skip. |
| E12 | SafeFs attribute rule | Elevated: when `NumberOfLinks` is above 1, never clear read-only; skip the file. The path-based fallback clears read-only on folders as well as files. | | Corpus: read-only file in a read-only folder, with SafeFs and with the fallback; a read-only file with two links. |
| E13 | No restart queue in this area | `-DeleteAtRestart` never applies to items in this note. The existing runtime rule already refuses user-modifiable locations; the lint makes it explicit. | | Lint; self-test that a GPU installer item never queues. |
| E14 | `os.min` by Windows feature | 9200 for app-container paths and `FileIdInfo`; 22621 for Dev Drive handling. Tool versions are left to detection (section 3.12). | | Lint. |

### 11.3 Changes to existing items

| Item | Change | Why |
|---|---|---|
| `sys.gpu.nvidia` | Add %LOCALAPPDATA%\NVIDIA Corporation\NV_Cache, %LOCALLOWAPPDATA%\NVIDIA\DXCache, %LOCALLOWAPPDATA%\NVIDIA\PerDriverVersion\DXCache, and the app-container NVIDIA caches (with `os.min` 9200). Detect on any of them. Keep `safe`. Do not add ComputeCache. | The current item misses most of NVIDIA's per-user shader caches. These paths join Deep through the existing item; the maintainer should confirm (section 12). |
| `sys.gpu.amd` | Add %LOCALLOWAPPDATA%\AMD\DxCache and the app-container AMD caches (with `os.min` 9200). | Same reason. |
| `sys.gpu.intel` | Keep as is. Add a separate admin item for the machine-wide caches. | Per-user and admin paths should not share an item. |
| `app.dev.nuget` | Keep. Add a description line saying the global packages folder is a separate, moderate item. | Clarity. |
| `app.dev.npm` | Exclude `_npx`. Mention that `_cacache`, `_tuf` and `_logs` are included. Move `_npx` to the new gated item `app.dev.npx`. | npm's own `clean` never touches `_npx`, and deleting it can break a running `npx` server. Today the item deletes it with no gate. |
| Path-based fallback in `Invoke-FettleFilesInRoot` | Clear read-only on folders before deleting them. | Go module cache folders stay today when SafeFs is not available (section 3.4). |

### 11.4 New items

All new items are `default: false`. Gates are from sections 3.5 and 3.6.

**Group "Developer caches" (category Applications).**

| id | Paths | Risk | Admin | Gate | Perf and flags | Evidence |
|---|---|---|---|---|---|---|
| `app.dev.npx` | %LOCALAPPDATA%\npm-cache\_npx | low | no | E11 (command lines naming `_npx`, Restart Manager on `*.node`) | space, redownload. Fix text: `npm cache npx rm --force`. | verified |
| `app.dev.yarn` | %LOCALAPPDATA%\Yarn\Cache; %LOCALAPPDATA%\Yarn\Berry\cache; %USERPROFILE%\.yarn\berry\cache | low | no | E11; atomic | space, redownload | verified |
| `app.dev.pnpm.cache` | %LOCALAPPDATA%\pnpm-cache | low | no | atomic | space | verified |
| `app.dev.pnpm.store` | %LOCALAPPDATA%\pnpm\store | n/a (report) | no | report: `pnpm store prune` | | verified |
| `app.dev.corepack` | %LOCALAPPDATA%\node\corepack | low | no | E11; atomic | space, redownload | verified |
| `app.dev.bun` | %USERPROFILE%\.bun\install\cache | low | no | skipIfRunning `bun.exe`; report-only when `links` exists | space, redownload; hard-link note. Fix text: `bun pm cache rm`. | verified |
| `app.dev.deno` | %LOCALAPPDATA%\deno | low | no | skipIfRunning `deno.exe`; E11 | space, redownload | verified |
| `app.dev.nodetools` | %LOCALAPPDATA%\node-gyp\Cache, %LOCALAPPDATA%\electron\Cache, %LOCALAPPDATA%\electron-builder\Cache | low | no | atomic per folder | space, redownload | verified and inference |
| `app.dev.testbrowsers` | %LOCALAPPDATA%\ms-playwright, %USERPROFILE%\.cache\puppeteer, %LOCALAPPDATA%\Cypress\Cache | moderate | no | E11 with `skipIfImageUnder`; atomic | space, redownload. Tests fail until the browsers are installed again. | verified |
| `app.dev.uv` | %LOCALAPPDATA%\uv\cache | low | no | E11 with `skipIfImageUnder`; skipIfRunning `uv.exe`, `uvx.exe`; atomic | space, redownload. Centralized project environments are recreated. Fix text: `uv cache prune`. | verified |
| `app.dev.poetry` | %LOCALAPPDATA%\pypoetry\Cache, excluding `virtualenvs` | low | no | atomic per subfolder | space, redownload | verified |
| `app.dev.conda.tarballs` | `*.conda`, `*.tar.bz2` in resolved `pkgs_dirs` | low | no | skipIfRunning `conda.exe` | space | verified |
| `app.dev.conda.pkgs` | resolved `pkgs_dirs` | n/a (report) | no | report: `conda clean -p` | | verified |
| `app.dev.hf.xet` | %USERPROFILE%\.cache\huggingface\xet\*\shard-cache; never `staging` | low | no | E11 (no process-name gate: `python.exe` is too generic) | space. Slower next upload. | verified |
| `app.dev.hf.hub` | %USERPROFILE%\.cache\huggingface\hub | n/a (report) | no | report: `hf cache prune`, `hf cache ls` | | verified |
| `app.dev.torch.hub` | %USERPROFILE%\.cache\torch\hub | n/a (report) | no | report | | verified |
| `app.dev.ollama.logs` | %LOCALAPPDATA%\Ollama (`*.log`, downloaded updates) | low | no | skipIfRunning `ollama.exe`, `ollama app.exe` | space | verified |
| `app.dev.nuget.global` | %USERPROFILE%\.nuget\packages | moderate | no | skipIfRunning `devenv.exe`, `dotnet.exe`, `MSBuild.exe`, `VBCSCompiler.exe`; E11; `firstPatterns: *.nupkg.metadata` | space, redownload. Fix text: `dotnet build-server shutdown`. | verified |
| `app.dev.nuget.unused` | packages in %USERPROFILE%\.nuget\packages whose `.nupkg.metadata` is older than N days | low | no | same; only when `updatePackageLastAccessTime` is on in the user's `NuGet.Config` | space | verified |
| `app.dev.gomod` | resolved `GOMODCACHE` | moderate | no | skipIfRunning `go.exe`, `gopls.exe`; atomic | space, redownload. Needs read-only folder handling (E12, fallback fix). | verified |
| `app.dev.cargo` | %USERPROFILE%\.cargo\registry\cache, `registry\src`, `git\checkouts`, `git\db` (never `bin` or the settings files, also when `CARGO_HOME` is moved) | low | no | skipIfRunning `cargo.exe`, `rustc.exe`, `rust-analyzer.exe` | space, redownload | verified |
| `app.dev.gradle` | %USERPROFILE%\.gradle\caches, `wrapper\dists`, `jdks` | moderate | no | E11; atomic per folder | space, redownload. Fix text: `gradle --stop`. Expect skips while daemons idle. | verified |
| `app.dev.gradle.logs` | %USERPROFILE%\.gradle\daemon\*\`*.log` | low | no | none | space | verified |
| `app.dev.maven` | resolved `localRepository`, default %USERPROFILE%\.m2\repository | moderate | no | atomic | space, redownload | verified |
| `app.dev.composer` | %LOCALAPPDATA%\Composer | low | no | atomic | space, redownload | verified |
| `app.dev.ruby` | Gem spec cache, global gem cache, %USERPROFILE%\.bundle\cache | low | no | skipIfRunning `ruby.exe`; E11 | space, redownload | verified |
| `app.dev.vcpkg` | resolved vcpkg binary cache | moderate | no | skipIfRunning `vcpkg.exe` | space. Packages rebuild from source, which can take a long time. | verified |
| `app.dev.android.cache` | %USERPROFILE%\.android\cache | low | no | skipIfRunning `adb.exe` | space | verified |
| `app.dev.docker` | Docker data disk | n/a (report) | no | report: `docker system prune` (named volumes always kept; anonymous volumes only with `--volumes`) | | verified |
| `app.ide.vscode.cache` | Chromium handler (`singleProfile`, `part: cache`) on %APPDATA%\Code, plus `CachedExtensionVSIXs`, `CachedProfilesData`, and `CachedData` folders of other commits | low | no | skipIfRunning `Code.exe` | space | verified |
| `app.ide.vscode.logs` | %APPDATA%\Code\logs, %APPDATA%\Code\Crashpad | low | no | skipIfRunning `Code.exe` | space | verified |
| `app.ide.vs.mef` | %LOCALAPPDATA%\Microsoft\VisualStudio\*\ComponentModelCache | low | no | skipIfRunning `devenv.exe` | may-improve (fixes MEF errors) | verified |
| `app.ide.jetbrains` | `caches`, `log`, `tmp` in each %LOCALAPPDATA%\JetBrains\<Product><Version>; never `LocalHistory` | low | no | skipIfRunning JetBrains IDE processes | space; re-indexing | verified (layout), assumption (subfolder names) |
| `app.ide.androidstudio` | `caches` and `log` in %LOCALAPPDATA%\Google\AndroidStudio<Version> | low | no | skipIfRunning `studio64.exe`; E11; atomic | space; re-indexing | verified |
| `app.ide.unity` | %LOCALAPPDATA%\Unity\cache\upm; %LOCALAPPDATA%\Unity\Editor\`*.log` | low | no | skipIfRunning `Unity.exe`, `Unity Hub.exe` | space, redownload | verified |
| `app.ide.unity.gi` | Unity GI cache, once its folder is confirmed | moderate | no | skipIfRunning `Unity.exe` (Unity says a manual delete while the Editor runs is not safe) | Longer next bake; Unity calls clearing it a last resort | verified (advice), assumption (folder) |
| `app.ide.unreal.ddc` | %LOCALAPPDATA%\UnrealEngine\Common\DerivedDataCache (5.3 and older). Never the engine folder under Program Files. | moderate | no | skipIfRunning `UnrealEditor.exe` | Hours to rebuild | verified and community |
| `app.ide.unreal.zen` | Zen data folders | n/a (report) | no | report | | verified and community |

**Group "Developer settings" (category Applications).** Kept apart from cleanup, because it changes behaviour from then on.

| id | Change | Risk | Admin | Notes | Evidence |
|---|---|---|---|---|---|
| `app.ide.vs.payloads` | Value `KeepDownloadedPayloads` = 0 under `HKLM\SOFTWARE\Microsoft\VisualStudio\Setup` | moderate | yes | Machine-wide and lasting. Frees nothing until the next modify or repair. From then on repair and modify need the network. Journaled: `-Restore` brings back the value, not the deleted payloads. If a Policies value exists, report it and write nothing. | verified |

**Group "Game launchers" (category Applications).** All are `admin: false` except where %PROGRAMDATA% needs it. Elevated runs clean only catalog-default paths, through SafeFs; paths read from HKCU or `.vdf` files are skipped with "run without elevation" (E9). No item is ever queued for restart.

| id | Paths | Risk | Gate | Perf and flags | Evidence |
|---|---|---|---|---|---|
| `game.steam.cache` | %LOCALAPPDATA%\Steam\htmlcache, `<Steam>\appcache\httpcache`, `<Steam>\appcache\librarycache`, `<Steam>\depotcache` | low | skipIfRunning `steam.exe`, `steamwebhelper.exe` | space; possibly `signout` | community |
| `game.steam.logs` | `<Steam>\logs`, `<Steam>\dumps` | low | same | space | community |
| `game.steam.shadercache` | `<library>\steamapps\shadercache` | low | same; unelevated only | slower-short | community |
| `game.steam.downloading` | `<library>\steamapps\downloading`, `temp`, `workshop\downloads`, `workshop\temp` | moderate | same; unelevated only | space; paused downloads restart | community |
| `game.epic.webcache` | %LOCALAPPDATA%\EpicGamesLauncher\Saved\webcache* (legacy launcher). Fix text for the new launcher: Settings, About, Cached data, Clear and restart. | low | skipIfRunning `EpicGamesLauncher.exe`, `EpicWebHelper.exe` | space | verified (search extract) |
| `game.epic.logs` | `Saved\Logs`, `Saved\Crashes` | low | same | space | community |
| `game.epic.vault` | VaultCache | moderate | same | space, redownload | community |
| `game.ea.cache` | EA app caches and logs from section 8 | low | skipIfRunning `EADesktop.exe`, `EABackgroundService.exe` | space; possibly `signout` | community |
| `game.ubisoft.cache` | `Cache\assets`, `Cache\http*`, `Logs`; never `savegames` | low | skipIfRunning `UbisoftConnect.exe`, `upc.exe` | space | community |
| `game.battlenet.cache` | Per-user caches and logs; %PROGRAMDATA% logs. Not Blizzard's "delete everything" route. | low | skipIfRunning `Battle.net.exe`, `Agent.exe` | space | community |
| `game.gog.cache` | %PROGRAMDATA%\GOG.com\Galaxy logs, crashdumps, webcache, updater temp | low | skipIfRunning `GalaxyClient.exe` | space | community |
| `game.riot.logs` | %LOCALAPPDATA%\Riot Games\Riot Client\Logs, `Crashes` | low | skipIfRunning `RiotClientServices.exe` | space | verified |
| `game.minecraft.logs` | %APPDATA%\.minecraft\logs, `crash-reports`, `webcache2` | low | skipIfRunning `MinecraftLauncher.exe`, `javaw.exe` | space | verified and community |
| `game.roblox.logs` | %LOCALAPPDATA%\Roblox\Logs, `Downloads` | low | skipIfRunning `RobloxPlayerBeta.exe`, `RobloxStudioBeta.exe` | space | community |
| `app.xbox.reset` | `appxreset` of `Microsoft.GamingApp` | moderate | | signout | inference |

**GPU (category System cleanup, group GPU).** Every admin item here works in a user-writable tree (section 9). Each one goes through SafeFs, never uses the restart queue (E13), and sets `skipIfImageUnder` so a running driver setup or downloader makes it skip.

| id | Paths | Risk | Admin | Notes | Evidence |
|---|---|---|---|---|---|
| `sys.gpu.cuda` | %APPDATA%\NVIDIA\ComputeCache | low | no | Not in Deep. The first run of CUDA programs, such as machine-learning workloads, recompiles kernels and can be slow. | verified |
| `sys.gpu.amd.radeon` | Radeon Software cache folders and `AMD\CN` logs from section 9; never the QtWebEngine cookies or site data | low | no | skipIfRunning `RadeonSoftware.exe` [ASSUMPTION: process name] | community |
| `sys.gpu.nvidia.system` | %PROGRAMDATA%\NVIDIA Corporation\NV_Cache | low | yes | Files in use are skipped and their holders named. | community |
| `sys.gpu.nvidia.installers` | %SYSTEMDRIVE%\NVIDIA; %PROGRAMDATA%\NVIDIA Corporation\Downloader except `config` and `status.json` | moderate | yes | Rolling back or reinstalling the driver needs a new download. | community |
| `sys.gpu.amd.installers` | %SYSTEMDRIVE%\AMD | moderate | yes | Warn that newer chipset drivers may need it to uninstall. | community |
| `sys.gpu.intel.system` | %PROGRAMDATA%\Intel\ShaderCache | low | yes | | community |
| `sys.gpu.intel.dsa` | %PROGRAMDATA%\Intel\DSA\Downloads | low | yes | Intel's documented default location. | verified |

**Presets.**
- Add "Developer caches" with every low-risk `app.dev.*` and `app.ide.*` cleanup item above.
- Add "Game launcher caches" with every low-risk `game.*` item.
- Neither preset uses `rule: default`, so neither checks anything on its own.
- Do not add new items to Deep cleanup. The per-user shader-cache paths added to `sys.gpu.nvidia` and `sys.gpu.amd` (section 11.3) join Deep through those items, which Deep already selects for shader caches. `sys.gpu.cuda` stays out of Deep. The maintainer should confirm this split (section 12).

### 11.5 Never-touch list for the lint

The lint should refuse any catalog files action whose path or patterns reach these, in any catalog:
- **Installed tools:** %APPDATA%\npm, %USERPROFILE%\.bun\bin, %USERPROFILE%\.cargo\bin, %USERPROFILE%\.rustup, %USERPROFILE%\go\bin, %APPDATA%\uv (including `data\tools` and `data\python`), %USERPROFILE%\.local\bin, %LOCALAPPDATA%\Programs, %LOCALAPPDATA%\Android\Sdk, `Versions` under Roblox, gem install folders (`gems`, `specifications`, `extensions` under a `GEM_HOME`, %USERPROFILE%\.gem\ruby, %USERPROFILE%\.local\share\gem), %PROGRAMFILES%\Git.
- **Installer caches:** %LOCALAPPDATA%\Package Cache, %PROGRAMDATA%\Package Cache, %PROGRAMDATA%\Microsoft\VisualStudio\Packages.
- **Settings and secrets:** `.npmrc`, `pip.ini`, `NuGet.Config`, `.condarc`, `uv.toml`, `bunfig.toml`, `config.toml` and `credentials.toml` under `.cargo`, `settings.xml` under `.m2`, `gradle.properties`, `auth.json` under Composer, `.docker\config.json`, %USERPROFILE%\.gitconfig, %USERPROFILE%\.git-credentials, %USERPROFILE%\.gcm, %USERPROFILE%\.ssh, %APPDATA%\GitHub CLI, %USERPROFILE%\.bundle\config.
- **User work and models:**
  - VS Code `User`, `Backups` and `Workspaces`;
  - JetBrains `LocalHistory` and %APPDATA%\JetBrains;
  - Android `avd`;
  - Hugging Face `hub` (report only) and Xet `staging`, PyTorch `hub` (report only), `.ollama`, %USERPROFILE%\.lmstudio, %USERPROFILE%\.cache\lm-studio;
  - Steam `userdata` and `config`;
  - Minecraft `saves` and `screenshots`;
  - Ubisoft `savegames`;
  - `*.vhdx`.
- **Linked stores:** pnpm store `projects` and `links`, Bun cache `links`.
- **Project folders anywhere:** `node_modules`, `.yarn`, `target`, `Library`, `Intermediate`, `.vs`, `.git`, `vendor\cache`, and `.gradle` outside %USERPROFILE%\.gradle.
- **Whole-folder roots:** never %USERPROFILE%\.cache as a whole, and never a whole `CARGO_HOME`.

### 11.6 Tests to add

- **fettle_ref.py mirrors and corpus cases** for:
  - the resolver (E1), including HKLM versus HKCU sources and Dev Drive paths, and the markers (E2);
  - hard-link-aware sizes (E6);
  - `firstPatterns` (E7);
  - the CACHEDIR.TAG check (E8);
  - `.vdf` parsing (E9);
  - the read-only cases of E12.
- **Self-tests:**
  - E3: a planted `*.fettle-del-*` folder outside the journal survives; a journaled leftover is deleted only with a matching file ID.
  - E4: a process Fettle starts makes an item skip, with and without `-CloseApps`, and the process is not closed.
  - E9: an elevated run skips Steam library paths.
  - E11: reproduce section 3.5 with Fettle's own child processes: a DLL mapped as an image and a file open through a hard link both make the item skip. Record that a closed-handle data mapping is not detected.
  - E13: no item in this area ever queues a delete for restart.
- **Lint:**
  - section 11.5;
  - no `closeApps` on any `app.dev`, `app.ide`, `game` or GPU-installer item;
  - every report item has a hint;
  - `os.min` 9200 on any app-container path.
- **VM tests** (README already advises trying Fettle in a virtual machine first): a Dev Drive VHD (ReFS) for rename, Restart Manager, SafeFs and file IDs; a standard user account for the hard-link attribute question (section 3.4).

## 12. Open questions

1. What are the default permissions on a current Steam install folder? NVD records a 2015 case of Users write access. Forum users report Users Full control today [COMMUNITY: steam-perm]. There is no vendor statement, so this note keeps every Steam item unelevated or SafeFs-only.
2. Where does Unreal 5.4 and later keep the Zen local DDC by default? Epic's FAQ says %PROGRAMDATA%\Epic\Zen\Data. Community reports say %LOCALAPPDATA%\UnrealEngine\Common\Zen\Data. Until this is settled, the item stays report-only.
3. Where is Yarn 2+'s global folder on Windows? The documentation says %USERPROFILE%\.yarn\berry, the source says %LOCALAPPDATA%\Yarn\Berry. Should the item check both?
4. Poetry's documentation gives two Windows cache paths. Which do current versions use?
5. What is NVIDIA's default shader cache size limit in current drivers? Community sources disagree.
6. Do current AMD chipset drivers need %SYSTEMDRIVE%\AMD to uninstall? If yes, `sys.gpu.amd.installers` should exclude chipset folders or stay report-only.
7. Should Fettle ever delete symbolic links that point inside the same cache root? This would make the Hugging Face hub and conda caches cleanable. It needs a SafeFs change and its own test.
8. Should Fettle ever run a tool's native command when unelevated, through a separate "user command" action? This note recommends no (section 2.1).
9. Is Chromium's `Shared Dictionary` folder (34 MB on the test PC's Electron app) a safe cache? If it is, should the Chromium handler's `cache` part include it, for browsers too?
10. Should Fettle add a generic Electron-app handler that finds Electron user-data folders by their Chromium layout? This note recommends named items only, because a generic scan could reach apps whose `Local Storage` holds user data.
11. Should the Visual Studio payload setting use the Policies key or the plain Setup key? The installer reads both; the Policies key wins. Using the plain key avoids "managed by your organization" messages [ASSUMPTION: the installer shows such a message for policies].
12. **Deep preset scope (maintainer decision).** Extending `sys.gpu.nvidia` and `sys.gpu.amd` with `NV_Cache`, LocalLow and app-container paths adds them to Deep. This note accepts that for shader caches and keeps `sys.gpu.cuda` out. Confirm, or split the new paths into separate items.
13. **ReFS behaviour.** Do the rename, Restart Manager, SafeFs handle checks and `FileIdInfo` behave on a Dev Drive as on NTFS? Test on a Dev Drive VHD in a test VM before any item accepts ReFS paths.
14. **Hard links by standard users.** Microsoft says the creator of a hard link needs WRITE_ATTRIBUTES on the target [VERIFIED: msrc-rg]. Confirm with a standard account on a test VM. Until then, keep E12.
15. **Command-line gate.** Does a running `npx` server's command line name a path under `_npx`, and does a `uvx` tool's name the uv cache? Test on a VM where installing packages is allowed; this test PC must stay read-only.
16. **Restart Manager cost.** How many code files do Playwright, Cypress and uv caches hold in practice? This sets the item's code-file limit in E11.
17. **NuGet lock files.** Can Fettle honour NuGet's lock files in `NuGetScratch` without NuGet.Common? The format is not documented [ASSUMPTION].
18. **Steam metadata.** Is it safe to delete `appcache\appinfo.vdf` and `packageinfo.vdf`, and what is `librarycache` exactly? Only community descriptions were found.
19. **LM Studio model folder.** Community sources give %USERPROFILE%\.lmstudio\models and %USERPROFILE%\.cache\lm-studio\models. Both are on the never-touch list.
20. **RubyGems `pristine`.** Does `gem pristine` download a missing `.gem` archive? This decides whether `<GEM_HOME>\cache` is worth an item.

**Closed in this revision.**
- VS Code `CachedData`: current source still creates `CachedData\<commit>`, and VS Code deletes other commits' folders after about 3 months (stable) or 1 week (Insiders) [VERIFIED: vscode-main] [VERIFIED: vscode-ccc].
- uv link mode on Windows: hard links by default [VERIFIED: uv-link]. The cache therefore frees little space while environments still link to it.

## Sources

"Primary" means the tool's own documentation, source code or vendor support. "Community" covers forums, community knowledge bases, news sites, blogs and winapp2. "Search extract" means the fact was read from a search result's text taken from that page, not from the page itself. "Not readable" means the page could not be loaded and the fact comes from community sources.

| Key | Kind | URL |
|---|---|---|
| npm-cache | primary | https://docs.npmjs.com/cli/v11/commands/npm-cache |
| npm-config | primary | https://docs.npmjs.com/cli/v11/using-npm/config |
| npm-cachejs | primary (source) | https://raw.githubusercontent.com/npm/cli/latest/lib/commands/cache.js |
| npm-defs | primary (source) | https://raw.githubusercontent.com/npm/cli/latest/workspaces/config/lib/definitions/definitions.js |
| pnpm-store-set | primary (docs source) | https://raw.githubusercontent.com/pnpm/pnpm.io/main/docs/settings/store.md |
| pnpm-other | primary (docs source) | https://raw.githubusercontent.com/pnpm/pnpm.io/main/docs/settings/other.md |
| pnpm-store-cli | primary (docs source) | https://raw.githubusercontent.com/pnpm/pnpm.io/main/docs/cli/store.md |
| yarn1-cache | primary | https://classic.yarnpkg.com/en/docs/cli/cache |
| yarn1-src | primary (source) | https://raw.githubusercontent.com/yarnpkg/yarn/master/src/util/user-dirs.js |
| yarn-rc | primary | https://yarnpkg.com/configuration/yarnrc |
| yarn-clean | primary | https://yarnpkg.com/cli/cache/clean |
| yarn-src | primary (source) | https://raw.githubusercontent.com/yarnpkg/berry/master/packages/yarnpkg-core/sources/folderUtils.ts |
| corepack | primary | https://raw.githubusercontent.com/nodejs/corepack/main/README.md |
| bun | primary | https://bun.com/docs/pm/global-cache |
| bun-pm | primary (docs source) | https://raw.githubusercontent.com/oven-sh/bun/main/docs/pm/cli/pm.mdx |
| bun-store | primary (docs source) | https://raw.githubusercontent.com/oven-sh/bun/main/docs/pm/global-store.mdx |
| deno-clean | primary | https://docs.deno.com/runtime/reference/cli/clean/ |
| deno-install | primary (search extract) | https://docs.deno.com/runtime/getting_started/installation/ |
| deno-env | primary (search extract) | https://docs.deno.com/runtime/reference/cli/env_variables |
| node-gyp | primary | https://raw.githubusercontent.com/nodejs/node-gyp/main/README.md |
| env-paths | primary (source) | https://raw.githubusercontent.com/sindresorhus/env-paths/main/index.js |
| electron-get | primary | https://raw.githubusercontent.com/electron/get/main/README.md |
| playwright | primary | https://playwright.dev/docs/browsers |
| cypress | primary | https://docs.cypress.io/app/references/advanced-installation |
| puppeteer | primary | https://pptr.dev/guides/configuration |
| pip | primary | https://pip.pypa.io/en/stable/topics/caching/ |
| uv | primary (docs source) | https://raw.githubusercontent.com/astral-sh/uv/main/docs/concepts/cache.md |
| uv-storage | primary (docs source) | https://raw.githubusercontent.com/astral-sh/uv/main/docs/reference/storage.md |
| uv-link | primary (source) | https://raw.githubusercontent.com/astral-sh/uv/main/crates/uv-fs/src/link.rs |
| poetry | primary | https://python-poetry.org/docs/configuration/ |
| conda | primary | https://docs.conda.io/projects/conda/en/latest/commands/clean.html |
| hf | primary (docs source) | https://raw.githubusercontent.com/huggingface/huggingface_hub/main/docs/source/en/guides/manage-cache.md (published at https://huggingface.co/docs/huggingface_hub/guides/manage-cache) |
| torch-hub | primary (docs and source) | https://raw.githubusercontent.com/pytorch/pytorch/main/docs/source/hub.md; https://raw.githubusercontent.com/pytorch/pytorch/main/torch/hub.py |
| lmstudio-c | community | https://rentry.co/LMSTudioFAQ; https://joseeden.github.io/joeden/docs/Artificial-Intelligence/Open-LLMs-LM-Studio/LM-Studio |
| ollama | primary | https://docs.ollama.com/windows |
| nuget | primary (docs source, dated 2026-02-11) | https://learn.microsoft.com/en-us/nuget/consume-packages/managing-the-global-packages-and-cache-folders |
| dotnet-wl | primary | https://learn.microsoft.com/en-us/dotnet/core/tools/dotnet-workload-clean |
| dotnet-bs | primary | https://learn.microsoft.com/en-us/dotnet/core/tools/dotnet-build-server |
| dotnet-uninst | primary | https://learn.microsoft.com/en-us/dotnet/core/additional-tools/uninstall-tool |
| dotnet-elev | primary | https://learn.microsoft.com/en-us/dotnet/core/tools/elevated-access (Unix tabs: https://raw.githubusercontent.com/dotnet/docs/main/docs/core/tools/includes/elevated-access-unix.md) |
| go-mod | primary | https://go.dev/ref/mod |
| go-cmd | primary | https://pkg.go.dev/cmd/go |
| cargo-home | primary | https://doc.rust-lang.org/cargo/guide/cargo-home.html |
| rust-188 | primary | https://blog.rust-lang.org/2025/06/26/Rust-1.88.0/ |
| gradle | primary | https://docs.gradle.org/current/userguide/directory_layout.html |
| maven-repo | primary | https://maven.apache.org/guides/introduction/introduction-to-repositories.html |
| maven-settings | primary | https://maven.apache.org/settings.html |
| composer | primary | https://getcomposer.org/doc/03-cli.md |
| rubygems-defaults | primary (source) | https://raw.githubusercontent.com/ruby/rubygems/master/lib/rubygems/defaults.rb |
| rubygems-cleanup | primary (source) | https://raw.githubusercontent.com/ruby/rubygems/master/lib/rubygems/commands/cleanup_command.rb |
| bundler-config | primary (search extract) | https://guides.rubygems.org/command-reference/bundle-config/ |
| vcpkg | primary (docs source) | https://learn.microsoft.com/en-us/vcpkg/users/binarycaching |
| devdrive | primary (docs source) | https://learn.microsoft.com/en-us/windows/dev-drive/ |
| gcm-env | primary (docs source) | https://raw.githubusercontent.com/git-ecosystem/git-credential-manager/main/docs/environment.md |
| gcm-store | primary (docs source) | https://raw.githubusercontent.com/git-ecosystem/git-credential-manager/main/docs/credstores.md |
| gh-config | primary (source) | https://raw.githubusercontent.com/cli/go-gh/trunk/pkg/config/config.go |
| vscode-env | primary (source, MIT) | https://raw.githubusercontent.com/microsoft/vscode/main/src/vs/platform/environment/common/environmentService.ts |
| vscode-main | primary (source, MIT) | https://raw.githubusercontent.com/microsoft/vscode/main/src/mainImpl.ts |
| vscode-ccc | primary (source, MIT) | https://raw.githubusercontent.com/microsoft/vscode/main/src/vs/code/electron-utility/sharedProcess/contrib/codeCacheCleaner.ts |
| vscode-prof | primary (source, MIT) | https://raw.githubusercontent.com/microsoft/vscode/main/src/vs/platform/userDataProfile/common/userDataProfile.ts |
| vscode-envmain | primary (source, MIT) | https://raw.githubusercontent.com/microsoft/vscode/main/src/vs/platform/environment/electron-main/environmentMainService.ts |
| vscode-faq | primary | https://code.visualstudio.com/docs/supporting/faq |
| vs-cache | primary | https://learn.microsoft.com/en-us/visualstudio/install/disable-or-move-the-package-cache |
| vs-policy | primary | https://learn.microsoft.com/en-us/visualstudio/install/configure-policies-for-enterprise-deployments |
| vs-mef | primary (archived Microsoft blog) | https://learn.microsoft.com/en-us/archive/blogs/zxue/fix-visual-studio-error-no-exports-were-found-that-match-the-constraint |
| vs-mef-c1 | community | https://github.com/jcansdale/clearcomponentcache |
| vs-mef-c2 | community | https://visualgdb.com/documentation/mefcache/ |
| jetbrains | primary | https://www.jetbrains.com/help/idea/directories-used-by-the-ide-to-store-settings-caches-plugins-and-logs.html |
| as-trouble | primary | https://developer.android.com/studio/troubleshoot |
| android-vars | primary | https://developer.android.com/tools/variables |
| unity-upm | primary | https://docs.unity.com/en-us/engine/current/manual/packages-list/package-manager-caches/upm-cache |
| unity-gi | primary | https://docs.unity.com/en-us/engine/current/manual/lighting-overview/direct-and-indirect-lighting/lightmap-data/gicache; https://docs.unity3d.com/2022.3/Documentation/Manual/GICache.html |
| unity-prefs | primary | https://docs.unity3d.com/2022.3/Documentation/Manual/Preferences.html |
| unity-log | primary (search extract) | https://docs.unity.com/en-us/engine/current/manual/get-started/project-configuration/log-files |
| unity-store | primary (search extract) | https://docs.unity3d.com/2022.2/Documentation/Manual/AssetStorePackages.html |
| ue-ddc | primary | https://dev.epicgames.com/documentation/en-us/unreal-engine/using-derived-data-cache-in-unreal-engine |
| ue-ddc-c | community (vendor forum) | https://forums.unrealengine.com/t/c-users-appdata-local-unrealengine-common-deriveddatacache-is-getting-so-big-safe-to-delete/1488007 |
| docker-prune | primary | https://docs.docker.com/reference/cli/docker/system/prune/ |
| docker-trouble | primary | https://docs.docker.com/desktop/troubleshoot-and-support/troubleshoot/ |
| docker-settings | primary | https://docs.docker.com/desktop/settings-and-maintenance/settings/ |
| docker-c1 | community (forum) | https://forums.docker.com/t/docker-image-path-under-wsl2/95323 |
| docker-c2 | community (blog) | https://www.hanselman.com/blog/shrink-your-wsl2-virtual-disks-and-docker-images-and-reclaim-disk-space |
| winget | primary | https://learn.microsoft.com/en-us/windows/package-manager/winget/troubleshooting |
| cachedir | specification | https://bford.info/cachedir/ |
| win-env | primary | https://learn.microsoft.com/en-us/windows/win32/procthread/environment-variables |
| file-info-class | primary | https://learn.microsoft.com/en-us/windows/win32/api/minwinbase/ne-minwinbase-file_info_by_handle_class |
| by-handle | primary | https://learn.microsoft.com/en-us/windows/win32/api/fileapi/ns-fileapi-by_handle_file_information |
| msrc-rg | primary (Microsoft Security Response Center blog) | https://www.microsoft.com/en-us/msrc/blog/2025/06/redirectionguard-mitigating-unsafe-junction-traversal-in-windows |
| python-win7 | primary | https://www.python.org/downloads/windows/ |
| node-building | primary (source) | https://raw.githubusercontent.com/nodejs/node/main/BUILDING.md |
| steam-cve | primary (NVD; the page needs JavaScript, read through the NVD API) | https://nvd.nist.gov/vuln/detail/CVE-2015-7985 (https://services.nvd.nist.gov/rest/json/cves/2.0?cveId=CVE-2015-7985) |
| steam-edb | community | https://www.exploit-db.com/exploits/39888 |
| steam-reg | community (news) | https://www.theregister.com/2019/08/08/escalation_of_privilege_vuln_in_steam_reported_rejected_as_not_applicable/ |
| steam-perm | community (vendor forum) | https://steamcommunity.com/discussions/forum/0/2149847423924910741 |
| steam-faq | primary (not readable) | https://help.steampowered.com/en/faqs/view/6AD7-820D-8BE5-E51F |
| steam-shader | community (news) | https://www.gamingonlinux.com/2020/05/valve-improve-linux-vulkan-shader-pre-caching/ |
| epic-web | primary (HTTP 403 to automated reads; read from search extracts) | https://www.epicgames.com/help/c-TechnicalSupport_PcSupport/a20673770 |
| epic-vault | community (forum) | https://forums.unrealengine.com/t/vault-cache/61678 |
| ea-help | primary (not readable) | https://help.ea.com/en/articles/technical-issues/clear-cache/ |
| ea-forum | community (vendor forum) | https://forums.ea.com/kb/ea-app-tutorials-and-guides-en/infoguide-how-to-clear-the-ea-app-cache-app-recovery/11894931 |
| bnet-eu | primary (sign-in required, not read) | https://eu.support.blizzard.com/en-gb/article/34719 |
| bnet-us | primary (now redirects to a sign-in page; not used as evidence) | https://us.support.blizzard.com/en/article/14377 |
| activision | primary | https://support.activision.com/articles/clearing-cache-deleting-files |
| riot-uninst | primary | https://support.riotgames.com/en-us/riot/performance/uninstall-and-reinstall-games |
| riot-logs | primary | https://support.riotgames.com/en-us/riot/performance/network-system-and-logs-windows |
| mc-fabric | community | https://docs.fabricmc.net/players/troubleshooting/uploading-logs |
| mc-hopper | primary | https://hopper.minecraft.net/help/finding-minecraft-data-folder |
| roblox-dev | community (vendor forum) | https://devforum.roblox.com/t/windows-how-to-reset-roblox-without-resetting-your-settings/825498 |
| roblox-help | primary | https://en.help.roblox.com/hc/articles/203312910 |
| cuda-env | primary | https://docs.nvidia.com/cuda/cuda-programming-guide/05-appendices/environment-variables.html |
| nv-htg | community (news) | https://www.howtogeek.com/342322/why-does-nvidia-store-gigabytes-of-installer-files-on-your-hard-drive/ |
| nv-toms | community (forum) | https://forums.tomshardware.com/threads/which-nvidia-folders-are-safe-to-delete-for-free-up-space.3688210 |
| amd-adlx | primary | https://gpuopen.com/manuals/adlx/adlx-cpp__reset_shader_cache/ |
| amd-c1 | community (vendor forum) | https://community.amd.com/t5/pc-drivers-software/unable-to-uninstall-the-latest-chipset-drivers-if-c-amd-folder/td-p/487119 |
| amd-c2 | community (vendor forum) | https://community.amd.com/t5/pc-drivers-software/what-files-and-or-folders-are-safe-to-delete-after-installing-an/m-p/494600 |
| intel-dsa | primary | https://www.intel.com/content/www/us/en/support/articles/000056649.html |
| intel-c1 | community (vendor forum) | https://community.intel.com/t5/Graphics/Intel-Driver-amp-Support-Assistant-How-to-delete-the-download/td-p/1320593 |
| winapp2 | community (CC BY-SA 4.0) | https://github.com/MoscaDotTo/Winapp2 |
| winapp2-ini | community (CC BY-SA 4.0), version 261121, read in memory | https://raw.githubusercontent.com/MoscaDotTo/Winapp2/master/Winapp2.ini |
| winapp2-lic | community | https://github.com/MoscaDotTo/Winapp2/blob/master/License.md |
