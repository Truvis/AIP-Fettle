# Application caches: everyday apps and the generic patterns

Research note for Fettle 1.5.2 (447 catalog items). Written December 2026 and revised on 2026-12-14 after an adversarial review. The revision re-measured every disputed point. Everything done on the test PC was read-only. All paths use environment variables.

Scope: the caches, logs and updater leftovers of everyday desktop apps, and generic rules for Chromium, Electron, CEF and WebView2. Sections 4.8 to 4.12 add security suites, hardware utilities, remote-support tools and management agents. They are treated like any other app: caches, logs, leftovers and refusals. This note does not propose security settings, and it does not audit or judge any of these products. Fettle borrows only the themes, the about box, the logo and the testing rigor from AIP-Palisade.

## Summary

- Most everyday desktop apps run on Chromium:
  - Electron: Discord, Slack, Signal, Notion, Obsidian, Claude, VS Code, classic Teams.
  - WebView2: new Teams, the new Outlook, the Microsoft 365 hub, Windows widgets, and (reportedly) the 2025 WhatsApp.
  - CEF: inside Zoom and Google Drive for desktop.

  Their caches use the same folder names as Chrome and Edge. One generic rule, with a check of each folder's format, can clean them all. Fettle has no such rule today. Its Applications category has 8 items.
- Fettle's Chromium handler already knows the right cache names, but it uses them only for six browsers. It misses `GPUPersistentCache`, `Shared Dictionary` and `component_crx_cache`. On the test PC, Edge's `component_crx_cache` was 175.9 MB, while `browser.edge.cache` reaches 56.8 MB. The gain is smaller than it looks: 155.5 MB of it is one package for an installed component. Deleting it frees the space only until that component's next update, which then downloads in full.
- Irreplaceable data sits beside the caches:
  - `Local State` holds the DPAPI-wrapped key that decrypts cookies and saved secrets.
  - `Local Storage`, `IndexedDB` and `Network` hold app data and sign-in state.
  - Apps add their own folders, such as Signal's `sql` database, or `claude-code` (293 MB of running programs) and `local-agent-mode-sessions` in `%APPDATA%\Claude`.
  - Browsers install components (models, filter lists) in folders next to the caches. These are not caches.

  Delete only exact folder names, and only after a format check. Never use `*Cache` wildcards. Never delete the whole folder.
- Is the owner running? Chromium holds `lockfile` open, without sharing write or delete, while a root is in use. A short read probe fails on a live root and succeeds on an idle one [VERIFIED: S52; MEASURED]. The file's existence means nothing: Edge left a stale one. Process command lines help, but not always: for Copilot only the crash handler names its root. Use the lockfile probe, the command lines and the image paths together, and fail closed.
- Several "caches" are user data:
  - The Office Document Cache keeps files pending upload for up to 365 days.
  - OneNote's `cache`, and OneNote for Windows 10's `LocalCache`, hold changes that have not synced. Microsoft says the second is lost when the app is uninstalled. Fettle's `bloat.ms.office.onenote` removes that app and is on by default.
  - The Office `Wef` folder holds sideloaded add-ins. An installed app on the test PC uses it.
  - Google Drive for desktop's content cache holds files waiting to upload.
  - Spotify's `Storage` holds offline downloads.

  Fettle must refuse all of them as cache items.
- winapp2.ini (CC BY-SA 4.0, 4,068 entries) reaches nearly every app here through `-Winapp2`. But Fettle's import guardrails accept rules that destroy data:
  - the Office Document Cache, the OneNote cache, Office AutoRecover files, Word's `Normal.dotm` and custom Building Blocks;
  - the Drive content cache and Spotify downloads;
  - SQLite `-journal`/`-wal` files without their database, and registry hive transaction logs;
  - Chromium IndexedDB and Local Storage folders (50 and 59 entries) and LevelDB control files (70 entries);
  - `AC\*` recursively in 186 package entries, which reaches sign-in token caches of Windows shell packages.

  Only 5 entries have a `Warning=` key. A deny list of data folders, checked on expanded paths, is the most urgent change.
- Updaters leave waste, but less than it seems. On the test PC, `EdgeUpdate\Download` held 190.5 MB of installers that had already been applied. EdgeUpdate probably keeps a bounded cache on purpose, as Google's Omaha does (500 MB or 180 days) [INFERENCE]. Squirrel removes old versions when it applies an update. electron-updater keeps one pending installer, and its `update-info.json` usually has no version. Version folders in Program Files are hard-linked: 9,351 MB counted by name was 2,606 MB on disk. Deleting one name frees nothing.
- Fettle's `closeApps` finds processes by name, asks them to close, and kills them after 2 seconds. That loses unsaved Office work, kills chat apps that sit in the tray, and the name `claude` also matches the Claude Code CLI. New app items should skip while their owner runs, and find the owner by image path and user-data folder.
- Security suites, hardware utilities, remote-support tools and management agents (4.8 to 4.12):
  - Fettle uninstalls McAfee and Norton trials, but no item covers any suite's caches or logs. That stays so. A suite protects its own folders, and quarantine, scan results and definitions are security state. Fettle reports sizes and names the vendor's removal tool. It never cleans inside a suite.
  - Remote-support tools keep connection records (`Connections_incoming.txt`, `connection_trace.txt`) and the device ID (`service.conf`). winapp2 deletes the records. Fettle must refuse them.
  - The Intune and Configuration Manager agents track their content apart from the file system. Microsoft says not to delete files from `ccmcache` by hand [VERIFIED: S68]. Fettle refuses all agent folders.
  - `HKLM\SOFTWARE\Microsoft\Enrollments` has about 34 subkeys on this unmanaged PC [MEASURED]. Its existence is not a management signal. `IsDeviceRegisteredWithManagement` and the agents' services are (4.12).
  - Fettle's winapp2 importer accepts every rule in these families except one. That includes quarantine, scan results, detection records in HKLM and remote-tool connection logs (6).

## 1. Classes, tags and columns

| Class | Meaning | Fettle handling |
|---|---|---|
| Cache | Rebuilt by the app. Deleting costs a slower first start or a re-download. | Safe or low risk, but only when the owner is closed. |
| Log / crash | Text logs, Crashpad reports, dumps. | Low risk. Logs have support value: Microsoft warns that clearing the Teams cache "deletes the diagnostic logs that are needed to find the cause" [VERIFIED: S19]. |
| Updater leftover | Applied installers, old version folders, staged packages. | Moderate risk, off by default, with version checks. |
| Installed component | Models, filter lists and data that an app's component updater installs. | Not a cache. Deleting forces a full re-download. Leave it. |
| Reset | Deleting signs the user out, resets settings or removes add-ins. Example: a whole Electron folder, Webex `CiscoSpark`, Office `Wef`. | Moderate risk, off by default, named as a reset. Never called "cache". |
| User data | Messages, notes, unsynced edits, keys, downloads, backups, AutoRecover files, templates. | Never delete. |
| App-managed | Programs or databases that the app installs into its data folder. | Never delete. |
| Security state | A security product's quarantine, scan results, detection history and reports, definitions and update stores, and its Security Center registration. | Never delete, never import. Report sizes only. The product's own settings or its vendor's removal tool are the supported ways (4.8). |
| Agent-managed | Content, state and logs of a management agent (Intune Management Extension, Configuration Manager client), which the agent tracks apart from the file system. | Never delete, never import. Only the agent or the organization cleans them (4.11). |

**Evidence tags.** To keep tables readable, tags cite sources by key (S1, S2, C1 ...). The Sources section maps each key to its URL.
- `[VERIFIED: Sn]`: read on an official or primary page.
- `[COMMUNITY: Cn]`: forums, blogs, news, winapp2.
- `[MEASURED: ...]`: read-only probe on the test PC (Windows 11, build 26300).
- `[INFERENCE: ...]`: reasoned from the cited facts.
- `[ASSUMPTION: ...]`: not checked.

**Units.** MB means MiB (2^20 bytes) throughout, as `Get-ChildItem` lengths divided by `1MB`.

**Columns in the app tables.**
- "Fettle": the catalog item id, `GAP` (not covered) or `refuse` (must never be covered).
- "winapp2": the winapp2.ini entry that `-Winapp2` would import. "data!" marks an entry that deletes data in that row.

## 2. The generic Chromium pattern (Electron, CEF, WebView2)

### 2.1 Where the user-data root is

| Framework | Default root | Profile folders | Seen on the test PC |
|---|---|---|---|
| Chromium browser | `%LOCALAPPDATA%\<Vendor>\<Browser>\User Data` [VERIFIED: S3] | `Default`, `Profile N`, `Guest Profile`. "Each profile is a subdirectory (often `Default`)" [VERIFIED: S3] | `%LOCALAPPDATA%\Microsoft\Edge\User Data`, `%LOCALAPPDATA%\Microsoft\Copilot\User Data` |
| Electron | `app.getPath('userData')`, by default `%APPDATA%\<app name>` [VERIFIED: S4] | The root itself is the profile. A `persist:` session gets its own persistent store [VERIFIED: S5], under `Partitions\<name>` [COMMUNITY: S48, Notion and Teams rules] | `%APPDATA%\Claude` |
| Electron logs | `app.getPath('logs')` is inside userData on Windows unless the app sets another path [VERIFIED: S4] | - | Claude uses `%LOCALAPPDATA%\Claude\logs` instead [MEASURED] |
| WebView2, unpackaged host | `<exe folder>\<exe name>.WebView2` unless the host sets a folder [VERIFIED: S7] | `EBWebView\Default` [MEASURED: folder name] | none found |
| WebView2, packaged host | The package's `ApplicationData\LocalFolder`, that is `%LOCALAPPDATA%\Packages\<PFN>\LocalState` [VERIFIED: S7]. The runtime creates `EBWebView` there [MEASURED: the name is not in S7] | `EBWebView\Default` | Microsoft 365 hub, Windows CBS, Widgets [MEASURED] |
| WebView2, host that sets its own folder | Anywhere. The new Outlook uses `%LOCALAPPDATA%\Microsoft\olk\EBWebView` [VERIFIED: S50] | `Default` | not created yet (Outlook installed, never run) [MEASURED] |
| CEF | Chosen by the app; there is no standard name | varies | Zoom `...\CefWebView`, Drive `Cef_Cache` [COMMUNITY: S48] |

Electron's session-data path stores "localStorage, cookies, disk cache", and "Chromium may write very large disk cache here" [VERIFIED: S4]. So the cache and the data share one folder by design.

Windows deletes the user-data folders of packaged Store apps when they are uninstalled [VERIFIED: S7]. Folders that a packaged host keeps outside its package, such as the new Outlook's, are not removed that way [INFERENCE].

An app can also move its root. The Claude package moves its userData to `%LOCALAPPDATA%\Claude-Data` when `%APPDATA%` is redirected to a UNC path, and keeps a second product's data in `%LOCALAPPDATA%\Claude-3p` [MEASURED: comments in the package's AppxManifest.xml].

### 2.2 Cache folders: safe when the owner is closed

The last column shows measurements for Claude (Electron) and Edge, as Claude / Edge [MEASURED: test PC, build 26300, read-only size probe that skips reparse points].

| Folder | Level | Contents | In Fettle's `ChromiumParts.cache` | Test PC: Claude / Edge |
|---|---|---|---|---|
| `Cache` (`Cache_Data`, `No_Vary_Search`) | profile | HTTP disk cache. Uses the blockfile format (`index`, `data_0`..`data_3`, `f_*`) [VERIFIED: S1] or the simple format (`index-dir\the-real-index` plus `<hash>_0` files) [VERIFIED: S2; MEASURED] | yes | 139.8 MB (9,085 files) / 48.2 MB |
| `Code Cache` (`js`, `wasm`) | profile | Compiled script | yes | 0.8 MB / 5.1 MB |
| `GPUCache` | profile | GPU program cache, blockfile format | yes | 1.6 MB / 0.5 MB |
| `DawnCache`, `DawnWebGPUCache`, `DawnGraphiteCache` | profile | WebGPU and Graphite pipeline caches | yes | 0.5 MB each / 0.5 MB each |
| `GrShaderCache`, `ShaderCache`, `GraphiteDawnCache` | root | Skia shader caches | yes (root dirs) | 0.5 MB each / 1.5 MB together |
| `GPUPersistentCache` | root | Newer GPU cache. Holds `DawnGraphiteCache\<hash>\` with SQLite files `cache.db`, `cache.db-wal` and `cache.journal` (0 bytes each on the test PC) [MEASURED] | **no** | 0 / 0 |
| `Shared Dictionary` | profile | Compression dictionaries: a simple-format `cache` folder plus a SQLite `db` and `db-journal` [MEASURED]. Chromium's 2023 "Intent to Experiment" says they "are cleared whenever cookies or cache is cleared" [VERIFIED: S9, a design thread, not the shipped code] | **no** | 34.0 MB / 10.9 MB |
| `component_crx_cache` | root | The last downloaded package of each component. "only a single cached element per app ID" [VERIFIED: S10]. Used as the base for differential updates [INFERENCE: S59] | **no** | - / 175.9 MB (17 files; the largest is 155.5 MB) |
| `extensions_crx_cache` | root | The same kind of cache for extensions [INFERENCE: same naming and class as above] | **no** | not split out |
| `Crashpad\reports`, `Crash Reports` | root | Crash reports | `crash` part only | 0 / small |
| `BrowserMetrics\*.pma`, `BrowserMetrics-spare.pma` | root | Metrics files [ASSUMPTION: Chromium's persistent histograms, deleted after upload] | no | - / 8.0 MB + 4.0 MB |
| `logs` | Electron root | App logs | no | empty (the real logs live elsewhere) |

For Claude, cache-type folders came to 178.3 MB of 485.5 MB. A second probe, while the app ran, gave 178.4 MB of 485.0 MB. `Shared Dictionary` was 19 percent of the cache space.

For Edge, cache-type folders came to 243.8 MB. The current `browser.edge.cache` item reaches 56.8 MB of it: 55.3 MB of profile caches plus 1.5 MB of root shader caches [MEASURED]. The rest is `component_crx_cache` (175.9 MB) and `Shared Dictionary` (10.9 MB). Of `component_crx_cache`, 155.5 MB is one package dated 2025-10-07. It matches the installed component `ProvenanceData\2025.10.7.5` (168.6 MB) [MEASURED]. Deleting the package frees the space only until that component updates again. The update then needs a full download of about 155 MB instead of a small patch [INFERENCE: S10, S59].

### 2.3 Data folders: never delete in a cache item

| Name | Level | Holds | Why never |
|---|---|---|---|
| `Local State` | root | `os_crypt.encrypted_key`, a DPAPI-wrapped AES key. Edge and Copilot also have `app_bound_encrypted_key` and `aster_app_bound_encrypted_key`; Claude has only `encrypted_key` [MEASURED: key names only, values not read] | Without it, cookies and saved passwords cannot be decrypted [INFERENCE: Chromium's os_crypt keeps its key here, C2]. Electron's `safeStorage` uses DPAPI [VERIFIED: S6]; that it reuses this key is [INFERENCE: Chromium os_crypt]. Signal wraps its database key with `safeStorage` [VERIFIED: S39]. |
| `Preferences`, `Secure Preferences` | root and profile | Settings | Losing them resets settings. |
| `Network` (Cookies, TransportSecurity, Trust Tokens, Network Persistent State), `Cookies` | profile | Sign-in state | Deleting signs the user out. |
| `Local Storage`, `Session Storage`, `IndexedDB`, `databases`, `File System`, `WebStorage` | profile | Web-app data: tokens, offline messages, drafts, local databases | User data. Microsoft says excluding the new Outlook's `IndexedDB` and `Local Storage` causes "repeated sign-ins" [VERIFIED: S50]. |
| LevelDB control files (`CURRENT`, `LOCK`, `MANIFEST-*`, `*.ldb`, `*.log`) | inside the folders above | Index and data of a LevelDB store | Deleting some files of a store corrupts it [INFERENCE]. |
| `Service Worker` | profile | Registrations, `CacheStorage`, `ScriptCache`. Offline apps keep their whole shell here | Grey zone. Never in the default tier (see 2.4). |
| `blob_storage` | profile | Blobs in flight, such as uploads and attachments being built | Grey zone. The task's own rule lists it as data; winapp2 deletes it in 112 entries. |
| `Sync Data`, `shared_proto_db`, `DIPS`, `sentry`, `VideoDecodeStats` | profile | Small state files | Little space to gain. Leave them. |
| Installed components: `ProvenanceData` (168.6 MB), `Edge Entity Extraction` (19.5), `Edge Wallet` (14.1), `Subresource Filter` (13.4), `Safe Browsing`, `hyphen-data` and similar | root | Models, filter lists and data the component updater installs [MEASURED: Edge] | Not caches. Deleting forces full re-downloads, and features may not work until then [INFERENCE]. |
| `lockfile` | root | Process singleton | Never touch. Use it only for the in-use probe (2.6). |
| Anything else | root | App-specific folders: `claude-code`, `local-agent-mode-sessions` (9 MB, 461 files), `claude-code-sessions`, `git-shadow`, a file named `fcache` [MEASURED: `%APPDATA%\Claude`]; `sql`, `attachments.noindex`, `config.json` (Signal) | Unknown means data. |

### 2.4 Grey zone

- **Service Worker\CacheStorage and ScriptCache.** These are caches for normal sites. Offline-first apps (Notion, Teams, Outlook) keep their app shell and sometimes offline content here [INFERENCE: this is what the Cache Storage API is for]. For the new Outlook, Microsoft describes it as cached scripts whose loss means "slower app launches due to redownload of scripts" [VERIFIED: S50]. Delete them only in a separate "site data" tier. Fettle's existing `browser.*.sitedata` items already treat the whole `Service Worker` folder that way.
- **blob_storage.** Delete only when the owner is closed, and only in the site-data tier.
- **Shared Dictionary.** Chromium's design clears it together with the cache [VERIFIED: S9, design thread]. Delete the whole folder when the owner is closed. That deletes the SQLite `db` together with its `db-journal`, which is safe for a closed database (see the whole-store rule in 7.1 item 9). winapp2 deletes only `Shared Dictionary\cache` and leaves the `db` index behind [COMMUNITY: S48]. Whether that is harmless is an open question.
- **GPUPersistentCache.** It holds SQLite files, so treat it like Shared Dictionary: delete the whole folder, only with the owner closed, and only if it passes its signature (2.5, R5).
- **component_crx_cache.** Deleting it costs full downloads instead of differential updates for the next round of component updates [INFERENCE: S10, S59]. On the test PC that means about 155 MB for one component. The cache also prunes itself: it keeps one package per app ID, and drops files that its metadata does not list [VERIFIED: S10]. Low risk, opt-in, and the item must say the space comes back.

### 2.5 Recognising a root and its kind

A folder R is a Chromium-family root only if all of these hold:

1. **R1.** R contains a file named `Local State`. Measured in every root on the test PC: Claude, Edge, Copilot and three WebView2 folders [MEASURED].
2. **R2.** A profile folder P exists, where P is R itself, `R\Default` or `R\Profile N`.
3. **R3.** P passes a disk-cache signature. Any one of these is enough:
   - `P\Cache\Cache_Data\index` (blockfile format);
   - `P\Cache\Cache_Data\index-dir\the-real-index` (simple format);
   - `P\Code Cache\js\index`;
   - `P\GPUCache\index` together with `data_0`.
4. **R4.** The kind is read from the layout:
   - **Electron.** `R\Cache` or `R\Code Cache` sits directly in R, and R has no `Default` folder with a cache. Extra profiles live under `R\Partitions\*`.
   - **WebView2.** R is named `EBWebView`. It sits under `Packages\<PFN>\LocalState`, inside a `*.WebView2` folder, or in a folder the host chose (the new Outlook's `olk`).
   - **Browser.** R is named `User Data` and has `Default` or `Profile N` folders. This includes browser-based apps such as Copilot.
5. **R5.** Each named cache folder is deleted only if it passes its own signature:
   - `Cache` must contain `Cache_Data` with an index.
   - `GPUCache` must contain `index` and `data_*`.
   - `Code Cache` must contain `js` or `wasm`.
   - Shader and Dawn folders must contain only files.
   - `GPUPersistentCache` must contain only `DawnGraphiteCache\<hash>\` folders, and those only the files `cache.db`, `cache.db-wal` and `cache.journal` [MEASURED: layout in Edge and Claude]. It is deleted as a whole.
   - `Shared Dictionary` must contain only `cache` (simple format), `db` and `db-journal`. It is deleted as a whole.

   A folder that is named like a cache but fails its signature is skipped and reported.
6. **R6.** Roots that other items handle are excluded:
   - Edge, Chrome, Brave, Vivaldi, Opera and Opera GX (the browser items);
   - the new Teams package `MSTeams_8wekyb3d8bbwe` (`app.teams.new`);
   - any root that a dedicated app item names.
7. **R7.** WebView2 roots of Windows shell packages (`MicrosoftWindows.*`, `Microsoft.Windows.*`) are excluded from the generic item. They belong to the shell, which restarts them on its own. On the test PC the CBS root was in use by five process types [MEASURED]. Their temp folders are already covered by `sys.temp.appx`.

How to tell that an install is Electron: look for `resources\app.asar` beside the exe [ASSUMPTION: common Electron packaging; not checked per app]. Fettle does not need this. The user-data signature above is enough, and it is safer, because it looks at the folder that will be cleaned.

Where to look: search only to a fixed depth. This keeps the scan to a few hundred directory checks [INFERENCE].
- `%APPDATA%\*` and `%LOCALAPPDATA%\*` (this also finds `Claude-Data` and `Claude-3p`)
- `%LOCALAPPDATA%\*\*` and `%LOCALAPPDATA%\*\*\User Data`
- `%LOCALAPPDATA%\*\*\EBWebView` (the new Outlook's `Microsoft\olk\EBWebView` [VERIFIED: S50])
- `%LOCALAPPDATA%\Packages\*\LocalState\EBWebView`
- `%LOCALAPPDATA%\Packages\*\LocalCache\Roaming\*` and `%LOCALAPPDATA%\Packages\*\LocalCache\Local\*`

These patterns do not reach everything. On the test PC they found all six roots that a depth-7 search found [MEASURED: review pass]. Roots that apps elsewhere use, and how Fettle should reach them:

| Root | Depth | Covered by |
|---|---|---|
| `%APPDATA%\Adobe\UXP\PluginsStorage\PHSP\<v>\Shared\EBWebView` (Photoshop UXP) [COMMUNITY: S48] | 6 under `%APPDATA%` | An explicit extra pattern `%APPDATA%\Adobe\UXP\PluginsStorage\*\*\Shared\EBWebView` in the generic item. GAP until added. |
| `%APPDATA%\Zoom\data\WebviewCache\...\CefWebView` [COMMUNITY: S48] | varies | `app.zoom.cache` (dedicated item), not the generic item. |
| `%LOCALAPPDATA%\Packages\MSTeams_8wekyb3d8bbwe\LocalCache\Microsoft\MSTeams\...` | 5 | `app.teams.new` only. Excluded from the generic item (R6). |
| `%LOCALAPPDATA%\Microsoft\olk\EBWebView` (new Outlook) [VERIFIED: S50] | 3 | The `*\*\EBWebView` pattern above. |

### 2.6 Is the owner running?

| Test | Result on the test PC | Use |
|---|---|---|
| `lockfile` exists | Present in Edge's root while Edge was not running (a stale file), and in three roots that were in use. The two idle WebView2 roots had none [MEASURED] | **Not a signal on its own.** |
| `lockfile` is held | Chromium creates `lockfile` with `GENERIC_WRITE`, `FILE_SHARE_READ` and `FILE_FLAG_DELETE_ON_CLOSE`. It treats a sharing violation as "another instance is running" and retries for 5 seconds [VERIFIED: S52]. A read open that shares read and write, but not delete, failed with a sharing violation in the Claude, Copilot and CBS WebView2 roots (all in use). It succeeded in Edge's root (not running) [MEASURED: `[IO.File]::Open(lockfile,'Open','Read','ReadWrite')`]. | **Primary test.** Probe with `CreateFile`, access `GENERIC_READ`, sharing `FILE_SHARE_READ` plus `FILE_SHARE_WRITE` (never `FILE_SHARE_DELETE`), `OPEN_EXISTING`, and close at once. A sharing violation means in use. No file means no signal. |
| A process command line contains `--user-data-dir=<R>` | Claude: the GPU, renderer, utility and crashpad processes carry it; the main process does not. WebView2: all six processes carry it, the browser process too. Copilot (`copilotapp.exe`): only the crashpad handler carries it, 1 of 10 processes [MEASURED: `Get-CimInstance Win32_Process`] | **Second test.** Complete for WebView2, good for Electron, weak for browser-kind roots. |
| The process image path is under the install folder | Squirrel itself uses this before it deletes a version folder [VERIFIED: S13] | **Third test.** Needed for browser-kind roots (for example images under `%PROGRAMFILES(X86)%\Microsoft\Copilot\Application`) and for updater leftovers. |
| WebView2 guidance | Microsoft: end the WebView2 session and wait for the browser process and all child processes to exit before deleting a UDF. Prefer the app's own clear-data APIs [VERIFIED: S7] | The same tests apply. |

The first version of this note called the lockfile unreliable. That probe had shared delete access, and an open that shares delete succeeds even on a live root [MEASURED: Claude's lockfile opened only with `FileShare` `ReadWrite, Delete`]. The corrected probe above is reliable on the test PC.

Decision rule:
- A root is idle only when all three tests say idle.
- Any error, such as access denied while reading a command line, counts as "in use". Fail closed.
- The lockfile probe needs no access to other processes. So it also works in a non-elevated run and for roots of other users [INFERENCE].
- The probe must hold its handle only for an instant. While it is open, Chromium's own open of the file fails, and Chromium retries for 5 seconds [VERIFIED: S52]. A probe of a few milliseconds therefore cannot block an app's start [INFERENCE].

### 2.7 False positives and traps

| Looks like | Actually | Example | Rule |
|---|---|---|---|
| A large folder in userData | Programs the app manages, in use | `%APPDATA%\Claude\claude-code` was 293.4 MB in 3 files, and two running processes started from `claude-code\<version>\<hash>\claude.exe` [MEASURED] | Delete only names on the cache list. |
| A large folder in a browser root | An installed component | Edge `ProvenanceData` 168.6 MB, `Edge Entity Extraction` 19.5 MB [MEASURED] | Not on the cache list. Leave it. |
| A folder called `cache` | Unsynced edits | OneNote `%LOCALAPPDATA%\Microsoft\OneNote\16.0\cache` [COMMUNITY: C8]; OneNote for Windows 10 `...\Packages\Microsoft.Office.OneNote_8wekyb3d8bbwe\LocalCache` [VERIFIED: S53] | refuse |
| A "cache" | Files pending upload | `OfficeFileCache` [VERIFIED: S20]; Drive's content cache [VERIFIED: S28; folder name COMMUNITY: S48] | refuse |
| An add-in "cache" | Sideloaded add-ins | `%LOCALAPPDATA%\Microsoft\Office\16.0\Wef` [VERIFIED: S22] | Reset only, never a cache item. |
| Office template files | `Normal.dotm` with the user's styles and customizations | `%APPDATA%\Microsoft\Templates` [VERIFIED: S54]; winapp2 deletes `*.dot*` there | refuse |
| A "Storage" cache | Offline downloads | `%LOCALAPPDATA%\Spotify\Storage` [COMMUNITY: C10, S48] | refuse by default |
| An IndexedDB "metadata cache" | Rebuildable, but app-managed | Obsidian [VERIFIED: S26] | Never delete. Use the app's own rebuild. |
| Session files | Unsaved editor buffers and local history | VS Code `%APPDATA%\Code\Backups`, `User\History` [ASSUMPTION] | never |
| Recovery files in `%TEMP%` | User data | Blender `quit.blend` and autosaves [VERIFIED: S57] | Exclude from `sys.temp.user` (7.1 item 10). |
| A `*Cache` wildcard | Matches any folder whose name ends in Cache | winapp2 `%AppData%\Discord*\*Cache` [COMMUNITY: S48] | Exact names plus signature only. |
| `-journal`, `-wal`, `-shm` files on their own | SQLite recovery data. "If the hot journal files are moved, deleted, or renamed after a crash or power failure ... the database may go corrupt" [VERIFIED: S40]. S40 does not discuss `-shm`. | winapp2 Zoom and Dropbox rules [MEASURED: winapp2 text] | Never delete a sidecar on its own. Deleting a whole closed store (database plus sidecars) is a different case (7.1 item 9). |
| `*.LOG1`, `*.LOG2` files | Registry hive transaction logs: "A transaction log of changes to the keys and value entries in the hive" [VERIFIED: S55] | `Packages\*\Settings\settings.dat.LOG1/LOG2` (122 files), `Packages\*\SystemAppData\Helium\User.dat.LOG1/LOG2` and `UserClasses.dat.LOG1/LOG2` (36 files) [MEASURED] | never |
| A package's `AC` folder | Also token and cookie stores | `AC\TokenBroker` in StartMenuExperienceHost, ContentDeliveryManager and Client.CBS [MEASURED]; `AC\INetCookies` | Clean only `AC\Temp` and `AC\INetCache`, as `sys.temp.appx` does. |
| Old version folders | Hard links shared with other products | Edge, EdgeCore, EdgeWebView, Copilot (see 2.9) | Never. The updaters remove them. |
| Steam `appcache` | Steam's own app metadata, not a Chromium cache | - | Out of scope [ASSUMPTION]. |
| Windows shell WebView2 | System components | `MicrosoftWindows.Client.CBS` in use [MEASURED] | Excluded by R7. |

### 2.8 MSIX-packaged desktop apps

- On Windows 10 version 1903 and later, new files that a packaged desktop app writes under AppData go to `%LOCALAPPDATA%\Packages\<PFN>\LocalCache\Roaming` or `\Local`. Files that already exist in the real AppData are changed in place. Windows removes the redirected data at uninstall [VERIFIED: S8].
- On earlier builds, every write under AppData, deletes included, is copied on write to the private location [VERIFIED: S8]. Fettle supports those builds, so its rule must work there too.
- A package manifest can exclude folders from this redirection. The Claude package excludes:
  - `%LOCALAPPDATA%\Claude\logs`
  - `Claude-3p`
  - `Claude-Data`
  - `Microsoft\Office\16.0\WEF`, with the comment "Filesystem writes to sideload Office add-in manifest"
  - and the registry key `HKCU\SOFTWARE\Microsoft\Office\16.0\WEF\TrustedCatalogs`

  [MEASURED: AppxManifest.xml, `virtualization:ExcludedDirectories` and `ExcludedKey`]
- Result on the test PC: Claude started as a Squirrel install. `%LOCALAPPDATA%\SquirrelTemp\Squirrel-Install.log` records an install to `%LOCALAPPDATA%\AnthropicClaude\app-19.9903.1`, and that folder no longer exists. Claude is now MSIX package `Claude_pzs8sxrjxfjjc`. Its userData stayed in the real `%APPDATA%\Claude` (485.5 MB). The package folder is 0.3 MB and holds `LocalCache\Roaming\{Microsoft,xpdf}`, but no Claude userData [MEASURED].
- Rule: for each app, look in both the real AppData and the package's `LocalCache`, on every Windows build. A real-AppData copy is not removed when the package is uninstalled [INFERENCE: S8 says only redirected data is removed].

### 2.9 Hard links and honest sizes

The Edge family's program folders share files through hard links. `msedge.dll` had 4 links: `Edge\Application\<v>`, `EdgeCore\Optimized`, `EdgeCore\<v>` and `Copilot\Application\<v>`. For version 158, the links also included `EdgeWebView\Application\158` [MEASURED].

The four folders `Edge`, `EdgeCore`, `EdgeWebView` and `Copilot` under `%PROGRAMFILES(X86)%\Microsoft` held 6,541 file names. Summed by name they came to 9,351 MB. Counted once per file ID, the same files took 2,606 MB. 6,168 of the names had more than one link [MEASURED: `GetFileInformationByHandle` probe, files opened for attributes only]. The whole of `%PROGRAMFILES(X86)%\Microsoft` (6,754 names, adding `EdgeUpdate` and `Temp`) came to 9,564 MB by name and 2,818 MB unique [MEASURED].

Fettle should count freed space by file ID (volume serial number plus file index), not by path. Deleting one name of a linked file frees nothing.

## 3. Detecting installed apps

| Method | Where | What it gives | Notes |
|---|---|---|---|
| Uninstall keys | `HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall`, `HKLM\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall`, `HKCU\...\Uninstall` (and `HKU\<SID>\...` for other loaded users) | `DisplayName`, `DisplayVersion`, `Publisher`, `InstallLocation`, `UninstallString` [VERIFIED: S17] | Per-user installers (Squirrel, electron-builder, VS Code's user setup) write to HKCU [COMMUNITY: S48 Discord detects `HKCU\...\Uninstall\Discord`; MEASURED: VS Code (User) under HKCU]. Edge, EdgeWebView and Copilot were under WOW6432Node [MEASURED]. |
| AppX / MSIX | `Get-AppxPackage` (current user), `-AllUsers` (needs admin) | `PackageFamilyName`, `InstallLocation`, `Version`, `SignatureKind` | Data lives in `%LOCALAPPDATA%\Packages\<PFN>`. MSIX apps have **no** Uninstall key. Claude (`Claude_pzs8sxrjxfjjc`, 19.9903.1.0), new Teams and the new Outlook had none [MEASURED]. |
| App Paths | `HKLM` or `HKCU\Software\Microsoft\Windows\CurrentVersion\App Paths\<exe>`, (Default) = full path [VERIFIED: S18] | The exe path | Many Electron apps do not register here [ASSUMPTION]. |
| Known exe paths | `%LOCALAPPDATA%\<app>\Update.exe` (Squirrel) [VERIFIED: S12]; `%LOCALAPPDATA%\Programs\<app>\` (per-user installers) [MEASURED: VS Code, Python]; `%PROGRAMFILES%\<app>` | Presence | Cheap. Good for `detect` entries. |
| Package managers and portable apps | Scoop installs to `%USERPROFILE%\scoop` [VERIFIED: S58]; Chocolatey and portable zips put programs anywhere | Presence, if Fettle knows where to look | Such apps may have no Uninstall key [ASSUMPTION]. Their data roots must never be judged abandoned on key evidence alone (7.5). |
| Running processes | `Win32_Process` image path and command line | In use, and which root | See 2.6. |
| Data folder only | userData exists, but no key, package or exe | Possibly a leftover of a removed app | Belongs to the "abandoned leftovers" tier (7.5), not to cache cleaning. |

Rules:
- Detection decides relevance only (REFERENCE.md section 10). It never decides what to run.
- An elevated run must not execute binaries found through HKCU or per-user paths. This rule already exists for Uninstall entries (REFERENCE.md sections 3 and 7). Keep it for every per-user exe, including `Update.exe`, Squirrel's `--squirrel-obsolete` hooks and `OneDrive.exe` (see open questions).
- Absence of an Uninstall key is not evidence that an app is absent. Check AppX, known exe paths and package-manager folders as well.

## 4. App inventories

In every table, "Close first" means the owner's processes must not be running (2.6). New app items skip while the owner runs; they do not force it closed (7.1 item 8). Paths are the defaults. Most apps let the user move their cache.

### 4.1 Communication

**Discord** (Electron, Squirrel; also `discordptb`, `discordcanary`). Detect: `HKCU\...\Uninstall\Discord` [COMMUNITY: S48] or `%LOCALAPPDATA%\Discord\Update.exe` [ASSUMPTION]. Discord's own help says to close Discord and delete `%AppData%\Discord` [VERIFIED: S36, search extract only; page returned 403]. That is a full reset, not a cache clean.

| Path | Class | Close first | Fettle | winapp2 | Evidence |
|---|---|---|---|---|---|
| `%APPDATA%\discord\` cache list (2.2) | Cache | yes | GAP | Discord * | COMMUNITY: C6, S48 |
| `%APPDATA%\discord\logs`, `Crashpad\reports`, `module_data\crashlogs` | Log | yes | GAP | Discord * | COMMUNITY: S48 |
| `%APPDATA%\discord\Local Storage`, `IndexedDB`, `Network`, `Local State` | User data (sign-in) | - | refuse | not touched | INFERENCE: 2.3 |
| `%APPDATA%\discord\blob_storage` | Grey | yes | site-data tier only | Discord * (data!) | COMMUNITY: S48 |
| `%LOCALAPPDATA%\Discord\app-<version>` | Updater leftover | yes | GAP (4.7 Squirrel rule) | not covered | VERIFIED: S12, S13 |
| `%LOCALAPPDATA%\Discord\packages\*.nupkg` | Updater leftover | yes | GAP | Discord * deletes **all** nupkg | VERIFIED: S13 keeps the new version's package |

**Slack** (Electron). Official route: Help > Troubleshooting > Clear Cache and Restart [VERIFIED: S24]. Detect: Uninstall key or `%LOCALAPPDATA%\slack\slack.exe` [ASSUMPTION]. Slack also ships MSI and MSIX builds [ASSUMPTION].

| Path | Class | Close first | Fettle | winapp2 | Evidence |
|---|---|---|---|---|---|
| `%APPDATA%\Slack\` cache list | Cache | yes | GAP | Slack * | COMMUNITY: S48 |
| `%APPDATA%\Slack\Service Worker\CacheStorage` | Grey | yes | site-data tier | Slack * | COMMUNITY: S48 |
| `%APPDATA%\Slack\logs` | Log | yes | GAP | Slack * | COMMUNITY: S48 |
| `%APPDATA%\Slack\Local Storage`, `IndexedDB`, `Network`, `storage` | User data | - | refuse | not touched | INFERENCE: 2.3 |

**Zoom** (native app with CEF views). Detect: `%APPDATA%\Zoom\bin\Zoom.exe` or an Uninstall key [ASSUMPTION]. SDK logs: `%APPDATA%\zoomsdk\logs` [VERIFIED: S38].

| Path | Class | Close first | Fettle | winapp2 | Evidence |
|---|---|---|---|---|---|
| `%APPDATA%\Zoom\logs` | Log | yes | GAP | Zoom * | COMMUNITY: C7, S48 |
| `%APPDATA%\Zoom\data\WebviewCache\...\CefWebView\` cache list | Cache (CEF) | yes | GAP (dedicated item `app.zoom.cache`; the generic search does not reach it) | Zoom * | COMMUNITY: S48 |
| `%APPDATA%\Zoom\data\ConfAvatar`, `WaitingRoom` | Cache (images) | yes | GAP | Zoom * | COMMUNITY: S48 |
| `%APPDATA%\Zoom\data\*.db` | User data (settings, chat) | - | refuse | Zoom * deletes their `-journal`, `-wal`, `-shm` files without the database (data!) | VERIFIED: S40 |
| `%APPDATA%\Zoom\bin` | App-managed (per-user program) | - | refuse | - | ASSUMPTION |

**Microsoft Teams (new)** (WebView2, MSIX `MSTeams_8wekyb3d8bbwe`). Microsoft's documented method is to quit Teams and delete everything in `%userprofile%\appdata\local\Packages\MSTeams_8wekyb3d8bbwe\LocalCache\Microsoft\MSTeams`. Settings > Apps > Reset is the alternative, and it "deletes" personalisation [VERIFIED: S19]. Microsoft calls clearing the cache "not a general first step", and warns against it for chat problems because it deletes diagnostic logs [VERIFIED: S19].

| Path | Class | Close first | Fettle | winapp2 | Evidence |
|---|---|---|---|---|---|
| `%LOCALAPPDATA%\Packages\MSTeams_8wekyb3d8bbwe\LocalCache\Microsoft\MSTeams\*` | Reset (documented cache clear) | yes (`ms-teams`) | `app.teams.new` (low, off) | **no rule** for this package [MEASURED: winapp2 search] | VERIFIED: S19 |

On the test PC, Teams (new) was installed (26304.1215.5447.8183) but had never run. The MSTeams folder did not exist yet [MEASURED].

**Microsoft Teams (classic)** (Electron, Squirrel-like `current` and `previous` folders). Classic Teams reached end of availability on July 1, 2025: "the classic client no longer works" [VERIFIED: S49]. So its folders are leftovers on most PCs. They belong to the abandoned-leftovers tier (7.5) as much as to cache cleaning. The catalog's `app.teams.classic` already says "mostly leftovers". The test PC had neither folder [MEASURED].

| Path | Class | Close first | Fettle | winapp2 | Evidence |
|---|---|---|---|---|---|
| `%APPDATA%\Microsoft\Teams\*` | Reset (documented); leftover after retirement | yes (`Teams`) | `app.teams.classic` (low, off) | Microsoft Teams * (87 rules, including IndexedDB, Local Storage and Cookies) | VERIFIED: S19, S49 |
| `%LOCALAPPDATA%\Microsoft\Teams` (`current`, `previous`, `Update.exe`) | Updater leftover; leftover after retirement | yes | GAP | Microsoft Teams * | COMMUNITY: S48 |

winapp2 spells one path `...\Teams\packaqes\squirreltemp`, so that rule never matches [MEASURED: winapp2 text].

**WhatsApp** (Store package `5319275A.WhatsAppDesktop_cv1g1gvanyjgm` [ASSUMPTION: from news reports]). News sites report that WhatsApp moved from a native app to a WebView2 wrapper in 2025 [COMMUNITY: C3; no primary source]. Its user-data folder, message store and process name are unknown [ASSUMPTION: the packaged default would be `...\Packages\<PFN>\LocalState\EBWebView` (S7), but WhatsApp may set its own folder; not measured, app not installed]. Fettle should add no WhatsApp item until these are measured.

| Path | Class | Close first | Fettle | winapp2 | Evidence |
|---|---|---|---|---|---|
| The package's WebView2 root, cache list | Cache | yes | GAP (generic item, if the root is under `LocalState\EBWebView`) | **no rule** for this package [MEASURED] | ASSUMPTION |
| Package `TempState`, `AC\INetCache` | Temp | - | `sys.temp.appx` | - | catalog |
| Message database (location unknown) | User data | - | refuse | - | ASSUMPTION |
| `%APPDATA%\WhatsApp` (old Electron build) | Cache and data | yes | GAP | WhatsApp * (includes `blob_storage`) | COMMUNITY: S48 |

**Signal** (Electron, electron-updater). The database is SQLCipher. Since July 2024 its key is wrapped by Electron `safeStorage` and stored as `encryptedKey` in `config.json`. The code falls back to a legacy plain `key` and migrates it [VERIFIED: S39, commit e449702; COMMUNITY: C4]. The pull requests that first proposed this (6849, 6933) were closed without being merged; the shipped change is the commit. Deleting `Local State` therefore makes the message database unreadable [INFERENCE: `safeStorage` uses Chromium's os_crypt key in `Local State`, C2, S6].

| Path | Class | Close first | Fettle | winapp2 | Evidence |
|---|---|---|---|---|---|
| `%APPDATA%\Signal\` cache list | Cache | yes | GAP | Signal Messenger * | COMMUNITY: S48 |
| `%APPDATA%\Signal\logs` | Log | yes | GAP | Signal Messenger * | COMMUNITY: S48 |
| `%APPDATA%\Signal\sql\`, `attachments.noindex\`, `config.json`, `Local State` | User data and keys | - | refuse | not touched [MEASURED] | VERIFIED: S39 (config.json key); INFERENCE (Local State) |
| `%APPDATA%\Signal\blob_storage`, `temp` | Grey | yes | site-data tier | Signal Messenger * | COMMUNITY: S48 |
| `%LOCALAPPDATA%\signal-desktop-updater\` | Updater leftover | yes | GAP (4.7 rule) | Signal Messenger * (`installer.exe`) | VERIFIED: S15, S16 |

**Telegram Desktop** (Qt, not Chromium). Official in-app route: Settings > Advanced > Manage local storage > Clear all [COMMUNITY: C5]. Portable copies keep `tdata` beside `Telegram.exe`, and Fettle will not find them.

| Path | Class | Close first | Fettle | winapp2 | Evidence |
|---|---|---|---|---|---|
| `%APPDATA%\Telegram Desktop\tdata` | User data (session keys, settings) | - | refuse | only the dumps and the cache inside it | COMMUNITY: C5 |
| `...\tdata\user_data\cache`, `...\tdata\user_data\media_cache` | Cache | yes | GAP | Telegram Desktop * (recursive) | COMMUNITY: C5, S48 |
| `%APPDATA%\Telegram Desktop\log*.txt`, `tdata\dumps\*.dmp` | Log / crash | yes | GAP | Telegram Desktop * | COMMUNITY: S48 |
| `%APPDATA%\Telegram Desktop\tupdates\temp` | Updater leftover | yes | GAP | Telegram Desktop * | COMMUNITY: S48 |

**Webex.** Cisco's steps: sign out, end the Webex process, delete the contents of `%LOCALAPPDATA%\CiscoSpark`. Help > Health Checker > Reset does the same from inside the app [VERIFIED: S34, search extract]. Webex Meetings uses `%LOCALAPPDATA%\WebEx\wbxcache` [VERIFIED: S35, search extract].

| Path | Class | Close first | Fettle | winapp2 | Evidence |
|---|---|---|---|---|---|
| `%LOCALAPPDATA%\CiscoSpark\*` | Reset (sign-out) | yes | GAP | Cisco WebEx * (launcher only) | VERIFIED: S34 |
| `%LOCALAPPDATA%\WebEx\wbxcache` | Cache | yes | GAP | Cisco WebEx * (recursive) | VERIFIED: S35 |

### 4.2 Productivity

**Microsoft Office.**

| Path | Class | Close first | Fettle | winapp2 | Evidence |
|---|---|---|---|---|---|
| `%LOCALAPPDATA%\Microsoft\Office\16.0\OfficeFileCache` (default; Group Policy can move it) | **User data**: files pending upload, kept up to 365 days since Version 2512 | - | **refuse**. Point to File > Options > Save > Cache Settings > Delete cached files | Microsoft Office * deletes it recursively (data!); Fettle's importer accepts it [MEASURED] | VERIFIED: S20 ("not recommended ... crashes and/or unrecoverable data loss"), S21 |
| `%LOCALAPPDATA%\Microsoft\Office\16.0\Wef\*` | **Reset**: deleting its contents is how "to remove all sideloaded add-ins from Excel, Word, and PowerPoint" [VERIFIED: S22]. The Claude MSIX writes an Office add-in manifest here [MEASURED: manifest comment] | yes (Office apps; skip while they run) | GAP. Proposed `app.office.addinreset` (moderate, off, never default) | **no rule** [MEASURED] | VERIFIED: S22 |
| `%LOCALAPPDATA%\Packages\Microsoft.Win32WebViewHost_cw5n1h2txyewy\AC\#!123\INetCache\*` | Cache (add-in web content). Microsoft: delete it "If the following folder exists" | yes | `AC\INetCache` itself is covered by `sys.temp.appx`; `AC\#!123\INetCache` is GAP. On the test PC the host's `AC` held `INetCache`, `INetCookies`, `INetHistory` and `Temp`, and no `#!123` [MEASURED] | Universal Windows Platform * targets `Microsoft.Win32WebViewHost_8wekyb3d8bbwe`, the wrong publisher ID, so it misses [MEASURED] | VERIFIED: S22 |
| `%LOCALAPPDATA%\Microsoft\Outlook\HubAppFileCache` | Cache (classic Outlook, unified-manifest add-ins) | yes | GAP (part of the add-in reset) | - | VERIFIED: S22 |
| `%APPDATA%\Microsoft\Office\Recent`, `%LOCALAPPDATA%\Microsoft\Office\OffDiag` | Privacy / log | - | `app.office.recent` | Microsoft Office * | catalog |
| `%LOCALAPPDATA%\Microsoft\Office\UnsavedFiles`, `%APPDATA%\Microsoft\Word`, `Excel`, `PowerPoint` | **User data** (AutoRecover, unsaved documents) | - | **refuse** | Microsoft Office Unsaved Files * deletes all four recursively (data!); Fettle accepts it [MEASURED] | INFERENCE: these are AutoRecover locations |
| `%APPDATA%\Microsoft\Templates` (`Normal.dotm` and user templates) | **User data**: "default styles and customizations". Word makes a fresh default only when the file is missing, without the old customizations | - | **refuse** | Microsoft Office * FileKey7 deletes `*.dot*;*.pot*;*.xlt*` there (data!); Fettle accepts it [MEASURED] | VERIFIED: S54 |
| `%APPDATA%\Microsoft\Document Building Blocks` | **User data** (custom Quick Parts and building blocks) | - | **refuse** | Microsoft Office * FileKey2, recursive (data!); Fettle accepts it [MEASURED] | INFERENCE: user-saved building blocks live here |
| Click-to-Run update `Download` and `Apply` folders. Commonly reported as `%PROGRAMFILES%\Microsoft Office\Updates\Download` and `\Apply` | Updater, in flight | - | **refuse** | none | VERIFIED: S23 names a "Download folder" and an "Apply folder"; updates that could not be applied before a restart "are applied as Windows starts". Paths ASSUMPTION (community reports, no source read) |
| `MSOCache`, `Package Cache` | Installer caches | - | refuse (REFERENCE.md section 6: needed to repair, patch and uninstall) | - | REFERENCE.md |

Supported levers instead of deleting the Office Document Cache [VERIFIED: S20]:
- In each Office app: File > Options > Save > Cache Settings > Delete cached files. Since Version 2512 a second prompt covers files with pending uploads.
- Policy values under `HKCU\Software\Policies\Microsoft\Office\16.0\Common\FileIO`: `AgeOutPolicy` (days, default 14) and `AgeOutPolicyIncludingFilesPendingUpload` (days, default 365). Office uses the larger of the two.

Fettle should report these and point to them. It should not write the policy values, because a policy is the administrator's choice [INFERENCE].

On the test PC, `Wef` existed and was empty. There was no Click-to-Run install and no `OfficeFileCache` [MEASURED].

**New Outlook** (WebView2, package `Microsoft.OutlookForWindows_8wekyb3d8bbwe`, process `olk`). Settings live in the package folder and in `%LOCALAPPDATA%\Microsoft\olk` [VERIFIED: S50]. Microsoft's own cache-clearing route is `olk.exe --devtools` > Network > Clear browser cache [VERIFIED: S22]. Installed on the test PC but never run, so `olk` did not exist [MEASURED].

| Path | Class | Close first | Fettle | winapp2 | Evidence |
|---|---|---|---|---|---|
| `%LOCALAPPDATA%\Microsoft\olk\logs`, `olk\cache` | Log ("Diagnostics and performance logs"; excluding them from roaming has "No effect") | yes | GAP (`log.apps`) | - | VERIFIED: S50 |
| `%LOCALAPPDATA%\Microsoft\olk\EBWebView\Default\Cache`, `Code Cache` | Cache | yes | GAP (generic item, `*\*\EBWebView` pattern) | - | VERIFIED: S50 |
| `olk\EBWebView\Default\Service Worker\CacheStorage`, `WebStorage` | Grey (cached scripts; "Slower app reload") | yes | site-data tier | - | VERIFIED: S50 |
| `olk\EBWebView\Default\IndexedDB`, `Local Storage`, `olk\Attachments` | User data ("Stores user and app data") | - | refuse | - | VERIFIED: S50 |

**OneNote.** The desktop OneNote cache holds changes that have not synced. Deleting it loses them [COMMUNITY: C8, Microsoft Q&A]. The path is shown in File > Options > Save & Backup > Cache file location [COMMUNITY: C8]. For OneNote for Windows 10, Microsoft says that changes can be "stored only in the OneNote cache", and that "The cache will be lost if the user uninstalls OneNote for Windows 10" [VERIFIED: S53].

| Path | Class | Close first | Fettle | winapp2 | Evidence |
|---|---|---|---|---|---|
| `%LOCALAPPDATA%\Microsoft\OneNote\16.0\cache` | **User data** | - | **refuse** | Microsoft Office * deletes `OneNote\*\cache` recursively (data!) [MEASURED] | COMMUNITY: C8 |
| `OneNoteOfflineCache.onecache`, `OneNoteOfflineCache_Files` | **User data** (offline notebooks) | - | **refuse** | Microsoft Office * (data!) | INFERENCE: same role |
| `%LOCALAPPDATA%\Packages\Microsoft.Office.OneNote_8wekyb3d8bbwe\LocalCache` | **User data** (OneNote for Windows 10; may hold the only copy of changes) | - | **refuse** | - | VERIFIED: S53 |
| OneNote for Windows 10 app | Removal deletes the cache above | - | `bloat.ms.office.onenote` (removal, risk low, **default on**). Should become moderate, off, with a warning (7.2) | - | VERIFIED: S53; catalog |

**Adobe Acrobat and Reader.** winapp2 lists folders named `Cache` and `Security\CRLCache`, plus `*.lst` files, under the Acrobat profile folders [COMMUNITY: S48]. We did not verify the exact layout with Adobe (the helpx pages returned 403). Acrobat's updater, ARM, is covered in 4.7.

| Path | Class | Close first | Fettle | winapp2 | Evidence |
|---|---|---|---|---|---|
| Acrobat `Cache`, `CRLCache` folders | Cache | yes | GAP | Adobe Acrobat *, Adobe Acrobat Reader * | COMMUNITY: S48 |
| `%LOCALAPPDATA%\Adobe\ARM`, `%PROGRAMDATA%\Adobe\ARM` | Updater | - | GAP, report only (4.7) | Adobe Acrobat *, Adobe Acrobat Reader * delete both recursively; Fettle accepts them [MEASURED] | COMMUNITY: C11, S48 |

**Notion** (Electron, electron-updater). The official route is Help > Troubleshooting > Reset & Erase All Local Data. Deleting `%APPDATA%\Notion` by hand is the same full reset [VERIFIED: S25].

| Path | Class | Close first | Fettle | winapp2 | Evidence |
|---|---|---|---|---|---|
| `%APPDATA%\Notion\` cache list, and the same inside `Partitions\*` | Cache | yes | GAP | Notion * | COMMUNITY: S48 |
| `%APPDATA%\Notion\logs` | Log | yes | GAP | Notion * | COMMUNITY: S48 |
| Everything else in `%APPDATA%\Notion` | User data (offline pages, unsynced edits) | - | refuse | - | VERIFIED: S25 |
| `%LOCALAPPDATA%\notion-updater` | Updater leftover | yes | GAP | Notion * (recursive) | VERIFIED: S16 naming |

**Obsidian** (Electron). Global settings, including the vault list in `obsidian.json`, live in `%APPDATA%\obsidian`. The metadata cache sits in IndexedDB and the app can rebuild it [VERIFIED: S26].

| Path | Class | Close first | Fettle | winapp2 | Evidence |
|---|---|---|---|---|---|
| `%APPDATA%\obsidian\` cache list | Cache | yes | GAP | Dynalist Obsidian * | COMMUNITY: S48 |
| `%APPDATA%\obsidian\obsidian.json`, `IndexedDB` | Settings / app-managed | - | refuse | - | VERIFIED: S26 |
| Vault folders, including `.obsidian` | User data | - | refuse | - | VERIFIED: S26 |
| `%LOCALAPPDATA%\obsidian-updater` | Updater leftover | yes | GAP | Dynalist Obsidian * | VERIFIED: S16 naming |

**Evernote.** The official route is to log out and choose to remove Evernote data from the device [VERIFIED: S37, search extract; page returned 403]. The local database is in `%APPDATA%\Evernote` (`conduit-storage`) [COMMUNITY: C17].

| Path | Class | Close first | Fettle | winapp2 | Evidence |
|---|---|---|---|---|---|
| `%APPDATA%\Evernote` (database) | User data | - | refuse | only old updater and log paths | COMMUNITY: C17, S48 |
| Electron cache list in the same folder | Cache | yes | GAP (generic item) | - | ASSUMPTION: Evernote 10 is Electron |

### 4.3 Media

**Spotify** (desktop build and Store package `SpotifyAB.SpotifyMusic_zpdnekdrzrea0`). In-app route: Settings > Storage > Clear cache [COMMUNITY: C10].

| Path | Class | Close first | Fettle | winapp2 | Evidence |
|---|---|---|---|---|---|
| `%LOCALAPPDATA%\Spotify\Storage` | Streaming cache **and** offline downloads | yes | refuse by default | Spotify - Downloaded Songs * deletes it (data!). Spotify * also reaches it (see below) | COMMUNITY: C10, S48 |
| `%LOCALAPPDATA%\Spotify\*` except `Storage` | Cache | yes | GAP | Spotify * (removes the folder itself) | COMMUNITY: S48 |
| Package `LocalCache\Spotify` | Cache (Store build) | yes | GAP | Spotify * | COMMUNITY: S48 |
| `%APPDATA%\Spotify\*.log` | Log | yes | GAP | Spotify * | COMMUNITY: S48 |
| Store app itself | - | - | `bloat.sponsored.spotifyab-spotifymusic` | - | catalog |

[Spotify *] has `FileKey9=%LocalAppData%\Spotify|*|REMOVESELF` with `ExcludeKey1=PATH|%LocalAppData%\Spotify\Storage\*\|*` [MEASURED: winapp2 text]. In Fettle, a PATH exclusion matches files in the named folder and below it. Here the named folder is `Storage\*`, so it protects files in the subfolders of `Storage` but not files directly in `Storage` [INFERENCE: `Test-FettleExcluded` and `ConvertTo-FettleExcludes`, Fettle.ps1 lines 2707 to 2743; not run]. Until a test proves otherwise, treat [Spotify *] as also touching `Storage`.

**VLC.** Settings live in `%APPDATA%\vlc\vlcrc` [VERIFIED: S44]. The Start-menu shortcut "Reset VLC media player preferences and cache files" deletes the `vlc` folder [VERIFIED: S45, search extract].

| Path | Class | Close first | Fettle | winapp2 | Evidence |
|---|---|---|---|---|---|
| `%APPDATA%\vlc\art` | Cache (album art) | yes | GAP | VLC Media Player * | COMMUNITY: C14, S48 |
| `%APPDATA%\vlc\crashdump` | Crash | - | GAP | VLC Media Player * | COMMUNITY: S48 |
| `%APPDATA%\vlc\vlcrc`, `ml.xspf` | Settings / media library | - | refuse | - | VERIFIED: S44; COMMUNITY: C14 |

**iTunes, Apple Music, Apple Devices.**

| Path | Class | Close first | Fettle | winapp2 | Evidence |
|---|---|---|---|---|---|
| `%USERPROFILE%\Apple\MobileSync\Backup`, `%APPDATA%\Apple Computer\MobileSync\Backup` | **User data** (device backups) | - | **refuse** | **no rule** [MEASURED] | VERIFIED: S30 |
| Logs and caches named in winapp2's Apple Devices *, iTunes *, Apple Music *, Apple TV * entries | Cache / log | yes | GAP | those entries | COMMUNITY: S48 (paths not verified with Apple) |

**Netflix.** The 2024 Windows app is a web wrapper with no downloads [COMMUNITY: C15]. What is left is package temp data and a WebView cache.

| Path | Class | Close first | Fettle | winapp2 | Evidence |
|---|---|---|---|---|---|
| Package `TempState`, `AC\INetCache` | Temp | - | `sys.temp.appx` | Netflix * | catalog |
| Package `LocalCache` | Cache | yes | GAP | Netflix * (recursive) | COMMUNITY: S48 |

### 4.4 Cloud sync

**OneDrive.** Measured on the test PC: `%LOCALAPPDATA%\Microsoft\OneDrive` was 277.7 MB. Of that, the version folder `23.081.0416.0001` was 250.8 MB, `logs` 1.6 MB, `setup` 0.6 MB and `settings` 0.2 MB [MEASURED].

| Path | Class | Close first | Fettle | winapp2 | Evidence |
|---|---|---|---|---|---|
| `%LOCALAPPDATA%\Microsoft\OneDrive\logs` | Log | yes (open while syncing) | GAP | Microsoft OneDrive * | COMMUNITY: C9 |
| `%LOCALAPPDATA%\Microsoft\OneDrive\setup\logs` | Log | - | GAP | Microsoft OneDrive * | COMMUNITY: S48 |
| `%LOCALAPPDATA%\Microsoft\OneDrive\settings` | Sync state | - | refuse (use reset) | - | INFERENCE |
| `%LOCALAPPDATA%\Microsoft\OneDrive\<version>` | App-managed (per-user program) | - | refuse | - | MEASURED |
| `%WINDIR%\System32\LogFiles\CloudFiles` | System log | - | refuse | refused by Fettle (system path) [MEASURED: replay] | Fettle guardrail |
| Reset | Reset | - | `app.onedrive.reset` (moderate, off) | - | REFERENCE.md 4.6 |
| The OneDrive folder | User data | - | protected root | - | Fettle guardrail |

**Dropbox.** `.dropbox.cache` is "automatically cleared every three days". Fully quit Dropbox and delete the files inside it [VERIFIED: S27]. The same page says its files "help improve performance and support uploads and downloads", which is why "fully quit" matters. On Windows it names `%HOMEPATH%\Dropbox\.dropbox.cache`, and the Dropbox folder name may include a team name or "(Personal)" [VERIFIED: S27]. The Dropbox folder can be moved. Its real path is the `path` field of `info.json`, found at `%APPDATA%\Dropbox\info.json` or `%LOCALAPPDATA%\Dropbox\info.json` [VERIFIED: S56]. Fettle should read it rather than assume `%USERPROFILE%\Dropbox`.

| Path | Class | Close first | Fettle | winapp2 | Evidence |
|---|---|---|---|---|---|
| `<Dropbox folder from info.json>\.dropbox.cache\*` (default `%USERPROFILE%\Dropbox`) | Cache | yes (fully quit) | GAP | Dropbox * (default path only) | VERIFIED: S27, S56 |
| `%LOCALAPPDATA%\Dropbox\Logs`, `CrashReports`, `QuitReports`; `%APPDATA%\Dropbox\logs` | Log | yes | GAP | Dropbox * | COMMUNITY: S48 |
| `%LOCALAPPDATA%\Dropbox\instance*\sync\*.sqlite3-*` | Sync database journals | - | **refuse** | Dropbox * (data!) | VERIFIED: S40 |
| `%APPDATA%\Dropbox\Filecache.db`, `SigStore.db` | Sync metadata (older builds) | - | **refuse** | Dropbox * (data!) | INFERENCE |
| `%PROGRAMFILES%\Dropbox\Update\Download` | Updater leftover | - | GAP | Dropbox * | COMMUNITY: S48 |

**Google Drive for desktop.** Default cache: `%LOCALAPPDATA%\Google\DriveFS`, which the `ContentCachePath` setting can move. "Files are moved here before they're uploaded. If you clear the cache before an upload is complete, that file will be lost." Google also advises against clearing the cache to try to fix general problems [VERIFIED: S28]. Offline edits are "stored in the cache until it's uploaded". Disconnecting the account removes offline files [VERIFIED: S29].

| Path | Class | Close first | Fettle | winapp2 | Evidence |
|---|---|---|---|---|---|
| `%LOCALAPPDATA%\Google\DriveFS\<account>\content_cache` | **User data** while uploads are pending | - | **refuse** | Google Drive * (recursive, data!) | VERIFIED: S28 (role); COMMUNITY: S48 (folder name `Content_Cache`) |
| `...\DriveFS\<account>\thumbnails_cache` | Cache | yes | GAP | Google Drive * | COMMUNITY: S48 |
| `...\DriveFS\Cef_Cache` cache folders | Cache (CEF) | yes | GAP | Google Drive * | COMMUNITY: S48 |
| `...\DriveFS\Logs`, `Crashpad\Reports` | Log | yes | GAP | Google Drive * | COMMUNITY: S48 |

**iCloud for Windows.** The iCloud Drive folder is `%USERPROFILE%\iCloud Drive` by default [VERIFIED: S31]. It is a sync root: deleting a file there deletes it in iCloud [INFERENCE]. Users report large logs under the package's `LocalCache\Local\Logs` [COMMUNITY: C16].

| Path | Class | Close first | Fettle | winapp2 | Evidence |
|---|---|---|---|---|---|
| `%USERPROFILE%\iCloud Drive` | User data | - | **refuse** | - | VERIFIED: S31 |
| Package `LocalCache\Local\Logs` | Log | yes | GAP | iCloud * | COMMUNITY: C16, S48 |

### 4.5 Creative

**Adobe Creative Cloud.**

| Path | Class | Close first | Fettle | winapp2 | Evidence |
|---|---|---|---|---|---|
| `%APPDATA%\Adobe\Common\Media Cache Files`, `%APPDATA%\Adobe\Common\Media Cache` | Cache (conformed audio, peak files, index) | yes (all Adobe video apps) | GAP | **no rule** [MEASURED] | COMMUNITY: C11 |
| `%APPDATA%\Adobe\Common\PTX`, `%APPDATA%\Adobe\*\logs`, Photoshop `CrashLogs`, `web-cache-temp` | Cache / log | yes | GAP | Adobe Premiere Pro *, Adobe Photoshop *, Adobe Creative Cloud * | COMMUNITY: S48 |
| `Photoshop Temp*` files in `%TEMP%` or the root of a scratch disk | Crash leftovers (scratch) | yes (Photoshop closed) | `%TEMP%`: `sys.temp.user`; scratch disks: GAP | - | COMMUNITY: C11 |
| `%APPDATA%\Adobe\Adobe Photoshop <version>\AutoRecover` | **User data** (crash recovery) | - | **refuse** | - | COMMUNITY: C20 |
| Premiere Pro `Adobe Premiere Pro Auto-Save` folders (by default beside the project; the user can choose another folder) | **User data** (project auto-saves) | - | **refuse**; not a fixed path | - | COMMUNITY: C21 |
| `%APPDATA%\Adobe\UXP\PluginsStorage\PHSP\<v>\Shared\EBWebView` | WebView2 root inside Photoshop | yes | GAP. Needs the explicit extra pattern in 2.5; the depth search does not reach it | Adobe Photoshop * (logs only) | MEASURED: winapp2 text |

The media cache location can be changed in each app's preferences. Delete the default location only, or read the configured path [COMMUNITY: C11].

**Blender.** The temporary directory defaults to the system temp folder when the preference is blank [VERIFIED: S43]. Blender saves `quit.blend` "into the temp-dir when you quit Blender under normal operation". Auto Save periodically writes a backup "to the" temp directory, and autosave files "are named like: <filename>_autosave.blend" [VERIFIED: S57].

| Path | Class | Close first | Fettle | winapp2 | Evidence |
|---|---|---|---|---|---|
| `%APPDATA%\Blender Foundation\Blender\<v>\config` | Settings (`userpref.blend`, `startup.blend`, `bookmarks`) | - | refuse | Blender * deletes only `recent-files.txt` (privacy) | COMMUNITY: S48 |
| `%TEMP%\quit.blend`, `%TEMP%\*_autosave.blend` | Recovery files (user data) | - | **exclude from `sys.temp.user`** (today it deletes them once they pass its age option) | - | VERIFIED: S57 |

Blender is one case of a general class: apps that keep recovery files in `%TEMP%`. The age option of `sys.temp.user` does not protect a recovery file that is older than the cutoff. So `sys.temp.user` needs an exclusion list of known recovery names (7.1 item 10).

**DaVinci Resolve.** In-app route: Playback > Delete Render Cache [COMMUNITY: C12].

| Path | Class | Close first | Fettle | winapp2 | Evidence |
|---|---|---|---|---|---|
| `<first Media Storage folder>\CacheClip` | Cache (render cache) | yes | GAP (path is in project settings) | - | COMMUNITY: C12 |
| `OptimizedMedia`, proxy media | Rebuildable but costly | - | refuse by default | - | COMMUNITY: C12 |
| `.gallery` stills, project database | User data | - | refuse | - | COMMUNITY: C12 |
| `%APPDATA%\Blackmagic Design\DaVinci Resolve\Support\logs`, `%PROGRAMDATA%\...\Support\logs` | Log | - | GAP | Blackmagic Design DaVinci Resolve * | COMMUNITY: S48 |

### 4.6 Utilities

| App | Path | Class | Close first | Fettle | winapp2 | Evidence |
|---|---|---|---|---|---|---|
| 7-Zip | `%TEMP%\7zO*` folders (files opened from an archive) | Temp | yes (the viewer, then 7-Zip) | `sys.temp.user` (with its age option) | 7-Zip * covers only MRU registry values | COMMUNITY: C13 |
| 7-Zip | `%TEMP%\7zE*` folders (drag-and-drop extraction) | Temp | yes (7-Zip) | `sys.temp.user` | - | VERIFIED: S42 (drag-and-drop extracts to a temp folder first); folder name COMMUNITY: C19 |
| WinRAR | `%TEMP%\Rar$EX*`, `%TEMP%\Rar$DI*` | Temp | - | `sys.temp.user` | WinRAR * covers only `*.tmp` in the program folder | VERIFIED: S41 ("WinRAR deletes these temp files on the following run, when they are at least 1 hour old"); folder names COMMUNITY |
| Java | `%USERPROFILE%\AppData\LocalLow\Sun\Java\Deployment\cache` | Cache (Web Start and applet files) | yes (browsers, `javaw`) | GAP | Oracle Java * covers `SystemCache` and `tmp`, **not** `Deployment\cache` [MEASURED: winapp2 text] | VERIFIED: S32 (parent `%APPDATA%\..\LocalLow\Sun\Java`); INFERENCE: S33 (`deployment.user.cachedir` defaults to `<user home>\cache`, and the user home holds `deployment.properties` in `...\Deployment`) |
| Java | `...\Deployment\deployment.properties`, `...\Deployment\security\` | Settings / trust store | - | refuse | - | VERIFIED: S33 (file names); INFERENCE (keep them) |
| Java | `%PROGRAMDATA%\Oracle\Java\installcache` | Installer leftover | - | GAP | Oracle Java * | COMMUNITY: S48 |

For Java, java.com's command (`rmdir /s /q deployment`) removes the whole `deployment` folder [VERIFIED: S32]. That also removes settings and trusted certificates [INFERENCE: S33 places those files there]. Fettle should delete only `cache` and `tmp`.

A file opened from an archive can be edited and saved back into `%TEMP%` while the viewer runs. The age option of `sys.temp.user` protects it [INFERENCE].

### 4.7 Updaters

**Squirrel.Windows** (Discord, classic Teams, older Slack, older Claude).
- Layout: `%LOCALAPPDATA%\<app>\Update.exe`, `app-<version>\` folders, and `packages\` (holding `RELEASES`, `*-full.nupkg`, `*-delta.nupkg`) [VERIFIED: S12].
- The docs say: "on the next startup ... all but current and immediately previous version of your app are deleted" [VERIFIED: S12].
- In the code, `cleanDeadVersions` runs from `ApplyReleases`, that is when an update is applied [VERIFIED: S13]. It:
  - first runs each old version's Squirrel-aware exes with `--squirrel-obsolete`. These are per-user binaries that Fettle must never run;
  - keeps the new and the current version folder, and skips any folder that a running process was started from;
  - writes a `.dead` marker when a folder cannot be deleted;
  - deletes every package listed in `RELEASES` except the new one, and rewrites `RELEASES` to that single entry.
- So leftovers appear when an update was never applied after download, or when a delete failed. Stray `*.nupkg` files outside `RELEASES` are rare [INFERENCE].
- `%LOCALAPPDATA%\SquirrelTemp` is the setup working folder. On the test PC it held only `Squirrel-Install.log`, left over from Claude's migration to MSIX [MEASURED].
- Deltas are built on the previous full package [VERIFIED: S12]. So deleting every `*.nupkg`, as winapp2's Discord entry does, forces a full download next time [INFERENCE].

**electron-updater** (electron-builder apps: Signal, Notion, Obsidian and many others).
- The cache folder is `%LOCALAPPDATA%\<updaterCacheDirName>`. The default name is the sanitized package name in lower case plus `-updater` [VERIFIED: S16].
- Downloads wait in `pending\` together with `update-info.json` [VERIFIED: S15]. "The downloaded update waits in the updater's pending cache directory, which the user can write to, until it is installed" [VERIFIED: S14].
- `update-info.json` holds `fileName`, `sha512` and `isAdminRightsRequired`, and sometimes `installOnNextLaunch`. It holds a `version` only for NSIS web installers [VERIFIED: S15].
- Cleanup in the current code [VERIFIED: S15]:
  - It empties `pending` when a newer update's file or checksum differs, or when the cached file is invalid.
  - `removeInstalledWebPackage` removes an NSIS web-installer package once that version is installed.
  - Nothing else removes an installed full installer. So one installer per app stays in `pending` until the next update.
- Apps ship older electron-updater versions, which may lack `installOnNextLaunch` and `removeInstalledWebPackage` [INFERENCE].
- winapp2 has 30 entries with `-updater` paths [MEASURED]. The test PC had none [MEASURED].

**Chromium updater (Google Updater).**
- Install folders: `%LOCALAPPDATA%\{COMPANY}\{UPDATERNAME}\{VERSION}` (user) or `%PROGRAMFILES%\...` (system).
- Logs: `{UPDATER_DATA_DIR}\updater.log`. Downloads are cached in `crx_cache`, one item per app.
- All three facts: [VERIFIED: S11].
- winapp2's Google Updater * covers its logs and Crashpad [COMMUNITY: S48]. The test PC had no Google Updater [MEASURED].

**Google Update (Omaha, legacy) and Microsoft Edge Update.** Omaha keeps a deliberate package cache. By default it purges packages above 500 MB in total or older than 180 days, and it purges lower versions of an app; Group Policy can change both limits [VERIFIED: S51]. EdgeUpdate is understood to derive from Omaha, so it probably behaves the same [INFERENCE: same layout and naming; not confirmed by Microsoft]. The same probably applies to legacy Google Update's `%PROGRAMFILES(X86)%\Google\Update\Download` [INFERENCE].

| Path | Class | Measured | Fettle | winapp2 |
|---|---|---|---|---|
| `%PROGRAMFILES(X86)%\Microsoft\EdgeUpdate\Download\{GUID}\<v>\` | Applied installers in a bounded package cache | 190.5 MB of 201.7 MB: `MicrosoftEdge_X64_159.0.4402.55_158.0.4370.61.exe` (73.5 MB, a 158 to 159 delta) twice, once under Edge's app ID and once under Copilot's, and `CopilotUndockedHost_X64` (43.5 MB). Edge and Copilot were already at 159.0.4402.55 [MEASURED] | GAP | **no rule** [MEASURED] |
| `%PROGRAMFILES(X86)%\Microsoft\Temp\EU*.tmp` | Updater temp | 11 MB [MEASURED] | GAP | - |
| `%PROGRAMFILES(X86)%\Microsoft\Edge\Application\<old v>` | Old version | 158 and 159 side by side, about 1.16 GB each by name | refuse: Edge deletes the old folder on restart [COMMUNITY: C1, C18] | - |
| `EdgeWebView\Application\<v>` | Runtime in use | in use by 6 processes | refuse | - |

**Adobe ARM** (Acrobat and Reader updater). Build folders pile up under `%PROGRAMDATA%\Adobe\ARM`. Community advice on deleting them conflicts [COMMUNITY: C11]. Fettle: GAP, report only. Note that winapp2 already deletes `%LocalAppData%\Adobe\ARM` and `%ProgramData%\Adobe\ARM` recursively, and Fettle's importer accepts both [MEASURED: replay]. The importer should refuse them until the question is settled (7.4).

**Microsoft 365 Click-to-Run.** Updates are downloaded to a Download folder, moved to an Apply folder and applied by the "Office Automatic Updates 2.0" task. Updates that cannot be applied because Office is in use wait for the next run, or "are applied as Windows starts" after a restart [VERIFIED: S23]. No manual cleanup is documented. The folders are commonly reported as `%PROGRAMFILES%\Microsoft Office\Updates\Download` and `\Apply` [ASSUMPTION: community reports; no source read]. Fettle: refuse. `MSOCache` and `Package Cache` are already refused in REFERENCE.md section 6. On the test PC, `%LOCALAPPDATA%\Package Cache` (29.3 MB) was the Burn bundle cache of Python 3.13: ten MSI packages and the bundle exe [MEASURED]. It is needed to modify, repair and uninstall Python, so it is refused too.

### 4.8 Third-party security suites

Fettle treats a security suite like any other app: caches, logs, leftovers and refusals. It does not audit the product, check its settings or compare it with Defender. That is a security tool's job, not Fettle's.

**Coverage today** [MEASURED: catalog].
- `bloat.win32.trial.mcafee` and `bloat.win32.trial.norton` run the vendor uninstaller of preinstalled trials (high, off, admin). Their notes name McAfee's MCPR and Norton Remove and Reinstall.
- `bloat.win32.hp.wolf` removes HP Wolf Security.
- `-Doctor` lists antivirus products from `root/SecurityCenter2` (Fettle.ps1, around line 6816).
- No item touches the caches, logs or leftovers of any suite.

**Why Fettle cleans nothing inside an installed suite.**
- A suite protects its own folders and services. Anti-malware services that run protected cannot be stopped by "other non-protected processes (and even admins)" [VERIFIED: S62]. Avast's self-defense is reported to block changes in its folders [COMMUNITY: C22]. A failed or partial delete there can look like tampering to the product [INFERENCE].
- Quarantine, scan results, detection history and reports are security state. The user and the product decide when they go, not a cleaner.
- Definitions and update stores are the product's working set. Deleting them forces a full download, and the PC may lack current signatures until it ends [INFERENCE].
- So every row below is GAP (report the size only) or refuse. Fettle adds no cleaning item for a suite's folders. The product's own settings (log retention, clear history, quarantine expiry) are the supported way.
- Owners: each suite runs one or more services, usually protected (see 07, 5.9). "Close first" never applies. The suite cannot be closed, and Fettle must not try.

| Suite | Path | Class | Vendor trims | Fettle | winapp2 | Evidence |
|---|---|---|---|---|---|---|
| Norton | `%PROGRAMDATA%\Norton` (`*.log`, `*.txt`), `%APPDATA%\Norton\logs`, `%PROGRAMDATA%\NortonInstaller\Logs`, `%PROGRAMDATA%\Norton\LocalDumps` | Log, crash dumps | unknown | GAP, report | Norton * | COMMUNITY: S48 |
| McAfee | `%PROGRAMDATA%\McAfee\MCLOGS`, `MSC\Logs`, `VirusScan\Logs`, `AMCore\datreputation\Logs` | Log | unknown | GAP, report | McAfee * | COMMUNITY: S48 |
| McAfee | `%PROGRAMDATA%\McAfee\Update` (recursive) | Update store | product | refuse | McAfee * (data!) | COMMUNITY: S48; INFERENCE |
| McAfee | `%PROGRAMDATA%\McAfee\MPF\data` (recursive) | Firewall component data; role not documented | - | refuse | McAfee * (data!) | COMMUNITY: S48; ASSUMPTION |
| McAfee | `%PROGRAMDATA%\McAfee\Common Framework\AgentEvents` | Events queued for a management server (business agent) | agent | refuse (agent-managed, 4.11) | McAfee * (data!) | COMMUNITY: S48; INFERENCE: folder name |
| Kaspersky | `%PROGRAMDATA%\Kaspersky Lab\*\Logs`, `*.log`, `*.dmp*` | Log, dumps | unknown | GAP, report | Kaspersky * | COMMUNITY: S48 |
| Kaspersky | `%PROGRAMDATA%\Kaspersky Lab\*\Bases` and its `Cache` folders | Definitions | product | refuse | Kaspersky * deletes `Bases\*\Cache` and `log*;strg*` in `Bases\*` (data!) | COMMUNITY: S48 |
| Kaspersky | `%PROGRAMDATA%\Kaspersky Lab\*\Report` (recursive) | Reports, detection history | product | refuse | Kaspersky * (data!) | COMMUNITY: S48 |
| Kaspersky | `%PROGRAMDATA%\Kaspersky Lab\*\Data` `*-shm`, `*-wal`, `*.bak*` | SQLite sidecars without their database | - | refuse (7.1 item 9) | Kaspersky * (data!) | COMMUNITY: S48; VERIFIED: S40 |
| Bitdefender | `%PROGRAMDATA%\Bitdefender\DTrace\*.log`, `%APPDATA%\Bitdefender\Desktop\profiles\Logs\*\*.xml`, `%SYSTEMDRIVE%\bdlog.txt` | Log | unknown | GAP, report | Bitdefender * | COMMUNITY: S48 |
| ESET | `%PROGRAMDATA%\ESET\ESET*\Logs` | Product logs, probably including the detection log the app shows | product | refuse | ESET * (data!) | COMMUNITY: S48; ASSUMPTION: which logs are stored there |
| ESET | `%PROGRAMDATA%\ESET\ESET*\Updfiles`, `Oldfiles` | Update staging and earlier modules | product | refuse | ESET * (data!) | COMMUNITY: S48; ASSUMPTION: role from names |
| ESET | `%LOCALAPPDATA%\ESET\ESET Security\Quarantine` (per user, plus the system profile's); `%PROGRAMFILES%\ESET\ESET Online Scanner\Quarantine` | Quarantine | product | refuse | ESET * deletes the Online Scanner's quarantine (data!) | COMMUNITY: C23 (forum, 2019), S48 |
| Avast | `%PROGRAMDATA%\AVAST Software\Avast\log`, `%APPDATA%\AVAST Software\Avast\log`, `%PROGRAMDATA%\AVAST Software\Persistent Data\Avast\Logs` | Log | unknown | GAP, report | Avast * | COMMUNITY: S48 |
| Avast | `%PROGRAMDATA%\AVAST Software\Avast\chest` | Quarantine (Virus Chest) | product | refuse | not covered | COMMUNITY: C22 |
| Avast | `%PROGRAMDATA%\AVAST Software\Avast\report` | Scan reports | product | refuse | Avast * (data!) | COMMUNITY: C22, S48 |
| Avast | `%PROGRAMDATA%\AVAST Software\Avast\backup` (recursive), `Log.db`; `%PROGRAMDATA%\AVAST Software\Browser` (recursive) | Role not documented; a database | - | refuse | Avast * (data!) | COMMUNITY: S48; ASSUMPTION |
| Avast | `%APPDATA%\AVAST Software\Avast\Cache` | Chromium cache of the user interface | UI | GAP (generic rule, 7.2, only while the UI process is closed) | Avast * | COMMUNITY: S48 |
| AVG | `%PROGRAMDATA%\AVG\Antivirus\log`, `%APPDATA%\AVG\Antivirus\log`, `%PROGRAMDATA%\AVG\Persistent Data\Antivirus\Logs` | Log | unknown | GAP, report | AVG AntiVirus * | COMMUNITY: S48 |
| AVG | `%PROGRAMDATA%\AVG\Antivirus\report`; `HKLM\Software\AVG\Antivirus\PUB-Detected`, `PUB-Removed` and their `WOW6432Node` twins | Reports and detection records | product | refuse | AVG AntiVirus * deletes the four keys (data!) | COMMUNITY: S48 |
| Malwarebytes | `%PROGRAMDATA%\Malwarebytes\MBAMService\logs`, `%APPDATA%\Malwarebytes\Malwarebytes*Anti-Malware\Logs` | Log | unknown | GAP, report | Malwarebytes * | COMMUNITY: S48 |
| Malwarebytes | `%PROGRAMDATA%\Malwarebytes\MBAMService\Quarantine` | Quarantine (encrypted) | product | refuse | not covered | VERIFIED: S80 (business product; the consumer path is assumed the same) |
| Malwarebytes | `%PROGRAMDATA%\Malwarebytes\MBAMService\ScanResults` | Scan results | product | refuse | Malwarebytes * (data!) | COMMUNITY: S48 |
| Malwarebytes | `%PROGRAMDATA%\Malwarebytes\MBAMService` `*-ntuser.dat`, `*-UsrClass.dat`, `*.regtrans-ms`, `*.TM.blf`, `*.LOG*` | Hive copies and their transaction logs; role not documented | - | refuse | Malwarebytes * (data!) | COMMUNITY: S48; INFERENCE: the names match hive files and their logs (S55) |
| Every suite | Its instance in `root/SecurityCenter2` (`AntiVirusProduct`, `FirewallProduct`) | Security state (registration) | the product's uninstaller | report in `-Doctor` only; never delete | - | see below |

**Defender after a suite is removed.**
- On Windows clients not onboarded to Defender for Endpoint, Defender switches to disabled mode by itself when another antivirus is primary. It can come back automatically when that product "expires, is uninstalled, or otherwise stops providing real-time protection" [VERIFIED: S63].
- Microsoft says not to disable, stop or modify Defender's and Security Center's services (`wscsvc`, `SecurityHealthService`, `WinDefend` and others) [VERIFIED: S63].
- Users report that an uninstaller can leave the product's Security Center entry behind. Windows then still lists it, and Defender does not come back [COMMUNITY: C25].
- Proposal for `-Doctor`, report only: when a registered product's `pathToSignedProductExe` or `pathToSignedReportingExe` is an absolute file path that does not exist, say "Security Center still lists <name>, but its program is gone. The vendor's removal tool can remove the entry." Skip Defender, whose value is `windowsdefender://` [MEASURED]. Fettle never deletes the WMI instance and never changes Defender's state. REFERENCE.md section 6 already refuses turning Defender off.

**What an uninstall leaves behind** (services, protected services, ELAM drivers, minifilters, WFP objects, driver packages) is in 07, sections 5.9 and 5.12, from S60, S61, S62 and S64. All of it is report only.

**Vendor removal tools** (facts only; Fettle never downloads or runs them, and an item note may name them, as the McAfee and Norton items do):

| Suite | Tool | How it runs | Notes | Evidence |
|---|---|---|---|---|
| Norton | Norton Remove and Reinstall; some pages name a Norton 360 Remover | Normal mode, then a restart; "Remove Only" under Advanced Options | Does not remove Norton Family | VERIFIED: S73 (search extract only) |
| McAfee | MCPR (Consumer Product Removal tool) | After a normal uninstall; restart | McAfee is said to recommend the Windows uninstall first | COMMUNITY: C24; no McAfee page read |
| Kaspersky | kavremover | Safe Mode if the normal run fails; restart | Removes the licence information too | VERIFIED: S73 (search extract only) |
| Bitdefender | Bitdefender Uninstall Tool | After a failed normal uninstall; Safe Mode if it fails; business products have their own tool | - | VERIFIED: S73 (search extract only) |
| ESET | ESET Uninstaller | Safe Mode; writes `~ESETUninstaller.log` next to the tool | - | VERIFIED: S73 (search extract only) |
| Avast | Avast Clear (`avastclear.exe`) | Restarts into Safe Mode | An AVG equivalent is not confirmed | VERIFIED: S73 (search extract only) |
| Malwarebytes | Malwarebytes Support Tool | Advanced > Clean removes all files and settings, then offers a reinstall | Not for business endpoints | VERIFIED: S73 (search extract only) |

**Kaspersky in the United States.** Kaspersky could provide signature and code updates to US customers only until 29 September 2024, and the US government urged users to move to other vendors [VERIFIED: S72]. Many US installs were switched to UltraAV automatically in September 2024 [COMMUNITY: C26, news]. So US PCs may carry Kaspersky folders and drivers beside UltraAV. To Fettle these are leftovers like any other (07). Fettle does not judge either product.

### 4.9 Hardware and peripheral utilities

Many of these apps arrive with a driver. A driver package can bring a Store app (a Hardware Support App) or a software component: an MSI or EXE, a Win32 service, or plain files [VERIFIED: S70]. A software component "can be uninstalled by the user independently from the parent device" [VERIFIED: S70]. But the driver package that names it stays in the driver store. So Windows Update or the next driver install can bring the app back [COMMUNITY: C27 for Nahimic; INFERENCE for the rest]. REFERENCE.md section 6 already refuses blocking such apps. 07 (5.12) covers the packages.

Profiles, macros and lighting setups are user data. Every vendor's clean-reinstall guide deletes them, and Corsair warns that a clean reinstall deletes saved iCUE profiles [VERIFIED: S76, search extract only]. So Fettle never offers a vendor's clean-reinstall list as a cleaning item.

| App | Path | Class | Close first | Fettle | winapp2 | Evidence |
|---|---|---|---|---|---|---|
| Logitech G HUB | `%PROGRAMDATA%\LGHUB\Cache` | Cache | yes: `lghub.exe`, `lghub_agent.exe`, `lghub_updater.exe` [VERIFIED: S74] | GAP | Logitech G HUB * | COMMUNITY: S48 |
| Logitech G HUB | `%APPDATA%\G HUB\*Cache`, `Crashpad` | Electron cache, crash reports | yes | GAP (generic rule, 7.2) | Logitech G HUB * | COMMUNITY: S48 |
| Logitech G HUB | `%APPDATA%\G HUB\Local State`, `Network` | Key file, cookies | - | refuse | Logitech G HUB * (data!) | INFERENCE: 2.3 |
| Logitech G HUB | `%PROGRAMDATA%\LGHUB`, `%PROGRAMDATA%\old.LGHUB`, `%APPDATA%\LGHUB` as wholes | Logitech's clean-reinstall list: program, updates and settings | - | refuse (a reset) | - | VERIFIED: S74 |
| Logitech G HUB | `%LOCALAPPDATA%\LGHUB\settings.db` | User data (settings and profiles) | - | refuse | not touched | ASSUMPTION: search summary of an older Logitech article (S74) |
| Logitech G HUB | `%PROGRAMDATA%\LogiShrd\LGHUB\analytics` | Telemetry queue | yes | GAP | Logitech G HUB * | COMMUNITY: S48; ASSUMPTION: role from the name |
| Razer Synapse | `%LOCALAPPDATA%\Razer\*\Log*`, `%PROGRAMDATA%\Razer\*\Log*`, `%PROGRAMFILES%\Razer\*\*.log` | Log | yes (Synapse and its service) | GAP | Razer * | COMMUNITY: S48 |
| Razer Synapse | `%LOCALAPPDATA%\Razer\*\*Cache`, `%PROGRAMDATA%\Razer\*\*Cache` | Cache (wide match, 7.4 item 5) | yes | GAP | Razer * | COMMUNITY: S48 |
| Razer Synapse | `%PROGRAMDATA%\Razer\*\ProductUpdates\Downloads` | Updater downloads, applied or pending | yes, and the updater | GAP | Razer * | COMMUNITY: S48 |
| Razer Synapse | `%PROGRAMDATA%\Razer\*\Accounts\*\DataSync` | Profile sync state | - | refuse | Razer * deletes `SyncDate.txt` (data!) | COMMUNITY: S48 |
| Corsair iCUE | `%LOCALAPPDATA%\Corsair\CUE\logs`, `%PROGRAMDATA%\Corsair\CUE\Service logs`, `%PROGRAMDATA%\Corsair\CorsairLLAccessService` (`*.log`) | Log | yes (iCUE and its services) | GAP | Corsair iCue * | COMMUNITY: S48 |
| Corsair iCUE | Corsair folders in `%APPDATA%`, `%LOCALAPPDATA%`, `%PROGRAMDATA%` as wholes | Profiles and settings | - | refuse | - | VERIFIED: S76 (search extract only); the uninstaller offers "Delete Settings for All Users" |
| HP Smart | Package `AD2F1837.HPPrinterControl_v10z8vjag6ke6` | Store app | yes | `bloat.oem.ad2f1837.hpprintercontrol` removes the app; its package data goes with it | HP Smart * deletes `AC` and `LocalCache` recursively and hive logs (refused by 7.4) | MEASURED: catalog, replay |
| Canon PRINT | Package `34791E63.CanonInkjetSmartConnect_6e5tt8cgb93ep` | Store app | yes | GAP | Canon PRINT * (same pattern, refused by 7.4) | MEASURED: replay |
| Canon IJ | `%PROGRAMDATA%\CanonBJ\IJPrinter\CNMWindows` `*log*.*` | Log | - | GAP | Canon * | COMMUNITY: S48 |
| Epson | `%APPDATA%\EPSON\Epson_Windows_Installer\EPSON*\*.log` | Installer log | - | GAP | Epson * | COMMUNITY: S48 |
| Epson | `%APPDATA%\com.epson.printlayout\Local Store\tmpImageFolder`, `tmpPageFolder` | Temp | yes (Print Layout) | GAP | Epson * | COMMUNITY: S48 |
| Epson | `%APPDATA%\com.epson.printlayout\Local Store\#SharedObjects`; `%APPDATA%\Epson\FAX Utility\FAXLOG` | App data; a record of faxes | - | refuse | Epson * (data!) | COMMUNITY: S48; INFERENCE |
| Print spooler | `%WINDIR%\System32\spool\PRINTERS` | Spool files | spooler | `rep.spooler` (existing) | - | MEASURED: catalog |
| Print monitors, processors, printer drivers | `HKLM\SYSTEM\CurrentControlSet\Control\Print\Monitors`, `...\Environments\Windows x64\Print Processors`, printer driver packages | Installed component, loaded by the spooler | - | refuse; report only (07, 5.12) | - | VERIFIED: S71 |
| Realtek audio | `%PROGRAMDATA%\Realtek\*.log`, `%PROGRAMFILES%\Realtek*` (`*.*log`, `*.txt`), `%SYSTEMDRIVE%\RHDSetup.log` | Log, installer log | - | GAP | Realtek * | COMMUNITY: S48 |
| Realtek audio | `%PROGRAMFILES%\Temp` (recursive) | A shared folder that other installers use | - | refuse | Realtek * (data!) | COMMUNITY: S48; INFERENCE |
| Waves MaxxAudio | `%APPDATA%\Waves Audio\Caches`, `%LOCALAPPDATA%\Waves Audio\logs`, `%APPDATA%\Waves Audio\Waves Central\logs`, `...\Waves Central\Cache\QtWebEngine\Default\Cache` | Cache, Log | yes | GAP | Waves Audio * | COMMUNITY: S48 |
| Nahimic | `%LOCALAPPDATA%\NhNotifSys\shared\notif_history` | Notification history | - | GAP (no value) | Nahimic Companion * | COMMUNITY: S48 |
| Dolby Access, OMEN Gaming Hub | Packages `DolbyLaboratories.DolbyAccess_rz1tebttyb220`, `AD2F1837.OMENCommandCenter_v10z8vjag6ke6` | Store apps; OMEN holds WebView2 roots | yes | OMEN: `bloat.oem.ad2f1837.omencommandcenter`; its WebView2 caches fall under the generic rule (7.2). Dolby: GAP | Dolby Access *, HP OMEN Gaming Hub * | MEASURED: catalog, replay |

Printer drivers: `DeletePrinterDriverPackage` fails while a package is in use, and it cannot remove packages that shipped with Windows [VERIFIED: S71]. The supported routes are Print Management and `Remove-PrinterDriver -RemoveFromDriverStore` [VERIFIED: S81, search extract only]. Fettle offers neither; 07 (5.12) reports.

On the test PC there is no vendor printer or peripheral software. It has 6 print monitors (`Appmon`, `Local Port`, `Standard TCP/IP Port`, `USB Monitor`, `Virtual Port Monitor`, `WSD Port`), one print processor (`winprint`), 7 printer drivers, all from Microsoft, and 0 `SoftwareComponent` devices [MEASURED: `Get-ChildItem` on the Print keys, `Get-PrinterDriver`, `Get-PnpDevice -Class SoftwareComponent`].

### 4.10 Remote-support tools

TeamViewer and AnyDesk are treated like any app: caches and logs. Their connection records are refused. They are often the only record of who connected to the PC, and the user may need them later [INFERENCE]. Fettle does not audit these tools or judge whether they belong on the PC.

| App | Path | Class | Close first | Vendor trims | Fettle | winapp2 | Evidence |
|---|---|---|---|---|---|---|---|
| TeamViewer | Log file in the TeamViewer program folder (`%PROGRAMFILES%\TeamViewer`, or `%PROGRAMFILES(X86)%` for 32-bit installs), `TeamViewer*_Logfile.log` and its `_old` copy | Log; also the history of sessions [COMMUNITY: C28] | yes (the TeamViewer service) | yes: 1 MB by default, then renamed to `logfile_old`, and the previous old file is erased [VERIFIED: S77] | GAP; not proposed: it is bounded and records sessions | TeamViewer * | VERIFIED: S77; COMMUNITY: C28 for the folder |
| TeamViewer | `Connections_incoming.txt` in the program folder | Record of incoming connections | - | unknown | refuse | TeamViewer * (data!) | VERIFIED: S77 |
| TeamViewer | `%APPDATA%\TeamViewer\Connections.txt` | Record of outgoing connections | - | unknown | refuse | not matched (the rule names `*.log` and `*.mdmp`) | COMMUNITY: C28 |
| TeamViewer | `%APPDATA%\TeamViewer` `*.log`, `*.mdmp` | Log (a copy of the connection history), crash dumps | yes | unknown | GAP; not proposed, because the log also records sessions | TeamViewer * | COMMUNITY: S48, C28 |
| TeamViewer | `%LOCALAPPDATA%\TeamViewer\*Cache` | Cache (wide match) | yes | unknown | GAP | TeamViewer * | COMMUNITY: S48 |
| TeamViewer | `%LOCALAPPDATA%\TeamViewer\Database\tvchatfilecache.db` | A database, alone | - | - | refuse (7.1 item 9) | TeamViewer * (data!) | COMMUNITY: S48 |
| TeamViewer | `HKCU\Software\TeamViewer\Version*` value `Last_Machine_Connections` | Recent partners | - | - | refuse | TeamViewer * RegKeys (data!) | COMMUNITY: S48 |
| TeamViewer | `%WINDIR%\System32\TeamViewer*_Hooks.log` | Log in a system folder | - | - | refuse (the importer already does: `system-path`) | TeamViewer * | MEASURED: replay |
| AnyDesk | `%APPDATA%\AnyDesk\ad.trace` | Log (user interface) | yes | not stated | GAP; not proposed, because traces also record sessions | AnyDesk * | VERIFIED: S78; COMMUNITY: C28 (forensic use) |
| AnyDesk | `%PROGRAMDATA%\AnyDesk\ad_svc.trace` (installed clients only) | Log (service) | yes (the AnyDesk service) | not stated | GAP; not proposed, same reason | not covered | VERIFIED: S78; COMMUNITY: C28 |
| AnyDesk | `connection_trace.txt` in the configuration folder | Record of connection requests: time, accepted or rejected, and who asked [VERIFIED: S78] | - | - | refuse | AnyDesk * (data!) | VERIFIED: S78 |
| AnyDesk | `service.conf` in `%APPDATA%\AnyDesk` (not installed) or `%PROGRAMDATA%\AnyDesk` (installed) | The device's AnyDesk ID and aliases; lost for good if deleted | - | - | refuse | not touched | VERIFIED: S79 |
| AnyDesk | The rest of the configuration folder | Settings; AnyDesk says to back up the whole folder | - | - | refuse | not touched | VERIFIED: S79 |

Custom AnyDesk builds use `ad_<prefix>` folders in the same places [VERIFIED: S78, S79]. A rule for AnyDesk must match both names.

### 4.11 Management agents

**Intune Management Extension (IME).** It installs itself when the organization assigns PowerShell scripts, Win32 apps, remediations and some other features. Its service is `IntuneManagementExtension`. It is removed when scripts are no longer assigned, when the device is no longer managed, or after more than 24 hours in an irrecoverable state [VERIFIED: S66].

**Configuration Manager client.** Its cache holds content for apps, programs and software updates. "Cached content isn't automatically deleted and is only removed if new content requires its disk space." Content marked "persist" is not deleted automatically at all. Microsoft says: "Don't manually delete files from the client cache folder using Windows Explorer or the command line." The client "tracks the content apart from the file system". The supported way is **Delete Files** on the Cache tab of the Configuration Manager control panel [VERIFIED: S68]. The client is uninstalled with `%WINDIR%\ccmsetup\CCMSetup.exe /uninstall` [VERIFIED: S69]. Microsoft is reported not to support CCMClean for current clients [COMMUNITY: C29].

| Agent | Path | Class | Vendor trims | Owner | Fettle | winapp2 | Evidence |
|---|---|---|---|---|---|---|---|
| IME | `%PROGRAMDATA%\Microsoft\IntuneManagementExtension\Logs` | Log (agent-managed). The main log rolls over into `_IntuneManagementExtension.log` | yes (rollover) | `IntuneManagementExtension` service | refuse. The organization collects these logs from Intune | not covered | VERIFIED: S66, S67 |
| IME | `%PROGRAMFILES(X86)%\Microsoft Intune Management Extension\Content` (x64); `%PROGRAMFILES%\...` on x86 | Agent-managed (Win32 app content) | unknown | IME | refuse | not covered | VERIFIED: S67 (Microsoft asks antimalware to exclude it) |
| IME | `%WINDIR%\IMECache` | Agent-managed (Win32 app installers during install) | probably, after each install | IME | refuse | not covered | VERIFIED: S67 for the path; ASSUMPTION: cleanup reported by the community, not read |
| IME | `HKLM\SOFTWARE\Microsoft\IntuneManagementExtension` | Agent state | - | IME | refuse | - | ASSUMPTION: community scripts |
| ConfigMgr | `%WINDIR%\ccmcache` (default; the size is 5,120 MB by default) | Agent-managed cache | yes, only when new content needs the space | `CcmExec` (SMS Agent Host) | refuse; report the size and point to Delete Files | not covered | VERIFIED: S68 |
| ConfigMgr | `%WINDIR%\CCM`, including `CCM\Logs` | Installed client and its logs | unknown | `CcmExec` | refuse | not covered | ASSUMPTION: standard layout, not read on Learn here |
| ConfigMgr | `%WINDIR%\ccmsetup`, including `Logs\CCMSetup.log` | Client installer; needed to uninstall the client | - | - | refuse | not covered | VERIFIED: S69 |
| ConfigMgr | WMI namespace `root\ccm` | Agent state | - | `CcmExec` | never touched | - | VERIFIED: S69 (client actions use it) |
| Other vendors' agents | For example McAfee's `Common Framework\AgentEvents` (4.8) | Agent-managed | agent | agent | refuse | McAfee * (data!) | COMMUNITY: S48 |

Rule: Fettle never deletes, moves or quarantines an agent folder, not even when the agent seems to be gone. On this test PC none of these agents exists [MEASURED: no `CcmExec` or `IntuneManagementExtension` service, no `root\ccm` namespace, no `%WINDIR%\CCM`, `ccmcache`, `ccmsetup` or `IMECache`, no `HKLM\SOFTWARE\Microsoft\CCM`].

### 4.12 Detecting MDM and Configuration Manager, and what it changes

REFERENCE.md section 10 already detects domain join, Entra join and Intune enrollment, and it shows a banner for policy items. It does not recognize other MDM products or Configuration Manager. Proposed signals, all read-only:

| Signal | How to read it | What it means | Evidence | Test PC |
|---|---|---|---|---|
| Domain join | `Win32_ComputerSystem.PartOfDomain` | Group Policy can install and remove software | REFERENCE.md section 10 | False [MEASURED] |
| Entra join | Subkeys of `CloudDomainJoin\JoinInfo`; `dsregcmd /status` | Usually comes with MDM | REFERENCE.md section 10 | none; all join states NO [MEASURED] |
| MDM registration, any product | `IsDeviceRegisteredWithManagement` in `MDMRegistration.dll` (Windows 8.1 and later): a flag and the UPN | Some MDM service manages the device. This covers products other than Intune | VERIFIED: S65 (search extract only) | not registered, no UPN [MEASURED: P/Invoke call] |
| Intune | An `Enrollments` entry whose `ProviderID` is `MS DM Server` | Intune | REFERENCE.md section 10 (community scripts) | none [MEASURED] |
| Intune agent | Service `IntuneManagementExtension`; `%PROGRAMDATA%\Microsoft\IntuneManagementExtension` | Win32 apps and scripts arrive by policy | VERIFIED: S66 | absent [MEASURED] |
| Configuration Manager | Service `CcmExec`; WMI namespace `root\ccm`; `HKLM\SOFTWARE\Microsoft\CCM`; `%WINDIR%\CCM` | Apps, updates and baselines arrive by policy | VERIFIED: S69 for `root\ccm`; ASSUMPTION for the rest | all absent [MEASURED] |

Traps:
- `HKLM\SOFTWARE\Microsoft\Enrollments` is not empty on an unmanaged PC. The test PC had about 34 GUID subkeys. Most had `EnrollmentType` 1 and no `ProviderID`. Some named built-in providers such as "Deploy Authority", "Cloud Authority" and "Local Authority". None named `MS DM Server`, and `OMADM\Accounts` was empty [MEASURED]. So the existence of a subkey proves nothing. Use the API for "any MDM", and `ProviderID` only to name Intune.
- The API needs Windows 8.1 or later [VERIFIED: S65]. Windows 7 has no built-in MDM client [INFERENCE: MDM enrollment arrived with Windows 8.1], so there the MDM signal is "not applicable", not "unknown", and the other signals decide.
- Any read that fails gives "unknown". On a PC where management is unknown, the leftover verdicts behave as on a managed PC [INFERENCE: fail closed].

What a managed PC changes:
- **Cache items:** nothing, except that agent folders are refused anyway (4.11).
- **Policy items:** as REFERENCE.md section 10 says today. The banner adds Configuration Manager and other MDM products.
- **Uninstall items** (`bloat.*`): the organization can install the app again. Each such item on a managed PC warns that the next policy sync may bring it back [INFERENCE].
- **Leftover and orphan verdicts** (07): apps arrive and leave by policy, so a missing owner may come back at the next deployment, and the organization may expect its logs. Data folders become report only, program folders stay at most Likely, and agent folders are never candidates. 07 adds this as guard 18 (6.4).

## 5. Measured on the test PC

All rows: [MEASURED: test PC, Windows 11 build 26300, read-only `Get-ChildItem -Force` size probe skipping reparse points, `Get-AppxPackage`, `reg query`, `Get-CimInstance Win32_Process`]. The revision re-ran the disputed probes; small drift comes from apps that were running. The rows for 4.8 to 4.12 also used `Get-CimInstance -Namespace root/SecurityCenter2`, `WscGetSecurityProviderHealth`, `fltmc filters`, `netsh wfp show state` (its XML written to the scratch folder), `dsregcmd /status` and `IsDeviceRegisteredWithManagement` through P/Invoke, all read-only.

| Chromium-family root | Kind | Total MB | Cache-type MB | lockfile held | Notes |
|---|---|---|---|---|---|
| `%APPDATA%\Claude` | Electron (MSIX, real AppData) | 485.5 (485.0 later) | 178.3 (178.4 later) | yes | Cache 139.8; Shared Dictionary 34.0; `claude-code` 293.4 (not a cache); `local-agent-mode-sessions` 9; IndexedDB 2.8; Local Storage 0.5 |
| `%LOCALAPPDATA%\Microsoft\Edge\User Data` | Browser | 527.5 | 243.8 | no (stale file, Edge not running) | `component_crx_cache` 175.9; `Default` 97.3 with `Cache` 48.2; Shared Dictionary 10.9; installed components `ProvenanceData` 168.6, `Edge Entity Extraction` 19.5, `Edge Wallet` 14.1, `Subresource Filter` 13.4; `BrowserMetrics` 8.0 plus a 4.0 MB spare file |
| `%LOCALAPPDATA%\Microsoft\Copilot\User Data` | Browser-based app | 64.4 | 29.4 | yes | `Default\Cache` 17.3; `component_crx_cache` 6.4; only crashpad names the root |
| `...\Packages\MicrosoftWindows.Client.WebExperience_cw5n1h2txyewy\LocalState\EBWebView` | WebView2 (shell) | 63.5 | 34.2 | no file | Code Cache 14.0; Cache 12.6 |
| `...\Packages\MicrosoftWindows.Client.CBS_cw5n1h2txyewy\LocalState\EBWebView` | WebView2 (shell, in use) | 67.5 | 32.8 | yes | `component_crx_cache` 21.9 |
| `...\Packages\Microsoft.MicrosoftOfficeHub_8wekyb3d8bbwe\LocalState\EBWebView` | WebView2 | 4.5 | 3.5 | no file | - |

Other measurements:

| Item | Value |
|---|---|
| Claude logs | `%LOCALAPPDATA%\Claude\logs` 6.4 MB (outside MSIX redirection); `%APPDATA%\Claude\logs` empty |
| Claude package folder | `%LOCALAPPDATA%\Packages\Claude_pzs8sxrjxfjjc` 0.3 MB |
| Processes named `claude` | The desktop app's processes plus two Claude Code CLI processes whose image is `%APPDATA%\Claude\claude-code\<version>\<hash>\claude.exe` |
| `GPUPersistentCache` | Edge and Claude: `DawnGraphiteCache\<hash>\cache.db`, `cache.db-wal`, `cache.journal`, all 0 bytes |
| Program-folder hard links | Edge, EdgeCore, EdgeWebView and Copilot: 6,541 names, 9,351 MB by name, 2,606 MB unique by file ID, 6,168 names with more than one link. All of `%PROGRAMFILES(X86)%\Microsoft`: 6,754 names, 9,564 MB by name, 2,818 MB unique |
| Edge family folders by name | Edge 2,333.8 MB; EdgeCore 2,923.2 MB; EdgeWebView 1,151.3 MB; Copilot 2,942.8 MB; EdgeUpdate 201.7 MB |
| Package hive logs | `Packages\*\Settings`: 122 files `settings.dat.LOG1/LOG2`; `Packages\*\SystemAppData\Helium`: 36 files `User.dat` and `UserClasses.dat` `.LOG1/.LOG2` |
| Package token caches | `AC\TokenBroker` in StartMenuExperienceHost, ContentDeliveryManager and Client.CBS |
| Office add-in host | `Microsoft.Win32WebViewHost_cw5n1h2txyewy\AC`: `INetCache`, `INetCookies`, `INetHistory`, `Temp`; no `#!123`. `Wef` empty |
| Other per-user folders | `%LOCALAPPDATA%\Temp` 4,423 MB; `%LOCALAPPDATA%\Programs` 1,213 MB (VS Code 1,058.6, Python 154.4); `%LOCALAPPDATA%\Package Cache` 29.3 MB (Python's bundle cache, refuse); `D3DSCache` 0.7 MB |
| Installed (Uninstall keys) | HKLM: Git, Python parts, Node.js, GitHub CLI, WSL. WOW6432Node: Edge 159.0.4402.55, EdgeWebView 158.0.4370.61, Copilot. HKCU: OneDrive setup, VS Code (User), Python bundle |
| Installed (AppX only) | Claude (Developer-signed MSIX), MSTeams, Outlook for Windows, Microsoft 365 hub, PowerShell 7.7.1.0 (Store) |
| Not present | Discord, Slack, Zoom, WhatsApp, Signal, Telegram, Webex, Spotify, Dropbox, Google Drive, Java, Google Updater, `*-updater` folders, Squirrel `app-*` folders, 7-Zip or WinRAR temp folders, classic Teams folders, the new Outlook's `olk` folder |
| Not present (4.8 to 4.11) | No folders, Uninstall entries or AppX packages of Norton, McAfee, Kaspersky, Bitdefender, ESET, Avast, AVG, Malwarebytes, Logitech, Razer, Corsair, HP, Epson, Canon, Realtek, Dolby, Waves, Nahimic, TeamViewer or AnyDesk in %PROGRAMDATA%, both Program Files trees, %APPDATA% or %LOCALAPPDATA%. No Intune or Configuration Manager agent |
| Security Center | `root/SecurityCenter2`: one `AntiVirusProduct` ("Windows Defender", `pathToSignedProductExe` = `windowsdefender://`), no `FirewallProduct`. `WscGetSecurityProviderHealth` reports good for every provider |
| Kernel components of security software | 2 ELAM drivers (`WdBoot`, `wespelam`), 24 registered minifilters (14 loaded), 13 WFP providers (1 persistent). All are Microsoft's. Details in 07, 5.9 |
| Management signals | Not domain joined, not Entra joined, not MDM registered; 34 `Enrollments` subkeys anyway (4.12) |

## 6. winapp2.ini: licence, coverage and risky rules

- Licence: CC BY-SA 4.0. The file header says so, and `License.md` reads "Attribution-ShareAlike 4.0 International" [VERIFIED: S47].
- Version 261121 has 4,068 entries [MEASURED: read in memory, never saved]. Only 5 entries have `Warning=`, and none has `Default=` [MEASURED].
- Fettle does not ship the file. Users point `-Winapp2` at their own copy. That keeps the share-alike terms with the user [INFERENCE].
- The guardrails replay used `dev\fettle_ref.check_root` with origin `winapp2`. It accepted every root in the entries below. It refused only `%WINDIR%\System32\LogFiles\CloudFiles` (OneDrive, system path) and `%UserProfile%\Documents` recursive (Office, protected root) [MEASURED].

**Coverage.** winapp2 reaches:

- Communication: Discord, Slack, Zoom, classic Teams, old Electron WhatsApp, Signal, Telegram, Webex.
- Productivity: Office, Acrobat (including ARM), Notion, Obsidian, Evernote (old paths only).
- Media: Spotify, VLC, Apple apps, Netflix.
- Cloud sync: OneDrive, Dropbox, Google Drive.
- Creative: Adobe CC apps, Blender (privacy only), DaVinci Resolve (logs only).
- Utilities: 7-Zip (registry only), WinRAR, Java.
- Updaters: Google Updater, SquirrelTemp, many `-updater` folders.
- Claude and VS Code. Its Claude rules target the package `LocalCache` and miss the real caches and logs on this PC [MEASURED].
- Security suites: Norton, McAfee, Kaspersky, Bitdefender, ESET, Avast, AVG, Malwarebytes (and Avira, Norton Utilities, McAfee Safe Connect).
- Hardware utilities: Logitech G HUB and other Logitech apps, Razer, Corsair iCUE, HP Smart, HP OMEN Gaming Hub, Canon, Canon PRINT, Epson, Realtek, Waves, Nahimic, Dolby Access.
- Remote-support tools: TeamViewer, AnyDesk.

It does **not** reach:

- new Teams (`MSTeams_8wekyb3d8bbwe`), or the WhatsApp Store package;
- the Office add-in cache (`Wef`), EdgeUpdate or Click-to-Run;
- the Office add-in host's cache: [Universal Windows Platform *] names `Microsoft.Win32WebViewHost_8wekyb3d8bbwe`, but the real package is `Microsoft.Win32WebViewHost_cw5n1h2txyewy`, so the rule misses [MEASURED];
- the Adobe Media Cache;
- `GPUPersistentCache` or `component_crx_cache`;
- Java's `LocalLow\...\Deployment\cache` [MEASURED: substring search];
- the AnyDesk service trace in `%PROGRAMDATA%\AnyDesk`, or any Intune or Configuration Manager folder [MEASURED: replay of the entries named in 4.8 to 4.10].

**Rules that delete data and that Fettle's importer accepts today** [MEASURED: replay and in-memory counts]:

| winapp2 entry | Root | Why it is data |
|---|---|---|
| Microsoft Office * | `%LocalAppData%\Microsoft\Office\16.0\OfficeFileCache` (recursive) | Pending uploads [VERIFIED: S20] |
| Microsoft Office * | `%LocalAppData%\Microsoft\OneNote\*\cache`, `*.onecache`, `OneNoteOfflineCache_Files` | Unsynced notes [COMMUNITY: C8] |
| Microsoft Office * (FileKey7) | `%AppData%\Microsoft\Templates`, `*.dot*;*.pot*;*.xlt*` | `Normal.dotm` and the user's templates [VERIFIED: S54] |
| Microsoft Office * (FileKey2) | `%AppData%\Microsoft\Document Building Blocks` (recursive) | Custom Quick Parts [INFERENCE] |
| Microsoft Office Unsaved Files * | `%AppData%\Microsoft\Word`, `Excel`, `PowerPoint`, `%LocalAppData%\Microsoft\Office\UnsavedFiles` (all recursive) | AutoRecover and unsaved documents [INFERENCE] |
| Google Drive * | `%LocalAppData%\Google\drivefs\*\Content_Cache` (recursive) | Files waiting to upload [VERIFIED: S28] |
| Spotify - Downloaded Songs *; Spotify * | `%LocalAppData%\Spotify\Storage` and the Store equivalent; Spotify * through the exclusion gap (4.3) | Offline downloads |
| Zoom *, Dropbox * | `*-journal`, `*.db-wal`, `*.sqlite3-*` without their databases | SQLite recovery data [VERIFIED: S40] |
| Dropbox * | `%AppData%\Dropbox\Filecache.db`, `SigStore.db` | Sync metadata |
| Adobe Acrobat *, Adobe Acrobat Reader * | `%LocalAppData%\Adobe\ARM`, `%ProgramData%\Adobe\ARM` (recursive) | Updater state; safety unknown (4.7) |
| 186 entries (210 lines) | `%LocalAppData%\Packages\<pkg>\AC` with `*` and `RECURSE` | Also deletes `AC\TokenBroker` (sign-in token cache) of shell packages, `AC\INetCookies`, and the Store's `AC\BackgroundTransferApi` [MEASURED: TokenBroker in three shell packages; BackgroundTransferApi per the review] |
| 186 entries (209 lines) and 184 entries (205 lines) | `Packages\<pkg>\Settings` and `Packages\<pkg>\SystemAppData\Helium`, `*.log*` | Registry hive transaction logs (`settings.dat.LOG1/LOG2`, `User.dat.LOG1/LOG2`, `UserClasses.dat.LOG1/LOG2`) [VERIFIED: S55; MEASURED: 158 such files] |
| 70 entries (74 lines) | LevelDB control files (`*.ldb;CURRENT;LOCK;MANIFEST-*`) | For single-profile roots such as `Opera Stable\*`, these hit `Session Storage`, `Extension State` and `shared_proto_db` [MEASURED: same layout in `%APPDATA%\Claude`] |
| 50 / 59 / 56 entries | Chromium `IndexedDB` / `Local Storage` / `Session Storage` | Web-app data, sign-in. Substring counts, so a few may not be Chromium |
| 112 entries | `blob_storage` | Grey zone (2.4) |
| Microsoft Teams * | Most of `%AppData%\Microsoft\Teams`, including cookies | A full reset, not a cache clean |
| ESET * (FileKey6) | `%ProgramFiles%\ESET\ESET Online Scanner\Quarantine` | Quarantine (security state, 4.8) |
| Malwarebytes * (FileKey10) | `%ProgramData%\Malwarebytes\MBAMService\ScanResults` | Scan results (security state) |
| Malwarebytes * (FileKey7) | `%ProgramData%\Malwarebytes\MBAMService`, `*-ntuser.dat;*-UsrClass.dat;*.regtrans-ms;*.TM.blf;*.LOG*` | Hive copies and their transaction logs. `*.regtrans-ms` and `*.blf` are not yet in the 7.4 deny patterns |
| Kaspersky * (FileKey3 to 5, 10) | `Kaspersky Lab\*\Bases\*` (`log*;strg*`), `Bases\*\Cache`, `Bases\Cache`, `Kaspersky Lab\*\Report` (recursive) | Definitions; reports and detection history |
| Kaspersky * (FileKey6) | `Kaspersky Lab\*\Data`, `*.*-shm;*.*-wal;*.bak*` | SQLite sidecars without their database [VERIFIED: S40] |
| Avast * (FileKey8, 9, 11, 12) | `Avast\Log.db`, `Avast\backup` (recursive), `Avast\report`, `AVAST Software\Browser` (recursive) | A database, scan reports, folders whose role is not documented |
| AVG AntiVirus * (RegKey1 to 4) | `HKLM\Software\AVG\Antivirus\PUB-Detected`, `PUB-Removed`, and the `WOW6432Node` twins | Detection records. `check_regkey` accepts these HKLM keys |
| McAfee * (FileKey2, 9, 14) | `Common Framework\AgentEvents`, `MPF\data`, `Update` (all `*`, the last two recursive) | Events queued for a management agent; firewall data; the update store |
| TeamViewer * (FileKey3, 4; RegKey1 to 6) | `Connections_incoming.txt`, `Database\tvchatfilecache.db`; `Last_Machine_Connections` values | Connection records, a database, recent partners |
| AnyDesk * | `%AppData%\AnyDesk`, `connection_trace.txt` | Connection records |
| Logitech G HUB * (FileKey1, 4) | `%AppData%\G HUB\Local State`; `%AppData%\G HUB\Network` (removes the folder) | The key file and cookies (2.3) |
| Razer * (FileKey6) | `%ProgramData%\Razer\*\Accounts\*\DataSync`, `SyncDate.txt` | Profile sync state |
| Realtek * (FileKey3) | `%ProgramFiles%\Temp` (removes the folder) | A shared folder other installers use |
| Epson * (FileKey1, 5) | `com.epson.printlayout\Local Store\#SharedObjects`; `Epson\FAX Utility\FAXLOG` | App data; a record of faxes |

The replay of these entries refused only TeamViewer's `%WinDir%\System32` root (`system-path`). It accepted roots in the SYSTEM profile, `%WinDir%\System32\config\systemprofile\AppData\...` (AVG, Logitech) [MEASURED: replay]. Those are logs, but `System32\config` also holds the machine hives. The importer should treat `config\systemprofile` as a profile root of its own and refuse anything else under `config`.

Roots such as `User Data\*`, `Opera*\*` and `%AppData%\Discord*\*Cache` reveal folders like `Session Storage` or `Local Storage` only after wildcard expansion. A deny list that reads the rule text misses them. It must run on each expanded path (7.4).

## 7. Recommendations for Fettle

### 7.1 Engine features

1. **Exact-name Chromium cache handler for apps.** Extend `Invoke-FettleHandler_Chromium`, or add a `ChromiumApp` handler.
   - Arguments: `root`, `layout` (`electron`, `webview2`, `browser` or `auto`), `parts`, and `partitions` (also walk `Partitions\*`).
   - Before deleting, it runs the R1 to R5 checks (2.5). Every delete still goes through `Invoke-FettleFiles` and SafeFs.
2. **Owner-running check with three tests.** A root is skipped unless all of these say idle (2.6):
   - the lockfile probe: `CreateFile` with `GENERIC_READ` and `FILE_SHARE_READ | FILE_SHARE_WRITE` (never share delete), closed at once; a sharing violation means in use;
   - no process has `--user-data-dir=<root>`, compared case-insensitively after normalising the path;
   - no process image path is under the app's install folder (from the Uninstall key, the AppX `InstallLocation`, or the known exe path).

   Any error counts as in use. Report "skipped: in use by <exe>", or "skipped: lockfile held" when no process could be named.
3. **New cache names.**
   - Add `GPUPersistentCache` to the root folders of `ChromiumParts.cache`, as a whole-folder delete behind its R5 signature. Risk safe; same default as today.
   - Add `Shared Dictionary` (the whole folder) to the profile folders of `cache`, behind its R5 signature. Chromium clears it with the cache [VERIFIED: S9, design thread].
   - Add a new part `components` with `component_crx_cache` and `extensions_crx_cache`. Risk low, off by default. Its description must say that the space returns at the next component update, which then downloads in full.
   - Never add installed-component folders (`ProvenanceData` and the like) or `BrowserMetrics` to any part.
4. **Size by file ID.** Count sizes by file ID, so hard links are counted once (2.9). Report "frees about N MB" only for the last link of a file.
5. **Squirrel handler** (`SquirrelLeftovers`). For each `%LOCALAPPDATA%\*\Update.exe`:
   - Never run `Update.exe` or any exe in the app folder, including the `--squirrel-obsolete` hooks.
   - Keep the two highest `app-*` versions and any folder that a running process was started from.
   - Tier A (low): delete `app-*` folders that carry a `.dead` marker. Squirrel already ran their hooks and tried to delete them [INFERENCE: S13].
   - Tier B (moderate): delete `app-*` folders older than the two kept versions. Their `--squirrel-obsolete` hooks may not have run, so app shortcuts or registrations may remain [INFERENCE].
   - Delete `packages\*.nupkg` that `RELEASES` does not list. Expect few, because Squirrel rewrites `RELEASES` and deletes the others when it applies an update [VERIFIED: S13]. Never delete a listed package.
   - Delete `%LOCALAPPDATA%\SquirrelTemp` contents older than 7 days when no `Setup.exe` or `Update.exe` is running.
6. **electron-updater handler.** For `%LOCALAPPDATA%\*-updater\pending`:
   - Keep `pending` when any of these holds:
     - any process of the app is running (item 2);
     - `update-info.json` has `installOnNextLaunch` set to true;
     - the pending version is unknown;
     - the installed version cannot be read.
   - The pending version is known only when `update-info.json` has a `version` field (NSIS web installers) [VERIFIED: S15]. Optionally, it can be parsed from `fileName` when that contains a strict `major.minor.patch` version [ASSUMPTION: electron-builder's default NSIS artifact name includes the version]. Anything less certain counts as unknown.
   - Delete only when the installed version (Uninstall key `DisplayVersion` or the exe's file version) is equal to or newer than the pending version.
   - "No install found" is not a reason to delete. Such folders go to the abandoned-leftovers tier (7.5).
7. **Hide, do not guess.** Show each app item only when its `detect` finds the app or its data (REFERENCE.md section 10). Never show an app item because a folder name merely looks familiar.
8. **Owner matching and close policy.** Today `closeApps` finds processes by name with `Get-Process -Name`, calls `CloseMainWindow`, waits 2 seconds and then kills what is left (Fettle.ps1 lines 4171 and 5888 to 5896). That is wrong for these apps:
   - Office apps can lose unsaved documents when killed after 2 seconds.
   - Chat apps that sit in the tray (Discord, Slack, Signal, Teams) ignore `CloseMainWindow`, so they are always killed [INFERENCE].
   - The name `claude` also matches the Claude Code CLI, whose image is `claude.exe` under `%APPDATA%\Claude\claude-code` [MEASURED]. An item with `closeApps: claude` would kill CLI sessions, or be skipped while only the CLI runs.

   So add an `owner` field (install folders and user-data roots) matched by image path and `--user-data-dir`, not by name. Add a `closePolicy` with `skip` (the default for app items: report and skip while the owner runs) and `close` (allowed only for apps with no unsaved work). Office and messaging apps are always `skip`. Review the existing `app.teams.new` (`ms-teams`) and `app.teams.classic` (`Teams`) items against this rule.
9. **SQLite whole-store rule.** A SQLite sidecar (`-journal`, `-wal`, `-shm`) is never deleted on its own. A delete that removes a database together with all its sidecars, while the owner is closed, is allowed. Fettle already does this: the `cookies`, `history` and `passwords` parts delete `Cookies` with `Cookies-journal`, and so on (Fettle.ps1 lines 7818 to 7822). The new whole-folder deletes of `Shared Dictionary` and `GPUPersistentCache` follow the same rule.
10. **Recovery files in `%TEMP%`.** Add an exclusion list to `sys.temp.user` for known recovery files, starting with Blender's `quit.blend` and `*_autosave.blend` [VERIFIED: S57]. Its age option alone does not protect an old recovery file.

### 7.2 New catalog items

All proposed items are off by default. A cache item keeps its risk when the owner is closed. Every item below skips while its owner runs (7.1 items 2 and 8); none uses name-based `closeApps`.

| Proposed id | Category | What it deletes | Risk | Default | Owner (skip while running) | Detect |
|---|---|---|---|---|---|---|
| `browser.<b>.components` (6 browsers) | Browsers | `component_crx_cache`, `extensions_crx_cache`. Space returns at the next component update | low | off | browser exe (existing browser handling) | User Data |
| `app.chromium.caches` | Applications | Cache list (2.2) in every root found by 2.5, minus browsers, shell packages and roots that dedicated items handle | low | off | per root, by the three tests | signature |
| `app.discord.cache` | Applications | Cache list in `%APPDATA%\discord`, `discordptb`, `discordcanary` | low | off | images under `%LOCALAPPDATA%\Discord*` | folder or HKCU Uninstall |
| `app.slack.cache` | Applications | Cache list in `%APPDATA%\Slack` | low | off | Slack's install folder | folder |
| `app.signal.cache` | Applications | Cache list only; never `sql`, `attachments.noindex`, `config.json`, `Local State` | low | off | Signal's install folder | folder |
| `app.notion.cache` | Applications | Cache list in the root and in `Partitions\*` | low | off | Notion's install folder | folder |
| `app.obsidian.cache` | Applications | Cache list | low | off | Obsidian's install folder | folder |
| `app.claude.cache` | Applications | Cache list in `%APPDATA%\Claude` (or `%LOCALAPPDATA%\Claude-Data`) and in the package `LocalCache\Roaming\Claude` | low | off | the package's `InstallLocation` and `--user-data-dir`; never the name `claude`, which also matches the CLI | folder or AppX |
| `app.vscode.cache` | Applications | Cache list and `logs` in `%APPDATA%\Code` | low | off | VS Code's install folder | folder |
| `app.zoom.cache` | Applications | CEF cache list under `data\WebviewCache`, plus `ConfAvatar` and `WaitingRoom` | low | off | `%APPDATA%\Zoom\bin` | folder |
| `app.telegram.cache` | Applications | `tdata\user_data\cache`, `tdata\user_data\media_cache` | low | off | Telegram's install folder | folder |
| `app.webex.meetingscache` | Applications | `%LOCALAPPDATA%\WebEx\wbxcache` | low | off | Webex install folders | folder |
| `app.office.addinreset` | Applications | **Reset**: removes all sideloaded Office add-ins. All of `Wef\*`; `Win32WebViewHost ... \AC\#!123\INetCache\*` if it exists; `Outlook\HubAppFileCache\*`. Whole folders only, as Microsoft says. Named and described as a reset | moderate | off, never default | Office images (skip; never close) | folder |
| `app.dropbox.cache` | Applications | Contents of `.dropbox.cache` in the folder named by `info.json` | low | off | Dropbox's install folder (fully quit) | `info.json` |
| `app.adobe.mediacache` | Applications | `Media Cache Files` and `Media Cache` at the default location | low | off | Adobe video apps | folder |
| `app.java.cache` | Applications | `LocalLow\Sun\Java\Deployment\cache` and `tmp` only | low | off | `javaw`, `jp2launcher` images | folder |
| `log.apps` | Logs | `logs` and `Crashpad\reports` of the apps above; OneDrive `logs` and `setup\logs`; new Outlook `olk\logs` and `olk\cache` | low | off | per app | per app |
| `app.update.squirrel` | Applications | Squirrel leftovers (7.1 item 5); Tier A low, Tier B moderate | moderate | off | images under the app folder | `Update.exe` |
| `app.update.electron` | Applications | electron-updater `pending` (7.1 item 6) | low | off | the app's install folder | `*-updater` |
| `app.update.edge` | Applications | `EdgeUpdate\Download` installers whose target version is not newer than the installed `pv`, and `Microsoft\Temp\EU*.tmp` older than 7 days. EdgeUpdate probably purges these itself at 500 MB or 180 days (4.7), so this only speeds that up | moderate | off | `MicrosoftEdgeUpdate.exe`; admin | Edge client key |
| `app.webex.reset`, `app.notion.reset` | Applications | Documented resets | moderate | off | app | folder |

Not proposed until measured: a WhatsApp item. Its user-data folder, message store and process name are unknown (4.1).

Not proposed at all: any item for security suites, remote-support tools or management agents (4.8, 4.10, 4.11). Their logs stay GAP and are reported by size. Peripheral and printer logs (G HUB, Razer, Corsair, Waves, Realtek, Canon, Epson installer logs) may join `log.apps` once they are measured on a PC that has them. Each skips while its owner runs.

Proposed for `-Doctor` (report only, not an item): Security Center entries whose program is missing (4.8), and the management state of the PC (4.12).

Changes to existing items:
- `bloat.ms.office.onenote` (today risk low, default on): make it moderate and off by default. Add a note: "OneNote for Windows 10 may hold changes that exist only in its cache. Open it and let it sync first. Removing the app deletes that cache" [VERIFIED: S53].
- `app.teams.new`, `app.teams.classic`: apply the close policy of 7.1 item 8.
- `bloat.win32.trial.mcafee`, `bloat.win32.trial.norton`, `bloat.win32.hp.wolf`: keep. After the uninstaller returns, show 07's report of the suite's kernel leftovers (5.9) and of a Security Center entry left behind (4.8). Name the vendor's removal tool there, as the item notes already do. Never run it.
- All `bloat.*` items on a managed PC (4.12): warn that the organization may install the app again.

Why off by default:
- These items are new, and the apps are often running (chat apps start with Windows), so most runs would skip them anyway.
- Offline-first apps may need the network to rebuild their UI after a cache clean [INFERENCE].
- After one release of field reports, consider making the GPU and shader caches default on, as they are for browsers.

### 7.3 Refusals to add to REFERENCE.md section 6

Fettle must never offer these as cache items, and the winapp2 importer must refuse them:

- the Office Document Cache, OneNote `cache` and `.onecache`, OneNote for Windows 10's `LocalCache`, and Office AutoRecover folders;
- `%APPDATA%\Microsoft\Templates` (`Normal.dotm` and user templates) and `Document Building Blocks`;
- the Office `Wef` folder as a cache (it is offered only as the add-in reset);
- Google DriveFS `content_cache`, Spotify `Storage` (downloads), Apple `MobileSync\Backup`, `iCloud Drive`;
- Signal `sql`, `attachments.noindex`, `config.json`; Telegram `tdata` (except its two cache folders);
- Photoshop `AutoRecover`, Premiere Pro `Auto-Save` folders, and known recovery files in `%TEMP%`;
- the new Outlook's `olk\Attachments`, `IndexedDB` and `Local Storage`;
- any Chromium `Local State`, `Preferences`, `Network`, `Cookies`, `Local Storage`, `IndexedDB`, `Session Storage`, `databases`, `File System`, `WebStorage`, and LevelDB control files inside them;
- installed browser components such as `ProvenanceData`;
- SQLite `-journal`, `-wal`, `-shm` files on their own. Deleting a closed database together with all its sidecars is allowed (7.1 item 9);
- registry hive files and their transaction logs (`*.LOG1`, `*.LOG2`, `*.log` beside `settings.dat`, `User.dat`, `UserClasses.dat`, `NTUSER.DAT`);
- package `AC` folders other than `AC\Temp` and `AC\INetCache` (for example `AC\TokenBroker`, `AC\INetCookies`, `AC\BackgroundTransferApi`);
- Click-to-Run update folders, `MSOCache` and `Package Cache` (the last two are already refused);
- Chromium version folders in Program Files, and Electron app folders such as `claude-code`;
- the security state of any third-party security product (4.8): quarantine (`chest`, `Quarantine`, Virus Vault and the like), scan results, reports and detection history, in files and in the registry (for example AVG's `PUB-Detected` and `PUB-Removed`); definitions and update stores (`Bases`, `Update`, `Updfiles`, `Oldfiles`); hive copies and transaction logs in a suite's folders; and Security Center registrations. Defender's own state is already refused;
- every folder of an installed security suite as a cleaning target, logs included, because the suite protects it (4.8);
- remote-support connection records and identity: TeamViewer `Connections_incoming.txt`, `Connections.txt` and `Last_Machine_Connections`; AnyDesk `connection_trace.txt`, `service.conf` and the rest of its configuration folder (4.10);
- management-agent folders and state: `%WINDIR%\ccmcache`, `%WINDIR%\CCM`, `%WINDIR%\ccmsetup`, WMI `root\ccm`, `%WINDIR%\IMECache`, the IME `Content` folder and `%PROGRAMDATA%\Microsoft\IntuneManagementExtension`, and other vendors' agent queues such as McAfee's `AgentEvents` (4.11);
- peripheral profile and settings stores, and vendors' clean-reinstall folder lists offered as "cache" (G HUB `settings.db`, Corsair and Razer profile folders, Razer `DataSync`) (4.9);
- shared folders that one vendor's rule names, such as `%PROGRAMFILES%\Temp`.

### 7.4 Changes to the winapp2 importer

1. **Check expanded paths, not rule text.** Expand every wildcard folder first. Then apply items 2 to 5 to each real folder and to each file the rule would delete.
2. **Deny list of data folders.** Refuse a FileKey when its expanded root contains, or a recursive delete would enter, any of these path segments: `IndexedDB`, `Local Storage`, `Session Storage`, `databases`, `File System`, `WebStorage`, `Sync Data`, `OfficeFileCache`, `UnsavedFiles`, `MobileSync`, `content_cache`, `attachments.noindex`, `TokenBroker`, `INetCookies`, `BackgroundTransferApi`, `Document Building Blocks`, `AutoRecover`, `tdata` (as a root). Also refuse these roots:
   - `\Microsoft\OneNote\*\cache`, `\Spotify\Storage`, and `Packages\Microsoft.Office.OneNote_8wekyb3d8bbwe\LocalCache`;
   - `%AppData%\Microsoft\Word`, `Excel`, `PowerPoint` and `Templates` themselves;
   - `%LocalAppData%\Adobe\ARM` and `%ProgramData%\Adobe\ARM`, until 8.5 is settled;
   - `Packages\<pkg>\AC` with a recursive `*` (allow only `AC\Temp` and `AC\INetCache`);
   - `Network` when the pattern names cookies;
   - security state (4.8): the segments `Quarantine`, `QuarantineStore`, `chest`, `ScanResults`, `Bases`, `Updfiles` and `Oldfiles`, and `Report` or `report` and `Update` when they sit under a known suite root (`%PROGRAMDATA%\Norton`, `McAfee`, `Kaspersky Lab`, `Bitdefender`, `ESET`, `AVAST Software`, `AVG`, `Malwarebytes`, and their `%APPDATA%` and `%PROGRAMFILES%` twins). A RegKey under such a vendor's HKLM key is refused too;
   - agent folders (4.11): `ccmcache`, `CCM`, `ccmsetup`, `IMECache`, `Microsoft Intune Management Extension`, `IntuneManagementExtension`, and `Common Framework\AgentEvents`;
   - `%ProgramFiles%\Temp` and `%ProgramFiles(x86)%\Temp` as recursive roots;
   - anything under `%WinDir%\System32\config` except the `systemprofile` profile tree (6).

   Use reason code `app-data-folder`. Use `security-state` and `agent-managed` for the last groups, so the import summary can count them apart.
3. **Deny patterns.** Refuse a pattern that can match any of these: `*-journal`, `*.db-wal`, `*.db-shm`, `*-wal`, `*-shm`, `*.sqlite3-*` (unless the same rule deletes the database too, 7.1 item 9); hive logs (`*.LOG1`, `*.LOG2`, or `*.log*` in a folder that holds `settings.dat`, `User.dat`, `UserClasses.dat` or `NTUSER.DAT`); LevelDB control files (`*.ldb`, `CURRENT`, `LOCK`, `MANIFEST-*`) in any folder that holds a LevelDB store; Word templates (`*.dot*`, `*.pot*`, `*.xlt*` under `Templates`); `Local State`, `Preferences`, `Cookies*` (outside browser cookie items) and `lockfile`; hive copies and transaction logs anywhere (`*.regtrans-ms`, `*.blf`, `*-ntuser.dat`, `*-UsrClass.dat`, `*.LOG1`, `*.LOG2`); connection records (`Connections_incoming.txt`, `Connections.txt`, `connection_trace.txt`) and AnyDesk `*.conf`. Use reason code `app-data-pattern`.
4. **Grey folders.** Map `blob_storage` and `Service Worker` to risk moderate. Never import them as low.
5. **Wildcards.** Mark entries whose roots end in `\*Cache*` or `\*cache` as "wide match". Show them at risk moderate unless the expanded folder passes the 2.5 signature.
6. **Exclusion check.** Add a test for PATH exclusions that end in `\*\`, such as Spotify's (4.3). If the gap is real, either treat `dir\*` as also covering `dir` itself or refuse the entry.
7. **In-use check.** Apply the three-test in-use check (7.1 item 2) to imported rules whose roots fall under a Chromium root.
8. **Report.** Report counts per reason in the import summary, as Fettle already does for system and protected roots. Track the effect in `dev\winapp2_profile.py`. On version 261121 the deny list must refuse at least the roots in section 6 [MEASURED: replay].

### 7.5 How this fits the new opt-in settings

**Delete files in use.**
- For app caches, the opt-in should mean "skip while the owning app runs, and clean once it is closed". It should not mean "delete what is locked".
- A Chromium disk cache is an index plus data files [VERIFIED: S1]. Deleting part of it under a running app leaves the two out of step [INFERENCE].
- So:
  - skip any root that the three tests mark as in use (7.1 item 2);
  - close an owner only when "Close running apps" is on and the item's close policy is `close`; Office and messaging apps are never closed (7.1 item 8);
  - never queue restart deletes for app caches. REFERENCE.md already rules this out: section 6 refuses restart deletes in temp folders and anywhere other accounts can write, and section 9.7 allows them only for paths that only administrators can change. A user's AppData is outside that, so no new rule is needed.

**Abandoned leftovers.** A userData root with no Uninstall key, no AppX package and no exe (section 3) may be a leftover. Classic Teams folders after July 2025 are the common case [VERIFIED: S49]. Proposed tiers:
- **Tier 1 (low, off).** Clean only the cache list (2.2) inside abandoned roots.
- **Tier 2 (high, off, one folder per confirmation).** Remove the whole abandoned root. It can hold messages and keys, so show the size and the folder name, and journal it to the recycle bin where possible.
- **Never.** Abandoned roots under `Packages`, which Windows owns.

A false "abandoned" verdict in Tier 2 deletes message stores and encryption keys. So each of these must count as "installed" or "unknown", never "abandoned":
- apps installed by Scoop (`%USERPROFILE%\scoop` [VERIFIED: S58]) or Chocolatey, and portable apps, which may have no Uninstall key [ASSUMPTION];
- an install folder or `InstallLocation` on a drive that is not present now (removable, network or offline);
- apps installed per user by another account, whose HKCU is not the scanner's;
- `%APPDATA%` redirected to a UNC path, and apps that move their data because of it (Claude moves to `%LOCALAPPDATA%\Claude-Data` [MEASURED: manifest comment]);
- roots whose owner holds the lockfile (2.6);
- folders of security suites and management agents (4.8, 4.11), and every data root on a managed PC or on a PC whose management state is unknown (4.12). 07 adds these as guards 18 and 19.

Tier 2 acts only on "abandoned". It never acts on "unknown".

For abandoned Uninstall entries, the same detection applies:
- Treat an entry as abandoned only if both its `UninstallString` target and its `InstallLocation` are missing, and their drive is present.
- Skip MSI product-code keys and `SystemComponent=1` entries.
- MSIX apps have no keys, so their absence proves nothing.

The registry research covers the details.

### 7.6 Tests (dev mirror and Pester)

Build fake roots under a scratch folder:
- an Electron root: `Local State` plus `Cache\Cache_Data\index-dir\the-real-index`;
- a WebView2 root: `EBWebView\Default\...`;
- `GPUPersistentCache\DawnGraphiteCache\<hash>\cache.db`, `cache.db-wal`, `cache.journal`, and a decoy `GPUPersistentCache` with an extra file;
- `Shared Dictionary` with `cache`, `db` and `db-journal`;
- a decoy: a folder named `Cache` without `Cache_Data`, and `claude-code`-style program folders.

Assert:
- only cache-list folders are removed;
- `GPUPersistentCache` and `Shared Dictionary` go as whole folders, and their decoys are skipped and reported;
- `Local State` and `IndexedDB` survive;
- a child process started by the test that opens `<fake root>\lockfile` with `FileShare.Read` and `DeleteOnClose` makes the root skip, and the probe itself does not stop the child from reopening the file;
- a child process with `--user-data-dir=<fake root>` in its arguments makes the root skip;
- a child process whose image sits under a fake install folder makes the root skip (browser-kind case);
- a process with the same name as the owner but a different image path does not count as the owner, and is never closed;
- `update-info.json` without `version`, or with `installOnNextLaunch: true`, keeps `pending`;
- a `.dead` Squirrel folder is removed, and a folder that a running image comes from is kept;
- `sys.temp.user` keeps `quit.blend` and `x_autosave.blend` past its age cutoff.

For the importer:
- replay winapp2 in `dev\winapp2_profile.py` and assert the new reason counts;
- assert that roots which reveal `Session Storage` only after wildcard expansion are refused;
- assert that Spotify's `Storage\*\` exclusion does or does not protect files directly in `Storage`, and fix the matcher or refuse the entry;
- assert that hive logs, LevelDB control files, `Normal.dotm`, `Document Building Blocks`, `AC\TokenBroker` and `Adobe\ARM` are refused;
- assert that the security-suite, remote-tool and peripheral rows of section 6 are refused with `security-state` or `app-data-pattern`, that AVG's HKLM `PUB-*` keys are refused, and that the logs-only rules of the same entries (Norton, Bitdefender, Corsair) still import;
- assert that a root under `%WinDir%\System32\config` other than `systemprofile` is refused.

For the `-Doctor` additions (4.8, 4.12), with fake inputs only: a Security Center record whose reporting exe is missing gives one report line, Defender's `windowsdefender://` gives none, and an `Enrollments` tree without `MS DM Server` and an API result of "not registered" gives "not managed".

### 7.7 Safety concerns from the review, and the answers

| Concern | Answer in this design |
|---|---|
| The Office `Wef` folder was classed as a low-risk cache, but clearing it removes sideloaded add-ins, and an installed app uses it | Renamed `app.office.addinreset`: moderate, off, never default, described as a reset (4.2, 7.2). |
| Name-based close-then-kill after 2 seconds loses Office work, kills tray chat apps, and `claude` also kills Claude Code CLI processes | App items match owners by image path and `--user-data-dir`, and skip while the owner runs. Office and messaging apps are never closed (7.1 item 8). |
| Without the lockfile, a browser-kind root (Copilot) looks idle when its crashpad handler is absent | The corrected lockfile probe is the primary test; command line and image path are added; any doubt fails closed (2.6, 7.1 item 2). |
| The winapp2 deny list missed templates, Building Blocks, `AC\TokenBroker` and cookies, hive logs, LevelDB control files and `Adobe\ARM`, and it read rule text | Extended deny lists, checked on expanded paths (7.4). |
| The electron-updater rule depended on a version field that is usually absent | Unknown version or `installOnNextLaunch` means keep; "no install found" no longer means delete (7.1 item 6). |
| `bloat.ms.office.onenote` (low, default on) can delete unsynced notes | Moderate, off by default, with a warning (7.2). |
| Tier 2 abandoned-root removal has false positives | Scoop, Chocolatey, portable apps, offline drives, other users' installs and redirected AppData count as installed or unknown; Tier 2 never acts on unknown (7.5). |

## 8. Open questions

1. **WhatsApp.** Where does the 2025 WebView2 WhatsApp keep its user-data folder and its message database, and what is its process name? Measure on a PC with it installed.
2. **Shared Dictionary.** Is deleting only `Shared Dictionary\cache` (as winapp2 does) safe? Or must `db` go with it, as proposed here?
3. **blob_storage.** Does Chromium clear `blob_storage` on startup? If so, it could move from grey to cache.
4. **EdgeUpdate.** Partly answered: Omaha purges its package cache at 500 MB or 180 days by default, and purges lower versions (S51). Still open: does EdgeUpdate keep Omaha's defaults, and does it read the same policy values?
5. **Adobe ARM.** Is deleting old ARM build folders safe? Adobe's own pages were unreachable (403), and community answers conflict. Meanwhile winapp2 deletes both ARM folders.
6. **Spotify.** Can Fettle tell streaming cache from offline downloads inside `Spotify\Storage`, so that the cache part becomes cleanable? Which files sit directly in `Storage`, and does Fettle's matcher protect them (4.3)?
7. **Velopack.** Velopack replaces Squirrel in newer apps. Does it keep the same `app-*` and `packages` layout, or a `current` folder? Not read.
8. **component_crx_cache.** How much download does deleting it trigger in practice? The test PC suggests about 155 MB at the next ProvenanceData update. Measure the bytes re-fetched after one clean.
9. **VS Code.** Which folders are caches in VS Code (`CachedData`, `CachedExtensionVSIXs`) and which are data (`Backups`, `User\History`)? VS Code had never run on the test PC.
10. **WebView2 in Program Files.** Where do unpackaged WebView2 hosts installed in Program Files put their UDF when the default `<exe>.WebView2` folder is not writable? A survey of real apps is needed.
11. **New Teams layout.** What does the new Teams folder look like after first run? Does it hold an `EBWebView` root? The generic item excludes the package (R6), so it cannot double-handle with `app.teams.new`; confirm that the exclusion matches the real layout.
12. **Per-user binaries in elevated runs.** Should an elevated Fettle ever start a per-user binary (`OneDrive.exe /reset` lives in `%LOCALAPPDATA%`)? REFERENCE.md says no for HKCU-registered binaries. Check `app.onedrive.reset` against that rule.
13. **Permissions for the in-use check.** Reading other users' process command lines needs admin. Partly answered: the lockfile probe needs no access to other processes (2.6). Still open: what should a non-elevated multi-user run do when the probe says idle but command lines cannot be read? This note proposes skipping (fail closed).
14. **Defaults.** Should GPU and shader caches of apps become default on after field testing?
15. **Click-to-Run paths.** Confirm the real Download and Apply folders of Click-to-Run from a Microsoft source, so that the refusal names exact paths.
16. **BrowserMetrics.** Does Chromium delete `BrowserMetrics\*.pma` after upload, and is `BrowserMetrics-spare.pma` reused? About 12 MB in Edge.
17. **Old lockfile behaviour.** Do the Electron and CEF versions that still run on Windows 7 and 8.1 create and hold `lockfile` the same way? If not, the other two tests must carry the decision there.
18. **Squirrel Tier B.** What do skipped `--squirrel-obsolete` hooks leave behind (shortcuts, protocol handlers, registry values) for Discord and Slack? Measure before offering Tier B.
19. **Photoshop AutoRecover.** Community reports disagree on whether the folder still exists in current versions. Confirm with Adobe.
20. **Suite paths.** Most security-suite paths in 4.8 come from winapp2 and forums. Vendors do not document quarantine or log folders, except Malwarebytes for its business product. Measure each suite on a VM: folders, services, their `LaunchProtected` values, drivers, filters and WFP objects, before and after a normal uninstall and after the vendor's removal tool.
21. **Security Center entries left behind.** Does Windows itself ever drop a `root/SecurityCenter2` entry whose program is gone? And does Defender come back when it does? Community reports say no; test on a VM with a suite whose uninstall is interrupted.
22. **Peripheral profile stores.** Where do G HUB, Synapse 3 and 4, and iCUE keep profiles locally, and which of them sync to the cloud? `settings.db` for G HUB comes from a search summary only.
23. **Hardware Support Apps.** When a user removes a Store app that a driver package names, does Windows reinstall it at the next driver update, or only when the driver package changes? Test with a driver that declares `AddSoftware` type 2.
24. **AnyDesk traces.** Are `ad.trace` and `ad_svc.trace` bounded or rotated? AnyDesk's page does not say. If they grow without limit, a report line could show their size, without deleting them.
25. **IME cache.** Does the Intune Management Extension empty `%WINDIR%\IMECache` after each install, and what is left after unenrollment? Only community reports say so. Measure on an enrolled VM.
26. **Configuration Manager logs.** Confirm from Microsoft's log-file reference that the client logs live in `%WINDIR%\CCM\Logs` and how their size is capped.
27. **Other MDM products.** Does `IsDeviceRegisteredWithManagement` report enrollment by non-Microsoft MDM products, and does it need the enrolling user's session? Test with a second MDM product on a VM.

## Sources

Official and primary sources:

- S1 Chromium disk cache design: https://www.chromium.org/developers/design-documents/network-stack/disk-cache/
- S2 Chromium very simple backend: https://www.chromium.org/developers/design-documents/network-stack/disk-cache/very-simple-backend/
- S3 Chromium user data directory: https://chromium.googlesource.com/chromium/src/+/HEAD/docs/user_data_dir.md
- S4 Electron app API (getPath, setAppLogsPath): https://www.electronjs.org/docs/latest/api/app
- S5 Electron session API (persist: partitions, clearCache): https://www.electronjs.org/docs/latest/api/session
- S6 Electron safeStorage (DPAPI on Windows; does not mention Local State): https://www.electronjs.org/docs/latest/api/safe-storage
- S7 WebView2 user data folders: https://learn.microsoft.com/en-us/microsoft-edge/webview2/concepts/user-data-folder
- S8 MSIX packaged desktop apps, behind the scenes: https://learn.microsoft.com/en-us/windows/msix/desktop/desktop-to-uwp-behind-the-scenes
- S9 blink-dev, Compression Dictionary Transport, Intent to Experiment (July 2023): https://groups.google.com/a/chromium.org/g/blink-dev/c/NgH-BeYO72E
- S10 Chromium crx_cache.h: https://chromium.googlesource.com/chromium/src/+/main/components/update_client/crx_cache.h
- S11 Chromium updater functional spec: https://chromium.googlesource.com/chromium/src/+/main/docs/updater/functional_spec.md
- S12 Squirrel.Windows update process: https://raw.githubusercontent.com/Squirrel/Squirrel.Windows/develop/docs/using/update-process.md
- S13 Squirrel.Windows UpdateManager.ApplyReleases.cs: https://raw.githubusercontent.com/Squirrel/Squirrel.Windows/develop/src/Squirrel/UpdateManager.ApplyReleases.cs
- S14 electron-builder auto update: https://www.electron.build/docs/features/auto-update
- S15 electron-updater DownloadedUpdateHelper.ts: https://raw.githubusercontent.com/electron-userland/electron-builder/master/packages/electron-updater/src/DownloadedUpdateHelper.ts
- S16 electron-builder cache naming:
  - https://raw.githubusercontent.com/electron-userland/electron-builder/master/packages/app-builder-lib/src/appInfo.ts
  - https://raw.githubusercontent.com/electron-userland/electron-builder/master/packages/app-builder-lib/src/publish/PublishManager.ts
  - https://raw.githubusercontent.com/electron-userland/electron-builder/master/packages/electron-updater/src/ElectronAppAdapter.ts
  - https://raw.githubusercontent.com/electron-userland/electron-builder/master/packages/electron-updater/src/AppAdapter.ts
- S17 Uninstall registry key: https://learn.microsoft.com/en-us/windows/win32/msi/uninstall-registry-key
- S18 Application registration (App Paths): https://learn.microsoft.com/en-us/windows/win32/shell/app-registration
- S19 Clear the Teams client cache: https://learn.microsoft.com/en-us/troubleshoot/microsoftteams/teams-administration/clear-teams-cache
- S20 Office Document Cache (location, not recommended to delete, 365-day retention, AgeOutPolicy values): https://support.microsoft.com/en-us/help/5022182
- S21 Office Document Cache settings: https://support.microsoft.com/en-us/office/office-document-cache-settings-4b497318-ae4f-4a99-be42-b242b2e8b692
- S22 Clear the Office add-in cache (also: removing sideloaded add-ins): https://learn.microsoft.com/en-us/office/dev/add-ins/testing/clear-cache (raw source: https://raw.githubusercontent.com/OfficeDev/office-js-docs-pr/main/docs/testing/clear-cache.md)
- S23 Microsoft 365 Apps update process: https://learn.microsoft.com/en-us/deployoffice/updates/overview-update-process-microsoft-365-apps
- S24 Slack, clear cache: https://slack.com/help/articles/205138367
- S25 Notion, reset: https://www.notion.com/help/reset-notion
- S26 Obsidian, data storage: https://obsidian.md/help/data-storage
- S27 Dropbox cache folder: https://help.dropbox.com/delete-restore/cache-folder
- S28 Google Drive for desktop advanced configuration: https://knowledge.workspace.google.com/admin/drive/advanced-drive-for-desktop-configuration
- S29 Google Drive for desktop help: https://support.google.com/drive/answer/13470231?hl=en
- S30 Apple, locate iPhone backups: https://support.apple.com/108809
- S31 Apple, iCloud Drive on Windows: https://support.apple.com/en-md/guide/icloud-windows/icw0144825a5/icloud
- S32 Java deployment cache: https://www.java.com/en/download/help/deployment_cache.html
- S33 Java deployment properties (mirror of Oracle's Java 8 docs): https://cs.longwood.edu/java/docs/technotes/guides/jweb/properties.html
- S34 Webex, clear the cache (search extract only): https://help.webex.com/en-us/article/WBX000023766/How-to-Clear-the-Webex-Cache
- S35 Webex Meetings cache on Windows (search extract only): https://help.webex.com/en-us/article/WBX9000035301/How-Do-I-Clear-the-Cache-for-Cisco-Webex-Meetings-on-Windows
- S36 Discord (403; search extract only): https://support.discord.com/hc/en-us/articles/115004307527
- S37 Evernote, clear local data (403; search extract only): https://help.evernote.com/hc/en-us/articles/33813205622547
- S38 Zoom SDK log retrieval: https://developers.zoom.us/blog/msdk-log-retrieval-instructions/
- S39 Signal Desktop commit e449702, "Use electron's safeStorage API" (2024-07-09): https://github.com/signalapp/Signal-Desktop/commit/e449702a3ad4d07a603b1779914810dc77d7efde. The earlier pull requests https://github.com/signalapp/Signal-Desktop/pull/6849 and https://github.com/signalapp/Signal-Desktop/pull/6933 were closed without being merged.
- S40 SQLite, how to corrupt a database: https://www.sqlite.org/howtocorrupt.html
- S41 WinRAR, temp folder artifacts: https://www.win-rar.com/leave-artifacts-temp-folder.html
- S42 7-Zip FAQ: https://7-zip.org/faq.html
- S43 Blender manual, File Paths: https://docs.blender.org/manual/en/latest/editors/preferences/file_paths.html
- S44 VideoLAN wiki, vlcrc: https://wiki.videolan.org/Vlcrc
- S45 VideoLAN wiki, reset preferences (search extract): https://wiki.videolan.org/VSG:ResetPrefs
- S46 winapp2 repository (community data, CC BY-SA 4.0): https://github.com/MoscaDotTo/Winapp2
- S47 winapp2 licence: https://raw.githubusercontent.com/MoscaDotTo/Winapp2/master/License.md
- S48 winapp2.ini (read in memory only; community rules): https://raw.githubusercontent.com/MoscaDotTo/Winapp2/master/Winapp2.ini
- S49 End of availability for classic Teams client: https://learn.microsoft.com/en-us/microsoftteams/teams-classic-client-end-of-availability
- S50 Deploy the new Outlook for Windows on VDI (folders and their purpose): https://learn.microsoft.com/en-us/microsoft-365-apps/outlook/get-started/virtualized-desktop-infrastructure
- S51 Google Omaha package cache: https://raw.githubusercontent.com/google/omaha/main/omaha/common/config_manager.cc (`kDefaultCacheStorageLimit = 500`, `kDefaultCacheLifeTimeInDays = 180`) and goopdate/package_cache.cc (`PurgeOldPackagesIfNecessary`, lower-version purge, per the review)
- S52 Chromium process_singleton_win.cc (lockfile creation and 5-second retry): https://chromium.googlesource.com/chromium/src/+/main/chrome/browser/process_singleton_win.cc
- S53 Recovering data from the OneNote cache: https://support.microsoft.com/en-US/OneNote/recovering-data-from-the-onenote-cache
- S54 Change the Normal template (Normal.dotm): https://support.microsoft.com/en-us/office/change-the-normal-template-normal-dotm-06de294b-d216-47f6-ab77-ccb5166f98ea
- S55 Registry hives (supporting files and .log transaction logs): https://learn.microsoft.com/en-us/windows/win32/sysinfo/registry-hives
- S56 Dropbox, locate the Dropbox folder (`info.json`): https://help.dropbox.com/installs/locate-dropbox-folder
- S57 Blender manual sources: https://projects.blender.org/blender/blender-manual/raw/branch/main/manual/troubleshooting/recover.rst and https://projects.blender.org/blender/blender-manual/raw/branch/main/manual/editors/preferences/save_load.rst
- S58 Scoop README (default install folder): https://raw.githubusercontent.com/ScoopInstaller/Scoop/master/README.md
- S59 Chromium update_client Puffin differential updates, `components/update_client/op_puffin.cc` and `puffin_patcher.h` (known from search results only; not read): https://chromium.googlesource.com/chromium/src/+/main/components/update_client/

Added for 4.8 to 4.12:

- S60 Allocated filter altitudes (by load order group, with company names): https://learn.microsoft.com/en-us/windows-hardware/drivers/ifs/allocated-altitudes
- S61 Load order groups and altitudes for minifilter drivers: https://learn.microsoft.com/en-us/windows-hardware/drivers/ifs/load-order-groups-and-altitudes-for-minifilter-drivers
- S62 Protecting anti-malware services: https://learn.microsoft.com/en-us/windows/win32/services/protecting-anti-malware-services-
- S63 Microsoft Defender Antivirus compatibility with other security products: https://learn.microsoft.com/en-us/defender-endpoint/microsoft-defender-antivirus-compatibility
- S64 WFP Operation (boot-time and persistent filters; filters that reference unregistered callouts act as Block): https://learn.microsoft.com/en-us/windows/win32/fwp/basic-operation
- S65 `IsDeviceRegisteredWithManagement` (search extract only): https://learn.microsoft.com/en-us/windows/win32/api/mdmregistration/nf-mdmregistration-isdeviceregisteredwithmanagement
- S66 Understand the Intune Management Extension: https://learn.microsoft.com/en-us/intune/device-management/tools/management-extension-windows
- S67 Troubleshoot Win32 apps in Intune (log files, `Content` and `IMECache`): https://learn.microsoft.com/en-us/intune/app-management/deployment/troubleshoot-win32
- S68 Configuration Manager, configure the client cache: https://learn.microsoft.com/en-us/intune/configmgr/core/clients/manage/configure-client-cache
- S69 Configuration Manager, manage clients (uninstall, `root\ccm`): https://learn.microsoft.com/en-us/intune/configmgr/core/clients/manage/manage-clients
- S70 Using a component INF file (software components, Hardware Support Apps): https://learn.microsoft.com/en-us/windows-hardware/drivers/install/using-a-component-inf-file
- S71 `DeletePrinterDriverPackage`: https://learn.microsoft.com/en-us/windows/win32/printdocs/deleteprinterdriverpackage
- S72 US Bureau of Industry and Security, Kaspersky final determination (update cut-off 29 September 2024): https://www.bis.gov/press-release/commerce-department-prohibits-russian-kaspersky-software-u.s.-customers
- S73 Vendor removal tools (vendor pages; search extracts only, not read in full):
  - Norton Remove and Reinstall: https://support.norton.com/sp/en/us/uhd/all/solutions/v60392881
  - Kaspersky kavremover: https://support.kaspersky.com/kavremover
  - Bitdefender uninstall: https://www.bitdefender.com/consumer/support/answer/2791
  - ESET Uninstaller (KB2289): https://support.eset.com/en/kb2289
  - Avast Clear: https://www.avast.com/uninstall-utility
  - Malwarebytes Support Tool: https://help.malwarebytes.com/hc/en-us/articles/360039023473-Uninstall-and-reinstall-using-the-Malwarebytes-Support-Tool
- S74 Logitech, G HUB advanced troubleshooting guide (processes and clean-reinstall folders): https://support.logi.com/hc/en-us/articles/35644239794839-G-HUB-Advanced-troubleshooting-guide. An older article mentions `settings.db` (search summary only, not read): https://support.logi.com/hc/articles/360023192454
- S75 Razer, re-install Synapse, and the Razer Driver Clean-up Tool (search extracts only): https://mysupport.razer.com/app/answers/detail/a_id/1708 and https://mysupport.razer.com/app/answers/detail/a_id/20339
- S76 Corsair, clean reinstall of iCUE (search extract only): https://help.corsair.com/hc/articles/360025166712
- S77 TeamViewer, reading the log file for incoming connections (size and rotation, `Connections_incoming.txt`): https://www.teamviewer.com/nl/global/support/knowledge-base/teamviewer-remote/troubleshooting/log-file-reading-incoming-connection/
- S78 AnyDesk, trace files: https://support.anydesk.com/docs/what-are-trace-files.md
- S79 AnyDesk, back up the AnyDesk ID and settings: https://support.anydesk.com/docs/back-up-anydesk-id-and-settings
- S80 ThreatDown (Malwarebytes business), quarantine location (search extract only): https://support.threatdown.com/hc/en-us/articles/4413799266323-Quarantine-page-in-Nebula
- S81 `Remove-PrinterDriver` (search extract only): https://learn.microsoft.com/en-us/powershell/module/printmanagement/remove-printerdriver

Not read (403 or DNS failure; no workaround attempted): https://helpx.adobe.com/photoshop/kb/required-permissions-photoshop-cs5-windows.html, https://community.adobe.com/t5/premiere-pro/faq-how-to-clear-your-cache-in-premiere-pro-2019/m-p/8324672. The Blender recovery page (https://docs.blender.org/manual/en/latest/troubleshooting/recover.html) returned 403; its source was read instead (S57).

Community sources (forums, blogs, news):

- C1 How Microsoft Edge updates (blog by an Edge engineer): https://textslashplain.com/2023/03/25/how-microsoft-edge-updates/
- C2 Local data encryption in Chromium (same blog): https://textslashplain.com/2020/09/28/local-data-encryption-in-chromium/
- C3 WhatsApp moves to WebView2 (news only):
  - https://www.notebookcheck.net/WhatsApp-ditches-native-Windows-11-app-in-favor-of-Microsoft-WebView2.1063682.0.html
  - https://www.techspot.com/news/108752-whatsapp-dropping-native-windows-app-favor-web-based.html
  - https://green-api.com/en/blog/2025/whatsapp-desktop-beta-for-windows-moved-to-webview2/
- C4 Signal key storage report: https://www.bleepingcomputer.com/news/security/signal-desktop-leaves-message-decryption-key-in-plain-sight/
- C5 Telegram Desktop storage:
  - https://ihaveapc.com/2025/02/how-to-optimize-storage-for-telegram-desktop
  - https://dev.to/gladisjenkinsseo/why-telegram-eats-14gb-of-disk-space-and-how-to-fix-it-programmatically-1kep
- C6 Discord cache folders: https://allthings.how/how-to-clear-discord-cache-on-windows-11
- C7 Zoom community, temp file location: https://community.zoom.com/t5/Meetings/Zoom-desktop-client-Temp-file-location/m-p/8442
- C8 OneNote cache:
  - https://learn.microsoft.com/en-us/answers/questions/4985047/cache-file-corrupted
  - https://thewindowsclub.com/onenote-cache-location
- C9 OneDrive logs (Microsoft Q&A): https://learn.microsoft.com/en-us/answers/questions/2101718/microsoft-onedrive-logs-information-for-it-adminis
- C10 Spotify cache location: https://community.spotify.com/t5/Desktop-Windows/Changing-the-Cache-location/td-p/4758102
- C11 Adobe community:
  - https://community.adobe.com/questions-729/faq-how-to-clear-your-media-cache-in-premiere-pro-1361435
  - https://community.adobe.com/t5/photoshop-ecosystem-discussions/how-do-i-set-the-location-for-photoshop-temp-files/m-p/6595003
  - https://community.adobe.com/t5/acrobat-reader-discussions/can-arm-folders-be-deleted/m-p/14253025
- C12 DaVinci Resolve render cache:
  - https://beginnersapproach.com/davinci-resolve-delete-render-cache/
  - https://forum.blackmagicdesign.com/viewtopic.php?p=749669
- C13 7-Zip temp folders bug report: https://sourceforge.net/p/sevenzip/bugs/1503
- C14 VLC art folder (VideoLAN forum): https://forum.videolan.org/viewtopic.php?p=470757
- C15 Netflix Windows app loses downloads: https://techradar.com/streaming/thanks-a-bunch-netflix-its-windows-app-is-about-to-lose-downloads-but-gain-ads
- C16 iCloud for Windows log growth: https://discussions.apple.com/thread/255044105
- C17 Evernote local databases: https://kb.binalyze.com/air/features/acquisition/supported-evidence/windows-collections-detail/evernote-databases
- C18 Edge prior version folders after update: https://techcommunity.microsoft.com/discussions/edgeinsiderdiscussions/edge-prior-version-subfolders-after-update/4126285
- C19 7-Zip drag-and-drop `7zE*` temp folders (bug reports, search extract): https://sourceforge.net/p/sevenzip/bugs/2056/
- C20 Photoshop AutoRecover location (Adobe community): https://community.adobe.com/t5/photoshop-ecosystem-discussions/where-is-my-back-up-folder-photoshop/td-p/12192405
- C21 Premiere Pro auto-save location (Adobe community): https://community.adobe.com/t5/premiere-pro-discussions/premiere-pro-2023-autosave-location/m-p/13302051
- C22 Avast Virus Chest location and self-defense (Avast community forum): https://community.avast.com/t/where-is-the-avast-pro-virus-chest-located-on-my-drive/663936
- C23 ESET quarantine folders per user (ESET forum, 2019): https://forum.eset.com/topic/18317-dossier-quarantaine-quarantine-folder/
- C24 McAfee MCPR (Microsoft Q&A): https://learn.microsoft.com/en-us/answers/questions/4178910/guide-for-completely-removing-mcafee
- C25 Security Center keeps an uninstalled antivirus (Microsoft Q&A):
  - https://learn.microsoft.com/en-us/answers/questions/5703983/uninstalled-antivirus-still-shows-in-windows-secur
  - https://learn.microsoft.com/en-us/answers/questions/2747419/cant-activate-windows-defender-even-though-i-unins
- C26 Kaspersky's US customers moved to UltraAV (news):
  - https://www.securityweek.com/one-million-us-kaspersky-customers-transferred-to-pangos-ultraav/amp/
  - https://darkreading.com/application-security/kaspersky-rolls-back-us-customers-ultraav
- C27 Nahimic reinstalled by Windows Update (Microsoft Q&A, blog):
  - https://learn.microsoft.com/en-us/answers/questions/4225027/nahimic-companion-keeps-reinstalling
  - https://appuals.com/nahimic-companion-keeps-reinstalling/
- C28 TeamViewer and AnyDesk connection files (TeamViewer community; RULER forensic notes):
  - https://community.teamviewer.com/English/discussion/40819/c-program-files-x86-teamviewer-connections-incoming-txt-is-missing
  - https://ruler-project.github.io/RULER/remote/TeamViewer/
  - https://ruler-project.github.io/RULER/remote/AnyDesk/
- C29 Configuration Manager client removal and CCMClean (archived Microsoft blog; community blog):
  - https://learn.microsoft.com/ko-kr/archive/blogs/michaelgriswold/manual-removal-of-the-sccm-client
  - https://www.anoopcnair.com/sccm-client-uninstall-remove-using-ccmclean-exe/
