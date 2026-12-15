# App history: media players, image, audio and video tools, and document viewers

> **Status (Fettle 1.8.0, 2026-12-15).** Phase 1 (decision D20 in [00-PLAN.md](00-PLAN.md)) added
> `app.mpchc.history`, `app.mpcbe.history`, `app.gimp.history` and `app.acrobat.recent` from this note (section 4.7).
> `requireClosed` shipped as the item field `closePolicy` (`skip`). The winapp2 findings here joined
> `$script:FettleWinapp2DataWarn`, which marks such rules high risk and "loses data". Paint.NET waits until its value names are seen on
> a real install. Phase 2, in 1.8.0, added `app.vlc.history`, `app.libreoffice.history`, `app.audacity.history`,
> `app.irfanview.history`, `app.xnviewmp.history` and `app.handbrake.history`, and GIMP's Document History, with the
> in-place edits of section 4 (REFERENCE.md 9.13). `Fettle.ps1` line numbers refer to 1.6.0. The sibling note is
> [11-app-history-editors-tools.md](11-app-history-editors-tools.md).

Research note for Fettle 1.6.0. Written 2026-12-15 on the Windows 11 test PC (build 26300). Everything done on the PC was read-only. No app was launched, closed, installed or removed. Nothing was written to the registry. No file outside this folder was changed. Probes printed only counts and value, key, section and file names, never list contents. All paths use environment-variable forms.

**Scope.** This note covers where 20 apps keep user history:
- recent files and folders;
- recent URLs and streams;
- search history;
- last-used folders;
- resume positions.

For each app it also covers what nearby is user data, the app's own way to clear history or turn it off, and what Fettle needs to clean it.

The engine actions proposed in the sibling note `11-app-history-editors-tools.md` (section 4) are reused here under the same names (`inisection`, `xmlnode`, `jsonkey`, `apphive`, `requireClosed`). Section 4 lists only what these apps add.

**How the work was done.** The VLC, MPC-HC, MPC-BE, foobar2000, PotPlayer and AIMP sections were researched for this note. VLC, MPC-HC and MPC-BE were read from source. The other 14 apps were researched in parallel and reported back with source links. Spot checks against source confirmed the key names for HandBrake (`"mru" + FileScanMru`), Audacity (`[RecentFiles]`, `file%02d`), SumatraPDF (the favourites and pinned rules) and GIMP (the application name and group).

## Summary

**Only a few apps can be cleaned with Fettle's current actions, and each needs a "skip while the owner runs" rule:**
- **MPC-HC** in registry mode: `regkey` delete of `MediaHistory`, `PlaylistHistory` and `Recent Dub List` [VERIFIED: S6, S7].
- **MPC-BE**: `files` delete of `history.mpc_lst`, which is exactly what its own Clear does, plus `regkey` `values` for three last-folder values [VERIFIED: S10-S12].
- **Adobe Acrobat Reader**: `regkey` `subkeys` on `AVGeneral\cRecentFiles` and `cRecentFolders`, once for each product and version key [VERIFIED: S41, S42; COMMUNITY: C13, C14].
- **GIMP**: `files` delete of its `action-history` file [VERIFIED: S25].
- **Paint.NET**: `regkey` `values` on twenty named `File/MostRecent/*` values. The names come only from community sources [COMMUNITY: C11].

**The most widely used apps keep their lists inside files that also hold settings:**
- **VLC 3.x** keeps recent media, their resume times, network-stream history and the last folder in `vlc-qt-interface.ini`. It rewrites the file on every change and at exit [VERIFIED: S1]. That needs `inisection`.
- **LibreOffice** keeps Recent Documents as `<item>` elements in `registrymodifications.xcu`. Its writer thread rewrites the whole file about one second after each change [VERIFIED: S50, S51]. That needs `xmlnode` with namespaced-attribute predicates and a "keep pinned" rule.
- **Audacity 3.x** (`audacity.cfg`), **IrfanView** (`i_view64.ini`, which may be UTF-16) and **XnView MP** (`xnview.ini`, Qt format) need `inisection`.
- **HandBrake** needs a minimal `jsonkey` that sets two flat string keys to `""`.

**History in SQLite is a GAP. Refuse it and point to the app's own control:**
- The Store **Media Player** (`MediaPlayer.db`). Its recent list shares the database with the library [COMMUNITY: C1].
- **VLC 4.x** (`ml\ml.db`) [VERIFIED: S3, S4].
- **foobar2000 2.x** (`config.sqlite`) [COMMUNITY: C21].
- **Microsoft Photos** has no recent list at all. Its database is the user's albums, folders and people [COMMUNITY: C5].

**Pins and favourites sit inside the same records as history:**
- **SumatraPDF**: its own "Clear History" also deletes favourites and pinned documents [VERIFIED: S47]. Fettle must not copy it.
- **PDF-XChange** keeps pinned and unpinned recent files in one binary `History.dat` [COMMUNITY: C17].
- **Foxit** marks pinned entries with a prefix inside each MRU value [COMMUNITY: C15].
- **LibreOffice** keeps a `Pinned` property on each recent-document node, and its own Clear keeps those nodes [VERIFIED: S51].

All four need format work or must be refused in v1.

**No history to clean:**
- **OBS Studio** keeps no recent-file, folder or search history [VERIFIED: S39].
- **foobar2000** keeps only the streams remembered by its Internet Radio dialog [VERIFIED: S14].
- **PotPlayer** and **AIMP** are closed source with no vendor documentation. Their history locations could not be established (Open questions).

**Resume positions travel with the history entry in most players.** Clearing the list also forgets where the user stopped:
- VLC 3 `RecentsMRL/times` [VERIFIED: S1];
- MPC-HC `FilePosition` and `DVDPosition` [VERIFIED: S7];
- MPC-BE `Position=` [VERIFIED: S10];
- Foxit `LastOpen`, Acrobat `RememberedViews`, Sumatra `PageNo`.

Each item's description must say so.

**Existing Fettle items in this area:**
- `exp.applets` already covers legacy Windows Media Player.
- `bloat.ms.zunemusic` and `bloat.ms.windows.photos` remove the Store apps, and with them their databases and playlists.
- `rep.appreset.windows.photos` already warns that albums kept only in the app are lost.

### Summary table

| App | Where history lives | Format | Close first | Proposed item | Action needed | Evidence |
|---|---|---|---|---|---|---|
| VLC 3.x | `%APPDATA%\vlc\vlc-qt-interface.ini`: `[RecentsMRL]` `list`, `times`; `[OpenDialog]` `netMRL`; `[General]` `filedialog-path` | Qt INI inside the settings file | **Yes**: written on every add, and at exit | `app.vlc.history` | **GAP**: `inisection` | S1, S2 |
| VLC 4.x (not yet stable) | `%APPDATA%\vlc\ml\ml.db` (history and resume) plus the same INI keys | SQLite, plus INI | Yes | INI part only | **GAP**: SQLite (refuse) | S3, S4 |
| MPC-HC (clsid2) | Registry: `HKCU\Software\MPC-HC\MPC-HC\MediaHistory\<hash>`, `...\PlaylistHistory\<hash>`, `...\Recent Dub List`. INI: `[MediaHistory\<hash>]` in `<exe>.ini` (up to 2.7) or `<exe>.history.ini` (2.8+) | Registry keys; INI sections; whole file | **Yes** | `app.mpchc.history` | `regkey` (works). `%APPDATA%\MPC-HC\*.history.ini`: `files` (works) | S6-S9 |
| MPC-BE | `%APPDATA%\MPC-BE\history.mpc_lst`; `HKCU\Software\MPC-BE\Settings` values `LastOpenDir`, `LastSavedPlaylistDir`, `LastOpenFilterDir` | Whole history file; registry values | Yes | `app.mpcbe.history` | `files` + `regkey` `values` (works) | S10-S13 |
| PotPlayer | Not established (settings in `HKCU\Software\DAUM\PotPlayerMini64` or an INI) | ? | ? | none | open question | C19 |
| foobar2000 | v2: Internet Radio streams, probably in `%APPDATA%\foobar2000-v2\config.sqlite` | SQLite (v2), binary `.cfg` (v1) | Yes | none | **GAP**: SQLite / binary (refuse) | S14, C21 |
| AIMP | Not established (`%APPDATA%\AIMP\AIMP.ini`; 10 recent quick-search queries) | INI? | ? | none | open question | C22 |
| Media Player (Store, `Microsoft.ZuneMusic`) | Package `LocalState\MediaPlayer.db` (tables `File`, `RecentlyPlayed`), `AppState.json` | SQLite mixed with the library | Yes | none (pointer only) | **GAP**: SQLite (refuse) | C1-C3, MEASURED |
| Windows Media Player Legacy | `HKCU\Software\Microsoft\MediaPlayer\Player\RecentFileList`, `RecentURLList` | Registry | - | already `exp.applets` | - | S16 |
| Microsoft Photos | No recent list. `LocalState\MediaDb.v1.sqlite` is albums, folders and people | SQLite (data) | - | none; **refuse** | - | S17, C5, MEASURED |
| IrfanView | `%APPDATA%\IrfanView\i_view64.ini`: `[RecentFiles]` `File0`-`File14`; `[MRUD]`; folder keys | INI (UTF-16LE or ANSI) inside the settings file | Yes | `app.irfanview.history` (after confirming names) | **GAP**: `inisection` with UTF-16 | S19-S21, C7 |
| XnView MP | `%APPDATA%\XnViewMP\xnview.ini`: `[Start]` `RecentFiles`, `History`; `[toolbarSearch]` `recentSearches`; others | Qt INI inside the settings file | **Yes**: rewritten at close | `app.xnviewmp.history` (deferred) | **GAP**: `inisection` | C9, C10 |
| Paint.NET 4.x/5.x | `HKCU\Software\paint.net` values `File/MostRecent/Path0`-`9`, `Thumbnail0`-`9` | Registry values | Yes | `app.paintnet.recent` | `regkey` `values` (works) | S23, C11 |
| GIMP 2.10 / 3.x | `%LOCALAPPDATA%\recently-used.xbel` (GTK, shared); `%APPDATA%\GIMP\<ver>\action-history` | XBEL XML shared with other GTK apps; whole file | Yes | `app.gimp.history` | `files` (works) + **GAP**: `xmlnode` for the XBEL | S24-S30 |
| Audacity 3.x | `%APPDATA%\audacity\audacity.cfg`: `[RecentFiles]` `file01`-`file12`; `[Directories/Open]` (and Save, Import, Export) `LastUsed` | wxFileConfig INI inside the settings file | **Yes**: the recent group is rewritten at exit | `app.audacity.history` | **GAP**: `inisection` | S31-S36 |
| HandBrake | `%APPDATA%\HandBrake\settings.json`: `mruFileScanMru`, `mruFileSaveMru` | Flat JSON settings file | **Yes**: rewritten on every setting change | `app.handbrake.history` | **GAP**: `jsonkey` (flat, minimal) | S37, S38 |
| OBS Studio | None | - | - | none | - | S39, S40 |
| Adobe Acrobat Reader | `HKCU\Software\Adobe\{Acrobat Reader, Adobe Acrobat}\{DC, 2020, 2017, 2015, 11.0}\AVGeneral\cRecentFiles\c1..`, `cRecentFolders\c1..`; `AVConnector\cIconCache`; `RememberedViews\cNoCategoryFiles` | Registry subkeys | **Yes** (`AcroRd32`, `Acrobat`, `RdrCEF`, `AcroCEF`) | `app.acrobat.recent` | `regkey` `subkeys` (works, one action per version key); a wildcard segment would help | S41, S42, C12-C14 |
| Foxit PDF Reader | `HKCU\Software\Foxit Software\Foxit PDF Reader\...\MRU\File MRU` (`Item1..`), `Place MRU`; `Preferences\History\LastOpen\<n>` | Registry values with pin flags in the data | Yes | none in v1 | **GAP**: pins inside values (refuse) | S43-S46, C15 |
| SumatraPDF | `%LOCALAPPDATA%\SumatraPDF\SumatraPDF-settings.txt`: `FileStates`, `SessionData`, `ReopenOnce`; `sumatrapdfcache\*.png` | Custom text format; thumbnail files | Yes | none in v1 (thumbnails optional) | **GAP**: custom format (refuse) | S47, S48 |
| PDF-XChange Editor | `%APPDATA%\Tracker Software\PDFXEditor\3.0\History.dat`, `HistoryThumbs.dat` (V11: `PDF-XChange` folder) | Undocumented binary; pins inside | Yes (written at exit) | none | refuse (pins) | S49, C17 |
| LibreOffice | `%APPDATA%\LibreOffice\4\user\registrymodifications.xcu`: `HistoryInfo['PickList']/ItemList` and `OrderList`; `Misc/FilePickerLastDirectory`; `config\fontnameboxmruentries` | XML inside the settings file; one whole small file | **Yes**: rewritten about 1 s after a change (Quickstarter keeps it alive) | `app.libreoffice.history` | **GAP**: `xmlnode` (namespaces, keep pinned) | S50-S53, C18 |

## 1. Classes, tags and Fettle's actions

**Classes**
- **History** is a list the app builds from use: recent files, streams, folders and search terms. Clearing it loses only convenience.
- **History (resume)** is a saved playback or reading position. It is history, but users rely on it. Item descriptions must name it.
- **Data, refuse** covers playlists, libraries and catalogs, favourites and bookmarks, pinned items, presets, projects, autosave and recovery files, sessions, scene collections, and saved logins.
- **State** is what reopens at start: last tab, window layout, last filter. It is harmless to clear, but it is not history. These notes mention it only.

**Evidence tags** follow `docs\research\03-app-caches-everyday.md` section 1:
- `[VERIFIED: Sn]` is the vendor's own source code, docs, knowledge base or release notes. "(excerpt)" means the vendor page was read only as a search-engine extract, because the site refused automated fetches.
- `[COMMUNITY: Cn]` covers forums, Q&A, forensic write-ups and other cleaners.
- `[MEASURED]` is a read-only probe on this PC.
- `[INFERENCE]` and `[ASSUMPTION]` are as in note 03.

**What Fettle can express today** [MEASURED: Fettle.ps1]:
- `files` deletes matching files under a path. Wildcard folder segments are allowed.
- `regkey` has four modes:
  - `delete` removes a key and its tree.
  - `clear` removes all values and keeps the subkeys.
  - `values` removes named values. The names must match exactly (`-contains`, Fettle.ps1 line 3485).
  - `subkeys` removes every subkey and keeps the key and its own values.
  - Every run exports the key with `reg.exe` first and journals it (`Backup-FettleRegKey`, line 3440).
  - The key path takes no wildcard: `Split-FettleRegPath` is applied to the literal path.
- `regvalue` writes one value. Kind `Delete` removes it (`Set-FettleRegValueCore`, line 3592).
- `closeApps` matches by process name, and skips the item while the app runs unless "Close running apps" is on. With that option on, Fettle closes the app, waits 2 s, then kills it (lines 5915-5923).
- `detect` types include `path`, `regkey`, `regvalue`, `appx` and `win32` (line 4776).

## 2. Measured on this PC

| App | State on the test PC |
|---|---|
| Media Player (`Microsoft.ZuneMusic`) | Installed, 11.2610.5.0, Store-signed. The manifest's application `Microsoft.ZuneMusic` runs `Microsoft.Media.Player.exe` with entry point `Microsoft.Entertainment.Music.App`, so it is a UWP app, not full trust. Never run: `LocalState`, `LocalCache`, `RoamingState` and `TempState` are empty. `Settings\settings.dat` is 8,192 bytes with `.LOG1` and `.LOG2`. |
| Microsoft Photos (`Microsoft.Windows.Photos`) | Installed, 2608.1401.21.0, Store-signed, `runFullTrust`. Application `App` runs `Photos.exe` (`Windows.FullTrustApplication`). Never run: `LocalState` is empty, so there is no `MediaDb.v1.sqlite`. `Settings\settings.dat` is 8,192 bytes. `Microsoft.PhotosLegacy` and `Microsoft.OneDrive.Photos` are not installed. |
| Windows Media Player Legacy | `%ProgramFiles%\Windows Media Player\wmplayer.exe` is present. `HKCU\Software\Microsoft\MediaPlayer` has subkeys `Player` (0 values), `Player\Settings` (1 value, `Client ID`) and `Preferences` (1 value). `RecentFileList` and `RecentURLList` are absent. `%LOCALAPPDATA%\Microsoft\Media Player` holds 12 `.wpl` sync-playlist templates and no library database. |
| GTK recent list | `%LOCALAPPDATA%\recently-used.xbel` is absent. |
| VLC, MPC-HC, MPC-BE, PotPlayer, foobar2000, AIMP, IrfanView, XnView MP, Paint.NET, GIMP, Audacity, HandBrake, OBS Studio, Acrobat Reader, Foxit, SumatraPDF, PDF-XChange, LibreOffice | **Not installed.** The 50 Uninstall entries (HKLM, WOW6432Node and HKCU) match none of them. None of 44 checked per-user and program folders exists. None of 19 checked HKCU vendor keys exists. No Store package exists for VLC or Paint.NET. |

Because only two unused inbox apps are present, every path below comes from vendor source, vendor documentation or community reports. Every proposal is **untested on a real profile**. Seeded profiles on the dev mirror come first (Open questions).

## 3. Apps

### 3.1 VLC media player (3.0.x; 4.x notes)

**Install, portable and Store builds**
- The installed build and the ZIP build without a `portable` folder use `%APPDATA%\vlc` (`config_GetAppDir`, CSIDL_APPDATA + `\vlc`) [VERIFIED: S2].
- If a folder named `portable` exists beside `vlc.exe`, VLC uses it instead [VERIFIED: S2].
- The Qt settings file is opened with `QSettings(IniFormat, UserScope, "vlc", "vlc-qt-interface")`. Its path is the config folder with a trailing `\vlc` chopped off, "the "\vlc" dir is added again by QSettings" [VERIFIED: S1 qt.cpp].
  - Installed, that gives `%APPDATA%\vlc\vlc-qt-interface.ini`.
  - In portable mode the path does not end in `\vlc`, so the file is `<exe folder>\portable\vlc\vlc-qt-interface.ini`, next to `portable\vlcrc` [INFERENCE: S1, S2].
- The 4.x code does the same [VERIFIED: S3 qt.cpp].
- Process: `vlc.exe`.
- The latest stable release is 3.0.24. 4.0 is not released [VERIFIED: S5].
- The UWP Store app (identity `VideoLAN.VLC`) is a different code base. Its history is in its package `LocalState` (open question).

**Where history lives (3.x)**

| Location | Holds | Class | Written | Evidence |
|---|---|---|---|---|
| `vlc-qt-interface.ini` `[RecentsMRL]` `list` | Recent media URLs (MRLs), newest first, at most 30. The menu shows 10 | History | On every `addRecent`, on `clear`, and in the destructor at exit | VERIFIED: S1 recents.cpp, recents.hpp `RECENTS_LIST_SIZE 30`, menus.cpp |
| `vlc-qt-interface.ini` `[RecentsMRL]` `times` | A parallel list of resume times in seconds (`-1` = none), same index as `list` | History (resume) | With `list`; `setTime` saves only at the next save | VERIFIED: S1 recents.cpp |
| `vlc-qt-interface.ini` `[OpenDialog]` `netMRL` | Network-stream URLs typed in Open Network Stream (combo box, max 10) | History | When the dialog panel is destroyed, if `qt-recentplay` is on | VERIFIED: S1 open_panels.cpp |
| `vlc-qt-interface.ini` `[General]` `filedialog-path` | Last folder used in the open dialogs (a QUrl) | History | At exit. **Removed** at exit when `qt-recentplay` is off | VERIFIED: S1 qt.cpp |
| `vlc-qt-interface.ini` `[General]` `file-dialog-state` | `QFileDialog::saveState()` of the embedded file panel: layout, plus Qt's visited-folder history | State with history inside (binary) | When the panel is destroyed | VERIFIED: S1 open_panels.cpp; INFERENCE: Qt saves history in the state |
| `vlc-qt-interface.ini` other groups (`MainWindow`, `OpenDialog/size`, toolbars, `updatedate`, `last-playlist-ext`) | Interface settings and state | Refuse | - | VERIFIED: S1 |
| `vlcrc` | Preferences, including `qt-recentplay`, `qt-recentplay-filter`, `qt-continue` | Settings, refuse | - | VERIFIED: S1 qt.cpp |
| `ml.xspf` | Media library playlist | Data, refuse | - | note 03 (S44/C14 there) |
| `art\`, `crashdump\` | Album-art cache, crash dumps | Cache (note 03) | - | note 03 |

**Format and rewrite.** This is a QSettings INI file.
- Group names become sections: `RecentsMRL/list` is written as `[RecentsMRL]` `list=`.
- Top-level keys sit in `[General]`.
- QUrl values are written as `@Variant(...)`.
- Because `RecentsMRL` saves its whole in-memory list on each add and at exit, an edit made while VLC runs is lost. **Close `vlc.exe` first** [VERIFIED: S1; INFERENCE for QSettings serialization].

**Data next to it:** `ml.xspf` and saved playlists are data. Resume times are coupled to the recent list. VLC's own Clear empties both lists [VERIFIED: S1 `RecentsMRL::clear`], so Fettle should do the same and say so.

**The app's own controls**
- Media > Open Recent Media > Clear (`&Clear`) [VERIFIED: S1 menus.cpp].
- Tools > Preferences > Interface > "Privacy / Network Interaction":
  - "Save recently played items" (`qt-recentplay`). When it is off, VLC clears the list at start and removes `filedialog-path` at exit.
  - "Filter:" (`qt-recentplay-filter`, a regular expression).
  - "Continue playback?" (`qt-continue`: Never, Ask or Always) [VERIFIED: S1 qt.cpp, sprefs_interface.ui, simple_preferences.cpp].

**VLC 4.x**
- `qt-recentplay`, `qt-recentplay-filter` and `qt-continue` are obsolete. They are replaced by the core options `save-recentplay` and `restore-playback-pos` [VERIFIED: S3 qt.cpp, S4 libvlc-module.c].
- `recents.cpp` is gone. Recent media come from the media library (`MLRecentMediaModel`, cleared with `vlc_ml_clear_history`) [VERIFIED: S3].
- The library database is `%APPDATA%\vlc\ml\ml.db` (`VLC_USERDATA_DIR` + `/ml/ml.db`) [VERIFIED: S4 medialibrary.cpp, dirs.c].
- `OpenDialog/netMRL` and `filedialog-path` stay in the INI. The Network panel gains a clear-history button [VERIFIED: S3 open_panels.cpp, mainctx.cpp].
- So for 4.x, recent media and resume are a **GAP (SQLite)**. Point to the app's own history view.

**Fettle**
- Item `app.vlc.history`, risk low, off by default.
- Action: `inisection` on `%APPDATA%\vlc\vlc-qt-interface.ini`:
  - `removeSection` `RecentsMRL`;
  - `removeKeys` `OpenDialog`/`netMRL`;
  - `removeKeys` `General`/`filedialog-path`.
- Leave `file-dialog-state` out of v1, because it also holds layout.
- `requireClosed` `vlc.exe`. Detect: `path` `%APPDATA%\vlc\vlc-qt-interface.ini`.
- Description: "also forgets where you stopped in each recent file".
- Portable builds are out of reach.

**Other cleaners:** winapp2's VLC entry deletes caches, art, crash dumps and Store-package caches and logs, and backup copies of the Qt INI. It does not clear the recent list inside the INI [COMMUNITY: C24]. BleachBit has a VLC cleaner (coverage not re-read for this note) [COMMUNITY: C23].

### 3.2 MPC-HC (clsid2 fork, 2.x)

**Where settings live** [VERIFIED: S6 Profile.cpp]
- MPC-HC runs in INI ("portable") mode if `<exe-basename>.ini` exists beside the executable. Otherwise it runs in registry mode under `HKCU\Software\MPC-HC\MPC-HC`.
- From 2.8.0 (2026-08-10), INI mode moves MediaHistory into `<exe-basename>.history.ini` [VERIFIED: S6 mplayerc.cpp `SetupHistoryStore`, S9].
  - That file is beside the exe, or in `%APPDATA%\MPC-HC\` when the option `HistoryInAppData` is set or the program folder is not writable (`ResolveHistoryIniPath`) [VERIFIED: S6].
  - Registry mode keeps history inside the settings key.
- Process: `mpc-hc64.exe` or `mpc-hc.exe` [ASSUMPTION: release file names, consistent with the `<exe-basename>.ini` rule].

**Where history lives**

| Location (registry mode; the INI section has the same name) | Holds | Class | Evidence |
|---|---|---|---|
| `HKCU\Software\MPC-HC\MPC-HC\MediaHistory\<hash>`, values `Filename`, `Filename001`.., `Title`, `Cue`, `Sub001`.., `FilePosition`, `DVDPosition`, `abRepeat.positionA`/`B`/`dvdTitle`, `AudioTrackIndex`, `SubtitleTrackIndex`, `LastOpened`. The `MediaHistory` key itself has value `LastAdded` | Recent files (default 100, `RecentFilesNumber`) **and** resume positions and track choices | History (resume inside) | VERIFIED: S7 `WriteMediaHistoryEntry`, `MRU(L"MediaHistory", ...)` |
| `...\PlaylistHistory\<hash>` | Position in external playlists | History (resume) | VERIFIED: S7 `PurgePlaylistHistory` |
| `...\Recent Dub List`, values `Dub1`-`Dub20` | Recent "dub" (extra audio) files from the Open dialog | History | VERIFIED: S7 `MRUDub(0, _T("Recent Dub List"), _T("Dub%d"), 20)` |
| `...\Recent File List`, values `File%d`, `Title%d`, `Cue%d`, `File%d,%d`; and `Settings` values `File Name %d`, `File Position %d` | Legacy recent list and positions. Migrated into MediaHistory and deleted by `MigrateLegacyHistory` | History (old builds only) | VERIFIED: S7 `ReadLegacyMediaHistory`, `ReadLegacyMediaPosition` |
| `...\Settings` `LastOpenDir` | Defined, but its read and write are commented out | Not used | VERIFIED: S7 |
| `...\Favorites\Files`, `\DVDs`, `\Devices` | Favourites, optionally with a position (`RememberPosition`) | **Data, refuse** | VERIFIED: S7 SettingsDefines.h |
| `default.mpcpl` (in `%APPDATA%\MPC-HC` or beside the exe) | Saved playlist restored at start (`RememberPlaylistItems`) | **Data, refuse** | VERIFIED: S8 PlayerPlaylistBar.cpp, S6 `GetAppSavePath` |
| `Settings` `KeepHistory`, `RecentFilesNumber`, `HistoryMaxAgeDays`, `HistoryExcludeFilter`, `RememberFilePos` and similar | Settings | Refuse | VERIFIED: S7 |

**Format and rewrite.**
- Registry mode writes entries as they change, from an in-memory array (`rfe_array`). An edit made while the player runs is written back at its next update.
- INI mode caches the whole file and flushes it on change and at exit. The file is UTF-8 with BOM and CRLF line endings, and starts with `; MPC-HC` [VERIFIED: S6 `CProfile::Flush`].
- **Close the player first.**

**The app's own controls**
- File > Recent Files > "Clear list" (asks "Are you sure that you want to delete recent files list?"). `ClearRecentFiles` empties MediaHistory and the dub list, and also the Windows "Recent" jump list [VERIFIED: S7, S8 mpc-hc.rc].
- Options > Player > History:
  - "Keep history of recently opened files". Turning it off clears the list and stops Windows recent documents.
  - "Remember File position" [VERIFIED: S8 PPagePlayer.cpp, mpc-hc.rc].
- Options > Advanced:
  - `HistoryMaxAgeDays` (default 365);
  - `HistoryExcludeFilter` ("Files and URLs whose full path contains any of them are not added to the recent files list, the resume position history, or the Windows recent documents list") [VERIFIED: S8].
- A History dialog has "Clear all history" [VERIFIED: S8].

**Versions**
- 2.8.0 and later split the history INI.
- Builds before the MediaHistory rework used `Recent File List`. New builds migrate and delete it.
- The original MPC-HC 1.7.x uses the same `HKCU\Software\MPC-HC\MPC-HC` root [INFERENCE: S6 comment "historical location"].

**Fettle**
- Item `app.mpchc.history`, risk low.
- Description: "forgets resume positions too; favourites and the saved playlist are kept".
- Actions (all work today):
  - `regkey` `delete` on `HKCU\Software\MPC-HC\MPC-HC\MediaHistory`, `...\PlaylistHistory`, `...\Recent Dub List` and `...\Recent File List`;
  - `files` on `%APPDATA%\MPC-HC`, patterns `mpc-hc64.history.ini` and `mpc-hc.history.ini`, `recurse` false. These files hold only MediaHistory [VERIFIED: S6].
- INI files beside a portable exe are out of reach.
- The pre-2.8 `[MediaHistory\*]` sections inside a main INI would need `inisection` with a prefix. That INI is always beside the exe, so it is out of reach anyway.
- `requireClosed` `mpc-hc64.exe`, `mpc-hc.exe`.
- Detect: `regkey` `HKCU\Software\MPC-HC\MPC-HC`, or `path` `%APPDATA%\MPC-HC`.

**Other cleaners:** winapp2's "Media Player Classic" entry covers crash dumps and legacy Gabest DVD positions. It does not cover MediaHistory [COMMUNITY: C24]. BleachBit: no MPC cleaner was seen [COMMUNITY: C23].

### 3.3 MPC-BE

**Where settings live**
- INI mode if `<exe>.ini` (`mpc-be64.ini` or `mpc-be.ini`) exists beside the exe. Otherwise registry mode under `HKCU\Software\MPC-BE` [VERIFIED: S11 Profile.cpp].
- History, favourites and playlists go to `GetAppSavePath`: the program folder in INI mode, else `%APPDATA%\MPC-BE\` (FOLDERID_RoamingAppData) [VERIFIED: S10 mplayerc.cpp].
- Process: `mpc-be64.exe` or `mpc-be.exe` [ASSUMPTION].

**Where history lives**

| Location | Holds | Class | Evidence |
|---|---|---|---|
| `%APPDATA%\MPC-BE\history.mpc_lst` | `; MPC-BE History File 0.1`, then `[NNN]` sections with `Path`, `Title`, `DVDId`, `DVDPosition`, `DVDState`, `Position`, `AudioNum`, `SubtitleNum`, `AudioPath`, `SubtitlePath`. 100-900 entries (`HistoryEntriesMax`) | History (resume inside). **A whole file of history** | VERIFIED: S10 HistoryFile.cpp, mplayerc.cpp `MPC_HISTORY_FILENAME` |
| `HKCU\Software\MPC-BE\Settings` values `LastOpenDir`, `LastSavedPlaylistDir`, `LastOpenFilterDir` (and the obsolete `LastOpenFile`, which MPC-BE deletes itself) | Last folders | History | VERIFIED: S11 SettingsDefines.h, AppSettings.cpp |
| `%APPDATA%\MPC-BE\favorites.mpc_lst` | Favourites with positions | **Data, refuse** | VERIFIED: S10 |
| `%APPDATA%\MPC-BE\Playlists\*.mpcpl`, `playlists.mpc_lst` | Playlists and their configuration | **Data, refuse** | VERIFIED: S10 `CPlaylistConfigFile` |
| `HKCU\Software\MPC-BE\Logins` | Saved logins | **Data, refuse** | VERIFIED: S11 `IDS_R_LOGINS` |

**Format and rewrite.**
- `history.mpc_lst` is written UTF-8. `SaveSessionInfo` re-reads the file before every write and then rewrites it [VERIFIED: S10]. So deleting it while MPC-BE runs mostly holds, but an in-memory copy can come back [INFERENCE].
- The `Settings` values are written by `SaveSettings` at exit [VERIFIED: S11 AppSettings.cpp].
- **Close first.**

**The app's own controls**
- File > Recent Files > "Clear list". `OnRecentFileClear` calls `CMpcLstFile::Clear()`, which **deletes the file** (`_wremove`). It also empties the jump list and `strLastOpenFile` [VERIFIED: S12 MainFrm.cpp, S10].
- The History dialog has "Remove selected" and a clear command [VERIFIED: S12 HistoryDlg.cpp, mplayerc.rc].
- Options > Player > History: "Keep history of recently opened files", "Remember DVD position", "Remember File position" [VERIFIED: S12 mplayerc.rc].

**Versions.** The history file was added in February 2021 (r6034) [VERIFIED: S13]. Older builds kept lists in the settings store (open question).

**Fettle**
- Item `app.mpcbe.history`, risk low. It works today:
  - `files` on `%APPDATA%\MPC-BE`, pattern `history.mpc_lst`, not recursive. This is the same thing MPC-BE's own Clear does.
  - `regkey` `values` on `HKCU\Software\MPC-BE\Settings`, names `LastOpenDir`, `LastSavedPlaylistDir`, `LastOpenFilterDir`.
- `requireClosed` `mpc-be64.exe`, `mpc-be.exe`. Detect: `regkey` `HKCU\Software\MPC-BE`, or `path` `%APPDATA%\MPC-BE`.
- Portable builds are out of reach.

**Other cleaners:** winapp2's MPC entry detects MPC-BE but cleans only crash dumps [COMMUNITY: C24].

### 3.4 PotPlayer (closed source)

- **Settings location.** Settings are in `HKCU\Software\DAUM\PotPlayerMini64` (64-bit) or `...\PotPlayerMini` (32-bit). With Preferences > General "store settings to INI file", they go to `PotPlayerMini64.ini` instead [COMMUNITY: C19]. Users disagree on whether that INI is beside the exe or under `%APPDATA%` [COMMUNITY: C19].
- **Process.** `PotPlayerMini64.exe`. Some builds also ship `PotPlayer64.exe` [COMMUNITY: C19].
- **History.** No vendor or independent non-cleaner source names the value or key that holds recent files, resume positions or the playlist history. The playlist and favourites are user data [COMMUNITY: C20].
- **Fettle.** No item. Treat it as an open question: inspect a seeded install on the dev mirror.
- **Other cleaners.** winapp2 has a PotPlayer entry covering logs, a history folder and a resume-position registry key [COMMUNITY: C24]. Fettle may not copy those paths (brief), so a vendor-independent confirmation is needed first.

### 3.5 foobar2000

- **Profile folder.**
  - v2.0 and later, non-portable: `%APPDATA%\foobar2000-v2` [VERIFIED: S14].
  - Portable (1.6 and later): the `profile` subfolder of the install folder [VERIFIED: S14].
  - 1.x, non-portable: `%APPDATA%\foobar2000` [COMMUNITY: C21].
- **History.**
  - foobar2000 has no recent-files menu.
  - v2.0 adds an "Internet Radio dialog (File menu)" that "remembers previously played Internet radio streams" [VERIFIED: S14].
  - All v2 configuration is in `config.sqlite` ("there aren't any cfg files anymore") [COMMUNITY: C21]. The stream list is therefore probably a row in that database [INFERENCE].
  - v1 uses binary `.cfg` files [COMMUNITY: C21].
- **Data, refuse.** Playlists (v2 saves them instantly in a new internal format [VERIFIED: S14]), the media library and index, and playback statistics.
- **Fettle.** No item. **GAP: SQLite.** v1 is a refused binary format.
- **Other cleaners.** winapp2 deletes logs, crash reports, caches, update downloads **and** a play-count file and autobackups. Fettle should treat the last two as data [COMMUNITY: C24].

### 3.6 AIMP (closed source)

- **Files.** User files are in `%APPDATA%\AIMP`: `AIMP.ini` and `PLS\Default.aimppl4` (the playlist) [COMMUNITY: C22].
- **Search history.** AIMP's quick search "keeps 10 recently used search queries" [COMMUNITY: C22, vendor blog seen only as a search excerpt; aimp.ru did not resolve]. Where it stores them is not known.
- **Resume.** "Resume player state" is a startup option [COMMUNITY: C22].
- **Data, refuse.** Playlists (`PLS\*.aimppl4`), the music library, bookmarks and play statistics.
- **Fettle.** No item. Open question.
- **Other cleaners.** winapp2 deletes AIMP `.bak` files and a backup folder [COMMUNITY: C24].

### 3.7 Media Player, the new Store app (`Microsoft.ZuneMusic`)

- **Process.** `Microsoft.Media.Player.exe`. It is a UWP app [MEASURED: manifest].
- **History**
  - `%LOCALAPPDATA%\Packages\Microsoft.ZuneMusic_8wekyb3d8bbwe\LocalState\MediaPlayer.db` is a SQLite database in WAL mode [COMMUNITY: C1, C2]:
    - Table `File` holds the URIs of recently played files.
    - Table `RecentlyPlayed` holds `Id`, `ItemType` (4 = audio, 5 = video) and `PlayedTime`.
    - The same database also holds `Album` and `Video`, which are the library.
  - `AppState.json` holds the last file and its position. Its folder and key names were not confirmed [COMMUNITY: C1].
- **Data, refuse.**
  - The library and playlists in the same database.
  - Deleting the `-wal` file, as one guide suggests, can lose committed changes that are not yet written to the main file [INFERENCE].
- **The app's own controls**
  - Right-click an item on Home > Remove.
  - Settings > Privacy > "Remember recent media", from 11.2409.11.0. Sources disagree on whether turning it off also clears the list [COMMUNITY: C3].
- **Versions.** No link to legacy WMP's registry lists [INFERENCE].
- **Fettle**
  - No item. **GAP: SQLite.** Point to the setting.
  - `bloat.ms.zunemusic` removes the package and its database. That is correct for a removal item.
  - `sys.temp.appx` reaches only `TempState`.
- **Other cleaners.** winapp2's "Windows Media Player" entry targets this package and deletes database-style files, which would take the library too [COMMUNITY: C24].

**Windows Media Player Legacy** (`wmplayer.exe`)
- `HKCU\Software\Microsoft\MediaPlayer\Player\RecentFileList` and `RecentURLList` [VERIFIED: S16]. Fettle's `exp.applets` already deletes both keys and the `Settings` values `OpenDir` and `SaveAsDir`.
- The app's own control is Organize > Options > Privacy > Clear History [VERIFIED: S16]. It also deletes the user's edits to CD/DVD media information, so Fettle's narrower deletion is better.

### 3.8 Microsoft Photos (`Microsoft.Windows.Photos`)

- **Process.** `Photos.exe`, full trust, Windows App SDK [MEASURED: manifest]. The UWP version also ran `PhotosService.exe` [VERIFIED: S17].
- **Versions**
  - In October 2026 Microsoft announced a new Photos app [VERIFIED: S18]. The press reports that it is package `Microsoft.OneDrive.Photos` and that the existing app becomes "Photo Viewer" [COMMUNITY: C6].
  - Neither the new package nor `Microsoft.PhotosLegacy` is on this PC [MEASURED].
- **State.** `LocalState\MediaDb.v1.sqlite` holds indexed items, indexed folders, albums (with created, updated and viewed dates), people and person names [COMMUNITY: C5]. It is **data, refuse**.
- **History.** No recent-file, search or last-folder list was found in any source. The traces Photos leaves are Windows' own Recent items and jump lists, which Fettle already covers.
- **Fettle.** No history item.
  - `rep.appreset.windows.photos` already says albums kept only in the app are lost.
  - winapp2's "Windows Photos" entry deletes the database and would take albums and the index [COMMUNITY: C24].

### 3.9 IrfanView (closed source)

**Where the INI lives**
- The file is `i_view64.ini` (64-bit) or `i_view32.ini` (32-bit).
- The program folder always has one. If its `[Others]` section has `INI_Folder=<folder>` (environment variables allowed), that folder holds the real file. The installer usually sets `%APPDATA%\IrfanView` [VERIFIED: S19].
- `/ini=<folder>` overrides the location [VERIFIED: S21].
- "Every IrfanView version is portable" [VERIFIED: S19].
- A Store build exists [COMMUNITY: C8]. Under MSIX the file would be under the package's `LocalCache\Roaming` [INFERENCE: S15].
- Process: `i_view64.exe` or `i_view32.exe`.

**Format.** The FAQ says the INI must be "Unicode UTF-16 LE (or ANSI)" [VERIFIED: S19]. `inisection` must keep the BOM and the encoding. Treat the file as rewritten at exit and **close first** [INFERENCE].

| Section / key | Holds | Class | Evidence |
|---|---|---|---|
| `[RecentFiles]` `File0`-`File14` | Recent files (help: at most 15) | History | COMMUNITY: C7; VERIFIED: S20 (count) |
| `[MRUD]` (key names not confirmed, perhaps `Dir0`..) | Recent folders in the Open/Save dialogs (at most 20) | History | COMMUNITY: C7; VERIFIED: S20 (count) |
| `[Copy-Move]` `CopyDir`, `MoveDir`; `[Open]` `OpenDir`; `[Save]` `SaveDir` | Last folders. `SaveDir` can also hold the literal word `OpenDir`, a setting | History (keep the literal value) | COMMUNITY: C7 |
| `[Others]` `UseMRUFs`, `UseMRUDs`, `StartFolder`, `INI_Folder`; `[Registration]`; all other sections | Switches, licence, settings | Refuse | COMMUNITY: C7; VERIFIED: S19 |

**The app's own controls.** Options > Properties > Miscellaneous: Show "Recent files" in the File menu, Show "Recent folders" in the Open/Save dialog, and Clear "Recent folders" list [VERIFIED: S20]. The FAQ warns that "washer" tools wash too much [VERIFIED: S19].

**Fettle.** Item `app.irfanview.history`, low risk. **Deferred** until the key names are confirmed on a seeded install.
- `inisection` on `%APPDATA%\IrfanView\i_view64.ini` and `i_view32.ini`.
- `clearSection` `RecentFiles` and `MRUD`. Nothing else in v1.
- `requireClosed` `i_view64.exe`, `i_view32.exe`.
- If the program-folder INI points elsewhere with `INI_Folder`, Fettle cannot follow it without parsing that INI first (open question).
- winapp2 and BleachBit: no IrfanView entry [COMMUNITY: C23, C24].

### 3.10 XnView MP

- **Where the INI lives.** `%APPDATA%\XnViewMP\xnview.ini`. Tools > Settings > Integration can choose the program folder instead, and `-ini <path>` overrides both [COMMUNITY: C9].
- **Format and rewrite.** A Qt INI (`[%General]`, `@ByteArray()`), rewritten at every close [COMMUNITY: C9].
- **Process.** `xnviewmp.exe` [COMMUNITY: C9].
- **No Store build was found.**

**Where history lives** [COMMUNITY: C9, C10]
- History:
  - `[Start]` `RecentFiles`, `History` (folders) and `LastFilename`;
  - `[toolbarSearch]` `recentSearches`;
  - `[File]` `History` (copy/move-to folders);
  - `[Convert]` `History`;
  - `[Viewer]` `saveFolder`.
- State or settings, refuse: `[Start]` `PathBrowser` (where the browser opens), the `session*` keys (saved tabs), `[%General]` `maxRecent`, `purgeRecent`, and `[CatSets]`.
- Data, refuse:
  - `XnView.db`, the catalog: categories, ratings, tags and labels;
  - `default.keys`, `default.bar` and favourites.
- `Thumb.db` is a cache.

**The app's own controls.** Tools > Settings > Interface > Recent files has "Purge 'Recent files and folders' on exit" and "Purge now" [COMMUNITY: C9, C10]. A purge bug was fixed in 1.8.1 [COMMUNITY: C9].

**Fettle.** Item `app.xnviewmp.history`, **deferred**, because every key name is from community samples.
- Action: `inisection` `removeKeys` for the history keys above.
- `requireClosed` `xnviewmp.exe`.
- Until the names are confirmed, point to "Purge 'Recent files and folders' on exit".
- winapp2's "XnView" entry also deletes the database files, which would take the catalog [COMMUNITY: C24].

### 3.11 Paint.NET

- **Installed 4.x and 5.x.** Settings are in `HKCU\Software\paint.net` [COMMUNITY: C11, staff reply].
  - Open Recent uses values `File/MostRecent/Path0`-`Path9` and `File/MostRecent/Thumbnail0`-`Thumbnail9` [COMMUNITY: C11].
  - The thumbnails are base64 PNG images of the recent images. That makes them as private as the paths.
  - The docs confirm a list of the last ten images with thumbnails [VERIFIED: S23].
  - A last-folder value exists, but no source names it.
- **3.x.** `MRUMax` and `LastFileDialogDirectory` [COMMUNITY: C11, a mirror of the 3.36 source].
- **Portable** (4.0.17 and later). `PaintDotNet.EnablePortableMode=true` in `PaintDotNet.exe.config` stores settings in `PaintDotNet.AppSettings.json` beside the exe [VERIFIED: S22]. In 5.x the flag moved to `PaintDotNet.Configuration.json` [COMMUNITY: C11]. Fettle cannot reach portable builds.
- **Store build.** HKCU writes are virtualized into the package [VERIFIED: S15]. Fettle would need `apphive` (GAP).
- **Process.** `PaintDotNet.exe`.
- **The app's own controls.** File > Open Recent > Clear [VERIFIED: S23]. There is no setting to turn the list off [VERIFIED: S23].

**Fettle**
- Item `app.paintnet.recent`, low risk, after the names are confirmed on the dev mirror.
- Action: `regkey` `values` on `HKCU\Software\paint.net` with the 20 names listed above. This works today, because the names are exact.
- `requireClosed` `PaintDotNet.exe`. Detect: `regkey` `HKCU\Software\paint.net`.
- winapp2's "Paint.NET" entry covers the thumbnails and the last-folder value [COMMUNITY: C24].

### 3.12 GIMP 2.10 and 3.x

**Profile folder**
- 2.10: `%APPDATA%\GIMP\2.10`. 3.x: `%APPDATA%\GIMP\<major.minor>` (3.0, 3.2).
- `GIMP2_DIRECTORY` and `GIMP3_DIRECTORY` override it [VERIFIED: S26 gimpenv.c, meson.build].
- There is no portable mode.
- Store (MSIX):
  - Older builds used `%LOCALAPPDATA%\Packages\GIMP<id>\LocalCache\Roaming\GIMP` [VERIFIED: S28].
  - Current builds use the real `%APPDATA%\GIMP` (`virtualization:ExcludedDirectory`) [VERIFIED: S26 AppxManifest.xml, S28].
- Processes: `gimp-2.10.exe`, `gimp-3.0.exe`, `gimp-3.exe`, `gimp.exe` [ASSUMPTION/COMMUNITY]. Match `gimp*.exe`.

**Where history lives**

| Location | Holds | Class | Evidence |
|---|---|---|---|
| `%LOCALAPPDATA%\recently-used.xbel` | Document History. GIMP has had no own `documents` file since 2.6. It adds `<bookmark href="file:///...">` entries whose `<bookmark:applications>` include `<bookmark:application name="GNU Image Manipulation Program" ...>`, group `Graphics`. **The file is shared with every GTK app** | History (mixed file) | VERIFIED: S24 gui-vtable.c, S27, S30 gtkrecentmanager.c (`recently-used.xbel` in `g_get_user_data_dir()`, which is LocalAppData on Windows), gbookmarkfile.c |
| `<profile>\action-history` | Action search history (`history-item` lines). Written at exit | History, **a whole file** | VERIFIED: S25 gimpaction-history.c |
| `<profile>\colorrc` | Colour history palette | History-like. Leave it out of v1 | VERIFIED: S25 gimp-palettes.c |
| Filters "Recently Used" | Memory only | Nothing to clean | VERIFIED: S25 gimp-filter-history.c |
| `%LOCALAPPDATA%\Microsoft\Windows\INetCache\thumbnails\` | Thumbnails of opened files (`g_get_user_cache_dir()/thumbnails`) | Cache with a trace of opened files. Never touch `INetCache` itself | VERIFIED: S26 gimpthumb-utils.c, S30 gutils.c |
| `sessionrc`, `contextrc`, `devicerc`, `tool-options\`, `templaterc`, `filters\*.settings`, `gimprc`, `shortcutsrc`/`menurc`, `tags.xml`, brushes, patterns, palettes | Layout, presets, templates, resources | **Refuse** | VERIFIED: S24-S26 |

**The app's own controls**
- Document History dialog > "Clear the entire file history" (asks "Clear the Recent Documents list?"). It removes only items that list GIMP as an application [VERIFIED: S24 documents-commands.c, S29].
- Edit > Preferences > System Resources > "Keep record of used files in the Recent Documents list" [VERIFIED: S29, S24 gimpdocumentlist.c].
- Edit > Preferences > Help System > Action Search > "Clear Action History" [VERIFIED: S29].

**Fettle.** Item `app.gimp.history`, low risk.
- **Works today:** `files` on `%APPDATA%\GIMP\*`, pattern `action-history`, not recursive. The wildcard folder segment is resolved by `Resolve-FettleDirs`.
- **GAP:** `xmlnode` on `%LOCALAPPDATA%\recently-used.xbel`. Remove each `bookmark` whose `info/metadata/bookmark:applications/bookmark:application/@name` is `GNU Image Manipulation Program`, exactly as GIMP's own Clear does. Keep all other apps' bookmarks.
- `requireClosed` `gimp*.exe`. Other GTK apps also write the XBEL, so the atomic replace with a hash re-check (editors-tools 4.0 rule 6) is essential.
- Detect: `path` `%APPDATA%\GIMP`.
- winapp2's "GIMP" entry covers logs, temp files, recent history and thumbnails. BleachBit cleans only GIMP's temp folder [COMMUNITY: C23, C24].

### 3.13 Audacity

**3.x (3.0-3.7)**
- Config folder: `%APPDATA%\audacity\` holds `audacity.cfg`, `pluginregistry.cfg`, `pluginsettings.cfg` and `lastlog.txt` [VERIFIED: S32 FileNames.cpp, S31 AudacityApp.cpp, S35].
- Portable: a `Portable Settings` folder beside the exe [VERIFIED: S32].
- Process: `Audacity.exe` [ASSUMPTION].
- The Store listing is the Win32 app, so the paths are the same [COMMUNITY: C26; INFERENCE].
- **Format.** wxFileConfig INI. Nested groups are written as `[Group/Sub]`, and backslashes in values are escaped `\\` [VERIFIED: S36, S31]. An edit must keep the escaping.

| Location | Holds | Class | Evidence |
|---|---|---|---|
| `audacity.cfg` `[RecentFiles]` `file01`-`file12` (the highest number is the newest) | Recent projects and files. The group is deleted and rewritten at exit by `FileHistory::Save`, so **edits made while Audacity runs are lost** | History, a whole section | VERIFIED: S31 FileHistory.cpp, AudacityApp.cpp `OnExit` |
| `[Directories/Open]`, `[Directories/Save]`, `[Directories/Import]`, `[Directories/Export]` key `LastUsed` | Last folders | History | VERIFIED: S32 FileNames.cpp |
| The same sections' `Default` keys; `[Directories/MacrosOut]` | User-chosen folders | Settings, refuse | VERIFIED: S32 |
| `[ActiveProjects]` `1`..`n` | Open projects, used for crash recovery | **Data, refuse** | VERIFIED: S32 ActiveProjects.cpp |
| `%LOCALAPPDATA%\Audacity\SessionData` | Unsaved projects | **Data, refuse** | VERIFIED: S32 TempDirectory.cpp, S35 |
| `*.aup3` (with `-wal`, `-shm`), `pluginsettings.cfg` | Projects, user presets | **Data, refuse** | VERIFIED: S32, S35 |

**2.x**
- The same `[RecentFiles]` keys [VERIFIED: S33].
- Last folders are root keys `DefaultOpenPath` and `DefaultExportPath`, which sit before the first section [VERIFIED: S33].
- `%APPDATA%\audacity\AutoSave\` is data [VERIFIED: S33].

**4.x** (a new Qt app; "Audacity4")
- The recent list is `recent_files.json` in the app-local data folder, probably `%LOCALAPPDATA%\Audacity\Audacity4\` [VERIFIED: S34 file name and format; INFERENCE: path]. It is a whole file of history.
- The settings INI keys `project/recentList`, `project/paths/lastprojects` and `application/paths/lastSavedProjectsPath` are history [VERIFIED: S34].
- Audacity 4 does not touch `audacity.cfg` [VERIFIED: S34].

**The app's own controls**
- File > Recent Files > Clear [VERIFIED: S35, S31].
- There is no setting to turn the list off.
- Setting a Default folder in Preferences > Directories stops the "last used" folder [VERIFIED: S35].

**Fettle**
- Item `app.audacity.history`, low risk. **GAP:** `inisection` on `%APPDATA%\audacity\audacity.cfg`:
  - `removeSection` `RecentFiles`;
  - `removeKeys` `LastUsed` in the four `Directories/*` sections;
  - for 2.x, root-level `DefaultOpenPath` and `DefaultExportPath`.
- `requireClosed` `Audacity.exe`.
- When 4.x ships, add `files` on its `recent_files.json` after measuring the real path.
- winapp2 covers a log, crash reports and a legacy default-folder value. BleachBit has no cleaner (its `audacious` cleaner is a different app) [COMMUNITY: C23, C24].

### 3.14 HandBrake (Windows GUI)

- **Folders.**
  - Installed: `%APPDATA%\HandBrake\`. Nightly builds use `%APPDATA%\HandBrake\Nightly\` [VERIFIED: S38 DirectoryUtilities.cs].
  - Portable: `portable.ini` in the **current working folder**, with `storage.dir` and `tmp.dir` [VERIFIED: S38 Portable.cs].
- **Store.** There is no official Store build.
- **Processes.** `HandBrake.exe` [VERIFIED: S38 GeneralUtilities.cs]. `HandBrake.Worker.exe` runs when process isolation is on [INFERENCE].

**Where history lives**
- `settings.json` is a flat JSON dictionary [VERIFIED: S37 UserSettingService.cs]:
  - `"mruFileScanMru"` is the folder of the last Open Source file pick.
  - `"mruFileSaveMru"` is the last destination folder.
  - The keys are `"mru" + Constants.FileScanMru` and `"mru" + Constants.FileSaveMru`. `""` is the value HandBrake writes itself when it clears them [VERIFIED: S37 ViewModelBase.cs, Constants.cs, MainViewModel.cs].
  - No other MRU exists [VERIFIED: S37].
- **Rewrite.** Every setting change calls `Save()`, which writes the whole file from memory [VERIFIED: S37]. **Close first.**

**Data, refuse**
- `presets.json` and its `.archive` copies (custom presets) [VERIFIED: S38 PresetService.cs].
- Queue recovery files `hb_queue*.json` [VERIFIED: S38 QueueRecoveryHelper.cs].
- The keys `autoNamePath`, `SaveLogCopyDirectory`, `VLC_Path` and `SendFileTo` are settings.
- `logs\*.txt` are logs with source paths. That is a separate logs item at most.

**The app's own controls.** There is none for the MRU [VERIFIED: S37 OptionsViewModel.cs].

**Fettle**
- Item `app.handbrake.history`, low risk.
- **GAP:** a minimal `jsonkey` that sets top-level string keys `mruFileScanMru` and `mruFileSaveMru` to `""` in `%APPDATA%\HandBrake\settings.json` and `%APPDATA%\HandBrake\Nightly\settings.json`.
- `requireClosed` `HandBrake.exe`.
- winapp2 covers temp files, logs and crash dumps. BleachBit has no cleaner [COMMUNITY: C23, C24].

### 3.15 OBS Studio

- **Folders.**
  - `%APPDATA%\obs-studio\` holds `global.ini`, plus `user.ini` from 31.0, `basic\profiles\`, `basic\scenes\`, `logs\`, `crashes\`, `plugin_config\` and `plugin_manager\` [VERIFIED: S39 OBSApp.cpp, obs-main.cpp].
  - `global.ini` `[Locations]` can move the configuration, scene collections and profiles [VERIFIED: S39].
  - Portable: an empty `portable_mode`, `obs_portable_mode`, `portable_mode.txt` or `obs_portable_mode.txt` file in the root, or the `--portable` flag. Config then goes to `<root>\config\obs-studio` [VERIFIED: S39, S40].
- **Process.** `obs64.exe` [VERIFIED: S40].
- **History.** **None.**
  - The file-browse fields start from the field's current text and save nothing.
  - The remux queue is memory-only.
  - The main window keeps no recent or last-path keys [VERIFIED: S39 properties-view.cpp, OBSRemux.cpp, OBSBasic.cpp].
- **Data or state, refuse**
  - `user.ini` `[Basic]` `Profile`, `ProfileDir`, `SceneCollection`, `SceneCollectionFile` (state).
  - Scene collections and profiles.
  - The profile's `basic.ini` `[YouTube]` "remember settings" keys.
  - `plugin_config\obs-browser\`, the embedded browser profile with cookies and sign-ins [VERIFIED: S39].
- **Fettle.** No item.
  - winapp2's OBS entry also deletes the browser-plugin folder, which holds logins [COMMUNITY: C24]. Add that folder to the refuse list.
  - BleachBit has no cleaner [COMMUNITY: C23].

### 3.16 Adobe Acrobat Reader (DC, Classic 2015/2017/2020, 32-bit and 64-bit unified)

**Registry roots**
- The root is `HKCU\Software\Adobe\<product>\<version>\` [VERIFIED: S42 preferences.html].
  - `<product>` is `Acrobat Reader` (32-bit Reader) or `Adobe Acrobat`. The 64-bit unified app uses "a common executable and registry hive" with paid Acrobat [VERIFIED: S42 singleinstaller].
  - `<version>` is `DC` (Continuous), a year for Classic (`2015`, `2017`, `2020`), or `11.0` and older [VERIFIED: S42].
- After a 32-bit to 64-bit migration, a stale `Acrobat Reader\DC` list may remain [INFERENCE].
- **Processes.** `AcroRd32.exe` (32-bit Reader), `Acrobat.exe` (64-bit unified), plus the helpers `RdrCEF.exe` and `AcroCEF.exe` [VERIFIED: S42 uev; COMMUNITY: C14].
- **Store.** The Store listing installs the regular Win32 app [COMMUNITY: C14].

**Where history lives**

| Key or path (under each `<product>\<version>`) | Holds | Class | Evidence |
|---|---|---|---|
| `AVGeneral\cRecentFiles\c1`..`cN`, values `tDIText`, `sDI`, `aFS` (+ `sDate`, `uFileSize`, `uPageCount`) | Recent files. One list feeds the File menu, the splash screen and Home > Recent (up to 100). Adobe: "Lists a user's most recently opened files" | History | VERIFIED: S41 AVGeneral, glossary; COMMUNITY: C13 |
| `AVGeneral\cRecentFolders\c1`..`cN` | Recent folders (Home > Files > My Computer). Home's "Clear recent" does not empty it | History | COMMUNITY: C14 (excerpts); not in Adobe's reference |
| `AVConnector\cIconCache\c1`.. (`sFileKey`, `slastModifiedHeader`, `surlKey`) and `%USERPROFILE%\AppData\LocalLow\Adobe\Acrobat\DC\ConnectorIcons\icon-*.bmp` | Thumbnails of recent files. "Clear recent" deletes them only when Acrobat quits | History | COMMUNITY: C12 |
| `RememberedViews\cNoCategoryFiles\c1`.. (`cViewDef` with `ipageViewPageNum`) | Last page and view per file. Used only when `iRememberView` = 2 | History (resume) | VERIFIED: S41 RememberedViews; COMMUNITY: C14 |
| Home > Recent cloud entries (when signed in) | Server-side list | Out of reach. Not touched | COMMUNITY: C14 |
| `Security\tLastSearchPath`, `cRecentServerURLs`, `tLastServerURL` | Signing and roaming-ID configuration | Refuse | VERIFIED: S41 |
| `FavoriteFilesSync`, starred files; `%APPDATA%\Adobe\Acrobat\<ver>\Sequences`, `UICustomization`, `Security\addressbook.acrodata`; `JSCache`; auto-save recovery; form auto-complete entries | Starred files, actions, tool sets, trusted identities, unsaved work, typed values | **Data, refuse** | VERIFIED: S41, S42; COMMUNITY |
| `%LOCALAPPDATA%\Adobe\Acrobat\DC\ToolsSearchCacheRdr`, `SharedDataEvents` | Tools-search index cache; an undocumented store (probably SQLite) | Not history. Do not touch | VERIFIED (excerpt); COMMUNITY |

**Rewrite.** Clearing the thumbnails happens at quit [COMMUNITY: C12], which suggests that preferences are written at exit [INFERENCE]. **Close all four processes first.**

**The app's own controls**
- Preferences > Documents > "Documents in recently used list" (`iMaxMRUCntToBeStored`, 0-100; `iMaxMRUCnt` before 11.0.08) [VERIFIED: S41].
- Home > Recent: "Remove from recent" and "Clear recent". "Clear recent" was missing in some builds [COMMUNITY: C12, C14].
- Preferences > Documents > "Restore last view settings when reopening documents" (`iRememberView`) [VERIFIED: S41].
- Policies:
  - `FeatureLockDown\bMixRecentFilesFeatureLockDown` keeps shared files out of Recent [VERIFIED: S41].
  - No policy turns the recent list off.

**Fettle**
- Item `app.acrobat.recent`, low risk. **Works today** as one `regkey` `subkeys` action per existing `<product>\<version>\AVGeneral\cRecentFiles` and `...\cRecentFolders`, plus `...\AVConnector\cIconCache`.
  - The key paths take no wildcard. The catalog must list `Acrobat Reader` and `Adobe Acrobat` crossed with `DC`, `2020`, `2017`, `2015` and `11.0`: 10 roots times 3 keys.
  - A one-segment wildcard (4.3) would make this one action and catch future year keys.
- Add `files` on `%USERPROFILE%\AppData\LocalLow\Adobe\Acrobat\DC\ConnectorIcons`, pattern `icon-*.bmp`.
- Leave `RememberedViews` to a separate opt-in item, `app.acrobat.views`.
- `requireClosed` `AcroRd32.exe`, `Acrobat.exe`, `RdrCEF.exe`, `AcroCEF.exe`.
- Detect: `regkey` on any of the roots.
- Test on the dev mirror that starred files survive. The starred flag's storage is not documented.

**Other cleaners**
- BleachBit cleans the recent list only for the numbered 5.0-11.0 keys [COMMUNITY: C23].
- winapp2 has Acrobat and Reader entries for caches, logs and registry recent lists [COMMUNITY: C24].
- CCleaner reportedly has a built-in Adobe Reader item [COMMUNITY: C25].

### 3.17 Foxit PDF Reader (formerly Foxit Reader)

- **Registry roots by version**
  - Up to 10: `HKCU\Software\Foxit Software\Foxit Reader <N>.0\` [COMMUNITY: C15].
  - 11-12: `...\Foxit PDF Reader\` [VERIFIED (excerpt): S46].
  - 13 Classic: `...\Foxit PDF Reader\Classic\13.0\` [VERIFIED (excerpt): S46].
  - 2023.x and later: `...\Foxit PDF Reader\Continuous\` [VERIFIED (excerpt): S46].
  - The numbering jumped from 12.1.3 to 2023.2 [VERIFIED: S45].
- **Process.** `FoxitPDFReader.exe` (11 and later). Older versions used `FoxitReader.exe` [COMMUNITY/ASSUMPTION].
- **Portable.** The portable build also writes HKCU [COMMUNITY: C15].
- **History**
  - `...\MRU\File MRU` values `Item1`..`ItemN` hold recent files, Item1 newest [VERIFIED (excerpt): S46; COMMUNITY: C15].
    - **Each value starts with a bracketed flag token. Pinned items use a different flag** [COMMUNITY: C15].
  - `...\MRU\Place MRU` holds recent folders, with pins as well [COMMUNITY: C15].
  - `...\Preferences\History\LastOpen\<n>` (`FileName`, `Page`, `Scale`, `zoomToMode`, `Mode`) is the history list with resume positions, default 50 [COMMUNITY: C15].
  - `...\Preferences\History\LastSession` is the last session [COMMUNITY: C15; VERIFIED for PDF Editor: S43].
  - Ages up to 10 used `Recent File List` instead [COMMUNITY: C15].
- **Data, refuse.** Pinned files and folders, `%APPDATA%\Foxit Software\Foxit PDF Reader\AutoSave` (unsaved work), signatures, stamps, identity and cloud data.
- **Rewrite.** Written at close [COMMUNITY/INFERENCE]. Close first.
- **The app's own controls**
  - File > Preferences > History: "Restore last session when application starts", "Restore last view settings when reopening", "Maximum number of documents in history list" (default 50), "Maximum number of documents in Recent Documents list" (default 10), "Show this number of unpinned Recent Folders". The three limits can be 0 [VERIFIED: S43, S44].
  - The Open page has a Clear button for recent folders [VERIFIED (excerpt): S46].
- **Fettle.** **No item in v1.**
  - Clearing `File MRU` would destroy pins. That needs a value filter on parsed data, which is a GAP. `LastOpen` alone could be cleared with `regkey` `subkeys`, but its path rests on one forensic plugin.
  - Point to Preferences > History.
  - winapp2 covers only Reader 6-8 and PhantomPDF layouts. CCleaner reportedly has a Foxit item. BleachBit has none [COMMUNITY: C23-C25].

### 3.18 SumatraPDF (open source)

- **Settings file.** `SumatraPDF-settings.txt` [VERIFIED: S48].
  - Installed 3.2 and later: `%LOCALAPPDATA%\SumatraPDF\`. An all-users install still keeps settings per user [VERIFIED: S48].
  - 3.1.2 and earlier: `%APPDATA%\SumatraPDF\`. An upgrade can leave the old file behind [VERIFIED: S48; COMMUNITY: C16].
  - Portable: beside the exe [VERIFIED: S48].
  - `-appdata <dir>` overrides the location [VERIFIED: S48].
  - There is no official Store build.
- **Process.** `SumatraPDF.exe`. Portable builds may carry the version in the name, so match `SumatraPDF*.exe` [ASSUMPTION].
- **Format.** A custom text format of `Key = value` lines with nested `[ ]` arrays. The docs warn that unbalanced brackets risk "losing all the data that follows them" [VERIFIED: S48].

| Key (C++ field) | Holds | Class | Evidence |
|---|---|---|---|
| `FileStates` (`fileStates`) entries: `FilePath`, `OpenCount`, `PageNo`, `ScrollPos`, `IsMissing`, window fields; 3.7 adds `LastClosedTime`, `PageCount` | The file history, with resume positions | History (resume) | VERIFIED: S47 Settings.h (3.6.1rel, master) |
| The same entries' `Favorites`, `IsPinned`, `DecryptionKey` | Bookmarks, pins, remembered password fingerprint. Sumatra itself "never" forgets such entries when it purges | **Data, refuse**: keep the whole entry | VERIFIED: S47 FileHistory.cpp |
| The same entries' `Zoom`, `DisplayMode`, `Rotation`, `ShowToc`, `TocState` | Per-document view state | State | VERIFIED: S47 |
| `SessionData` (`TabStates[]`), `ReopenOnce` | Tabs open at last close; paths to reopen once | History-like state | VERIFIED: S47 |
| `sumatrapdfcache\<MD5 of path>.png` | Thumbnails of recent files | History trace (cache) | VERIFIED: S47 FileThumbnailsCommon.cpp |
| `DefaultPasswords` | Saved passwords | **Data, refuse** | VERIFIED: S47 |
| Find history (3.7 "Find History") | Memory only (no field) | Nothing to clean | VERIFIED: S47; INFERENCE |

- **Rewrite.** `SaveSettings` runs on every change and when the history changes. It watches the file and reloads it when another instance saves [VERIFIED: S47 AppSettings.cpp]. Close first.
- **The app's own controls**
  - **Do not point to "Clear History"** (`CmdClearHistory`). It clears with `keepFavorites` = false, deleting favourites and pins too, and empties the thumbnail cache [VERIFIED: S47 SumatraPDF.cpp, FileHistory.cpp].
  - Safer controls:
    - the home page context menu "Remove Selected Document From History" and "Pin";
    - 3.7 "Remove Deleted Files from History" and "Open File Without History...";
    - unticking "Remember opened files" (`RememberOpenedFiles`), which keeps entries with favourites [VERIFIED: S47, S48].
- **Fettle.**
  - **GAP: custom format.** No settings-file item in v1.
  - An optional `app.sumatrapdf.thumbs` could delete `%LOCALAPPDATA%\SumatraPDF\sumatrapdfcache\*.png` with `files` (works today), with `requireClosed` `SumatraPDF*.exe`. It is a cache of recently opened documents, and Sumatra rebuilds it.
  - winapp2 covers only the thumbnail cache. BleachBit has no cleaner [COMMUNITY: C23, C24].

### 3.19 PDF-XChange Editor

All vendor material here was read as search excerpts. The vendor domain refused automated fetches.

- **V10 and earlier**
  - Settings: `HKCU\Software\Tracker Software\PDFXEditor\3.0\Settings`. They are written to the registry only when the program closes [VERIFIED (excerpt): S49; COMMUNITY: C17].
  - History: `%APPDATA%\Tracker Software\PDFXEditor\3.0\History.dat` holds recent files and the history list. `HistoryThumbs.dat` holds their thumbnails. Both are written at exit [COMMUNITY: C17].
  - **`History.dat` holds pinned and unpinned recent files together**, in an undocumented binary format [COMMUNITY: C17; ASSUMPTION].
- **V11 and later**
  - The vendor says "Tracker Software" became "PDF-XChange" [VERIFIED (excerpt): S49 PathChanges]. So the paths are probably `%APPDATA%\PDF-XChange\PDFXEditor\3.0\History.dat` and `HKCU\Software\PDF-XChange\...` [INFERENCE]. Sources conflict on the exact registry name.
- **Processes.** `PDFXEdit.exe` up to V10, `PXCEditor.exe` from V11 [VERIFIED (excerpt): S49; COMMUNITY: C17].
- **Portable.** No registry. Settings are in `Settings.dat` beside the app [VERIFIED (excerpt): S49].
- **Data, refuse.** Pins (inside `History.dat`), `Settings\CustomSessions`, stamps, identity, signatures, presets and shortcuts.
- **The app's own controls**
  - Preferences > Documents > "Manage History and Recents": history size, item lifetime, recent count, and a Clear button. Whether Clear keeps pins is not confirmed [VERIFIED (excerpt): S49].
  - The command line `/resetsettings:history=yes` "resets the list of recently opened files" [VERIFIED (excerpt): S49 V7].
- **Fettle.** **Refuse in v1**, because deleting `History.dat` deletes pins. Point to the Clear button.
  - A moderate-risk "including pinned files" variant could use `files` on `History.dat` and `HistoryThumbs.dat`, but only after measuring a real profile.
  - winapp2 touches updater leftovers and one registry list, not `History.dat` [COMMUNITY: C24].

### 3.20 LibreOffice

**Profile**
- `%APPDATA%\LibreOffice\4\user\`. bootstrap.ini sets `UserInstallation=$SYSUSERCONFIG/...` [VERIFIED: S52 common_brand.scp].
- Portable builds point `UserInstallation` elsewhere (bootstrap.ini or `-env:UserInstallation=`) [VERIFIED: S53].
- The Store listing exists (2022). If it is MSIX, the profile may be under the package's `LocalCache\Roaming` [COMMUNITY: C18; INFERENCE: S15].
- **Processes.** `soffice.exe` and `soffice.bin`. The systray Quickstarter keeps both running after the last window closes [COMMUNITY: C18].

**Format and rewrite**
- `registrymodifications.xcu` is XML: `<oor:items>`, then one `<item oor:path="...">` per changed node or property.
- A writer thread rewrites the whole file about one second after a change, and again at flush and shutdown. It writes a temp file and replaces the original [VERIFIED: S51 writemodfile.cxx, components.cxx].
- **LibreOffice, including the Quickstarter, must be closed.**

| Location | Holds | Class | Evidence |
|---|---|---|---|
| `<item oor:path="/org.openoffice.Office.Histories/Histories/org.openoffice.Office.Histories:HistoryInfo['PickList']/ItemList">` with `<node oor:name="<document URL>">` props `Filter`, `Title`, `Thumbnail` (base64), `ReadOnly`, `Pinned` | Recent Documents and Start Center thumbnails | History. **Nodes with `Pinned` = true are data** | VERIFIED: S50 Histories.xcs, S51 historyoptions.cxx; INFERENCE: exact path string assembled from the schema and `createSegment` |
| `.../HistoryInfo['PickList']/OrderList` nodes `0`..`n`, prop `HistoryItemRef` | Order of the list | History (keep consistent with ItemList) | VERIFIED: S50, S51 |
| `HistoryInfo['HelpBookmarks']` | Bookmarks in the help viewer | **Data, refuse** | VERIFIED: S50 |
| `/org.openoffice.Office.Common/Misc/FilePickerLastDirectory` nodes per dialog context, prop `LastPath` | Last folder per file dialog | History | VERIFIED: S52 filedlghelper.cxx, S50 Common.xcs |
| `/org.openoffice.Office.Common/Misc` prop `FilePickerLastService` | Last remote file service URL | History | VERIFIED: S50 |
| `/org.openoffice.Office.Views/Dialogs/...DialogType['FilePicker_Save']/UserData` (`UserItem`) | Dialog toggles plus a path token | Mixed state. Leave it | VERIFIED: S52, S50 Views.xcs |
| `user\config\fontnameboxmruentries` | Recently used fonts (one line) | History, a whole file | VERIFIED: S52 ctrlbox.cxx |
| `RecentCharacters/RecentCharacterList`, `UserColors/RecentColor`, Calc `Input/LastFunctions` | Recent special characters, colours, functions | Interface history (optional) | VERIFIED: S50, S52 appoptio.cxx |
| Find and Replace history | Memory only (only the size is stored) | Nothing to clean | VERIFIED: S52 srchdlg.cxx |
| `user\backup\`, `/org.openoffice.Office.Recovery/RecoveryList`, `autotext`, `autocorr`, `basic`, `wordbook`, `gallery`, `template`, favourite characters, `FavouriteFunctions` | Backups, crash recovery, user content | **Data, refuse** | VERIFIED: S50 Paths.xcu, Recovery.xcs |

LibreOffice also calls `SHAddToRecentDocs` with its own AppUserModelIDs [VERIFIED: S52 salinst.cxx]. Fettle's existing Recent items and jump-list items cover those traces. LibreOffice's own Clear does not.

**The app's own controls**
- File > Recent Documents > Clear List (`.uno:ClearRecentFileList`). It keeps pinned items from 24.2 [VERIFIED: S52 recentfilesmenucontroller.cxx, S51; COMMUNITY: C18].
- Start Center > "Clear Recent Documents" and "Clear Unavailable Files" [VERIFIED: S52 startcenter.ui].
- To turn the list off: Tools > Options > Advanced > Open Expert Configuration > `/org.openoffice.Office.Common/History` `PickListSize` (0 to 100; 0 turns it off). `RecentDocsThumbnail` = false stops thumbnails [VERIFIED: S53, S50; COMMUNITY: C18].
- There is no clear-on-exit option [COMMUNITY: C18].

**Fettle**
- Item `app.libreoffice.history`, low risk. **GAP:** `xmlnode` with namespaced attributes (4.2):
  - remove every `item` whose `@oor:path` is the PickList `ItemList` path, and the matching `OrderList` items;
  - remove every `item` whose `@oor:path` starts with `/org.openoffice.Office.Common/Misc/FilePickerLastDirectory`;
  - remove the `item` holding `prop[@oor:name='FilePickerLastService']`.
- **In v1, skip the PickList when any node has `Pinned` = true.** Report "pinned documents present: use File > Recent Documents > Clear List". Whether LibreOffice accepts gaps in `OrderList` numbering is not confirmed.
- **Works today:** `files` on `%APPDATA%\LibreOffice\4\user\config`, pattern `fontnameboxmruentries`.
- `requireClosed` `soffice.exe`, `soffice.bin`. Detect: `path` `%APPDATA%\LibreOffice\4\user\registrymodifications.xcu`.
- BleachBit has a purpose-built XML action for this history and refuses while LibreOffice runs. winapp2 also deletes the backup folder, which is data [COMMUNITY: C23, C24].

## 4. New engine actions needed

Everything in `11-app-history-editors-tools.md` section 4 applies unchanged:
- rule 4.0 for every in-place edit: requireClosed, exact path, backup into the run folder with a journal entry, strict parse, byte-preserving change, atomic replace with a hash re-check, counts only in analyze mode, never create or delete the file;
- `xmlnode`, `inisection`, `apphive`, `jsonkey`;
- SQLite as a GAP;
- `requireClosed`;
- pointer-only entries.

These apps add the following.

### 4.1 `inisection`: more formats

- **UTF-16LE with BOM** (IrfanView) and **UTF-8 with BOM and CRLF** (MPC-HC) [VERIFIED: S19, S6]. Detect the encoding from the BOM and write it back unchanged. Refuse a file without a BOM whose bytes are not valid in the expected encoding.
- **Root keys before the first section** (Audacity 2.x `DefaultOpenPath`). Use `section: ''`. wxFileConfig writes them before any `[group]` [VERIFIED: S36].
- **Qt QSettings files** (VLC, XnView MP, Audacity 4).
  - Section names are literal. `[General]` holds keys without a group, and `[%General]` is a real group named General.
  - Values may be `@Variant(...)`, `@ByteArray(...)`, or quoted with escapes.
  - Remove whole key lines only. Never rewrite a value.
- **wxFileConfig group paths** such as `[Directories/Open]` (Audacity) are literal section names [VERIFIED: S36]. Match them exactly, case-insensitively.
- **Prefix match** `MediaHistory\*` (MPC-HC 2.7 or earlier, INI mode) is listed for completeness. Its INI is always beside a portable exe, so no catalog item needs it now.
- **Users:** VLC (3.1), IrfanView (3.9), XnView MP (3.10), Audacity (3.13).

### 4.2 `xmlnode`: namespaces and predicates

- **Namespaced attributes and elements.** Examples: `oor:path` and `oor:name` (LibreOffice, `xmlns:oor="http://openoffice.org/2001/registry"`), and XBEL's `bookmark:application` (GLib's bookmark namespace). Resolve prefixes from the document's own declarations. Refuse when a prefix is not declared.
- **Predicates.**
  - `[@attr='literal']` (exists).
  - `[starts-with(@attr,'literal')]` for the LibreOffice `FilePickerLastDirectory` items.
  - A **descendant-exists** predicate for XBEL: `bookmark[info/metadata/bookmark:applications/bookmark:application/@name='GNU Image Manipulation Program']`.
- **Keep rule.** `keepIf` holds a descendant predicate. If any selected element matches it (LibreOffice `node/prop[@oor:name='Pinned']/value='true'`), skip the whole operation and report why. This is fail-closed for v1. Partial removal would need `OrderList` renumbering, which is unconfirmed.
- **Shared files** (`recently-used.xbel`) make the hash re-check before replace essential, because another GTK app may write in between.
- **Users:** LibreOffice (3.20), GIMP (3.12).

### 4.3 `regkey`: one wildcard key segment

- `path` may contain one `*` segment, for example `HKCU\Software\Adobe\*\*\AVGeneral\cRecentFiles` (two segments) or `HKCU\Software\Foxit Software\Foxit PDF Reader\*\...`.
- Fettle enumerates the matching subkeys, runs the guard on each expanded path, then applies the mode.
- Cap the expansion (for example 32 keys). Refuse a `*` in the first three segments.
- Without it, Acrobat needs 30 literal actions, and a future year key (for example `2024`) is missed.
- **Users:** Acrobat (3.16), and Foxit if it is ever enabled.

### 4.4 `jsonkey`: start with flat string keys

- HandBrake's `settings.json` is a flat object.
- A first `jsonkey` can support only `setString` on **top-level** keys whose current value is a string. It sets the value to `""`, which is the value HandBrake writes itself [VERIFIED: S37].
- Implement it as a span edit on a validating tokenizer, per editors-tools 4.4. Refuse anything nested or non-string.
- This is much smaller than the Sublime case and could ship first.
- **Users:** HandBrake (3.14).

### 4.5 SQLite and other formats: GAP

| App | Store | Decision |
|---|---|---|
| Media Player (Store) | `MediaPlayer.db` (WAL), library in the same file | Refuse; point to Settings > Privacy |
| VLC 4.x | `%APPDATA%\vlc\ml\ml.db` | Refuse; point to the app's history view |
| foobar2000 2.x | `config.sqlite` | Refuse (no item) |
| Photos | `MediaDb.v1.sqlite` | Data: refuse |
| SumatraPDF | Custom bracketed text; entries mix history, pins and favourites | Refuse in v1. A dedicated parser would have to keep each entry with favourites, pins or a decryption key, as Sumatra's own purge does |
| PDF-XChange | Binary `History.dat` with pins | Refuse |
| Foxit | Pin flags inside `REG_SZ` data | Refuse until a data-filtered value delete exists and the flag format is measured |

### 4.6 `requireClosed` lists for these apps

| Item | Processes (image names) |
|---|---|
| `app.vlc.history` | `vlc.exe` |
| `app.mpchc.history` | `mpc-hc64.exe`, `mpc-hc.exe` |
| `app.mpcbe.history` | `mpc-be64.exe`, `mpc-be.exe` |
| `app.irfanview.history` | `i_view64.exe`, `i_view32.exe` |
| `app.xnviewmp.history` | `xnviewmp.exe` |
| `app.paintnet.recent` | `PaintDotNet.exe` |
| `app.gimp.history` | `gimp*.exe` (pattern) |
| `app.audacity.history` | `Audacity.exe` |
| `app.handbrake.history` | `HandBrake.exe`, `HandBrake.Worker.exe` |
| `app.acrobat.recent` | `AcroRd32.exe`, `Acrobat.exe`, `RdrCEF.exe`, `AcroCEF.exe` |
| `app.libreoffice.history` | `soffice.exe`, `soffice.bin` |
| `app.sumatrapdf.thumbs` | `SumatraPDF*.exe` (pattern) |

- `requireClosed` needs **wildcard image names** (`gimp*.exe`, `SumatraPDF*.exe`).
- **Never kill these apps.** Players lose the resume position they would write at exit. Editors (GIMP, Audacity, LibreOffice, Paint.NET) lose unsaved work.

### 4.7 Catalog sketches for the items that work today

```json
{"id":"app.mpchc.history","category":"Applications","group":"Media players","name":"MPC-HC recent files and resume positions",
 "kind":"privacy","risk":"low","default":false,"admin":false,"flags":["privacy"],"closeApps":[],
 "detect":[{"type":"regkey","path":"HKCU\\Software\\MPC-HC\\MPC-HC"},{"type":"path","path":"%APPDATA%\\MPC-HC"}],
 "actions":[
  {"type":"regkey","path":"HKCU\\Software\\MPC-HC\\MPC-HC\\MediaHistory","mode":"delete","names":[]},
  {"type":"regkey","path":"HKCU\\Software\\MPC-HC\\MPC-HC\\PlaylistHistory","mode":"delete","names":[]},
  {"type":"regkey","path":"HKCU\\Software\\MPC-HC\\MPC-HC\\Recent Dub List","mode":"delete","names":[]},
  {"type":"regkey","path":"HKCU\\Software\\MPC-HC\\MPC-HC\\Recent File List","mode":"delete","names":[]},
  {"type":"files","path":"%APPDATA%\\MPC-HC","patterns":["mpc-hc64.history.ini","mpc-hc.history.ini"],"recurse":false,"removeDirs":false,"removeSelf":false}],
 "requireClosed":[{"name":"mpc-hc64"},{"name":"mpc-hc"}]}

{"id":"app.mpcbe.history","category":"Applications","group":"Media players","name":"MPC-BE recent files, resume positions and last folders",
 "kind":"privacy","risk":"low","default":false,
 "detect":[{"type":"regkey","path":"HKCU\\Software\\MPC-BE"},{"type":"path","path":"%APPDATA%\\MPC-BE"}],
 "actions":[
  {"type":"files","path":"%APPDATA%\\MPC-BE","patterns":["history.mpc_lst"],"recurse":false,"removeDirs":false,"removeSelf":false},
  {"type":"regkey","path":"HKCU\\Software\\MPC-BE\\Settings","mode":"values","names":["LastOpenDir","LastSavedPlaylistDir","LastOpenFilterDir"]}],
 "requireClosed":[{"name":"mpc-be64"},{"name":"mpc-be"}]}

{"id":"app.gimp.history","category":"Applications","group":"Image editors","name":"GIMP action search history",
 "kind":"privacy","risk":"low","default":false,
 "detect":[{"type":"path","path":"%APPDATA%\\GIMP"}],
 "actions":[{"type":"files","path":"%APPDATA%\\GIMP\\*","patterns":["action-history"],"recurse":false,"removeDirs":false,"removeSelf":false}],
 "requireClosed":[{"name":"gimp*"}]}
```

Acrobat follows the MPC-HC pattern, with `regkey` `subkeys` on each `<product>\<version>\AVGeneral\cRecentFiles`, `...\cRecentFolders` and `...\AVConnector\cIconCache`, plus the `ConnectorIcons` `files` action.

`requireClosed` is the field proposed in editors-tools 4.6. Until it exists, use `closeApps` with the same names. Its default is to skip while the app runs.

## 5. Refuse

| What | Where | Why |
|---|---|---|
| VLC media library | `%APPDATA%\vlc\ml.xspf` (3.x), `%APPDATA%\vlc\ml\ml.db` (4.x) | User library (4.x also holds history: GAP) |
| MPC-HC favourites and saved playlist | `...\MPC-HC\MPC-HC\Favorites\*`, `default.mpcpl` | Data |
| MPC-BE favourites, playlists, logins | `favorites.mpc_lst`, `Playlists\`, `playlists.mpc_lst`, `HKCU\Software\MPC-BE\Logins` | Data, credentials |
| foobar2000 configuration, playlists, library, statistics | `%APPDATA%\foobar2000-v2\` (`config.sqlite`, playlists, index), v1 `configuration\*.cfg` | Data and settings; SQLite or binary |
| AIMP playlists and library | `%APPDATA%\AIMP\PLS\*.aimppl4`, library database | Data |
| Media Player database | `Microsoft.ZuneMusic_8wekyb3d8bbwe\LocalState\MediaPlayer.db` (and `-wal`) | History mixed with the library; SQLite |
| Photos database | `Microsoft.Windows.Photos_8wekyb3d8bbwe\LocalState\MediaDb.v1.sqlite` | Albums, folders, people |
| IrfanView whole INI | `i_view64.ini` beyond the history sections | Settings, licence |
| XnView MP catalog and sessions | `XnView.db`, `[Start]` `session*` | Data, state |
| Paint.NET other values; portable settings | `HKCU\Software\paint.net` (other values), `PaintDotNet.AppSettings.json` | Settings |
| GIMP profile files | `sessionrc`, `templaterc`, `tool-options\`, `filters\*.settings`, resources | Presets, templates, layout |
| Other GTK apps' recent entries | `recently-used.xbel` bookmarks without GIMP as application | Not GIMP's history |
| Audacity projects and recovery | `*.aup3`, `SessionData`, `[ActiveProjects]`, `AutoSave\`, `pluginsettings.cfg` | Unsaved work, presets |
| HandBrake presets and queue | `presets.json` (+ archives), `hb_queue*.json` | Data |
| OBS profiles, scenes, browser profile | `basic\profiles`, `basic\scenes`, `plugin_config\obs-browser` | Data, sign-ins |
| Acrobat identity, actions, starred files, recovery | `Security\addressbook.acrodata`, `Sequences`, `UICustomization`, `FavoriteFilesSync`, auto-save | Data |
| Foxit pinned MRU entries, AutoSave | `MRU\File MRU` and `Place MRU` (pinned), `AutoSave` | Data |
| SumatraPDF favourites, pins, passwords | `FileStates` entries with `Favorites`, `IsPinned` or `DecryptionKey`; `DefaultPasswords` | Data |
| PDF-XChange history file | `History.dat` (pins inside), `CustomSessions`, stamps | Data |
| LibreOffice backups, recovery, user content | `user\backup\`, `RecoveryList`, `autotext`, `autocorr`, `basic`, `wordbook`, `gallery`, `template`, `HelpBookmarks`, pinned recent documents | Data |

## 6. Open questions

1. **Seed and measure on the dev mirror.** Install the top apps and measure real files before enabling any item. Each must be used, closed, then measured, and each proposed action run in analyze mode. In order: VLC 3.0.24, MPC-HC 2.8.6, MPC-BE 1.9.3, Acrobat Reader DC 64-bit, LibreOffice, GIMP 3.x, Audacity 3.7, HandBrake, Paint.NET, IrfanView, XnView MP. Nothing here has run against a real profile.
2. **PotPlayer.** Settings key and INI names are community-only. Recent files, resume positions and the default playlist need measuring: run it, then diff the registry and `%APPDATA%`.
3. **AIMP.** Where are the 10 quick-search queries and any recent list stored (`AIMP.ini` section?).
4. **foobar2000 2.x.** Confirm that the Internet Radio stream list is in `config.sqlite` (table and key) and that no other history exists.
5. **VLC UWP Store app** (`VideoLAN.VLC`). Where does it keep history in its package (`LocalState`)? What is the format?
6. **VLC 4 GUI.** Confirm the label of the media-library history clear control when 4.0 ships.
7. **MPC-BE before 2021.** Which keys held history before `history.mpc_lst`?
8. **IrfanView.** Confirm the key names of `[MRUD]`, `[Open]`, `[Save]`, `[Slideshow]`, `[Batch]` and `[Thumbnails]`. Should Fettle follow `INI_Folder` from the program-folder INI?
9. **Paint.NET.** Confirm the `File/MostRecent/*` value names, any `ThumbnailDpi*` values and the last-folder value. Measure the Store build's hive.
10. **Media Player.** Find the folder and keys of `AppState.json`. Does "Remember recent media" off clear the list?
11. **Acrobat.** Where is the starred flag kept? Does clearing `cRecentFiles` unstar files? Does the 32-bit to 64-bit migration copy the list? Are there year keys after 2020?
12. **Foxit.** Measure the subkeys under `Continuous` and `Classic\13.0` and the pin-flag format in `File MRU`.
13. **PDF-XChange V11.** Measure the exact registry and `%APPDATA%` names. Does Clear keep pins? Where is the portable build's history?
14. **LibreOffice.** Does it accept gaps in `OrderList` numbering? That decides whether pinned-aware partial removal is possible. What does the Store build's package layout look like?
15. **GIMP.** Under MSIX, are `recently-used.xbel` and the thumbnails redirected into the package's `LocalCache\Local`?
16. **Audacity 4.** Measure the real path of `recent_files.json` and the settings INI when 4.x ships.
17. **Photos.** Does the new `Microsoft.OneDrive.Photos` app keep any local history?
18. **CCleaner coverage.** Built-in coverage of these apps was not confirmed from a primary source.

## Sources

Vendor (VERIFIED). GitHub links point at the files read. "(excerpt)" marks pages seen only as search-engine extracts.

- S1 VLC 3.0.x Qt interface source: `recents.cpp`, `recents.hpp`, `qt.cpp`, `components/open_panels.cpp`, `menus.cpp`, `components/simple_preferences.cpp`, `ui/sprefs_interface.ui`. https://github.com/videolan/vlc/tree/3.0.x/modules/gui/qt
- S2 VLC 3.0.x `src/win32/dirs.c` (`config_GetAppDir`, `portable` folder). https://github.com/videolan/vlc/blob/3.0.x/src/win32/dirs.c
- S3 VLC master (4.x) Qt: `qt.cpp`, `maininterface/mainctx.cpp`, `dialogs/open/open_panels.cpp`, `medialibrary/mlrecentmediamodel.cpp`. https://github.com/videolan/vlc/tree/master/modules/gui/qt
- S4 VLC master: `modules/misc/medialibrary/medialibrary.cpp` (`ml/ml.db`), `src/libvlc-module.c` (`save-recentplay`, `restore-playback-pos`), `src/win32/dirs.c`. https://github.com/videolan/vlc/blob/master/modules/misc/medialibrary/medialibrary.cpp
- S5 VLC releases page (3.0.24 latest). https://www.videolan.org/vlc/releases/
- S6 MPC-HC (clsid2) `src/mpc-hc/Profile.cpp`, `src/mpc-hc/mplayerc.cpp`. https://github.com/clsid2/mpc-hc/blob/develop/src/mpc-hc/Profile.cpp , https://github.com/clsid2/mpc-hc/blob/develop/src/mpc-hc/mplayerc.cpp
- S7 MPC-HC `src/mpc-hc/AppSettings.cpp`, `AppSettings.h`, `SettingsDefines.h`. https://github.com/clsid2/mpc-hc/blob/develop/src/mpc-hc/AppSettings.cpp
- S8 MPC-HC `src/mpc-hc/mpc-hc.rc`, `PPagePlayer.cpp`, `PlayerPlaylistBar.cpp`. https://github.com/clsid2/mpc-hc/tree/develop/src/mpc-hc
- S9 MPC-HC releases (2.8.0 on 2026-08-10) and `Profile.cpp` history (#3979, 2026-08-01). https://github.com/clsid2/mpc-hc/releases , https://github.com/clsid2/mpc-hc/commits/develop/src/mpc-hc/Profile.cpp
- S10 MPC-BE `src/apps/mplayerc/HistoryFile.cpp`, `HistoryFile.h`, `mplayerc.cpp`. https://github.com/Aleksoid1978/MPC-BE/tree/master/src/apps/mplayerc
- S11 MPC-BE `src/DSUtil/Profile.cpp`, `src/apps/mplayerc/SettingsDefines.h`, `AppSettings.cpp`. https://github.com/Aleksoid1978/MPC-BE/blob/master/src/DSUtil/Profile.cpp
- S12 MPC-BE `src/apps/mplayerc/MainFrm.cpp` (`OnRecentFileClear`), `HistoryDlg.cpp`, `mplayerc.rc`. https://github.com/Aleksoid1978/MPC-BE/blob/master/src/apps/mplayerc/MainFrm.cpp
- S13 MPC-BE `HistoryFile.cpp` commit history (r6034, 2021-02-21). https://github.com/Aleksoid1978/MPC-BE/commits/master/src/apps/mplayerc/HistoryFile.cpp
- S14 foobar2000 changelog (2.0 profile folder, Internet Radio dialog, 1.6 portable `profile`). https://www.foobar2000.org/changelog
- S15 Microsoft Learn, MSIX behind the scenes (AppData and HKCU virtualization). https://learn.microsoft.com/en-us/windows/msix/desktop/desktop-to-uwp-behind-the-scenes
- S16 Microsoft KB243621 (WMP RecentFileList, RecentURLList, Clear History), mirror. https://ftp.zx.net.nz/pub/mirror/ftp.microsoft.com/MISC/KB/en-us/243/621.HTM
- S17 Windows Developer Blog, Photos migrating to Windows App SDK (2024-06-03). https://blogs.windows.com/windowsdeveloper/2024/06/03/microsoft-photos-migrating-from-uwp-to-windows-app-sdk/
- S18 Windows Experience Blog, new Photos app (2026-10-15). https://blogs.windows.com/windowsexperience/2026/10/15/meet-the-new-photos-app-on-windows-11/
- S19 IrfanView FAQ (INI names, `INI_Folder`, portable, UTF-16, washer warning). https://www.irfanview.com/faq.htm
- S20 IrfanView help, Properties > Miscellaneous. https://www.irfanview.net/help/guida/hlp_propertiesx_others_3.htm
- S21 IrfanView command-line options by Irfan Skiljan (mirror). http://www.softerviews.org/i_options.txt
- S22 Paint.NET blog, portable mode in 4.0.17. https://blog.paint.net/2017/07/21/portable-mode-in-paint-net-4-0-17/
- S23 Paint.NET docs, File menu and Settings dialog. https://paint.net/doc/latest/FileMenu.html , https://paint.net/doc/latest/SettingsDialog.html
- S24 GIMP `app/gui/gui-vtable.c`, `app/actions/documents-commands.c`, `app/core/gimpdocumentlist.c` (master and gimp-2-10). https://gitlab.gnome.org/GNOME/gimp (mirror read: https://github.com/GNOME/gimp)
- S25 GIMP `app/widgets/gimpaction-history.c`, `app/core/gimp-palettes.c`, `app/core/gimp-filter-history.c`. https://github.com/GNOME/gimp/tree/master/app
- S26 GIMP `libgimpbase/gimpenv.c`, `meson.build`, `libgimpthumb/gimpthumb-utils.c`, `build/windows/store/AppxManifest.xml`. https://github.com/GNOME/gimp
- S27 GIMP commit removing the `documents` file (2008). https://lists.gnome.org/archives/commits-list/2008-March/msg07287.html
- S28 GIMP news, MSIX profile location (2026-05-20). https://www.gimp.org/news/2026/05/20/gimp-msix-bump/
- S29 GIMP 3.0 docs: Document History dialog, Preferences System Resources, Help System. https://docs.gimp.org/3.0/en/gimp-document-dialog.html , https://docs.gimp.org/3.0/en/gimp-prefs-system-resources.html , https://docs.gimp.org/3.0/en/gimp-prefs-help.html
- S30 GTK `gtk/gtkrecentmanager.c` (gtk-2-24, gtk-3-24); GLib `glib/gutils.c`, `glib/gbookmarkfile.c`. https://github.com/GNOME/gtk , https://github.com/GNOME/glib
- S31 Audacity 3.7.9 `src/widgets/FileHistory.cpp`, `FileHistory.h`, `src/AudacityApp.cpp`. https://github.com/audacity/audacity/tree/release-3.7.9/src
- S32 Audacity 3.7.9 `libraries/lib-files/FileNames.cpp`, `TempDirectory.cpp`, `lib-project-file-io/ActiveProjects.cpp`, `lib-import-export/Import.cpp`. https://github.com/audacity/audacity/tree/release-3.7.9/libraries
- S33 Audacity 2.4.2 `src/widgets/FileHistory.cpp`, `src/FileNames.cpp`. https://github.com/audacity/audacity/tree/Audacity-2.4.2/src
- S34 Audacity master (4.x) `src/project/internal/recentfilescontroller.cpp`, `projectconfiguration.cpp`, `projectactionscontroller.cpp`, `src/app/main.cpp`, `src/app/CMakeLists.txt`, `src/au3wrap/internal/au3commonsettings.cpp`; muse_framework `framework/global/settings.cpp`, `globalconfiguration.cpp`. https://github.com/audacity/audacity , https://github.com/musescore/muse_framework
- S35 Audacity manual (Recent Files, Directories preferences) and support (Resetting Audacity). https://manual.audacityteam.org/man/file_menu_recent_files.html , https://manual.audacityteam.org/man/directories_preferences.html , https://support.audacityteam.org/troubleshooting/resetting-audacity
- S36 wxWidgets `src/common/fileconf.cpp` (group headers, escaping). https://github.com/wxWidgets/wxWidgets/blob/master/src/common/fileconf.cpp
- S37 HandBrake `win/CS/HandBrakeWPF/ViewModels/ViewModelBase.cs`, `Constants.cs`, `ViewModels/MainViewModel.cs`, `Services/UserSettingService.cs`, `UserSettingConstants.cs`, `ViewModels/OptionsViewModel.cs`. https://github.com/HandBrake/HandBrake/tree/master/win/CS/HandBrakeWPF
- S38 HandBrake `HandBrake.App.Core/Utilities/DirectoryUtilities.cs`, `Portable.cs`, `HandBrakeWPF/portable.ini.template`, `Services/Presets/PresetService.cs`, `Helpers/QueueRecoveryHelper.cs`, `Utilities/GeneralUtilities.cs`. https://github.com/HandBrake/HandBrake/tree/master/win/CS
- S39 OBS Studio `frontend/OBSApp.cpp`, `frontend/obs-main.cpp`, `frontend/widgets/OBSBasic.cpp`, `OBSBasic_Profiles.cpp`, `OBSBasic_SceneCollections.cpp`, `frontend/dialogs/OBSRemux.cpp`, `OBSYoutubeActions.cpp`, `shared/properties-view/properties-view.cpp`; obs-browser `obs-browser-plugin.cpp`. https://github.com/obsproject/obs-studio , https://github.com/obsproject/obs-browser
- S40 OBS knowledge base, portable mode. https://obsproject.com/kb/portable-mode
- S41 Adobe Acrobat Enterprise Toolkit, Preference Reference: AVGeneral, RememberedViews, FavoriteFilesSync, FeatureLockDown, Privileged, glossary, index. https://www.adobe.com/devnet-docs/acrobatetk/tools/PrefRef/Windows/AVGeneral.html
- S42 Adobe Acrobat Enterprise Toolkit, Admin Guide and Deployment: preferences, single installer, advanced configuration, UE-V. https://www.adobe.com/devnet-docs/acrobatetk/tools/AdminGuide/preferences.html , https://www.adobe.com/devnet-docs/acrobatetk/tools/DesktopDeployment/singleinstaller.html
- S43 Foxit PDF Editor help, History preferences. https://resource-cms.foxit.com/foxit-pdf-editor-for-windows/history
- S44 Foxit blog, keep reading from where you stopped. https://www.foxit.com/blog/how-to-keep-reading-from-where-you-stopped-in-foxit-reader/
- S45 Foxit PDF Reader version history. https://www.foxit.com/pdf-reader/version-history.html
- S46 Foxit knowledge base articles 360040659211 and 21170092886420 (excerpt). https://kb.foxit.com/
- S47 SumatraPDF source: `src/Settings.h` (master, 3.6.1rel), `src/shared/FileHistory.cpp`, `src/SumatraPDF.cpp`, `src/shared/AppSettings.cpp`, `src/shared/FileThumbnailsCommon.cpp`, `src/FindBar.cpp`. https://github.com/sumatrapdfreader/sumatrapdf
- S48 SumatraPDF docs: How we store settings, Commands, Command-line arguments, settings 3.2 and 3.0, Advanced options, Installation. https://www.sumatrapdfreader.org/docs/How-we-store-settings , https://www.sumatrapdfreader.org/docs/Commands
- S49 PDF-XChange help and knowledge base (excerpt): documents and recent-files pages (V9), sessions, command-line options (V7, V11), sysadmin registry-based custom settings, PathChanges.pdf, KB 250 and 595. https://help.pdf-xchange.com/
- S50 LibreOffice configuration schema: `officecfg/registry/schema/org/openoffice/Office/Histories.xcs`, `Common.xcs`, `Views.xcs`, `Recovery.xcs`; `officecfg/registry/data/org/openoffice/Office/Paths.xcu`. https://github.com/LibreOffice/core/tree/master/officecfg/registry
- S51 LibreOffice `unotools/source/config/historyoptions.cxx`; `configmgr/source/writemodfile.cxx`, `data.cxx`, `components.cxx`. https://github.com/LibreOffice/core
- S52 LibreOffice `sfx2/source/dialog/filedlghelper.cxx`, `framework/source/uielement/recentfilesmenucontroller.cxx`, `sfx2/source/dialog/backingwindow.cxx`, `sfx2/uiconfig/ui/startcenter.ui`, `svx/source/dialog/srchdlg.cxx`, `svx/source/tbxctrls/tbunosearchcontrollers.cxx`, `svtools/source/control/ctrlbox.cxx`, `sc/source/core/tool/appoptio.cxx`, `vcl/win/app/salinst.cxx`, `scp2/source/ooo/common_brand.scp`. https://github.com/LibreOffice/core
- S53 LibreOffice help: Recent Documents / Expert Configuration (01990000), start parameters. https://help.libreoffice.org/latest/en-US/text/shared/01/01990000.html , https://help.libreoffice.org/latest/en-US/text/shared/guide/start_parameters.html

Community (COMMUNITY)

- C1 dfdive forensic articles (Media Player `MediaPlayer.db` tables, `AppState.json`, image cache). https://dfdive.com/articles/
- C2 Media Player history guide (`LocalState` path; `-wal` advice, not followed). https://clear-media-player-history.netlify.app/
- C3 Eleven Forum and GeekRewind on "Remember recent media" (11.2409.11.0). https://www.elevenforum.com/t/enable-or-disable-remember-recent-media-in-media-player-app-in-windows-11.29316/
- C4 Microsoft Q&A community answers (process names; WMP Privacy tab). https://learn.microsoft.com/en-us/answers/a/7680390 , https://learn.microsoft.com/en-us/answers/a/2697313
- C5 Forensafe, Windows Photos; DLEAPP pull request 564 (MediaDb tables). https://www.forensafe.com/blogs/winphotos.html , https://github.com/abrignoni/DLEAPP/pull/564
- C6 Windows Latest, Photo Viewer and the new Photos (2026-10-19). https://www.windowslatest.com/2026/10/19/windows-11-will-now-have-three-ways-to-view-your-photos-because-apparently-one-wasnt-enough/
- C7 IrfanView INI key list (version 4.38); sample deployment INI. https://aid.her.jp/uratan/clm/iv-keys.html , https://github.com/DoTheEvo/powershell-deploy-basics/blob/master/irfanview/i_view64.ini
- C8 Windows Central, IrfanView in the Store. https://www.windowscentral.com/irfanview-image-viewer-hits-windows-store-microsofts-desktop-bridge
- C9 XnView forum (author and moderators): settings location, keys, purge option, databases. https://newsgroup.xnview.com/viewtopic.php?p=181747 , https://newsgroup.xnview.com/viewtopic.php?p=206609 , https://newsgroup.xnview.com/viewtopic.php?t=47042 , https://newsgroup.xnview.com/viewtopic.php?t=45946
- C10 Sample `xnview.ini` files; TrishTech purge guide. https://gist.github.com/scytalezero/df7e61a12d1b2b449e05621bba7f5cdd , https://www.trishtech.com/2022/10/how-to-make-xnview-mp-auto-purge-recent-files-list/
- C11 paint.net forums (registry key, `File/MostRecent` values, 5.x portable file; search extracts); OpenPDN mirror of the 3.36 `SettingNames.cs`. https://forums.paint.net/topic/118027-path-to-recent-list/ , https://github.com/przemo-c/OpenPDN/blob/master/src/SettingNames.cs
- C12 CSIS tech blog, Acrobat Reader connector icons. https://www.csis.com/csis-tech-blog/acrobat-reader-connector-icons
- C13 RegRipper `adobe.pl` (cRecentFiles values). https://github.com/keydet89/RegRipper3.0/blob/master/plugins/adobe.pl
- C14 Adobe Community threads, matrix42 and PSADT forum posts (cRecentFolders, Clear recent, RememberedViews, 64-bit hive; excerpts); Windows Central on the Store build.
- C15 RegRipper `foxitrdr.pl`; Foxit forums (excerpts); Chocolatey package; blog on `LastSession`. https://github.com/forensenellanebbia/My-RegRipper-plugins/blob/master/foxitrdr.pl , https://ozeidi.wordpress.com/2015/10/05/diy-foxit-session-manager/
- C16 SumatraPDF forum, settings location change in 3.2. https://forum.sumatrapdfreader.org/t/file-history-and-favorites-are-gone-hidden-after-upgrade-to-3-2/3290
- C17 PDF-XChange forum topics 28486, 39738, 40181, 49522, 49628 (staff posts; excerpts); PortableApps news on `PXCEditor.exe`. https://forum.pdf-xchange.com/
- C18 LibreOffice bug reports 155698, 38742, 61174, 122311, 163935, 134173, 135748; Ask LibreOffice 136752; TDF Store announcement repost. https://bugs.documentfoundation.org/ , https://ask.libreoffice.org/t/libreoffice-leaving-background-processes-on-exit-and-other-weirdness-on-windows-11/136752
- C19 VideoHelp forum threads on PotPlayer settings and executables; WinHelpOnline uninstall guide. https://forum.videohelp.com/threads/397807-How-do-I-import-PotPlayer-Settings , https://forum.videohelp.com/threads/404139-PotPlayer64-exe-vs-PotPlayerMini64-exe , https://www.winhelponline.com/blog/remove-potplayer-open-with-dialog/
- C20 ContentBase, PotPlayer resume troubleshooting. https://contentbase.com/blog/potplayer/remember-playback-position
- C21 Hydrogenaudio threads on foobar2000 v2 `config.sqlite` and profile folders. https://hydrogenaudio.org/index.php/topic,124427.0.html , https://hydrogenaudio.org/index.php/topic,127807.msg1062488.html
- C22 AIMP: user-file listing (`AIMP.ini`, `PLS\Default.aimppl4`); aimp.ru blog on quick search (search extract only); gHacks on resume. https://www.advanceduninstaller.com/AIMP-d0bb742ad04b0a8287306251abea7413-application.htm , https://aimp.ru/blogs/?p=1437 , https://www.ghacks.net/2019/07/25/how-to-make-sure-that-aimp-remembers-the-last-playback-position/
- C23 BleachBit cleaner definitions (coverage only, nothing copied). https://github.com/bleachbit/bleachbit/tree/master/cleaners
- C24 winapp2.ini (entry titles and coverage only, nothing copied). https://github.com/MoscaDotTo/Winapp2/blob/master/Winapp2.ini
- C25 CCleaner community (Adobe Reader and Foxit items; search extracts). https://community.ccleaner.com/
- C26 Microsoft Store listings: OBS Studio XPFFH613W8V6LV, Audacity XP8K0J757HHRDW (search extracts). https://apps.microsoft.com/detail/XP8K0J757HHRDW
