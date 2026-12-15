# App history: editors, archivers, file transfer, remote access and inbox Store apps

> **Status (Fettle 1.8.0, 2026-12-15).** The owner chose two phases (decision D20 in [00-PLAN.md](00-PLAN.md)).
> Phase 1, in 1.7.0, added `app.7zip.history`, `app.winrar.history`, `app.putty.history`, `app.winscp.history`,
> `app.filezilla.recent`, `app.everything.history` and `app.jetbrains.recent` from this note. This note's
> `requireClosed` shipped as the item field `closePolicy` (`skip`), the name the plan gave it (C11). The winapp2 rows
> of section 5 became `$script:FettleWinapp2DataWarn`: a rule that reaches them is marked high risk and "loses
> data" rather than refused. The owner kept `sys.temp.appx` and `bloat.ms.windowsnotepad`
> as they are. Phase 2, in 1.8.0, built section 4's `inisection`, `xmlnode`, `apphive` and `jsonkey` and added
> `app.notepadpp.history`, `app.totalcmd.history` and `app.notepad.recent`, and WinSCP's INI mode. It writes through
> the exclusive handle it read with instead of section 4.0's temporary file and `ReplaceFile` (REFERENCE.md 9.13).
> Paint's list stays out of reach: a copy of `Helium\User.dat` refused every access. `Fettle.ps1` line numbers refer
> to 1.6.0. The sibling note is
> [12-app-history-media-docs.md](12-app-history-media-docs.md).

Research note for Fettle 1.6.0. Written 2026-12-15 on the Windows 11 test PC (build 26300). Everything done on the PC was read-only: no app was launched, closed, installed or removed, nothing was written to the registry, and no file outside this folder was changed. Probes printed counts and value, key, section and file names only, never list contents. All paths use environment-variable forms.

Scope: where 19 apps keep user history (recent files and folders, recent connections, find/replace and search history, recent commands), what next to it is user data, the app's own way to clear or turn history off, and what Fettle needs to clean it. Microsoft Office and classic Paint/WordPad are out of scope (Fettle covers them in `app.office.recent` and `exp.applets`). RDP's `mstsc` history is covered only to say what `log.rdp` already does.

## Summary

- Only 5 of the 19 apps can be cleaned with Fettle's actions as they are today: **7-Zip, WinRAR (registry mode), PuTTY and WinSCP (registry mode)** with `regkey`, and **JetBrains IDEs, FileZilla and Everything** with `files` (their history sits in whole files that hold nothing else of value). Each needs a "skip while the owner runs" rule.
- The most widely used editors keep history inside files that also hold settings or unsaved work:
  - Notepad++ keeps its lists as XML elements inside `config.xml` and rewrites the file when it exits [VERIFIED: S10, S11]. It needs a new `xmlnode` action.
  - The Store Notepad keeps its recent list as values in its `settings.dat` app hive [COMMUNITY: C1]. The new Store Paint keeps its list in its private `Helium\User.dat` hive, because Windows copies a packaged desktop app's HKCU writes to a private per-app location [VERIFIED: S40; COMMUNITY: C7, C8]. Both need a new `apphive` action. Fettle's `exp.applets` Paint key misses the new Paint, and classic `mspaint.exe` is gone on this build [MEASURED].
  - VS Code keeps its recent list in SQLite (`state.vscdb`). Since the 1.149 build on this PC, it is written to a new shared database in `%USERPROFILE%\.vscode-shared\sharedStorage`, which falls back to the old `%APPDATA%\Code\User\globalStorage` database for migration [MEASURED: bundled code; VERIFIED: S3, S4]. Fettle has no SQLite library: **GAP, refuse**; point to File > Open Recent > Clear Recently Opened.
  - Sublime Text keeps history in `Session.sublime_session`, a JSON file that also holds the text of unsaved buffers [COMMUNITY: C12, C13]. Refuse until a byte-preserving JSON editor exists.
  - Visual Studio splits history between a private registry hive and an XML file that embeds JSON [VERIFIED: S8; COMMUNITY: C15]. Refuse in v1.
- PeaZip's `conf.txt` is read line by line in a fixed order, so removing lines corrupts it [VERIFIED: S24]. Refuse, and point to its "Reset history" control.
- Total Commander and the INI modes of WinSCP and WinRAR need a new `inisection` action.
- Unsaved work that must never be touched: Notepad `LocalState\TabState` and `WindowState`, Notepad++ `session.xml` and `backup`, Sublime's session file, VS Code `Backups` and `User\History`, and Snipping Tool `TempState\Snips` and `TempState\Recordings`.
- Three existing Fettle paths reach unsaved work:
  - `sys.temp.appx` is on by default and deletes every package's `TempState`, which includes Snipping Tool captures and recordings that may not be saved anywhere else [MEASURED: catalog; COMMUNITY: C9].
  - `bloat.ms.windowsnotepad` removes the Notepad package and, with it, the saved tab state [INFERENCE: S40].
  - Ten winapp2 entries delete data of this kind: Notepad tab state, Notepad++ backups and session, Sublime sessions, Visual Studio backups, mRemoteNG connection backups, and all of Everything's CSV files including bookmarks [MEASURED: entry contents read; COMMUNITY: C25].
- Fettle's `closeApps` asks an app to close, then kills it after 2 seconds [MEASURED: Fettle.ps1 5915-5923]. For editors with unsaved buffers, the new history items need a `requireClosed` rule that skips the item and never kills.

| App | Where history lives | Format | Close first | Proposed item | Action needed | Evidence |
|---|---|---|---|---|---|---|
| Notepad (Store), recent list | `%LOCALAPPDATA%\Packages\Microsoft.WindowsNotepad_8wekyb3d8bbwe\Settings\settings.dat`, values `RecentFiles` (+ `RecentFilesEnabled`) | App hive (registry file) | Yes (`Notepad`, packaged image) | `app.notepad.recent` | **GAP**: `apphive` | C1, S6 |
| Notepad (Store), tabs | `...\LocalState\TabState\*.bin`, `...\LocalState\WindowState\*.bin` | Binary, one file per tab | - | **refuse** (unsaved text) | - | S7, C3, C5 |
| Paint (Store) | `%LOCALAPPDATA%\Packages\Microsoft.Paint_8wekyb3d8bbwe\SystemAppData\Helium\User.dat`, key `Software\Microsoft\Windows\CurrentVersion\Applets\Paint\Recent File List` | Private registry hive | Yes (`mspaint`, packaged image) | `app.paint.recent` | **GAP**: `apphive` | S40, C7, C8 |
| Snipping Tool | No history list found. `TempState\Snips` and `TempState\Recordings` hold captures | Image and video files | - | none; refuse the folders; fix `sys.temp.appx` | - | C9, C10, MEASURED |
| Notepad++ | `config.xml`: `History/File`, `FindHistory/Path, Filter, Find, Replace`, `GUIConfig[@name="openSaveDir"]/@lastUsedDirPath` | XML inside the settings file | **Yes**: rewritten on exit | `app.notepadpp.history` | **GAP**: `xmlnode` | S10, S11, S15 |
| VS Code | `state.vscdb` table `ItemTable`, key `history.recentlyOpenedPathsList` (shared and global databases), plus per-workspace find/search/editor history keys | SQLite | Yes | none (pointer only) | **GAP**: SQLite, refuse | S1-S4, MEASURED |
| Sublime Text | `%APPDATA%\Sublime Text\Local\Session.sublime_session`: `folder_history`, `workspaces.recent_workspaces`, `settings.new_window_settings.file_history`, `windows[].file_history`, find state | JSON that also holds unsaved buffers | Yes: rewritten on exit | `app.sublime.history` (deferred) | **GAP**: `jsonkey`; refuse in v1 | C11-C13, S17 |
| Visual Studio | `%LOCALAPPDATA%\Microsoft\VisualStudio\<ver>_<id>\privateregistry.bin` (`MRUItems`) and `ApplicationPrivateSettings.xml` (`CodeContainers.Offline`) | Private hive, and JSON inside XML | Yes | none in v1 | **GAP**: `apphive` + XML/JSON; refuse | S8, S9, C15 |
| JetBrains IDEs | `%APPDATA%\JetBrains\<product><version>\options\recentProjects.xml` (Rider: `recentSolutions.xml`) | Whole XML file (history, plus project groups) | Yes | `app.jetbrains.recent` | `files` (works today) | S19, S20, C16 |
| 7-Zip | `HKCU\Software\7-Zip\FM` values `FolderHistory`, `CopyHistory`, `PanelPath0`, `PanelPath1`; `...\Compression` `ArcHistory`; `...\Extraction` `PathHistory` | Registry values | Yes: the file manager saves on exit | `app.7zip.history` | `regkey` `values` + `delete` (works today) | S21-S23 |
| WinRAR | `HKCU\Software\WinRAR\ArcHistory`, `HKCU\Software\WinRAR\DialogEditHistory\*`; or `WinRAR.ini` | Registry keys, or INI | Yes | `app.winrar.history` | `regkey` (works); INI mode **GAP** | C18-C20 |
| PeaZip | `conf.txt` sections `[save history of recent archives]`, `[save history of recent directories]`, `[search history]`, `[last output path]`, `[last successful extraction path]` | Positional text | Yes | none; point to "Reset history" | **refuse** (positional format) | S24 |
| Bandizip | Not found | ? | ? | none | open question | S25 |
| PuTTY | `HKCU\Software\SimonTatham\PuTTY\Jumplist`, value `Recent sessions` | `REG_MULTI_SZ` | Skip while it runs | `app.putty.history` | `regkey` `delete` (works today) | S26, S27 |
| WinSCP | `HKCU\Software\Martin Prikryl\WinSCP 2\Configuration\History`, `\HistoryParams`, `\CDCache`; values `JumpList`, `JumpListWorkspaces`; or `WinSCP.ini` | Registry keys and values, or INI | Yes | `app.winscp.history` | `regkey` (works); INI mode **GAP** | S28-S30 |
| FileZilla | `%APPDATA%\FileZilla\recentservers.xml` | Whole XML file | Skip while it runs | `app.filezilla.recent` | `files` (works today) | S31, S32 |
| mRemoteNG | Nothing persisted (quick-connect history is in memory only) | - | - | none | - | S33 |
| RDCMan | `%LOCALAPPDATA%\Microsoft\Remote Desktop Connection Manager\RDCMan.settings` (`FilesToOpen`; the Recent group) | XML | Yes | none | **GAP**: element names unknown | S34, C22 |
| mstsc | Already covered by `log.rdp` (plus `exp.rdpcache`, `exp.jumplists`) | Registry, file | - | existing | - | MEASURED |
| Everything | `%APPDATA%\Everything\Search History.csv`, `Run History.csv` (1.5: `-1.5a` suffix) | Whole CSV files | Yes: written when the window closes | `app.everything.history` | `files` (works today) | S35-S37, C23 |
| Total Commander | `wincmd.ini` sections `[LeftHistory]`, `[RightHistory]`, `[Command line history]`, `[SearchName]`, `[SearchIn]`, `[SearchText]` | INI sections | Yes: saved on exit | `app.totalcmd.history` | **GAP**: `inisection` | C24 |

## 1. Classes, tags and Fettle's actions

**Classes.**
- **History**: a list the app builds from use (recent files, recent connections, search terms). Clearing it loses only convenience.
- **Data, refuse**: unsaved buffers, backups, saved sites and sessions (often with credentials), bookmarks and favourites, licences, host keys.
- **State**: what reopens at start (open windows, last folder per panel). Clearing it is harmless but is not what users call "history"; noted per app.

**Evidence tags** follow `docs\research\03-app-caches-everyday.md` section 1:
- `[VERIFIED: Sn]`: the vendor's own docs, source code or blog.
- `[COMMUNITY: Cn]`: forums, Q&A, forensic blogs, winapp2.
- `[MEASURED]`: a read-only probe on the test PC. "Bundled code" means the shipped JavaScript of the VS Code build installed here.
- `[INFERENCE]` and `[ASSUMPTION]`: as in note 03.

**What Fettle can express today** [MEASURED: Fettle.ps1]:
- `files` (dispatcher line 5930): deletes files that match `patterns` under a `path` with `%TOKENS%` and wildcard folder segments. Available tokens include `%APPDATA%`, `%LOCALAPPDATA%`, `%USERPROFILE%` and `%DOCUMENTS%` (`Get-FettleTokenMap`, line 2565). Files are deleted with no per-file backup [INFERENCE: the step list of `Invoke-FettleFilesInRoot` at 2808 has no backup step].
- `regkey` (line 3467) has four modes: `delete` (the key and its tree), `clear` (all values, keep subkeys), `values` (named values) and `subkeys`. Each run exports the key with `reg.exe` first and journals it, so `-Restore` can bring it back (`Backup-FettleRegKey`, line 3440). **To delete named values, use `regkey` with mode `values`.** The `regvalue` action only writes a value.
- `closeApps` (lines 5915-5923): matches by process name in Fettle's own session (`Get-FettleSessionProcesses`, line 4181). If the app runs and "Close running apps" is off, the item is skipped. If the option is on, Fettle calls `CloseMainWindow`, waits 2 s, then kills what is left. Name-only matching cannot tell the packaged Notepad (`Notepad\Notepad.exe`) from classic `notepad.exe`, or the packaged Paint (`PaintApp\mspaint.exe`) from the old `mspaint.exe` [MEASURED: package manifests].
- `handler` (line 7383) runs a named PowerShell function. `Invoke-FettleHandler_HostsReset` (line 7966) is the only in-place file edit: it copies the file into the run folder, journals `{type='file'; original; backup; sha256}`, then rewrites the file. The restore validator (`Test-FettleJournalEntry`, line 5590) accepts a `file` entry only for the hosts file or a `.lnk` (line 5659). Any new file-editing action needs that validator widened.
- `detect` types: `path`, `regkey`, `regvalue`, `appx`, `capability`, `feature`, `win32`, `service` and `bitlocker` (`Test-FettleDetect`, line 4776).

## 2. Measured on this PC

| App | State on the test PC |
|---|---|
| Notepad (Store) | Installed, `Microsoft.WindowsNotepad` 11.2609.11.0, full trust, executable `Notepad\Notepad.exe`. Never run: `LocalState` is empty, with no `TabState` or `WindowState`. `Settings\settings.dat` is 8,192 bytes. `SystemAppData\Helium` holds `User.dat` and `UserClasses.dat` (8,192 bytes each) with their `.LOG1` and `.LOG2` files. |
| Paint (Store) | Installed, `Microsoft.Paint` 11.2609.441.0, full trust, executable `PaintApp\mspaint.exe`. Never run: `LocalState` is empty, `SystemAppData` is empty (no `Helium` hive yet), and `settings.dat` is 8,192 bytes. There is no classic `%WINDIR%\System32\mspaint.exe`. |
| Snipping Tool | Installed, `Microsoft.ScreenSketch` 11.2610.23.0, full trust, `SnippingTool\SnippingTool.exe`. `TempState` is empty, with no `Snips` or `Recordings`. |
| Classic Notepad | `notepad.exe` is present in `%WINDIR%` and `%WINDIR%\System32`. `HKCU\Software\Microsoft\Notepad` is absent. |
| VS Code | Installed per user, "Microsoft Visual Studio Code (User)" 1.149.0, in `%LOCALAPPDATA%\Programs\Microsoft VS Code\<hash>`. Never run: `%APPDATA%\Code`, `%USERPROFILE%\.vscode` and `%USERPROFILE%\.vscode-shared` are absent. The package `Microsoft.VisualStudioCode` (1.0.149.0) exists. The install folder holds `appx\code_x64.appx` and `code_explorer_command_x64.dll`, so it is the Explorer context-menu package, not a Store build [INFERENCE]. |
| Packaged-app picker data | `HKCU\Software\Classes\Local Settings\Software\Microsoft\Windows\CurrentVersion\AppModel\SystemAppData\<package>` exists for all three inbox apps, with subkeys `PSR`, `Schemas`, `SplashScreen` (Notepad also `HAM`). No package had file-picker history yet. |
| RDP client | `mstsc.exe` is present. `HKCU\Software\Microsoft\Terminal Server Client` has 0 values and one subkey, `DefaultPrinter`. `Default`, `Servers` and `LocalDevices` are absent, as are `Documents\Default.rdp` and the bitmap cache folder. |
| Notepad++, Sublime Text, Visual Studio, JetBrains, 7-Zip, WinRAR, PeaZip, Bandizip, PuTTY, WinSCP, FileZilla, mRemoteNG, RDCMan, Everything, Total Commander | **Not installed.** No Uninstall entry matched, and none of their per-user folders or HKCU keys exist. |
| Running | None of the apps in scope was running. |

Because only the inbox apps and an unused VS Code are present, the paths for every other app come from vendor source or documentation, and the item proposals are **untested on a real profile**. Testing them on the dev mirror with seeded profiles comes first (Open questions).

## 3. Apps

### 3.1 Notepad (Store app, `Microsoft.WindowsNotepad`)

Notepad has had a File-menu recent list since version 11.2501.29.0. "Recent list can be cleared at any time" and can be turned off in app settings [VERIFIED: S6]. Since 11.2307.22.0 it keeps open tabs, "along with unsaved content", between runs. A setting turns this off [VERIFIED: S7].

**Recent list (history).**

| Item | Where | Format | Class | Evidence |
|---|---|---|---|---|
| Recent files | `%LOCALAPPDATA%\Packages\Microsoft.WindowsNotepad_8wekyb3d8bbwe\Settings\settings.dat`, value `RecentFiles` | Application hive. The value uses a packaged-settings type (`0x5f5e10c`) holding a comma-separated list of full paths, newest first. It keeps the last 10 **closed** files and is updated when a file is closed, not at exit | History | COMMUNITY: C1 |
| On/off switch | Same hive, `RecentFilesEnabled` (0 or 1), and `RecentFilesFirstLoad` | Packaged-settings type `0x5f5e10b` | Setting, keep | COMMUNITY: C1 |
| Open/Save dialog MRU for Notepad | `...\SystemAppData\Helium\User.dat`, under `Software\Microsoft\Windows\CurrentVersion\Explorer\ComDlg32` | Private hive. Windows copies a packaged desktop app's HKCU writes to a private per-user, per-app location [VERIFIED: S40] | History | COMMUNITY: C2 |
| Shellbags written by Notepad's dialogs | `...\SystemAppData\Helium\UserClasses.dat` | Private hive | History (forensic) | COMMUNITY: C2 |

- Close first: yes. One forum user reports that the app holds `settings.dat` locked while it runs [COMMUNITY: C26]. The process is named `Notepad`, the same as classic Notepad, so the owner check must match the image path under `%PROGRAMFILES%\WindowsApps\Microsoft.WindowsNotepad_*` [MEASURED: manifest; INFERENCE].
- The app's own control: File > Recent, then clear the list, or switch Recent files off in Settings [VERIFIED: S6]. The exact labels are not stated in the source.
- Fettle today: nothing reaches `settings.dat`. `exp.dialogmru` clears the real `HKCU\...\ComDlg32` only, so Notepad's virtualized copy survives [INFERENCE: S40, C2].

**Tab and session state (data, refuse).**

| Item | Where | Class | Evidence |
|---|---|---|---|
| One file per tab, holding the text of unsaved tabs and the path of saved ones | `%LOCALAPPDATA%\Packages\Microsoft.WindowsNotepad_8wekyb3d8bbwe\LocalState\TabState\<GUID>.bin` (plus `<GUID>.0.bin`, `.1.bin` and transient `.tmp` files) | **Data, refuse**: unsaved user text | VERIFIED: S7 (unsaved content kept); COMMUNITY: C3, C4, C5 |
| Window size, position, tab order, active tab | `...\LocalState\WindowState\*.bin` | **State, refuse**: deleting it while TabState stays can orphan tabs | COMMUNITY: C3 |

- The tab state is separate from the recent list. A history item must never touch `LocalState`.
- The supported way to stop it: Notepad Settings, then choose to start a new session and discard unsaved changes [VERIFIED: S7 says it can be turned off; the label is from C6 and not verified].
- **Concern:** `bloat.ms.windowsnotepad` (catalog line 10316, moderate, off) removes the package. Package removal deletes the package's app data, and with it any unsaved tabs [INFERENCE: S40 "deleted only when the app is removed entirely"]. Its description should say so.
- **Concern:** winapp2's `Windows Notepad *` entry deletes the `*.bin` files under `LocalState\*State`, that is the unsaved tabs [MEASURED: entry read; COMMUNITY: C25]. C4 reports cleaners doing exactly this.

**Proposed item.** `app.notepad.recent`: delete the value `RecentFiles` in the app hive. Leave `RecentFilesEnabled`, so the user's choice stays, and never touch `LocalState`. Optionally delete the `ComDlg32` subkeys `OpenSavePidlMRU` and `LastVisitedPidlMRU` in `Helium\User.dat`.
- Risk: low.
- Owner: `Notepad` at the packaged image path. Use `requireClosed` (section 4.6).
- Detect: `appx` `Microsoft.WindowsNotepad`.
- Action: **GAP**, new `apphive` (4.3). The registry path of `RecentFiles` inside the hive (root or a `LocalState` key) is not stated in C1 (Open questions).

### 3.2 Paint (Store app, `Microsoft.Paint`)

| Item | Where | Format | Class | Evidence |
|---|---|---|---|---|
| Recent files | `%LOCALAPPDATA%\Packages\Microsoft.Paint_8wekyb3d8bbwe\SystemAppData\Helium\User.dat`, key `Software\Microsoft\Windows\CurrentVersion\Applets\Paint\Recent File List` (values `File1`...) | Private registry hive (the same key layout classic Paint used in the real HKCU) | History | COMMUNITY: C7 (search extract; page refused fetch), C8; VERIFIED: S40 (HKCU writes of packaged desktop apps are copy-on-write to a private location) |
| Open/Save dialog MRU | Same hive, `...\Explorer\ComDlg32` | Private hive | History | INFERENCE: same mechanism as Notepad (C2) |
| App settings | `...\Settings\settings.dat` | App hive | Setting | MEASURED (file present) |

- Version difference: classic Paint wrote the list to the real `HKCU\Software\Microsoft\Windows\CurrentVersion\Applets\Paint\Recent File List`, which `exp.applets` deletes (catalog line 10486). The Store Paint is a full-trust packaged `mspaint.exe` [MEASURED: manifest], so its writes land in the private hive. This build has no classic `mspaint.exe` [MEASURED]. `exp.applets`' Paint action therefore only matters on Windows 10 and older Windows 11 builds [INFERENCE].
- Close first: yes. The process is named `mspaint`, like the classic one, so match the packaged image path.
- The app's own control: none found (Open questions). A 2021 forum workaround deletes the whole `Helium` folder, which also loses every other virtualized setting [COMMUNITY: C8]. Do not copy it.
- **Proposed item.** `app.paint.recent`: delete the key `Recent File List` inside `Helium\User.dat`.
  - Risk: low.
  - Owner: `mspaint` at the packaged path.
  - Detect: `appx` `Microsoft.Paint`.
  - Action: **GAP**, `apphive` (4.3).
- On this PC the hive does not exist yet [MEASURED], so the action must treat a missing hive as "nothing to do".

### 3.3 Snipping Tool (`Microsoft.ScreenSketch`)

- No recent-captures or recent-files list was found in Microsoft's posts or the community sources [INFERENCE: S6 lists the 2025 Snipping Tool changes and none is a history list]. Treat this as an open question, not a fact.
- Captures are saved to `Pictures\Screenshots` when "automatically save" is on. Recordings have their own auto-save toggle [COMMUNITY: C10, Microsoft Q&A; some answers there are machine-written].
- Copies of captures and recordings sit in `%LOCALAPPDATA%\Packages\Microsoft.ScreenSketch_8wekyb3d8bbwe\TempState\Snips` and `TempState\Recordings`. Q&A answers point users to `TempState\Recordings` to recover recordings that were never saved [COMMUNITY: C9]. When auto-save is off or failed, these can be **the only copy**.

| Item | Class | Fettle |
|---|---|---|
| `Pictures\Screenshots`, `Videos\Screen Recordings` | **Data, refuse** | not touched |
| `TempState\Snips`, `TempState\Recordings` | **Data, refuse** (possibly the only copy) | **Reached by `sys.temp.appx`**: catalog line 10112, risk "safe", **default on**, deletes `%LOCALAPPDATA%\Packages\*\TempState\*` recursively with the age option [MEASURED: catalog]. It cites Microsoft's statement that temporary app data works like a cache. Recommend an `exclude` for `Microsoft.ScreenSketch_8wekyb3d8bbwe` until the age option is shown to protect a fresh recording, or Microsoft confirms the folder is disposable |
| winapp2 `Windows Snipping Tool *` | Deletes the package's `TempState` and `LocalCache` recursively [MEASURED: entry read; COMMUNITY: C25] | Add to the importer deny list |

No history item is proposed.

### 3.4 Notepad++

Settings folder: the "user path" [VERIFIED: S10, `NppParameters::load`].
- **Portable**: the folder of `notepad++.exe` when a `doLocalConf.xml` sits beside it, unless the exe is directly in Program Files. In that case the file is ignored.
- **Installed**: `%APPDATA%\Notepad++`.
- **Cloud**: if `<that folder>\cloud\choice` exists and contains an existing folder path (UTF-8), the user path becomes that folder, and `config.xml` lives there.
- **Command line**: `-settingsDir=<folder>` overrides all of the above.
- `session.xml` "should never be on cloud". It stays in the local folder unless `-settingsDir` is used.

**History in `config.xml`** (root `NotepadPlus`) [VERIFIED: S10, the writers at `writeHistory`, `writeFindHistory` and the `openSaveDir` writer]:

| List | XML | Keep | Evidence |
|---|---|---|---|
| Recent files ("Recent Files History"; the list tracks recently **closed** files [VERIFIED: S16]) | `/NotepadPlus/History/File/@filename`, one `File` element per entry | The `History` element and its attributes `nbMaxFile`, `inSubMenu`, `customLength` (settings) | VERIFIED: S10 |
| Find, Replace, Find in Files folders, Filters | `/NotepadPlus/FindHistory/Path/@name`, `.../Filter/@name`, `.../Find/@name`, `.../Replace/@name` | The `FindHistory` element and its attributes: `nbMaxFindHistoryPath/Filter/Find/Replace`, `matchWord`, `matchCase`, `wrap`, `searchMode`, `transparency` and others are **search settings** | VERIFIED: S10 (`writeFindHistory` clears and rewrites the element) |
| Last folder of the Open/Save dialog | `/NotepadPlus/GUIConfigs/GUIConfig[@name="openSaveDir"]/@lastUsedDirPath` | The other attributes `value` and `defaultDirPath` (settings) | VERIFIED: S10 |

- **Rewritten on exit**: on `WM_CLOSE`, Notepad++ calls `saveFindHistory()`, then `_lastRecentFileList.saveLRFL()`, then `saveConfig_xml()` [VERIFIED: S11, `NppBigSwitch.cpp` around line 3073]. The manual says `config.xml` "may be overwritten by Notepad++ on exit", so edit it with all instances closed [VERIFIED: S15]. The process is `notepad++`.
- The app's own controls:
  - File menu: **Empty Recent Files List** (command `IDM_CLEAN_RECENT_FILE_LIST`) [VERIFIED: S12, S13].
  - Settings > Preferences > **Recent Files History** > "Max. number of entries" [VERIFIED: S12, S16]. Whether 0 turns the list off is not stated [VERIFIED: S16 is silent; S10 clamps the range at 0].
  - No menu clears the find history [INFERENCE: S12 has no such string]. The `nbMaxFindHistory*` attributes cap it.

**Data, refuse.**

| Item | Why |
|---|---|
| `session.xml` (in the local user path) | The open files with positions, and links to backup copies of unsaved buffers. Overwritten on exit when "Remember current session for next launch" is on [VERIFIED: S15] |
| `<user path>\backup\` | Session snapshots of unsaved and untitled buffers [VERIFIED: S14 (`getUserPath() + "\backup\"`), S16 (default `%AppData%\Notepad++\backup\`)] |
| `nppBackup\` folders beside edited files, or a custom backup folder | Backup-on-save copies [VERIFIED: S14, `NppIO.cpp`] |
| `shortcuts.xml`, `contextMenu.xml`, `stylers.xml`, `langs.xml`, `userDefineLang*.xml`, `plugins\Config\*` | Settings and plugin data. Plugin data can include, for example, FTP plugin profiles [ASSUMPTION] |
| `config.xml` as a whole file | All preferences |

- winapp2 has entries that delete the backup folder and `session.xml` (`Notepad++ - Backups & Unsaved Files *`, `Notepad++ - Session *`). Both are data, so add them to the deny list [MEASURED: entries read; COMMUNITY: C25].
- Version notes: current source reads and writes XML through an `NppXml` wrapper. The element names are the same strings older releases used [ASSUMPTION: names not compared with old releases]. Cloud mode and `-settingsDir` exist only in releases that have that code [ASSUMPTION: version numbers not checked].

**Proposed item.** `app.notepadpp.history`.
- What it does: remove all `File` children of `History`; remove the `Path`, `Filter`, `Find` and `Replace` children of `FindHistory`; set `lastUsedDirPath` to `""`.
- Risk: low.
- Owner: `notepad++`, `requireClosed`. Never kill it: it may hold unsaved buffers.
- Detect: `path` `%APPDATA%\Notepad++\config.xml`, or `win32` `^Notepad\+\+`.
- In v1, handle only `%APPDATA%\Notepad++\config.xml`, and report (do not edit) when `cloud\choice` exists. Fettle cannot read a path out of a file without a handler.
- Action: **GAP**, `xmlnode` (4.1).

### 3.5 Visual Studio Code

The shipped code of the build on this PC (1.149.0) was read, because the source changes often.

| Storage | File | Scope constant | Evidence |
|---|---|---|---|
| Application shared | `%USERPROFILE%\.vscode-shared\sharedStorage\state.vscdb`. Portable: `<VS Code folder>\data\shared-data\sharedStorage\state.vscdb`. Command line: `--shared-data-dir` | `APPLICATION_SHARED = -2`, "shared across VS Code and Sessions app" | MEASURED: `appSharedDataHome` returns `userHome` + `sharedDataFolderName` `.vscode-shared`, or `<portable>\shared-data`; VERIFIED: S1, S3 (`sharedStorage` folder, file `state.vscdb` from S2) |
| Application | `%APPDATA%\Code\User\globalStorage\state.vscdb` (portable: `data\user-data\User\globalStorage\state.vscdb`) | `APPLICATION = -1` | VERIFIED: S2 (default profile's `globalStorageHome` + `state.vscdb`), S5 (portable `data\user-data`) |
| Profile | `%APPDATA%\Code\User\profiles\<id>\globalStorage\state.vscdb` | `PROFILE = 0` | VERIFIED: S2; path INFERENCE |
| Workspace | `%APPDATA%\Code\User\workspaceStorage\<workspace id>\state.vscdb` | `WORKSPACE = 1` | VERIFIED: S2 |

Every database has one table: `ItemTable (key TEXT UNIQUE ON CONFLICT REPLACE, value BLOB)` [MEASURED: bundled code].

**History keys** [MEASURED: bundled code, the constant names and the scope argument of each store call; VERIFIED: S4 for the recent list]:

| Key | Scope | Holds | App's own clear |
|---|---|---|---|
| `history.recentlyOpenedPathsList` | Application shared (-2), machine target. Up to 500 entries | Recent folders, workspaces and files (JSON with `workspaces` and `files`) | **File > Open Recent > More > Clear Recently Opened** (`workbench.action.clearRecentFiles`). It saves an empty list and, outside portable mode, calls `app.clearRecentDocuments()` [VERIFIED: S4] |
| `history.entries`, `history.entries.folders`, `history.entries.saved`, `history.entries.putAway` | Workspace (1) and profile (0) | Editor navigation history, up to 200 | Clear Editor History (`workbench.action.clearEditorHistory`) |
| `workbench.find.history`, `workbench.replace.history` | Workspace (1) | Find widget history | Setting `editor.find.history` (`never` / `workspace`), and `editor.find.replaceHistory` |
| `workbench.search.history` | Workspace (1) | Search view history | Search: Clear Search History (`search.action.clearHistory`) |
| `commandPalette.mru.cache`, `commandPalette.mru.counter` | Profile (0) | Recently used commands | Clear Command History (`workbench.action.clearCommandHistory`). Setting `workbench.commandPalette.history` (0 turns it off) |
| `terminal.history.entries.<key>`, `terminal.history.timestamp.<key>` | Application (-1) | Shell command and folder history | Terminal: Clear Previous Session History (`workbench.action.terminal.clearPreviousSessionHistory`). Setting `terminal.integrated.shellIntegration.history` |
| `settingsEditor2.searchHistory`, `workbench.action.url.openUrl.lastInput` | (not checked) | Settings search, last URL | - |

- **Version difference (important):** in 1.149 the recent list is written with the shared scope. The shared storage is built with the local application storage "as fallback for transparent migration of keys from APPLICATION to APPLICATION_SHARED scope" [VERIFIED: S3]. A profile used with an older build may therefore hold the list in the old `globalStorage` database too. Deleting it only in the new database would bring the old list back through the fallback [INFERENCE]. This is a further reason to use VS Code's own command.
- Windows side: the recent list feeds the taskbar jump list (`app.setJumpList`) and Windows recent documents (`app.addRecentDocument` for files) [VERIFIED: S4]. Fettle's `exp.jumplists` and recent-items cleaning reach those [INFERENCE].
- Close first: yes. Process `Code` (Insiders: `Code - Insiders`).

**Data, refuse.**

| Item | Why |
|---|---|
| `%APPDATA%\Code\Backups` | Hot-exit copies of unsaved editors [MEASURED: `backupHome` = `<userData>\Backups`] |
| `%APPDATA%\Code\User\History` | Local History (file snapshots) [MEASURED: `localHistoryHome`] |
| Any `state.vscdb` as a whole | Extension global state and secrets, UI state |
| `globalStorage\storage.json` | Window state, profile associations [MEASURED: `stateResource`] |
| `workspaceStorage` | Per-workspace state, extension storage |

- winapp2's `Microsoft VS Code *` deletes `Local Storage`, which note 03 classes as data [MEASURED: entry read; COMMUNITY: C25].

**Proposal.** No item. **GAP: SQLite**. Fettle has no SQLite library, and a delete in the wrong database is undone by the fallback. Show the pointer text instead (4.7):
- File > Open Recent > More > Clear Recently Opened.
- Command Palette > Clear Editor History.
- Search: Clear Search History.
- Clear Command History.

### 3.6 Sublime Text

- Data folder: `%APPDATA%\Sublime Text` (Sublime Text 4), or `%APPDATA%\Sublime Text 3` [VERIFIED: S17]. Cache: `%LOCALAPPDATA%\Sublime Text` [VERIFIED: S17]. The licence is in `...\Local` [VERIFIED: S18]. The portable layout (a `Data` folder beside the exe) is not documented in the pages read [ASSUMPTION].
- History: `...\Local\Session.sublime_session`, JSON, overwritten on exit [COMMUNITY: C11].

| JSON key | Holds | Evidence |
|---|---|---|
| `folder_history` | Recent folders | COMMUNITY: C12 |
| `workspaces.recent_workspaces` | Recent projects and workspaces | COMMUNITY: C12 |
| `settings.new_window_settings.file_history` | Recent files for new windows | COMMUNITY: C12 |
| `windows[].file_history` | Recent files per window | COMMUNITY: C12 |
| `find_state`, `find_in_files`, `incremental_find` (child arrays such as `find_history`, `replace_history`, `where_history`) | Find, replace and "where" history | COMMUNITY: C11 search extract names the parent keys; child names are ASSUMPTION |
| `windows[].buffers[]` (unsaved contents) | **Data, refuse**: unsaved buffer text lives in this file | COMMUNITY: C13 |

- The app's own control: **File > Open Recent > Clear Items**, and **Project > Open Recent > Clear Items** [COMMUNITY: C14]. The setting `update_system_recent_files` stops updates to the Windows recent list [COMMUNITY: C14].
- Close first: yes. Process `sublime_text`.
- Refuse: `Session.sublime_session` as a whole file (unsaved buffers), `Auto Save Session.sublime_session` if present [ASSUMPTION: name], `License.sublime_license`, `Packages\User` (settings), project `.sublime-workspace` files. winapp2's `Sublime Text Session *` deletes the ST3 session file, and `Sublime Text Backups *` deletes the ST3 `Backup` folder: deny both [MEASURED: entries read; COMMUNITY: C25].
- **Proposal.** `app.sublime.history`, **deferred**. It would empty the arrays above with a span-based JSON editor (4.4).
  - Risk: moderate (the same file holds unsaved buffers).
  - Owner: `sublime_text`, `requireClosed`.
  - Action: **GAP** (`jsonkey`). Refuse in v1 and show the pointer text.

### 3.7 Visual Studio (devenv)

- Since Visual Studio 2017, the per-user registry key `HKCU\Software\Microsoft\VisualStudio\<version>` is redirected into a private hive, `[VSAPPDATA]\privateregistry.bin`, loaded with `RegLoadAppKey` [VERIFIED: S8]. On Windows, `[VSAPPDATA]` is `%LOCALAPPDATA%\Microsoft\VisualStudio\<major>.0_<instance id>` [COMMUNITY: C15 shows `16.0_<id>`].
- Microsoft recommends the External Settings Manager "rather than reading/writing directly" [VERIFIED: S8].

| List | Where | Format | Evidence |
|---|---|---|---|
| File and project MRU (File > Recent Files / Recent Projects and Solutions) | `privateregistry.bin`, key `Software\Microsoft\VisualStudio\<ver>_<id>\MRUItems\{category GUID}` | Private hive | COMMUNITY: C15 |
| Start window "Open recent" list | `%LOCALAPPDATA%\Microsoft\VisualStudio\<ver>_<id>\ApplicationPrivateSettings.xml`, collection `CodeContainers.Offline` (JSON in the value) | XML wrapping JSON | COMMUNITY: C15 (Microsoft agent's answer: the `.bin` "reads" this file at startup) |
| Count | Tools > Options > Environment > General > "Items shown in recently used file lists", 1 to 24 (default 10). It cannot be set to 0 | Setting | VERIFIED: S9 |

- Version difference: Visual Studio 2015 and older kept `MRUItems` (and earlier `FileMRUList` / `ProjectMRUList`) in the real HKCU [COMMUNITY: search extracts behind C15; not checked]. Versions 2017 to 2026 use the private hive [VERIFIED: S8 for 2017; ASSUMPTION for later versions].
- Close first: yes. Process `devenv`. The `.bin` is loaded by the running IDE [VERIFIED: S8].
- Refuse: `privateregistry.bin` and `ApplicationPrivateSettings.xml` as whole files (all IDE settings), `Documents\Visual Studio <ver>\Backup Files` (AutoRecover; winapp2's `Microsoft Visual Studio Backups *` deletes it [MEASURED: entry read]), and each solution's `.vs` folder (`.suo` user options).
- **Proposal.** None in v1. Two formats, one of them JSON inside XML, and Microsoft's advice against direct access. Pointer text: on the start window, right-click an entry > Remove from list [ASSUMPTION: label]; lower the list size in Options. **GAP** (`apphive` + XML/JSON).

### 3.8 JetBrains IDEs (IntelliJ IDEA, PyCharm, WebStorm, Rider and others)

- Configuration folder: `%APPDATA%\JetBrains\<product><version>` (for example `IntelliJIdea2026.3`). It can be moved with `idea.config.path` in `idea.properties` [VERIFIED: S20].
- Before 2020.1, the IDEs used `%USERPROFILE%\.<Product><version>\config` [ASSUMPTION: S20 does not cover it; winapp2's old JetBrains entries use that layout, MEASURED].

| List | Where | Format | Evidence |
|---|---|---|---|
| Recent projects | `<config>\options\recentProjects.xml`, component `RecentProjectsManager` | XML file of its own, `RoamingType.DISABLED` | VERIFIED: S19 (`@State(name = "RecentProjectsManager", storages = [Storage(value = "recentProjects.xml", ...)])`) |
| Fields in it | `additionalInfo` (per-project entries), `lastOpenedProject`, `lastProjectLocation`, `groups` (**user-made project groups**), `forceReopenProjects`, `pid` | | VERIFIED: S19 (fields read in code) |
| Rider recent solutions | `<config>\options\recentSolutions.xml` | XML | COMMUNITY: C16 (user reports) |
| Find in Files history | Project-level `.idea\workspace.xml`, component `FindInProjectRecents` | XML in the user's project | COMMUNITY: C17; **out of scope** (Fettle must not edit project folders) |

- Close first: yes. The state is saved on project open and close and at app exit [VERIFIED: S19 shows updates in `projectOpened`, `projectClosed` and `appClosing`].
- Processes: `idea64`, `pycharm64`, `webstorm64`, `rider64`, `clion64`, `goland64`, `phpstorm64`, `rubymine64`, `datagrip64`, `rustrover64` [ASSUMPTION: list not checked].
- The app's own control: Welcome screen > right-click a project > Remove from Recent Projects [ASSUMPTION: label]. Rider: "you can remove entries" from its history [COMMUNITY: C16 cites Rider help].
- **Proposed item.** `app.jetbrains.recent`: `files` on path `%APPDATA%\JetBrains\*\options`, patterns `recentProjects.xml` and `recentSolutions.xml`, not recursive.
  - Risk: **moderate**. It also removes user-made project groups and "reopen last project" state. Say so in the description.
  - Owner: the processes above, `requireClosed`.
  - Detect: `path` `%APPDATA%\JetBrains\*\options\recentProjects.xml`.
  - Works today. A v2 could use `xmlnode` to remove only the `additionalInfo`, `lastOpenedProject` and `lastProjectLocation` options and keep `groups`.
- Refuse: `%LOCALAPPDATA%\JetBrains\<product><version>` holds caches and **Local History** (user data). winapp2's old JetBrains entries delete a `LocalHistory` folder [MEASURED: entry read].

### 3.9 7-Zip

All values are under `HKCU\Software\7-Zip` [VERIFIED: S21, S22]:

| Key | Value | Holds | Class |
|---|---|---|---|
| `FM` | `FolderHistory` | File-manager folder history (Alt+F12 list) | History |
| `FM` | `CopyHistory` | Copy/Move destination history | History |
| `FM` | `PanelPath0`, `PanelPath1` | Last folder per panel (name built as `PanelPath` + panel index) | History / state |
| `FM` | `FolderShortcuts` | **Favorites** (Ctrl+Alt+digit folder shortcuts) | **Data, refuse** |
| `Compression` | `ArcHistory` | Archive names typed in Add to Archive | History |
| `Extraction` | `PathHistory` | Extraction destinations | History |
| `FM`, `Compression`, `Extraction`, `Options` (other values) | Settings | Settings, keep |

- **Version difference:** before writing `ArcHistory` and `PathHistory` as values, the code calls `RecurseDeleteKey` on a **subkey** of the same name. Older releases stored them as subkeys [VERIFIED: S21; INFERENCE on history]. Clean both forms.
- Close first: yes. `CApp::Save` writes `FolderHistory`, `FolderShortcuts` and `PanelPath<n>` when the file manager closes [VERIFIED: S23]. Processes: `7zFM` (file manager) and `7zG` (dialogs). The dialogs write `ArcHistory` and `PathHistory` when they finish [INFERENCE: S21].
- The app's own control: View > Folders History (Alt+F12) allows deleting entries with Del [VERIFIED: S23, `DeleteIsAllowed = true`]. No control clears the archive and path histories, and none turns history off [INFERENCE: none found in S21-S23].
- No portable or Store build keeps settings elsewhere [ASSUMPTION: 7-Zip has no settings file].
- winapp2's `7-Zip *` covers the same values, plus `HKU\.DEFAULT` [MEASURED: entry names read].
- **Proposed item.** `app.7zip.history`:
  - `regkey` `values` on `HKCU\Software\7-Zip\FM`, names `FolderHistory`, `CopyHistory`, `PanelPath0`, `PanelPath1`;
  - `regkey` `values` on `...\Compression`, name `ArcHistory`;
  - `regkey` `values` on `...\Extraction`, name `PathHistory`;
  - `regkey` `delete` on `...\Compression\ArcHistory` and `...\Extraction\PathHistory` (old layout).
  - Risk: low. Owner: `7zFM`, `7zG`, `requireClosed` (or `closeApps` until 4.6 exists).
  - Detect: `regkey` `HKCU\Software\7-Zip`. **Works today.**

### 3.10 WinRAR (closed source)

| Item | Where | Class | Evidence |
|---|---|---|---|
| Recent archives (File menu) | `HKCU\Software\WinRAR\ArcHistory`, numbered `REG_SZ` values | History | COMMUNITY: C20 ("rough notes") |
| Dialog field histories (archive name, extraction path, and other fields) | `HKCU\Software\WinRAR\DialogEditHistory\<field>` (for example `ArcName`, `ExtrPath`) | History | COMMUNITY: C20 |
| Windows recent documents | "Keep archives history" also adds archives to the Windows recent documents list | History (Fettle already clears Windows recent items) | COMMUNITY: C18 (mirror of WinRAR help) |
| INI mode | `WinRAR.ini` in the WinRAR folder (checked first) or `%APPDATA%\WinRAR`. Settings go "to the file instead of the registry" and are written when WinRAR exits | INI (section layout not seen) | COMMUNITY: C19 (mirror of WinRAR help) |
| `rarreg.key`, themes, the rest of `HKCU\Software\WinRAR` | Licence and settings | **Refuse** | INFERENCE |

- The app's own control: Options > Settings > General > History: **"Keep archives history"** and **"Allow history in dialogs"** (turn either off) [COMMUNITY: C18]. No "clear" button is documented in the help pages read.
- Close first: yes, because INI mode writes at exit [COMMUNITY: C19]. For registry mode the timing is not documented. Process `WinRAR`.
- winapp2's `WinRAR *` deletes `DialogEditHistory` but not `ArcHistory`. It also deletes the `WinRAR SFX` key [MEASURED: entry read]. That key's role was not checked (Open questions).
- **Proposed item.** `app.winrar.history`: `regkey` `delete` `HKCU\Software\WinRAR\ArcHistory` and `regkey` `delete` `HKCU\Software\WinRAR\DialogEditHistory`.
  - Risk: low. Owner: `WinRAR`, `requireClosed`.
  - Detect: `regkey` `HKCU\Software\WinRAR`. **Works today** in registry mode.
  - INI mode: **GAP** (`inisection`). Detect `WinRAR.ini` and report until then.

### 3.11 PeaZip (open source, version 11.5 read)

- Settings folder: if `<res folder>\portable` exists, `<res folder>\conf\`. Otherwise `%APPDATA%\PeaZip\` (Windows special folder, with an `APPDATA` variable fallback). If that folder cannot be used, it falls back to `res\conf\` [VERIFIED: S24].
- Files: `conf.txt`, a copy `conf-lastgood.txt` (which also holds the history), and `bookmarks.txt` [VERIFIED: S24].

| `conf.txt` section | Holds | Evidence |
|---|---|---|
| `[save history of recent archives]` | The `savehistory` flag, then 8 recent archive lines | VERIFIED: S24 |
| `[save history of recent directories]` | 8 recent folder lines | VERIFIED: S24 |
| `[search history]` | 8 lines (written empty when `savehistory` = 0) | VERIFIED: S24 |
| `[last output path]`, `[last successful extraction path]` | One path each (blank when `savehistory` = 0) | VERIFIED: S24 |
| `[recently used custom executables]` | Custom tool command lines | Setting-like, keep |
| `bookmarks.txt` | Bookmarks | **Data, refuse** |

- **Format:** PeaZip reads `conf.txt` with a fixed sequence of `readln` calls (880 `readln(conf, ...)` calls in `peach.pas`). Writing blank lines when history is off keeps every value in its place [VERIFIED: S24]. Removing lines or sections shifts every later setting. **A generic INI edit must refuse this file.**
- The app's own control: Options > Settings: **"Save history data"** (on/off) and **"Reset history"** (`dohistoryreset`, which blanks the recent-archive captions and the other lists) [VERIFIED: S24]. The settings tab holding them was not identified.
- Close first: yes. Process `peazip`.
- **Proposal.** No item. Refuse, and show the pointer text. winapp2's `PeaZip *` touches no history [MEASURED: entry read].

### 3.12 Bandizip (closed source)

- Bandizip can export its settings "to a REG file", so its settings are in the registry [VERIFIED: S25]. The key (presumably `HKCU\Software\Bandizip`) and any recent-archive or recent-folder lists were not found in Bandisoft's help index [VERIFIED: S25 index lists no history topic].
- winapp2 has no Bandizip entry [MEASURED].
- **Proposal.** None. Open question: install it on the dev mirror and diff the registry before and after use.

### 3.13 PuTTY (0.83 source read)

| Item | Where | Class | Evidence |
|---|---|---|---|
| Recent sessions (jump list record) | `HKCU\Software\SimonTatham\PuTTY\Jumplist`, value `Recent sessions` | History, `REG_MULTI_SZ`, updated each time a saved session is launched | VERIFIED: S26 (`reg_jumplist_key`, `reg_jumplist_value`, `put_reg_multi_sz`) |
| Windows jump list "Recent Sessions" category | Windows' custom-destinations store | History | VERIFIED: S27 (`AppendCategory(... L"Recent Sessions" ...)`); covered by `exp.jumplists` (`CustomDestinations`) [INFERENCE] |
| Saved sessions | `HKCU\Software\SimonTatham\PuTTY\Sessions\*` | **Data, refuse** (host names, user names, settings) | VERIFIED: S26 |
| Known host keys, CAs | `...\SshHostKeys`, `...\SshHostCAs` | **Security state, refuse** | VERIFIED: S26 |
| Random seed | `putty.rnd` (or the path in `RandSeedFile`), in the user's application data folders | Not history, refuse | VERIFIED: S26 |

- The app's own control: `putty -cleanup` (`cleanup_all`) deletes the seed file, clears the jump list and **removes all of `HKCU\Software\SimonTatham\PuTTY`**, including saved sessions [VERIFIED: S26]. It is a reset, not a history clean, so Fettle must not call it.
- Close first: the value is written when a session is loaded, not at exit [VERIFIED: S26]. Skip while `putty` runs anyway.
- winapp2's `PuTTY *` has no history rule [MEASURED: entry read].
- **Proposed item.** `app.putty.history`: `regkey` `delete` `HKCU\Software\SimonTatham\PuTTY\Jumplist` (PuTTY recreates it on next use with `create_regkey`).
  - Risk: low. Owner: `putty`. Detect: `regkey` that key. **Works today.**
  - Pair it with `exp.jumplists` for the taskbar side.

### 3.14 WinSCP

- Configuration: registry `HKCU\Software\Martin Prikryl\WinSCP 2` by default for installs. The INI file `WinSCP.ini` is used if found beside the executable (checked first) or in `%APPDATA%\WinSCP.ini`. `/ini=` overrides it, and `/ini=nul` "does not save the configuration on exit" [VERIFIED: S28].
- Under the root, the configuration subkey is `Configuration` [VERIFIED: S30, `GetConfigurationSubKey` returns `L"Configuration"`].

| Item | Where (under `HKCU\Software\Martin Prikryl\WinSCP 2`) | Class | Evidence |
|---|---|---|---|
| Combo-box histories (paths, masks, commands and others; one subkey per list) | `Configuration\History\<list>` | History | VERIFIED: S30 (`CustomWinConfiguration.cpp`, `OpenSubKey(L"History")` then one subkey per list, `WriteValues`) |
| Per-list extra data | `Configuration\HistoryParams\<list>` | History | VERIFIED: S30 |
| Jump list records | Values `JumpList`, `JumpListWorkspaces` in `Configuration` (comma text) | History | VERIFIED: S30 (`WinConfiguration.cpp`, `LoadJumpList`/`SaveJumpList` after `OpenSubKey(ConfigurationSubKey)`) |
| Remote directory cache | `Configuration\CDCache` | History-like (remote folder listings). Part of WinSCP's "Caches" cleanup | VERIFIED: S30 (`GetCaches`), S29 |
| Last selected site | `LastStoredSession` value in the `Interface` block | History / state | VERIFIED: S30; exact subkey INFERENCE |
| Saved sites | `Sessions\*` | **Data, refuse** (may hold obfuscated passwords) | VERIFIED: S29, S30 |
| Host keys, CAs, TLS certificates, banners, fingerprints | `SshHostKeys`, `SshHostCAs`, certificate keys, `Configuration\Banners`, `Configuration\LastFingerprints` | **Security state, refuse** | VERIFIED: S30 (`GetCaches`) |
| Random seed file | `winscp.rnd` | Not history | VERIFIED: S29 |

- The app's own control: Tools > **Clean Up** on the Login dialog removes "General Configuration", "Sites", "Caches" (host keys **and** directory caches), the INI file, the random seed and temporary folders [VERIFIED: S29]. None of these is history only, so the pointer text should say "do not use Clean Up for history". No history-only clear was found (Open questions).
- Close first: yes. Configuration is saved on exit [VERIFIED: S28 implies; S30 `DoSave` writes "only modified" on exit]. Process `WinSCP`. WinSCP asks to "close all WinSCP sessions and instances before cleaning up" [VERIFIED: S29].
- winapp2 has no WinSCP entry [MEASURED].
- **Proposed item.** `app.winscp.history`:
  - `regkey` `delete` on `...\Configuration\History`, `...\Configuration\HistoryParams` and `...\Configuration\CDCache`;
  - `regkey` `values` on `...\Configuration`, names `JumpList`, `JumpListWorkspaces`.
  - Risk: low. Owner: `WinSCP`, `requireClosed`. Detect: `regkey` `HKCU\Software\Martin Prikryl\WinSCP 2\Configuration`. **Works today** in registry mode.
  - INI mode: **GAP**. It needs `inisection` with a wildcard on section names (`[Configuration\History\*]`) [ASSUMPTION: INI sections mirror key paths]. Refuse and report until then.

### 3.15 FileZilla (3.72.1 source read)

- Settings folder: on Windows, `%APPDATA%\FileZilla` (`FOLDERID_RoamingAppData` + `FileZilla`) [VERIFIED: S31, `fz_paths.cpp`]. `fzdefaults.xml` beside `filezilla.exe` can move it with the setting `Config Location` (absolute, relative, or with `$ENV` variables) [VERIFIED: S31, S32].

| File | Holds | Class | Evidence |
|---|---|---|---|
| `recentservers.xml` | `<RecentServers>` with up to 10 `<Server>` entries (the Quickconnect drop-down). Each entry can include the saved password | **History**, with credentials | VERIFIED: S31 (`recentserverlist.cpp`) |
| `filezilla.xml` | Settings, including `Tab data` (open tabs and their last paths, flagged sensitive) and `Sitemanager last selected` | Settings / state, keep | VERIFIED: S31 (`Options.cpp`) |
| `sitemanager.xml` | Saved sites | **Data, refuse** | INFERENCE: name |
| `bookmarks.xml` | Bookmarks | **Data, refuse** | INFERENCE: name |
| `queue.sqlite3` | Transfer queue | **Data, refuse** (SQLite) | VERIFIED: S31 (`queue_storage.cpp`) |
| `trustedcerts.xml`, host-key settings | Trust decisions | **Security state, refuse** | ASSUMPTION: names |

- The app's own control: the arrow beside **Quickconnect** > **Clear history**, which empties `recentservers.xml` (`CRecentServerList::Clear`) [VERIFIED: S31, `quickconnectbar.cpp`]. With kiosk mode 2, the list is never saved [VERIFIED: S31, `OPTION_DEFAULT_KIOSKMODE == 2`].
- Close first: the file is re-read and rewritten under an inter-process mutex on each connect, not held open [VERIFIED: S31]. Deleting it while FileZilla runs is safe in principle. Skip while `filezilla` runs anyway, for a predictable result.
- winapp2's `FileZilla *` has no history rule [MEASURED: entry read].
- **Proposed item.** `app.filezilla.recent`: `files` on `%APPDATA%\FileZilla`, pattern `recentservers.xml`, not recursive.
  - Risk: **moderate**. A password saved only through Quickconnect is lost with its entry; the description must say so.
  - Owner: `filezilla`. Detect: `path` `%APPDATA%\FileZilla\recentservers.xml`. **Works today.**
  - A `Config Location` from `fzdefaults.xml` is not followed (Open questions).

### 3.16 mRemoteNG (v1.78.2-dev source read)

- Settings folder: `%APPDATA%\mRemoteNG` (`ApplicationData` + product name), or the exe folder in the portable edition [VERIFIED: S33, `SettingsFileInfo.cs`]. The default connections file sits in the same folder [VERIFIED: S33].
- Quick Connect history: items are added to the combo box at run time only. No code writes them to settings [VERIFIED: S33, `QuickConnectComboBox.cs`; INFERENCE that it is not persisted].
- Refuse: `confCons.xml` (connections, encrypted passwords) and its rolling backups `confCons.xml.*.backup`, `extApps.xml`, `pnlLayout.xml`. winapp2's `mRemoteNG *` deletes the connection-file backups [MEASURED: entry read]. That is data, so deny it.
- **Proposal.** None. Whether the embedded RDP control writes `Terminal Server Client` keys or the bitmap cache is an open question.

### 3.17 Remote Desktop Connection Manager (Sysinternals, v3.12)

- RDCMan "will open the files that were loaded at the time of the last program shutdown". It "remembers which servers were connected" and has a **Recent** virtual group of recently accessed servers (toggled in the View menu) [VERIFIED: S34].
- Command line: `/reset` resets "persisted application preferences such as window location and size". `/noopen` and `/noconnect` skip reopening [VERIFIED: S34].
- Global settings: `%LOCALAPPDATA%\Microsoft\Remote Desktop Connection Manager\RDCMan.settings` (XML). Its `FilesToOpen` element lists the open `.rdg` files, and it also holds the encryption settings [COMMUNITY: C22]. The element for the Recent group was not found.
- Refuse: `.rdg` files (servers, credential profiles, encrypted passwords), and `RDCMan.settings` as a whole (global credential profiles).
- **Proposal.** None. **GAP**, with element names unknown. The pointer text is View > Recent (hide the group); whether it can be cleared is an open question.

### 3.18 Remote Desktop Connection (mstsc): what `log.rdp` covers

`log.rdp` (catalog line 10153, low, off) has three actions [MEASURED: catalog]:
1. `regkey` `clear` on `HKCU\Software\Microsoft\Terminal Server Client\Default`: every value there, which is the MRU list of computers.
2. `regkey` `delete` on `HKCU\Software\Microsoft\Terminal Server Client\Servers`: per-server subkeys with the user-name hint and certificate data.
3. `files` on `%DOCUMENTS%`, pattern `Default.rdp`.

Related items: `exp.rdpcache` deletes the bitmap cache (`%LOCALAPPDATA%\Microsoft\Terminal Server Client\Cache`, `*.bmc`, `*.bin`), and `exp.jumplists` deletes the jump lists, including mstsc's [MEASURED: catalog]. On this PC none of those locations had content [MEASURED].

### 3.19 Everything (voidtools)

- Settings and data: `%APPDATA%\Everything` when "Store settings and data in %APPDATA%\Everything" is on. The ini key `app_data=1` is the installer default. Otherwise they sit beside `Everything.exe`, the portable default [VERIFIED: S35, S38]. The database goes to `%LOCALAPPDATA%\Everything` by default [VERIFIED: S35].

| File | Holds | Class | Evidence |
|---|---|---|---|
| `Search History.csv` | Searches. Off by default. Updated when the search window closes | History | VERIFIED: S36 |
| `Run History.csv` | A run count for every file or folder opened from Everything. Affects sorting by run count | History | VERIFIED: S37 |
| `Bookmarks.csv`, `Filters.csv` | Bookmarks, custom filters | **Data, refuse** | ASSUMPTION: names; INFERENCE: role |
| `Everything.ini` | Settings ("Exit Everything before modifying"; saved when the window closes or Everything exits) | Settings, keep | VERIFIED: S38 |
| `Everything.db` | The index of file names | Rebuildable index, not history; leave | INFERENCE |

- Version difference: Everything 1.5 uses an instance suffix, giving `Search History-1.5a.csv` and `Everything-1.5a.ini` [COMMUNITY: C23, vendor forum].
- The app's own control: Tools > Options > History: **"Enable search history"** and **"Enable run history"**, each with a **Clear Now** button [VERIFIED: S35, S36]. The ini keys `allow_clear_search_history` and `allow_clear_run_history` can disable those buttons [VERIFIED: S38], so the pointer text should mention them.
- Close first: yes. Process `Everything`. The Everything service runs in session 0 and is not matched by Fettle's session filter [INFERENCE: Fettle.ps1 4181]. The tray instance usually runs all the time, so expect "skipped" often.
- **Concern:** winapp2's `Everything *` deletes every `*.csv` and `*.txt` in `%APPDATA%\Everything` and in the Program Files folder. That includes bookmarks and filters [MEASURED: entry read]. Deny it.
- **Proposed item.** `app.everything.history`: `files` on `%APPDATA%\Everything`, patterns `Search History.csv`, `Search History-1.5a.csv`, `Run History.csv`, `Run History-1.5a.csv`, not recursive.
  - Risk: low (run counts reset).
  - Owner: `Everything`, `requireClosed`. Detect: `path` `%APPDATA%\Everything`. **Works today.**
  - The portable folder is not covered (Open questions).

### 3.20 Total Commander (closed source)

- `wincmd.ini` holds these history sections [COMMUNITY: C24, author's forum, search extracts; the pages could not be fetched]:
  - `[LeftHistory]`, `[RightHistory]`: per-panel folder history, up to 26 entries;
  - `[Command line history]`;
  - `[SearchName]`, `[SearchIn]`, `[SearchText]`: Find Files fields.
- The left/right histories and the command-line history are written **on exit** (the "Save on exit" group), so edits while TC runs are lost [COMMUNITY: C24].
- Users can move these sections to another file with `RedirectSection=` [COMMUNITY: C24].
- Location: commonly `%APPDATA%\GHISLER\wincmd.ini`, or the program folder, or a path from the registry or the command line [ASSUMPTION: not verified].
- Refuse: `[DirMenu]` (Directory Hotlist, data), `wcx_ftp.ini` (FTP connections with passwords), `[Shortcuts]`, `[Configuration]`, and the whole file.
- winapp2's `Total Commander *` only deletes thumbnail and tree caches [MEASURED: entry read].
- **Proposed item.** `app.totalcmd.history`: `inisection` `clearSection` on the six sections, keeping the headers.
  - Risk: low. Owner: `TOTALCMD64`, `TOTALCMD`, `requireClosed`.
  - Detect: `path` `%APPDATA%\GHISLER\wincmd.ini`.
  - Action: **GAP**. Refuse when a `RedirectSection` key is present, until redirects are supported.

## 4. New engine actions needed

### 4.0 Rules shared by every in-place edit (`xmlnode`, `inisection`, `jsonkey`, `apphive`)

1. **Owner closed or skip.** Use `requireClosed` (4.6). Never kill an editor.
2. **Exact path.** Expand `%TOKENS%` and require a regular file under the declared folder. Use the same reparse-point checks the `files` action uses (`SafeFs`). Refuse a symlink or junction anywhere on the path, a missing file ("nothing to do", not an error), a read-only file, and files above a size cap (2 MB for INI, XML and JSON; 64 MB for hives) [INFERENCE].
3. **Back up first.** Copy the whole file into `<run folder>\appfiles\NNNN-<hash>` with `Get-FettleBackupHash`, as `Invoke-FettleHandler_HostsReset` does for the hosts file. For hives, also copy `.LOG1` and `.LOG2`. Journal `{type='appfile'; item; original; backup; sha256}`. Extend the restore validator (Fettle.ps1 line 5659 accepts only hosts and `.lnk` today) to accept an `appfile` entry only when `original` expands from a path declared by that catalog item. A crafted journal must not be able to write arbitrary files.
4. **Parse strictly.** Refuse on any parse error, an unexpected root or layout, duplicate sections or keys where order matters, or an encoding that cannot be detected. Report "unchanged" when the target nodes are absent.
5. **Change only the target bytes.**
   - Keep the encoding: BOM or no BOM; UTF-8, UTF-16LE, or the ANSI code page for old INI files.
   - Keep the line endings as found (CRLF, LF or mixed), the trailing newline, indentation and comments.
   - XML: load with `PreserveWhitespace = $true`, and write back with the original declaration and encoding.
   - INI and JSON: edit text spans. Never round-trip JSON through `ConvertFrom-Json`/`ConvertTo-Json`. In Windows PowerShell 5.1, `ConvertTo-Json` defaults to depth 2 and rewrites formatting and escapes, which would corrupt Sublime's unsaved-buffer text [INFERENCE].
6. **Write atomically and verify.** Write a temp file in the same folder, flush it, check that the original's size, time and hash are unchanged since the read (if they changed, the app wrote meanwhile: abort), replace with `[IO.File]::Replace`, then re-read and re-parse. On any failure, copy the backup back.
7. **Analyze counts only.** Report "N entries in M lists". Never log entry values, because they are private paths, hosts and search terms.
8. **Never create the file, and never delete it as a fallback.**

### 4.1 `xmlnode`

`{ type:'xmlnode', path, ops:[ { select:'/NotepadPlus/History', removeChildren:['File'] }, { select:'/NotepadPlus/FindHistory', removeChildren:['Path','Filter','Find','Replace'] }, { select:"/NotepadPlus/GUIConfigs/GUIConfig[@name='openSaveDir']", clearAttribute:'lastUsedDirPath' } ] }`

- `select` is a restricted absolute path: element names plus at most one `[@attr='literal']` predicate. No general XPath, so a catalog typo cannot match broadly.
- Operations: `removeChildren` (named child elements only, never the selected element), `clearAttribute` (set to `""`, never remove the attribute), and `removeElement` (for JetBrains v2: `option[@name='additionalInfo']`).
- Users: Notepad++ (3.4), JetBrains v2 (3.8), RDCMan once its element names are known (3.17).

### 4.2 `inisection`

`{ type:'inisection', path, sections:['LeftHistory','RightHistory','Command line history','SearchName','SearchIn','SearchText'], mode:'clearSection' | 'removeSection' | 'removeKeys', keys:[...] }`

- Section names match case-insensitively, like the Windows profile API [INFERENCE]. A trailing `*` matches a path prefix (WinSCP `Configuration\History\*`).
- `clearSection` keeps the header line and removes its key lines. This is safest for apps that expect the section.
- Refuse when the file has no `[section]` structure. PeaZip's `conf.txt` has bracketed lines but is positional, so the PeaZip item must not exist at all (3.11).
- Users: Total Commander (3.20), WinSCP INI mode (3.14), WinRAR INI mode (3.10, after its layout is confirmed).

### 4.3 `apphive`

`{ type:'apphive', path:'%LOCALAPPDATA%\\Packages\\Microsoft.Paint_8wekyb3d8bbwe\\SystemAppData\\Helium\\User.dat', key:'Software\\Microsoft\\Windows\\CurrentVersion\\Applets\\Paint\\Recent File List', mode:'delete' | 'values' | 'subkeys', names:[...] }`

- Load the hive with `RegLoadAppKey`. It needs no admin rights and does not appear in the global registry namespace. Visual Studio uses the same call for its private hive [VERIFIED: S8].
- If loading fails with a sharing violation, report "in use" and skip. The app, or Windows on its behalf, has the hive loaded [INFERENCE].
- Only delete. Never write values: packaged-app `settings.dat` values use custom types such as `0x5f5e10c` [COMMUNITY: C1].
- Back up the hive and its `.LOG1`/`.LOG2` first. Unload the key handle before Fettle moves on.
- Users: Notepad `settings.dat` value `RecentFiles` and Notepad `Helium\User.dat` `ComDlg32` (3.1); Paint `Helium\User.dat` (3.2). Visual Studio `privateregistry.bin` is not a user, because its XML half cannot be cleaned (3.7).

### 4.4 `jsonkey` (defer)

- Empty the arrays at given JSON paths (`folder_history`, `workspaces.recent_workspaces`, `settings.new_window_settings.file_history`, `windows[*].file_history`, and so on) by span edits on a tokenizer that validates the whole document. Keep every other byte.
- Only Sublime Text needs it, and its file holds unsaved buffers. Recommend **not** building it until the dev mirror has a corpus of real session files. Until then, refuse and point to Clear Items.

### 4.5 SQLite: GAP

VS Code (all of `state.vscdb`) and FileZilla's `queue.sqlite3` (data anyway) are SQLite. Fettle has no SQLite library. Shipping `sqlite3.exe` would add a binary the project does not build. **Refuse**, and point to the app's commands (3.5).

### 4.6 `requireClosed` (item field)

- `requireClosed: [ { name:'notepad++' }, { name:'Notepad', imagePath:'%PROGRAMFILES%\\WindowsApps\\Microsoft.WindowsNotepad_*' } ]`.
- If any match runs in Fettle's session, the item is skipped with "close <app> first". The "Close running apps" option does not change this: no `CloseMainWindow`, no `Kill`.
- The image-path match separates the packaged Notepad and Paint from the classic executables of the same name [MEASURED: manifests], and separates the JetBrains IDEs from other `*64` processes.
- For non-editor tools (7-Zip, WinRAR, PuTTY, FileZilla, Everything), today's `closeApps` would work, because the default is to skip. The kill path with the option on can still interrupt a transfer or an extraction, so use `requireClosed` there too.

### 4.7 Pointer-only entries

Fettle "prefers to point at" the app's own control. For refused or GAP apps (VS Code, Sublime Text, Visual Studio, PeaZip, Notepad tab state), a catalog entry with no actions, or a REFERENCE.md table, can show the menu path when the app is detected.
- VS Code: File > Open Recent > More > Clear Recently Opened.
- Sublime Text: File > Open Recent > Clear Items.
- PeaZip: Options > Settings > Reset history.
- Everything: Tools > Options > History > Clear Now.
- FileZilla: Quickconnect arrow > Clear history.
- Notepad++: File > Empty Recent Files List.
- 7-Zip: Alt+F12, then Del.

## 5. Refuse

| Path or key | App | Reason |
|---|---|---|
| `%LOCALAPPDATA%\Packages\Microsoft.WindowsNotepad_8wekyb3d8bbwe\LocalState\TabState\*`, `...\LocalState\WindowState\*` | Notepad | Unsaved tab text and session [VERIFIED: S7; COMMUNITY: C3] |
| `%LOCALAPPDATA%\Packages\Microsoft.ScreenSketch_8wekyb3d8bbwe\TempState\Snips`, `\Recordings`; `Pictures\Screenshots`; `Videos\Screen Recordings` | Snipping Tool | Captures, possibly the only copy [COMMUNITY: C9] |
| `%LOCALAPPDATA%\Packages\Microsoft.Paint_8wekyb3d8bbwe\SystemAppData\Helium` (whole folder) | Paint | All virtualized settings; the 2021 workaround [COMMUNITY: C8] |
| `<Notepad++ user path>\session.xml`, `\backup\`, `nppBackup\`, custom backup folder, `config.xml` as a file | Notepad++ | Unsaved work, session, settings [VERIFIED: S14, S15] |
| `%APPDATA%\Code\Backups`, `\User\History`, any `state.vscdb`, `globalStorage\storage.json`, `workspaceStorage`, `%USERPROFILE%\.vscode-shared` | VS Code | Unsaved editors, local history, state and secrets [MEASURED: bundled code] |
| `%APPDATA%\Sublime Text*\Local\Session.sublime_session` (whole), `Auto Save Session.sublime_session`, `License.sublime_license`, `Backup`, `.sublime-workspace` | Sublime Text | Unsaved buffers, licence [COMMUNITY: C13; VERIFIED: S18] |
| `privateregistry.bin`, `ApplicationPrivateSettings.xml` (whole), `Documents\Visual Studio *\Backup Files`, solution `.vs` folders | Visual Studio | All IDE settings, AutoRecover, user options [VERIFIED: S8] |
| `.idea\workspace.xml` in projects, `%LOCALAPPDATA%\JetBrains\*\LocalHistory` | JetBrains | Project files; local history is user data |
| `HKCU\Software\7-Zip\FM` value `FolderShortcuts` | 7-Zip | Favorites [VERIFIED: S22] |
| `HKCU\Software\WinRAR` (whole), `WinRAR.ini` (whole), `rarreg.key` | WinRAR | Settings, licence |
| `conf.txt` and `conf-lastgood.txt` (any edit), `bookmarks.txt` | PeaZip | Positional format; bookmarks [VERIFIED: S24] |
| `HKCU\Software\SimonTatham\PuTTY\Sessions`, `\SshHostKeys`, `\SshHostCAs`, `putty.rnd`, `putty -cleanup` | PuTTY | Saved sessions, trust store, full reset [VERIFIED: S26] |
| `HKCU\Software\Martin Prikryl\WinSCP 2\Sessions`, host key and certificate keys, `Banners`, `LastFingerprints`, the whole key, `WinSCP.ini` (whole), Tools > Clean Up | WinSCP | Saved sites (passwords), trust store, full reset [VERIFIED: S29, S30] |
| `sitemanager.xml`, `bookmarks.xml`, `queue.sqlite3`, `trustedcerts.xml`, `filezilla.xml` (whole), `fzdefaults.xml` | FileZilla | Sites, bookmarks, queue, trust, settings [VERIFIED: S31] |
| `confCons.xml`, `confCons.xml.*.backup`, `extApps.xml`, `pnlLayout.xml` | mRemoteNG | Connections with passwords, their backups [VERIFIED: S33] |
| `*.rdg`, `RDCMan.settings` (whole) | RDCMan | Servers, credential profiles [VERIFIED: S34] |
| User-saved `.rdp` files other than `Documents\Default.rdp` | mstsc | User data |
| `Bookmarks.csv`, `Filters.csv`, `Everything.ini`, `Everything.db` | Everything | Bookmarks, filters, settings, index |
| `wincmd.ini` (whole), `[DirMenu]`, `wcx_ftp.ini` | Total Commander | Settings, hotlist, FTP passwords |
| winapp2 entries: `Windows Notepad *`, `Windows Snipping Tool *`, `Notepad++ - Backups & Unsaved Files *`, `Notepad++ - Session *`, `Sublime Text Session *`, `Sublime Text Backups *`, `Microsoft Visual Studio Backups *`, `mRemoteNG *`, `Everything *`, `Microsoft VS Code *` | Importer | Each deletes user data of the kinds above [MEASURED: entry contents read, not reproduced]. The deny list proposed in note 03 section 7.4 would already refuse their recursive `AC` rules and the hive-log patterns. It names none of these: the `TabState` and `WindowState` segments, `Microsoft.ScreenSketch_8wekyb3d8bbwe\TempState`, the Notepad++ `backup` folder and `session.xml`, `*.sublime_session` and Sublime's `Backup`, `Visual Studio *\Backup Files`, `confCons.xml.*.backup`, and Everything's `Bookmarks.csv` and `Filters.csv` (a `*.csv` pattern matches them). Add them. Not tested against the importer [INFERENCE] |

## 6. Open questions

1. **Test everything on the dev mirror first.** Only the inbox apps and an unused VS Code are on this PC. Install the other apps on the mirror, use them, and confirm each path and name before any item ships.
2. Notepad: where `RecentFiles` sits inside `settings.dat` (hive root or a `LocalState` key); whether Windows keeps the hive loaded while Notepad is closed; the exact labels of the clear and off controls.
3. Paint: confirm the `Recent File List` key in `Helium\User.dat` on a PC where Paint has run. Is there an in-app clear or off switch?
4. Snipping Tool: does any version keep a recent list? Does Microsoft treat `TempState\Recordings` as disposable? Should `sys.temp.appx` exclude the package now? winapp2 also targets the package's remembered file-picker folders in its AppModel registry data. This PC had none [MEASURED], and the key needs a Microsoft source before Fettle adds it.
5. Notepad++: does setting "Max. number of entries" to 0 turn history off? Can the `cloud\choice` and `-settingsDir` layouts be supported with a handler?
6. Sublime Text: the exact child keys of `find_state` and `find_in_files`; whether ST4 writes `Auto Save Session.sublime_session`; the portable layout.
7. Visual Studio: the `MRUItems` category GUIDs, and whether Visual Studio 2026 (18.x) keeps the same two stores.
8. JetBrains: an official source for Rider's `recentSolutions.xml`; whether "Clear list" exists in File > Recent Projects; Toolbox's own recent list.
9. Bandizip: where (or whether) it keeps recent archives and folders.
10. WinRAR: the `WinRAR.ini` section layout; whether registry mode writes at exit; what `HKCU\Software\WinRAR SFX` holds (winapp2 deletes it).
11. WinSCP: does Preferences have a history-only clear? Confirm the INI section names.
12. FileZilla: follow `Config Location` from `fzdefaults.xml`?
13. Everything: the portable folder (beside the exe) and the final 1.5 file names.
14. Total Commander: official section names, Unicode INI files, `RedirectSection`, and the default INI location.
15. RDCMan: which element holds the Recent group, and whether it can be cleared.
16. mRemoteNG and RDCMan: does the embedded RDP control write `Terminal Server Client` values or the bitmap cache (so that `log.rdp` and `exp.rdpcache` apply)?
17. mstsc: `HKCU\Software\Microsoft\Terminal Server Client\LocalDevices` is not in `log.rdp`. Check whether it holds per-server entries.
18. Classic Notepad (`notepad.exe` is still present): whether it keeps find strings in `HKCU\Software\Microsoft\Notepad` (absent here).
19. Importer: run `Import-FettleWinapp2` on the dev mirror to confirm which entries in the Refuse list it accepts, then add the paths in the last Refuse row to the deny list proposed in note 03 section 7.4.

## Sources

Vendor (S):
- S1 VS Code, `storage.ts` (StorageScope): https://github.com/microsoft/vscode/blob/main/src/vs/platform/storage/common/storage.ts
- S2 VS Code, `storageMain.ts`: https://github.com/microsoft/vscode/blob/main/src/vs/platform/storage/electron-main/storageMain.ts
- S3 VS Code, `storageMainService.ts`: https://github.com/microsoft/vscode/blob/main/src/vs/platform/storage/electron-main/storageMainService.ts
- S4 VS Code, `workspacesHistoryMainService.ts`: https://github.com/microsoft/vscode/blob/main/src/vs/platform/workspaces/electron-main/workspacesHistoryMainService.ts
- S5 VS Code, Portable mode: https://code.visualstudio.com/docs/editor/portable
- S6 Windows Insider Blog, 2025-03-13, Snipping Tool and Notepad updates (Notepad 11.2501.29.0, recent files): https://blogs.windows.com/windows-insider/2025/03/13/snipping-tool-and-notepad-app-updates-begin-rolling-out-to-windows-insiders/
- S7 Windows Insider Blog, 2023-08-31, New updates for Snipping Tool and Notepad (Notepad 11.2307.22.0, session state): https://blogs.windows.com/windows-insider/2023/08/31/new-updates-for-snipping-tool-and-notepad-for-windows-insiders/
- S8 Microsoft Learn, Breaking changes in Visual Studio 2017 extensibility (privateregistry.bin, RegLoadAppKey): https://learn.microsoft.com/en-us/visualstudio/extensibility/breaking-changes-2017
- S9 Microsoft Learn, Visual Studio General environment options: https://learn.microsoft.com/en-us/visualstudio/ide/reference/general-environment-options-dialog-box
- S10 Notepad++, `Parameters.cpp`: https://github.com/notepad-plus-plus/notepad-plus-plus/blob/master/PowerEditor/src/Parameters.cpp
- S11 Notepad++, `NppBigSwitch.cpp`: https://github.com/notepad-plus-plus/notepad-plus-plus/blob/master/PowerEditor/src/NppBigSwitch.cpp
- S12 Notepad++, `english.xml`: https://github.com/notepad-plus-plus/notepad-plus-plus/blob/master/PowerEditor/installer/nativeLang/english.xml
- S13 Notepad++, `menuCmdID.h`: https://github.com/notepad-plus-plus/notepad-plus-plus/blob/master/PowerEditor/src/menuCmdID.h
- S14 Notepad++, `Buffer.cpp` and `NppIO.cpp`: https://github.com/notepad-plus-plus/notepad-plus-plus/blob/master/PowerEditor/src/ScintillaComponent/Buffer.cpp , https://github.com/notepad-plus-plus/notepad-plus-plus/blob/master/PowerEditor/src/NppIO.cpp
- S15 Notepad++ User Manual, Configuration Files: https://npp-user-manual.org/docs/config-files/
- S16 Notepad++ User Manual, Preferences: https://npp-user-manual.org/docs/preferences/
- S17 Sublime Text, Reverting to a freshly installed state: https://www.sublimetext.com/docs/revert.html
- S18 Sublime Text, Portable license keys: https://www.sublimetext.com/docs/portable_license_keys.html
- S19 IntelliJ Platform, `RecentProjectsManagerBase.kt`: https://github.com/JetBrains/intellij-community/blob/master/platform/platform-impl/src/com/intellij/ide/RecentProjectsManagerBase.kt
- S20 JetBrains, Directories used by the IDE: https://www.jetbrains.com/help/idea/directories-used-by-the-ide-to-store-settings-caches-plugins-and-logs.html
- S21 7-Zip, `ZipRegistry.cpp`: https://github.com/ip7z/7zip/blob/main/CPP/7zip/UI/Common/ZipRegistry.cpp
- S22 7-Zip, `ViewSettings.cpp`: https://github.com/ip7z/7zip/blob/main/CPP/7zip/UI/FileManager/ViewSettings.cpp
- S23 7-Zip, `App.cpp`, `AppState.h`, `PanelFolderChange.cpp`, `ListViewDialog.cpp`, `resource.rc`: https://github.com/ip7z/7zip/tree/main/CPP/7zip/UI/FileManager
- S24 PeaZip, `peach.pas` (11.5): https://github.com/peazip/PeaZip/blob/sources/peazip-sources/dev/peach.pas
- S25 Bandizip, How to export and import settings, and help index: https://en.bandisoft.com/bandizip/help/how-to-export-bandizip-settings/ , https://en.bandisoft.com/bandizip/help/
- S26 PuTTY 0.83, `windows/storage.c` (upstream source as packaged by Debian): https://sources.debian.org/src/putty/0.83-3/windows/storage.c
- S27 PuTTY 0.83, `windows/jump-list.c`: https://sources.debian.org/src/putty/0.83-3/windows/jump-list.c
- S28 WinSCP, Configuration storage: https://winscp.net/eng/docs/config
- S29 WinSCP, Cleanup application data: https://winscp.net/eng/docs/ui_cleanup
- S30 WinSCP source, `Configuration.cpp`, `CustomWinConfiguration.cpp`, `WinConfiguration.cpp`: https://github.com/winscp/winscp/tree/master/source
- S31 FileZilla 3.72.1 source (`recentserverlist.cpp`, `quickconnectbar.cpp`, `Options.cpp`, `queue_storage.cpp`, `commonui/fz_paths.cpp`): https://sources.debian.org/src/filezilla/3.72.1-1/src/
- S32 FileZilla, `fzdefaults.xml(5)` manual: https://manpages.debian.org/trixie/filezilla-common/fzdefaults.xml.5.en.html
- S33 mRemoteNG source (`SettingsFileInfo.cs`, `QuickConnectComboBox.cs`): https://github.com/mRemoteNG/mRemoteNG/tree/v1.78.2-dev
- S34 Sysinternals, Remote Desktop Connection Manager: https://learn.microsoft.com/en-us/sysinternals/downloads/rdcman
- S35 voidtools, Everything Options: https://www.voidtools.com/support/everything/options/
- S36 voidtools, Search History: https://www.voidtools.com/support/everything/search_history/
- S37 voidtools, Run History: https://www.voidtools.com/support/everything/run_history/
- S38 voidtools, Everything.ini: https://www.voidtools.com/support/everything/ini/
- S40 Microsoft Learn, Understanding how packaged desktop apps run on Windows (HKCU copy-on-write, removal): https://learn.microsoft.com/en-us/windows/msix/desktop/desktop-to-uwp-behind-the-scenes

Community (C):
- C1 ogmini, Windows Notepad Recent Files (2025-06-10): https://ogmini.github.io/2025/06/10/Windows-Notepad-Recent-Files.html
- C2 ogmini, Windows Notepad: Revisiting the Application Hive (2025-06-12): https://ogmini.github.io/2025/06/12/Windows-Notepad-Revisiting-Application-Hive.html
- C3 Securelist (Kaspersky), Forensic artifacts in Windows 11: https://securelist.com/forensic-artifacts-in-windows-11/117680/
- C4 TheGeekPage, Fix Notepad tabs not saving: https://thegeekpage.com/fix-notepad-tabs-not-saving-or-disappearing-windows-11/
- C5 Velociraptor, TabState artifact: https://docs.velociraptor.app/exchange/artifacts/pages/tabstate
- C6 Microsoft Q&A, Windows 11 Notepad session data location: https://learn.microsoft.com/en-us/answers/questions/3873612/windows-11-notepad-session-data-location
- C7 WinHelpOnline, Clear MS Paint recent files (search extract only; the page refused fetch): https://www.winhelponline.com/blog/clear-ms-paint-recent-files-mru-windows-11-10/
- C8 NTLite forum, Windows 11 Paint Recent File List: https://ntlite.com/community/threads/windows-11-paint-recent-file-list.2523/
- C9 Microsoft Q&A, cannot find Snipping Tool recordings (`TempState\Recordings`): https://learn.microsoft.com/en-us/answers/questions/5826261/i-cannot-find-the-recordings-done-with-snipping-to
- C10 Microsoft Q&A, turning off Snipping Tool autosave: https://learn.microsoft.com/en-us/answers/questions/5781757/how-to-turn-off-autosave-of-snipping-tool-to-scree
- C11 Sublime Forum, How to edit the recent files history list: https://forum.sublimetext.com/t/how-to-edit-the-recent-files-history-list/15904
- C12 SublimeScraps, `session_cleaner/sublime_session_clean.py`: https://github.com/STealthy-and-haSTy/SublimeScraps/blob/master/session_cleaner/sublime_session_clean.py
- C13 Sublime Forum, Where are the texts stored: https://forum.sublimetext.com/t/where-are-the-texts-stored/52554
- C14 Sublime Forum, Auto clear recent files list on exit (search extract): https://forum.sublimetext.com/t/auto-clear-recent-files-list-on-exit/70816
- C15 Microsoft Q&A, How can I clear Visual Studio 2019 file MRU: https://learn.microsoft.com/en-us/answers/questions/257178/how-can-i-clear-visual-studio-2019-file-mru
- C16 JetBrains Rider support community, recent list and `recentSolutions.xml`: https://rider-support.jetbrains.com/hc/en-us/community/posts/36380823627922
- C17 Example `.iws` workspace with `FindInProjectRecents`: https://github.com/bvn13/JProxy/blob/master/jProxy.iws
- C18 WinRAR help (mirror), General settings: https://techshelps.github.io/WinRAR/html/HELPGeneralSettings.htm
- C19 WinRAR help (mirror), WinRAR.ini: https://techshelps.github.io/WinRAR/html/HELPWinRARIni.htm
- C20 winreg-kb, WinRAR keys: https://winreg-kb.readthedocs.io/en/latest/sources/application-keys/WinRAR.html
- C22 ogmini, Researching RDCMan part 2: https://ogmini.github.io/2025/05/07/Researching-RDCMan-Part-2.html
- C23 voidtools forum, 1.5a instance file names (search extract): https://www.voidtools.com/forum/viewtopic.php?p=35402
- C24 Total Commander forum (ghisler.ch) threads on history sections and save-on-exit (search extracts; the site did not resolve for fetch): https://www.ghisler.ch/board/viewtopic.php?p=353225 , https://www.ghisler.ch/board/viewtopic.php?p=135427
- C25 winapp2.ini (MoscaDotTo/Winapp2, master, read 2026-12-15; entry names and targets summarized, no rule text reproduced): https://github.com/MoscaDotTo/Winapp2
- C26 ElevenForum, Notepad settings (search extract: settings.dat locked while Notepad runs): https://www.elevenforum.com/t/notepad-settings.39977/
