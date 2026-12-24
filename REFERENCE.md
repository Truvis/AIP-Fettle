# Fettle reference: cleaning, resetting, wiping and debloating Windows 7 SP1, 8.1, 10 and 11

Research companion to Fettle 1.14.1, current as of 2026-12-23. Fettle is a single PowerShell file, `Fettle.ps1`, with its catalog, its known-issues table and its test suite inside; it was called Scour during the first two reviews. This document explains what each part of Windows keeps, what can safely be cleaned or reset, what is only marketed as a speed-up, and where sources disagree. Section 11 covers running Fettle, every known issue with its fix, and reporting a bug. Appendix A lists every Fettle item with its risk, default, elevation and evidence level; Appendix B lists the sources cited here and those of items added since 1.14.0; the catalog holds every item's own, and the window shows them.

**Claim tags.** `[VERIFIED: url]` was checked against a primary or authoritative source during this work. `[INFERENCE: basis]` is reasoned from verified facts. `[ASSUMPTION: basis]` is taken as true without verification. `[SPECULATION]` has no support beyond judgment. The catalog carries a matching `evidence` field per item: `verified` (primary source, usually Microsoft), `inference`, or `community` (used by BleachBit, winapp2 or Win11Debloat but not documented by Microsoft). Current split: 476 items: 179 verified, 20 inference, 277 community.

## 1. Where Windows stands in December 2026

Windows 10 left support on October 14, 2025, but consumer Extended Security Updates now run to October 12, 2027 [VERIFIED: https://www.microsoft.com/en-us/windows/extended-security-updates]. The original consumer end date was October 2026; Microsoft moved it in June 2026 without a formal announcement, which is why many guides still quote 2026 [VERIFIED: https://www.helpnetsecurity.com/2026/06/26/microsoft-windows-10-free-security-updates-esu-program/]. Fettle therefore treats Windows 10 22H2 as fully in scope.

Windows 7 and Windows 8.1 are out of support. Windows 7's last paid Extended Security Updates year ended on January 10, 2023 [VERIFIED: https://learn.microsoft.com/en-us/lifecycle/products/windows-7], and Windows 8.1 reached end of support the same day [VERIFIED: https://learn.microsoft.com/en-us/lifecycle/products/windows-81] with no ESU program [VERIFIED: https://techcommunity.microsoft.com/blog/filecab/support-ends-for-windows-server-2008-r2-windows-7-8-1/3712704]. Fettle still runs on both (from version 1.2), because people still have to look after such machines, and section 9.4 explains what it does there.

Windows 11 version 26H2, the "Windows 11 2026 Update", is rolling out to 24H2 and 25H2 devices as a controlled feature rollout, on builds 26200 and 26300 [VERIFIED: https://support.microsoft.com/en-us/help/5130367]. Fettle keys version-specific items on the build number (22000 and up is Windows 11) [VERIFIED: https://learn.microsoft.com/en-us/windows/release-health/windows11-release-information]. By the same page 24H2 Home and Pro got their last updates on October 13, 2026 and 23H2 Enterprise and Education on November 10, 2026; everything older had ended before. That leaves 24H2 Enterprise and Education, 25H2 and 26H2, and Windows 10 22H2 with ESU. Fettle says so on every other release (section 9.28).

Windows PowerShell 5.1 has been deprecated since November 17, 2026. Windows 11 26H2 and Server 2025 are the last releases with it enabled by default. The next Windows release offers it as a Feature on Demand, still enabled on new installs, and a later release drops it [VERIFIED: https://support.microsoft.com/help/5137172]. PowerShell 7 ships in the box from the next release [VERIFIED: https://devblogs.microsoft.com/powershell/powershell-7-coming-to-windows/]. Fettle is written for 5.1 and relaunches into it when present. Microsoft lists the Appx module as natively compatible with PowerShell 7, except 7.1 which needed the compatibility layer [VERIFIED: https://learn.microsoft.com/en-us/powershell/windows/module-compatibility]. That table was last updated in February 2024, so Fettle probes Appx at startup rather than trusting it in either direction. Moving to PowerShell 7 is the obvious next step for the tool.

## 2. How CCleaner and BleachBit work, and what Fettle takes from them

**CCleaner** cleans through built-in rules plus user-supplied `winapp.ini`/`winapp2.ini` entries, and it ships a registry cleaner. Microsoft's position on registry cleaners is blunt: it does not support them and will not help repair systems they damage [VERIFIED: https://support.microsoft.com/kb/2563254]. Fettle has no registry cleaner. CCleaner's own documentation link now redirects to a support portal, so its current feature list could not be checked [ASSUMPTION: feature set as commonly described]. The episode worth remembering is September 2017: a compromised build server shipped CCleaner 5.33 with a backdoor to millions of machines [VERIFIED: https://blog.talosintelligence.com/2017/09/avast-distributes-malware.html]. A cleaner runs elevated on a lot of machines, which makes it a prize. Fettle is plain-text PowerShell and data, with no updater and no network calls of its own.

**BleachBit** describes each cleaner in CleanerML, an XML format of options and actions such as `delete`, `winreg` and `truncate` [VERIFIED: https://docs.bleachbit.org/cml/cleanerml.html]. Its source (cloned and read for this work, [VERIFIED: https://github.com/bleachbit/bleachbit]) contributed concrete behaviour that Fettle copies:

- It keeps `%TEMP%\Low` because low-integrity processes expect it.
- It warns that clearing recent documents also resets Quick Access pins.
- It warns that removing shellbags resets folder views and desktop icon positions.
- It stops Explorer before deleting `thumbcache_*.db`.
- Its Windows options include DNS cache, logs, memory dumps, MUICache, prefetch, Recycle Bin, update caches, clipboard and temp.

Fettle takes the core idea from CleanerML: cleaning rules are data, not code. It deliberately leaves out BleachBit's file shredder and its Microsoft Defender history and quarantine cleaner (section 6).

**winapp2.ini** is the community rule file used by both tools: 4,068 entries, CC BY-SA 4.0 [VERIFIED: https://github.com/MoscaDotTo/Winapp2]. Rules use `FileKeyN=path|patterns|RECURSE|REMOVESELF`, `RegKeyN=key|value`, `ExcludeKeyN=FILE|PATH|REG`, and `Detect`, `DetectFile` and `DetectOS` conditions. Fettle imports it with `-Winapp2`, or from the copy Settings downloads (9.17). Profiling the file of 17 December 2026 (version 261121) through a Python mirror of the importer (one of the development checks, which are not part of `Fettle.ps1`) gives:

| Measure | Value |
|---|---|
| Entries | 4,068 |
| File rules / roots after `%ProgramFiles%` 32- and 64-bit expansion | 14,121 / 15,354 |
| File roots refused by Fettle's guardrails | 138 (0.9%): system-path 79, user-data-root 53, protected-root-recursive 3, bad-path 3 (a `%Package` token with no closing `%`) |
| Registry rules / skipped by a REG exclusion | 3,677 / 4 |
| Entries with no rule left after the registry exclusions | 0 |
| Entries whose every rule the guardrails refuse | 14 |
| Entries that need elevation | 1,151 |
| Unknown path tokens, keys or flags | none |

Refusals are by design. Imported rules never touch `System32`/`WinSxS`/`assembly` internals (the `config\systemprofile\AppData` caches excepted). They never touch files directly in a profile root, Documents, Desktop or similar folders, even for a specific file name. And like catalog items, they never recurse from a protected folder. Examples refused: .NET native-image temp folders under `%WinDir%\assembly`; installer logs that some apps drop into `Documents`; a recursive sweep of `Pictures`.

## 3. Safety model

| Layer | Rule | Why |
|---|---|---|
| Dry run | `-Analyze` walks every selected item and reports counts and sizes without changing anything. | Know before you delete. |
| Deny zones | Nothing under `System32`, `SysWOW64`, `WinSxS`, `Installer`, `servicing`, `SystemApps`, `assembly`, `Boot`, Defender, Crypto, `System Volume Information` or `Recovery`, unless a catalog item is explicitly allowed in (for example the print spool folder). | Component store and servicing state must only be changed through DISM [VERIFIED: https://learn.microsoft.com/en-us/windows-hardware/manufacture/desktop/clean-up-the-winsxs-folder]. |
| Protected roots | No recursion at or above drive roots, Windows, Program Files, ProgramData, Users, profile roots, Documents, Desktop, Pictures, Downloads, OneDrive or AppData roots. Files directly in them only with a specific pattern and an explicit catalog flag. | One bad wildcard should not empty a profile. |
| winapp2 | No exceptions at all; user-data roots refused even for a specific file name. Since 1.7.0, a rule that can also delete the unsaved work, captures, bookmarks, libraries and backups in `$script:FettleWinapp2DataWarn` is imported as high risk with the `dataloss` flag, so the run confirmation names it; a rule not marked is refused them (9.12). | Community content is less vetted than the catalog. |
| Reparse points | Never followed, never deleted. Elevated deletes go through SafeFs: each entry is opened by handle without following a final link, the handle's real path is read back, and the delete happens through the handle only while that path is still inside the folder being cleaned. The folder itself must lead where its path says. Without SafeFs an elevated run skips folders that other accounts can write to. On Windows 11, in a PowerShell started for Fettle, RedirectionGuard stops the process following junctions that non-administrators made (section 9.6, F1). | Junction redirection of privileged deletes is a standard local privilege-escalation pattern: an arbitrary delete as administrator leads to SYSTEM [VERIFIED: https://www.zerodayinitiative.com/blog/2022/3/16/abusing-arbitrary-file-deletes-to-escalate-privilege-and-other-great-tricks]. A check made before the delete is not enough, because the folder can be swapped between the check and the delete. |
| Path normalization | Trailing dots and spaces stripped per segment, `.`/`..` collapsed, 8.3 names expanded, UNC/device/ADS paths rejected, before any comparison. | `C:\Windows.\System32` is `C:\Windows\System32` to Win32 [INFERENCE: Win32 path normalization strips trailing dots and spaces]. |
| Registry | No deletes under `HKLM\SYSTEM`, `SECURITY`, `SAM`, `HARDWARE`, `BCD00000000`, or at or above `...\CurrentVersion`, `Classes`, `Policies`, `WOW6432Node`. No value writes under those system hives either, with one allowlisted exception that an item must also opt into: `ClearPageFileAtShutdown` (4.10). Every deleted key, including the children removed by the `subkeys` mode, is exported first; if the export fails the delete is skipped. `HKLM\COMPONENTS` and `HKLM\DRIVERS` are closed too (9.22). | Recoverability, and an exception list short enough to review at a glance. |
| Registry deny list | Whatever catalog is loaded, no item may write the values Windows reads to start programs (Run keys, Image File Execution Options, Winlogon, AppInit_DLLs, file associations under `Classes`, App Paths, Active Setup, shell extensions, Group Policy scripts, netsh helpers, credential providers, uninstall commands) or switch off UAC, Defender, PowerShell logging or command-line auditing. Deleting a `Run` value is still allowed; turning a logging switch off by deleting it is not. Certificates, the scheduled tasks' store, service groups, `ProfileList`, servicing state, `Cryptography` and `HKLM\SOFTWARE\Fettle` may not be changed at all (9.22). | A catalog loaded with `-CatalogPath` must not be able to install persistence (ATT&CK T1547.001, T1546.012, T1546.010, T1546.001) or weaken defences (T1548.002, T1562.001) with Fettle's elevation (9.6, F4). |
| Policy keys | Items that write `HKCU\Software\Policies` or `HKCU\...\CurrentVersion\Policies` must ask for elevation. | Only SYSTEM and Administrators can write those trees [INFERENCE: demonstrated in a public advisory, https://seclists.org/fulldisclosure/2025/Jun/13; Microsoft does not state it]. The lint enforces this, and on its first run it found two items that would have failed with access denied. |
| Environment variables | `HKCU\Environment` accepts only the two allowlisted telemetry opt-outs, enforced by the engine and the lint. | Every program the user starts inherits that environment, `PATH` included. |
| Relevance | Items that cannot apply are hidden with a reason; a selected one is reported as skipped, never dropped. "Nothing to clean" always means a run would change nothing, and anything Fettle cannot read counts as present (section 10). | Hiding must never hide work. |
| Tools, services, features | System tools are resolved in System32 only, and only the exact command lines the embedded catalog runs are allowed, for any catalog. Since 1.13.0 the same holds for the services an item may switch off, the Windows features it may turn off and the system folders it may clean. | No `PATH` hijack of an elevated process, and no `cmd.exe /c` from a catalog (9.6, F4). |
| Redirected folders | Elevated, `%TEMP%`, `%APPDATA%` and `%LOCALAPPDATA%` are followed out of the profile only to folders ordinary accounts can delete in; else the standard folder is used, with a warning. | A program running as the user chooses where they point (9.22). |
| Elevation | Elevated Fettle never runs a binary that an account other than SYSTEM, Administrators and TrustedInstaller could change: it reads the permissions of the file, its folder and every folder above it. It ignores per-user (HKCU) uninstall entries. | Anything unelevated code can write would turn Fettle into an elevation path [INFERENCE: same class as UAC bypasses through user-writable launch points]. Checking only for `C:\Users` missed folders such as `C:\Tools` with loose permissions (9.6, F5). |
| Wrong profile | If elevated as an account other than the signed-in user, per-user items are skipped. | HKCU and `%LOCALAPPDATA%` would be the admin's. |
| Journal and undo | Registry values, deleted registry keys, service start types, disabled tasks, renamed Windows Update folders, hosts, page file, Local Group Policy, moved broken shortcuts and app settings files edited in place are journaled after every item; `-Restore` replays them in reverse. An elevated run also keeps the journal under `HKLM\SOFTWARE\Fettle\Runs`, which only administrators can change, with a SHA-256 for every backup. An elevated `-Restore` replays only that copy, only backups that still match, and only entries that pass a fixed check of their type, keys and paths. | Deleted files, removed apps and app resets cannot be undone, and the UI says so. Anything a program running as you can write must never be replayed with administrator rights (9.6, F2). |
| App settings files (1.8.0) | An in-place edit changes one named file in your own profile, only while its app is closed, and only when the file reads exactly as expected: strict parsing, UTF-8 or UTF-16LE, nothing unexpected. It holds the file alone from read to write, writes through that same handle after checking where the handle leads, backs the original up and journals it first, and reads the result back. | An app's settings file mixes history with settings: deleting it would lose both, and an edit that half understands the file could break it (9.13). |
| Run folder | An elevated run's folder is created with its permissions in one step (readable by you, changed only by administrators) and stays open, without sharing delete access, until the next run replaces it. Event log archives are for administrators only. | The folder's name sits in your profile. Held open, neither it nor a folder above it can be renamed and replaced by a junction while the elevated run writes into it (9.6, F6). |
| Files in use | A file another program holds open is reported with the programs that hold it, which Restart Manager names. `-CloseLockingApps` asks those programs to close the way installers do, never forced, and never asks services, Explorer, console programs, Windows' own session processes, programs in other sessions or Fettle's own PowerShell; an elevated Fettle does not reopen them. `-DeleteAtRestart` (elevated) queues what is left for the next restart, only where nobody but SYSTEM, Administrators and TrustedInstaller can change the file or a folder above it. Handles inside other programs are never closed. | Without `RmForceShutdown` a program that declines the shutdown keeps running [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/rstmgr/guidelines-for-applications]. A queued delete runs by path early in startup [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-movefileexw], so in a folder other accounts can change, a junction planted before the restart would redirect it [INFERENCE: the primitive F1 closed, section 9.6]. Closing a handle inside a program lets its next write land in whatever reuses the handle value [VERIFIED: https://learn.microsoft.com/en-us/previous-versions/technet-magazine/dd547078(v=msdn.10)]. |
| Restore point | Created before runs that change settings or apps, unless one is under 24 hours old on Windows 8 or later; Windows 7 always gets a fresh one. | Windows allows one per 24 hours by default, controlled by `SystemRestorePointCreationFrequency`, a value Microsoft introduces "starting with Windows 8" [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/sr/calling-srsetrestorepoint]. Shadow-copy deletion runs first, because point-in-time restore is built on VSS snapshots [VERIFIED: https://techcommunity.microsoft.com/blog/windows-itpro-blog/point-in-time-restore-for-windows-11-is-now-generally-available/4508101]. |
| Forensic gate | Items flagged `forensic` need `-AcknowledgeForensic` or a GUI confirmation; each maps to ATT&CK and writes an Application event. | See section 7. |
| Defaults | Nothing pre-checked is high or moderate risk, irreversible, data-losing, forensic, or a reset, repair or wipe. The cleanup presets contain no removals. Enforced by the catalog lint (section 8). | Clicking Run on defaults must be boring. |

## 4. Category research

The window shows the categories in sections (1.9.0, section 9.17). **File cleanup** holds 4.1 to 4.6; **OS cleanup**
holds 4.7 to 4.15; **Community rules** holds the winapp2 rules (section 2) when Settings shows them. The catalog's
`sections` list says which, and the lint checks that every category, the nine Fettle adds at run time included, sits
in exactly one.

### 4.1 System cleanup
Windows already deletes temp content on a schedule through the SilentCleanup task, so on-demand temp cleaning is housekeeping, not a performance fix [VERIFIED: https://learn.microsoft.com/en-us/troubleshoot/windows-server/shell-experience/temp-folder-with-logon-session-id-deleted]. Store apps keep a temporary data store that behaves like a cache [VERIFIED: https://learn.microsoft.com/windows/apps/develop/data/store-and-retrieve-app-data]. The safest broad cleaner is Disk Cleanup itself: `cleanmgr /sageset:n` records choices as `StateFlagsNNNN` values under each `VolumeCaches` handler key, and `/sagerun:n` runs them on every drive [VERIFIED: https://learn.microsoft.com/windows-server/administration/windows-commands/cleanmgr] [VERIFIED: https://learn.microsoft.com/en-us/troubleshoot/windows-server/backup-and-storage/automating-disk-cleanup-tool]. Fettle drives those handlers instead of re-implementing them: it clears stale `StateFlags7171` values, sets only the selected handlers, runs `/sagerun:7171`, then removes the values.

There is a conflict here. Microsoft said in 2018 that Disk Cleanup was "being deprecated" in favour of Storage Sense, but in 2026 the tool still ships and the deprecated-features list does not include it [VERIFIED: https://learn.microsoft.com/en-us/windows/whats-new/deprecated-features]. Fettle hides any handler whose key is missing, so a future removal degrades cleanly.

Shader caches (DirectX, NVIDIA, AMD, Intel) are rebuilt on demand, so clearing them makes games stutter until rebuilt. That is why their performance tag is `slower-short`. The Delivery Optimization cache has a supported cmdlet, `Delete-DeliveryOptimizationCache` (1903 and later), and its size comes from `Get-DeliveryOptimizationPerfSnap` [VERIFIED: https://learn.microsoft.com/windows/deployment/do/waas-delivery-optimization-monitor]. The CRL/OCSP URL cache is cleared with `certutil -urlcache * delete` [VERIFIED: https://support.microsoft.com/kb/2328240].

### 4.2 Windows Update and servicing
The component store is cleaned only through DISM. `StartComponentCleanup` removes superseded components now rather than after the scheduled task's 30-day grace period. `/ResetBase` makes every installed update permanent, so they can no longer be uninstalled. `/AnalyzeComponentStore` reports the real size, which is smaller than Explorer shows because of hard links [VERIFIED: https://learn.microsoft.com/en-us/windows-hardware/manufacture/desktop/clean-up-the-winsxs-folder]. The Windows Update reset follows Microsoft's manual procedure: stop BITS, wuauserv and CryptSvc; delete `qmgr*.dat` (since 1.14.0 also `qmgr.db` and `edb*`, where Windows 10 and 11 keep the queue); rename `SoftwareDistribution\DataStore`, `\Download` and `catroot2`; restart [VERIFIED: https://learn.microsoft.com/en-us/windows/deployment/update/windows-update-resources]. Fettle renames with a run-specific suffix and journals it, so `-Restore` can put the folders back. The optional SDDL reset and the legacy `regsvr32` list are not run.

### 4.3 Logs, dumps and diagnostics
Clearing logs frees little space and destroys the evidence used to diagnose crashes, failed updates and intrusions, so most of these items are opt-in, forensic-flagged and mapped to ATT&CK. Clearing an event log writes System event 104, and clearing Security writes event 1102 with the account that did it [VERIFIED: https://learn.microsoft.com/en-us/previous-versions/windows/it-pro/windows-10/security/threat-protection/auditing/event-1102]. Fettle uses `wevtutil cl <log> /bu:<file>` so each log is archived to the run folder first [VERIFIED: https://learn.microsoft.com/windows-server/administration/windows-commands/wevtutil]. Prefetch is a myth: deleting `*.pf` makes launches slower until Windows relearns them, so Fettle offers it only as a privacy item [VERIFIED: https://learn.microsoft.com/en-us/archive/blogs/ryanmy/misinformation-and-the-the-prefetch-flag]. PSReadLine history is T1070.003 [VERIFIED: https://attack.mitre.org/techniques/T1070/003/].

IIS logs are cleaned only when older than 30 days. That is the retention in Microsoft's own clean-up script, and Microsoft lists scripted deletion of old logs as a standard way to control their growth [VERIFIED: https://learn.microsoft.com/en-us/iis/manage/provisioning-and-managing-iis/managing-iis-log-file-storage]. CCleaner offers the same as an Advanced option [INFERENCE: CCleaner community forum, https://community.ccleaner.com/t/i-need-some-guidance-on-using-cc/29929]. On a server that may need investigating, keep them longer: web logs are where web-shell activity shows up.

### 4.4 Privacy: Explorer and shell
These items are the classic usage traces. MRU lists (Run, typed paths, Explorer search, Open/Save dialogs), recent items and jump lists. UserAssist and FeatureUsage counters, shellbags and MUICache. The notification and Timeline databases, the clipboard and Windows Credential Manager. Paths and keys follow BleachBit's `windows_explorer.xml` and are `community` evidence; Microsoft does not document most of these stores. They are also the artifacts DFIR examiners reach for, which is why they are flagged `forensic` (section 7). The Timeline database matters less now: Microsoft stopped uploading new Timeline activity in July 2021 and ended cross-device sync for Entra accounts in January 2024 [VERIFIED: https://learn.microsoft.com/en-us/windows/whats-new/deprecated-features]. The notification and Timeline databases are held open by per-user services (`WpnUserService_*`, `CDPUserSvc_*`), so those items stop and restart the service, which needs elevation. Credential Manager is cleared through the documented `CredEnumerate`/`CredDelete` APIs, generic and domain password types only; certificates are left alone.

The November 2026 review (section 9) added four items here:

- **Remote Desktop bitmap cache** (`Terminal Server Client\Cache`, `*.bmc` and `*.bin`). It holds tiles of remote screens that DFIR tools such as ANSSI's bmc-tools reassemble into images. The location is community-documented [INFERENCE: consistent across DFIR write-ups, for example https://devolutions.net/blog/using-rdp-without-leaving-traces-the-mstsc-public-mode/].
- **Network history** (`NetworkList\Profiles` and unmanaged `Signatures`). It records every network joined, with first and last connection times, and is a staple of forensic analysis [INFERENCE: https://www.sans.org/white-papers/33659/]. Fettle deletes the child keys with a new `subkeys` registry mode that keeps the parent key and exports everything first. The network you are on comes back as Public until you mark it Private again.
- **Paint, WordPad and Windows Media Player recent lists.** These follow BleachBit's `paint.xml`, `wordpad.xml` and `windows_media_player.xml`.
- **Broken shortcuts.** This matches CCleaner's Desktop and Start Menu options, which delete shortcuts "that do not point to a valid file" [INFERENCE: CCleaner community answer, https://community.ccleaner.com/t/wipe-free-space-user-assist-history-and-desktop-shortcuts/39283].

Fettle is stricter about shortcuts than that:

- It judges only absolute targets on fixed, ready local drives.
- It leaves network, removable and unmounted targets alone, along with URLs, shell namespace links and Windows Installer advertised shortcuts.
- It checks the other Program Files folder before calling a target missing.
- It skips a Desktop that OneDrive syncs, because a shortcut there may work on another PC.
- It moves shortcuts instead of deleting them, so undo puts each one back.

### 4.5 Browsers
Chromium browsers (Edge, Chrome, Brave, Vivaldi, Opera, Opera GX) share one profile layout: cache folders, `Network\Cookies`, site storage folders, `History`, `Sessions`, `Login Data` and `Web Data`. Fettle cleans every profile (`Default`, `Profile N`, `Guest Profile`), and skips a browser that is running unless "Close running apps" is on. Firefox keeps caches in the local profile and everything else in the roaming one. Fettle does not offer Firefox history, because Firefox stores history and bookmarks in the same `places.sqlite` [ASSUMPTION: long-standing Firefox storage design; not re-verified here]. Cache items are pre-checked; cookies, site data, sessions and saved passwords are not, because they sign you out or lose data.

Internet Explorer is gone, but Edge's IE mode still uses the WinINet stores. The review therefore added history, cookies and DOM storage, compatibility caches and IntelliForms, following BleachBit's `internet_explorer.xml`. Windows usually holds `WebCacheV01.dat` open, so that part often reports locked files. Chromium crash reports (`Crash Reports` and `Crashpad` under the user-data folder) are BleachBit items too; crash dumps can contain fragments of open pages.

Chrome's on-device AI model is better removed by policy than by deleting its folder. `GenAILocalFoundationalModelSettings = 1` stops the download and deletes an existing model, in Chrome 124 and later [VERIFIED: https://chromium.googlesource.com/chromium/src/+/main/components/policy/resources/templates/policy_definitions/GenerativeAI/GenAILocalFoundationalModelSettings.yaml]. Deleting the folder alone would only trigger a new download [INFERENCE: the policy exists because the model downloads automatically].

### 4.6 Applications
New Teams' cache is `%LOCALAPPDATA%\Packages\MSTeams_8wekyb3d8bbwe\LocalCache\Microsoft\MSTeams`; classic Teams used `%APPDATA%\Microsoft\Teams` [VERIFIED: https://learn.microsoft.com/en-us/troubleshoot/microsoftteams/teams-administration/clear-teams-cache]. `onedrive.exe /reset` resets sync relationships without deleting files [VERIFIED: https://support.microsoft.com/en-us/office/reset-onedrive-34701e00-bf7b-42db-b960-84905399050c]. Per-user OneDrive lives under `%LOCALAPPDATA%`, a folder the user can write to, so an elevated Fettle refuses to run that binary (section 3). Office keeps recent-file shortcuts in `%APPDATA%\Microsoft\Office\Recent` and diagnostic logs in `OffDiag`, both BleachBit items. Office 2016 and later also keep per-account recent lists in the registry and in Microsoft 365's cloud history. Those refill from the account, so Fettle leaves them alone (section 6).

**App history (1.7.0).** Eleven items clear the history lists that third-party apps keep for themselves: 7-Zip, WinRAR, PuTTY, WinSCP, FileZilla, Everything, MPC-HC, MPC-BE, GIMP's action search, the JetBrains IDEs' recent projects and Acrobat's recent files. Each removes only the list, by registry key, named value or whole file, and leaves favorites, saved sessions, sites, host keys and settings in place. Each sits in its own group, named after its app. They are off by default and in no preset, and Fettle never closes their apps (`closePolicy`, 9.12). Where each app keeps its history, what sits next to it and the app's own control are in `docs/research/11-app-history-editors-tools.md` and `12-app-history-media-docs.md`, with their sources. None of these apps was installed on the test PC, so the locations come from vendor source code and documentation, and for WinRAR and parts of Acrobat from community reports.

**App history, phase 2 (1.8.0).** Nine more items, and two changed, clear history that apps keep inside their own settings files: VLC, Notepad++, LibreOffice, Audacity, IrfanView, XnView MP, Total Commander, HandBrake, the Windows 11 Notepad app, GIMP's Document History and WinSCP's INI mode. Fettle edits those files in place with four new action types (`inisection`, `xmlnode`, `jsonkey`, `apphive`) and removes only the history entries; section 9.13 gives the rules. None of these apps was installed on the test PC (the Store Notepad was, with an empty list), so the locations come from vendor source code and documentation, and for IrfanView, XnView MP, Total Commander and Notepad from community reports.

### 4.7 Network
Settings > Network reset removes and reinstalls every adapter and resets networking components. VPN clients and Hyper-V virtual switches may need setting up again afterwards [VERIFIED: https://support.microsoft.com/en-gb/windows/use-network-reset-c9131aa0-7463-427b-a13e-4a61c50708ef]. That `netcfg -d` is the command behind it is community knowledge, not a Microsoft statement. `netsh int ip reset` rewrites the TCP/IP registry keys [VERIFIED: https://support.microsoft.com/kb/299357]. `netsh winsock reset` is part of Microsoft's Windows Update reset guidance [VERIFIED: https://learn.microsoft.com/en-us/windows/deployment/update/windows-update-resources]. For the hosts file, Microsoft's reset article supplies a default text. Fettle does not copy it. It writes its own comments-only file, which behaves the same because every line of the Windows default is a comment, and it backs up the old file first [VERIFIED: https://support.microsoft.com/en-us/help/972034]. The firewall reset removes every custom rule and is mapped to T1562.004 [VERIFIED: https://attack.mitre.org/techniques/T1562/004/].

`klist purge` deletes the Kerberos tickets of the current logon session, the usual fix for stale group membership after a permission change. Microsoft warns it can stop you authenticating to resources until you sign out and back in [VERIFIED: https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/klist]. An elevated Fettle runs in the elevated logon session, so it purges those tickets, not the ones your normal session uses [INFERENCE: UAC gives the elevated token its own linked logon session].

### 4.8 Repair and reset
DISM `/RestoreHealth` repairs the component store from Windows Update [VERIFIED: https://learn.microsoft.com/en-us/windows-hardware/manufacture/desktop/repair-a-windows-image], then `sfc /scannow` repairs protected files [VERIFIED: https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/sfc]; Fettle runs them in that order. For WMI, Microsoft's guidance is to verify first and salvage only an inconsistent repository; `/resetrepository` discards registered providers and is not offered [VERIFIED: https://techcommunity.microsoft.com/blog/askperf/wmi-repository-corruption-or-not/375484]. Re-registering inbox apps must run unelevated, "or the package will be registered to the admin instead of the user" [VERIFIED: https://learn.microsoft.com/en-us/troubleshoot/windows-client/shell-experience/modern-inbox-store-apps-troubleshooting-guidance]. That page shows the command for one app; applying it to every package is Fettle's inference, and it is rated high risk. `wsreset` has no current Microsoft Learn page and is `community` evidence.

Resetting Local Group Policy means moving the `GroupPolicy` folders aside and running `gpupdate /force`. That is the community procedure, built on the documented `gpupdate` [VERIFIED: https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/gpupdate]. Resetting security policy with `secedit /configure` and `defltbase.inf` is not supported on Vista and later, so Fettle does not do it [INFERENCE: KB 313222 said so; Microsoft has taken the page down]. Power plans reset with `powercfg -restoredefaultschemes` [VERIFIED: https://learn.microsoft.com/en-us/windows-hardware/design/device-experiences/powercfg-command-line-options]. Page file management goes back to automatic through `Win32_ComputerSystem.AutomaticManagedPagefile` [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/cimwin32prov/win32-computersystem]. Performance counters are rebuilt with `lodctr /R` [VERIFIED: https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/lodctr].

The review added two repairs:

- **App reset.** `Reset-AppxPackage` returns an app to a freshly installed state [VERIFIED: https://learn.microsoft.com/en-us/powershell/module/appx/reset-appxpackage]. Fettle offers it for the Store, the Windows Security app and Photos, for the current account only. Microsoft's page does not say which builds include the cmdlet, so Fettle checks for it at runtime and hides these items where it is missing.
- **Online disk scan.** `Repair-Volume -Scan` repairs nothing and logs corruption to `$corrupt`, the equivalent of `chkdsk /scan` [VERIFIED: https://learn.microsoft.com/en-us/powershell/module/storage/repair-volume]. The page documents only a `UInt32` output, but a Microsoft Q&A transcript shows it printing `NoErrorsFound` [INFERENCE: output seen in https://learn.microsoft.com/en-us/answers/questions/383995/clusterperformancehistory-volume-wants-to-be-repai]. Fettle treats that or 0 as clean and reports anything else word for word, with the spot-fix command. The scan runs as a job, so the window stays responsive and Cancel works.

### 4.9 Storage and optimization
Reserved storage holds roughly 7 GB for updates. It can be turned off with `DISM /Set-ReservedStorageState`, but Windows refuses while it is in use, and updates can then fail on a full disk [VERIFIED: https://learn.microsoft.com/en-us/windows-hardware/manufacture/desktop/dism-storage-reserve]. The DISM options exist from Windows 10 version 2004; reserved storage itself arrived in 1903, without them [VERIFIED: https://techcommunity.microsoft.com/blog/windows-itpro-blog/managing-reserved-storage-in-windows-10-environments/1297070], so the item starts at build 19041. Hibernation can be switched off, which also removes Fast Startup, or shrunk to the reduced type that keeps Fast Startup (`powercfg /h /type reduced`). CompactOS compresses Windows binaries [VERIFIED: https://learn.microsoft.com/en-us/windows-hardware/manufacture/desktop/compact-os].

`pnputil /delete-driver` without `/force` refuses packages in use (1607 and later), and `/remove-device` exists from Windows 10 2004 [VERIFIED: https://learn.microsoft.com/windows-hardware/drivers/devtest/pnputil-command-syntax]. Fettle's superseded-driver cleanup relies on that refusal as its safety net, and it limits ghost-device removal to 2004 and later. Shadow copy deletion is T1490 and the hallmark of ransomware [VERIFIED: https://attack.mitre.org/techniques/T1490/]. Fettle exposes it as two explicit items, "all but the newest per volume" and "all", and runs them before creating its own restore point [VERIFIED: https://support.microsoft.com/help/5005357]. Drive optimization uses `defrag /O`, which retrims SSDs and defragments HDDs as Windows sees fit [VERIFIED: https://learn.microsoft.com/windows-server/administration/windows-commands/defrag].

### 4.10 Wipe
`cipher /w` overwrites deallocated space three times (0x00, 0xFF, random) [VERIFIED: https://learn.microsoft.com/en-us/troubleshoot/windows-server/windows-security/use-cipher-to-overwrite-deleted-data]. NIST SP 800-88 Rev. 2 (September 2025) replaced Rev. 1 [VERIFIED: https://csrc.nist.gov/pubs/sp/800/88/r2/final]. On flash media, wear levelling and over-provisioning mean an overwrite cannot reach every physical cell, which is why NIST favours cryptographic erase [INFERENCE: from SP 800-88 Rev. 2 guidance on flash media]. Fettle therefore offers free-space wiping only as a hygiene step. It ships no per-file shredder, because a shredder implies a guarantee that SSDs cannot give. `manage-bde -w` covers BitLocker volumes encrypted in used-space-only mode [VERIFIED: https://learn.microsoft.com/windows-server/administration/windows-commands/manage-bde-wipefreespace]. `cipher /w` is itself a detection: Sigma rule 4b046706-5789-4673-b111-66f25fe99534 [VERIFIED: https://detection.fyi/sigmahq/sigma/windows/process_creation/proc_creation_win_cipher_overwrite_deleted_data].

The review added page-file clearing at shutdown, the "Shutdown: Clear virtual memory pagefile" policy. Microsoft documents what it does and warns that it can add minutes to every shutdown [VERIFIED: https://learn.microsoft.com/en-us/previous-versions/windows/it-pro/windows-10/security/threat-protection/security-policy-settings/shutdown-clear-virtual-memory-pagefile]. It is a shutdown step, so a crash or power cut skips it [INFERENCE: from where the clearing happens]. The page names the policy but not its registry value. Fettle writes `ClearPageFileAtShutdown = 1` under `Session Manager\Memory Management`, where the policy is stored [ASSUMPTION: the long-standing location, not stated on the page]. It is the only value Fettle may write under `HKLM\SYSTEM`, and only for an item that opts in (section 3).

### 4.11 Bloatware: how it arrives and how it is removed
Bloat arrives four ways:

- **Inbox Store apps.** Installed for each user from provisioned packages: `Remove-AppxPackage` takes them from existing users [VERIFIED: https://learn.microsoft.com/en-us/powershell/module/appx/remove-appxpackage], and `Remove-AppxProvisionedPackage` stops new users from getting them [VERIFIED: https://learn.microsoft.com/en-us/powershell/module/dism/remove-appxprovisionedpackage]. `-AllUsers` "works off the parent package type", so bundles must be removed as bundles; Fettle does that.
- **Sponsored apps.** Pushed silently by the Content Delivery Manager (Candy Crush and similar) and reinstalled unless its values are turned off. Microsoft's own policy for this, "Turn off Microsoft consumer experiences", is honoured only on Enterprise, Education and IoT Enterprise; Pro is not supported [VERIFIED: https://learn.microsoft.com/en-us/windows/client-management/mdm/policy-csp-experience].
- **OEM Store apps and desktop software.**
- **Trialware.**

Microsoft now offers a supported route for managed devices: the "Remove default Microsoft Store packages from the system" policy (CSP `RemoveDefaultMicrosoftStorePackages`). It names 26 apps and, since 2026, takes the family name of any other [VERIFIED: https://learn.microsoft.com/en-us/windows/configuration/policy-based-inbox-app-removal/policy-based-inbox-app-removal], on Windows 11 Enterprise and Education, first 25H2 only [VERIFIED: https://techcommunity.microsoft.com/blog/windows-itpro-blog/policy-based-removal-of-pre-installed-microsoft-store-apps/4463835] and now 24H2 and later [VERIFIED: `AppxPackageManager.admx` in Windows 11 26H2, build 26300]. On those devices, use the policy and let Fettle handle everything else; `ads.inboxapps.policy` (1.14.1) sets it for News, Weather and Solitaire.

Retirement status changes what removal costs. The following are verified against Microsoft's deprecated and removed lists [VERIFIED: https://learn.microsoft.com/en-us/windows/whats-new/deprecated-features] [VERIFIED: https://learn.microsoft.com/en-us/windows/whats-new/removed-features]:

- Already pulled from the Store: Paint 3D (November 4, 2024), 3D Builder (July 2024), Maps (by July 2025) and 3D Viewer (July 1, 2026).
- Windows Subsystem for Android and the Amazon Appstore left the Store on March 5, 2025, so removing them also deletes installed Android apps [VERIFIED: https://learn.microsoft.com/en-us/windows/android/wsa/].
- Tips and Steps Recorder were deprecated in November 2023.
- Family Safety was deprecated in November 2026.
- WordPad is gone from 24H2.
- Windows Mixed Reality was removed in 24H2.

Apps pulled from the Store cannot be reinstalled, so Fettle flags them `irreversible` and never pre-checks them. The catalog's app items are written for Windows 10 and 11 and stay there; on Windows 8.1 the installed apps are listed one by one as "other installed apps", rated high risk (section 9.4). Mail, Calendar and People lost support on December 31, 2024. Microsoft warns that with IMAP or POP accounts the data may exist only on the PC, so that item is flagged `dataloss` and unchecked [VERIFIED: https://support.microsoft.com/office/dba65c49-648d-4d76-9f88-b7bc22a2cc3d].

For Copilot, Microsoft documents removal with `Remove-AppxPackage` and blocking with AppLocker. It calls the `TurnOffWindowsCopilot` policy "legacy" and "subject to near-term deprecation" [VERIFIED: https://learn.microsoft.com/windows/client-management/manage-windows-copilot]. Quick Assist has been abused by Storm-1811 for vishing-to-ransomware, and Microsoft advises blocking or uninstalling it where unused [VERIFIED: https://www.microsoft.com/en-us/security/blog/2024/05/15/threat-actors-misusing-quick-assist-in-social-engineering-attacks-leading-to-ransomware/].

Two Store sources conflict. Microsoft's troubleshooting guidance links an article saying removing or reinstalling the Microsoft Store "isn't supported" [VERIFIED: https://learn.microsoft.com/en-us/troubleshoot/windows-client/shell-experience/modern-inbox-store-apps-troubleshooting-guidance]. Yet under the Digital Markets Act the Store became uninstallable in the European Economic Area [VERIFIED: https://blogs.windows.com/windows-insider/2025/06/02/updates-to-windows-for-the-digital-markets-act/]. Fettle keeps the Store, its purchase app, App Installer (winget), Windows Security and all frameworks on a protected list everywhere. Edge removal is out of scope (section 6).

**Compared with Win11Debloat** [VERIFIED: https://github.com/Raphire/Win11Debloat], Fettle pre-checks less:

- Streaming and social apps (Spotify, Netflix, TikTok and similar) stay unchecked because people install them on purpose.
- Utilities that hold user content (Sticky Notes, Journal, To Do, Clock, Sound Recorder) stay unchecked.
- Teams for work or school stays unchecked.
- Quick Assist stays unchecked, because families use it for remote help.
- Apps pulled from the Store stay unchecked because removal is permanent.

Microsoft's own Virtual Desktop Optimization Tool lists many of the same packages [VERIFIED: https://github.com/The-Virtual-Desktop-Team/Virtual-Desktop-Optimization-Tool]. Its service and task changes (disabling SysMain, defrag or System Restore) are tuned for VDI and are wrong for physical PCs, so Fettle adopts only the telemetry-related ones and marks them `community`.

### 4.12 OEM and third-party software
OEM utilities are often the least defended privileged code on a laptop. Removing what you do not use is attack-surface reduction, and the CVEs below are the reason these items exist.

- Dell's firmware update driver `dbutil_2_3.sys` gave any local user kernel access (CVE-2021-21551) [VERIFIED: https://www.dell.com/support/kbdoc/000186019].
- ASUS DriverHub allowed one-click remote code execution through an origin check that accepted `driverhub.asus.com.<anything>` (CVE-2025-3462 and CVE-2025-3463, fixed May 2025) [VERIFIED: https://nvd.nist.gov/vuln/detail/CVE-2025-3462].
- Lenovo Vantage had local privilege-escalation flaws (CVE-2025-6230 [VERIFIED: https://nvd.nist.gov/vuln/detail/CVE-2025-6230], and -6231 and -6232 per Lenovo advisory LEN-196648 [ASSUMPTION: advisory contents seen only through secondary reporting]).

Some OEM utilities control fan curves, battery charge limits or hotkeys. So OEM items are moderate or high risk and never pre-checked, and Dell Command | Update is deliberately not matched. Desktop programs are uninstalled through MSI (`msiexec /x`) or their own quiet uninstall string. When elevated, Fettle skips per-user uninstall entries and any uninstaller under `C:\Users`.

### 4.13 Optional features and Features on Demand
- PowerShell 2.0 was removed from 24H2 in August 2025. Where it still exists it allows downgrade attacks that bypass AMSI and script block logging [VERIFIED: https://learn.microsoft.com/en-us/windows/whats-new/removed-features].
- WMIC was removed from 24H2 and later in August 2026, and is a LOLBin while present.
- VBScript was deprecated in October 2023. It is still a common malware loader path, but removing it breaks old `.vbs` scripts.
- SMB1 is off by default on modern builds. Old NAS units and printers may still need it.
- Microsoft Defender Application Guard is unavailable from 24H2.
- Recall is removed with `Disable-WindowsOptionalFeature -FeatureName Recall -Remove`, as Microsoft documents [VERIFIED: https://learn.microsoft.com/en-us/windows/client-management/manage-recall].

Features are listed only when installed or enabled. Optional features are detected through `Win32_OptionalFeature`, which is fast. Features on Demand need `Get-WindowsCapability`, which is slow, so they are checked only when you analyze.

### 4.14 Ads, AI and telemetry
These items are configuration, not cleaning. Every value is journaled. The per-user privacy values are also written to the Default user hive so new accounts inherit them; per-user policies and environment variables are not.

| Setting | What Fettle does |
|---|---|
| Recall | Disabling "Allow Recall to be enabled" removes the Recall bits after a restart; "Turn off saving snapshots" exists for the device and for each user [VERIFIED: https://learn.microsoft.com/en-us/windows/client-management/manage-recall]. |
| Widgets | Turned off with `AllowNewsAndInterests = 0`. Microsoft lists the policy for Pro, Enterprise, Education, IoT Enterprise and Windows SE, not Home, so the item is hidden on Home [VERIFIED: https://learn.microsoft.com/windows/client-management/mdm/policy-csp-newsandinterests]. |
| News and interests (Windows 10) | Windows 10's taskbar feed has its own policy, `Feeds/FeedsEnabled`, for Windows 10 Pro, Business, Enterprise and Education only [VERIFIED: https://learn.microsoft.com/en-us/windows/client-management/mdm/policy-csp-feeds]. The page gives no registry value; Fettle writes `Windows Feeds\EnableFeeds = 0`, where the Group Policy template stores it (`inference`). |
| Diagnostic data | Set to Required (`AllowTelemetry = 1`). The off value only works on Enterprise, Education and Server, so Fettle does not pretend otherwise [VERIFIED: https://learn.microsoft.com/windows/privacy/changes-to-windows-diagnostic-data-collection]. |
| Cloud optimized content, consumer experiences | Policies offered only where the edition honours them (Enterprise, Education, IoT Enterprise). |
| DiagTrack service, CEIP tasks | Disabled as in Microsoft's VDI tool (`community`), now including Autochk `Proxy` and the Disk Diagnostic data collector. They stop data reaching reporting features such as Windows Update for Business reports. |
| Click to Do, Settings agent, Paint AI | `DisableClickToDo` (device and user), `DisableSettingsAgent` (Enterprise, Education, IoT Enterprise), and Paint's `DisableCocreator`, `DisableGenerativeFill` and `DisableImageCreator` [VERIFIED: https://learn.microsoft.com/windows/client-management/mdm/policy-csp-windowsai]. |
| Notepad AI | The `DisableAIFeaturesInNotepad` policy (Windows 11 22H2 and Notepad 11.2503.16.0 or later) [VERIFIED: https://learn.microsoft.com/en-us/windows/client-management/manage-notepad]. Fettle writes the registry value the page gives, `HKLM\SOFTWARE\Policies\WindowsNotepad\DisableAIFeatures = 1`. |
| Microsoft Edge | Copilot and AI features, new tab ads and shopping, background mode and startup boost, and diagnostic data at Required (`DiagnosticData = 1`; Microsoft labels 0 "not recommended") [VERIFIED: https://learn.microsoft.com/en-us/deployedge/microsoft-edge-policies]. Some debloaters still set the obsolete `CopilotCDPPageContext` and the deprecated `WalletDonationEnabled`; Fettle does not write them. The desktop shortcut that comes back after updates is removed with the Edge Update policy `RemoveDesktopShortcutDefault = 1`, which deletes system-level shortcuts only; value 2 would also delete shortcuts users made, so Fettle never uses it. `CreateDesktopShortcutDefault = 0` covers new installs [VERIFIED: https://learn.microsoft.com/en-us/deployedge/microsoft-edge-update-policies]. |
| Secure DNS side effect | Any browser policy makes Edge, Chrome and Brave treat the PC as managed. An Edge engineer explains that anything listed in `edge://policy` counts [INFERENCE: Microsoft Tech Community, https://techcommunity.microsoft.com/discussions/edgeinsiderenterprise/found-a-bug-in-edge-87-policy/1801503]. On a managed device Edge sends no DNS-over-HTTPS queries unless `DnsOverHttpsMode` is set [VERIFIED: https://learn.microsoft.com/en-us/deployedge/microsoft-edge-policies/dnsoverhttpsmode], and Chrome disables Secure DNS "via the presence of one or more enterprise policies" [VERIFIED: https://blog.chromium.org/2020/05/a-safer-and-more-private-browsing-DoH.html]. Every browser policy item now says so, and three opt-in items set `DnsOverHttpsMode = automatic` (DoH when the provider supports it, plain DNS on error) for Edge, Chrome and Brave. The lint rejects a browser policy item that does not mention it. |
| Brave | Rewards, Wallet, VPN, Leo AI chat, News and the usage ping, using Brave's documented policy names, which Brave says work through the registry on Home too [VERIFIED: https://support.brave.app/hc/en-us/articles/360039248271]. Brave names the key (`Software\Policies\BraveSoftware\Brave`) but not the hive; HKLM is where Chromium reads machine policy, so the items are `inference`. |
| CEIP, clipboard, settings sync, background apps | `CEIPEnable = 0`, which also stops Application Telemetry and the Inventory Collector [VERIFIED: https://learn.microsoft.com/en-us/windows/client-management/mdm/policy-csp-admx-icm, https://learn.microsoft.com/en-us/windows/client-management/mdm/policy-csp-admx-appcompat]. `AllowCrossDeviceClipboard = 0` (Pro and up, 1809 and later) [VERIFIED: https://learn.microsoft.com/en-us/windows/client-management/mdm/policy-csp-privacy]. `DisableSettingSync = 2` with `DisableSettingSyncUserOverride = 1`, and `LetAppsRunInBackground = 2`, both from Microsoft's connection guide. The guide warns that blocking background apps can break Cortana and Search, so that item is moderate risk [VERIFIED: https://learn.microsoft.com/en-us/windows/privacy/manage-connections-from-windows-operating-system-components-to-microsoft-services]. |
| Office and developer tools | Microsoft 365 Apps: diagnostic data at Required and optional connected experiences off, per user (version 1904 and later) [VERIFIED: https://learn.microsoft.com/en-us/microsoft-365-apps/privacy/manage-privacy-controls]. PowerShell 7 (`POWERSHELL_TELEMETRY_OPTOUT`) [VERIFIED: https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_telemetry]. The .NET SDK (`DOTNET_CLI_TELEMETRY_OPTOUT`) [VERIFIED: https://learn.microsoft.com/en-us/dotnet/core/tools/telemetry]. Visual Studio (`SQM\OptIn = 0`) [VERIFIED: https://learn.microsoft.com/en-us/visualstudio/ide/visual-studio-experience-improvement-program]. Each appears only when its product is installed. The two environment variables reach programs started after the next sign-in, because Windows builds a user's environment at sign-in [INFERENCE: the registry write does not broadcast the change to Explorer]. |
| Device metadata | `PreventDeviceMetadataFromNetwork = 1` stops manufacturer apps and metadata from downloading when hardware connects [VERIFIED: https://learn.microsoft.com/en-us/windows/privacy/manage-connections-from-windows-operating-system-components-to-microsoft-services]. Microsoft deprecated device metadata in May 2025. |
| Delivery Optimization peers | `DODownloadMode = 0` (HTTP only). The default is 1 (LAN peers). Bypass (100) is deprecated on Windows 11 and never used [VERIFIED: https://learn.microsoft.com/en-us/windows/deployment/do/waas-delivery-optimization-reference]. |
| Speech, inking, language list, app-launch tracking | Values from Microsoft's connection-management guide, for the current user and new users [VERIFIED: https://learn.microsoft.com/en-us/windows/privacy/manage-connections-from-windows-operating-system-components-to-microsoft-services]. |
| Search highlights, Start recommendations | `EnableDynamicContentInWSB = 0`, on Windows 10 20H2 and later (March 2022 update) as well as Windows 11; the first catalog limited it to Windows 11 22H2 [VERIFIED: https://learn.microsoft.com/en-us/windows/client-management/mdm/policy-csp-search]; `HideRecommendedPersonalizedSites` and `HideRecommendedSection` (Pro and up, 22H2 and later) [VERIFIED: https://learn.microsoft.com/en-us/windows/client-management/mdm/policy-csp-start]. Hiding the Recommended section also hides recent files, so it is a preference rather than ad removal. |
| Account, Phone Link and backup prompts | Added to the suggestions item from Win11Debloat's list (`community`). |

**Correction.** An earlier summary of this work said Microsoft does not document a policy that uninstalls the Copilot app. That holds for the Copilot management page, but the WindowsAI policy CSP does list `RemoveMicrosoftCopilotApp` for 24H2 and later. Its applicability table names Enterprise, Education and IoT Enterprise, while its description also mentions Pro [VERIFIED: https://learn.microsoft.com/windows/client-management/mdm/policy-csp-windowsai]. The page gives no registry value; the policy template has one, `RemoveMicrosoftCopilotApp` under `Software\Policies\Microsoft\Windows\WindowsAI` [VERIFIED: `WindowsCopilot.admx` in Windows 11 26H2, build 26300]. Fettle still does not set it: it acts only under conditions of its own, among them that the app was not used for 28 days. Removing the Copilot apps (Debloat: Microsoft apps) does the job directly.

### 4.15 Startup apps
Fettle lists your enabled Run-key and Startup-folder entries and disables them the way Task Manager does. It writes a `StartupApproved` value whose first byte is odd, followed by a timestamp, and leaves the entry itself in place, so it can be re-enabled in Task Manager or undone [INFERENCE: format observed from Task Manager behaviour and community documentation; Microsoft does not document it].

Startup apps installed from the Store are listed since 1.14.0. Windows keeps their switch in `State` under `HKCU\Software\Classes\Local Settings\Software\Microsoft\Windows\CurrentVersion\AppModel\SystemAppData\<package family>\<task>`; Fettle turns 2 (enabled) into 1 (disabled by the user) and journals it. The numbers are those of `StartupTaskState` [VERIFIED: https://learn.microsoft.com/en-us/uwp/api/windows.applicationmodel.startuptaskstate]; that Windows stores the same ones there is observed, not documented [INFERENCE].

The review added enabled scheduled tasks outside `\Microsoft\`. They are disabled with `Disable-ScheduledTask`, never deleted, and undo re-enables them [VERIFIED: https://learn.microsoft.com/en-us/powershell/module/scheduledtasks/disable-scheduledtask]. On Windows 7, which has no ScheduledTasks module, the same is done through the Task Scheduler scripting object (section 9.4). Windows 7 does not read `StartupApproved` (Task Manager's Startup tab arrived with Windows 8), so Run-key and Startup-folder entries are not offered there. Tasks whose name or command mentions an updater are rated moderate, because disabling them stops that app's security fixes. Nothing here is pre-checked.

### 4.16 Security hardening (removed in 1.6.0)

Fettle 1.4 to 1.5.3 had a `Security: hardening` category of 12 policy items (AutoRun, LLMNR, AlwaysInstallElevated, WDigest, PowerShell script block logging, process command lines in event 4688, Solicited Remote Assistance, insecure guest sign-ins to file shares, three Microsoft Defender attack surface reduction rules and potentially unwanted app blocking), a `hardening` preset, and read-only security posture and persistence checks in `-Doctor`. Fettle 1.6.0 removed all of them: Fettle cleans, resets and debloats, and hardening Windows or judging its security posture is a security tool's job. The registry deny list (section 3) still refuses any catalog value that weakens security, `-Doctor` still names the antivirus because security tools can block or flag cleaning (11.3), and `-Restore` still undoes a 1.4 to 1.5.3 run that applied these items. Section 9.11 has the details.

## 5. Performance: what actually helps
Most cleaning recovers disk space, not speed:

- **Can slow things down:** clearing prefetch, shader caches, icon and thumbnail caches, and the search index costs performance until they rebuild (`slower-short`).
- **Can actually help (`may-improve`):** repairs (DISM, SFC, WMI, the Windows Update reset), drive optimization, and the network resets when something is broken.
- **Reduces background activity (`reduces-background`):** removing bloat and turning off suggestion, telemetry and widget features. Its effect is real but modest.
- **Speed is not the reason:** the strongest reason to remove OEM utilities and trialware is security (4.12).

Microsoft's own advice for a slow PC starts with Windows updates, a malware scan, free disk space, fewer startup apps and a restart [VERIFIED: https://support.microsoft.com/en-us/help/4002019]. `-Doctor` reports the parts Fettle can read: free space below 10%, ten or more startup apps, more than a week without a restart, and disks that do not report themselves healthy (11.3). Storage Sense can do the space part on a schedule (`sto.storagesense.policy`). The popular registry and kernel tweaks that promise more are in section 6, with what the sources say about each. Fettle's own speed (how long a run takes) is in section 9.6, P1 to P3.

## 6. What Fettle deliberately does not do

| Not done | Reason |
|---|---|
| Registry cleaning | Unsupported by Microsoft [VERIFIED: https://support.microsoft.com/kb/2563254]; the gains are imaginary and the failure modes are real. |
| Security policy reset (`secedit` + `defltbase.inf`) | Unsupported on Vista and later [INFERENCE: KB 313222 said so; Microsoft has taken the page down]. |
| WMI `/resetrepository` | Discards provider registrations; salvage first [VERIFIED: https://techcommunity.microsoft.com/blog/askperf/wmi-repository-corruption-or-not/375484]. |
| Manual WinSxS, `Installer` or `servicing` deletion | Only DISM may change the component store [VERIFIED: https://learn.microsoft.com/en-us/windows-hardware/manufacture/desktop/clean-up-the-winsxs-folder]. |
| Microsoft Defender history, quarantine, settings or sample submission | Security control state; removing it hides detections. |
| Firewall logs, SRUM, Amcache, USN journal | High forensic value, negligible space, and no supported way to clear them safely. |
| Driver updaters | Out of scope and a common source of bad drivers. |
| Disabling SysMain, defrag or System Restore | VDI-specific guidance that hurts physical PCs. |
| Removing Edge | Supported only in the EEA, and other components embed Edge's runtime. |
| File shredding | Cannot be guaranteed on SSDs (4.10). |
| Firefox history | Shares `places.sqlite` with bookmarks. |
| Closing an app to clear its history | The app history items wait until you close the app: those apps write their lists back when they exit, and some hold unsaved work (9.12). |
| Paint's recent list, and the file dialog history of the Store Notepad | Both sit in the app's `SystemAppData\Helium\User.dat`, which could not be opened on the test PC even as a copy (9.13). |
| Rewriting a settings file Fettle cannot read exactly | An in-place edit refuses the whole file instead: an encoding it does not know, a line that is not a key, a duplicate section, a DTD, a default namespace, duplicate JSON keys (9.13). |
| History kept with your data: VS Code, Sublime Text, Visual Studio, PeaZip, the Store Media Player and Photos, VLC 4, foobar2000, SumatraPDF, PDF-XChange, Foxit | The list shares a database or file with unsaved work, a library, pins or favorites, or sits in a format Fettle cannot edit safely. Use the app's own control (research notes 11 and 12). |
| Microsoft Store, App Installer, Windows Security, frameworks | Protected list; removing them breaks app installs and security UI. |
| Resetting default apps (browser, PDF) | Since February 2024 the UserChoice Protection Driver blocks `reg.exe`, `powershell.exe` and similar tools from writing the http, https and `.pdf` `UserChoice` keys [INFERENCE: reverse-engineering reports such as https://binary.ninja/2026/08/04/ucpd-dynamic-rules.html; Microsoft does not document the driver]. Use Settings > Default apps. |
| `Package Cache`, `MSOCache` | Needed to repair, patch and uninstall MSI and Office products. |
| `MeasuredBoot` logs, broad `%WINDIR%\Logs` sweeps | Boot-integrity and servicing evidence; specific log items are offered instead. |
| BAM, ShimCache (AppCompatCache), USBSTOR | Execution and device history in the SYSTEM hive: high forensic value, and inside the registry deny zone. |
| Disabling Windows Error Reporting or Defender sample submission | Some debloaters do both. They hide crashes from diagnosis and weaken protection. |
| Excluding drivers from Windows Update | Drivers carry security fixes too. |
| Removing third-party updaters | Disabling their tasks is offered, with a warning (4.15); uninstalling them breaks the app's patching for good. |
| VDI-only settings from Microsoft's VDI tool | Tuned for pooled virtual desktops (4.11); only DiagTrack and the CEIP tasks are adopted. |
| UI tweaks (taskbar alignment, classic context menu) | Preferences, not cleanup. |
| PATH cleanup, context-menu and service managers, duplicate finder, whole-drive wipe | CCleaner's Tools-style features. They break systems easily, and a whole-drive wipe belongs in a dedicated offline tool. |
| `RemoveMicrosoftCopilotApp` policy | It acts only under conditions of its own (4.14); the Copilot items do the job. |
| WSL and VHD(X) compaction | Needs WSL shut down and a disk-level operation; a mistake costs the whole distribution. |
| Windows Hello (`Ngc`) reset | Breaks PIN and biometric sign-in. |
| Web credentials in Credential Manager | They live in the Windows Vault, which `CredEnumerate` does not reach, so the credentials item clears Windows credentials only [INFERENCE: web credentials are exposed through the PasswordVault API instead]. |
| Duplicating Storage Sense | Storage Sense already cleans temp files and the Recycle Bin on a schedule. Turn it on rather than running a cleaner on a timer. |
| SQLite `VACUUM` of browser databases | Small gains, and a corruption risk if the browser is running. |
| Office 2016 and later per-account and cloud recent lists | They refill from Microsoft 365. |
| Debloater values no source confirms | Not shipped until one does, for example disabling `WSAIFabricSvc`. |
| Disabling IPv6, Teredo or other IPv6 components | Microsoft does not recommend disabling IPv6 or its components, because some Windows components may stop working; it recommends preferring IPv4 instead [VERIFIED: https://support.microsoft.com/kb/929852]. The value also lives under `HKLM\SYSTEM`, inside the registry deny zone. |
| Setting services to Manual or Disabled in bulk, `svchost` split thresholds | Service lists change with every release, and a service a script turned off breaks features with no visible cause. |
| Turning location off | A preference with side effects: Find my device and automatic time zone use it [INFERENCE: both are location-based features]. |
| NCSI active probe off | Windows then cannot detect captive portals or report connectivity correctly to apps [INFERENCE: the probe is how Windows decides it has internet access]. |
| Disabling the WAP Push service (`dmwappushservice`) | MDM enrollment and policy sync use it [INFERENCE: device management routes push notifications through it], so it would quietly break Intune. |
| Disabling search indexing | Start, Outlook and File Explorer search depend on it; the rebuild item covers a corrupt index. |
| Visual effects, animations, feature flags (ViVe) | Preferences, and feature flags are unsupported and change between builds. |
| Disabling WPBT (`DisableWpbtExecution`) | Undocumented and under `HKLM\SYSTEM`; turn the vendor feature off in firmware instead. |
| Blocking vendor apps that ride in with drivers (Razer, Logitech) | They arrive with drivers from Windows Update, and excluding drivers is not done (above). |
| Outlook data and caches (`RoamCache`, OST files) | `RoamCache` holds autocomplete and signatures, which are user data; OST rebuilds take hours. |
| Turning off the Application Compatibility Engine or Program Compatibility Assistant | Microsoft warns that older applications may then fail [VERIFIED: https://learn.microsoft.com/en-us/windows/client-management/mdm/policy-csp-admx-appcompat]. |
| Detecting Copilot+ PCs | No documented way exists; Fettle notes it on the two affected items instead of guessing from device names (section 10). |
| RAM optimizers and "free memory" buttons | They push other programs' pages out of memory so a counter looks better; at best they do nothing and at worst they slow the PC down [VERIFIED: https://www.tweakhound.com/BadTweaks_pdfback/The%20Memory-Optimization%20Hoax%20_%20IT%20Pro.pdf, Mark Russinovich's 2003 analysis]. |
| Removing or shrinking the page file | Windows sizes it from crash dump settings and peak commit, which differ per system; a crash dump needs a page file or a dedicated dump file [VERIFIED: https://support.microsoft.com/en-us/help/2860880]. The page file item only lets Windows manage the size again. |
| Turning off prefetch, application prelaunch or memory compression (`Disable-MMAgent`) | Prefetching exists to make applications start faster [VERIFIED: https://learn.microsoft.com/en-us/powershell/module/mmagent/enable-mmagent]. Clearing the Prefetch folder is offered only as a privacy item, marked as slower until it rebuilds. |
| TCP auto-tuning off and other TCP "gaming" settings | Receive window auto-tuning is what lets one connection use a fast link fully, and Microsoft's own fix for slow transfers is to set it to normal [VERIFIED: https://learn.microsoft.com/en-us/troubleshoot/windows-server/networking/tcpip-performance-known-issues]. |
| Timer switches in the boot configuration (`useplatformclock`, `useplatformtick`, `disabledynamictick`, `tscsyncpolicy`) | Microsoft documents each of them as for debugging only [VERIFIED: https://learn.microsoft.com/en-us/windows-hardware/drivers/devtest/bcdedit--set]. |
| Custom `Win32PrioritySeparation` values | The Performance Options dialog sets one of two documented values, for programs or for background services [VERIFIED: https://learn.microsoft.com/en-us/archive/blogs/embedded/master-your-quantum]; other bit patterns are guesswork about the scheduler [INFERENCE]. |
| `NetworkThrottlingIndex`, `SystemResponsiveness` and other multimedia scheduler tweaks | Microsoft's MIDI team documents such "optimizations" leaving music apps with no MIDI input at all [VERIFIED: https://microsoft.github.io/MIDI/kb/mmcss-task-settings/]. |
| Turning memory integrity or the Virtual Machine Platform off for games | Microsoft documents both as a trade-off some gamers may choose, at a security cost [VERIFIED: https://support.microsoft.com/en-us/topic/a255f612-2949-4373-a566-ff6f3f474613]. That is a decision for the person, so `-Doctor` reports memory integrity and Fettle never turns a protection off. |
| Turning Microsoft Defender off for speed | A security control. The registry deny list refuses it from any catalog (section 3). |
| Closing handles inside other programs to delete files in use (as Unlocker-style tools and `handle -c` do) | The program goes on using the handle value; once Windows gives that value to another file or object, the program's writes and closes land there, and the corruption shows up far from its cause [VERIFIED: https://learn.microsoft.com/en-us/previous-versions/technet-magazine/dd547078(v=msdn.10)]. Sysinternals' own warning: "Closing handles can cause application or system instability" [VERIFIED: https://learn.microsoft.com/en-us/sysinternals/downloads/handle]. |
| Forcing programs closed for files in use (`RmForceShutdown`) | A program that does not respond within 30 seconds is terminated, unsaved work included [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/api/restartmanager/nf-restartmanager-rmshutdown]. A program that declines is reported instead (section 9.7). |
| Asking services or console programs to close | Restart Manager requests a service stop and then ends the service's process whether or not the stop succeeded [VERIFIED: https://www.crowdstrike.com/en-us/blog/windows-restart-manager-part-1/]; console programs get Ctrl+C, which stops whatever they were running [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/rstmgr/guidelines-for-applications]. Items that need a service stopped list it and restart it themselves. |
| Queuing deletes at the next restart in temp folders or anywhere other accounts can write | Windows deletes them by path, before most of the system runs and with full rights [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-movefileexw]; a junction planted before the restart would redirect the delete [INFERENCE]. |
| Hardening Windows, or scoring its security posture | Fettle cleans, resets and debloats; security settings belong to a security tool. 1.6.0 removed the 1.4 hardening items and the doctor's posture checks (4.16, 9.11). The registry deny list still refuses any catalog value that weakens security (section 3). |

## 7. Detection engineering notes
Several Fettle items are, mechanically, adversary techniques. A SOC should see them. Fettle makes them easy to explain, not invisible.

| Fettle item(s) | ATT&CK | Expected telemetry |
|---|---|---|
| `log.eventlogs`, `log.eventlogs.security` | T1070.001 | System 104 per cleared log; Security 1102 for the Security log; process creation for `wevtutil.exe cl` [VERIFIED: https://learn.microsoft.com/en-us/previous-versions/windows/it-pro/windows-10/security/threat-protection/auditing/event-1102] |
| `sto.restorepoints.old`, `sto.restorepoints.all` | T1490 | Shadow copies are deleted through `Win32_ShadowCopy` via CIM, not `vssadmin`. Command-line rules for `vssadmin delete shadows` will not fire; WMI-activity and VSS telemetry, and EDR behaviour rules, may [INFERENCE: from the deletion method Fettle uses] |
| `wipe.freespace` | T1485 | `cipher.exe /w:` process creation; SigmaHQ rule 4b046706-5789-4673-b111-66f25fe99534 |
| `log.prefetch`, `sys.thumbcache`, `rep.search`, WER and dump items | T1070.004 | File deletion events where Sysmon EID 23/26 or EDR file telemetry is configured [ASSUMPTION: depends on the sensor configuration] |
| `log.psreadline` | T1070.003 | File deletion of `ConsoleHost_history.txt` |
| `net.firewall` | T1562.004 | `netsh advfirewall reset` process creation; firewall policy change events |
| Explorer MRU, shellbag, UserAssist, applet MRU items | T1070 | Registry deletes (Sysmon EID 12) where configured |
| `log.rdp`, `exp.rdpcache` | T1070.007 (the cache files also T1070.004) | Registry deletes under `Terminal Server Client\Default` and `\Servers`, and deletion of `Default.rdp` and of `*\Terminal Server Client\Cache\*.bmc` and `*.bin`; the technique names all three locations [VERIFIED: https://attack.mitre.org/techniques/T1070/007/]. Splunk's ESCU rule for the creation of the cache files shows the path is already watched [VERIFIED: https://research.splunk.com/endpoint/5f8671b6-07a7-425d-b3da-c39a53f2a6ae/] |
| `exp.networkhistory` | T1070.007 | Key deletes under `NetworkList\Profiles` and `Signatures\Unmanaged` (Sysmon EID 12), preceded by `reg.exe export` of the same keys, Fettle's backup step [INFERENCE: network connection history is the technique's scope, though its page does not name NetworkList] |
| `browser.ie.history` | T1070 | File deletes in `WebCache` and `History`; registry deletes of `TypedURLs` |
| `log.iis` | T1070.004 | File deletes under `inetpub\logs\LogFiles`. Post-exploitation cleanup after a web shell looks the same, so check the Fettle lineage |
| `wipe.pagefile` | none | Registry value set (Sysmon EID 13) on `Memory Management\ClearPageFileAtShutdown`. It removes paged-out memory at shutdown, which matters for memory forensics |
| Scheduled task provider (`task.*`) | none | Task Scheduler Operational event 142, "User disabled Task Scheduler task" [VERIFIED: https://detection.fyi/sigmahq/sigma/windows/builtin/taskscheduler/win_taskscheduler_susp_schtasks_delete_or_disable/]. That SigmaHQ rule watches System Restore, Defender and BitLocker tasks. Fettle never disables anything under `\Microsoft\`, so if the rule fires during a Fettle run, Fettle did not cause it |

Fettle 1.4 adds these:

| Fettle item(s) | ATT&CK | Expected telemetry |
|---|---|---|
| Fettle itself, the first time a run, `-Restore` or `-SelfTest` needs SafeFs | overlaps T1027.004 | In Windows PowerShell 5.1, `Add-Type` starts `csc.exe` with a `.cmdline` file in `%TEMP%` [VERIFIED: https://blog.didierstevens.com/2019/10/15/powershell-add-type-csc-exe]. SigmaHQ's "Dynamic .NET Compilation Via Csc.EXE" (dcaa3f04-70c3-427a-80b4-b870d73c94c4, medium) matches that command line and has no filter for PowerShell parents [VERIFIED: https://github.com/SigmaHQ/sigma/blob/master/rules/windows/process_creation/proc_creation_win_csc_susp_dynamic_compilation.yml], and "Dynamic CSharp Compile Artefact" (e4a74e34-ecde-4aab-b2fb-9112dd01aed0) matches the `.cmdline` file. PowerShell 7 compiles in process and starts no `csc.exe` [INFERENCE: its `Add-Type` uses the Roslyn compiler in process]. |
| `sec.cmdline.audit.on` | none | `auditpol.exe /set /subcategory:{0CCE922B-69AE-11D9-BED3-505054503030} /success:enable`, then Security 4719, which Windows logs for every audit policy change whatever the audit settings [VERIFIED: https://learn.microsoft.com/windows/security/threat-protection/auditing/event-4719]; from then on 4688 events carry command lines |
| `sec.pua.on`, `sec.asr.*` | none | Value sets under `HKLM\SOFTWARE\Policies\Microsoft\Windows Defender` (Sysmon EID 13) and Defender Operational 5007, configuration changed [VERIFIED: https://learn.microsoft.com/defender-endpoint/troubleshoot-service-startup-problems] |
| `sec.psscriptblocklogging.on` | none | A value set under `HKLM\SOFTWARE\Policies\Microsoft\Windows\PowerShell\ScriptBlockLogging`; afterwards PowerShell Operational 4104 events for the code that runs [VERIFIED: https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_logging_windows] |
| Every elevated run | none | Key and value writes under `HKLM\SOFTWARE\Fettle\Runs` (Sysmon EID 12 and 13): the protected undo journal, pruned to the newest 100 runs |

Fettle 1.5 adds these, only when you choose the options:

| Fettle option | ATT&CK | Expected telemetry |
|---|---|---|
| `-CloseLockingApps` | none | Application events 10000 and 10001 from `Microsoft-Windows-RestartManager` for every Restart Manager session, the read-only lookups included [VERIFIED: https://technet.microsoft.com/en-us/library/dd393137(v=ws.10)]; `rstrtmgr.dll` loaded into `powershell.exe`; Fettle's event 1003 naming the programs it asked to close. Conti and other ransomware use the same calls to close the programs holding files before encrypting them [VERIFIED: https://www.crowdstrike.com/en-us/blog/windows-restart-manager-part-2/], so behaviour rules for Restart Manager abuse may fire |
| `-DeleteAtRestart` | none | A value write to `HKLM\SYSTEM\CurrentControlSet\Control\Session Manager\PendingFileRenameOperations` by `powershell.exe` (Sysmon EID 13 where configured) [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-movefileexw]; Fettle's event 1003 with the number of files |

Do not quiet the compile rules for `csc.exe` started by PowerShell in general; that is exactly what an intruder's `Add-Type` looks like. Tie an exception to the parent command line naming `Fettle.ps1` and to the file's SHA-256, which `report.json` records as `host.fettleSha256` [INFERENCE].

Every run writes Application log events from source `Fettle`:

- 1000 when a run starts, with the item list.
- 1001 when it finishes, with a summary and the run folder.
- 1002 (Warning) for each forensic or security-control item, naming the ATT&CK overlap.
- 1003 (Warning) when Fettle asks programs to close for files in use, naming them, or queues files for deletion at the next restart, with their number (1.5).

Treat these as context, not as a suppression key. Any administrator can write events under any source name, so an intruder could forge a "Fettle" event to cover a real T1490. A sound correlation:

- Raise the 1002 events alongside the technique alert.
- Require the Fettle process lineage, a `powershell.exe -File ...\Fettle.ps1` parent, to match.
- Keep the alert when they disagree.

Building that rule properly (corpus, positive and negative cases, platform schema) is a natural follow-up and is deliberately not shipped untested here.

## 8. Validation

What was run, in a Linux sandbox without PowerShell:

- **Catalog lint** (`dev/lint_catalog.py`, reading the catalog embedded in `Fettle.ps1`): 478 items in 14 categories; 64 known issues; reference corpus 894/894 pass; 0 error(s), 0 warning(s). It checks:
  - schema and enums;
  - that every file action passes the guardrails;
  - that pre-checked items are low risk and reversible, and the cleanup presets contain no removals;
  - that every source is https;
  - that every item names the oldest build it was checked for, at or above what each of its actions needs on that build (Windows 7 and 8.1 floors, section 9.4), with a display name for every build used, and that the build and edition names match the Python mirror;
  - that every category, and the nine Fettle adds at run time (Startup apps and the eight winapp2 categories), sits in exactly one of the window's sections (1.9.0);
  - the house style (no em or en dashes);
  - the app history items: off by default, privacy items, `closePolicy` skip, each in a group named after its app, and fixtures whose entries match what the item's actions remove and keep (1.7.0);
  - the in-place edits: exactly the fields each type reads, one file under `%APPDATA%` or `%LOCALAPPDATA%` with no wildcard, `.` or `..`, an item that never runs while its app does, XML paths inside the select grammar and starting at the root, a `keepNote` with every `keepIf`, and fixtures for every item, the INI and JSON ones replayed through the Python mirrors (1.8.0);
  - the known-issues table: unique ids, titles and fixes within length and in the house style, an https source for every issue that is not Fettle's own check, a match rule for every launch, startup and run issue, small codes scoped to their tool, text patterns that compile, and known count names.
  80 items are marked default. The 19 cleanup ones form the Safe preset, which the GUI pre-selects; the rest feed the Debloat preset. 38 items map to ATT&CK.
- **Shared corpus** (embedded in `Fettle.ps1` next to the catalog): path guardrail, normalization, registry and broken-shortcut cases pass against the Python reference. Quoting cases are generated from Python's `subprocess.list2cmdline` (MSVCRT rules), so neither implementation grades itself. `Fettle.ps1 -SelfTest` replays the same cases against the engine.
- **Fix-hint and redaction corpus** (same block): 77 cases pin which known issue a message, code or count matches, including codes written as negative numbers, small codes without their tool, codes inside longer numbers and the table's order; 35 cases over 6 sets of PC facts pin the redaction, including paths at a boundary, 8.3 names, account names with and without their domain, generic account names, SIDs, JSON escapes and non-ASCII names. The table's patterns use only syntax that Python's `re` and .NET's `Regex` read alike [INFERENCE: lookaheads, character classes, alternation and counted repeats], and the lint rejects Python-only named groups (`(?P`).
- **Relevance corpus** (same block, 97 cases in 7 sections): build and edition gating over 16 Windows contexts, which actions can be probed, how probe results combine, hide reasons, the summary line, the value comparison shared by the writer and the probe, and 17 folder trees for the files probe. The Python reference builds each tree in a temporary folder and probes it with Windows name semantics (case-insensitive, `*` and `?` only, brackets literal); the PowerShell suite builds the same trees on Windows. 35 catalog items also carry the exact list of contexts they must apply to.
- **Mutation tests** (`dev/mutation_lint.py`): 45/45 catalog mutants (one broken rule each, from a missing elevation flag to an `os.max` below Windows 7 SP1, a `PATH` write, a browser policy that does not mention Secure DNS, a missing `os.min`, and DISM component cleanup, defrag `/O`, Store app folders or a catalog app item offered below the build they need) fail the lint with the expected message. 104/104 planted relevance bugs (a stopped process counted as work, unknown treated as absent, an exact edition match, an inclusive `os.max`, case-insensitive values, `?` matching zero characters, folders counted by a non-recursive pattern, Windows 8.1 read as 6.2 by winapp2's DetectOS, a fixed 10.0, Store apps on Windows 7 reported as a host problem, and others) are each caught by a named corpus case, which `-SelfTest` replays against the engine. 69/69 planted bugs in copies of `Fettle.ps1` (59 up to 1.5.2, 10 for 1.5.3's rules P1 and P2, section 9.10) (a help line Get-Help would reject, an undocumented parameter, a top-level call above its function, a function after the entry point, a `$PSScriptRoot` lookup, non-ASCII or broken embedded JSON, an unbalanced brace, `??`, an undefined function, a swallowed `-or`, a renamed XAML element, `Get-ScheduledTask` or `Clear-DnsClientCache` called outside its wrapper, a build-9200 host let through, a stale item count in the help, an `-in` that Windows PowerShell 2.0 cannot parse) are each reported by the static check. For 1.3, the logic mutants also plant bugs in the redaction (rules applied shortest first, JSON treated as plain text, case-sensitive matching, a SID that loses its RID, email after the literal names, account names missed without their domain or replaced when generic, no word or path boundaries) and in the fix matcher (tool scope or counts ignored, hex without a boundary, any long number read as a code, the last match winning, negative codes not normalized), and the static mutants include a bug report write that bypasses the redaction, an unknown issue id, a doctor issue nobody reports and a mode missing from the mode check.
- **Known-issues table mutation tests:** 9/9 planted errors in a copy of the table (a small code without its tool, a duplicate id, a pattern that does not compile, a verified issue without a source, a run issue with no match rule, an en dash, a fix-hint case expecting the wrong issue) each fail the lint.
- **PowerShell static check** (`dev/ps_static_check.py`): Fettle.ps1: 13026 lines, 338 functions, 24 catalog handlers, 18 action types, 31 XAML names, 31 documented parameters, 29 version-specific cmdlet calls in wrappers, embedded data catalog, corpus, issues; 0 error(s). It covers:
  - bracket balance outside strings and comments;
  - syntax or parameters that break Windows PowerShell 5.1;
  - calls to undefined functions and `$script:` variables that are never assigned;
  - automatic variables used as parameters, assignment targets or `foreach` variables;
  - `Test-X ... -or` argument swallowing;
  - catalog handlers and action types against the dispatcher, and XAML names against the code;
  - for the single file: help keywords Get-Help accepts and a `.PARAMETER` entry for every parameter, embedded JSON that parses and stays ASCII, every function defined above the top-level code that calls it, and no `$PSScriptRoot` lookups;
  - for Windows 7 and 8.1: cmdlets that only exist on newer Windows called only from their probing wrappers, the host floor above the engine, no syntax Windows PowerShell 2.0 cannot parse (`-in`, `-notin`, `class` and similar), and an item count in the help that matches the catalog;
  - for 1.3: no file write in the bug report code except through the redaction, self-test output only through its log, every issue id the code names present in the table, every doctor and fallback issue named somewhere in the code, and every mode in both the mode check and its error message.
- **Mutation test of the static checker:** five planted bugs in the first round (unbalanced brace, `??`, an undefined function, `-or` swallowed by a command, an unassigned `$script:` variable) and four in the new handler code (dropped brace, unterminated string, `-or` swallowed, misspelled function): 9 of 9 caught. Reverting the preset fix made the lint fail with 61 errors.
- **Mutation test of the new lint rules:** a system value without its opt-in flag, an opt-in for a value outside the allowlist, an opt-in where none is needed, an app reset without `dataloss`, an app reset with a wildcard, `subkeys` mode at a protected key, and `values` mode under `HKLM\SYSTEM`: 7 of 7 rejected.
- **C# P/Invoke compile** (credential cleanup): compiled with Roslyn under `-langversion:5 -warnaserror+`, the closest local match to Windows PowerShell 5.1's `Add-Type`. Two controls failed as expected, CS0649 and CS8026, so the harness rejects both warnings and newer syntax.
- **1.4 corpus** (same block): 17 final-path, 20 permission, 59 undo-journal entry, 16 `.reg` backup, 46 registry deny list and 10 backup path cases pass against the Python reference, and `-SelfTest` replays them against the engine (the final-path cases through the compiled SafeFs). They cover prefix siblings, roots with and without a trailing backslash or the `\\?\` prefix, UNC, volume GUID and stream paths; inherit-only, deny, CREATOR OWNER and OWNER RIGHTS entries, generic rights and an untrusted owner; every journal type with missing, malformed, case-changed and escaping fields, with and without a required hash; delete headers, `..` and prefix siblings in `.reg` files; WOW6432Node, `HKU` and `HKCR` spellings, deletes against write-only rules, string, multi-string and boolean values in the deny list; and backups from another run or a sibling run with the same timestamp.
- **SafeFs** (the C# delete-by-handle helper, section 9.6): compiled with Roslyn under `-langversion:5 -warnaserror+` like the credential helper, and its path check run against the same final-path cases in a small harness. Its Win32 calls (opening by handle, `GetFinalPathNameByHandle`, deleting and creating through handles, creating a folder with a security descriptor, holding it open) only run on Windows, in `-SelfTest` part 7.
- **1.4 lint rules:** every command a catalog item runs is on the engine's allowlist and every allowlist entry is used by some item; no catalog value is on the registry deny list; the deny list, the system value allowlist, the registry roots no item may touch and the value kinds a journal may restore are the same in the engine and the Python mirror.
- **1.4 static rules:** the file engine deletes through SafeFs and skips other accounts' folders without it (F1); the undo checks every entry, every hash, the protected journal, `.reg` headers and backup paths, never copies with `Copy-Item`, and no `file`, `regimport` or `copyback` journal entry lacks its hash or file list (F2); commands are checked before the tool is resolved and registry writes against the deny list (F4); elevated run and bug report folders come from `New-FettleProtectedDir`, crash and self-test logs go through the handle-checked writer, and the SafeFs hold opens with listing access and without following links (F6); the journal is saved after items (R1); only SafeFs, the credential helper, the app hive helper (1.8.0) and the self-test compile C#; and no `@()` wraps a function that returns its array with a leading comma (R3).
- **1.4 mutants:** among the counts above, three catalog mutants (a `Run` key write, a widened command line, an allowlist entry no item uses), 34 logic mutants on the new reference functions (a root prefix without a separator, a root counted as inside itself, case-sensitive or stream-accepting paths; inherit-only and deny entries counted, OWNER RIGHTS ignored, a trusted owner assumed, CREATOR OWNER counted, generic rights dropped; hashes never required or never checked, journal types matched without case, `..` allowed in a manifest, a default Windows folder assumed, system values let through, any file restorable, loose service names, booleans read as numbers; delete headers skipped, prefix matches and any-case headers in `.reg` files, an empty export accepted; WOW6432Node, `HKU` and `HKCR` spellings missed, deletes blocked by write rules or let through by weaken rules, string zeros and value-name case missed, subkeys ignored; backups taken from any folder, the run folder itself, or a sibling run) and 13 static mutants (each 1.4 rule above undone) are each caught by the check that names them.
- **1.5 corpus** (same block): 22 holder verdict, 12 holder name, 6 holder list, 18 restart-delete gate and 14 result line cases, and 10 fix-hint cases for the files-in-use outcomes, pass against the Python reference, and `-SelfTest` replays them against the engine. They cover every Restart Manager type, the order of the checks when several apply, another or an unknown session, Fettle's own process and its parent, an unverified start time, an image on the never-close list written in another case, and a longer name that only contains one; names with line breaks, control characters, Unicode line separators, tabs and lengths past the cap; a parent folder others can add to against a folder further up that they can only add to, an ancestor they can delete, a drive root that lets them delete children, an untrusted owner, a component that cannot be read, the users folder, `..`, UNC and relative paths and case-insensitive lookups; and results written before 1.5.
- **1.5 C#:** the Restart Manager helpers (`Fettle.Locks`) and `SafeFs.QueueDeleteAtRestart` compile with SafeFs under `-langversion:5 -warnaserror+`; in the harness the marshalled structures measure 12, 668 and 568 bytes, the sizes of `RM_UNIQUE_PROCESS`, `RM_PROCESS_INFO` and 64-bit `PROCESSENTRY32W` in the Windows headers, and the argument checks that return before any Win32 call refuse null, UNC and relative paths and mismatched process lists. `-SelfTest` part 7 checks the same sizes on Windows.
- **1.5 lint rules:** the image names Fettle never asks to close are the same in the engine and the Python mirror, lower case, and include Explorer, the session processes, PowerShell, the terminals and Defender.
- **1.5 static rules:** `RmShutdown` is called once, with flags 0, and the C# never forces a program closed or closes a handle in another process (L1); Restart Manager registers files only to ask who holds them and processes only to close them, never a service (L1); only the function that applies the verdicts starts a shutdown, only after the window was asked, only for the holders cleared, and only when it could list Fettle's own processes, and the verdict clears only types 1 and 2 (L1); a delete is queued at restart only after SafeFs checks the final path and refuses links, only from an elevated run, and only for files the permission walk clears (L2); programs are reopened only from an unelevated run and in a `finally` block (L3); and nothing is done about files in use during `-Analyze` (L4).
- **1.5 mutants:** among the counts above, 26 logic mutants on the new reference functions (console, unknown or service holders cleared, any session, Fettle's own processes, unverified start times, case-sensitive or substring never-close names, the checks reordered; control characters kept, names not capped or cut before a space, the service label used for programs; the list off by one or not clamped; the parent checked with the ancestor mask, ancestors or the root with the write mask, the users folder ignored, unreadable folders taken as safe, case-sensitive lookups, paths not normalized; queued files dropped from the result line, every holder listed, empty names kept), 16 static mutants (each 1.5 rule above undone), two issues-table mutants (the general files-in-use issue moved ahead of the specific outcomes, the restart refusal no longer matched) and 2/2 engine-list mutants (Explorer dropped from the never-close list, a mixed-case entry) are each caught by the check that names them.
- **Whole-program audit** (`dev/ps_audit.py`, 1.5.1): 303 functions (4 advanced), 240 literal -f strings, 68 regex literals (and 96 patterns in the embedded data); 0 functions never called by name; 51 possible output leaks listed for review, each read and found to be captured or the function's intended output. Every call to a function in the file binds (named parameters exist, no switch takes a value, positional arguments fit, nothing lands in `$args`), no literal `-f` string asks for an argument it lacks, there is no `return` or `break` inside `ForEach-Object`, no computed path reaches `-Path`, and no `"$name:"` hides in a string. The regex literals, with those in the embedded data, compile with .NET (`dev/dotnet/RegexCheck.cs`): 164 regex literals compiled, 0 failed.
- **1.5.1 corpus** (same block): 18 command-line split cases and 24 unmatched-selector cases over 8 fixture items pass against the Python reference, `-SelfTest` replays them against the engine, and `dev/dotnet/SelCheck.cs` replays the split cases with .NET's `Regex.Split` and `String.Trim`. They cover comma-joined values from `-File`, both category names that contain ', ', spaces and tabs around commas, empty parts, case-insensitive and wildcard matches, start-up item patterns that match nothing, a leading wildcard, a bare prefix, the order of the three parameters and repeated patterns.
- **1.5.1 lint and static rules:** no category name has a comma without a space after it, and `DISM /Set-ReservedStorageState` needs build 19041 (lint); the entry point splits the three selectors through `Split-FettleCliList`, `-Category` only on a comma with no space after it (S1); `-Analyze` and `-Run` stop before anything runs on an unmatched `-Exclude`; every unmatched pattern is reported, and only one aimed at start-up items, outside `-Category`, warns instead of blocking (S2).
- **1.5.1 mutants:** among the counts above, two catalog mutants (reserved storage on 1903, a category name with a bare comma), eight logic mutants (categories split on every comma, empty parts kept, `-Exclude` only warning, a leading wildcard or a bare prefix taken for a start-up pattern, start-up patterns dropped without a word or made blocking, case-sensitive matching) and seven static mutants (each S1 and S2 rule undone, start-up patterns dropped or made blocking) are each caught by the check that names them.
- **1.5.2 comment pass** (section 9.9): the 1.5.1 and 1.5.2 token streams, with comments removed, are identical (79,472 tokens, the version literal aside); the embedded C# is identical with comments stripped and compiles, SafeFs passes its harness, the XAML tree and the JSON blocks are unchanged, and every dev kit Python file has the same syntax tree once docstrings are removed.
- **1.5.3 static rules** (section 9.10): no `New-Object` for a `List[object]` in any spelling, no `New-Object` of a type in a variable or splatted, no `[psobject]` cast or parameter, no `Write-Output -NoEnumerate` in any abbreviation and no list piped as one object (`,$list | ...`), all read in code only (P1); no catalog handler starts a program before it checks `$Analyze` (P2). On the 1.5.2 file P1 reports all 58 list creations and P2 the WMI repository handler.
- **1.5.3 mutants:** among the counts above, ten static mutants: nine for P1 (the catalog list from `New-Object`, `-TypeName` with a quoted `List[System.Object]`, `-TypeName:`, the ``List`1`` type name, a splatted type, `-NoEnumerate`, `-NoEnum`, the catalog list taken as a `[psobject]` parameter and piped as one object) and one for P2 (the WMI verify moved back above the analyze check). Each gives exactly one error, at the planted line.
- **1.6.0** (section 9.11): with the hardening items, preset and doctor posture checks gone, the lint reads the undo's list of system values from the engine instead of assuming the allowlist plus `PagingFiles`; a planted copy without the WDigest entry fails it. The help-count mutant now plants 430 items in 13 categories. The self-test checks that no item may write WDigest while an undo may still put it back. Mutation results are unchanged: 31/31, 103/104, 69/69, 9/9 and 2/2 (W5).
- **1.7.0** (section 9.12): 75 app history fixture entries (corpus `appHistoryCases`) pass against the catalog in the lint and against the engine in `-SelfTest`, which builds them under a throwaway key and a stand-in profile. Six new catalog mutants (an app history item without `closePolicy`, a `closePolicy` other than skip, an item turned on by default, 7-Zip's favorites added to the list, a history file left out, an item moved back to a shared group) each fail the lint. The help-count mutant now plants 441 items in 13 categories. Mutation results: 37/37, 103/104, 69/69, 9/9 and 2/2 (W5). `-SelfTest` also checks which winapp2 rules can reach app data, on 12 rules written as winapp2 writes them.
- **1.8.0** (section 9.13): 12 text codec, 21 INI, 17 JSON and 23 XML path cases, 13 journal cases for `appfile` entries, 3 fix-hint cases and 12 in-place fixture cases with 13 files (corpus `appFileCases`) pass against the Python reference and the engine. Eight new catalog mutants (an in-place edit whose app may be closed, a wildcard or a path outside the profile, an XML path outside the grammar, a `keepIf` without its note, a removed section where only a key should go, a JSON key left out, the wrong hive value) and nine new logic mutants (an encoding guessed instead of refused, NUL characters kept, `refuseKeys` or duplicate sections ignored, non-string JSON values accepted, a trailing comma accepted, `//` accepted, any item's files restorable, item ids not checked) each fail the check that names them. The static check also requires that the app hive helper imports only `RegLoadAppKeyW` with `REG_PROCESS_APPKEY`, that `appfile` journal entries carry a SHA-256, and that an in-place edit holds the file alone, checks its final path and backs it up before it writes (F7); five static mutants (another import, no `REG_PROCESS_APPKEY`, an `appfile` entry without its hash, the file shared while it is written, the write moved above the backup) each fail it. Mutation results: 45/45, 112/113, 74/74, 9/9 and 2/2 (W5).
- **1.8.1** (section 9.14): static rule P3, no assignment to a script parameter through `$script:`, reports line 10053 of the 1.8.0 file and nothing in 1.8.1; one new static mutant puts the old assignment back and is caught. Mutation results: 45/45, 112/113, 75/75, 9/9, 2/2 (W5).
- **1.8.2** (section 9.15): static rule P4, a checkbox handles `Checked` and `Unchecked` and not `Click`, reports the three `Click` handlers of the 1.8.1 file and nothing in 1.8.2; two new static mutants put a `Click` handler back and are caught. Five new `-SelfTest` checks toggle tree checkboxes through UI Automation; with the 1.8.1 handlers all five fail. Mutation results: 45/45, 112/113, 77/77, 9/9, 2/2 (W5).
- **1.8.3** (section 9.16): app history fixtures for Audacity 4 (three file entries and an `Audacity4.ini` in-place edit), WinRAR's `LastFolder`, the MPC-HC and MPC-BE playlists and IrfanView's `OpenDir`, and a fix-hint case for `app-file-history-elsewhere`. Mutation results: 45/45, 112/113, 77/77, 9/9, 2/2 (W5).
- **1.9.0** (section 9.17): the lint's section rules, broken by three new catalog mutants (a category in no section, one in two, an unknown name), and eight new `-SelfTest` checks of the section plan, a section's box and Select all. Then the themes: `dev/theme_check.py` (rules T1 to T6, 42 contrast pairs in nine themes), the three windows parsed as composed with the names each looks up, and the logo checked against `dev/logo.py`; ten new static mutants (grey text too light, a key the table lacks, a colour nobody uses, a row one value short, a colour or a named colour of its own in the window code, Contrast offered by `-Theme`, the logo edited by hand, a Settings control renamed, a window without its title bar frame) each fail it, and an eleventh puts `#Requires` straight above the help block again. `-SelfTest` gains 23 checks: the theme table, how the theme is resolved, `settings.json`, the About text, each window's names, the brushes and title bar of a dark, light and Contrast theme, the Settings dialog's OK, and `Get-Help` on the file. Mutation results: 48/48, 112/113, 88/88, 9/9, 2/2 (W5).
- **winapp2 import profile:** the table in section 2, from the 4,068-entry upstream file.

What was **not** run, up to 1.5.2: any PowerShell. Section 9.10 records the first runs on Windows, for 1.5.3. PowerShell 7.7.0 was downloaded from the official GitHub release, and its SHA-256 matched the release's `hashes.sha256`. Executing it in this sandbox was blocked by the environment's safety policy in the first review and again in the second, and the later reviews, 1.4's included, respected that block rather than work around it. In 1.5.1, installing a PowerShell grammar to parse the file here was blocked by the same policy, and was not retried either. So the engine, GUI, handlers and tests have only been statically checked, and the relevance logic has been checked through its Python mirror and the shared corpus. The test suite is built into the file: `.\Fettle.ps1 -SelfTest` runs it in the current host without relaunching. Parts 1 to 6 need no Windows (including every pure relevance case) and also run under `pwsh` on macOS or Linux; part 7 exercises the file engine, registry deletes and their undo, the relevance probes against real folders, registry keys and the task scheduler, the GUI XAML, WScript.Shell shortcuts, the providers, `-Doctor` and a bug report built from a fake run folder on Windows. For 1.4 it also swaps a junction in under SafeFs, replays a journal and then one whose backup was changed, checks permissions on System32 and a temp folder, and holds a protected folder while trying to rename it and the folder above it. Before using `-Run` on a machine you care about, follow the order in section 11.1: `-Doctor`, then `-SelfTest` (on a Windows 10 and a Windows 11 machine, under Windows PowerShell 5.1 and PowerShell 7, and on Windows 8.1 and Windows 7 SP1 with WMF 5.1 if you will use it there), then `-Analyze`, then one category at a time in a VM.

The test suite replays the same guardrail, relevance, fix-hint and redaction corpus that the Python reference passes, so a disagreement there is a real engine bug, and `-BugReport` packages it (section 11.4).

## 9. Gap reviews, November and December 2026

### 9.1 First review

The catalog was compared against BleachBit's cleaners, the winapp2 rules, CCleaner's options, Win11Debloat, Microsoft's VDI optimization tool, Microsoft's policy CSPs and connection-management guide, and Storage Sense and Disk Cleanup. Every Disk Cleanup and Storage Sense category was already covered.

The review added 56 items (372 to 428 by the 1.1 release), extended 3 (`sys.thumbcache`, `ads.suggestions`, `ads.ceiptasks`) and fixed the elevation flag on 2 (`ads.bingsearch`, `ads.copilot.legacy`).

| Category | Added | Items |
|---|---|---|
| Logs, dumps & diagnostics | 1 | `log.iis` |
| Privacy: Explorer & shell | 4 | `exp.rdpcache`, `exp.networkhistory`, `exp.applets`, `exp.shortcuts.broken` |
| Browsers | 10 | `browser.ie.history`, `browser.ie.cookies`, `browser.ie.caches`, `browser.ie.forms`, `browser.edge.crash`, `browser.chrome.crash`, `browser.brave.crash`, `browser.vivaldi.crash`, `browser.opera.crash`, `browser.operagx.crash` |
| Applications | 1 | `app.office.recent` |
| Network | 1 | `net.kerberos` |
| Repair & reset | 4 | `rep.diskscan`, `rep.appreset.windowsstore`, `rep.appreset.sechealthui`, `rep.appreset.windows.photos` |
| Wipe | 1 | `wipe.pagefile` |
| Debloat: Ads, AI & telemetry | 34 | `ads.clicktodo`, `ads.paintai`, `ads.notepadai`, `ads.settingsagent`, `ads.edge.ai`, `ads.edge.ads`, `ads.edge.background`, `ads.edge.telemetry`, `ads.chrome.ai`, `ads.oemautoapps`, `ads.deliveryopt`, `ads.privacy.speech`, `ads.privacy.inking`, `ads.privacy.langlist`, `ads.privacy.applaunch`, `ads.searchhighlights`, `ads.startsites`, `ads.startrecommended`, `ads.newsinterests`, `ads.ceip`, `ads.cloudclipboard`, `ads.settingsync`, `ads.backgroundapps`, `ads.office.diagdata`, `ads.office.connected`, `ads.pwshtelemetry`, `ads.dotnettelemetry`, `ads.vsceip`, `ads.edge.shortcut`, `ads.edge.securedns`, `ads.chrome.securedns`, `ads.brave.features`, `ads.brave.statsping`, `ads.brave.securedns` |

Evidence for the added items: 33 verified, 8 inference, 15 community.

What changed in the tool:

- **Engine.** A `subkeys` registry mode (delete every child key, keep the key, export first). An app reset action (`appxreset`). One allowlisted system value (`ClearPageFileAtShutdown`). Per-user marking from the catalog's `per-user` flag.
- **Handlers and providers.** `DiskScan`, `BrokenShortcuts`, Chromium crash reports, and scheduled tasks outside `\Microsoft\` under Startup apps.
- **Lint.** Catalog registry paths are now replayed through the registry guard. HKCU policy writes must ask for elevation. App resets must be `reset` items flagged `dataloss`. The system value allowlist is mirrored.
- **Static checker.** It now flags automatic variables used as `foreach` variables. That rule caught a `$PID` loop variable in the new tests, which would have stopped the suite at run time.
- **Existing bugs fixed.** The new lint rule found that `ads.bingsearch` and `ads.copilot.legacy` wrote `HKCU\Software\Policies` without asking for elevation.
- **Attribution fixed before shipping.** The RDP cache and network history items were first credited to BleachBit, but neither BleachBit nor winapp2 has them; they now cite the DFIR literature. The broken shortcut and IIS items now cite CCleaner and Microsoft.

Gap items deliberately not added are in section 6.

### 9.2 Second review and relevance

The second review compared the catalog item by item with privacy.sexy's Windows collection and WinUtil's tweak list (local copies of both), and with the cleanup areas reviewers describe for Microsoft PC Manager: Windows Update leftovers, the Recycle Bin, web and app caches, logs, the DirectX shader cache, error reports, thumbnails and PowerToys files [INFERENCE: from secondary reviews such as https://www.ghacks.net/?p=205071; Microsoft publishes no list]. All are covered, PowerToys through the winapp2 import. O&O ShutUp10++ and Sophia Script were not compared item by item this round. Each candidate needed a primary source to be added; the rest are in section 6.

The second review added 16 items (412 to 428 by the 1.1 release), corrected the build or edition gate on 3 (`ads.widgets`, `ads.copilot.legacy`, `ads.searchhighlights`) and gave 8 existing items explicit detection (`net.wlan`, `rep.store`, `rep.search`, `rep.localgpo`, `sto.hibernate.off`, `sto.hibernate.reduced`, `ads.paintai`, `ads.notepadai`).

| Group | Added |
|---|---|
| AI & widgets | `ads.newsinterests` |
| Brave | `ads.brave.features`, `ads.brave.statsping`, `ads.brave.securedns` |
| Developer tools | `ads.pwshtelemetry`, `ads.dotnettelemetry`, `ads.vsceip` |
| Google Chrome | `ads.chrome.securedns` |
| Microsoft 365 Apps | `ads.office.diagdata`, `ads.office.connected` |
| Microsoft Edge | `ads.edge.shortcut`, `ads.edge.securedns` |
| Privacy | `ads.cloudclipboard`, `ads.settingsync`, `ads.backgroundapps` |
| Telemetry | `ads.ceip` |

Evidence for the added items: 10 verified, 6 inference, 0 community.

What changed in the tool:

- **Relevance engine.** Reason codes for every hidden item; probes that hide an item only when a run would change nothing; managed-device detection; and a value comparison shared with the writer, now case-sensitive. The old `-eq` treated `Automatic` as `automatic`, which would have reported a wrong browser policy as already done.
- **GUI.** A relevance bar under the toolbar that counts what applies and why the rest is hidden, "Re-check this PC", reasons in the status column and details, a managed-PC banner and per-item warning, and three fixes from the first render: a light selection colour so badges stay readable, labels that wrap with their controls, and "1 file" instead of "1 files" (Delivery Optimization now reports a size only).
- **CLI.** `-List` shows what applies, with a summary line; `-All` adds the hidden items with reasons. `-ExportCatalog` adds `osMax`.
- **Engine guard.** The `HKCU\Environment` allowlist (section 3).
- **Tests.** The relevance corpus, a catalog matrix, and mutation tests for the lint and for the relevance logic (section 8).

### 9.3 Name and packaging

The tool was renamed from Scour to Fettle ("in fine fettle": in good working order), and everything it needs now lives in one file. `Fettle.ps1` holds, in order:

1. The help (`Get-Help .\Fettle.ps1 -Full`, with every parameter documented) and the parameters.
2. The host checks and the relaunch into Windows PowerShell 5.1.
3. The engine, handlers, winapp2 importer, window and self-test, all as functions.
4. The catalog and the test corpus as embedded JSON.
5. The entry point, last, because PowerShell defines functions in file order.

The JSON is kept ASCII, one item or test case per line, so the file stays readable and diffable; the file itself is UTF-8 with a byte order mark, which Windows PowerShell 5.1 needs to read anything beyond ASCII correctly [INFERENCE: 5.1 reads BOM-less scripts in the system ANSI code page]. `-CatalogPath` still accepts an external catalog.

Two consequences. One file is simpler to `Unblock-File`, to hash and to Authenticode-sign, so a deployment can enforce a signing policy for it. And the whole tool now reaches AMSI as one buffer, in which shadow-copy deletion, event-log clearing and a firewall reset all appear together, so behaviour-based detection may weigh it differently than the separate files [SPECULATION]. Signing it and running it from a known path is the clean answer, not obfuscation.

The development checks (lint, mutation tests, static check, whole-program audit, Python reference, winapp2 profiler) stay outside the shipped file, in the dev kit, and read the embedded JSON directly; `dev/embed.py` extracts a block and puts it back. The generators that first wrote the catalog and the known-issues table are not part of the kit, so the JSON is now edited through `embed.py` and checked with `dev/lint_catalog.py`.

### 9.4 Windows 7 SP1 and 8.1 (Fettle 1.2)

**Requirements.** Windows Management Framework 5.1 installs on Windows 8.1 and Windows 7 SP1 (and on Server 2012 R2, 2012 and 2008 R2 SP1), all marked out of support; Windows 8 shipped WMF 3.0 and has no WMF 5.1 package [VERIFIED: https://learn.microsoft.com/en-us/powershell/scripting/windows-powershell/wmf/setup/install-configure]. On Windows 7 the package needs the .NET Framework 4.5.2 or later [VERIFIED: https://support.microsoft.com/en-us/topic/update-for-windows-management-framework-5-1-for-windows-7-and-windows-server-2008-r2-918077a1-ebc1-289f-bc04-8cc4546eafd0], and WMF 3.0 must not be installed [VERIFIED: https://learn.microsoft.com/en-us/previous-versions/powershell/scripting/windows-powershell/wmf/whats-new/release-notes]. `#Requires -Version 5.1` stops older PowerShell with its own message. The file avoids syntax that Windows PowerShell 2.0, Windows 7's in-box version, cannot parse (the static check enforces it), so that message is what such a user should see [ASSUMPTION: 2.0 evaluates `#Requires` once the whole file parses; not tested here]. Fettle refuses builds below 7601 and build 9200, which Windows 8 and Server 2012 share; the free Windows 8.1 update is the way forward there. Fettle does not lower its floor to PowerShell 2.0 or 3.0: that would mean rewriting most of the engine for hosts that get no security fixes.

**Notice.** On Windows 7 and 8.1 the window, `-List`, `-Analyze`, `-Run` and the run log say that the OS has had no security updates since January 10, 2023. Cleaning does not change that exposure [INFERENCE: nothing Fettle removes or resets patches the OS].

**How items reach older Windows.** Every catalog item now names the oldest build it was checked for, and the lint rejects an item without one. Items start at Windows 10 (build 10240) and reach Windows 8.1 or 7 only once their mechanism was checked for that version, so a new item can never appear on Windows 7 by default. The lint also knows what each mechanism needs (for example DISM `/StartComponentCleanup` from 8.1, defrag `/O` from 8, Store app folders from 8, `pnputil /delete-driver` from Windows 10 1607) and rejects an item gated below that. The groups and their basis:

| From | Evidence | Basis | Items |
|---|---|---|---|
| Windows 7 SP1 (build 7601) | inference | Files and folders in the same place since Windows Vista or 7. Where a folder does not exist, the item shows nothing to clean. | 28: `sys.temp.user`, `sys.temp.allusers`, `sys.temp.windows`, `sys.thumbcache`, `sys.d3dscache`, `sys.gpu.nvidia`, `sys.gpu.amd`, `sys.gpu.intel` and 20 more |
| Windows 7 SP1 (build 7601) | inference | Per-user registry lists that Explorer, Internet Explorer and Remote Desktop keep in the same keys on Windows 7. A missing key shows nothing to clean. | 15: `log.rdp`, `exp.runmru`, `exp.typedpaths`, `exp.search`, `exp.dialogmru`, `exp.othermru`, `exp.userassist`, `exp.shellbags` and 7 more |
| Windows 7 SP1 (build 7601) | inference | Browser profile folders: Chromium browsers and Firefox use the same layout on every Windows version they ran on, and detection hides a browser that is not installed. | 48: `browser.edge.cache`, `browser.edge.cookies`, `browser.edge.sitedata`, `browser.edge.history`, `browser.edge.sessions`, `browser.edge.passwords`, `browser.chrome.cache`, `browser.chrome.cookies` and 40 more |
| Windows 7 SP1 (build 7601) | verified | Disk Cleanup handlers run through cleanmgr /sageset and /sagerun, which Microsoft documents for Windows 7 SP1. Detection hides a handler this Windows does not have. | 21: `sys.cleanmgr.activesetup`, `sys.cleanmgr.branchcache`, `sys.cleanmgr.feedbackhub`, `sys.cleanmgr.retaildemo`, `sys.cleanmgr.defender`, `sys.cleanmgr.syncfiles`, `sys.cleanmgr.contentindexer`, `sys.cleanmgr.dpf` and 13 more |
| Windows 7 SP1 (build 7601) | inference | In-box tools and switches that Windows 7 has: netsh, nbtstat, ipconfig, klist (documented for Windows 7), sfc, lodctr, powercfg, winmgmt, cipher, gpupdate and certutil. | 17: `net.dns`, `net.arp`, `net.netbios`, `net.winsock`, `net.tcpip`, `net.winhttp`, `net.firewall`, `net.wlan` and 9 more |
| Windows 7 SP1 (build 7601) | inference | Engine handlers with nothing newer than Windows 7 underneath: Recycle Bin, event logs, Credential Manager, clipboard (history only from Windows 10 1809), hosts file, page file, shadow copies, broken shortcuts and the Windows Update component reset. | 13: `sys.recyclebin.user`, `sys.recyclebin.all`, `log.eventlogs`, `log.eventlogs.security`, `exp.credentials`, `exp.clipboard`, `net.hosts`, `rep.pagefile` and 5 more |
| Windows 7 SP1 (build 7601) | inference | Uninstallers listed in the uninstall registry run the same way on every Windows version, and detection hides what is not installed. OneDrive's per-user client also installed on Windows 7. | 16: `bloat.win32.dell.supportassist`, `bloat.win32.dell.misc`, `bloat.win32.hp.wolf`, `bloat.win32.hp.misc`, `bloat.win32.lenovo.vantage`, `bloat.win32.asus.driverhub`, `bloat.win32.asus.misc`, `bloat.win32.acer.misc` and 8 more |
| Windows 7 SP1 (build 7601) | verified | The Diagnostics Tracking Service (DiagTrack) came to Windows 7 SP1 and 8.1 with KB3068708. Detection hides it where that update is not installed. | 1: `ads.diagtrack` |
| Windows 7 SP1 (build 7601) | inference | CEIP and compatibility telemetry tasks under the same Task Scheduler paths on Windows 7 and 8.1, the Compatibility Appraiser only where its update is installed. Missing tasks are not counted. | 1: `ads.ceiptasks` |
| Windows 7 SP1 (build 7601) | inference | Opt-outs for apps that also ran on Windows 7: PowerShell 7.2 and earlier, the .NET SDK, Visual Studio and Microsoft 365 Apps. Detection hides what is not installed. | 5: `ads.pwshtelemetry`, `ads.dotnettelemetry`, `ads.vsceip`, `ads.office.diagdata`, `ads.office.connected` |
| Windows 7 SP1 (build 7601) | inference | Optional features Windows 7 also has. Windows 7 has no DISM PowerShell module, so Fettle disables them with dism.exe /Disable-Feature, which Microsoft documents for Windows 7; a name Windows 7 does not use is hidden by detection. | 6: `feat.opt.telnetclient`, `feat.opt.tftp`, `feat.opt.simpletcp`, `feat.opt.faxservicesclientpackage`, `feat.opt.printing-xpsservices-features`, `feat.opt.msrdc-infrastructure` |
| Windows 8 (build 9200) | verified | Windows 8 additions Microsoft documents: DISM RestoreHealth (Windows 7 used the System Update Readiness Tool), the online disk scan behind Repair-Volume, and manage-bde -w. | 3: `rep.dism`, `rep.diskscan`, `wipe.bitlocker` |
| Windows 8 (build 9200) | inference | Windows 8 additions from vendor and community sources: Store app data folders (Store apps arrived with Windows 8), the INetCache location, defrag /O, and optional features 8.1 has under the same names. A name 8.1 does not use is hidden by detection. | 6: `sys.temp.appx`, `sys.inetcache`, `sto.optimize`, `feat.opt.smb1protocol`, `feat.opt.microsoftwindowspowershellv2root`, `feat.opt.directplay` |
| Windows 8.1 (build 9600) | verified | Windows 8.1 servicing: Microsoft documents /StartComponentCleanup and /ResetBase for 8.1, and /AnalyzeComponentStore is not recognized on Windows 8 and earlier. | 3: `wu.componentcleanup`, `wu.resetbase`, `wu.analyze` |
| Windows 8.1 (build 9600) | inference | The Work Folders client arrived with Windows 8.1. Detection hides the item where the feature is not enabled. | 1: `feat.opt.workfolders-client` |
| Windows 10 1607 (build 14393) | verified | pnputil /delete-driver is available from Windows 10 1607 on. | 1: `sto.drivers.old` |
| Windows 7 SP1 only (`os.max` 7601) | verified/community | Windows 7 locations and servicing with no later equivalent. | 2: `sys.inetcache.legacy`, `wu.spsuperseded` |
| Windows 10 1507 (build 10240) | n/a | Everything not listed above: not yet checked for Windows 7 or 8.1. | 232 |

Per version, before checking what is installed: 177 of 447 catalog items apply on Windows 7 SP1 Professional, 189 on Windows 8.1 Pro (plus its installed Store apps through the provider), and 435 on Windows 10 22H2 Pro.

**What changes underneath.** Cmdlets that only exist on newer Windows are called from one wrapper each, which probes for them first; the static check rejects any other call site.

| Need | Windows 8 and later | Windows 7 |
|---|---|---|
| Scheduled tasks (catalog items, the task provider, undo) | ScheduledTasks module | Task Scheduler scripting object `Schedule.Service`; `RegisteredTask.Enabled` is read/write from Vista on [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/taskschd/registeredtask-enabled]. The module itself arrived with Windows 8 [VERIFIED: https://msdn.microsoft.com/en-us/library/aa384138(v=vs.85).aspx]. |
| Optional features | DISM PowerShell module [VERIFIED: https://learn.microsoft.com/en-us/previous-versions/hh852126(v=technet.10)] | `dism.exe /Online /Disable-Feature` [VERIFIED: https://technet.microsoft.com/library/dd744582(v=ws.10)]; payload removal (`/Remove`) services Windows 8 and later only [VERIFIED: https://technet.microsoft.com/library/hh824822.aspx], so on Windows 7 the feature is disabled and its files stay. |
| DNS cache | `Clear-DnsClientCache` | `ipconfig /flushdns` |
| Store apps | Appx module from Windows 8. Windows 8.1's `Remove-AppxPackage` is probed for `-AllUsers` and `Get-AppxPackage` for `-PackageTypeFilter`; without them Fettle removes the app for your account and still deprovisions it for new accounts [ASSUMPTION: Microsoft's Windows 8.1 reference pages no longer load, so the parameter set is checked at run time instead]. | None: Windows 7 has no Store apps. |
| Startup entries | `StartupApproved`, as Task Manager's Startup tab writes it; the tab arrived with Windows 8 [VERIFIED: https://learn.microsoft.com/en-us/windows/compatibility/startup-apps] [INFERENCE: that the tab writes `StartupApproved` is DFIR knowledge, https://www.hexacorn.com/blog/?p=5992] | Not offered: Windows 7's msconfig keeps its own undocumented store. |
| Restore point | Skipped when one is under 24 hours old | Always created |
| Clipboard history | Cleared from Windows 10 1809 | Only the clipboard itself |

Handlers whose tools are newer skip with a reason when run on an older build, even from a custom `-CatalogPath`: the online disk scan (Windows 8 brought `chkdsk /scan` and `Repair-Volume` [VERIFIED: https://technet.microsoft.com/library/hh831536.aspx]), drive optimization (`defrag /O` is new in Windows 8 [INFERENCE: community comparison, https://www.verboon.info/2011/11/new-defrag-options-in-windows-8/]; Windows 7's syntax has no `/O` [VERIFIED: https://technet.microsoft.com/en-us/library/ff458356.aspx], and a plain defrag would treat an SSD like a hard disk), BitLocker free-space wipe (`manage-bde -w` is documented for Windows 8 and 8.1 [VERIFIED: https://technet.microsoft.com/en-us/jj647761]), driver store cleanup and ghost devices.

**Windows 8.1 apps.** The catalog's app items keep their Windows 10 floor: their package names, notes and reinstall advice are Windows 10 and 11's. On 8.1 the "other installed apps" provider lists every removable package instead. It skips frameworks, resource packages, the protected list (now with the 8.1 Store, `WinStore`) and anything installed under the Windows folder, which is where 8.1 keeps its system apps because its packages carry no `NonRemovable` or `SignatureKind` property [INFERENCE: those properties appear in Windows 10's Appx module]. Each one is rated high risk and flagged `irreversible`: Windows 8.1 is out of support and its Store may not offer the app again [INFERENCE].

**Windows 7 only.** Two items exist only for build 7601: the WinINet cache where Windows 7 keeps it, `Temporary Internet Files` (Windows 8 and later use `INetCache`) [INFERENCE: vendor documentation, https://community.f-secure.com/common-home-de/kb/articles/5443-cleaning-temporary-internet-files-folder-in-microsoft-windows], and Service Pack 1's backup files through `DISM /Online /Cleanup-Image /SpSuperseded`, after which SP1 cannot be removed [VERIFIED: https://learn.microsoft.com/en-us/previous-versions/troubleshoot/windows-client/address-disk-space-issues-caused-by-winsxs]. Windows Update Cleanup in Disk Cleanup reaches Windows 7 through KB2852386, and the item is hidden without it [VERIFIED: https://support.microsoft.com/kb/2852386]. DISM RestoreHealth stays from Windows 8 on, where System Update Readiness Tool functions moved into DISM [VERIFIED: https://learn.microsoft.com/en-us/archive/blogs/joscon/fixing-component-store-corruption-in-windows-8-and-windows-server-2012]; Windows 7 keeps CheckSUR, which Fettle does not download.

**Telemetry on 7 and 8.1.** The Diagnostics Tracking Service (DiagTrack) reached Windows 7 SP1 and 8.1 with KB3068708 [VERIFIED: https://support.microsoft.com/help/3068708], so the service item and the CEIP task item apply there. Fettle does not uninstall that update or its relatives (KB3022345, KB3075249, KB3080149): it never removes operating system updates, and disabling the service and tasks stops the same collection [INFERENCE: the update's role is to install and feed that service]. The Get Windows 10 upgrade app (KB3035583) is not covered [ASSUMPTION: the upgrade campaign it advertised has ended; no current Microsoft page was checked].

**What stays Windows 10 and later.** Policy items (the CSPs and settings they cite are documented for Windows 10 and later), browser policies (their policy names are newer than the browser versions that ran on Windows 7 and 8.1 [INFERENCE]), Features on Demand, Store app items, the network reset (`netcfg -d`, behind a Windows 10 feature), the font cache and search index rebuilds (their file layouts were not checked on 7), the Store cache reset (8.1's Store is a different package), re-registering apps (documented for Windows 10 and later), Quick Access, the notification database, Start layout, Compact OS, the reduced hibernation file, reserved storage, Delivery Optimization and the Windows Update ETL logs.

**Testing.** No Windows 7 or 8.1 machine was available, and no PowerShell ran here (section 8). What was checked: the corpus gained Windows 7 Home Premium and Professional and Windows 8.1 core and Pro contexts, applicability cases for the new gates, and exact per-context expectations for representative catalog items from every group above; the lint, the mutation tests and the static check gained the rules above; and on Windows 10 or 11, `-SelfTest` reads one built-in task through the COM path and the module and requires them to agree, which tests the Windows 7 path on any machine. Most likely to be wrong, in order: the Windows 8.1 Appx parameter set (probed at run time), optional feature names on Windows 7 (a wrong name only hides the item), whether 8.1 honours `StartupApproved` the way Windows 10 does, and the `INetCache` and `Temporary Internet Files` split, which rests on vendor rather than Microsoft documentation.

### 9.5 Fettle 1.3: known issues, -Doctor and bug reports

The 1.3 review asked what a person sees when Fettle fails, and what they need to report it. Fettle 1.3 answers both inside the file.

**Known issues.** A table of 71 failures, embedded as JSON next to the catalog, gives each one a cause, a fix and its sources (section 11.2). Fettle matches it against an item's message, the HRESULTs and exit codes in that message, and the item's locked, denied and refused counts, and prints the first match as a "fix:" line beside the result in the console, the window, `fettle.log` and `report.json`. Startup failures print their fix too; the earliest host checks run before the table is loaded, so their messages carry the fix themselves. Anything else is caught by a script-level `trap`, which writes a crash log, prints the fix when the error matches a known issue, and otherwise points to `-Doctor` and `-BugReport`.

**Diagnostics.** `-Doctor` reads the conditions behind those issues and changes nothing (section 11.3). `-BugReport`, and "Report a bug..." in the window, package a redacted folder and zip (section 11.4). `-SelfTest` now saves its output, and `report.json` records the PowerShell version, the file's SHA-256 and whether the restore point was made.

**Bugs found and fixed.** Every path from launch to report was read with one question: what does the person see when this step fails? These came out of it [INFERENCE: from reading the code; none was observed on a machine, because no PowerShell ran here (section 8)]:

| Where | Before 1.3 | In 1.3 |
|---|---|---|
| Started with `irm ... \| iex` | `$PSCommandPath` is empty, so the relaunch and elevation had no file to start, and `exit` closed the person's console. Called from another script, it names that script instead. | Stops at once and says to save the file, check its hash and run it. |
| Warnings while reading the PC | Written before any run folder existed, so they reached no log. | Kept and written at the top of each run's `fettle.log`. |
| Run folder cannot be created | A raw .NET exception. | "Cannot create the run folder", with the `log-folder` fix. |
| Window under SYSTEM, in session 0, over remoting or on Server Core | WPF failed with an unrelated error. | Says why the window cannot open and offers `-List`, `-Analyze` and `-Run`. |
| `-Restore` given an analyze folder | "journal.json not found". | Says that analyze runs change nothing, so there is nothing to undo. |
| "Restart as administrator" | Dropped `-Winapp2`, `-CatalogPath` and `-LogRoot`, and relative paths broke because the elevated process starts in System32. | Passes them on as absolute paths. |
| Relative paths | .NET resolved them against the process directory, which `Set-Location` does not change [VERIFIED: https://learn.microsoft.com/powershell/module/microsoft.powershell.management/set-location]. | Every path parameter is made absolute first, before the PowerShell 7 relaunch too. |
| Two runs in the same second | They shared one run folder, so the second journal replaced the first. | The second folder gets a `-2` suffix. |
| Unexpected errors | A stack trace. | A crash log and the fix, or `-Doctor` and `-BugReport`. |
| Console results | Why an item failed was only in the log. | A `fix` column in the `-Analyze` and `-Run` output. |
| Bug report redaction (found while writing section 11.4) | Account names were replaced only with their domain (`CONTOSO\alice`), so a log line with `alice` alone kept it. | The name alone is replaced too, except generic names such as Administrator and SYSTEM, which would otherwise replace ordinary words in every line. |

**How the new code is checked.** The matcher and the redaction are mirrored in the Python reference and pinned by 71 fix-hint cases and 35 redaction cases, which `-SelfTest` replays against the engine. The lint validates the table. New static rules keep every bug report write behind the redaction and every issue id the code names in the table. Mutation tests show that each of those checks fails when its rule is broken (section 8).

### 9.6 Fettle 1.4: full review, performance and security

The 1.4 review read every code path that runs with administrator rights and asked one question of each: what can a program running as you without elevation, or another local account, make an elevated Fettle do? It asked the same of a catalog loaded with `-CatalogPath`, and of the undo journal. It then looked at where Fettle spends its own time, and ranked what else could be cleaned, sped up or hardened, in three tracks. Every finding below comes from reading the code and the Windows behaviour it relies on; none was reproduced on a machine, because no PowerShell ran here (section 8) [INFERENCE].

**Findings and fixes.**

| ID | Finding | Fix in 1.4 |
|---|---|---|
| F1 | Elevated deletes went by path through folders other accounts can write to: `C:\Windows\Temp` and every profile's temp folder. A junction swapped in between listing and deleting sends such a delete anywhere, and an arbitrary delete as administrator is a known route to SYSTEM (section 3). Disk Cleanup itself had a link-following elevation of privilege in 2025, CVE-2025-21420, classed CWE-59 [VERIFIED: https://msrc.microsoft.com/update-guide/vulnerability/CVE-2025-21420; https://app.opencve.io/cve/CVE-2025-21420]. Some write-ups describe that bug as DLL side-loading instead; the sources disagree on the mechanism. | SafeFs, a small C# helper compiled when first needed: each entry is opened by handle without following a final link, `GetFinalPathNameByHandle` says where the handle really points, and the delete goes through the handle only while that is inside the folder being cleaned. The folder itself must lead where its path says. Without SafeFs, an elevated run skips every folder that an account other than SYSTEM and Administrators can write to. On Windows 11, in a PowerShell started for Fettle, RedirectionGuard is turned on, so the process no longer follows junctions that non-administrators created [VERIFIED: https://learn.microsoft.com/windows/win32/api/winnt/ns-winnt-process-mitigation-redirection-trust-policy]. It cannot be turned off again in that process, so a console you keep using is left alone. |
| F2 | The undo journal and its backups lived in your profile and were replayed with administrator rights by an elevated `-Restore`. A program running as you could add an entry or swap a backup (a `.reg` file that writes to `HKLM`, say) and have it applied as administrator. | Elevated runs keep a copy of the journal under `HKLM\SOFTWARE\Fettle\Runs`, created so that only SYSTEM and Administrators can change it and checked again when read, with a SHA-256 for every backup. An elevated `-Restore` replays only that copy, only from backups whose hash still matches, and writes the checked bytes instead of copying files. Every entry must pass a fixed check of its type, keys, paths and value kind; a `.reg` backup may only name the key it was taken from; backups must lie inside the run folder; restored files are created new and checked through their handle. A run made without elevation is undone without elevation. |
| F3 | Event log archives, the Security log's included, were written where you could read them; ordinary users cannot read the Security log itself. | The `evtx` folder is for administrators and the event log service only. |
| F4 | A catalog loaded with `-CatalogPath` could run any System32 tool with any arguments (`cmd.exe /c ...`) and write any registry value (a `Run` key, Image File Execution Options): an installer of persistence that runs elevated. | Only the exact command lines the embedded catalog runs are allowed. A registry deny list refuses, for any catalog, values Windows reads to start programs and values that switch protections off (section 3). The lint keeps both lists in step with the catalog: every catalog command is on the allowlist, every allowlist entry is used, and no catalog value is denied. |
| F5 | "Writable by other accounts" meant "under `C:\Users`", so an elevated Fettle would run an uninstaller from, say, `C:\Tools` with loose permissions. | A permission check of the file, its folder and every folder above it. Only SYSTEM, Administrators and TrustedInstaller may hold rights to write, delete, rename or re-permission; an owner outside that set counts unless an OWNER RIGHTS entry limits it; anything unreadable counts as writable. |
| F6 | Found in the review's second pass, in 1.4's own fix for F2: the admin-only run folder sat in a folder you own. Renaming a folder needs only the right to delete children on its parent [INFERENCE: the file system's access check consults the parent's security descriptor, https://msdn.microsoft.com/en-us/library/ff469516.aspx], so a program running as you could rename the run folder mid-run and put a junction with its name in its place. Every later write of the elevated run would then follow the junction, including the shortcuts the broken-shortcut item moves, into a folder such as the all-users Startup folder. | An elevated run folder is created with its permissions in the same call (`CreateDirectory` with a security descriptor), so no other account ever holds a right on it, and is held open without sharing delete access until the next run replaces it. Windows refuses to rename a folder that has anything open inside it [VERIFIED: https://msdn.microsoft.com/en-us/library/ff469527.aspx], so the folders above it cannot be renamed either. An open that asks only for attribute access takes no part in sharing checks [VERIFIED: https://learn.microsoft.com/cs-cz/windows-hardware/drivers/ddi/wdm/nf-wdm-iochecklinkshareaccess], so the hold asks for directory listing access as well, and a static rule keeps it that way. Elevated bug reports get the same kind of folder, with the zip inside; elevated crash and self-test logs are written through a handle and kept only where their path says; each shortcut is checked before it is moved. |
| R1 | The journal was written once, at the end, so a crash, a forced restart or a closed window lost the undo record of everything already changed. | Saved after every item. |
| R2 | Marking cancelled items searched all results once per planned item. | One set lookup per item. |
| R3 | Caught before release, in 1.4's own permission check: `@()` around a function that returns its array with a leading comma wraps that array in another one [VERIFIED: https://learn.microsoft.com/powershell/module/microsoft.powershell.core/about/about_arrays; the case of a single array-valued output is shown in https://lightrun.com/answers/powershell-powershell-surprising-behavior-of--array-subexpression-operator-with-arrayscollections-created-with-new-o], so the count was always 1 and everything looked writable. Every elevated run would have refused every uninstaller and every elevated undo. | The function writes its results to the pipeline, and a static rule rejects `@()` around any function that returns with a leading comma. |
| P1 | The file engine called guardrail functions for every file and folder; a function call per entry is what makes PowerShell loops slow. | What can match below a root is worked out once per root: the deny zones that contain or sit inside it, whether a protected folder lies inside it, the keep and exclude lists. Each entry then runs only the checks that can match, and the window's message pump is checked inline. `-SelfTest` proves the per-root deny zones decide exactly as the full list. |
| P2 | Detection ran one `Win32_OptionalFeature` query per feature item. | One query per pass, cached, and dropped after a feature changes. |
| P3 | Nothing said where startup or a run spends its time. | `fettle.log` records each phase as a `DEBUG` line: catalog and context, startup apps, scheduled tasks, installed apps, applicability and detection at startup; run folder, preflight, shadow copies, restore point, Disk Cleanup, items and total in a run. Bug reports include them. |

No speed figures are given, because none could be measured without PowerShell [INFERENCE: P1's gain grows with the number of entries under a root, and P2 removes one WMI round trip per feature item]. The phase timings are there so that the first real runs measure it.

**Research, ranked in three tracks.** Built means shipped in 1.4; proposed means worth doing but not done; refused items are in section 6.

*Cleaning.*

1. Built, off by default: developer caches. npm's `_cacache`, pip's cache, NuGet's HTTP and plug-in caches and Go's build cache are re-created on demand, but offline installs and air-gapped builds depend on them, so none is pre-checked. NuGet's global packages folder is left alone, because builds read packages from it in place [INFERENCE: from NuGet's description of the folders].
2. Built, off by default: Storage Sense by policy, Microsoft's own scheduled cleanup, which its performance tips point to (section 5).
3. Proposed: OneDrive "free up space" for files not opened for a while (Storage Sense does it once turned on), the vcpkg binary cache, and leftover Copilot provider and SkyDrive packages, each of which needs checking per Windows build first.
4. Not done: orphaned Windows Installer patches. Telling an orphaned patch from one a product still needs takes the installer's own database, and deleting the wrong one breaks repair and uninstall [INFERENCE].

*Performance.*

1. Built, read-only: `-Doctor` performance checks for what Microsoft's own tips ask about first (section 5, 11.3).
2. Built: P1 to P3 above.
3. Proposed: run the window's work in a background runspace so the window never stops responding; enumerate files in C# with one call per root; one `Get-AppxPackage` call for all Store app items instead of one per item.
4. Refused: the registry, memory, timer, scheduler and network tweaks in section 6, each with what its source says.

*Security.*

1. Built, `hardening` preset and three moderate items outside it (4.16). Removed in 1.6.0 (9.11).
2. Built, read-only: `-Doctor` security posture (Secure Boot and its 2023 certificates, memory integrity, the vulnerable driver blocklist, LSA protection, Defender, the firewall, UAC, BitLocker, AlwaysInstallElevated, WDigest) and a review of places programs start from (Image File Execution Options, Winlogon, AppInit_DLLs, WMI event consumers). A finding there is something to look at, not proof of an infection. Removed in 1.6.0 (9.11).
3. Proposed: undoing a persistence finding from the doctor (dropped in 1.6.0 with the finding itself), and SafeFs through in-memory P/Invoke instead of `Add-Type`, which would stop the `csc.exe` start that compile rules flag (section 7).
4. Not done as switches: memory integrity, LSA protection, Credential Guard and NTLM restrictions (4.16).

**How 1.4 is checked.** The new pure functions are mirrored in the Python reference: where a handle points, who can write an object, which journal entries may be replayed, what a `.reg` backup writes, the registry deny list and where a backup path leads. The shared corpus pins each one, and `-SelfTest` replays it against the engine, with the path cases run through the compiled SafeFs. Static rules keep each fix in place, mutation tests show every new rule and corpus section failing when its rule is broken, and the SafeFs C# compiles under the same settings as the credential helper (section 8).

### 9.7 Fettle 1.5: files in use

Asked for a way to delete files that other programs hold open, the 1.5 work weighed what Windows offers, safest first, and built the first three.

| Way | What it does | Verdict |
|---|---|---|
| Name the holders | `RmGetList` lists the applications and services using the files registered with a Restart Manager session [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/api/restartmanager/nf-restartmanager-rmgetlist]. Read only; Windows Vista and later [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/api/restartmanager/ns-restartmanager-rm_process_info]. | Built, always on. Every "in use" result names the programs, up to 200 files per item. |
| Ask them to close | `RmShutdown` sends `WM_QUERYENDSESSION`, then `WM_ENDSESSION` and `WM_CLOSE`; without `RmForceShutdown` a program that returns FALSE cancels the shutdown [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/rstmgr/guidelines-for-applications]. `RmRestart` reopens only programs that registered for it, that were not elevated and that ran as the signed-in user [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/api/restartmanager/nf-restartmanager-rmrestart]. | Built, opt-in (`-CloseLockingApps`, and a question in the window). |
| Delete at the next restart | `MoveFileEx` with `MOVEFILE_DELAY_UNTIL_REBOOT` and no new name, for administrators and LocalSystem only; Windows deletes the file right after AUTOCHK [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-movefileexw]. | Built, opt-in (`-DeleteAtRestart`), elevated, and only for paths only administrators can change. |
| Close the handle inside the program | What Unlocker-style tools and `handle -c` do. | Refused (section 6). |

**Who is asked to close.** Fettle takes Restart Manager's type for each holder [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/api/restartmanager/ne-restartmanager-rm_app_type] and asks only programs with windows (types 1 and 2). It never asks services (type 3), because Restart Manager ends a service's process even when the stop fails [VERIFIED: https://www.crowdstrike.com/en-us/blog/windows-restart-manager-part-1/]; Explorer (4); console programs (5), which get Ctrl+C; critical processes (1000), which include the process that started the session [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/api/restartmanager/ne-restartmanager-rm_app_type]; or unknown ones (0), which can only be forced. On top of the type it refuses a program in another session, Fettle's own PowerShell with the processes that started it and those it started, any process whose start time no longer matches (so a reused process ID cannot redirect the request), and a list of image names that make up a signed-in session, terminals and security tools. The processes it asks are registered by ID and start time [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/api/restartmanager/ns-restartmanager-rm_unique_process], never by file, so Restart Manager cannot add one of its own choosing [INFERENCE: with files registered, `RmShutdown` refreshes the list of processes using them before it acts, https://learn.microsoft.com/en-us/windows/win32/api/restartmanager/nf-restartmanager-rmshutdown]. The window lists each program, says whether Windows will reopen it, and asks; a program you agreed to close is not asked about again in the same run. A run started from the command line takes `-CloseLockingApps` as consent.

**After closing.** Fettle waits up to three seconds for the programs to exit, asks Windows which of them still run, retries the deletes that failed (through SafeFs, inside the same root as before), then removes the folders that were left only because of those files. `RmShutdown` runs on a worker thread so the window keeps responding, and Cancel stops it through `RmCancelCurrentTask` [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/api/restartmanager/nf-restartmanager-rmcancelcurrenttask]. At the end of the run, also when an item stops with an error, every session is ended. An unelevated Fettle reopens the programs that registered for it. An elevated Fettle reopens none and lists them instead: Microsoft does not document which account `RmRestart` starts them as, and two developers' reports disagree, one finding the program back at medium integrity after an elevated `RmRestart` [VERIFIED: https://github.com/DisplayXR/displayxr-runtime/pull/1793], the other treating the caller's token as possible [VERIFIED: https://github.com/hiratinspace/ScreenTail/pull/251]. An elevated browser or chat client is the wrong outcome, so Fettle does not take the chance.

**Deleting at the next restart.** Windows records queued deletes in `PendingFileRenameOperations` and carries them out by path, early in startup, with full rights [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-movefileexw]. In a folder other accounts can change, a junction planted before the restart would send that delete anywhere [INFERENCE: the same primitive as F1 in section 9.6]. Fettle therefore queues a file only from an elevated run, only when nobody but SYSTEM, Administrators and TrustedInstaller can write, add to, delete, rename or re-permission the file or its folder, delete or rename any folder above it, or empty or re-permission the drive root, and never under `C:\Users`. That is the same check that guards what an elevated Fettle runs (F5), now with a per-run cache. SafeFs then opens the file by handle once more and refuses it if its final path differs or it is itself a link. Temp folders never qualify, so in practice this finishes Windows' own caches and logs, such as the Windows Update download cache. At most 500 files are queued per run, and Windows reports a restart as pending until then, which some installers check.

**Limits.** Restart Manager is asked about at most 200 files per item; the rest are still retried after closing. A session per item is ended at once when nothing closed; at most eight stay open for reopening at the end, the oldest finished early past that, well under the 64 a user session may hold [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/api/restartmanager/nf-restartmanager-rmstartsession]. Each `RmRegisterResources` call writes to the registry, so the files of an item are registered in one call [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/api/restartmanager/nf-restartmanager-rmregisterresources]. None of this has run on Windows yet: the C# compiles under C# 5 with warnings as errors, and its structures marshal to the sizes in the Windows headers, but the calls themselves only run in `-SelfTest` part 7, which checks that Restart Manager names the self-test as the holder of a file it keeps open, that Fettle refuses to ask its own process to close, that a temp file is never queued, and that a released file goes on the retry. Nothing in the self-test closes a program or queues a delete.

**How 1.5 is checked.** The decisions are pure functions mirrored in the Python reference: which holders may be asked to close, how a holder is named (control characters and line breaks from another program's name are removed, so it cannot forge log lines), the restart-delete gate over a modelled chain of permissions, and the result line. The shared corpus pins each one and `-SelfTest` replays it against the engine. New static rules keep the safeguards in place, and mutation tests undo each one (section 8).

### 9.8 Fettle 1.5.1: checking every feature

Asked to check every feature and function and make sure they work, the 1.5.1 work audited the whole file without running PowerShell (section 8 says why), then checked it against what Windows changed since mid-2026.

**How.** A tokenizer and a whole-program audit (`dev/ps_tokens.py`, `dev/ps_audit.py`) list every function with its parameters and callers, and check each call that binds to one: named parameters exist, a switch is not followed by a value that would bind positionally, positional arguments fit, and nothing falls into `$args`. The audit also checks every literal `-f` format string for placeholders beyond its arguments, collects the regex literals in the code and the embedded data for a compile with .NET's own `Regex` (`dev/dotnet/RegexCheck.cs`), and looks for output that leaks into a function's return value, `return` or `break` inside `ForEach-Object`, computed paths given to `-Path` (wildcards) instead of `-LiteralPath`, and `"$name:"` in strings. The two embedded C# blocks compile under C# 5 with warnings as errors. Each .NET API Fettle calls was checked against Windows PowerShell 5.1 on .NET Framework 4.5.2 and against PowerShell 7: the ones that need a newer runtime or Windows PowerShell (`RuntimeInformation`, WinRT clipboard history) sit inside `try` with a fallback, and the WPF and Windows Forms assemblies load before their first use. Each cmdlet that exists only on newer Windows is called behind a `Get-Command` probe or a build check, and each native command line in the catalog was compared with Microsoft's documentation.

**What it found.**

| # | Finding | Fix |
|---|---|---|
| F1 | `-Category 'Logs, dumps & diagnostics'` and `-Category 'Debloat: Ads, AI & telemetry'` selected nothing: the entry point split every value on every comma, which it does so that comma-joined values arriving through `-File` come apart. | A category value splits only on a comma with no whitespace after it (`Split-FettleCliList`), so both names stay whole, also after the relaunch into Windows PowerShell. The lint rejects a category name with a comma not followed by a space. |
| F2 | An `-Include`, `-Exclude` or `-Category` pattern that matched nothing was dropped without a word. With `-Exclude`, a typo ran the item it was meant to protect, and a scheduled run with `-Force` would not show it. | `-Analyze` and `-Run` stop with exit code 2 before anything runs when an `-Exclude` pattern matches no item; unmatched `-Include` and `-Category` patterns are warnings. Patterns for items found at start-up (ids starting `startup.`, `task.`, `appx.` or `winapp2.`) only warn when they match nothing, because those items come and go. `-List` warns for all of them, and an unknown `-Preset` there is an exit-2 message rather than a crash log. |
| F3 | `sto.reserved` was offered from Windows 10 1903, where `DISM /Set-ReservedStorageState` does not exist (section 4.9). | The item starts at build 19041, and the lint's floor for the command follows the documentation. |
| F4 | `-Doctor` said the 2011 Secure Boot certificates "expire in 2026". They expired on June 24 and 27 and October 19, 2026 [VERIFIED: https://support.microsoft.com/help/5062710]; the PC still starts, and boot components get no new protections until the 2023 certificates are in place [VERIFIED: https://support.microsoft.com/help/5132953]. | The check and the known issue say so. |
| F5 | `Get-FettleItemById` was never called. | Removed. |

Nothing else turned up: no call binds wrongly, no format string asks for an argument it lacks, every regex compiles in .NET, and each output leak the audit lists was read and is either captured or the function's intended output.

**Checked against Windows changes, no change needed.** WMIC left Windows 11 24H2 and 25H2 with the August 2026 preview update and is no longer a Feature on Demand [VERIFIED: https://support.microsoft.com/help/5067470]; Fettle never runs it, and its removal item shows only while WMIC is installed. Windows PowerShell 5.1 is deprecated [VERIFIED: https://support.microsoft.com/help/5137172]; Fettle prefers it while it exists and runs in PowerShell 7 without it. Microsoft's VBScript guidance centers on `vbscript.dll` [VERIFIED: https://techcommunity.microsoft.com/blog/windows-itpro-blog/vbscript-deprecation-detectionstrategies-for-windows/4414325]. Fettle runs no VBScript, but it reads 8.3 short names for bug report redaction through `Scripting.FileSystemObject` (scrrun.dll); if a later removal took scrrun.dll as well, that redaction would quietly stop covering 8.3 names, and nothing else would break [SPECULATION: Microsoft has not said whether scrrun.dll goes with VBScript]. Disk Cleanup is still in Windows 11 [INFERENCE: 2026 guides, and the February 2026 update that sent users back to it], and `-Doctor` reports when `cleanmgr.exe` is missing. `netsh wlan delete profile name=* i=*` fits the documented syntax `delete profile [name=]<string> [[interface=]<string>]` [VERIFIED: https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/netsh-wlan], with `i=*` as netsh's own help writes it [INFERENCE: netsh's built-in example, quoted on Microsoft's Tech Community]. `Delete-DeliveryOptimizationCache -Force` is documented [VERIFIED: https://learn.microsoft.com/en-us/windows/deployment/do/waas-delivery-optimization-monitor]. The Notepad AI policy is `DisableAIFeaturesInNotepad`, for Windows 11 22H2 and Notepad 11.2503.16.0 and later [VERIFIED: https://learn.microsoft.com/en-us/windows/client-management/manage-notepad]; the registry value Fettle writes is the form community guides give, and stays an inference because the page's registry tab did not load here [INFERENCE: consistent community write-ups].

**What still needs Windows.** The audit is static. The window, the handlers, the native commands and the C# calls into Windows run only on Windows; `-SelfTest` part 7 and a `-Doctor`, `-List`, `-Analyze` pass in a VM are the remaining checks (section 11.1).

**How 1.5.1 is checked.** `Split-FettleCliList` and `Get-FettleUnmatchedSelectors` have Python mirrors and two new corpus sections that `-SelfTest` replays, and .NET's own `Regex.Split` and `String.Trim` replay the split cases (`dev/dotnet/SelCheck.cs`). Static rules S1 and S2 keep the split and the `-Exclude` stop in place, and mutation tests undo each fix (section 8).

### 9.9 Fettle 1.5.2: comments throughout

Asked to comment all of the code so that it says what each part does and why, 1.5.2 changes comments only. The one code literal that moves is the version string.

**What was added.** A file map at the top of `Fettle.ps1` lists every region in file order. Every function now has a comment directly above it: 241 new headers, labelled What, Why, In, Out, Effects, Steps, Mirror and Notes, plus 61 comments inside functions and 26 at the top level; comments that were already there were kept and, where they lacked it, given the Python mirror and the corpus section that hold the function to account. Long functions (the run, the undo, the files engine, the lock handling, the bug report) list their steps. The embedded C# (SafeFs, `Fettle.Locks` and the credential helper) has comments on its types, constants, structures, native imports and methods, the XAML on each part of the window, and each of the three embedded JSON blocks is preceded by its schema. In all, PowerShell comment lines went from 611 to 2,134, C# comment lines from 70 to 157 and XAML comments from 2 to 8. Two out-of-date comments were corrected: the engine region still said it was dot-sourced from a separate file, and the note on the embedded data pointed to a catalog generator that is not in the dev kit (section 9.3). In the dev kit, 101 docstrings and 17 comment lines were added: every helper function has a docstring, each mutation list says what its entries hold, and two module docstrings that still named files from the multi-file layout (`lib/Fettle.Winapp2.ps1`, `Fettle.Tests.ps1`, `tests/`) were corrected. The test mutants themselves are described by the entry that pairs each one with what must catch it.

**How it was checked.** A comment can only go where a new line cannot change what the code means: never inside a here-string, after a line that continues onto the next, or before `else`, `catch`, `finally` or a closing bracket, and only where the innermost open bracket is a script block or a statement list. Every comment line starts with `# `, so none can be read as `#Requires` or as comment-based help. The proof does not rely on those rules: with comments removed and runs of newlines collapsed, the 1.5.1 and 1.5.2 token streams are identical (79,472 tokens), apart from the version literal. The embedded C# is identical with comments stripped, compiles under `-langversion:5 -warnaserror+`, and SafeFs passes its harness again; the XAML parses to the same element tree; the JSON blocks are the same byte for byte. In the dev kit, each Python file's syntax tree with docstrings removed equals 1.5.1's, every docstring reads back as written, and the two .NET checks are identical with comments stripped. The static check, the lint, the audit (the same findings, at new line numbers), the regex and selector checks and every mutation test pass as before (section 8).

**Found while writing the comments, not fixed in 1.5.2.** Describing each function in full turned up the gaps below. Because 1.5.2 changes comments only, none is fixed here; the code comments that describe each one point to this section.

| # | Finding | Effect |
|---|---|---|
| N1 | `Stop-FettleItemServices` hands back the services to restart only when its loop finishes. If stopping the second of two services throws, the first one, already stopped, is not on `Invoke-FettleItem`'s restart list. | `wu.download` and `rep.fontcache` stop two services each: one can stay stopped until something starts it or Windows restarts. |
| N2 | A `command` action without `timeoutMin` gets 0 minutes, so the tool is stopped at the first check, about 200 ms in. All 25 commands in the embedded catalog set it, and the lint does not require it. | Only a catalog loaded with `-CatalogPath`. |
| N3 | A per-user service pattern such as `WpnUserService_*` or `CDPUserSvc_*` matches the instance of every signed-in user, not only Fettle's. | `exp.notifications` and `exp.activity` also stop and restart other signed-in users' instances. |
| N4 | `$Ctx.ExplorerStopped` is set and cleared, but nothing reads it. | None: unused state. Removed in 1.14.0. |
| N5 | In the Explorer phase, after a cancel, the retry check reads the previous item's result; if that item had files in use, its result is removed and the report says it was cancelled before it ran. | Report accuracy after a cancel. |
| minor | `Invoke-FettleCapability` says Features on Demand need elevation also when an elevated `Get-WindowsCapability` failed (the log has the real error; fixed in 1.5.3, section 9.10, W6). The rewritten `msiexec` branch of `Invoke-FettleWin32` does not add "restart needed" for 1641 and 3010 as the first branch does. The Disk Cleanup note counts free space on the system drive, while `/sagerun` cleans every drive [VERIFIED: https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/cleanmgr]. `-Doctor` calls `RunAsPPL` 2 configured on every build, but Microsoft enforces 2 only from Windows 11 22H2 [VERIFIED: https://learn.microsoft.com/en-us/windows-server/security/credentials-protection-and-management/configuring-additional-lsa-protection]. The bug report's fallback zipper, used only when `Compress-Archive` is missing, would include its own zip in an elevated report. | Messages and edge cases. |

N1 and N3 are the two worth fixing first; each fix is local to one function. 1.12.0 fixes N1, N2, N3 and N5 (section 9.21).

### 9.10 Fettle 1.5.3: first run on Windows

1.5.2 was the first version run on Windows, on a Windows 11 Enterprise virtual machine (build 26300.10251, elevated) used as the development and test PC. It failed at once, so 1.5.3 fixes what that run found and records what has now run.

**What failed.** `-SelfTest` stopped with "Self-test stopped early: Argument types do not match" at its first call to `Update-FettleApplicability`. `-Analyze` stopped with "Fettle stopped: Argument types do not match"; its crash log points at `foreach ($it in @($Items))` in `Update-FettleApplicability`, called from the entry point. Neither made a run folder, and the machine inventories before and after show no other change. From the code, not run: the window, `-List`, `-Run` and `-ExportCatalog` make the same call at start-up and would stop the same way; `-Doctor` and `-BugReport` catch it in `Initialize-FettleDiagnosticState` and would show a failed check; `-Restore` returns before it.

**Why.** In Windows PowerShell 5.1.26100.10248 and in PowerShell 7.7.1, `@($x)` throws `System.ArgumentException` "Argument types do not match" (from `Expression.Condition`, called by `PSEnumerableBinder.MaybeDebase` in `PSToObjectArrayBinder`) when `$x` is a `System.Collections.Generic.List[object]` wrapped in a PSObject. `New-Object` always returns its object wrapped, and `Import-FettleCatalog` made the catalog's item list with it. Probes on the test PC, in both hosts:

| Throws under `@()` | Does not throw |
|---|---|
| `List[object]` from `New-Object` in any spelling (`-TypeName`, `-Type`, `-TypeName:`, ``List`1[System.Object]``, `List[[System.Object]]`, splatted), or a subclass made with it | `[System.Collections.Generic.List[object]]::new()`; `List[psobject]`, `List[string]`, `List[int]`, `ArrayList`, `HashSet[object]`, `Collection[psobject]`, `ObservableCollection[object]`, `Stack`, `Queue`, `LinkedList`, `object[]` and `Dictionary.Values`, wrapped or not |
| An unwrapped list wrapped again: a `[psobject]` cast or parameter, `[psobject]::AsPSObject`, `New-Object PSObject -ArgumentList`, `Write-Output -NoEnumerate` (any abbreviation) or `Write-Output (,$list)`, `Add-Member -InputObject $list -PassThru`, `Get-Variable -ValueOnly`, a `ValueFromPipeline` parameter | An unwrapped list returned with `return ,$list`, passed to an untyped or `[object]` parameter, kept in a `[pscustomobject]` or hashtable property (also through `Add-Member -NotePropertyValue`), in a dictionary, or walked with `foreach` |
| A list piped as one object: `,$list \| Where-Object`, `Select-Object`, `Sort-Object`, `ForEach-Object { @($_) }`, `$hash.Values \| ...` over a dictionary of lists | A pipeline over a wrapped list, `@($wrapped \| Where-Object { ... })`, which is why `-Doctor`'s own uses would have survived |

Every check before 1.5.3 ran without PowerShell (section 8), so none could see this. The same failure is reported in another project's tracker [REPORTED: https://github.com/DKJ-Solutions/dkj-claude-plugins/issues/2040].

**The fix.** The 58 lists of objects (on 57 lines) are made with `[System.Collections.Generic.List[object]]::new()`: the same type, without the wrapper. A reviewer compared 52 operations on a wrapped and an unwrapped list (truth tests, comparisons, `ConvertTo-Json` in the shapes Fettle writes, string conversion and parameter binding) and found them identical in both hosts, and nothing in Fettle reads the wrapper. `::new()` needs PowerShell 5.0, which `#Requires -Version 5.1` already demands; Windows PowerShell 2.0 still parses the file and shows that message. Two alternatives were rejected. `List[psobject]` keeps the PSObject notes of each element, so in 5.1 `ConvertTo-Json` writes a string read with `Get-Content` as `{"value": ..., "PSPath": ..., "PSDrive": ...}`: `report.json` and the journal would change shape and carry profile paths, and its `AddRange(object[])` fails. `Collection[object]` has no `ToArray()`, which Fettle calls 68 times. A comment at the top of the file says how lists are made and what wraps them again.

**Rules and tests that hold it.** Static rule P1 refuses, in code only, `New-Object` for a `List[object]` in any spelling, `New-Object` of a type in a variable or splatted, a `[psobject]` cast or parameter, `Write-Output -NoEnumerate` in any abbreviation, and a list piped as one object. Three ways remain for review rather than the rule, because they have legitimate uses: `$hash.Values | ...`, `ValueFromPipeline` parameters and `Add-Member -InputObject ... -PassThru`; Fettle uses none of them on a list. Nine static mutants prove P1 (section 8). The self-test checks that `@()` over the catalog's item list does not throw.

**The WMI repository item.** In 1.5.2, `Invoke-FettleHandler_WmiSalvage` ran `winmgmt /verifyrepository` (up to 15 minutes, then a forced stop) before it looked at `-Analyze`, so an analyze that included `rep.wmi` started a program. It now returns at once under `-Analyze` with "would run winmgmt /verifyrepository, then /salvagerepository only if it reports the repository inconsistent". In a run, a verify that timed out or was cancelled used to count as "inconsistent" and start `/salvagerepository` for up to 30 minutes; it now fails the item with "timed out" or "cancelled", as `Invoke-FettleCommand` does, and the salvage is checked the same way. Static rule P2 refuses a catalog handler that starts a program (`Invoke-FettleProcess`, `Invoke-FettleCommand`, `Start-Process`, `Process.Start` or a call through a variable) before it checks `$Analyze`; on 1.5.2 it reports only this handler. One mutant proves it, and the self-test checks that the analyze branch starts no program. The run path is reviewed, not run.

**What the documents said.** The help and README said `-Analyze` changes nothing and every run writes `journal.json`. In fact `-Analyze` writes `fettle.log` and `report.json` in its own run folder; every `-Run` writes `journal.json`, empty when nothing was journaled; `-SelfTest` creates `%LOCALAPPDATA%\Fettle\runs` if it is missing, for the doctor's write check, and keeps its log; and only an elevated `-Run` writes Application log events. Both now say so, as does section 11.1.

**How the machine was checked.** Before and after every step, a harness kept outside the repository listed every file on the system drive (size, time and attributes, without following links), exported `HKLM\SOFTWARE`, `HKLM\SYSTEM` and `HKCU`, and recorded services, scheduled tasks, Appx and provisioned packages, optional features, capabilities, restore points, shadow copies, loaded hives, the page file, processes, the hosts file and `PendingFileRenameOperations`, then diffed each pair. Two inventories with no Fettle run between them set the background: services starting and stopping on their own, Defender, SRUM, Group Policy and WMI provider registrations, CBS log rotation, browser and app caches. After each step it also looked for Fettle's own traces: a `FettleTest-*` key, `%TEMP%\fettle-*`, `HKLM\SOFTWARE\Fettle`, the event source, the `FettleDefaultUser` hive and leftover `winmgmt`, `DismHost` or `csc` processes.

**Results on the test PC.**

| Step | Host | Result | Time |
|---|---|---|---|
| 1.5.2 `-SelfTest` | Windows PowerShell 5.1.26100 | stopped early: "Argument types do not match" | 14 s |
| 1.5.2 `-Analyze` | Windows PowerShell 5.1.26100 | stopped at start-up with a crash log; no run folder | 9 s |
| `-SelfTest` | Windows PowerShell 5.1.26100 | 1045 passed, 0 failed; one section skipped (winapp2 parity, which needs `FETTLE_WINAPP2_INI` and `FETTLE_WINAPP2_PROFILE`) | 31 s |
| `-SelfTest` | PowerShell 7.7.1 | 1045 passed, 0 failed; the same section skipped | 24 s |
| `-Analyze` (Safe preset) | Windows PowerShell 5.1.26100 | 19 items: 12 done, 7 skipped (not installed or not for this build), 5.63 GB, 0 errors | 22 s |
| `-Analyze -Preset deep` | Windows PowerShell 5.1.26100 | 34 items: 24 done, 10 skipped, 5.77 GB, 0 errors | 21 s |
| `-Analyze -Include * -Exclude exp.credentials,sto.drivers.old,sto.restorepoints.*` | Windows PowerShell 5.1.26100 | 461 items (447 in the catalog, 14 found at start-up): 219 done, 242 skipped, 8.75 GB, 0 errors, no fix notes; `rep.wmi` "would run winmgmt /verifyrepository ..." | 49 s |
| the same, with `-NoRelaunch` | PowerShell 7.7.1 | 461 items: 212 done, 235 skipped, 14 failed with "Features on Demand could not be listed in this PowerShell 7 host: Class not registered" and the `dism-module` fix (W6), 8.75 GB | 299 s |
| the same, with `-NoRelaunch`, before the W6 fix | PowerShell 7.7.1 | 461 items: 212 done, 235 skipped, 14 failed as "Features on Demand need elevation" with the needs-admin fix | 295 s |
| `-Doctor` | Windows PowerShell 5.1.26100 | 0 problems, 2 warnings: no restore points, and the Secure Boot certificate update has not started | 13 s |
| `-Doctor`, with `-NoRelaunch` | PowerShell 7.7.1 | 0 problems, 1 warning: restore points "could not be listed" (Access is denied, W8), so the warning that none exist does not show | 143 s |
| `-BugReport` | Windows PowerShell 5.1.26100 | a folder with `BUG.md`, `environment.txt`, `doctor.txt`, the newest run's `fettle.log` and `report.json` (the PowerShell 7 analyze), `selftest.log`, `crash.log` (the 1.5.2 crash) and a zip of those seven. A scan of the folder and of the files inside the zip found none of the PC's user, computer or host names, its profile path (long or 8.3), the machine part of its SIDs, its OneDrive path, email addresses or IPv4 addresses; placeholders such as `<USERPROFILE>` stand in their place | 16 s |

The Safe and deep analyses ran on the first 1.5.3 build, before the review that added P2, the self-test's WMI check and the comment changes. The row marked "before the W6 fix" ran on the build before that fix (SHA-256 `e128f17a2493aeda82c708e67c79a1f634b2c8d7153d528096bf7c9e83d4de47`). Every other 1.5.3 row ran on the final file (SHA-256 `08a4bc6bd8ff4501b33c496979fe9082eb5bfe3f6aff605ab0b206bab6d1c5f8`). Between the two analyses of every item, the total fell from 10.03 GB to 8.75 GB because Delivery Optimization emptied most of its cache overnight (`sys.deliveryopt` fell from 1.56 to 0.13 GB); Fettle deleted nothing.

Across every step, the only changes that came from Fettle were its run folders (`fettle.log` and `report.json`), its self-test logs and the `runs` folder the self-test's doctor check creates; `PendingFileRenameOperations` did not change, and none of its other traces appeared. Under PowerShell 7, PowerShell itself also left a `%TEMP%\remoteIpMoProxy_ConfigDefender_*` folder: `Get-MpPreference` lives in a Windows PowerShell module, which PowerShell 7 loads through its compatibility layer and caches there. During one PowerShell 7 analysis, Windows Error Reporting removed 334 `TermReason` keys under `HKLM\SOFTWARE\Microsoft\Windows\Windows Error Reporting`, a second after its leak detector (RADAR) flagged the harness's own `python.exe`; Fettle has no code that touches that key, and the same analysis the day before removed none. During the last PowerShell 7 analysis another process, not Fettle, ran `Get-AppLockerPolicy -Effective` in Windows PowerShell (event 400 in the Windows PowerShell log), which created the empty folders `%SystemRoot%\System32\GroupPolicy\Machine` and `User` and a `remoteIpMoProxy_AppLocker_*` folder; Fettle calls no AppLocker cmdlet. The inventory does not cover event logs: Windows PowerShell's own `Microsoft-Windows-PowerShell/Operational` log records script block (4104) and error (4100) events while Fettle runs, as it does for other scripts. The development checks on 1.5.3: lint 0 errors and 0 warnings, static check 0 errors, audit unchanged from 1.5.2, and 214 of 215 mutants caught (W5). `-BugReport` added only its folder under `%LOCALAPPDATA%\Fettle\bugreports`. The doctor's restore point query started the Volume Shadow Copy service and the Microsoft Software Shadow Copy Provider, which start on demand; Volume Shadow Copy stopped again by itself. The same PC also runs another project's tests: during these steps they added a code-signing test certificate to the current user's store, which the inventories show and which is not Fettle's.

**Not run yet:** `-Run`, `-Restore`, the window and `-ExportCatalog`; the analyze of every item left out `exp.credentials` (listing stored credentials logs Security event 5379, and its C# is compiled), `sto.drivers.old` (`Get-WindowsDriver`) and `sto.restorepoints.*` (its query starts the Volume Shadow Copy service).

**Found while testing.** W6 is fixed in 1.5.3; the others are not. W8 was found by 1.5.3's `-Doctor`, after that fix.

| # | Finding | Effect |
|---|---|---|
| W1 | No CIM query sets `-OperationTimeoutSec`. | A hung WMI provider can stall `-Analyze` or a run with no message. |
| W2 | Some handlers read before their `$Analyze` check: `Get-WindowsDriver`, the stored credentials (logged as Security event 5379) and `Win32_ShadowCopy`, which starts the Volume Shadow Copy service. | They change nothing, but an analyze that includes them can be slow and starts that service. |
| W3 | The self-test's cleanup is not failure-safe: `Remove-TempDir` has no `try`, and errors in the final cleanup are swallowed. | A self-test that fails partway can leave `%TEMP%\fettle-*` folders or the `HKCU\Software\FettleTest-<guid>` key. |
| W4 | `Update-FettleDetection` runs at start-up outside any `try`. | A failure there stops Fettle with a crash log instead of a message. |
| W5 | The mutation suite expects a case-sensitive file system: on NTFS, `lm_literal_case_sensitive` survives. | 214 of 215 mutants are caught on Windows; the suite should run on Windows in every release. |
| W6 | Under PowerShell 7.7.1 (the `Microsoft.PowerShell` MSIX package) with `-NoRelaunch`, `Get-WindowsCapability -Online` fails after about two minutes with "Class not registered" (`COMException` 0x80040154); a probe outside Fettle gave the same after 132 s, while Windows PowerShell 5.1 listed 424 features in 7 s. Microsoft lists the Dism module as natively compatible with PowerShell 7 [VERIFIED: https://learn.microsoft.com/en-us/powershell/windows/module-compatibility]. 1.5.2's `Invoke-FettleCapability` then reported "Features on Demand need elevation" in an elevated session, with the needs-admin fix (the minor finding in section 9.9). | Fixed in 1.5.3. The 14 Features on Demand items still fail in that mode, now with "Features on Demand could not be listed in this PowerShell 7 host: Class not registered" and the fix from the new known issue `dism-module` (run in Windows PowerShell 5.1); under Windows PowerShell 5.1 a failed query gives its error without blaming the host. Without `-NoRelaunch`, Fettle restarts itself in Windows PowerShell 5.1, where the query works. The self-test checks both reasons and their fixes. **Solved in 1.14.1:** Fettle loads the module through Windows PowerShell there, and all 28 feature items work (section 9.28). |
| W7 | Under PowerShell 7.7.1 with `-NoRelaunch`, start-up took about 135 s longer than in Windows PowerShell 5.1: the installed-apps phase (`Get-FettleAppxOtherItems`) took 130 s, against 1 s, in both PowerShell 7 analyses of every item. | A slow start in that mode, with no log line until it ends. Without `-NoRelaunch`, Fettle runs in Windows PowerShell 5.1. |
| W8 | Under PowerShell 7.7.1 with `-NoRelaunch`, elevated, `Get-CimInstance` of the `SystemRestore` class in `root\default` fails with "Access is denied"; a probe outside Fettle gave the same, while Windows PowerShell 5.1 lists the class's instances. `-Doctor` then reports "Restore points could not be listed" as info, with a line break left at the end of the detail. | In that mode the doctor cannot warn that no restore point exists, and `-Run` makes its restore point through the same class (`CreateRestorePoint`), so that may fail too [INFERENCE: not run, because it changes the PC]. Without `-NoRelaunch`, Fettle runs in Windows PowerShell 5.1. |

### 9.11 Fettle 1.6.0: hardening removed

Fettle cleans, resets and debloats. On 2026-12-15 the owner decided that it does not harden Windows or judge its security posture (decision D10 in `docs/research/00-PLAN.md`), so 1.6.0 removes what 1.4 added for that:

- the `Security: hardening` category and its 12 items: `sec.autorun.off`, `sec.llmnr.off`, `sec.alwaysinstallelevated.remove`, `sec.wdigest.remove`, `sec.psscriptblocklogging.on`, `sec.cmdline.audit.on`, `sec.remoteassistance.off`, `sec.smbguest.off`, `sec.asr.drivers`, `sec.asr.wmi`, `sec.asr.lsass` and `sec.pua.on`;
- the `hardening` preset; `-Preset hardening` now stops with exit code 2 and lists the presets;
- `-Doctor`'s security posture and persistence checks (Secure Boot and its certificates, memory integrity, the vulnerable driver blocklist, LSA protection, Microsoft Defender, Windows Firewall, UAC, BitLocker, AlwaysInstallElevated, WDigest, Image File Execution Options, Winlogon, AppInit_DLLs and WMI event consumers) and their 13 known issues;
- what only those items used: WDigest's `UseLogonCredential` on the list of system values an item may write, and the `auditpol` command on the command allowlist.

What stays:

- the registry deny list and its corpus, which refuse any catalog value that weakens security, such as Defender exclusions or AlwaysInstallElevated (section 3);
- in `-Doctor`, the antivirus line, Controlled folder access and the performance checks, because they explain failures or say what cleaning helps;
- the undo. Items applied by 1.4 to 1.5.3 stay applied until undone, and `-Restore` on that run folder still undoes them. The list of system values an undo may put back keeps WDigest's `UseLogonCredential`, and the corpus case for that journal entry still passes. Command entries never had an undo: `auditpol` was not journaled.

**Results.**

| Check | Result |
|---|---|
| Catalog | 435 items in 14 categories; 59 known issues (30 verified, 6 inference, 23 Fettle's own checks) |
| `lint_catalog.py` | 0 errors, 0 warnings; 572/572 corpus cases |
| `ps_static_check.py`, `ps_audit.py` | 0 errors; 51 review notes, unchanged |
| `mutation_lint.py` | 214/215 (W5) |
| Parse | 0 errors in Windows PowerShell 5.1.26100 and PowerShell 7.7.1 |
| `-SelfTest` | 1040 passed, 0 failed, in Windows PowerShell 5.1 (39 s) and PowerShell 7.7.1 (32 s) |
| `-Doctor` | 0 problems and 1 warning (no restore points) in 15 s; under PowerShell 7.7.1 with `-NoRelaunch`, 0 warnings in 146 s (W7, W8) |
| `-List -All` | no hardening item |
| `-Analyze -Preset hardening` | stops with exit code 2: "unknown preset 'hardening'" |

The README's catalog chart was redrawn from the catalog.

### 9.12 Fettle 1.7.0: app history, phase 1

The owner asked about VLC and the other apps that keep a history of what was opened. Two research notes, `docs/research/11-app-history-editors-tools.md` and `12-app-history-media-docs.md`, looked at where 39 apps keep their history, what sits next to it, and how each app clears it. The owner then decided (D20 in `docs/research/00-PLAN.md`): build in two phases, phase 1 with the actions Fettle already has and phase 2 with in-place edits of settings files; test with fixtures now and install real apps on the test PC later, each time with the owner's OK; and warn before a winapp2 rule deletes unsaved work or bookmarks.

**New items.** Eleven items in Applications, each in a group named after its app, all off by default and in no preset. The items are the group's sections; an app gains more as later phases add them.

| Item | What goes | What stays |
|---|---|---|
| `app.7zip.history` | The File Manager's folder history, copy destinations and last panel folders; archive names and extraction folders typed in its dialogs | Folder shortcuts (favorites), settings |
| `app.winrar.history` | Recent archives; remembered dialog entries | Settings. INI mode is not covered |
| `app.putty.history` | The recent sessions record behind its jump list | Saved sessions, host keys |
| `app.winscp.history` | Input box history, jump list records, the remote folder cache | Saved sites, host keys, settings. INI mode is not covered |
| `app.filezilla.recent` | Quickconnect history, with any password saved only there (moderate, dataloss) | Sites, bookmarks, the queue, settings |
| `app.everything.history` | Search history and run counts | Bookmarks, filters, settings, the index |
| `app.mpchc.history` | Recent files and playlists with their resume positions; recent dub files | Favorites, the saved playlist, settings |
| `app.mpcbe.history` | The history file with resume positions; last dialog folders | Favorites, playlists, saved logins, settings |
| `app.gimp.history` | Action search history, for each version | Document History (a file shared with other apps), settings, resources |
| `app.jetbrains.recent` | Recent projects, with the project groups made on the Welcome screen (moderate) | Projects, settings, Local History |
| `app.acrobat.recent` | Recent files and folders and their thumbnails, for DC, 2020, 2017, 2015 and 11.0 | Settings, remembered views. Whether starred files keep their star is not yet checked |

None of these apps is installed on the test PC. Every location comes from vendor source code or documentation, or for WinRAR and parts of Acrobat from community reports, and each item's notes say which and that it is not yet checked against a real install.

**Never closing the app.** These apps write their lists back when they exit, and some hold unsaved work, so asking them to close and ending them 2 seconds later is not safe there. A new optional item field, `closePolicy` with the value `skip`, makes Fettle skip the item while one of its `closeApps` programs runs, even with `-CloseApps`, and keeps `-CloseLockingApps` from closing the programs that hold its files. `-Analyze` says the run will wait. The lint requires it on every app history item.

**Not offered.**

- Phase 2, needing an in-place edit with a backup for `-Restore`: VLC 3, Notepad++, LibreOffice, Audacity, IrfanView, XnView MP, Total Commander, the INI modes of WinRAR, WinSCP and MPC-HC, the Store Notepad and Paint (their recent lists sit in private registry hives), HandBrake and GIMP's Document History. Fettle 1.8.0 added most of them (9.13).
- Refused: history in SQLite (VS Code, the Store Media Player, VLC 4, foobar2000); Photos, whose database is the user's albums and people; pins or favorites in the same records (SumatraPDF, PDF-XChange, Foxit); unsaved work in the same file (Sublime Text); formats Fettle cannot edit safely (Visual Studio, PeaZip). Section 6 lists them.
- Not established: PotPlayer, AIMP and Bandizip. Paint.NET waits until its value names are seen on a real install. OBS Studio keeps no history.

**winapp2 rules and unsaved work.** The research read winapp2 entries that delete Notepad's unsaved tabs, Snipping Tool captures, Notepad++ backups and its session, Sublime Text sessions and backups, Visual Studio AutoRecover files, mRemoteNG connection backups, Everything's bookmarks and filters (the entry deletes every `.csv`), VS Code's backups, local history and state, the Store Media Player's library, the Photos database, XnView MP's catalog, OBS Studio's browser sign-ins, foobar2000's autobackups and play counts, and LibreOffice's backup copies. The owner first chose to refuse them, then to allow them with a warning. `$script:FettleWinapp2DataWarn` lists them, 30 folder and file patterns with what each loses; foobar2000's file names come only from winapp2, which Fettle does not copy, so its whole profile folder counts.

- **At import**, `Get-FettleWinapp2DataReach` compares each file rule with the list. It leans towards a match: paths are compared in one spelling (`%AppData%` and `%UserProfile%\AppData\Roaming` are the same folder), and two wildcard patterns differ only when their fixed starts or ends disagree. A rule that can reach the list is imported as high risk with the `dataloss` flag, and its notes name what it loses, so the window's run confirmation and the console's prompt name it.
- **In a run**, such a rule deletes those files like any other and names each kind lost once ("loses data (Notepad unsaved tabs): ..."). A rule the import did not mark is refused them, counted and named, and the known issue `winapp2-app-data` explains it, so nothing on the list goes without a warning.
- Catalog items are not affected. It was tested with synthetic entries; a real `winapp2.ini` was not downloaded.

**Known and left as they are, by the owner's decision.** `sys.temp.appx` (on by default) deletes the `TempState` files of Store apps older than the age limit (`-AgeHours`, 24 hours by default), which includes Snipping Tool's `TempState\Snips` and `TempState\Recordings`; Microsoft Q&A answers point users there to recover recordings that were never saved [COMMUNITY: Microsoft Q&A, cited in research note 11]. Removing the Store Notepad (`bloat.ms.windowsnotepad`) also removes its unsaved tabs [INFERENCE: research note 11].

**Results.**

| Check | Result |
|---|---|
| Catalog | 446 items in 14 categories; 60 known issues (30 verified, 6 inference, 24 Fettle's own checks) |
| `lint_catalog.py` | 0 errors, 0 warnings; 648/648 corpus cases, 75 of them app history fixture entries |
| `ps_static_check.py`, `ps_audit.py` | 0 errors; 51 review notes, unchanged |
| `mutation_lint.py` | 220/221 (W5) |
| Parse | 0 errors in Windows PowerShell 5.1.26100 and PowerShell 7.7.1 |
| `-SelfTest` | 1136 passed, 0 failed, in Windows PowerShell 5.1 (39 s) and PowerShell 7.7.1 (28 s). Copies with a planted bug fail: one that never marks a winapp2 rule 11 checks, one that refuses marked rules 2, one that lets unmarked rules through 4, one that ignores `closePolicy` 13 |
| `-Analyze -Include 'app.*.history,app.*.recent'` | the 11 items, each skipped as not installed |
| `-List -All` | 464 items, including the 11 |
| `-Run -Force -CloseApps` on a throwaway catalog item whose app was a `ping` the test started | with `closePolicy` skip: skipped ("PING is running (close it first; Fettle never closes it for this item)"), `ping` still running, the file kept. Without it: `ping` closed and the file deleted, as before |

The README's catalog chart was redrawn from the catalog.

### 9.13 Fettle 1.8.0: app history, phase 2

Phase 2 of D20 covers apps that keep their history inside their own settings file, where deleting the file would lose the settings too. Four new action types edit such a file in place and remove only the history entries. The owner's phase 1 decisions stand: the items are off by default and in no preset, each app has its own group, Fettle never closes the app, and the fixtures stand in for apps that are not installed.

**New action types.**

| Type | What it removes | What makes it refuse the file |
|---|---|---|
| `inisection` | In an INI file: a section's entries (`clearSection`, the header and comments stay), a whole section (`removeSection`) or named keys (`removeKeys`). Section and key names compare without case, as the Windows profile functions do; a trailing `*` matches named sections by prefix, and `''` is the lines before the first section | A line that is not blank, a comment, a `[section]` header or `key=value` (`layout`); a target section that appears twice (`duplicate-section`); a target section holding a key listed in `refuseKeys` (`refuse-key`, for Total Commander's `RedirectSection`) |
| `xmlnode` | In an XML file: elements (`removeElement`) or an attribute's value (`clearAttribute`), chosen by a restricted path: child steps from the root element, with at most two conditions per step (`@a='x'`, `starts-with(@a,'x')`, `p/q/@a='x'`, `p/q='x'`). With `keepIf`, an edit that would take an element matching it is skipped as a whole and its `keepNote` tells the user what to do instead | A DTD, anything .NET's parser rejects, another root element (`root`), a default namespace, a prefix the root does not declare, a path outside the grammar (`bad-select`) |
| `jsonkey` | In a JSON file: top-level string values, emptied to `""` so the app reads its default | Anything that is not strict JSON (RFC 8259, nesting up to 64), a top level that is not an object, a duplicate key, a target that is not a string |
| `apphive` | In a packaged app's private registry hive (`Settings\settings.dat`): named values (`values`) or a key (`delete`), through `RegLoadAppKey` | A hive that cannot be loaded (`cannot-load`). While the app runs it holds the hive loaded, which reads as in use |

**Rules every in-place edit follows.**

- The item names its app in `closeApps` with `closePolicy` skip, so it never runs while the app does; the lint enforces it. The path is one file under `%APPDATA%` or `%LOCALAPPDATA%` of the account Fettle runs as: no wildcard, no other profile, and a path that leaves the profile is refused (`outside-profile`). A missing file is nothing to do; Fettle never creates or deletes the file.
- The file must be UTF-8, with or without a byte order mark, or UTF-16LE with one; anything else, NUL characters or invalid bytes refuse it (`encoding`, `binary`). It is written back in the same encoding with the same mark, and only the removed characters change: line endings, comments, spacing and every other byte stay. An XML edit cuts each element's own characters out of the text, with its line when nothing else shares it; Fettle finds them with its own tokenizer, checks them against .NET's parse of the same text, and never writes the document out again from the parse.
- A run opens the file with no sharing and keeps it open until it has written it, and writes through that same handle after checking where the handle really leads (`GetFinalPathNameByHandle`). Neither the app nor a link swapped in on the way can step in between. This replaces research note 11's design, which wrote a temporary file and swapped it in with `ReplaceFile`: a swap by name leaves a moment between the check and the swap, and it changes the file's identity. The cost is that a power cut in the middle of the write could leave a partial file; the backup covers it.
- Before the write, the bytes read go to `<run folder>\appfiles` with their SHA-256 and an `appfile` journal entry. After it, the file is read back through the same handle and the edit runs again on what was read, which must find nothing; otherwise the original bytes go back and the item reports an error.
- `-Analyze` opens the file shared, so it never gets in an app's way, and reports counts only ("config.xml: 8 entries"), never the entries: they are private paths, host names and search terms.
- A file another program holds open is "in use: config.xml (close the app and run the item again)", counted as locked and never queued for a restart (known issue `app-file-in-use`). A refusal is "refused <reason>: <path>"; nothing in that file changed (known issue `app-file-left`).
- `apphive` counts, and `-Analyze` looks, in a private copy of the hive and its `.LOG1` and `.LOG2` in `%TEMP%`, so the app's own hive is opened only to change it. A run backs up all three files, journals them, loads the hive alone (`REG_PROCESS_APPKEY`) and only deletes: packaged settings values carry value types of their own, which Fettle never writes.
- `-Restore` writes an `appfile` entry back only to a file that the embedded catalog's in-place edits name for that item, expanded for your profile (`Get-FettleAppFileAllowList`), from a backup whose SHA-256 matches, through an exclusive handle after the same final-path check. A file that is gone is created again. Edits made by a catalog passed with `-CatalogPath` are not undone automatically; their backups stay in the run folder.

**New and changed items.**

| Item | File | What goes | What stays | Evidence |
|---|---|---|---|---|
| `app.vlc.history` | `vlc-qt-interface.ini` | Recent media, with their resume positions; the last network address; the last folder of the file dialog | Playlists, preferences, the window layout | verified |
| `app.notepadpp.history` | `config.xml` | Recent files; Find, Replace, Filter and Directory history; the last folder of the open dialog | Sessions, settings, themes. A configuration next to `notepad++.exe` or in a cloud folder is not covered | verified |
| `app.libreoffice.history` | `registrymodifications.xcu`, `fontnameboxmruentries` | Recent documents with their Start Center thumbnails; the file dialogs' last folders; recent fonts. With a pinned document the list stays, and Fettle says so | Settings, autocorrect, templates | verified |
| `app.audacity.history` | `audacity.cfg` | Recent files; the last open, save, import and export folders | Preferences | verified |
| `app.irfanview.history` | `i_view64.ini`, `i_view32.ini` | Recent files and recent folders | Settings. An INI next to the program is not covered | community |
| `app.xnviewmp.history` | `xnview.ini` | Recent files, folder history, the last file, recent searches, the last save folder | Settings, the catalog, favorites | community |
| `app.totalcmd.history` | `wincmd.ini` | Left and right folder history, command line history, remembered search names, folders and texts | The hotlist, buttons, settings. A section moved to another file is refused | community |
| `app.handbrake.history` | `settings.json` (release and nightly) | The last source and destination folders, emptied so HandBrake reads its defaults | Presets, the queue, the default destination | verified |
| `app.notepad.recent` | `Settings\settings.dat` (`LocalState`) | The File > Recent list | Tabs, settings, the setting that turns the list on | community |

`app.gimp.history` also removes the images in GIMP's Document History, which GTK keeps in `%LOCALAPPDATA%\recently-used.xbel` together with other GTK apps' lists; an image that another GTK app also opened leaves that app's list too. `app.winscp.history` also covers `%APPDATA%\WinSCP.ini`, with section names inferred from the registry layout that WinSCP's documentation describes.

**Measured on the test PC.** The Store Notepad (11.2609) was installed and not running. A copy of its `Settings\settings.dat` loads with `RegLoadAppKey`, read only, and holds `LocalState` and `RoamingState`, both empty; the value name `RecentFiles` comes from a community write-up. A copy of `SystemAppData\Helium\User.dat`, where Paint and Notepad keep their file dialog history, refused every access mask (error 5), so Paint's recent list stays out of reach. None of the other apps is installed.

**Not offered.** Paint (above); WinRAR's and MPC-HC's INI modes, whose layout was not seen; Paint.NET, still waiting for its value names; the refusals in 9.12 and section 6.

**Results.**

| Check | Result |
|---|---|
| Catalog | 455 items in 14 categories; 62 known issues (30 verified, 6 inference, 26 Fettle's own checks) |
| `lint_catalog.py` | 0 errors, 0 warnings; 753/753 corpus cases |
| `ps_static_check.py`, `ps_audit.py` | 0 errors; 51 review notes, unchanged |
| `mutation_lint.py` | 242/243 (W5) |
| Parse | 0 errors in Windows PowerShell 5.1.26100 and PowerShell 7.7.1 |
| `-SelfTest` | 1389 passed, 0 failed, in Windows PowerShell 5.1 (50 s) and PowerShell 7.7.1 (29 s); the winapp2 parity section is skipped without a winapp2.ini, as before. For every fixture, `-Analyze` changes nothing, a run leaves exactly the expected bytes in the same encoding, a second run finds nothing, and the undo puts the original back; the Notepad fixture is a real app hive made with `RegLoadAppKey`. A file in ANSI, a line that is not a key, a read-only file and a path outside the profile are refused unchanged; a file another handle holds is left in use, while `-Analyze` still reads it |
| Engine mutants | Six copies with a planted bug each fail `-SelfTest`: an encoding guessed instead of refused (5 checks), any app file restorable (4), `keepIf` ignored (2), no check for a path outside the profile (1), the file shared while it is written (3), the undo skipping app files (12). The shared-file copy first passed: the test's other program held the file with write access and let others only read, which blocks a run that shares the file as surely as one that does not. It now holds the file to read and lets others write, so only a run that holds the file alone is left in use |
| `-Analyze -Include 'app.*.history,app.*.recent'` | 21 items: 20 skipped as not installed, `app.notepad.recent` nothing to do (its list is empty); no temporary hive folder left behind |
| `-List -All` | 473 items (455 in the catalog, 18 found at start-up), including the 9 new ones |

The README's catalog chart was redrawn from the catalog.

### 9.14 Fettle 1.8.1: the window opens

The window ran on Windows for the first time on the test PC, to capture the README's screenshots, and stopped before it opened: "Cannot convert value "System.Management.Automation.PSCustomObject" to type "System.Management.Automation.SwitchParameter"", at `$script:Gui = [pscustomobject]@{` in `Show-FettleGui`. The script's `-Gui` switch is a variable in script scope, so `$script:Gui` was that `[switch]`, and it keeps its type: storing the window's state in it fails the cast. The line dates from 1.5.2, so the window had never opened in any version. The static checks run without PowerShell, and `-SelfTest` does not build the window.

**Fix.** The window's state lives in `$script:FettleGui`; the 34 uses were renamed, and nothing else in the engine changed. New static rule P3: no assignment, with any assignment operator and in any case, to `$script:` followed by the name of one of the script's parameters. On the 1.8.0 file it reports exactly line 10053; a new mutant puts that assignment back and is caught. `-Gui` was the only parameter reassigned this way.

**What ran in the window.** Windows PowerShell 5.1, elevated, driven through UI Automation:
- It opened with 222 of 473 items applying and the Safe cleanup preset's 12 items selected.
- Filter, expanding and selecting items, and "Show items that do not apply here" (all 473 items, 251 greyed with their reason) all worked.
- Analyze (dry run) covered 12 items, would free 4.38 GB, and reported no errors. Each item's result showed in the tree and the details pane.
- Closing the window ended the process.
- Not tried: Run selected, Undo a previous run, Report a bug, Restart as administrator, Select preset, Re-check this PC.

**Found on the way, not changed in 1.8.1.**
- "Show items that do not apply here" and the tree's checkboxes act on `Click`, which a mouse click and the space bar raise but UI Automation's Toggle does not. A tool that toggles them through UI Automation, such as a screen reader's default action, changes the box without changing the tree or the selection; the screenshots rebuilt the tree by changing the filter instead. Moving them to `Checked` and `Unchecked` needs care, because the tree sets its boxes from code each time it is rebuilt. Fixed in 1.8.2 (section 9.15).
- Started from PowerShell 7.7.1 with `Start-Process`, Windows PowerShell 5.1 inherited PowerShell 7's `PSModulePath`, loaded PowerShell 7's `Microsoft.PowerShell.Utility`, and found no `Get-FileHash`, so a crash log's SHA-256 line came out empty. Started with a direct call, the way Fettle relaunches itself from PowerShell 7, `-Doctor` and `-SelfTest` printed the hash.

**Screenshots.** The README's two window images were previews rendered on Linux from the XAML; they are now captures of Fettle's own window (PrintWindow), joined by the app history view, a dry run and the `-Doctor` output. The README's warning that only part of Fettle had run on Windows was removed at the owner's request; sections 9.10 to 9.14 record what has run.

**Results.**

| Check | Result |
|---|---|
| `lint_catalog.py` | 0 errors, 0 warnings; 753/753 corpus cases |
| `ps_static_check.py`, `ps_audit.py` | 0 errors; 51 review notes, unchanged |
| `mutation_lint.py` | 243/244 (W5) |
| Parse | 0 errors in Windows PowerShell 5.1.26100 and PowerShell 7.7.1 |
| `-SelfTest` | 1389 passed, 0 failed, in both; the winapp2 parity section skipped, as before |
| The window | as above |

### 9.15 Fettle 1.8.2: the checkboxes answer a screen reader

Section 9.14 found that "Show items that do not apply here" and the tree's checkboxes acted on `Click`. A mouse click and the space bar raise `Click`; a UI Automation Toggle, which is what a screen reader's default action and other assistive tools use, raises only `Checked` and `Unchecked`. Toggled that way, a box changed and nothing else did: the tree was not rebuilt and the selection did not change.

**Fix.**
- "Show items that do not apply here" rebuilds the tree on `Checked` and `Unchecked`.
- Each category, group and item checkbox selects or deselects its items on `Checked` and `Unchecked` (`Register-FettleTreeCheck`).
- The tree sets its own boxes from the selection after every change and every rebuild. Those changes now run with `$script:FettleGui.Syncing` set, and the handlers ignore them, so a box Fettle sets does not act as if someone had changed it.
- New static rule P4: no `Click` handler on a checkbox. It knows the XAML's `CheckBox` names, variables given a new `Windows.Controls.CheckBox`, and variables named `cb...` or `chk...`. On the 1.8.1 file it reports the three `Click` handlers; two new static mutants put one back and are caught.

**Self-test.** Five new checks, in both PowerShell versions, build a group header and two made-up items with Fettle's own functions and toggle their boxes through UI Automation (`IToggleProvider.Toggle`): an item, a partly selected group, a clear group, an item again. Each checks the selection, the item and group boxes and the "selected" count. Against a copy with the `Click` handler back, all five fail.

**In the window**, on the test PC, in Windows PowerShell 5.1, elevated, using only UI Automation Toggle (no mouse, no keys):

| Step | Result |
|---|---|
| Start | 12 selected (the Safe preset); 222 of 473 items apply |
| "Show items that do not apply here" on, then off | the tree shows all 473 items, then 222 again |
| "Temp folders of all user profiles" on, then off | 13 selected, the Temporary files box checked; 12 selected, partly checked |
| Temporary files box, partly checked, toggled | clear: its 4 selected items deselected, 8 selected |
| Toggled again | checked: all 5 of its items selected, 13 selected |

Nothing was run; the window was closed.

**Results.**

| Check | Result |
|---|---|
| `lint_catalog.py` | 0 errors, 0 warnings; 753/753 corpus cases |
| `ps_static_check.py`, `ps_audit.py` | 0 errors; 51 review notes, unchanged |
| `mutation_lint.py` | 245/246 (W5) |
| Parse | 0 errors in Windows PowerShell 5.1.26100 and PowerShell 7.7.1 |
| `-SelfTest` | 1394 passed, 0 failed, in both; the winapp2 parity section skipped, as before |

### 9.16 Fettle 1.8.3: app history on real apps

Sections 9.12 and 9.13 built the app history items from source code, documentation and fixtures, with none of the apps installed. With the owner's go-ahead, the test PC (Windows 11 Enterprise, build 26300) then got 15 apps from winget, each a silent machine-wide install: 7-Zip 26.06, VLC 3.0.24, Notepad++ 8.9.9.1, WinRAR 7.23 (evaluation), PuTTY 0.85, WinSCP 6.7.2, Everything 1.4.1.1032, IrfanView 4.76, MPC-HC 2.8.6, MPC-BE 1.9.3, Audacity 4.0.2, HandBrake 1.11.2, XnView MP 1.12.3, GIMP 3.2.8 and LibreOffice 26.8.3. The Store Notepad (11.2609) was already there.

**How each app was tested.** A script used the app the way a person would, so that the app wrote its own history: it opened a test file (a sound, an image, a text, an RTF document or an archive, all in one test folder), played or showed it, and closed the app through its window. Then `-Analyze` and `-Run` of the app's item alone, a look at the history and at the file's shape (sections, keys and bytes; the XML and JSON still parse), a restart of the app, a normal close and a last look. Afterwards, every file under `%APPDATA%` and `%LOCALAPPDATA%` changed that day was searched for the test folder's name.

**Results.**

| App | History the app wrote | After the run | Restart |
|---|---|---|---|
| VLC 3.0.24 | `[RecentsMRL]` and the file dialog's folder in `vlc-qt-interface.ini` | gone; 4 sections and 13 keys became 3 and 10, the window geometry stayed | normal, empty list |
| 7-Zip 26.06 | `FolderHistory`, `PanelPath0`, `PanelPath1` | gone | normal; the values written again, empty |
| Notepad++ 8.9.9.1 | the file, in `config.xml`'s `History`, once its tab was closed before exit | gone; the XML parses (68 elements, then 67) | normal, empty list |
| WinRAR 7.23 | `ArcHistory`; `General\LastFolder` | `ArcHistory` gone; `LastFolder` left (changed in 1.8.3) | normal; it opened the test folder again |
| PuTTY 0.85 | `Recent sessions` under `Jumplist`, after a saved session was opened with `-load` | gone; the saved session stayed | normal |
| IrfanView 4.76 | `[RecentFiles]`; `[Open] OpenDir` | the 15 recent file keys gone; `OpenDir` left (changed in 1.8.3) | normal |
| MPC-HC 2.8.6 | `MediaHistory`, after a 30-second clip played (a 2-second clip left none); `default.mpcpl` | `MediaHistory` gone; `default.mpcpl` left (changed in 1.8.3) | normal |
| MPC-BE 1.9.3 | `history.mpc_lst`; `Default.mpcpl` | the history and the three folder values gone; `Default.mpcpl` left (changed in 1.8.3) | normal |
| XnView MP 1.12.3 | `[Start] RecentFiles` in `xnview.ini` | gone (518 keys, then 516) | normal |
| GIMP 3.2.8 | its entry in `recently-used.xbel`; `action-history` | both gone | normal (it took 57 seconds to open an image) |
| LibreOffice 26.8.3 | two history entries in `registrymodifications.xcu` | gone (460 items, then 458; it parses) | normal; no history written back |
| Store Notepad 11.2609 | `RecentFiles` in its app hive, once a file opened from File > Open had its tab closed; a file opened from the command line was not listed | gone; the other 8 values stayed | normal, empty list |
| Audacity 4.0.2 | `recent_files.json`; `paths\lastSavedProjectsPath` in `Audacity4.ini`, once a project was saved | not covered: the item knew only Audacity 3's `audacity.cfg` (changed in 1.8.3) | |

Three apps got their history written in their own format, because the script could not make them write it:

| App | Why | Entries | Result |
|---|---|---|---|
| WinSCP 6.7.2 | real history needs a server | `History`, `HistoryParams`, `CDCache` and the `JumpList` value, in its registry layout | gone; the 173 `Interface` values stayed; WinSCP started and closed normally |
| HandBrake 1.11.2 | a question about update checks at start, which the script could not answer, kept it from its file dialog | `mruFileScanMru` and `mruFileSaveMru` in `settings.json` | emptied; 86 keys, the file parses; HandBrake started normally |
| Everything 1.4.1.1032 | its search history is off by default, and opening a result from the script did not run it | `Run History.csv` | gone; `Everything.ini` stayed |

Not installed, with files and keys written in each app's layout and removed afterwards: Total Commander (its start screen asks for a numbered button to be pressed, which the script does not do), FileZilla (not in winget), Adobe Acrobat Reader (its licence has to be accepted in the app), a JetBrains IDE (about 1 GB) and Microsoft Office. Each item removed what it should and kept the rest. A `wincmd.ini` whose `[LeftHistory]` holds `RedirectSection` was refused and left unchanged. pip 26.2.2's download cache (`app.dev.pip`) lost its 15 files (2.6 MB), and pip still worked.

**While the app runs.** With VLC open, `-Analyze` reported the item done, with the note "vlc is running; a run skips this item until you close it" in `report.json`, and `-Run` skipped it ("vlc is running (close it first; Fettle never closes it for this item)") and left VLC running. LibreOffice was skipped the same way.

**Left on purpose.**

- Notepad++'s `session.xml` and the Store Notepad's `TabState`: a file still open when the app closes is reopened from there, and both also hold unsaved tabs.
- Audacity 4's `[ActiveProjects]` in `Audacity4.ini`: the projects to recover after a crash. Audacity 4's logs also name the files it opened.
- XnView MP's `XnView.db`: its catalog, which records the files it showed, and also holds ratings and tags.
- The Store Notepad keeps its Open dialog's history in its package hive (`SystemAppData\Helium\User.dat`), which `exp.dialogmru` does not reach (9.13).

**Windows' own traces.** The tests also left Windows' Recent items, jump lists and Open and Save dialog history, and a GIMP thumbnail: GTK keeps thumbnails in `INetCache\thumbnails` on Windows. `-Analyze` of `exp.recentdocs` (12 files, 19 values), `exp.jumplists` (22 files), `exp.dialogmru` (6 values) and `sys.inetcache` (5 files) found them. They were not run: they would clear the test account's real history.

**Changes in 1.8.3.**

- `app.audacity.history` covers Audacity 4: it deletes `%LOCALAPPDATA%\Audacity\Audacity4\recent_files.json`, removes `paths\lastSavedProjectsPath` from `[application]` in `%APPDATA%\Audacity\Audacity4.ini`, and also waits for `Audacity4.exe` to close. Audacity 4 has no `recent_files.json` until a project is saved, so a missing one is a state it knows. The file name was also found in the program itself; the Open recent list is in Audacity 4's manual.
- `app.winrar.history` removes `HKCU\Software\WinRAR\General\LastFolder`, the folder WinRAR opens at start. The other values in `General` stay.
- `app.irfanview.history` removes `[Open] OpenDir`, the folder its Open dialog starts in.
- `app.mpchc.history` and `app.mpcbe.history` delete the playlist the player saves when it closes and shows again at start (`default.mpcpl`, `Default.mpcpl`), which lists what was last played. The 1.7.0 fixtures kept it as "the saved playlist"; the owner chose to clear it, and the descriptions say so. A playlist saved anywhere else stays.
- A refusal for `refuse-key` has its own known issue, `app-file-history-elsewhere`: nothing is wrong, the app keeps that history in another file. It used to fall under `app-file-left`, whose fix suggests a bug report.
- The notes of the items checked here name the version and this section. Audacity 3, Total Commander, FileZilla, Acrobat and the JetBrains IDEs are still not checked against real installs.

**After the change**, on the same apps, with the first round's history still there:

| Item | Before | After the run | Restart and close |
|---|---|---|---|
| WinRAR | `LastFolder` held the test folder | gone; one value left in `General` | WinRAR started in its working folder and saved that as `LastFolder` |
| IrfanView | `[Open] OpenDir` held the test folder | gone, the header stayed (882 bytes, then 800) | normal; not written again |
| MPC-HC | `default.mpcpl` listed the test sound | gone | an empty playlist (16 bytes) written at exit |
| MPC-BE | `Default.mpcpl` listed it | gone | an empty playlist (40 bytes) written at exit |
| Audacity 4 | `recent_files.json` listed the saved project; `lastSavedProjectsPath` held its folder | both gone; the three `[ActiveProjects]` entries stayed (800 bytes, then 740) | the Home tab's recent projects empty; neither written again |

**Results.**

| Check | Result |
|---|---|
| Catalog | 455 items in 14 categories; 63 known issues (30 verified, 6 inference, 27 Fettle's own checks) |
| `lint_catalog.py` | 0 errors, 0 warnings; 761/761 corpus cases |
| `ps_static_check.py`, `ps_audit.py` | 0 errors; 51 review notes, unchanged |
| `mutation_lint.py` | 245/246 (W5) |
| Parse | 0 errors in Windows PowerShell 5.1.26100 and PowerShell 7.7.1 |
| `-SelfTest` | 1401 passed, 0 failed, in both; the winapp2 parity section skipped, as before |

Not tested: the Teams, OneDrive, npm, NuGet and Go items, and the window's Run, Undo and Bug report buttons.

### 9.17 Fettle 1.9.0: sections, Select all, themes, Settings, About and community rules

The owner asked for the window's items to be split between temp file cleanup and OS cleanup, such as service removal and app uninstalls, and for a way to select everything, or everything under a higher level.

**Changes.**

- The tree has a new top level of two sections. **File cleanup** holds System cleanup, Windows Update & servicing, Logs, dumps & diagnostics, Privacy: Explorer & shell, Browsers and Applications (and, until the third request gave them a section of their own, the winapp2 rules). **OS cleanup** holds Network, Repair & reset, Storage & optimization, Wipe, the four Debloat categories and Startup apps. A section's box selects or clears everything under it that applies to this PC, within Max risk and the filter, as a category's or a group's box does, and shows a partial selection the same way. A note in grey beside each section says what it holds. Sections stay open; categories open as before.
- No category is split. Network and Storage & optimization also hold cleaning items (caches, Disk Cleanup handlers), and sit in OS cleanup with their resets and system settings (Winsock and TCP/IP resets, hibernation, restore points, CompactOS). Privacy: Explorer & shell holds five resets of the shell's state, and sits in File cleanup with the history it clears.
- **Select all**, beside **Clear selection**, selects every item the tree shows that applies to this PC, within Max risk and the filter. Items the tree does not show stay as they were. With Max risk at high, the default, that includes high-risk items; before a run, the confirmation still lists what cannot be undone.
- The catalog's new `sections` list (name, description, categories) says which categories each section holds. A category that no section lists goes last, under Other. A catalog without sections (from `-CatalogPath`) shows its categories at the top level, as before.
- The lint checks that every category, and those Fettle adds at run time (Startup apps; after the third request the eight winapp2 categories), sits in exactly one section, and that `Fettle.ps1` still adds them under those names. Three new catalog mutants break this: a category dropped, a category in two sections, an unknown name.
- `-SelfTest` checks that the window has the two sections and that every category, the run-time ones included, sits in one. It also checks a catalog without sections and one whose sections leave a category out; that a UI Automation toggle on a section's box selects and clears every item under it, through its groups; and that Select all selects the items shown and only those.
- The README's Quick start gives a one-line command. It downloads `Fettle.ps1` from `main` into `%LOCALAPPDATA%\Fettle`, checks it against `SHA256SUMS` and starts it. That folder is Fettle's own data folder, which no item cleans; a copy in `%TEMP%` would be emptied by Fettle's own temp item. Fettle has to run from a file, because it hashes itself and restarts itself as administrator, so piping it into `Invoke-Expression` would not work. The check catches a broken download; it does not prove who published the file, because both files come from the same place.

**Tested on the test PC**, without elevation (the session that made these images was not elevated, so the README's window images now show the banner):

- The one-line command, in Windows PowerShell 5.1 and PowerShell 7, with `-Doctor` added: the file matched `SHA256SUMS` and the doctor ran. Compared with another file, it warned and started nothing. The exact line opened the window.
- In the window: the two sections held 84 and 169 items. The OS cleanup box selected its 169 items and cleared them again. Select all selected 253 (84 and 169), and both section boxes then showed checked. With the filter "browser", Select all selected the 11 items shown.
- `ps_audit.py` has 50 review notes, one fewer: `Get-FettleSectionPlan` builds a `Categories` property as a `List[string]`, so the audit now knows that `$Catalog.Categories.Add(...)` in the winapp2 importer, also a `List[string]`, returns nothing.

**Second request.** The owner then asked for a theme and an About box, a tidier bottom of the window with the settings gathered, perhaps in a settings box, and new images for the README. The look comes from Palisade, the owner's hardening tool: its themes, its About box and the way it draws its logo. Nothing else does; Fettle still changes no security setting (section 9.11).

**Changes.**

- **Themes.** One table, `$script:FettleThemeTable`, names 33 colours (window, header, text, grey text, accent, the buttons, the selection, the four risk colours, the banner, the focus ring, the bars, splitters, scroll thumbs, the title bar's Close) in ten columns: Light, Graphite, Sand, Ocean, Midnight, Forest, Cyberpunk, Starship, Phosphor, and the Windows system colours that Contrast uses. The colours are Palisade's, except a darker selection in Midnight, Forest, Cyberpunk, Starship and Phosphor: Fettle's tree keeps its risk badges and grey status text on a selected row, and with Palisade's selections there the high-risk red fell to 3.4 to 1 or less. The windows name colours only by key (`{DynamicResource Fe.Text}` in XAML, `SetResourceReference` in code), so a theme picked in Settings shows at once, on every element, without rebuilding the tree. Every control the windows use has its own template, adapted from Palisade's: buttons, check boxes with the partial state, combo boxes, text boxes, scroll bars, the progress bar, group boxes, tooltips, splitters, and the tree and its rows.
- By default (`-Theme Auto`) Fettle follows Windows: Contrast when a Windows contrast theme is on, Graphite when the Windows app mode is dark (`AppsUseLightTheme` is 0; read, never written), Light otherwise. Contrast cannot be asked for, because its colours are Windows' own.
- In a dark theme the title bar is Fettle's own (WPF `WindowChrome`), with Minimize, Maximize and Close; a dialog has Close only. The window keeps the Windows frame for resizing, snapping and its shadow, and when maximized its content moves in by the part of the frame Windows puts off screen.
- **Logo.** A broom with a sparkle, drawn by `dev/logo.py` as one outline: path markup in `Fettle.ps1`, which the windows fill with a theme colour; a Windows icon in nine sizes (16 to 256 pixels) for the title bar, the taskbar and Alt+Tab; and `docs/images/logo.svg` for the README. As in Palisade, the icon is an .ico read by `IconBitmapDecoder`, because WPF's own conversion of a drawing to an icon can draw nothing in a disconnected Remote Desktop session.
- **Header and bottom bar.** The header holds the logo, the version, the item count and the Windows build, and the commands that are not about the selection: Settings, Undo a run..., Run folder, Report a bug... and About, each with an icon, a tooltip and a name for screen readers. The bottom bar holds only the status, the progress, and Analyze, Run selected and Cancel.
- **Settings** gathers the eight run options that filled the bottom row, in three groups (safety copies before a run; programs and files in use; files and apps), and the theme. OK copies them to the options of the next Analyze or Run; a file age that is not a whole number from 0 to 87600 keeps the dialog open and says why. Delete at restart stays locked without elevation. The options start from the command line switches each time the window opens, so a box cleared once does not stay cleared; only the theme is remembered, in `%LOCALAPPDATA%\Fettle\settings.json` (schema `fettle.settings/1`, the theme and nothing else, used only when it names a known theme). The Settings button's tooltip lists the current options.
- **About** shows the logo, the version, the copyright (TRUValue Information Security) and the licence, links to the project and its issues, and a text that can be selected and copied: the catalog (455 items, and apart from them the items the window found on this PC), the SHA-256 of `Fettle.ps1`, its path, the run and settings folders, PowerShell, Windows, elevation, the theme and the everyday command lines. Paths in the profile are written as `%LOCALAPPDATA%` and `%USERPROFILE%`, so the text names no user. `-About` prints the same text.
- `-Theme` applies to the window only, and Restart as administrator passes it on by its fixed name. The `files-in-use` fix and the message of an item skipped because its app is open now point at Settings.
- `dev/theme_check.py`, which `ps_static_check.py` runs: T1 the table is well formed; T2 the Contrast column holds Windows system colours; T3 42 pairs reach their WCAG 2.2 contrast in all nine themes, 4.5 to 1 for text (the risk colours on a selected row included) and 3 to 1 for icons, outlines, the focus ring, scroll thumbs and the progress bar; T4 every key the script uses is in the table and every name in the table is used; T5 the window code names no colour of its own; T6 `-Theme` offers exactly the themes of the table. The lowest text ratio is 4.50 to 1, the high-risk red on a selected row in Cyberpunk. `ps_static_check.py` also parses the main window, Settings and About as `Get-FettleWindowXaml` composes them, checks the names each one looks up, and checks that the logo lines are what `dev/logo.py` draws. Ten new static mutants plant a theme, logo or window defect.
- `ps_audit.py` knows that `Freeze`, `SetResourceReference` and `add_StateChanged` return nothing, so its review notes stay at 50.
- **Help fixed.** Checking the new help entries showed that `Get-Help .\Fettle.ps1` printed only the syntax line, in 1.8.3 too: the `#Requires -Version 5.1` line sat straight above `<#`, so PowerShell read it as part of the help comment and dropped the whole block. A blank line between them fixes it; `Get-Help` now lists the 33 parameters and 14 examples. A new static rule refuses a comment line straight above the help block (one new static mutant puts it back), and `-SelfTest` runs `Get-Help` on its own file.
- The self-test check that a path through a junction is not queued for restart failed once in five Windows PowerShell 5.1 runs on the test PC and passed in the rest. Its message now includes the value `QueueDeleteAtRestart` returned, so a repeat can be diagnosed.

**Tested on the test PC**, without elevation; this PC's Windows app mode is light:

- The window in Light and in Graphite, each with Settings and About. In Graphite the window and both dialogs had Fettle's own title bar, the dialogs with Close only.
- Settings in the running window: `abc` as the file age showed the reason and kept the dialog open. Then 48 and the Ocean theme, and OK: the status said the settings were saved, the tooltip listed 48 hours and Ocean, `settings.json` held Ocean, and the title bar went back to the one Windows draws. In Midnight, Maximize and Restore on Fettle's own title bar: maximized, the header and the bottom bar were whole.
- Each of the nine themes picked in Settings and the window captured (the README's theme gallery), then Cancel, which put Light back.
- `-About` in Windows PowerShell 5.1 and PowerShell 7; `-List -Theme Forest` refused with "-Theme only applies to the window"; `-Theme Classic` refused by the parameter itself; `-About -Doctor` refused as two modes.
- Analyze on the Safe cleanup preset, for the README's dry-run image: 12 items, 4.91 GB.

**Third request.** The owner asked what `winapp2.ini` does and whether Fettle should include it, then for an option in Settings that downloads it and turns it on, a box that shows or hides its rules, a clean way to group them, and a way to see every rule.

**Changes.**

- **Download.** Settings has a group "Community rules (winapp2.ini)": a box that shows or hides the rules, a line that says which copy is in use (downloaded on which date, its version and number of rules; the file given with `-Winapp2`; or none yet), **Download latest**, and a note on where the rules come from and their licence. Ticking the box with no copy downloads one when OK is pressed. The address is the winapp2 project's base file on GitHub (`Non-CCleaner/Winapp2.ini`), which its readme offers to cleaners other than CCleaner, with nothing removed or changed [VERIFIED: https://github.com/MoscaDotTo/Winapp2]. Fettle still does not bundle it: the file is CC BY-SA 4.0 and changes often.
- The download (`Save-FettleWinapp2Download`) uses HTTPS with TLS 1.2, the proxy Windows is set to use, no credentials, the user agent `Fettle/1.9.0` and a two-minute limit, and keeps the window responsive. It writes `winapp2.ini.download` first and replaces `%LOCALAPPDATA%\Fettle\winapp2.ini` in one step only when the new file is at most 32 MB, is text that starts as a winapp2.ini does (an error page starts with `<`), and holds exactly the number of entries its head states. Otherwise the copy that was there stays and the dialog says why. It is the only network request in `Fettle.ps1`: static rule N1 refuses a network call anywhere else, and an address that is not the project's over HTTPS.
- **Remembered.** `settings.json` gains `winapp2`, true or false (the schema stays `fettle.settings/1`). When it is true and the file is there, the window loads the rules after its own detection, with progress in the status line. `-Winapp2 <path>` wins over the downloaded copy, and Restart as administrator passes on the copy the window shows. With `-List`, `-Analyze`, `-Run` and `-ExportCatalog`, `-Winapp2` works as before; the window no longer imports the file before it is on screen. About and `-About` name the settings file's two settings and the downloaded file, with its date, version and number of rules, or "not downloaded".
- **Grouping.** The rules sit in a third section, Community rules, in eight categories: `winapp2: Web browsers`, `Applications`, `Internet`, `Multimedia`, `Utilities`, `Games`, `Windows` and `Other`, shown in the tree without the prefix. A rule's `Section=` decides first: a section that names a browser goes under Web browsers, grouped by the browser (`Google Chrome Web Browser` becomes the group Google Chrome); `Games` goes under Games; an email client or internet suite under Internet; any other named section (Adobe, Microsoft PowerToys) under Applications, grouped by that name. Otherwise `LangSecRef` gives the kind (3021 Applications, 3022 Internet, 3023 Multimedia, 3024 Utilities, 3025 Windows), and a rule with neither goes under Other. Rules without a group of their own sit straight under their category, and where more than 50 rows would sit in one place they are split by the first letter of their names (`#` for the rest). On the December 2026 file: Web browsers 1,226 rules in 62 browsers, Utilities 944, Applications 553 in four groups, Games 521, Multimedia 451, Internet 299 in three groups, Windows 74.
- **Every rule.** Only rules for apps found on this PC are listed, 113 of 4,068 on the test PC; Show items that do not apply here lists every one, greyed, with its reason. A winapp2 rule whose app is not found now says "not installed" instead of "checked when you analyze"; without elevation about 1,100 rules showed that way. To keep 4,500 items quick, a category or group is built the first time it opens, the filter is applied 300 ms after typing stops, and a rebuild asks each item once whether it applies. A row built after a run shows that run's result. The details pane names where an item sits as the tree does (`Community rules  >  Applications`), and its group only where the group is not named like its category.
- **Speed and a crash, both in 1.8.3 too.** With the December 2026 file, `-Winapp2` took 179 seconds to import in Windows PowerShell 5.1, and `-List -Winapp2` then stopped with "Illegal characters in path": one rule's `DetectFile` has `|` where `\` belongs (`%WinDir%|SIGVERIF.TXT`). A detection path with a character no path may hold now means the app is not found. The import was slow in layers: runtime fields added with `Add-Member`, the data-loss check (9.12) parsing its list for every rule and comparing every folder entry by entry, pipelines in the rule parser, `New-Object` in the path helpers, and the folder token map rebuilt for every path. Each is fixed: the token map is kept per profile in the context, and the data-loss list is parsed once, with each folder first matched against one regular expression (by its leading plain segments when it has a wildcard). The import now takes about 8 seconds in 5.1, and detection about 5.
- **Office's unsaved work.** Looking at the rules shown on the test PC, "Microsoft Office Unsaved Files" was low risk although it deletes `%AppData%\Microsoft\Word`, `Excel` and `PowerPoint` recursively and `%LocalAppData%\Microsoft\Office\UnsavedFiles`. The data-loss list (9.12) gains what those hold: the copies Recover Unsaved Documents opens and Word's `.asd` AutoRecover files [VERIFIED: https://learn.microsoft.com/en-us/troubleshoot/microsoft-365-apps/word/recover-lost-unsaved-corrupted-document], the files in PowerPoint's AutoRecover folder itself [VERIFIED: https://support.microsoft.com/en-US/PowerPoint/recover-your-powerpoint-files], and Excel's `.xar` AutoRecover files [COMMUNITY: https://learn.microsoft.com/en-us/answers/questions/5062278/can-i-delete-old-xar-files]. The rule is now high risk, loses data and names "Office unsaved files and AutoRecover copies". PowerPoint's subfolders are not on the list, so a rule's `PowerPoint\Sync\Temp` does not count, and neither does `%AppData%\Microsoft\Office|*.tmp`; `-SelfTest` checks all six folders. The Microsoft Office rule, already high risk and losing data for Visual Studio's AutoRecover files, now also names Office's: its folders `%LocalAppData%\Microsoft\Office\*` and `Office\*\BackstageInAppNavCache` could be `UnsavedFiles`, and the check counts a folder that could match as one that does (9.12). Those two keys delete only files named `OneNoteOfflineCache.onecache` and what is inside folders named `BackstageInAppNavCache`, so for this rule the warning says more than a run would do.
- **Package.** `dev/package.py` builds a release from a commit, not the working tree: `Fettle-<version>.zip` (`Fettle.ps1` byte for byte, `SHA256SUMS`, `LICENSE`, the README, CHANGELOG and REFERENCE, dated with the commit's time in a fixed order), its SHA-256, and `Fettle.ps1` and `SHA256SUMS` on their own. It refuses a commit whose `SHA256SUMS` does not match `Fettle.ps1`, whose `Fettle.ps1` lacks the byte order mark or has a line ending other than CRLF, or whose version is not the newest in the CHANGELOG. Built twice from the 1.8.3 commit, the zips were identical, and `sha256sum -c` passed on the zip and on `Fettle.ps1`; the four refusals were each tried. The README now starts with the one-line command.
- `dev/winapp2_profile.py` crashed on the December 2026 file at three rules whose `%Package` token has no closing `%`. The Python reference now refuses such a root as `bad-path`, as the engine does. The parity check compared the engine's empty entries (no rule left after the registry exclusions) with the profile's entries whose every rule the guardrails refuse, which are two different counts; the profile now reports both, and the check compares like with like.
- The lint knows the eight run-time categories and checks that `Fettle.ps1` still adds them under those names. `-SelfTest` checks where a rule goes, the tree labels, the letter groups and that they are built only when opened, the bad detection path, the cached token map, the data-loss check on eight folders, `settings.json`, the file check (a whole file, one cut short, a web page) and putting a checked download in place, over a copy and with none.

**Tested on the test PC**, without elevation:

- Settings with no copy said "Not downloaded yet". Ticking the box and pressing OK downloaded the file, checked it, imported it and checked which rules apply in 21 seconds; the header went from 475 to 4,543 items and the status said 113 of the 4,068 rules are for apps on this PC. Restarted, the window loaded the rules on its own.
- Download latest: the first try failed with "The path is not of a legal form", and the copy and the dialog stayed as they were. PowerShell had passed `$null` to `File.Replace` as an empty string. With `[NullString]::Value` the second try replaced the copy and ticked the box, and OK showed the rules.
- Show items that do not apply here listed 4,543 items, 4,177 of them greyed. Utilities opened on 27 letters, and each letter on its rules. Timed in one process without UI Automation: a rebuild with every rule shown takes about 1 second, opening Utilities 0.3 seconds and its letter A (172 rules) 0.45. Driven through UI Automation, each takes a few seconds longer.
- Unticking the box took the rules, their categories and their selection out of the window, and `settings.json` then held `"winapp2":false`.
- `-List -Winapp2` with the downloaded copy took 28 seconds: 366 of 4,543 items apply. With `-Category 'winapp2*'` it listed the 113 rules.
- The parity check against the downloaded file and its profile passed in both hosts.

Not tested for the third request: the download through a proxy or with no network (the failure path was seen once, above); a run of winapp2 rules; and Restart as administrator with the rules shown, which would need the UAC prompt answered.

**Results.**

| Check | Result |
|---|---|
| Catalog | 455 items in 14 categories and 3 sections; 63 known issues |
| `lint_catalog.py` | 0 errors, 0 warnings; 761/761 corpus cases |
| `ps_static_check.py`, `ps_audit.py` | 0 errors; 50 review notes |
| `theme_check.py` | 0 findings; 42 pairs in 9 themes, the lowest text pair 4.50 to 1 |
| `mutation_lint.py` | 261/262 (W5); the two new mutants are a download over `http` and a network call outside the download, both caught by N1 |
| Parse | 0 errors in Windows PowerShell 5.1.26100 and PowerShell 7.7.1 |
| `-SelfTest` | 1472 passed, 0 failed, in both (1409 after the first request, 1432 after the second), the winapp2 parity section skipped; with the downloaded file and its profile, 1477 passed and none skipped |

Not tested: a run of the new selections; the window's Run, Undo and Bug report buttons; a Windows contrast theme (the self-test checks the Contrast brushes); display scaling other than 100%; and Restart as administrator with a theme.

### 9.18 Fettle 1.10.0: space by category and the selection's total

The owner asked to see how much disk space each category uses, and a total of how much a run would save.

**Changes.**

- **Where a size comes from.** Fettle measures what an item would free with its own dry run, Analyze, so a size counts only what a run would delete: files older than the file age, outside the exclusions and within the guardrails. No second way of counting was added. Analyze can measure an item that has a `files` action or one of six handlers whose dry run counts bytes: Chromium, Firefox, the Delivery Optimization cache, the Recycle Bin, event logs and old driver packages (`Test-FettleSizable`). In the built-in catalog that is 109 of the 455 items, 48 of the 286 marked `perf: space`, and every winapp2 rule. The rest cannot be measured beforehand. Disk Cleanup works out its sizes only when it runs, and removing an app, a capability, a feature, OneDrive or shadow copies frees space that Fettle does not count. Those items show no size rather than a guess.
- **Measure space**, beside Re-check this PC, runs Analyze on every item the list shows that can be measured: it applies to this PC and is within Max risk and the filter. The selection does not change. Like Analyze, it changes nothing, writes its log and `report.json` in an `analyze` run folder, and stops at Cancel after the current item.
- **Headers.** Each section, category, group and letter group shows after its count what the measured items under it would free, in the theme's info blue (`Fe.Info`, which already reaches 4.5 to 1 in every theme). Its tooltip says how many of its items were measured. An item row opened after a measure shows "3.79 GB to free, as last measured".
- **The total.** The bottom bar, beside Analyze, shows what the selection would free: "3.86 GB to free"; "At least 3.86 GB to free" while a selected item is not measured yet or cannot be measured; "Space not measured yet" before a measure; and "Nothing to free" when the measured items found nothing. Its tooltip counts each kind. The run confirmation adds the total, "as last measured".
- **Keeping sizes current.** Analyze and Measure space keep the size of each measurable item that finished done or partial, and forget the size of one that was skipped or failed. A run forgets the sizes of the items it ran, and Measure space then finds what is left. A new file age in Settings clears every size, because it changes what counts. Sizes last until the window closes.
- **Command line and report.** After the summary, `-Analyze` logs "Space to free by category" and `-Run` "Space freed by category", for each category with something in it. `report.json` gains `categories`: each category's items and bytes, in catalog order.
- `-SelfTest` checks which items can be measured, and that the list of handlers is the list whose code counts bytes in a dry run. It also checks the space by category and the four wordings of the total. In the window it checks a header's size before and after a measure, the total as an app joins the selection, the row of an item opened after a measure, and that a run and a failed Analyze forget sizes.
- `ps_audit.py` reads a variable's type by its name across the file, so a `HashSet` named `$ids` in the new code made it report the `List` of the same name in `Add-FettleTreeItems` as a leak. The new variable has its own name, and the review notes stay at 50.
- The README's window images are captures of 1.10.0, with a new one of Measure space; the Settings image stays the 1.9.0 one, since the dialog has not changed. A capture showed a long status line running into the new total, so the total has a margin on its left too.

**Tested on the test PC**, without elevation:

- With the Safe cleanup preset selected, the bottom bar said "Space not measured yet". Measure space took about 22 seconds for 53 items and found 3.94 GB. File cleanup showed 3.93 GB: System cleanup 3.80 GB (Temporary files 3.80 GB, Caches 4.8 MB, Recycle Bin 0 B), Browsers 130.5 MB, Privacy: Explorer & shell 128 KB, and Logs, dumps & diagnostics and Applications 2 KB each. OS cleanup showed 7.1 MB, all in Repair & reset. Disk Cleanup and the categories whose items need an administrator showed no size.
- For the 12 selected items the bottom bar then said "At least 3.86 GB to free": the preset includes Disk Cleanup handlers. Select all made it "At least 3.94 GB to free" for 253 items, and Select preset brought it back.
- `-Analyze -Preset safe` in Windows PowerShell 5.1: 19 items and 3.86 GB in 20 seconds, the log line "Space to free by category: System cleanup 3.80 GB; Browsers 66.1 MB", and `categories` in `report.json` listing System cleanup, Browsers and Network.

Not tested: Measure space elevated, where the items that need an administrator would be measured too; Measure space with the community rules shown; a run followed by Measure space.

**Results.**

| Check | Result |
|---|---|
| Catalog | 455 items in 14 categories and 3 sections; 63 known issues (unchanged) |
| `lint_catalog.py` | 0 errors, 0 warnings; 761/761 corpus cases |
| `ps_static_check.py`, `ps_audit.py` | 0 errors; 50 review notes |
| `theme_check.py` | 0 findings |
| `mutation_lint.py` | 261/262; the one left is `lm_literal_case_sensitive`, as before |
| Parse | 0 errors in Windows PowerShell 5.1.26100 and PowerShell 7.7.1 |
| `-SelfTest` | 1493 passed, 0 failed, in both, the winapp2 parity section skipped; with the downloaded file and its profile, 1498 passed and none skipped |

### 9.19 Fettle 1.10.1: official sources only

The owner asked to remove the source links that do not go to Microsoft's documentation, and to find official documentation and locations to link instead. They chose to keep Microsoft's pages, the maker's own pages for the app or device an item is about, and MITRE ATT&CK; to keep an item that no official page documents, working as before, without a link; and to change the items' sources and the known issues' sources, not this document's text.

**Changes.**

- **What counts as official.** Microsoft's sites: Learn, Support, www.microsoft.com, the developer blogs, the Security Response Center, and Tech Community blog articles. The maker's own site for the app or device an item is about: its help, support, documentation or newsroom pages. And MITRE ATT&CK. Microsoft Q&A answers and Tech Community discussions are forums, though Microsoft hosts them, so they do not count. Neither do code repositories (Microsoft's own Virtual Desktop Optimization Tool included), other cleaners (BleachBit, Win11Debloat), forums, blogs, news sites, CVE databases, or Debian's source browser.
- **The catalog.** 382 of the 840 links went, and 168 items had none left. Four research passes looked for each of those in Microsoft's documentation and the maker's; every page proposed was fetched and its text checked against the item. 139 items gained an official link, 188 links in all, so the catalog has 646 links on 426 of its 455 items: 488 to Microsoft, 147 to 48 maker sites, 11 to ATT&CK.
- **The page must name the item.** It must name the app, file, registry key or feature an item clears or removes. A general page does not count: HP's article on bloatware and Samsung's on installing and uninstalling apps name none of the apps that cited them, and Opera's GX Cleaner page is marketing, so they were left out. A maker's page that names only the app's settings or data folder counts when no page names the file: FileZilla's FAQ, XnView's FAQ and HandBrake's troubleshooting page.
- **No official page.** 29 items: eleven Explorer and shell items (the address bar history, the other Explorer MRU lists, Shellbags, MUICache, the notification area icon cache, the Start menu layout, taskbar pins, the notification history database, network connection history, the recent files of Paint, WordPad and Media Player, and broken shortcuts); nine HP Store apps, Acer Registration, Samsung Welcome and Samsung Flux, and the Booking.com shortcut app; 7-Zip, MPC-HC and MPC-BE, whose projects publish no documentation outside their code; Brave's session files; and Internet Explorer's compatibility and feed caches. Microsoft once documented the notification area icon cache (KB 945011) and the broken-shortcut cleanup (KB 978980); both pages are retired. Of the 29, 22 are rated community, 4 inference and 3 verified: the 7-Zip, MPC-HC and MPC-BE items were checked on real installs (9.16).
- **The details pane.** An item with no official page says so under Sources: "No official page documents this item", then what it rests on, by its evidence: community research, Fettle's check on a real install, or how Windows and the app work. Evidence ratings are unchanged: they say how a claim was established, not where its link points.
- **Items found at run time.** Startup entries have no source, as before, and now show that text. Apps found on the PC link Microsoft's `Remove-AppxPackage` page. Community rules keep the winapp2 project's page, which its CC BY-SA 4.0 licence asks for.
- **Known issues.** Five links went: a Microsoft Q&A answer and a Tech Community thread, TechTarget, CrowdStrike and the Zero Day Initiative. Four Microsoft pages replaced them: DISM's servicing limitations and the system error code for 6824 (`pending-restart`), Restart Manager's `RmShutdown` (`locking-app-not-closable`), and the Security Response Center's RedirectionGuard article, which describes this exact case, a SYSTEM service's temp-folder delete redirected into System32 by a junction (`delete-redirected`). Every known issue still has a source. No Microsoft page backs the advice to restart a second time right after a cumulative update; the issue is rated inference, as before.
- **Notes corrected.** The Store reset's note said no Microsoft page documents `wsreset`; Microsoft Support does, on two pages that are now its sources, so the note is gone. Norton's removal tool is now called the Norton 360 Remover.
- **The lint.** `lint_catalog.py` accepts an item with no source and refuses any source that is not official: a Microsoft site (not Q&A answers or Tech Community discussions), ATT&CK, or a maker's site on its list. A maker's site joins the list by hand, once its page has been checked. It refuses a source listed twice, applies the same rule to the known issues, and prints how many items have no official page. `mutation_lint.py` gains three mutants: a code repository and a Microsoft Q&A answer as an item's source, and a third-party blog as a known issue's.
- `-SelfTest` checks the three wordings of the no-source text, and that no built-in item cites code hosting or a forum.
- The catalog's date is 2026-12-18. The README's window images are captures of 1.10.1; the VLC item in the apps image shows its new link.
- This document's text and Appendix B are unchanged. They record the research, community sources included, and each claim still names where it came from.

**Links kept with a caveat.**

- The Run dialog history cites ATT&CK T1204.004 in its v17 edition, the only one that names the RunMRU key.
- UserAssist, the Open dialog's recent files and jump lists cite Microsoft's policy pages for the same history; the pages do not name the registry keys or files Fettle clears.
- The GPU shader caches cite NVIDIA's, AMD's and Intel's pages, which name the cache but not its folder.
- The WinINet cache cites Microsoft's description of the cache, which uses the Windows 7 folder; no page says plainly that INetCache is its home from Windows 8.
- Three package names were matched to their apps by name alone: ASUS ScreenPadMaster (ScreenXpert), the LG Monitor App and MSI's Business Center (MSI Center Pro).
- `locking-app-not-closable` says Restart Manager ends a service even when its stop fails; `RmShutdown` says a service that does not respond is forced to shut down after 20 seconds.

**Tested on the test PC**, without elevation: in the window, Shellbags shows the no-source text under Sources; VLC shows the VideoLAN wiki page and the current user temp folder its Microsoft page; Analyze on the Safe cleanup preset and Measure space found 3.86 GB and 3.94 GB, as in 1.10.0.

**Results.**

| Check | Result |
|---|---|
| Catalog | 455 items in 14 categories and 3 sections; 63 known issues (unchanged); 29 items with no official page |
| `lint_catalog.py` | 0 errors, 0 warnings; 761/761 corpus cases |
| `ps_static_check.py`, `ps_audit.py` | 0 errors; 50 review notes |
| `theme_check.py` | 0 findings |
| `mutation_lint.py` | 264/265; the one left is `lm_literal_case_sensitive`, as before |
| Parse | 0 errors in Windows PowerShell 5.1.26100 and PowerShell 7.7.1 |
| `-SelfTest` | 1495 passed, 0 failed, in both, the winapp2 parity section skipped; with the downloaded file and its profile, 1500 passed and none skipped |

### 9.20 Fettle 1.11.0: each item's size, its locations, and reports in the right panel

The owner noticed that the items in the list showed no disk usage, and asked to be able to open the locations an item works on and to get a report of the items in the right panel.

**Changes.**

- **Each item's size.** An item row shows, beside its name, what it would free as last measured, in the info blue the headers use; its tooltip says "to free, as last measured". The row's status no longer carries the size. An item that cannot be measured shows nothing there, as before.
- **Measured when the window opens.** After detection and the Safe preset, the window runs Measure space by itself (`Invoke-FettleGuiMeasure`), a dry run of every item the list shows that can be measured. While it runs, the tree, the selection, Select preset, Select all, Clear selection, the filter, Max risk, Show items that do not apply here and the reports stay usable (`Set-FettleBusy` with `$Browse`); Settings, Undo a run, Report a bug, Re-check this PC, Measure space, Analyze and Run selected stay off, as they could change what is measured; Cancel stops it. The status line starts with "Measuring space:". The items measured are fixed when it starts. A new Settings box, **Measure space when Fettle opens**, turns it off; `settings.json` keeps it as `measureOnOpen`, and only the JSON value `false` turns it off. With nothing to measure, the measure at opening says nothing; the button still says why.
- **`-measure` run folders.** A measure writes its log and `report.json` to `runs\<timestamp>-measure`. Since the window now measures each time it opens, an `-analyze` folder would have become the newest run every time; `Find-FettleRunFolder` already accepts only `-run`, `-analyze` and `-restore` folders, so `-BugReport` keeps picking the last real one. After a measure, the rows it measured show their usual status again (`Reset-FettleRowStatus`), not "done: 3947 files", which read as if they had run; the details pane keeps the result.
- **Reports in the right panel.** Clicking a section, category, group or letter group shows a report on its items (`Show-FettleReport`): its name and where it sits in the tree; a summary of how many items it holds, whether they apply here and how many are selected ("all" and "none" rather than the count again); the space measured, how many are not measured yet, how many only an administrator can measure and how many free space counted only when they run; the selected ones' total when they are not all of them. Under it, a table with each item's name, risk (in its colour), space and a tick when selected. The measured items come first, largest first, then those not measured yet, those only a run measures, and those that free no disk space (`Get-FettleReportRows`). A report shows at most 200 rows and says how many more there are. Each name opens the item's details, which then start with "Back to" the report. **Selection report**, beside the selection count, reports on the selected items, and the panel starts with that report. A report follows the selection and the sizes a quarter of a second after they change.
- **Copy and Save as CSV.** Copy puts the report on the clipboard: a title line with Fettle's version and the date, the summary, and the rows as tab-separated text with ten columns (item, id, category, group, risk, selected, applies here, space, bytes, note). Save as CSV asks where, in Documents first, with a name like `Fettle report - System cleanup - 20261218-1615.csv`, and writes the same columns in UTF-8 with a byte order mark, every field quoted and quotes doubled. A cell that starts with `=`, `+`, `-`, `@`, a tab or a carriage return gets a `'` in front, so a spreadsheet does not read a name (from `winapp2.ini`, say) as a formula; the bytes column holds plain numbers.
- **An item's space and locations.** The details pane gives the item's space: "3.05 GB to free in 3947 files, as last measured", "nothing to free", "not measured yet", "measured only when Fettle runs as administrator", or, for app and feature removal, that a run says how much it freed. Under **Locations on this PC** it lists the folders and files the item works on (`Get-FettleItemLocations`): for `files` actions, the folders for your profile, or every profile with `allUsers`, wildcards resolved to the folders that exist and links not followed (`Resolve-FettleDirs`, as a run resolves them); for in-place edits, the app's file when it exists; Chromium's user data folder and each Firefox profile's folders; and the Recycle Bin for Empty your Recycle Bin. Empty every user's Recycle Bin links none, because the shell's Recycle Bin shows only your own files. Registry values, services, tasks, apps and Disk Cleanup have no location. At most 12 are listed, then a note that What it does lists every path.
- **Opening a location.** Each location is a link that starts `explorer.exe` from the Windows folder (`Open-FettleLocation`): a folder opens, and a file opens its folder with the file selected (`/select,`). Only a full path with a drive letter or a UNC server that still exists is opened, and of shell names only `shell:RecycleBinFolder`; anything else is refused with the reason in the status line. Opening a folder changes nothing.
- **Closing during a run.** The window said "Cancelling; the window closes when the current step ends" and then stayed open. It now closes once the work stops.
- **A window that reacts during long items.** The files engine let the window react once per file (`Invoke-FettlePump`, at most every 50 ms), so a pattern that leads to many empty folders never did. Store app temporary data resolves to 88 `AC\Temp` folders on the test PC, mostly empty; it took 14 seconds of the measure, and the window answered nothing in that time. The engine now also lets it react at each folder. This applies to Analyze and runs too.
- `-SelfTest` gains checks of the setting, the report rows and their order, the summary's wordings, the CSV (a formula-like name, a quote, the bytes), the text Copy gives, the file name, the space line, the locations (folders through a wildcard, a file, the Recycle Bin, the limit of 12 and the every-user Recycle Bin), the refusals of Open location, the pump at each folder, and that `-BugReport` passes over a `-measure` folder. In the window it checks a row's size beside its name and its reset after a measure, the selection report, a report on a group, an empty selection, an item opened from a report, and the new Settings box.
- `mutation_lint.py`: the mutant that leaves the theme's NA colour unused now removes both its uses, the tree row and the report row of an item that does not apply.
- The README's opening, dry-run, Settings and About images are new captures of 1.11.0, with two new ones: a report on System cleanup, and an item with its locations. The Measure space image is gone; the report image shows the same sizes.

**Tested on the test PC**, without elevation, in Windows PowerShell 5.1:

- The window opened, selected the Safe preset, showed the selection report, then measured 53 items in 19 to 21 seconds over three openings: 3.19 GB, of which File cleanup 3.19 GB, System cleanup 3.06 GB, Temporary files 3.05 GB and the current user temp folder 3.05 GB. The rows that need an administrator said so. The run folder ended in `-measure`.
- The selection report: "12 items, all apply to this PC." and "Space: 3.12 GB to free, measured on 4 items; 2 measured only when Fettle runs as administrator; 5 free space Fettle counts only when they run." The bottom bar said "At least 3.12 GB to free". Clicking System cleanup gave its 22 items, 10 selected, 3.06 GB measured on 7, and "The selected ones: at least 3.05 GB to free."
- Copy put 17 lines on the clipboard (the title, two summary lines, a blank line, the header and 12 rows) and said "Copied 12 rows." A row's link opened Store app temporary data with "Back to Selection report", which brought the report back. The current user temp folder's location link opened a File Explorer window titled "Temp - File Explorer", which was then closed.
- Save as CSV opened "Save the report as CSV" in Documents with the name `Fettle report - Selection report - 20261218-1615.csv` and the CSV type.
- Closing the window right after the measure at opening ended it in under half a second, exit code 0. Closing it four seconds into the measure, during Store app temporary data, ended it 0.7 seconds later, exit code 0; the log ends with "cancelled=27" and the report was written.
- During a Measure space, UI Automation calls from another process still answered: a status read in 0.1 to 0.3 seconds, and selecting OS cleanup in about 3 seconds, which showed its report. Before the change to the files engine, a status read during Store app temporary data took 4 seconds. Pumping at ContextIdle instead of Background priority was tried once first: the select took 5 seconds instead of 4.5 and that read 1.1 seconds instead of 4, within what one run varies by where in an item a call lands. The gap between pumps, not their priority, held the window, so the priority stayed as it was.
- Selecting OS cleanup through UI Automation took 2.4 seconds with the window idle too. A copy of the script with a stopwatch and a 20 ms timer on the window's thread showed where: the window's thread was free for the first 2 seconds, until the call reached it, then built the report in 0.33 seconds (rows 0.09, summary 0.03, cells 0.2) and drew it in 0.1, one stall of 0.42 seconds. File cleanup's report took 0.22. A person's click waits that long, not the 2 seconds UI Automation adds.
- Analyze on the Safe preset: 12 items and 3.12 GB, each row with its size and result, and "Last analyze" in the details.
- Settings showed the new box ticked, and About the version and this file's SHA-256.

Not tested: the window elevated, where the items that need an administrator would be measured too and their locations listed (the Windows temp folder); the community rules shown, whose reports can reach the 200-row limit; saving the CSV through the dialog, because UI Automation in this session could not reach the dialog's file name box and keystrokes were refused (the CSV and its file name are checked by `-SelfTest`); a click or keystroke during the measure from a person rather than from UI Automation; a location on a UNC path; Windows 10, 8.1 and 7.

**Two SafeFs checks fail in Windows PowerShell 5.1 on the test PC.** "A new file through a junction is refused" and "a protected folder reached through a junction is refused" failed in every 5.1 self-test of the afternoon, for this version and for 1.10.1 alike, and passed in both PowerShells that morning; they pass in PowerShell 7. In `powershell.exe` on this PC, `CreateDirectoryW` through a junction the user made fails with error 183, "already exists", although nothing has that name, while `pwsh.exe` creates the folder; neither process has the redirection trust mitigation set, and no update was installed or restart made in between. Both checks fail on the safe side: Windows refused the create before Fettle's own check was reached, the check that no file was left outside passed, and nothing was created through the junction. The cause on the PC was not found.

**Results.**

| Check | Result |
|---|---|
| Catalog | 455 items in 14 categories and 3 sections; 63 known issues (unchanged) |
| `lint_catalog.py` | 0 errors, 0 warnings; 761/761 corpus cases |
| `ps_static_check.py`, `ps_audit.py` | 0 errors; 50 review notes |
| `theme_check.py` | 0 findings |
| `mutation_lint.py` | 264/265: 50/50 catalog, 112/113 logic (the usual `lm_literal_case_sensitive`), 90/90 static, 10/10 issues-table, 2/2 engine-list |
| Parse | 0 errors in Windows PowerShell 5.1.26100 and PowerShell 7.7.1 |
| `-SelfTest` | PowerShell 7.7.1: 1527 passed, 0 failed. Windows PowerShell 5.1: 1525 passed, 2 failed, the two SafeFs checks above. The winapp2 parity section skipped in both |

### 9.21 Fettle 1.12.0: a review of the whole script

The owner asked for a full review: better features and functions, speed, and security, without breaking anything. Four reviewers read the script in parts (safety and undo, engine and process handling, handlers and bug report, window and importer); each finding was checked in the code, and those marked "seen" below were reproduced on 1.11.0 first. A fifth reviewer then read the finished change for anything it broke. It found six points, among them that a value could be deleted without an undo record on a full disk; five are fixed and in the self-test or checked by hand, and the sixth is the junction note under Security.

**Speed.** Windows PowerShell 5.1 on the test PC, not elevated, two runs of each version, nothing else running:

| Step | 1.11.0 | 1.12.0 | What changed |
| --- | --- | --- | --- |
| Loading the catalog | 3.2 and 4.5 s | 0.3 s | fields added as `PSNoteProperty` objects, not with `Add-Member` |
| Startup tasks | 0.9 and 1.9 s | 0.2 to 0.3 s | Task Scheduler's COM interface, without the `\Microsoft` folder, which was left out afterwards anyway |
| Checking what is installed | 6.6 and 5.3 s | 2.3 and 1.8 s | Windows is asked for its optional features at the start, and the answer is collected when needed |
| Dry run of the 109 items that can be measured | 27.0 and 27.7 s | 5.7 and 5.6 s | guard checks compared in place, one app lookup per wildcard, event logs asked for by name |

Both versions found the same 109 results and 3,632,485,870 bytes. `-List -All` prints the same 3805 lines, and `-Analyze -Preset deep` gives the same 34 results in 5.1 and 7.7. Also faster, by the reviewers' measurements: finding the entries in XML settings files (1.1 to 2.8 s to 43 ms on their test files) and redacting a report (2.6 to 0.8 s). The importer builds file actions in place, and a filter opens its matches only up to 200 rows.

**Bugs fixed.**

| Where | Before | Now |
| --- | --- | --- |
| Startup apps, undo (seen) | PowerShell unrolls an array a function returns, so binary and multi-string registry data reached `SetValue` as something else. Disabling a startup app always failed; undo of such values failed. | `ConvertTo-FettleRegData` returns the array whole |
| Shortcuts (seen) | `WScript.Shell` gives a target in the ANSI code page. A working shortcut to a file with Japanese or Greek letters looked broken and was moved to the run folder. | The shell's own property decides (`System.Link.TargetParsingPath`), and only a path Windows says is missing counts |
| Tool output (seen) | The OEM code page came from the regional format, which has none for about a third of them (en-SE, en-DE, hi-IN): an error at the first tool | The system's OEM code page, from the registry |
| Exit codes (seen) | 5.1's `Start-Process` loses the exit code of a tool that ends before its handle is opened; the step then failed. Seen with a deliberate pause, not in about 2,090 normal starts. | `Process.Start`; output is copied while the tool runs, and a child left running no longer holds Fettle up |
| Typed catches (seen) | Once a function has run 100 times, 5.1 sends an exception that fits none of two or more typed `catch` blocks into the last one. An unexpected registry error could count as "access denied". | One `catch` with several types; static rule P5 refuses the pattern |
| Services (N1, N3) | Services already stopped were not restarted when the next one failed; services of other signed-in users were stopped | Each is listed for restart before it is stopped; only this session's instances |
| Cancel | An item stopped part way said "done"; Cancel while the window checked the PC was lost and the run went on; one pressed earlier could cut an undo short | Status `cancelled`; the run stops; an undo is not cancelled, and hive and service steps that must be finished are finished |
| Firefox | Clearing site storage deleted `moz-extension+++*`, the settings of extensions | Kept |
| Opera | Only the old single-profile layout | Also `Default`, `Profile N` and the cache under `%LOCALAPPDATA%` |
| Commands without a time limit (N2) | Stopped after about 200 ms | 10 minutes |
| Journal and report | A failed write could leave half a file, and ended a run that had nothing to undo, such as a cleanup on a full disk | Written beside and swapped in. A run stops only when it made changes that neither copy of the journal records |
| Registry backups | A backup the undo would refuse (a string value with a lone carriage return and a `[`) was found out at undo, with the key gone | The undo's own check runs right after the export; when it fails, nothing is deleted |
| Administrator protection (seen) | Windows 11 then elevates programs as a hidden account, `ADMIN_<name>`, whose `AppData` is the user's own folder under another name. The link check refused it, so an elevated run stopped with "The run folder ... leads to ..." unless `-LogRoot` named another folder | Fettle uses the folder's real name, and lets the user read the run folder (`Get-FettlePairedUser`) |
| Smaller ones | msiexec 1641 and 3010, pnputil 3010, a stopped wipe's `EFSTMPWP` folder, the restore point interval, the Explorer retry count (N5), a feature query that failed read as "not installed", the real error behind an early crash | Handled |

**Security.**

- **Registry deny list.** `HKLM\\SOFTWARE` with a doubled backslash, and the same keys under `WOW6432Node`, `HKU\<SID>` or `HKCR`, passed rules written for the plain name (seen). Paths are now brought to one form first, control characters are refused, and a key or named value that holds one an item may not weaken is refused as a whole (`registry-value-denied`). 28 new corpus cases, in the engine and the Python reference. Some community rules may be refused that ran before.
- **Uninstall commands.** Elevated, an uninstall entry that has `rundll32`, `cmd`, PowerShell or another Windows host run a file other accounts can change is refused (`Test-FettleHostedUninstall`).
- **Modules.** Elevated, `PSModulePath` is cut to the module folders of Windows, so a module in the user's Documents cannot stand in for one of them.
- **Bug report.** Each file is read through one handle, and links are left out when elevated: a program running as you could otherwise have had a file only administrators can read copied into the report. Paths with forward slashes, `%20` or doubled backslashes are redacted too.
- **Undo as another administrator.** The protected journal records whose run it was; entries on that user's registry and app files are skipped when someone else restores it.
- **Writes into the profile, elevated.** `settings.json` and `winapp2.ini` are written only while their folder is held open and leads where its path says (`Lock-FettleOwnFolder`). On a PC whose `C:\Users` was moved with a junction, an elevated Fettle therefore no longer saves them; its default run folder was refused there before. New protected folders are checked for other writers after they are made.
- **Links in the window** open only for `http` and `https`; a catalog loaded with `-CatalogPath` could name a program.

**Administrator protection.** The hidden account's folder is accepted only when it leads to `AppData\Local` in the profile that `ProfileList`, which only administrators can change, records for the user signed in at this session. Every other link is refused as before. Only two things follow from it: where Fettle keeps its own files, and that this user may read, not change, an elevated run's folder. Per-user items stay skipped, because the registry and the rest of the profile are the hidden account's; Fettle without administrator rights does those. "Temp folders of all user profiles" leaves out the hidden account, whose temp folder is the user's, which is in the list already. Found when the owner's first elevated dry run of 1.12.0 on the test PC stopped before it began; 1.11.0 has the same check.

**The window.** The confirmation lists what loses data first, up to 20 names and how many more, and how many selected items the filter hides. Restart as administrator passes the options on (`Get-FettleRelaunchOptions`). The main window, Settings and About stay inside the work area; Settings scrolls and keeps its buttons in view. Clear selection keeps the list and the last results. Space ticks the row that has the focus. Settings remembers only what was changed there. Select all uses a filter typed a moment before. The command line's selection switches set what is ticked at first. Old `-measure` folders go, except the newest five and any that hold something else.

**Behaviour that differs.** A registry value deleted by name is journaled on its own, with its data, and the journal is on disk before the value goes; when it cannot be saved, nothing is deleted. The export of the whole key remains for keys, and for values whose text looks like a date, which PowerShell 7.0 to 7.4 would read back from JSON in another form. With `-NoRegistryBackup` nothing is saved, as before. Status `cancelled` is used for an item that had started. The gaps N1, N2, N3 and N5 of section 9.9 are closed; N4 is unused state and stays.

**Tested on the test PC**, not elevated: `-SelfTest`, `-List`, `-Analyze` and `-Doctor`; the window on a hidden desktop in 5.1 and 7.7 (selection, keys, filter, confirmation answered with Cancel, Cancel during the check, Analyze, Measure space, closing during an undo, a 420-unit high screen); the run folder the hidden account of Administrator protection would get, made with its real path; the undo of named values on throwaway keys; shortcuts to Japanese and Greek names, working and broken.

Not tested: anything elevated, so none of the changes above marked elevated, nor services, features, wipes and the protected journal on the real system; a real `-Run`; real Opera and Firefox profiles (scratch folders only); an undo by another administrator; Windows 7 to 10; how many rules of the current `winapp2.ini` the stricter registry rules refuse.

**Results.**

| Check | Result |
| --- | --- |
| Catalog | 455 items in 14 categories and 3 sections; 63 known issues (unchanged) |
| `lint_catalog.py` | 0 errors, 0 warnings; 789/789 corpus cases |
| `ps_static_check.py`, `ps_audit.py` | 0 errors; 52 review notes |
| `theme_check.py` | 0 findings |
| `mutation_lint.py` | 266/266: 50/50 catalog, 113/113 logic, 91/91 static, 10/10 issues-table, 2/2 engine-list. `lm_literal_case_sensitive` now compares with the folder's listing, so it is caught on Windows too; mutants run several at a time |
| `-SelfTest` | 1595 passed, 0 failed, in Windows PowerShell 5.1.26100 and PowerShell 7.7.1, the winapp2 parity section skipped |

### 9.22 Fettle 1.13.0: a second review, run reports and end-to-end tests

The owner asked for another review for speed and security, a check that nothing was forgotten and that every feature works, and reports to be had afterwards. Three reviewers read 1.12.0 in parts (engine and guardrails, handlers and registry, window and diagnostics); each finding was checked in the code before it was changed. What 1.12.0 lists as not tested, anything elevated and a real `-Run`, now runs on GitHub's hosted Windows machines, which are deleted afterwards.

**Run reports.** `report.json` was complete but not something to read or send. Every run and dry run now also writes `report.html` and `report.csv` (`Save-FettleRunReport`); all four views (the page, the file, the window's panel and `-RunReport`) are made from the same rows (`Get-FettleRunRows`), so they cannot disagree. The page holds no script and loads nothing, and every value from the run is encoded; cells of the CSV file that start like a formula are quoted. The report names the PC, the account and folders, as `report.json` always did; `-BugReport`, which redacts, leaves both files out. An older run gets its two files in `...\Fettle\reports`, because an elevated run's folder is closed to other writers. A report that cannot be written does not fail the run.

**Bugs fixed.**

| Where | Before | Now |
| --- | --- | --- |
| Recycle Bin (seen) | `Clear-RecycleBin` can end with "The system cannot find the path specified" after it emptied the bin; the item failed | What is left in the bin decides |
| Certificate cache (seen) | `certutil -urlcache * delete` ends with 0x80070103, no more items, after it cleared the cache; the item failed | That code counts as done |
| Age of files | Only the date a file was last changed. An archive keeps old dates, so a file unpacked a minute ago was "old" | A file made in the last `-AgeHours` is kept too |
| Folder names ending in a space or dots | .NET drops them: `Temp\ ` listed `Temp` again, without end, and `...` the folder above | Not opened, and the item says so |
| Dates | Log lines and run folder names followed the PC's calendar and time format: the year 2569 under Thai settings; and where times are written with dots (Finnish), the bug report found no warnings in the log | Always the same form (`Get-FettleStamp`) |
| Names under Turkish settings | `*.INI` did not match `desktop.ini` | Compared the same way everywhere |
| Undo of registry values | A value of a type .NET has no name for could not be put back; an empty list came back as a list with one empty line in 5.1 | The key is exported first; an empty list stays empty |
| Cancel | An item whose step threw while it was being cancelled said "failed" | `cancelled` |
| Uninstallers and Disk Cleanup | One failure in the batch ended the run's other items; a time-out read as success | Each item has its own result |
| Services | A service was stopped before its start type was changed, so one that could not be changed stayed stopped | The other way round |
| Bug report | A SID after a word (`MicrosoftEdgeUpdateTaskUserS-1-5-21-...`) and addresses with letters outside A to Z were not redacted; after a measure the window packaged the measure, not the last run | Redacted; the last run |
| The window | About and Restart as administrator could be pressed during a run; the panel kept showing hidden community rules and undone results; Re-check could not be cancelled; the restart lost `-Preset`, `-Include`, `-Category`, `-Exclude` and `-MaxRisk` | Fixed |

**Security.**

- **Allowlists for the rest.** Commands had one since 1.4. Now services (`$script:FettleServiceAllow`, one name), Windows features (`$script:FettleFeatureAllow`, 14 names) and the places `allowSystemPath` opens (`$script:FettleSystemPathAllow`, three) have one too, so a catalog loaded with `-CatalogPath` cannot stop an antivirus service, turn a feature off or reach `System32\drivers`. The lint compares each list with the embedded catalog.
- **Registry.** New deny rules: uninstall commands (writing; T1218), and, for any change, root certificates (T1553.004), the scheduled tasks' store (T1053.005), service host groups (T1543.003), `ProfileList`, Component Based Servicing, `Cryptography`, and `HKLM\SOFTWARE\Fettle`, which holds the checksums an elevated undo trusts. `HKLM\COMPONENTS` and `HKLM\DRIVERS` are closed. A value that keeps a protection on may only be written as the number 1, not as 2 or as text. A registry type spelled another way (`4`, ` DWord`), which .NET accepts and the rules did not see as a number, is refused. `HKU\<SID>\Environment` counts as shallow as `HKCU\Environment`. None of the 3,677 registry rules in the December 2026 `winapp2.ini` is refused because of this.
- **`%TEMP%`, `%APPDATA%` and `%LOCALAPPDATA%`, elevated.** A program running as the user can point them anywhere. Outside the profile and `%WINDIR%\Temp` they are now followed only where ordinary accounts may delete; else the standard folder is cleaned, with a warning. A `%TEMP%` that does not exist also kept SafeFs from compiling, so an elevated run went on with path-based deletes in protected folders only; it now compiles in `%WINDIR%\Temp` instead.
- **Fettle's own files, elevated.** `settings.json` and `winapp2.ini` are written under a new name, then take the place of the old file, so a link with that name is removed and not written through. The download is checked in memory first.
- **Web links, elevated,** open through Explorer, so the browser, which the user's own settings choose, does not start as administrator.
- **Child processes, elevated,** start in `System32` instead of the folder Fettle was started from, where a program looks for DLLs it misses.

**Speed.** The list asks once per item whether it applies, and counts the reasons in the same pass. Removing several apps, capabilities or features updates the list Windows gave instead of asking again after each one. The rules on app data are kept per profile. `ps_static_check.py` takes 3 seconds instead of 12, and `mutation_lint.py` two to three minutes instead of nine, because line numbers are looked up instead of counted.

**Considered and left.** Refusing every elevated delete when SafeFs cannot load: app control policies block it for good on some PCs, and there Fettle already cleans only folders that nobody else can write to. Refusing every uninstall command that has a program in `%WINDIR%` open a file: real uninstallers do, and the new rule closes the way a catalog could plant one. Between the check of an app's settings hive and its loading, a program running as the user could swap the file; the effect would stay within that user's own settings.

**Tests.** `dev/e2e.ps1` starts Fettle as a user does, one process per command, and looks at what it did: every mode and wrong command lines; a dry run of all items; planted data cleaned for real, reported on, packaged and undone; a real run of every item up to low risk and its undo; and the window through UI Automation, from Analyze to the run report. `.github/workflows/checks.yml` runs it, the self-test in both PowerShells, and the Python checks. The two bugs marked "seen" were found by its first run. `mutation_lint.py` now also replays the path and registry guard cases, which it had left out.

Not tested: Windows 7 to 11 on a real desktop (the hosted machines are Windows Server, with few Store apps); removing apps, capabilities and features for real; items above low risk, apart from the ones planted; the wipes, DISM, SFC, component cleanup and Disk Cleanup, which take long and mostly test Windows; and an undo by another administrator.

**Results.**

| Check | Result |
| --- | --- |
| Catalog | 455 items in 14 categories and 3 sections; 63 known issues (unchanged) |
| `lint_catalog.py` | 0 errors, 0 warnings; 821/821 corpus cases |
| `ps_static_check.py`, `ps_audit.py` | 0 errors; 53 review notes |
| `theme_check.py` | 0 findings |
| `mutation_lint.py` | 273/273: 50/50 catalog, 120/120 logic, 91/91 static, 10/10 issues-table, 2/2 engine-list |
| `-SelfTest` | 1680 passed, 0 failed, in Windows PowerShell 5.1 and PowerShell 7 on Windows Server 2022 and 2025, the winapp2 parity section skipped; on Linux, the parts that need no Windows, 1177 passed, and 1182 with the winapp2 parity check against the December 2026 file |
| `e2e.ps1` on Windows Server 2022 and 2025 | 79/79 on each: 19 modes, 39 run and undo, 6 every low-risk item, 15 window |

### 9.23 Fettle 1.13.1: the first runs on real desktops

The owner ran the self-test, a dry run of every item and `-BugReport` of 1.13.0 on two PCs and sent the redacted reports.

| | Windows 10 Pro 22H2 (19045.6466) | Windows 11 Enterprise 26H2 (26300.10251) |
| --- | --- | --- |
| PowerShell | 5.1.19041.6456, as administrator | 5.1.26100.10248, not as administrator |
| `-SelfTest` | 1680 passed, 0 failed | 1679 passed, 0 failed (one check needs the right to make a symbolic link) |
| Dry run of every item | 471 items in 17.6 s: 213 done, 258 skipped, none failed, none refused | 477 items in 13.7 s: 120 done, 2 partial, 355 skipped (161 for want of elevation), none failed, none refused |
| Redaction | no account or computer name, SID, profile path or address left in the report | the same |

**Counted twice.** The Windows 10 dry run gave 26.14 GB to free. `sys.recyclebin.all` holds what `sys.recyclebin.user` empties, 10.32 GB there, `sys.temp.allusers` what `sys.temp.user` cleans, and `exp.jumplists` the one file of `exp.quickaccess`. A real run was never wrong, because the second item finds the files gone; the sums of a dry run, of Measure space, of the sections and of the selection were. `$script:FettleSizePartOf` lists the three pairs, and `Get-FettleSizeSum` takes the part out of a sum that has the whole. The whole must be at least as large, and a `%TEMP%` that was moved out of the profile counts on its own. In `report.json` such an item has `countedIn`, the id of the other. The lint works out from the catalog which items reach the same files and compares that with the list. The same report now gives 14.72 GB. Community rules from `winapp2.ini` that clean what an item of the catalog cleans were still counted beside it until 1.13.2.

**Denied.** Both partial items on Windows 11 said "14 denied" and nothing else. `Add-FettleDenied` names the first three places.

**Bug report.** Its table stops at 60 rows, in the order of the run, and 161 skipped items came before the two partial ones, which were left out; a failed item could have been too. Failed items now come first, then partial ones, and those that need elevation are one row.

Not tested on these PCs yet: a real run, the window, and Windows 11 as administrator.

**Results.** `lint_catalog.py`: 0 errors, 821/821 corpus cases. `ps_static_check.py` and `ps_audit.py`: 0 errors. `mutation_lint.py`: 275/275. `-SelfTest`: 1689 passed on Windows Server 2022 and 2025 in both PowerShells, and 1186 on Linux. `e2e.ps1`: 80/80 on each.

### 9.24 Fettle 1.13.2: a second pass, with every feature run for real

The owner asked for another full pass once 1.13.1 was out: speed, security, anything forgotten, every feature and the reports. Two reviewers who had not seen the code read it, one the changes since 1.12.0, one the handlers, actions and a sample of the catalog against Microsoft's pages. Beside that, a map of every switch, button, action and handler against the tests showed that 12 switches, some 30 controls and 17 of the 24 handlers had only had dry runs. Four new parts of `dev/e2e.ps1` run them.

**What the new tests found.**

| Where | Before | Now |
| --- | --- | --- |
| Undo of `wu.reset` | Windows makes `catroot2` and the folders in `SoftwareDistribution` again as soon as its services run, so the undo always stopped at "exists again" | It stops the services, sets the new folders aside (`.fettle-<date>-<time>`), puts the old ones back and starts the services |
| Totals | Files that a community rule and an item both clean were counted twice; so were files that two lines of one rule match, in the size of the rule itself | A dry run remembers which item counted each file last (`$Ctx.Counted`, about 3 microseconds a file). `report.json` has `inTotal` and `shared` per item in place of 1.13.1's `countedIn` |
| Text searches | Under Thai settings PowerShell 7 ignores punctuation in `IndexOf('\\')`, so rules on registry keys did not find their key. Found by the test for Turkish | 39 searches name a character or an ordinal comparison; static rule P6 refuses new ones |

**What the reviewers found**, each checked in the code or on the page it cites before it was changed.

| Where | Before | Now |
| --- | --- | --- |
| Windows App SDK | `Microsoft.WinAppRuntime.DDLM.*`, `MicrosoftCorporationII.WinAppRuntime.Main.*` and `.Singleton` were listed as other installed apps, moderate risk; the owner's Windows 11 dry run has all four. Unpackaged apps need them [VERIFIED: https://learn.microsoft.com/en-us/windows/apps/windows-app-sdk/deployment-architecture] | Protected, like `Microsoft.WindowsAppRuntime*` |
| Dev Home | The Store's title for `Microsoft.Windows.DevHome` is "Windows Advanced Settings", product 9N8MHTPHNGVV; the Debloat preset selected it | Renamed, with a note, and not selected by itself |
| Edge | Since version 116 Edge does not apply certain policies to a profile signed in with a Microsoft account [VERIFIED: https://learn.microsoft.com/en-us/deployedge/microsoft-edge-policies]; each policy's page says which: 7 of the 8 in `ads.edge.ai` and 8 of the 11 in `ads.edge.ads` | Both descriptions say so |
| Diagnostic data | `AllowTelemetry` and Edge's `DiagnosticData` 0, and Office's `sendtelemetry` 3, are stricter than what the items set, and were raised | An action can list `stricter` values, which count as already set |
| Uninstallers | Exit code 0 counted as uninstalled. Many start a copy of themselves and end at once | The program's entry must be gone within 30 seconds; else the item is partial and says so |
| Exit codes | 1 was accepted from `netsh wlan delete profile` and `sfc` | Only 0 |
| Clipboard | A failure was only a message | An error |
| Disk Cleanup | A handler whose key cannot be written to was passed over, and its item said done | That item fails, with the reason |
| Reports | The reason for a partial result was in `report.json` only | In the details of the page, the file, the panel and `-RunReport` |
| Lists of apps | Since 1.13.0 a removal edits the list Fettle keeps; Re-check used that list too | Re-check, and the next run after a removal, ask Windows |
| Cancel | Community rules the check had not reached showed as for apps on this PC | They are not shown, and the status says why |
| Old names | Run folders named 2569... until 1.12.0 sorted as newer than all since | Sorted by their real date |
| Turkish | `-like` follows the PC's culture: `DISABLEANTISPYWARE` passed the rule for `DisableAntiSpyware` | `Test-FettleLike` |
| Certificates | `HKLM\SOFTWARE\Microsoft\EnterpriseCertificates` had no rule | It has |
| Profiles | Elevated, a `%TEMP%` or a `Path=` in Firefox's `profiles.ini` could lead into another account's profile, where that account may delete, so it passed as the user's | Another profile is never the user's |
| Smaller ones | Provisioned packages were missing from a dry run's count; the BitLocker wipe took USB sticks; "Never ask for feedback" wrote one of its two values; the Surface app was called Surface Hub; a second `-RunReport` on an old run could fail without elevation | Fixed |

**An app's settings hive.** Windows opens it by name. Elevated, its folder is now held open from the last check to the end of the edit, so it cannot be replaced by a link. What is left is the file itself, which the user can only replace with something the user may write.

**Speed.** Folders a wildcard leads to are asked whether they hold anything before anything else is set up: 600 folders with 2 files took 1.2 to 1.8 seconds and now about 0.1, which is most of "Store app temporary data". The known fixes are looked up once per reason, not per item: 345 to 20 ms for the 355 skipped items of a real report. A run or dry run that selects an optional feature asks Windows for the list at the start, as the window does.

**Corrected.** 9.22 said a link in place of `settings.json` is removed; elevated, Fettle stops and does not save, and only without elevation is it replaced. 9.23's 14.72 GB is what the same dry run gives when it is run again; a report made before keeps its own total.

Not tested: Windows 11 as administrator; OneDrive, Wi-Fi and vendor apps; the wipes, DISM, SFC and component cleanup; `net.reset`, Winsock and TCP/IP, which would cut off the test machine.

**Results.** `lint_catalog.py`: 0 errors, 824/824 corpus cases. `ps_static_check.py` and `ps_audit.py`: 0 errors. `mutation_lint.py`: 276/276. `-SelfTest`: 1703 passed on Windows Server 2022 and 2025 in both PowerShells, and 1198 on Linux. `e2e.ps1`: 160/160 on each: 20 modes, 39 run and undo, 6 every low-risk item, 25 switches and rules, 29 resets and repairs, 8 removals, 15 window, 18 its controls.

### 9.25 Fettle 1.13.3: files made by another account

The owner ran `-BugReport` as administrator on Windows 11 26H2. It printed the path of the zip, and the zip could not be found. Windows elevates programs as a hidden, profile-separated account when Administrator protection is on [VERIFIED: https://learn.microsoft.com/en-us/windows/security/application-security/application-control/administrator-protection/]. Whether that is the cause on this PC is not confirmed yet: elevated, the zip is also one folder deeper than without, inside the report's own folder.

Everything Fettle writes for itself (runs, reports, settings, bug reports, self-test and crash logs) goes through `Get-FettleDataRoot`. Since 1.12.0 it uses the signed-in user's folder when the elevated account's `AppData\Local` leads there (`Get-FettlePairedUser`). When it does not, the files are in the profile of the other account, and until now nothing said so.

- `Get-FettleOtherUser`: elevated as an account other than the one signed in, and not known to be that user's hidden one.
- `Get-FettleReachNote`: said beside every path Fettle prints or shows then, with a `Copy-Item` to the public Documents folder. Fettle does not copy by itself: a report names folders and programs, and everyone on the PC can read that folder.
- `Get-FettleAdminProtection` reads `TypeOfAdminApprovalMode` under `HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\System`; 2 is on [VERIFIED for the values: https://learn.microsoft.com/en-us/windows/client-management/mdm/policy-csp-localpoliciessecurityoptions]. `-Doctor` and the bug report give it, the account and the folder.
- Save as CSV started in the Documents of the elevated account.

`dev/e2e.ps1 -Part account` makes a second administrator on the hosted machine, lets it elevate itself, and runs a dry run, a run, `-RunReport`, `-SelfTest` and `-BugReport` as that account: once with a profile of its own, where Fettle must say that the files are out of reach, and once with an `AppData\Local` that is a link to the signed-in user's, where they must be within reach. It is a stand-in: Administrator protection itself is not on Windows Server.

The test for Cancel in the window searched the whole window for the button while the dry run was at work, which took most of the run, and once all of it. It looks the button up before now, and measures the answer: the work stopped 0.7 and 1.0 seconds after Cancel.

**Results.** `lint_catalog.py`: 0 errors, 824/824 corpus cases. `ps_static_check.py` and `ps_audit.py`: 0 errors. `mutation_lint.py`: 276/276. `-SelfTest`: 1706 passed on Windows Server 2022 and 2025 in both PowerShells, and 1201 on Linux. `e2e.ps1`: 177/177 on each, 16 of them the second administrator.

Not tested: Administrator protection itself, and the window's buttons that open Explorer from an account other than the signed-in one.

### 9.26 Fettle 1.13.4: a service that starts again by itself

The checks on `main` after 1.13.3 was merged failed in one job, the resets and repairs on Windows Server 2022, on the same files that had passed in the pull request: `failed rep.fontcache: Service 'Windows Font Cache Service (FontCache)' stop failed.` It was the first time in 12 finished runs of that job.

The text is PowerShell's `StopServiceFailed`: the stop was accepted, and 2 seconds later the service was neither stopped nor stopping. A service that Windows refuses to stop gives `CouldNotStopService` instead [VERIFIED: the resource strings of Microsoft.PowerShell.Commands.Management.dll; the item took 2.2 seconds]. `ServiceController.WaitForStatus` looks about every 250 milliseconds and can miss a status that lasts less than that [VERIFIED: https://learn.microsoft.com/en-us/dotnet/api/system.serviceprocess.servicecontroller.waitforstatus]. Programs that draw text make Windows start the font cache service, so it can be back before the next look [INFERENCE: the test below fails in the same way].

- `Stop-FettleService` stops the service again when the error is `StopServiceFailed`, five times at most, and then fails with the reason. Any other error is thrown at once, as before. `Stop-FettleItemServices` uses it for every item with `services`, `Stop-FettleUpdateServices` for the reset of Windows Update and its undo.
- An item still does not go on while its service runs, because what it deletes is held open: it fails, and its reason says to close other programs and try again.
- `dev/e2e.ps1 -Part broad` makes it happen every time: another process starts the service the moment it is stopped, once. Without the fix it fails with the same words, after 2 seconds (Windows Server 2022).

**Results.** `lint_catalog.py`: 0 errors, 824/824 corpus cases. `ps_static_check.py` and `ps_audit.py`: 0 errors. `mutation_lint.py`: 276/276. `-SelfTest`: 1708 passed on Windows Server 2022 and 2025 in both PowerShells, and 1203 on Linux. `e2e.ps1`: 178/178 on each, among them the service that another process starts again.

### 9.27 Fettle 1.14.0: a review on Windows 11 26H2

The whole script was read again in seven parts (paths and SafeFs, the engine, apps and the journal, app files and diagnostics, the handlers, the window, the catalog), and every finding was reproduced or traced in the code before it was changed. Changed code carries "(1.14.0)" in its comment. This is what changed and why.

**The catalog.**

- `bloat.ms.microsoftofficehub`: the unified Copilot desktop app uses the package identity `Microsoft.MicrosoftOfficeHub_8wekyb3d8bbwe` from version 150.0.0.0. Removing that package takes Copilot out of Start and Search and leaves the program installed; Microsoft says to remove only versions below 150 [VERIFIED: https://learn.microsoft.com/en-us/windows/client-management/deploy-unified-copilot-app]. An `appx` action and its detection can carry `below` now, and this item has `"below": "150.0.0.0"`. A bundle has a version of its own (2026.1220.2017.0 holds 159.0.4402.78 on the test PC), so with an old and a new package side by side only the old one goes, by its full name, and a copy for new accounts whose version does not show its age stays and is named. The item is no longer pre-checked.
- `bloat.win32.ms.copilot` (new) runs the uninstaller of the desktop program. A `win32` action can name the publisher as well as the program, since "Copilot" alone is a name anyone can use. On the test PC the entry has no quiet uninstall command, so its window opens [INFERENCE: from Copilot 159.0.4402.78]. `ads.copilot.noinstall` (new) sets Edge Update's `Install{C50565E9-CCCF-44B4-BA15-5AC5C6569197}` to 0, which needs Edge Update 1.3.253.25 or later; the Store can still install it (same page).
- `bloat.ms.office.onenote`: support ended on October 14, 2025, the app only reads now, and uninstalling it deletes its local data, so notes that never synced are lost [VERIFIED: https://support.microsoft.com/en-us/onenote/moving-to-onenote-on-windows]. Not pre-checked, moderate risk, and flagged `irreversible` and `dataloss`.
- `bloat.ms.print3d` and `bloat.ms.oneconnect` are not pre-checked, and with `bloat.ms.remotedesktop` flagged `irreversible`: a retired app may not come back from the Store [INFERENCE].
- `ads.recall` is limited to Pro, Enterprise, Education and IoT Enterprise, and `ads.copilot.legacy` starts at Windows 10 21H2, as the policy page says [VERIFIED: https://learn.microsoft.com/windows/client-management/mdm/policy-csp-windowsai].
- Firefox (new): `ads.firefox.ads` and `ads.firefox.telemetry`. `SponsoredPocket` became `SponsoredStories` in Firefox 141; both are written [VERIFIED: https://firefox-admin-docs.mozilla.org/reference/policies/firefoxhome/].
- Chrome (new): `ads.chrome.gemini` and `ads.chrome.background`, from Chromium's own policy definitions [VERIFIED: https://chromium.googlesource.com/chromium/src/+/main/components/policy/resources/templates/policy_definitions/GenerativeAI/GeminiSettings.yaml].
- Windows (new): `ads.accountnags` (24H2 and later), `ads.spotlight`, and `ads.websearch.policy`, which Microsoft lists for Enterprise and Education only [VERIFIED: https://learn.microsoft.com/en-us/windows/client-management/mdm/policy-csp-search].
- Edge: `ads.edge.ads` sets four more values, `ads.edge.ai` two and `ads.edge.telemetry` one. `CopilotAddressBarSuggestionsEnabled`, which was considered, has no page at Microsoft and is not written.
- Protected from removal: the AVC encoder extension, the application compatibility enhancements and the handwriting packages.
- The Telnet client is deprecated since November 2026 and device metadata since May 2025 [VERIFIED: https://learn.microsoft.com/en-us/windows/whats-new/deprecated-features]; the companion apps of Microsoft 365 were retired on December 16, 2026 [VERIFIED: https://learn.microsoft.com/en-us/microsoft-365-apps/companions/overview]. The items say so.

**Safety.**

- Every drive root is protected, not only those of the drives Fettle lists.
- `SafeFs` compares a file's times by its handle just before it deletes it, so a file written after the check stays. It deletes with POSIX semantics where the file system has them, so a folder can go although a program that allowed deleting still has a file of it open.
- The registry deny list also covers PowerShell 7's logging policies, `TypeOfAdminApprovalMode`, removing attack surface reduction rules, the shell set by policy, the screen saver program and Office's test key.
- An elevated run writes its private files so that no other program can change them.
- Nothing is made through a link, or on a network path, before the folder is refused. A run (and elevated, a dry run) needs a `-LogRoot` on a drive letter: an undo reads its backups only from there.
- The Local Group Policy backups are all checked before the first is put back. `-Restore` with a wrong path says so and leaves no folder behind.
- `-Run` or `-Analyze` with `-Include` or `-Category` but no value ends with exit code 2.

**Reliability.**

- Folders whose path has 240 characters or more are listed in their long form, which Windows PowerShell 5.1 needs.
- Starting and stopping services has a time limit, a minute each; the five tries of 1.13.4 for a service that starts again by itself count towards it. `gpupdate` is answered when it asks whether to sign out.
- The BitLocker wipe is watched until Windows reports the end: `manage-bde` only starts it.
- An uninstaller with an exit code of its own counts as done when its entry is gone. OneDrive counts as uninstalled when its program is gone.
- When the list of apps for new accounts cannot be read, the item says that new accounts may still get the app. Until now this went unsaid.
- `wu.reset` also deletes `qmgr.db` and `edb*`, where Windows 10 and 11 keep the queue [INFERENCE: seen on Windows 11; Microsoft's page names only `qmgr*.dat`].
- An event log's freed bytes are net of its archive.
- `-ExportCatalog` no longer makes the newest PowerShell 7 print a warning.

**Browsers.** Chromium's `Sessions_Encrypted`, `Shared Dictionary\cache`, `GPUPersistentCache` and Edge's `WebAssistDatabase` are cleaned with the items they belong to [INFERENCE: found in Edge on the test PC]. Firefox profile folders that `profiles.ini` does not name are cleaned too.

**The window.** Re-check this PC reads startup entries, tasks and apps again. Selected rows use the theme's own text colours for a selection. The panel opens at its top. The community rules are downloaded in pieces, with a size limit, and with TLS 1.2 on a Windows that does not offer it by itself. An error that no handler caught is shown, and the window stays open. After Cancel the status says "stopped by Cancel" with the number of items done.

**Results.** On Windows 11 Enterprise 26H2 (build 26300.10251), in Windows PowerShell 5.1 and PowerShell 7.7.1, elevated: `-SelfTest` 1755 passed, 0 failed, 1 section skipped. `e2e.ps1` on the hosted runners, before 1.13.4 was merged in: 177/177 on Windows Server 2022 and on 2025; a second run had the one failure described under "Closing the window". `lint_catalog.py`: 0 errors, 839/839 corpus cases. `ps_static_check.py` and `ps_audit.py`: 0 errors. `mutation_lint.py`: 280/280. `-List`, `-List -All`, `-Doctor`, `-About`, `-ExportCatalog` and a dry run of each preset ended with exit code 0 in both, and so did a dry run of every item in 5.1. The window was worked through UI Automation without pressing Run: selection, presets, filter, risk, reports, Analyze, Cancel, Measure, Re-check, Settings, the community rules, a bug report and About.

**Known limits.**

- (Explained in 1.14.1: this came from the app the tests were started in, not from the PC; see 9.28.) On this PC Windows refuses administrators the right to set values in `HKLM\SOFTWARE` itself, although its permissions allow it, and `Get-AppxProvisionedPackage` fails with "Access is denied". PowerShell 7 takes 130 seconds to say so, which delays `-NoRelaunch` by that much. The cause is not known; earlier the same day the call worked.
- A file that only SYSTEM may change is not deleted, although an administrator may delete it through its folder.
- Browser caches moved by the policies `UserDataDir` and `DiskCacheDir` are not found, and neither is Firefox from the Store.
- A service that is disabled but still runs is not stopped.

**Closing the window.** One run of the end-to-end tests ended with "the window closes" failed: the test told the window to close while About was still open. The window went and `ShowDialog` of the dialog never returned, so Fettle stayed behind as a process without a window. In a copy of just the two windows that happened each time the dialog was still open, and never in 86 closes after it had gone. 1.13.3 has the same code. The window now closes its dialogs first and itself afterwards (116 closes, none stuck). A message box does return, but with No, whatever its buttons [VERIFIED: the same copy, Windows 11 26H2]. At the question about forensic artifacts No means "skip just these items", so closing the window there started the rest of the run. A question whose window is gone counts as cancelled now. `dev/e2e.ps1 -Part controls` checks both.

Not tested: the new items on a PC with Chrome or Firefox; Windows 10.

### 9.28 Fettle 1.14.1: a second review that trusts nothing

The brief was to take everything for wrong until shown otherwise. Nine reviewers read the 1.14.0 file in parts (paths and SafeFs, the guards, apps and services, the journal and undo, app files and bug reports, the window, the facts in the catalog, Windows releases and policies, the command line). A finding counted only with a reproduction, a stand-in that forces the case, or a trace through the code, and is marked accordingly in the code: `Proof:`, `Source:`, `Finding:` and `Decision:` lines, with "(1.14.1)". The new tests were also held against 1.14.0, where at least 49 of them fail. Two more reviewers then got only the changed code, to break it. They made 19 points: 18 led to a change, some because 1.14.1 would have been worse than 1.14.0 (among them a community exclusion that names a folder, unsaved work deleted under the name of saved passwords, files with long paths left out of the restart queue). One was kept as it is: a name is replaced in a bug report even where that makes a path harder to read. Fifteen of the tests written for these points fail on the code from before.

**Changes that never reached Windows.** A program started from inside a packaged (MSIX) app gets a private copy of what it writes under `HKCU` and of new files under `AppData`, unless the app's manifest turns that off [VERIFIED: https://learn.microsoft.com/en-us/windows/msix/desktop/flexible-virtualization] [VERIFIED: https://learn.microsoft.com/en-us/windows/msix/desktop/desktop-to-uwp-behind-the-scenes]. From a terminal inside such an app a run changed settings, read them back, found them right and said "done"; no other program ever saw them. It also explains the first known limit of 9.27: the refused writes to `HKLM\SOFTWARE` and the "Access is denied" from `Get-AppxProvisionedPackage` came from the app the tests were started in, not from the PC. `Test-FettlePrivateRegistry` makes a volatile key under `HKCU\Software`, asks WMI whether Windows has it, and deletes it. `-Run`, `-Restore` and the window's Run and Undo refuse with the new known issue `private-registry`; `-Doctor` reports it. Proof on the test PC: the key made by Windows PowerShell inside the app gives code 2 (not found), the same from the packaged PowerShell 7, whose manifest turns the private copy off, gives 0. When WMI cannot tell, nothing is refused.

**DISM in the packaged PowerShell 7 (W6, section 9.10) is solved.** `Get-WindowsCapability`, `Get-WindowsOptionalFeature` and `Get-AppxProvisionedPackage` each waited about 131 seconds there and then failed with "Class not registered", a known fault of that package [VERIFIED: https://github.com/PowerShell/PowerShell/issues/27358]. Fettle now loads the module through Windows PowerShell with `Import-Module -UseWindowsPowerShell` [VERIFIED: https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_windows_powershell_compatibility]. `-List -All -NoRelaunch` went from 144.7 to 13.6 seconds, and a dry run of the 28 feature items from 286 seconds with 14 failed to 30 seconds with none; all 28 results are those of Windows PowerShell 5.1.

**Data that was lost, or could be.**

- `sto.cleanmgr.upgradediscarded`: Windows says of these files that they are copies of what an upgrade did not move and did not know as system files, and to delete them only when no personal files are missing [VERIFIED: the handler's own text, `setupcln.dll`, Windows 11 26H2]. It was low risk and part of the Deep cleanup preset. It is high risk, `dataloss` and `irreversible`, and in no preset. The lint now refuses a preset that adds an item with either flag by name. `sto.cleanmgr.windowsold` has the `dataloss` flag too.
- `sys.inetcache` and `sys.inetcache.legacy` keep `Content.Outlook`, where classic Outlook puts the attachments you open, and leaves them when it is closed first [VERIFIED: https://learn.microsoft.com/en-us/outlook/troubleshoot/message-body/attachments-issues-outlook]. For Outlook 2013 and later the folder is [INFERENCE: Microsoft's forum answers].
- `app.teams.new` keeps `Backgrounds`, where uploaded meeting backgrounds are [VERIFIED: https://learn.microsoft.com/en-us/microsoftteams/custom-meeting-backgrounds].
- Community rules. 66 entries of winapp2.ini 261121 delete saved passwords, history, cookies or other data that Fettle's own items rate high, and came in as low risk. They are high risk, with the `dataloss` flag and a text that names what is lost. A `FileKey` without a pattern meant every file in the folder and a `RegKey` that ends in `|` the whole key; now the first is left out and the second means the value without a name. An entry with an `ExcludeKey` that Fettle cannot read is left out, where the exclusion used to be dropped and the files it protects deleted. A rule may delete only the kinds of unsaved work its text names. A folder with a backtick in its name now matches its own exclusion.
- The folders behind everything Windows encrypts for you (`Protect`, `Crypto`, `Credentials`, `Vault`, certificates, SSH keys) are a deny zone in every profile, not only in ProgramData, also where a policy has moved AppData. The run folders stay when `-LogRoot` puts them in a folder that is cleaned.
- A file a program is still writing keeps an old time in its folder's listing until it is closed [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/sysinfo/file-times], so the age limit did not hold for it. The file's own times are asked before it is queued or its holder is asked to close.

**Undo.**

- An undo of an edit in an app's settings file puts the whole file back. What the file held until then is now kept in the folder of the undo and named in the log. The same goes for the hosts file and the lines added to it since the run.
- Ctrl+C in the middle of an item lost the undo of what the item had changed already; the journal is saved in a `finally` block, which Ctrl+C still runs [VERIFIED: https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_try_catch_finally].
- A settings file that could not be changed left a journal entry behind, and a later undo put old settings over new ones.
- Ten items whose settings cannot be brought back (`net.firewall`, `net.tcpip`, `net.winsock`, `net.winhttp`, `rep.power`, `sto.ghostdevices`, `app.onedrive.reset`, `exp.startlayout`, `exp.taskbarpins`, `exp.quickaccess`) are flagged `irreversible`, so the question before the run names them.
- A `Runs` key made before 1.14.0 gets today's permissions. Of the protected journals, those of runs that changed nothing are dropped first.
- Each Disk Cleanup item has a line of its own in the log, and the one that destroys traces writes event 1002.

**Security.**

- The registry deny list also refuses what a catalog of your own could still do: take out an antivirus scanner (the providers under `AMSI`) [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/amsi/dev-audience]; turn off the firewall, SmartScreen, Defender's cloud, network protection, controlled folder access or virtualization-based security by policy; choose the update server or stop updates; force an extension into Edge or Chrome; shim a program [VERIFIED: https://attack.mitre.org/techniques/T1546/011/]; and change event channels. No item of the catalog meets one of the new rules. Dropping each of the 68 rules in turn showed that 23 of them could have gone missing without a test noticing; each has a case of its own now.
- A folder whose owner is another account is refused for an elevated run even when its permissions look right: the owner may hold a handle from before. A held folder that is empty could still be turned into a junction, so Fettle keeps a file in it.
- `msiexec` with the path of a package runs that package's actions elevated, so the package must be one that only administrators can change; a share or a web address is refused. The same holds for a transform, a patch, or a DLL it is to load.
- A read-only file is deleted without clearing the attribute first, which its other hard links and a running program would keep.
- `journal.json` in a bug report no longer holds the data of the registry values a run deleted; until now that was in the copy as Base64, where no redaction rule could see it. Account names next to a hyphen, names of the PC's other accounts, and addresses written with `%40` or an apostrophe are replaced as well.

**Apps, services and features.**

- The check for protected apps looks at bundles too. A program installed for one account only is no longer called done when it is still there. A failed uninstaller no longer stops the others, and one that ran out of time is called that.
- A feature Windows did not list is an error, not "already off": SMB 1.0 counted as handled and stayed on.
- Every DISM command that changes Windows has `/NoRestart`, and exit code 3010 counts as done with a restart needed [VERIFIED: https://learn.microsoft.com/en-us/windows-hardware/manufacture/desktop/dism-global-options-for-command-line-syntax].
- `browser.*` history, cookie and password items of Edge and Chrome also clear the copies the browser makes before a new major version, in `Snapshots` [VERIFIED: https://learn.microsoft.com/en-us/deployedge/microsoft-edge-browser-policies/userdatasnapshotretentionlimit].
- In PowerShell 7 clipboard history always failed, and short (8.3) paths were not expanded, so `-LogRoot` with one was refused.
- One path of 260 characters or more made Restart Manager name nobody for all the files of an item; such a path is left out of the question.
- In the Turkish and Azeri formats `%UserProfile%` was not seen as `%USERPROFILE%`, so per-user rules asked for elevation.

**Windows releases.** The notice that a Windows gets no more security updates exists for each release now, by edition, with dates from Microsoft's release and lifecycle pages [VERIFIED: https://learn.microsoft.com/en-us/windows/release-health/windows11-release-information] [VERIFIED: https://learn.microsoft.com/en-us/windows/release-health/release-information]. It appears on the day itself, and on 24H2 it knows Home and Pro (ended October 13, 2026) from Enterprise and Education (October 12, 2027). Windows 10 Home gets Extended Security Updates until October 12, 2027, a year less than organizations [VERIFIED: https://www.microsoft.com/en-us/windows/extended-security-updates]. A build that is not in the table gets no notice.

**New items**, all policies, none pre-checked, all compared with the ADMX files of Windows 11 26H2: `ads.cloudsearch`, `ads.inboxapps.policy`, `ads.spotlight.more`, `ads.tips.policy`, `ads.accountcontent`, `ads.getstarted.policy`, `ads.diaglogs.limit`, `ads.appinventory`, `ads.inking.policy`, `ads.feedback.policy`, `ads.adid.policy` and `ads.settingsbackup`. `ads.inboxapps.policy` is Microsoft's own removal policy (4.11) for News, Weather and Solitaire. Appendix A has their sources' ratings.

**Corrected facts.** `ads.activityfeed` starts at Windows 10 1709 and stops Windows settings backup on Entra joined PCs [VERIFIED: https://learn.microsoft.com/en-us/windows/configuration/windows-backup/]; `ads.consumer` starts at 1607. "User file versions" and "Temporary Sync Files" in Disk Cleanup were described as something else. Removing Internet Explorer 11 stops IE mode in Edge [VERIFIED: https://learn.microsoft.com/en-us/deployedge/edge-ie-mode-faq], and the capability is on Windows 11 too. Shrinking `hiberfil.sys` needs `/size 0` first when the size was set by hand. Deleting all shadow copies takes point-in-time restore along. Five dead links are replaced or dropped, and 14 items cite the page that says what they do.

**The window.** Settings turned `-AppxScope currentuser` into all users, because the letter case differed. Windows 7 and 8.1 have neither icon font and drew every icon as an empty box; they get signs from fonts they have [VERIFIED: https://learn.microsoft.com/en-us/typography/fonts/windows_7_font_list]. Keyboard focus returns to the button after the work, also when Cancel was pressed. Cancel keeps the sizes measured before.

**The command line.** A switch given an empty value stops with exit code 2, where `-Restore` with an empty variable used to open the window, and an empty `-Exclude` protected nothing. So do switches the mode does not use and a `-LogRoot` that cannot be used, which was reported as a crash. `-Analyze` accepts `-CloseLockingApps` and `-DeleteAtRestart`, so the same command line works for the dry run and the run, and says which selected items the run would skip. `-ExportCatalog` writes the byte order mark Excel needs from PowerShell 7 too. The Constrained Language message, which nobody ever saw because the check came after a call that fails there, is shown.

**Performance**, processor time on the test PC, best of three, with the 4,068 community rules:

| Step | Before | After |
|---|---:|---:|
| Import, Windows PowerShell 5.1 | 11.0 s | 7.0 s |
| Import, PowerShell 7 | 10.3 s | 9.3 s |
| Detection of the rules, 5.1 | 6.5 s | 3.9 s |
| Detection of the rules, 7 | 3.4 s | 2.3 s |
| The window's list | 0.88 s | 0.13 s |
| The rows of a report | 1.80 s | 0.74 s |

All 4,544 items are the same, byte for byte, before and after the importer was rewritten for speed, in both. The gain is fewer function calls (about 75 microseconds each in 5.1) and asking each folder once.

**Comments.** Every function has a header. 68 reasons were added where a header only said what a function does, and long comment lines were wrapped; a comparison of all tokens other than comments shows that the code is the same before and after.

**Results.** On Windows 11 Enterprise 26H2 (build 26300.10251), elevated: `-SelfTest` 1919 passed, 0 failed, in Windows PowerShell 5.1 and in PowerShell 7.7.1, and the same where the Appx commands are missing or broken; 1325 passed, 0 failed, with the parts that need Windows switched off. On Linux itself (Ubuntu 24.04, PowerShell 7.6.10) 1323 passed, 0 failed. The one section skipped in the first four compares the importer with a real winapp2.ini; with version 261121 it runs too, and then 1924 pass and none is skipped, in 5.1 and 7. `lint_catalog.py`: 0 errors, 894/894 corpus cases. `ps_static_check.py` and `ps_audit.py`: 0 errors. `mutation_lint.py`: 282/282. The `modes` part of `e2e.ps1`: 30 of 31; the other expects `-Doctor` to find no problem, and Windows PowerShell was started from inside a packaged app, which is what `-Doctor` said. In the packaged PowerShell 7 it finds none. `-List`, `-List -All`, `-About`, `-ExportCatalog`, `-RunReport` and dry runs ended with exit code 0 in both, and the exported catalog is the same, byte for byte. The window was opened and worked: focus after the work and after Cancel, Settings at three heights, every theme, details and filter. The self-test and the read-only modes together reach 451 of the 479 functions, where 54 of 475 were never reached before; most of the other 28 open a window or change the PC. **Nothing was run for real on the test PC:** the parts of `e2e.ps1` that change the machine ran on the hosted runners, where all of its 191 checks pass on Windows Server 2022 and on 2025, `modes` with 31 of 31 [VERIFIED: https://github.com/Truvis/AIP-Fettle/actions/runs/51567483192].

**Known limits.**

- Windows 7, 8.1 and 10 were read, not run. Neither were display scaling other than 100%, a second monitor (the window may be fitted to the wrong one), a contrast theme, a screen reader, and a PC without Windows PowerShell 5.1.
- The driver `UCPD.sys` of Windows 11 names the values behind `ads.widgets` and `ads.newsinterests` and the program `powershell.exe`, so Windows may refuse these writes [INFERENCE: text in the driver, version 4.9.2; not tried]. A refused registry write now has a fix line.
- Sizes are the lengths of the files. A file with several hard links, or a sparse one, frees less.
- The redesigned Windows Search keeps a history of its own, which no item clears yet: the test PC does not have it.
- Image and text generation by apps (`LetAppsAccessSystemAIModels`) has a policy in the templates of 26H2 and no page at Microsoft, so there is no item for it.

### 9.29 Fettle 1.14.2: a review for Windows 10 22H2

Versions 1.13.1 to 1.14.1 were reviewed and run on Windows 11 26H2 and on the runners with Windows Server 2022 and 2025; 9.27 ends with "Not tested: Windows 10". The brief for this one: make sure everything works on Windows 10, fit what a Windows 10 PC is shown and may run to Windows 10, and change nothing on Windows 11. Six reviewers read 1.14.1 for Windows 10 22H2 (build 19045, Windows PowerShell 5.1.19041, .NET Framework 4.8), each with one part: the policy items, Store apps and features, the places where Windows keeps what the items clean, the engine, the run with its journal and diagnostics, and the window. A finding counted only with a trace through the code and, for a fact about Windows, a page of Microsoft's that says it. Each was then checked again before anything changed. Changed code carries "(1.14.2)".

**Nothing was found that fails on Windows 10.** No cmdlet, parameter, .NET or Win32 call, tool switch, font or glyph that build 19045 lacks is used without a guard. What was found are items shown or hidden wrongly there, texts that only fit Windows 11, and one order of steps.

**What Windows 10 is offered.**

- `feat.cap.vbscript` and `feat.cap.wmic` start at build 22000, not 10240. The capability `WMIC~~~~` is listed as "Availability: Windows 11, version 22H2 and later", and no VBScript capability is listed at all [VERIFIED: https://learn.microsoft.com/en-us/windows-hardware/manufacture/desktop/features-on-demand-non-language-fod]; Microsoft announced VBScript as a feature on demand for "future releases of Windows" in October 2023 [VERIFIED: https://learn.microsoft.com/en-us/windows/whats-new/deprecated-features]. On Windows 10 both are parts of Windows that cannot be removed this way. The list of capabilities is only read by Analyze or Run, so until then both items stood in the list as "checked when you analyze". The gate is 22000 and not the release each capability came with (22621, 26100), so that no Windows 11 release changes.
- `ads.cloudcontent` starts at build 19042 (Windows 10 20H2), not 22000. Microsoft's pages disagree: the policy page says "Windows 11, version 21H2 [10.0.22000] and later" [VERIFIED: https://learn.microsoft.com/en-us/windows/client-management/mdm/policy-csp-experience#disablecloudoptimizedcontent], while "What's new in MDM for Windows 10, version 20H2" has "Policy CSP: Added the following nodes: Experience/DisableCloudOptimizedContent" [VERIFIED: https://learn.microsoft.com/en-us/windows/client-management/new-in-windows-mdm-enrollment-management], and `CloudContent.admx` of the Administrative Templates for Windows 10 22H2 defines `DisableCloudOptimizedContent` under the same key with the same value [VERIFIED: https://www.microsoft.com/en-us/download/details.aspx?id=104677, the file unpacked and read]. The templates of the release itself are followed. That build 19045 acts on the value was not tried [INFERENCE].
- `ads.newsinterests` starts at build 18363: "News and interests requires a device running at least Windows 10 (version 1909 or later)" [VERIFIED: https://support.microsoft.com/en-gb/topic/basic-tasks-using-a-screen-reader-with-news-and-interests-a0904adf-3dab-4dfb-8a27-82bc58506a1e].
- `exp.startlayout` starts at build 15063: "Windows 10, version 1507 through the release of version 1607 uses a database for the Tile image information. This is called the Tile Data Layer database. (The feature was deprecated in Windows 10 1703.)" [VERIFIED: https://learn.microsoft.com/en-us/troubleshoot/windows-client/shell-experience/troubleshoot-start-menu-errors]. That the key the item deletes is where 1703 and later keep the layout stays an inference, as before.
- The three `rep.appreset.*` items were and are hidden on Windows 10: "Starting at Windows 10 Insider Preview Build 20215 you get access to the Reset-AppxPackage PowerShell Cmdlet" [VERIFIED: https://learn.microsoft.com/en-us/powershell/module/appx/reset-appxpackage]. The numbers in the README and in section 10 counted them for Windows 10 all the same; they no longer do, and the corpus has Windows 10 22H2 Enterprise as a context of its own.

**What Windows 10 is told.** An item can carry `textBelow`: `{ build; name; description; notes }`, the texts it shows on a Windows below that build (`Set-FettleItemText`, mirrored by `item_text()` in `dev/fettle_ref.py`). The lint allows build 22000 only, and refuses a text that equals the item's own, a text that is never shown, and one that would change what a build from 22000 on shows. Two items with one text each were not an option: they would raise the number of items that every Windows is shown.

- `bloat.ms.screensketch` is "Snip & Sketch" below Windows 11. Snipping Tool became part of that Store package only in build 21354 ("It has been packaged together with Snip & Sketch", https://blogs.windows.com/windows-insider/2021/04/07/announcing-windows-10-insider-preview-build-21354/); on Windows 10 it is a program of its own, which stays [INFERENCE: Microsoft has withdrawn its lists of the apps of each Windows 10 version, so no page pairs the package with the name].
- `bloat.ms.windowssoundrecorder` is "Voice Recorder": "Windows Voice Recorder: A pre-installed app that's used to record sounds" [VERIFIED: https://support.microsoft.com/en-us/windows/experience/platform-variants/media-feature-pack-for-windows-10-11-n-february-2023, Windows 10 tab].
- `sto.restorepoints.old` and `sto.restorepoints.all` leave out the sentence on point-in-time restore: "It requires Windows 11, version 24H2 or later" [VERIFIED: https://support.microsoft.com/en-us/windows/experience/backup-recovery/recovery-options-in-windows].
- `ads.cloudcontent` says "Windows 10 20H2 and later" and notes that the policy page names Windows 11 only.
- A startup item and the Doctor's note on many startup apps say "Task Manager > Startup" (`Get-FettleStartupTabName`): "On the Startup tab in Task Manager" for Windows 10 and "On the Startup apps tab in Task Manager" for Windows 11 [VERIFIED: https://support.microsoft.com/en-us/topic/how-to-perform-a-clean-boot-in-windows-da2f9573-6eec-00ad-2f8a-a97a1807f3dd]. Another page of Microsoft's says "Startup apps" for both; the one that tells them apart is followed.
- About and the Settings window say "high contrast theme" (`Get-FettleContrastName`): "Settings > Ease of Access > High contrast" on Windows 10, "Settings > Accessibility > Contrast themes" on Windows 11 [VERIFIED: https://support.microsoft.com/en-us/windows/change-color-contrast-in-windows-fedc744c-90ac-69df-aed5-c8a90125e696].

**The order of a reset that Explorer keeps in the registry.** `Invoke-FettleRun` stops Explorer once before the items flagged `explorer`, and again only when an item found files in use. Windows starts Explorer again within seconds, and a registry action never counts as in use, so `exp.trayicons` and `exp.startlayout`, which on Windows 10 clear registry keys only, could run under an Explorer that had already read the old state and writes it back when it ends at sign-out: the item said done and nothing was reset. Below build 22000 Explorer is now stopped once more after the last of these items when one of them deleted keys or values. [INFERENCE: nobody saw this happen. The order "delete, then end Explorer" follows from the reason this code gives for stopping Explorer at all, and Microsoft documents neither store.] From build 22000 on nothing changes, as asked; whether the same holds there for the items that are registry only on Windows 11 too was not looked into.

**The notice after Extended Security Updates.** `Get-FettleSupportState` returns their last day as `Esu`, and `Format-FettleSupportText` names it: "Windows 10 22H2 Home has had no security updates since October 14, 2025, or since October 12, 2027 if this PC was enrolled in Extended Security Updates." Until 1.14.1 it would have given the first day alone from October 13, 2027, which is wrong for an enrolled PC ("Both enrollment options provide extended security updates through October 12, 2027", https://www.microsoft.com/en-us/windows/extended-security-updates). Only Windows 10 22H2, LTSB 2016 and LTSC 2021 have such a day in the tables. The dates for builds 19044 and 19045 were read again on the lifecycle pages on December 24, 2026 and are right.

**Windows 10 1507 and 1511.** `Test-FettleAppxSystem` takes a package under the Windows folder for a system app below build 14393, not only below 10240: `SignatureKind` came with 1607 [VERIFIED: https://learn.microsoft.com/en-us/uwp/api/windows.applicationmodel.package.signaturekind]. [INFERENCE: not tried on those builds.]

**Windows 11 is as it was.** A script loads 1.14.1 and 1.14.2 without their entry points and asks each, with its own `Update-FettleApplicability`, for 7 builds from 22000 to 28000, 10 editions, with and without `Reset-AppxPackage`: 140 contexts. In all of them every item's applicability, reason and reason code, the support state and the support notice on four days up to 2032 are the same, and so is every field of every item but the build numbers of the five gates above. The code changes are a build below 22000 (the contrast name, the tab name, the second stop of Explorer), a build below 14393, or a day that no Windows 11 release has. What does change on Windows 11 is the version number and the SHA-256.

**Found right for Windows 10, so that it need not be read again.** All 14 icon glyphs of the window are in Segoe MDL2 Assets, which is the fallback where Segoe Fluent Icons is missing; the window makes no DWM call and needs nothing of .NET Framework 4.8.1. `FileDispositionInfoEx` falls back where it is missing. RedirectionGuard is asked for from build 22000 only. Every `pnputil`, DISM, `powercfg`, `netcfg` and `compact` switch an item uses exists from the build its item starts at. Every policy value offered on build 19045 has the key, name and data of the Windows 10 22H2 templates, and the 14 other items hidden there are documented for Windows 11 only. Every Appx, DISM and capability cmdlet is there or asked for first. The screenshots of the window from Windows Server 2022, which has the fonts and the window frame of Windows 10, show no missing glyph and no clipped text.

**Not changed.** The known issue `explorer-not-restarted` says "choose Run new task", which is in the File menu of Windows 10's Task Manager: no page of Microsoft's was found that says so. `feat.opt.internet-explorer-optional-amd64` cannot show on a 32-bit Windows 10, whose feature presumably has another name: no page names it, and the capability item covers Internet Explorer there. `Microsoft.Windows.SecHealthUI`, the Windows Security app of Windows 10, is not on the list of protected apps by name; it is kept out as a system app. Seen in passing and the same on Windows 11, so left alone here: `Invoke-FettleHandler_EventLogs` leaves out logs of the type `Analytic`, and the name in .NET is `Analytical`.

**Still to be tried on a Windows 10 22H2 PC.** None was within reach of this review.

- `-SelfTest`, `-Doctor`, `-List -All` and a dry run of every item, as for 1.13.1 (9.23), elevated and not.
- `Get-WindowsCapability -Online -Name WMIC*` and `-Name VBSCRIPT*` return nothing.
- On Enterprise or Education, the Group Policy editor shows "Turn off cloud optimized content" under Windows Components, Cloud Content.
- Run `sys.thumbcache` and `exp.trayicons` together, sign out and in: the choices of the notification area are back to their defaults, and the log has "Explorer stopped" twice.
- The window in a dark theme (`-Theme Graphite`): the title bar, maximized and restored, and Settings after a change of theme. The screenshots from the runners are all of the Light theme.
- The Start menu names "Snip & Sketch" and "Voice Recorder" for the two packages.

**Results.** `lint_catalog.py`: 0 errors, 894/894 corpus cases. `ps_static_check.py`: 0 errors. `ps_audit.py`: 0 errors, 84 review notes. `mutation_lint.py`: 287/287, five of them new (four for `textBelow`, one that offers WMIC on Windows 10 again). `-SelfTest`: 1944 passed, 0 failed, on Windows Server 2022 (build 20348.6019) and on 2025 (build 26100.34034), in Windows PowerShell 5.1 and in PowerShell 7.6.11, and 1348 on Linux (Ubuntu 24.04, PowerShell 7.4.6 and 7.6.10); 25 more than 1.14.1 in each. `e2e.ps1`: 192/192 on each runner. The one new check plants a value in `TrayNotify`, runs `exp.trayicons` and counts "Explorer stopped" in the log: twice on Windows Server 2022, where Explorer was running again a second later, and once on 2025. That shows the second stop is made below build 22000 and not from it on; whether it keeps the old state from coming back is for a Windows 10 PC to show.

### 9.30 Fettle 1.14.3: the name of the type of an analytic log

9.29 ends its "Not changed" with a line seen in passing: `Invoke-FettleHandler_EventLogs` leaves out logs of the type `Analytic`, and the name in .NET is `Analytical`. This version confirms it, says what it did and did not do, and fixes it. Changed code carries "(1.14.3)".

**What was wrong.** The handler kept a log when `@('Analytic', 'Debug') -notcontains [string]$_.LogType` held. With `-ListLog`, `Get-WinEvent` "returns **EventLogConfiguration** objects" [VERIFIED: https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.diagnostics/get-winevent], whose `LogType` is declared as `System.Diagnostics.Eventing.Reader.EventLogType` [VERIFIED: https://learn.microsoft.com/en-us/dotnet/api/system.diagnostics.eventing.reader.eventlogconfiguration.logtype], an enumeration of Administrative (0), Operational (1), Analytical (2) and Debug (3) [VERIFIED: https://learn.microsoft.com/en-us/dotnet/api/system.diagnostics.eventing.reader.eventlogtype, also in its version for .NET Framework 4.8]. As text a value is its name: PowerShell 7.4.6 gives `Analytical` for `[string]` and inside a string [MEASURED: Ubuntu 24.04, where the type loads from System.Diagnostics.EventLog.dll]. Windows PowerShell 5.1 gives the same: the self-test asks it for the four names, and passed in 5.1.20348 and 5.1.26100 on the runners [MEASURED: Windows Server 2022 and 2025]. So the comparison with `Analytic` never matched, and of the two types only debug logs were kept out by it.

**What it did, and what it did not.** Less than the line suggests. `log.eventlogs` asks for every log, `-ListLog *` without `-Force`, and then the cmdlet leaves both types out before Fettle's check is reached: "By default, the `Get-WinEvent` cmdlet excludes these logs unless you specify the full name of a debug or analytic log" [VERIFIED: the page above, under `-Force`, in its versions for 5.1 and for 7]. In the source of 7.4.6, `ProcessListLog` skips a log of either type when the pattern has a wildcard and `-Force` is absent, and returns it when the pattern is its full name [VERIFIED: https://github.com/PowerShell/PowerShell/blob/v7.4.6/src/Microsoft.PowerShell.Commands.Diagnostics/GetEventCommand.cs]. `log.eventlogs.security` asks for Security alone. So neither item of the catalog cleared an analytic log, in any version [INFERENCE: from the page and the source; not tried on Windows, and the source of 5.1 is not public]. The handler's own check is the only one when `args.only` names a log in full, which a catalog given with `-CatalogPath` can do: an analytic log named there, with records, was archived and cleared, against the handler's comment. A debug log named there was left alone, as intended.

**The change.**

- `$script:FettleEventLogTypesKept` is `@('Analytical', 'Debug')`, and the handler compares `[string]$_.LogType` with it. The cast stays, so a type that arrives as text compares as one that arrives as an `EventLogType` does.
- The handler's comment says who leaves these logs out in which case.
- For both event log items of the catalog, the logs cleared are those of 1.14.2 [INFERENCE: as above]. No item, text or other code changed.

**The checks.**

- The self-test, in a part that runs on every OS: with stand-ins for `Get-WinEvent` and for the search for wevtutil, a dry run without archives over seven logs, each with another power of two as its size, so that the bytes say which logs would be cleared. The stand-in returns a log of any type, as the cmdlet does for a full name, so only the handler's check is tried. Asked as `log.eventlogs` asks, the two ordinary logs with records would be cleared (sizes 3) and not the analytic one, the debug one, the empty one, the one without a record count or Security; with `args.only` naming an analytic, a debug and an operational log, the operational one alone (size 2). Both are run with the types as text and as `EventLogType` values. Two more checks ask PowerShell for the four names of the type and hold the list against them. With `'Analytic'` put back in the list, 5 of the 6 checks fail; with the old line put back in the handler, 4 (3 and 2 logs, sizes 7 and 6).
- `dev/fettle_ref.py` has the four names (`EVENT_LOG_TYPES`) and the two that are kept (`EVENT_LOG_TYPES_KEPT`). `lint_catalog.py` refuses a name in the engine's list that is none of the four, a list that differs from the mirror, and a handler that does not compare with the list.
- `mutation_lint.py` plants three bugs in the engine for it: the old name in the list, analytic logs dropped from the list, and the old line in the handler.

**Not done.** On Windows only the runners ran it, with the self-test and the end-to-end tests there were; no Windows 10 or 11 PC was within reach. `dev/e2e.ps1` has no case with an analytic log, which would need one enabled and written to on the runner. Not looked into: whether `wevtutil cl` clears an analytic log that is enabled. The description of `log.eventlogs` says "every event log channel that has records, except Security" and does not name the two types; it was left as it is, since no text was to change.

**Results.** `lint_catalog.py`: 0 errors, 894/894 corpus cases. `ps_static_check.py`: 0 errors. `ps_audit.py`: 0 errors, 85 review notes (one more: the block of the new checks). `mutation_lint.py`: 290/290, three of them new. `-SelfTest`: 1950 passed, 0 failed, on Windows Server 2022 (build 20348.6019) and on 2025 (build 26100.34034), in Windows PowerShell 5.1 and in PowerShell 7.6.11, and 1354 on Linux (Ubuntu 24.04, PowerShell 7.4.6); 6 more than 1.14.2 in each.

### 9.31 Fettle 1.14.4: Windows 10, a second round

The owner asked for the points that 9.29 left open to be settled, and for a deeper look at everything that is Windows 10's own. Five researchers each took one part: the open points, settings and policies that only Windows 10 has, its apps, programs and leftovers, the kinds of Windows 10 that Windows 11 does not have (32-bit, ARM64, the long-term editions, N, S mode, Home), and the build gates of the long-term releases. Proof was a page of Microsoft's that was fetched and kept, or Microsoft's own Group Policy templates: those of all fourteen Windows 10 releases, 1507 to 22H2, were downloaded from microsoft.com/download and every policy the catalog writes was looked up in the templates of the release it is offered on. Each finding was read again in the file or the page before anything changed. As in 1.14.2, nothing may change on Windows 11. Changed code carries "(1.14.4)".

**Nothing was found that fails**, on 22H2 or on any kind of Windows 10 that was read. Of the policy values offered on LTSB 2016 (build 14393) and LTSC 2019 (17763), each is defined in that release's own templates but `DisableSpotlightCollectionOnDesktop`, a value for Windows 11 that the notes of `ads.spotlight.more` already name.

**Two items for Windows 10 alone** (`os.max` 19045), which brings the catalog to 478 items.

- `ads.livetiles` sets `NoTileApplicationNotification` = 1 under `HKCU\Software\Policies\Microsoft\Windows\CurrentVersion\PushNotifications`: "applications and system features won't be able to update their tiles and tile badges in the Start screen", for Pro, Enterprise, Education and IoT Enterprise from "Windows 10, version 1803 [10.0.17134]" [VERIFIED: https://learn.microsoft.com/en-us/windows/client-management/mdm/policy-csp-notifications#disallowtilenotification]. `WPN.admx` of the 22H2 templates has the value as a user policy with 1 for enabled. Windows 11 has no live tiles: "Live Tiles are no longer available" [VERIFIED: https://www.microsoft.com/en-us/windows/windows-11-specifications]. The template says Windows 8; the later release, the page's, is the gate. Not tried: whether a tile that shows content goes back to its icon at once, and whether Home acts on the value, which Microsoft does not list for it.
- `ads.meetnow` sets `HideSCAMeetNow` = 1 under `HKCU\Software\Microsoft\Windows\CurrentVersion\Policies\Explorer`: "the Meet Now icon isn't displayed in the system notification area" [VERIFIED: https://learn.microsoft.com/en-us/windows/configuration/taskbar/policy-settings#remove-the-meet-now-icon]. `Taskbar.admx` of the 22H2 templates has it as a user policy. Meet Now started Skype calls, and Skype was retired on May 5, 2025 [VERIFIED: https://support.microsoft.com/en-us/skype/skype-is-retiring-in-may-2025-what-you-need-to-know]. The gate, build 18362, is read from the template's label "19H1" [INFERENCE]. Not tried: whether a build 19045 of today still shows the icon.

**Hidden on Windows 10.** `ads.copilot.legacy` starts at build 22000. Copilot in Windows came to Windows 10 22H2 Home and Pro with KB5032278 on November 30, 2023 ("This only applies to devices that run Home or Pro editions (non-managed business devices)", https://support.microsoft.com/en-us/servicing/os/windows-10/2023/11/november-30-2023-kb5032278-os-build-19045-3758-preview), never to 21H2 or LTSC 2021, where the item was offered. A year later it was gone: "These changes were applied to Windows 10 PCs in November 2024. This update replaced the legacy Copilot in Windows experience" [VERIFIED: https://learn.microsoft.com/en-us/windows/client-management/manage-windows-copilot], and "The TurnOffWindowsCopilot policy isn't for the new Copilot experience" [VERIFIED: https://learn.microsoft.com/en-us/windows/client-management/mdm/policy-csp-windowsai]. So on a Windows 10 with the updates of November 2024 or later the item changes nothing, and `bloat.ms.copilot` removes the app. A gate cannot name an update, so a Windows 10 that has taken none since then loses the item too. The same is true of Windows 11 22H2 and 23H2 since October 2024; there the item stays, as nothing was to change.

**Gates of older Windows 10 releases.** Fifteen `os.min` values now name the release the mechanism came with. All are below build 22000.

| Item | Was | Is | Why |
|---|---|---|---|
| `ads.settingsbackup` | 19041 | 19045 | The feature needs "Windows 10, version 22H2 build 19045.6216 or later" [VERIFIED: https://learn.microsoft.com/en-us/windows/configuration/windows-backup/]; the policy page's 19041.6141 is a revision that no build below 19044 has. |
| `ads.tailored` | 10240 | 15063 | `DisableTailoredExperiencesWithDiagnosticData` is in no templates before 1703, and the policy page says "Windows 10, version 1703 [10.0.15063]" [INFERENCE: the per-user switch came with the feature]. |
| `ads.ceip` | 19041 | 10240 | `CEIPEnable` is in `ICM.admx` of every release from 1507 on, "At least Windows Vista". 19041 was the release in which the policy became settable through MDM, and Fettle writes the registry. |
| `ads.websearch.policy` | 17134 | 14393 | `ConnectedSearchUseWeb` is in `Search.admx` of every release, "Microsoft Windows 8.1 or later", and Microsoft's guide to limiting connections lists it for 1607 and later. 17134 was the release of its MDM node. |
| Steps Recorder, WordPad, PowerShell ISE, Windows Fax and Scan, Paint (`feat.cap.*`) | 10240 | 19041 | "Availability: Windows 10, version 2004 and later" (Paint: "version 2004") [VERIFIED: https://learn.microsoft.com/en-us/windows-hardware/manufacture/desktop/features-on-demand-non-language-fod, for each of the eleven] |
| `feat.cap.mathrecognizer` | 10240 | 17763 | "Windows 10, version 1809 and later" |
| `feat.cap.xps.viewer` | 10240 | 17134 | "Windows 10, version 1803 and later" |
| `feat.cap.onecoreuap.onesync` | 10240 | 16299 | "Windows 10, version 1709 and later" |
| `feat.cap.browser.internetexplorer`, `feat.cap.analog.holographic.desktop` | 10240 | 15063 | "Windows 10, version 1703 and later" |
| `feat.cap.app.support.quickassist` | 10240 | 14393 | "Windows 10, version 1607 until Windows 11 Insider Preview build 22572" |

The eleven capability items are the finding of 9.29 for WMIC and VBScript again: before the capability existed they stood in the list as "checked when you analyze". `ads.ceip` and `ads.websearch.policy` were hidden on LTSC 2019 and LTSB 2016 although their policy is there. Not changed: `ads.privacy.applaunch` (10240), whose page lists `Start_TrackProgs` under 1703 while the value is older [INFERENCE], and `feat.cap.media.windowsmediaplayer`, which the Features on Demand page does not list. The corpus has LTSC 2019 and LTSB 2016 as contexts now, and nine more items with the contexts they apply in.

**Texts for Windows 10** (`textBelow`).

- `ads.settingsbackup`: on Windows 10 22H2 the backup "is an opt-in feature that is disabled by default" [VERIFIED: https://techcommunity.microsoft.com/blog/windows-itpro-blog/windows-backup-for-organizations-is-now-available/4441655], so the description says that on a PC nobody manages the item changes nothing.
- `ads.ceip`: without "Windows 10 2004 and later", which no longer is its gate.
- `ads.suggestions`: without the Phone Link pane of Start, which needs "A PC running Windows 11 or later" [VERIFIED: https://support.microsoft.com/en-us/windows/apps/phonelink/mobile-device-in-start-menu]. Account notifications and the Windows Backup app are on Windows 10 too (KB5029331, KB5036979) and stay in the text.
- `ads.cloudcontent`: Microsoft's guide to limiting connections lists the policy for "Windows 10, version 1607 or later, or Windows 11" and adds "This must be done within 15 minutes after Windows 10 or Windows 11 is installed" [VERIFIED: https://learn.microsoft.com/en-us/windows/privacy/manage-connections-from-windows-operating-system-components-to-microsoft-services]; the note says that on a PC already in use it may change nothing. Whether build 19045 acts on the value is still not known.
- The known issue `explorer-not-restarted`: "choose More details if Task Manager opens small, then File > Run new task" below build 22000 (`Get-FettleIssueTable`): "go to File > Run new task, type explorer.exe, and press Enter" [VERIFIED: https://support.microsoft.com/en-us/windows/hardware/display-graphics/troubleshooting-blank-screens-in-windows].

**Extended Security Updates for Windows 10 Pro.** Pro got the last day of the organizations' program alone, October 10, 2028. The program for individuals takes Pro as well, "Devices need to be running Windows 10, version 22H2 Home, Professional, Pro Education, or Workstations edition", and ends on October 12, 2027 [VERIFIED: https://www.microsoft.com/en-us/windows/extended-security-updates]; the three years are for "Enterprise, Education, and Pro in Commercial use" [VERIFIED: https://learn.microsoft.com/en-us/lifecycle/faq/extended-security-updates]. Fettle cannot tell a Pro PC used at home from one of a small firm, so `Get-FettleSupportState` keeps both days (`EsuPersonal` beside `Esu`), the Doctor says until when each program runs (`Format-FettleEsuDetail`), and once both have ended the notice names both. Home, Enterprise and Education are as before. Not settled: whether Extended Security Updates are sold for Windows 10 IoT Enterprise 22H2, which no page read names; it keeps the organizations' day.

**Looked at and not added.**

- The Windows 10 Update Assistant. Microsoft documents how to remove it, also by deleting `C:\Windows10Upgrade` and `C:\Windows\UpdateAssistant` ("Removing these two folders uninstalls the Windows 10 Update Assistant from the system", https://support.microsoft.com/en-us/servicing/os/windows-10/2020/11/some-versions-of-windows-10-display-a-notification-to-install-the-latest-version). An item through its own uninstaller needs the entry's name and the permissions of its folder, which only a PC shows, and Fettle does not uninstall a program by deleting its folder.
- A block of the new Outlook (`BlockedOobeUpdaters`, which Microsoft documents for Windows 10 alone): the updates that install it are of January and February 2025, and "After the package is removed, Windows updates won't reinstall new Outlook" (https://learn.microsoft.com/en-us/microsoft-365-apps/outlook/get-started/control-install), which `bloat.ms.outlookforwindows` does.
- Keeping Windows 11 away with the target version policy: Microsoft documents it for Pro and up and says "If you don't update this before the device reaches end of service, the device will automatically be updated once it's 60 days past end of service for its edition" (https://learn.microsoft.com/en-us/windows/deployment/update/waas-wufb-group-policy). 22H2 reached that day on October 14, 2025.
- Reminders of the end of support and of Extended Security Updates: no page of Microsoft's has a switch for them. KB5001716, which shows them, also serves Windows 11, comes back with Windows Update, and warns of something true.
- Microsoft Update Health Tools (KB4023057): for Windows 11 too, and "required".
- Cortana (retired in 2023), the People bar and Windows Ink Workspace suggestions (features Microsoft has stopped), Edge Legacy and Internet Explorer policies (removed in 2021 and retired in 2022).
- News and interests and search highlights on Home: Microsoft documents no per-user value for either.

**Read and found right for Windows 10.** On 32-bit Windows 10 Fettle starts, takes Program Files for both program folders, asks for the registry view the OS has, and the three embedded C# sources have no field that assumes an 8-byte pointer. Edition gates give every N, Education, Pro Education, Workstation and long-term edition what its family gets. The N editions hide every media item. Every end-of-support date for builds 10240 to 19045 and for the four long-term releases matches the lifecycle pages of December 24, 2026. All 35 app packages Microsoft lists for Windows 10 are items or protected, and every option of Disk Cleanup that Microsoft names is an item or is cleaned by Fettle's own means.

**Still open, each for a Windows 10 PC.** Those of 9.29, and:

- Whether build 19045 acts on `DisableCloudOptimizedContent`.
- Whether a current 19045 shows the Meet Now icon, and what live tiles show right after the policy is set.
- The entry "Windows 10 Update Assistant" in Apps & features, and `icacls C:\Windows10Upgrade`.
- `Get-AppxPackage *LanguageExperiencePack* | Format-List Name, IsFramework, IsResourcePackage, NonRemovable, SignatureKind` on a PC with a second display language: if none of these marks it, "other installed apps" would offer the display language for removal. The same on Windows 11.
- `Get-AppxPackage -AllUsers *SecHealthUI*` for the name of the Windows Security package, and on a 32-bit PC `Get-WindowsOptionalFeature -Online | ? FeatureName -like 'Internet-Explorer*'`. No page of Microsoft's names either.
- Windows 10 on ARM64: which Windows PowerShell it has, and whether `Add-Type` compiles there.

**Not for this round, because Windows 11 has it too.** `ads.copilot.legacy` on Windows 11 22H2 and 23H2, and `ads.settingsbackup` before 26H2, change nothing on an updated PC. `feat.opt.recall` starts at build 10240. `Invoke-FettleHandler_LocalGpoReset` looks for `gpupdate.exe` after it has moved the folders away. `$script:FettleEditionNames` has no names for some N, Eval and Single Language editions, which then show their `EditionID`. Windows in S mode cannot start Fettle at all, since it does not run `powershell.exe` [VERIFIED: https://learn.microsoft.com/en-us/windows-hardware/manufacture/desktop/windows-10-s-planning]; the README says so now.

**Windows 11 is as it was, but for two numbers.** The comparison of 9.29, 1.14.3 against 1.14.4 in 140 contexts from build 22000 on: every item that 1.14.3 has is applicable or not for the same reason, with the same texts, and the support state and notice are the same. The two new items are in the list of each as "only up to Windows 10 22H2 (build 19045)", so the total a Windows 11 PC is told is 478, and two more are counted as not for this Windows version.

**The chart of the catalog** in the README is drawn again from the catalog, in the same layout and colours; the type is Inter, since the container it was made in has no Segoe UI.

**Results.** `lint_catalog.py`: 0 errors, 894/894 corpus cases. `ps_static_check.py`: 0 errors. `ps_audit.py`: 0 errors, 85 review notes. `mutation_lint.py`: 292/292, two of them new (live tiles on Windows 11, the legacy Copilot item on Windows 10). `-SelfTest`: 1994 passed, 0 failed, on Windows Server 2022 (build 20348.6019) and on 2025 (build 26100.34034), in Windows PowerShell 5.1 and in PowerShell 7.6.11, and 1398 on Linux (Ubuntu 24.04, PowerShell 7.4.6 and 7.6.10); 44 more than 1.14.3 in each. `e2e.ps1`: 192/192 on each runner. The check of the fix for an Explorer that did not restart took the Windows 10 wording on Windows Server 2022 (build 20348) and the unchanged one on 2025, each as it should.

## 10. Relevance: what Fettle shows on a given PC

Fettle hides what cannot matter on the PC it runs on and says why. Hidden items stay one click away ("Show items that do not apply here" in the GUI, `-List -All` in a console). A selected item that does not apply is reported as skipped with its reason, never dropped silently.

| How visibility is decided | Items |
|---|---|
| Limited by Windows build or edition beyond "Windows 7 SP1 and later" (catalog `os`, `editions`) | 284 |
| Explicit detection: shown only when the app, package, feature, service or file exists | 340 |
| Implicit detection: hidden when a run would change nothing | 89 (38 regvalue, 32 files, 12 regkey, 5 files + regkey, 1 regkey + regvalue, 1 task) |
| Always shown (commands and procedures that cannot be checked without running them, and per-user values also written for new accounts) | 49 |

**Windows build and edition.** Every item carries the oldest build it was checked for (section 9.4); a gated item also carries the newest build and the editions Microsoft documents for it. Editions are matched as `EditionID` prefixes, so `Professional` also covers Pro N and Pro for Workstations, and `Enterprise` covers LTSC [INFERENCE: those editions report `ProfessionalN`, `ProfessionalWorkstation` and `EnterpriseS`]. A gate records what Microsoft documents, not proof that Windows ignores the value elsewhere. Some policies are honoured on Home too, but Fettle follows the documentation, so an item hidden by edition can be shown but not run. This review corrected three gates and added one gated item (section 4.14): search highlights reach back to Windows 10 20H2, Widgets excludes Home, the legacy Copilot item stops at 23H2, and Windows 10's News and interests is now an item of its own. On 24H2 Copilot is a Store app that the policy does not control [INFERENCE: Microsoft calls the policy legacy and points to removing or blocking the app, https://learn.microsoft.com/windows/client-management/manage-windows-copilot].

Applicable items per Windows context, before checking what is installed (the same contexts the corpus tests use):

| Context | Build | EditionID | Applicable | Hidden by build, edition or host |
|---|---|---|---|---|
| Windows 10 22H2 Home | 19045 | Core | 439 of 478 | 23 not for this Windows version, 16 not for this edition |
| Windows 10 22H2 Pro | 19045 | Professional | 450 of 478 | 23 not for this Windows version, 5 not for this edition |
| Windows 10 22H2 Enterprise | 19045 | Enterprise | 455 of 478 | 23 not for this Windows version |
| Windows 10 Enterprise LTSC 2021 | 19044 | EnterpriseS | 454 of 478 | 24 not for this Windows version |
| Windows 10 Enterprise LTSC 2019 | 17763 | EnterpriseS | 440 of 478 | 38 not for this Windows version |
| Windows 10 Enterprise 2016 LTSB | 14393 | EnterpriseS | 425 of 478 | 53 not for this Windows version |
| Windows 11 23H2 Home | 22631 | Core | 446 of 478 | 20 not for this edition, 12 not for this Windows version |
| Windows 11 24H2 Home Single Language | 26100 | CoreSingleLanguage | 445 of 478 | 27 not for this edition, 6 not for this Windows version |
| Windows 11 24H2 Pro | 26100 | Professional | 463 of 478 | 9 not for this edition, 6 not for this Windows version |
| Windows 11 24H2 Pro for Workstations | 26100 | ProfessionalWorkstation | 463 of 478 | 9 not for this edition, 6 not for this Windows version |
| Windows 11 24H2 Enterprise | 26100 | Enterprise | 472 of 478 | 6 not for this Windows version |
| Windows 11 24H2 Enterprise multi-session | 26100 | ServerRdsh | 472 of 478 | 6 not for this Windows version |
| Windows 11 25H2 Education | 26200 | Education | 472 of 478 | 6 not for this Windows version |
| Windows 11 IoT Enterprise LTSC 2024 | 26100 | IoTEnterpriseS | 471 of 478 | 6 not for this Windows version, 1 not for this edition |
| Windows 11 24H2 Pro, PowerShell 7 without the Appx module | 26100 | Professional | 297 of 478 | 166 not available in this PowerShell host, 9 not for this edition, 6 not for this Windows version |
| Windows 10 22H2 Pro, named for having no Reset-AppxPackage (no Windows 10 has it; 9.29) | 19045 | Professional | 450 of 478 | 23 not for this Windows version, 5 not for this edition |
| Windows 7 SP1 Home Premium | 7601 | HomePremium | 196 of 478 | 282 not for this Windows version |
| Windows 7 SP1 Professional | 7601 | Professional | 196 of 478 | 282 not for this Windows version |
| Windows 8.1 | 9600 | Core | 207 of 478 | 271 not for this Windows version |
| Windows 8.1 Pro | 9600 | Professional | 207 of 478 | 271 not for this Windows version |

**Installed or not.** Items with detection rules appear only when their browser, app, package, optional feature, service or file is present. This review added detection to eight existing items: the Paint and Notepad AI policies (their apps), the Store cache reset (the Store), the search index rebuild (the WSearch service), saved Wi-Fi profiles (the profile store), the two hibernation items (`hiberfil.sys`) and the Local Group Policy reset (a `Registry.pol` or per-user policy folder).

**Nothing to do.** An item without detection rules is probed when every action can be checked without side effects: files, registry keys and values, and scheduled tasks. Stopping a process counts as preparation, not work. The item is hidden as "nothing to clean" or "already set" only when a run would change nothing, and the probes lean towards showing:

- A file pattern counts any matching file, whatever its age, keep list or exclusions. A recursive folder counts any entry at all.
- A value counts as set only with the same type and exactly the same data. The writer uses the same comparison to report "already done", so the two cannot disagree.
- Anything Fettle cannot read counts as present. Without elevation, an admin item or an all-users item is never proven empty, because a standard user cannot see everything it would touch.
- Per-user values that Fettle also writes to the Default user profile are not probed, since that would mean loading the hive. Those nine items always show.

The GUI re-checks the selected items before every run, and "Re-check this PC" refreshes the list after a cleanup.

**Managed PCs.** Fettle detects domain join through `Win32_ComputerSystem.PartOfDomain` [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/cimwin32prov/win32-computersystem]. It detects Microsoft Entra join from subkeys under `CloudDomainJoin\JoinInfo`, and Intune enrollment from an `Enrollments` entry whose `ProviderID` is `MS DM Server` [INFERENCE: community scripts such as https://www.powershellgallery.com/packages/IntuneEnrollmentRepair/1.0.8/Content/IntuneEnrollmentRepair.psm1; Microsoft documents neither layout]. Policy items stay visible on a managed PC, because the organization may want them. The GUI shows a banner, each policy item warns that the next policy refresh can overwrite it, the run confirmation counts them, and the run log records it. Other MDM products use other `ProviderID` values and are not recognized.

**Copilot+ PCs.** Click to Do and the Settings agent ship only on Copilot+ PCs [INFERENCE: Microsoft presents both as Copilot+ PC experiences; the WindowsAI CSP lists the policies without a hardware condition]. Windows offers no documented way for a script to tell such a PC apart. Community scripts guess from device names; Fettle does not, so both items say so instead, and elsewhere their policy values are simply never read.

## 11. Running Fettle and reporting problems

### 11.1 Running Fettle

**Requirements.** Windows PowerShell 5.1 is included in Windows 10 from version 1607 and in Windows 11 [VERIFIED: https://learn.microsoft.com/en-us/powershell/scripting/windows-powershell/wmf/setup/install-configure]. Windows 8.1 and Windows 7 SP1 need Windows Management Framework 5.1 first; on Windows 7 that means the .NET Framework 4.5.2 or later and no WMF 3.0 (section 9.4). Windows 10 before 1607 has an older PowerShell and no WMF 5.1 package, so it needs a Windows update first [INFERENCE: the install page lists 5.1 as included from 1607 and offers no Windows 10 download]. Use 64-bit PowerShell on 64-bit Windows: Fettle refuses the 32-bit copy, and it refuses sessions in Constrained Language mode. Elevate for system items; per-user items run without elevation.

**Getting the file.** Save `Fettle.ps1` to a folder of its own and compare its SHA-256 with the value published with it before anything else. Fettle refuses to run through `irm ... | iex` (section 9.5). Windows client editions default to the `Restricted` execution policy, which runs no scripts, and `-ExecutionPolicy` on the `powershell.exe` command line sets the policy for that process only [VERIFIED: https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_execution_policies], so the commands below change nothing else on the PC. Check the hash on the machine that downloaded the file:

```powershell
# Windows (PowerShell)
(Get-FileHash .\Fettle.ps1 -Algorithm SHA256).Hash
```

```zsh
# macOS (zsh or bash, BSD userland)
shasum -a 256 Fettle.ps1
```

```bash
# Linux (bash, GNU coreutils)
sha256sum Fettle.ps1
```

```fish
# Linux (fish): identical to bash
sha256sum Fettle.ps1
```

`Get-FileHash` prints upper case and the others lower case, so compare without regard to case. Then, on Windows only (Fettle cleans Windows, so these commands have no macOS or Linux form), clear the mark of the web and start with the doctor:

```powershell
Unblock-File .\Fettle.ps1
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\Fettle.ps1 -Doctor
```

**A safe order.** Each step adds risk only after the one before it came back clean:

1. `-Doctor` changes nothing on the PC. Fix every `fail` and read every `warn`; run it elevated to see restore points as well (section 11.3).
2. `-SelfTest` exits 0 when every test passes and saves its output under `%LOCALAPPDATA%\Fettle\selftest`.
3. `-List`, then `-Analyze -Preset safe`, show what applies to this PC and what a run would do, without changing anything.
4. `-Run -Category 'System cleanup' -MaxRisk low`, one category at a time, in a VM or after a backup; then read the run's `fettle.log`.
5. `-Restore <run folder>` once, to see the undo work before you need it.

PowerShell 7 runs the first six parts of the self-test on macOS and Linux too, which checks a copy before it reaches Windows:

```powershell
# Windows (PowerShell 7)
pwsh -NoProfile -File .\Fettle.ps1 -SelfTest
```

```zsh
# macOS (zsh)
pwsh -NoProfile -File ./Fettle.ps1 -SelfTest
```

```bash
# Linux (bash): identical to macOS
pwsh -NoProfile -File ./Fettle.ps1 -SelfTest
```

```fish
# Linux (fish): identical to bash
pwsh -NoProfile -File ./Fettle.ps1 -SelfTest
```

**Where output goes.** Everything lives under `%LOCALAPPDATA%\Fettle`, and `-LogRoot` moves only the runs:

| Folder | Contents |
|---|---|
| `runs\<yyyyMMdd-HHmmss>-analyze` | `fettle.log`, and the report as `report.json`, `report.html` and `report.csv` |
| `runs\<yyyyMMdd-HHmmss>-measure` | the same, for the window's Measure space, which also runs when the window opens unless Settings turned that off (1.11.0, section 9.20). `-BugReport` passes these over when it picks the newest run |
| `runs\<yyyyMMdd-HHmmss>-restore` | `fettle.log` and the output of the tools it starts (`proc\`) |
| `runs\<yyyyMMdd-HHmmss>-run` | `fettle.log`, `report.json`, `journal.json` (written even when nothing was journaled), captured tool output (`proc\`), and the backups a run makes: registry exports, event log archives, the hosts file, Local Group Policy and moved shortcuts. An elevated run's folder is readable by you and changed only by administrators, and its event log archives are for administrators only |
| `selftest` | `selftest-<timestamp>.log` for each `-SelfTest`; the self-test's doctor check also creates `runs` if it is missing |
| `crash` | `crash-<timestamp>.log` for each unexpected error |
| `bugreports` | a folder and a zip for each `-BugReport` (section 11.4) |
| `HKLM\SOFTWARE\Fettle\Runs\<run folder name>` | the protected copy of an elevated run's undo journal, for the newest 100 runs (section 9.6, F2) |

Exit codes are 0 for success; 1 for failed or partial items, a failed self-test or doctor check, or an unexpected error; and 2 for a usage or precondition error. PowerShell itself ends with 1 when it does not know a switch or refuses its value; started with `-Command` instead of `-File`, every code but 0 becomes 1 [VERIFIED: https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_powershell_exe]. Elevated runs (not `-Analyze`) also write Application log events 1000 to 1003 (section 7).

### 11.2 Known issues and fixes

Fettle 1.14.1 carries 64 known issues (31 verified, 6 inference, 27 Fettle's own checks). After each item that failed, finished partly or was skipped, Fettle takes the first issue in the table's order that matches the item's message. An issue can match:

- an HRESULT written in hex;
- an exit code written in decimal after words such as "exit code";
- a negative 32-bit number, compared as unsigned the same way as the other codes;
- a text pattern;
- a locked, denied or refused count.

Small codes such as DISM's 87 match only when the message names their tool, because every program gives them its own meaning. Specific causes come before general ones, so a Windows Update folder that is in use gets the Windows Update fix rather than the general access-denied one. The lint checks the table, and 81 shared cases check the matching (section 8).

**Language.** Codes and counts match on any Windows. Text patterns are English: Fettle's own messages always match them, but a Windows or .NET message in another display language may not, and the item then shows no fix line [INFERENCE: Windows and .NET translate their error text; HRESULTs and exit codes do not change]. Most run issues also carry codes, so most still match.

#### Before Fettle starts (3)

PowerShell refuses the file before any of Fettle runs, so these fixes appear only here and in the help.

| Issue | Recognized by | Fix | Evidence |
|---|---|---|---|
| `execution-policy`: PowerShell refuses to run the script | text matching `running scripts is disabled on this system` or `is not digitally signed` | Check the file, run Unblock-File .\Fettle.ps1 once, then start it with powershell.exe -ExecutionPolicy Bypass -File .\Fettle.ps1, which changes the policy for that process only. If Group Policy sets the policy, ask IT. | verified: [1](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_execution_policies), [2](https://learn.microsoft.com/powershell/module/microsoft.powershell.security/set-executionpolicy) |
| `antivirus-blocked`: Antivirus blocks the script | text matching `contains malicious content and has been blocked` or `ScriptContainedMaliciousContent` | Fettle contains commands security tools watch for, such as clearing event logs and deleting shadow copies. Compare the file's SHA-256 with the one published with it; if they match and you trust it, ask whoever runs your antivirus to allow it. Do not turn antivirus off to run Fettle. | verified: [1](https://learn.microsoft.com/en-us/archive/blogs/poshchap/security-focus-defending-powershell-with-the-anti-malware-scan-interface-amsi) |
| `powershell-too-old`: This PowerShell is older than 5.1 | text matching `requires.{0,40}5\.1`. WMF 5.1 has no package for Windows 10; that versions 1507 and 1511 get 5.1 only by updating Windows is inferred from the install page, which lists 5.1 as included from 1607. | Install Windows Management Framework 5.1. On Windows 7 SP1, first install .NET Framework 4.5.2 or later and make sure WMF 3.0 is not installed. Windows 10 includes 5.1 from version 1607 and Windows 11 always does; on an older Windows 10, update Windows. | verified: [1](https://learn.microsoft.com/powershell/module/microsoft.powershell.core/about/about_requires), [2](https://learn.microsoft.com/en-us/powershell/scripting/windows-powershell/wmf/setup/install-configure), [3](https://www.microsoft.com/en-us/download/details.aspx?id=54616), [4](https://learn.microsoft.com/en-us/previous-versions/powershell/scripting/windows-powershell/wmf/whats-new/release-notes) |

#### While Fettle starts (7)

Fettle stops before it reads the PC. Its earliest checks run before the table is loaded, so their messages carry the fix themselves; later ones print the fix from the table.

| Issue | Recognized by | Fix | Evidence |
|---|---|---|---|
| `log-folder`: Fettle cannot write its run folder | text matching `cannot create the run folder` or `cannot write to the log folder` | Pass -LogRoot with a folder you can write to, for example -LogRoot "$env:USERPROFILE\FettleRuns". Not a temp folder: cleaning it would take the undo of your runs. | Fettle's own check |
| `catalog-invalid`: The catalog cannot be loaded | text matching `cannot load catalog` or `unsupported catalog schema` | Leave out -CatalogPath to use the embedded catalog, or fix the JSON file. .\Fettle.ps1 -ExportCatalog items.csv lists the fields every item has. | Fettle's own check |
| `no-desktop`: The window cannot open in this session | text matching `needs a desktop session` or `has no WPF` | Run Fettle from a signed-in desktop session, or use -List, -Analyze and -Run in this console. Services, SYSTEM and remote sessions have no desktop, and Server Core has no WPF. | verified: [1](https://learn.microsoft.com/en-us/windows/desktop/Services/interactive-services), [2](https://learn.microsoft.com/en-us/windows-server/administration/server-core/what-is-server-core) |
| `not-from-file`: Fettle was not started from a saved file | text matching `not started from a saved file` | Save Fettle.ps1 to a folder, check its SHA-256, and run that file. Running it through Invoke-Expression (irm \| iex) is not supported. | Fettle's own check |
| `powershell-32bit`: 32-bit PowerShell on 64-bit Windows | text matching `from 64-bit PowerShell` | Start 64-bit Windows PowerShell (C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe), not the copy under SysWOW64. | Fettle's own check |
| `constrained-language`: PowerShell runs in Constrained Language mode | text matching `Fettle needs FullLanguage` | WDAC or AppLocker restricts this session. Fettle does not work around it; ask IT whether it may run here. | Fettle's own check |
| `windows-8`: Windows 8 and Windows Server 2012 are not supported | text matching `\(build 9200\) are not supported` | On Windows 8, install the free Windows 8.1 update, then Windows Management Framework 5.1. Windows Server 2012 has the same build number and is refused too. | verified: [1](https://learn.microsoft.com/en-us/powershell/scripting/windows-powershell/wmf/setup/install-configure) |

#### While items run (46)

Matched after each item that failed, finished partly or was skipped; the fix is printed beside the result.

| Issue | Recognized by | Fix | Evidence |
|---|---|---|---|
| `pending-restart`: Windows is waiting for a restart to finish servicing | `0x800F0806` or exit code 6824 from `dism.exe`; text matching `pending operations`. DISM reports "The operation could not be completed due to pending operations" (CBS_E_PENDING, 0x800F0806). Microsoft does not document the code on a reference page; the meaning comes from DISM and CBS log output. -Doctor looks for a pending restart before anything runs. | Restart Windows, then run the item again. Right after a cumulative update, restart a second time before running servicing items. | inference: [1](https://learn.microsoft.com/en-us/answers/a/1260848), [2](https://techcommunity.microsoft.com/t5/configuration-manager/windows-10-0-18362-145-kb4498523-dism-fails-offline-resetbase/m-p/665329), [3](https://learn.microsoft.com/en-ca/sysinternals/downloads/pendmoves), [4](https://techtarget.com/searchenterprisedesktop/blog/Windows-Enterprise-Desktop/Second-Reboot-Fixes-DISM-StartComponentCleanup-Error-6824) |
| `repair-source-missing`: DISM could not find the files it needs to repair Windows | `0x800F081F`; text matching `source files could not be found`. 0x800F081F is CBS_E_SOURCE_MISSING. | Connect to the internet so DISM can use Windows Update, or use installation media of the same Windows version: DISM /Online /Cleanup-Image /RestoreHealth /Source:<folder> /LimitAccess. On Windows 11 also: Settings > System > Recovery > Reinstall now, which keeps apps, files and settings. On a managed PC, ask IT about 'Specify settings for optional component installation and component repair'. | verified: [1](https://learn.microsoft.com/en-us/troubleshoot/windows-server/installing-updates-features-roles/fix-windows-update-errors), [2](https://learn.microsoft.com/en-us/windows-hardware/manufacture/desktop/configure-a-windows-repair-source?view=windows-11), [3](https://learn.microsoft.com/en-us/windows/release-health/status-windows-11-26h2) |
| `repair-download-failed`: DISM could not download repair content | `0x800F0906`; text matching `source files could not be downloaded`. 0x800F0906 is CBS_E_DOWNLOAD_FAILURE. | Check the internet connection, proxy and WSUS settings, then run the item again, or give DISM a /Source as for 0x800F081F. | verified: [1](https://learn.microsoft.com/en-us/troubleshoot/windows-server/installing-updates-features-roles/fix-windows-update-errors), [2](https://learn.microsoft.com/en-us/troubleshoot/windows-client/application-management/dotnet-framework-35-installation-error) |
| `repair-blocked-by-policy`: Group Policy stops Windows from downloading repair content | `0x800F0907` | Ask IT to allow downloads in the policy 'Specify settings for optional component installation and component repair', or give DISM a /Source. | verified: [1](https://learn.microsoft.com/en-us/troubleshoot/windows-client/application-management/dotnet-framework-35-installation-error), [2](https://learn.microsoft.com/en-us/windows-hardware/manufacture/desktop/net-framework-35-deployment-errors-and-resolution-steps?view=windows-11) |
| `component-store-corrupt`: The Windows component store is damaged | `0x80073712` or `0x800F0831`. 0x80073712 is ERROR_SXS_COMPONENT_STORE_CORRUPT and 0x800F0831 is CBS_E_STORE_CORRUPTION. | Run the item 'Repair the Windows image (DISM RestoreHealth)', then this item again. If RestoreHealth fails as well, %windir%\Logs\CBS\CBS.log names the damaged files. | verified: [1](https://learn.microsoft.com/en-us/troubleshoot/windows-server/installing-updates-features-roles/fix-windows-update-errors) |
| `dism-option-unsupported`: This Windows version's DISM does not support the option | exit code 87 from `dism.exe`. Exit code 87 is ERROR_INVALID_PARAMETER ("The parameter is incorrect"), which DISM returns for an option it does not know. | Fettle offered the item on a build that cannot run it, which is a Fettle bug: report it with .\Fettle.ps1 -BugReport. | inference: [1](https://learn.microsoft.com/en-us/windows/win32/debug/system-error-codes--0-499-) |
| `app-removal-refused`: Windows refused to remove the app | `0x80073CFA`. 0x80073CFA is ERROR_REMOVE_FAILED. | Apps that are part of Windows cannot be removed with Remove-AppxPackage. For other apps, sign out and back in and try again; the AppXDeployment-Server event log gives the reason. | verified: [1](https://learn.microsoft.com/windows/win32/appxpkg/troubleshooting), [2](https://learn.microsoft.com/en-sg/windows/msix/desktop/managing-your-msix-deployment-troubleshooting) |
| `app-in-use`: The app is in use | `0x80073D02`. 0x80073D02 is ERROR_PACKAGES_IN_USE. | Close the app and anything that uses it, or sign out and back in, then try again. | verified: [1](https://learn.microsoft.com/windows/win32/appxpkg/troubleshooting), [2](https://devblogs.microsoft.com/insidemsix/msix-servicing-while-in-use/) |
| `app-change-blocked`: A policy blocks app changes on this PC | `0x80073D01` | Group Policy or an app control policy blocks the change. Ask IT. | verified: [1](https://support.microsoft.com/en-us/kb/4341045) |
| `appx-module`: The Appx module does not load in this PowerShell | `0x80131539`; text matching `Appx module does not load` or `Operation is not supported on this platform` | Run Fettle in Windows PowerShell 5.1: start it without -NoRelaunch, or from powershell.exe. Whether PowerShell 7 loads Appx depends on the PowerShell and Windows versions, so Fettle checks instead of assuming. | verified: [1](https://learn.microsoft.com/en-us/powershell/windows/module-compatibility), [2](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_windows_powershell_compatibility) |
| `dism-module`: Features on Demand cannot be listed in this PowerShell 7 | text matching `Features on Demand could not be listed in this PowerShell 7 host`. Microsoft lists the Dism module as natively compatible with PowerShell 7, but on the test PC `Get-WindowsCapability` failed there with "Class not registered" (0x80040154) while Windows PowerShell 5.1 listed the features (section 9.10, W6). Since 1.14.1 Fettle loads the module through Windows PowerShell there, so this appears only where that is closed (9.28). | Run Fettle in Windows PowerShell 5.1: start it without -NoRelaunch, or from powershell.exe. Get-WindowsCapability failed in this PowerShell 7 host; Windows PowerShell 5.1 lists the same features. | Fettle's own check |
| `windows-update-busy`: Windows Update is busy | text matching `(?=.*(SoftwareDistribution\|catroot2)).*(being used by another process\|denied)` | Wait until Windows Update has finished downloading or installing, or restart Windows, then run the reset again. | inference: [1](https://learn.microsoft.com/en-us/windows/deployment/update/windows-update-resources) |
| `restore-point-failed`: Windows could not create a restore point | text matching `System Protection may be off` or `restore point.{0,20}failed` | Turn on System Protection for the system drive (System Properties > System Protection > Configure), or run Enable-ComputerRestore -Drive "$env:SystemDrive\" in an elevated Windows PowerShell 5.1. If Group Policy turns System Restore off, ask IT. Fettle still runs, without a restore point to fall back on. | verified: [1](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.management/enable-computerrestore?view=powershell-5.1), [2](https://learn.microsoft.com/windows/win32/api/srrestoreptapi/nf-srrestoreptapi-srsetrestorepointw), [3](https://learn.microsoft.com/windows/client-management/mdm/policy-csp-admx-systemrestore), [4](https://learn.microsoft.com/en-us/previous-versions/windows/embedded/ff793976(v=winembedded.60)) |
| `service-disabled`: A Windows service this needs is disabled | `0x80070422`; text matching `because it is disabled` or `service is disabled`. 1058 (0x80070422 as an HRESULT) is ERROR_SERVICE_DISABLED. | Set the service back to its default start type, for example Set-Service -Name VSS -StartupType Manual, then run the item again. | verified: [1](https://learn.microsoft.com/en-us/windows/win32/debug/system-error-codes--1000-1299-) |
| `blocked-by-app-control`: An app control policy blocks a Windows tool Fettle starts | `0x800704EC`; text matching `blocked by group policy` or `Application Control policy has blocked`. 1260 (0x800704EC as an HRESULT) is ERROR_ACCESS_DISABLED_BY_POLICY. | AppLocker, Windows Defender Application Control or Software Restriction Policies block it. Ask IT; Fettle does not work around these policies. | verified: [1](https://learn.microsoft.com/en-us/windows/win32/debug/system-error-codes--1000-1299-) |
| `tool-missing`: A Windows tool is missing from this installation | text matching `\.exe not found in ` | This Windows image does not include the tool, which is common on Windows Server without the Desktop Experience and on trimmed images. The item cannot run here; the rest of Fettle still works. | inference: [1](https://learn.microsoft.com/en-us/windows-server/administration/server-core/what-is-server-core) |
| `disk-full`: The disk is full | `0x80070070`; text matching `not enough space on the disk`. 112 (0x80070070) is ERROR_DISK_FULL. | Free space on the system drive (Fettle's own cache items are a good start), then run the item again. | verified: [1](https://learn.microsoft.com/en-us/windows/win32/debug/system-error-codes--0-499-) |
| `path-too-long`: A path is too long for this PowerShell | `0x800700CE`; text matching `path, file name, or both are too long` | Delete that folder by hand, or shorten the path that contains it. Turning on 'Enable Win32 long paths' helps only programs that declare long path support. | inference: [1](https://learn.microsoft.com/windows/win32/fileio/maximum-file-path-limitation) |
| `wmi-not-answering`: WMI is not answering | `0x80041010`, `0x8004100E` or `0x800706BA`; text matching `Invalid class`, `Invalid namespace` or `RPC server is unavailable` | Run winmgmt /verifyrepository in an elevated prompt. If it says the repository is not consistent, run the item 'Verify WMI repository, salvage only if inconsistent', then try again. | verified: [1](https://learn.microsoft.com/en-ie/Windows/Win32/wmisdk/winmgmt), [2](https://techcommunity.microsoft.com/blog/askperf/wmi-repository-corruption-or-not/375484) |
| `timed-out`: The tool took longer than Fettle allows | text matching `timed out after` | Run the item again when the PC is idle and on mains power. If it keeps timing out, restart Windows first; a stuck servicing operation is the usual cause. | Fettle's own check |
| `locking-app-did-not-close`: A program holding files did not close | text matching `did not close: `. Restart Manager sends WM_QUERYENDSESSION, then WM_ENDSESSION and WM_CLOSE; without RmForceShutdown a program that returns FALSE cancels the shutdown. | Fettle asked it to close the way installers do, and it declined or did not finish in time, often because of unsaved work. Switch to it, save, close it yourself, then run the item again. Fettle never forces a program closed. | verified: [1](https://learn.microsoft.com/en-us/windows/win32/rstmgr/guidelines-for-applications), [2](https://learn.microsoft.com/en-us/windows/win32/api/restartmanager/nf-restartmanager-rmshutdown) |
| `locking-app-not-closable`: A program holding files is one Fettle does not close | text matching `not asked to close \(`. Restart Manager reports each program's type (RM_APP_TYPE); type 0 can only be force closed. For a service it requests a stop and then calls TerminateProcess whether or not the stop succeeded (CrowdStrike). | Fettle never asks services, Explorer, console programs, Windows session processes, programs in other sessions or its own PowerShell to close: Restart Manager ends a service even when the stop fails, and a console program stops whatever it runs. Close the program yourself (run Fettle as administrator if it runs elevated), or restart Windows and run the item first. | verified: [1](https://learn.microsoft.com/en-us/windows/win32/api/restartmanager/ne-restartmanager-rm_app_type), [2](https://www.crowdstrike.com/en-us/blog/windows-restart-manager-part-1/) |
| `restart-delete-refused`: Files in use were not queued for deletion at restart | text matching `not queued for deletion at restart` or `could not be queued for deletion at restart`. MoveFileEx with MOVEFILE_DELAY_UNTIL_REBOOT records the path in PendingFileRenameOperations, for administrators and LocalSystem only; Windows deletes it right after AUTOCHK, by path. | Queuing needs Fettle to run as administrator, and covers only files where nobody but administrators can change the file or a folder above it. Temp folders never qualify, because Windows deletes queued files by path at startup with full rights. Restart Windows, then run the item again before opening anything else. | verified: [1](https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-movefileexw) |
| `restart-manager-failed`: Restart Manager could not answer | text matching `Restart Manager could not`. A user session can have at most 64 Restart Manager sessions open. ERROR_SEM_TIMEOUT (121) means Restart Manager could not get its registry mutex. | Another installer may be using Restart Manager, it may have too many sessions open (Win32 error 353), or Windows may need a restart (Win32 error 121). Let running installs finish or restart Windows, then run the item again. | verified: [1](https://learn.microsoft.com/en-us/windows/win32/api/restartmanager/nf-restartmanager-rmstartsession) |
| `app-file-in-use`: An app's settings file is in use, so its history stayed | text matching `in use: .* \(close the app and run the item again\)`. The file is opened alone (no sharing) to be edited; a sharing violation (32) means another program has it open. | The app, or Windows for it, has the file open. Close the app and run the item again: Fettle never closes it for an app history item. If Notepad is closed and its settings are still in use, sign out and back in, then run the item again. | Fettle's own check |
| `files-in-use`: Files are in use | `0x80070020` or `0x80070021`; text matching `being used by another process`; a `locked` count. 32 is ERROR_SHARING_VIOLATION and 33 is ERROR_LOCK_VIOLATION. Fettle asks Restart Manager (RmGetList) which programs hold the files. | Fettle names the programs that hold them. Close those (often a browser, Teams or Office) and run the item again, or tick 'Ask programs holding files to close' in Settings (-CloseLockingApps). Where only administrators can change the files, -DeleteAtRestart (also in Settings) deletes them at the next restart. Otherwise restart Windows and run the item before opening anything else. | verified: [1](https://learn.microsoft.com/en-us/windows/win32/debug/system-error-codes--0-499-), [2](https://learn.microsoft.com/en-us/windows/win32/api/restartmanager/nf-restartmanager-rmgetlist) |
| `access-denied`: Windows denied access | `0x80070005`; text matching `access is denied` or `access to the (?:path\|registry key) .* is denied`; a `denied` count. 5 is ERROR_ACCESS_DENIED. | Run Fettle as administrator for system items. If it already runs elevated, the files are protected by their owner, by antivirus or by Controlled folder access; Windows Security > Protection history shows blocks. For a registry setting: your organization's policy, or Windows itself, protects it. | verified: [1](https://learn.microsoft.com/en-us/windows/win32/debug/system-error-codes--0-499-), [2](https://learn.microsoft.com/defender-endpoint/controlled-folders) |
| `needs-admin`: The item needs administrator rights | text matching `needs? elevation` or `elevated permissions are required` | Run Fettle as administrator: right-click Windows PowerShell and choose 'Run as administrator', or use 'Restart as administrator' in the window. | Fettle's own check |
| `elevated-other-account`: Fettle runs elevated as a different account | text matching `elevated as a different account` or `which is not the signed-in user` | Per-user items would act on that administrator's profile, so Fettle skips them. Run them from the account whose profile you want cleaned; on a PC with Administrator protection, run Fettle without administrator rights for them. | Fettle's own check |
| `run-folder-redirected`: The run folder leads somewhere else | text matching `the (run\|bug report) folder .* leads to .* through a link` | An elevated Fettle will not write its log, backups, undo journal or bug report through a junction, symbolic link, mounted folder or subst drive. For runs, pass -LogRoot with a plain folder on a local drive; for a bug report, run -BugReport from a PowerShell that is not elevated. If nothing on this PC should create links in your profile, find out what did. | Fettle's own check |
| `root-redirected`: A folder Fettle cleans leads somewhere else | text matching `refused root-redirected` | Fettle skipped it: the folder, or one above it, is a junction, link, mounted folder or subst drive, so the files are not where the path says. Clean the real folder instead. | Fettle's own check |
| `delete-redirected`: A folder turned into a link while Fettle was deleting | text matching `delete refused: .* now leads outside`. Elevated deletes go through SafeFs: each entry is opened without following a final link, and the handle is checked with GetFinalPathNameByHandle before it is deleted. | Fettle refused to delete through it. A junction swapped in during a clean is how elevated cleaners are tricked into deleting system files; if nothing on this PC should do that, find out what created it. | verified: [1](https://www.zerodayinitiative.com/blog/2022/3/16/abusing-arbitrary-file-deletes-to-escalate-privilege-and-other-great-tricks), [2](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-getfinalpathnamebyhandlew) |
| `unsafe-delete-unavailable`: Safe deletes are unavailable, so some folders were skipped | text matching `unsafe-delete-unavailable`, `safe deletes are unavailable` or `needs the safe write helper` | Fettle could not compile its safe delete helper (an app control policy can block the compiler Add-Type uses), so an elevated run leaves alone folders other accounts can write to. Run the item without elevation for your own folders, or allow Add-Type. | Fettle's own check |
| `command-not-allowlisted`: The catalog asked for a command Fettle does not run | text matching `command-not-allowlisted` | Only the commands Fettle's own catalog runs are allowed; a catalog loaded with -CatalogPath cannot add others. Run that command yourself if you need it. | Fettle's own check |
| `registry-value-denied`: The catalog asked to change a protected registry value | text matching `registry-value-denied` | Fettle never writes the values Windows reads to start programs, or the switches that keep User Account Control, Defender and logging on, whatever the catalog says. Make that change yourself if you really need it. | Fettle's own check |
| `restore-not-protected`: An elevated undo needs the protected journal | text matching `has no administrator-protected journal` | Undo runs made without elevation, or by Fettle 1.3 or earlier, from a PowerShell that is not elevated. An elevated undo only replays journals that only administrators can change, so a program running as you cannot plant changes for it to make. | Fettle's own check |
| `restore-needs-elevation`: That run was made as administrator | text matching `was made as administrator\. Run the undo` | Undo it from an elevated PowerShell: its journal and backups are protected, and only an elevated undo replays them. | Fettle's own check |
| `journal-not-trusted`: The protected undo journal can be changed by other accounts | text matching `so the undo journal in it is not trusted` | Something changed the permissions on HKLM\SOFTWARE\Fettle. Find out what, reset them (SYSTEM and Administrators full control, Users read), or undo the run by hand from the exports in its registry folder. | Fettle's own check |
| `backup-changed`: A backup changed after the run | text matching `was changed after the run` | Fettle does not restore from a backup whose SHA-256 differs from the one it recorded. Find out what changed it before restoring that file by hand. | Fettle's own check |
| `winapp2-app-data`: A winapp2 rule reached app data it was not marked for, and Fettle left it | text matching `refused winapp2-app-data` | Nothing to fix: the rest of the rule ran. A winapp2 rule may delete unsaved work, captures, bookmarks or app libraries only when the import marked it 'loses data', so the run confirmation names it first. This rule's paths were not recognized as reaching them; report the rule's name with -BugReport. | Fettle's own check |
| `app-file-history-elsewhere`: The app keeps that history in another file, so Fettle left it | text matching `refused refuse-key: `. The keys that mean this are the item's refuseKeys; Total Commander's RedirectSection=<file> moves a section's entries to that file. | Nothing changed, and nothing is wrong: the app keeps that history in another file, which a key in this settings file names (Total Commander's RedirectSection). Fettle edits only the files the item lists, so it left both. Clear the history in the app itself. | Fettle's own check |
| `app-file-left`: An app's settings file was not as expected, and Fettle left it | text matching `refused` and one of the in-place edit reasons (9.13) other than `refuse-key`, then `: `. The reasons are listed under in-place edits in REFERENCE.md. | Nothing changed in that file: Fettle edits an app's settings file only when it reads exactly as expected. A read-only file stays; clear its read-only attribute to have it edited. For any other reason (the word after 'refused'), report it with .\Fettle.ps1 -BugReport, which names the reason, not what the file holds. | Fettle's own check |
| `guardrail-refused`: Fettle's guardrails refused part of the item | text matching `refused by guardrails`, `protected package` or `is a system package`; a `refused` count | This is deliberate: Fettle will not touch that location or package. If you think it should be allowed, report it with .\Fettle.ps1 -BugReport. | Fettle's own check |
| `explorer-not-restarted`: Explorer did not restart | text matching `Explorer did not restart` | Press Ctrl+Shift+Esc, choose Run new task, enter explorer.exe and leave 'Create this task with administrative privileges' unticked; or sign out and back in. | Fettle's own check |
| `journal-missing`: That run has no undo journal | text matching `no journal\.json` | Point -Restore at the folder of a run that changed something (its name contains -run). Analyze runs change nothing, so they have no journal. | Fettle's own check |
| `private-registry`: Changes made from here would not reach Windows | text matching `keeps what is changed from there in a private copy of the registry`. Windows gives a packaged (MSIX) app, and every program started from it, a private copy of what it writes under HKCU and of new files under AppData, unless its manifest turns that off. A run from such a terminal would report its changes as done and Windows would never see them. Windows Terminal and the packaged PowerShell 7 turn it off. | Start Fettle from outside that app: right-click the Start button, choose Terminal (Admin) or Windows PowerShell (Admin), and run the same command there. | verified: [1](https://learn.microsoft.com/en-us/windows/msix/desktop/flexible-virtualization), [2](https://learn.microsoft.com/en-us/windows/msix/desktop/desktop-to-uwp-behind-the-scenes) |

#### Found by -Doctor (7)

Conditions `-Doctor` reports before anything runs.

| Issue | Recognized by | Fix | Evidence |
|---|---|---|---|
| `os-out-of-support`: This Windows version no longer gets security updates | `-Doctor` | Fettle runs, but no cleanup makes an unsupported Windows safe to use online. Plan a move to a supported version. | verified: [1](https://learn.microsoft.com/en-us/lifecycle/products/windows-7), [2](https://learn.microsoft.com/en-us/lifecycle/products/windows-81) |
| `managed-device`: Your organization manages this PC | `-Doctor` | Policy items can be overwritten at the next policy refresh. Check with IT before changing policies here. | Fettle's own check |
| `controlled-folder-access`: Controlled folder access is on | text matching `controlled folder access` | It does not trust PowerShell, so it can stop Fettle changing files in protected folders such as Documents and the Desktop. Blocks appear in Windows Security > Protection history. The only way through is adding PowerShell as an allowed app, which lets every script through, so decide that with whoever manages the PC. | verified: [1](https://learn.microsoft.com/defender-endpoint/controlled-folders), [2](https://learn.microsoft.com/en-us/defender-endpoint/enable-controlled-folders), [3](https://learn.microsoft.com/en-us/defender-endpoint/controlled-folder-access-overview) |
| `low-disk-space`: The system drive is almost full | `-Doctor` | Free some space: Fettle's cache items, Storage Sense (Settings > System > Storage) or moving files elsewhere. Microsoft notes that low disk space can slow a PC down. | verified: [1](https://support.microsoft.com/en-us/help/4002019) |
| `startup-apps`: Many apps start when you sign in | `-Doctor` | Turn off the ones you do not need in Task Manager > Startup apps, or select them under Fettle's Startup apps. | verified: [1](https://support.microsoft.com/en-us/help/4002019) |
| `long-uptime`: Windows has not restarted for a while | `-Doctor` | Restart Windows so updates finish installing; Microsoft lists restarting among its performance tips. | verified: [1](https://support.microsoft.com/en-us/help/4002019) |
| `disk-health`: A disk reports a health problem | `-Doctor` | Back up your files now, then check the disk with its maker's tool; Windows marks a disk unhealthy when it expects it to fail. | inference: [1](https://learn.microsoft.com/en-us/powershell/module/storage/get-physicaldisk) |

#### Anything else (1)

What Fettle prints when nothing else matches.

| Issue | Recognized by | Fix | Evidence |
|---|---|---|---|
| `unexpected-error`: Fettle stopped with an error it does not recognise | nothing else matching | Run .\Fettle.ps1 -Doctor to check for known problems, then .\Fettle.ps1 -BugReport and attach the zip to your bug report. | Fettle's own check |

### 11.3 -Doctor

`.\Fettle.ps1 -Doctor` reads the conditions behind the known issues. It changes nothing apart from creating the run folder when it is missing, and creating and deleting one test file there and one test key under `HKCU\Software`. It prints each finding as ok, info, warn or fail, with the fix, and exits 1 when any check fails. A step that cannot load (this PC's details, the catalog, a provider) becomes a failed check with its fix, so the doctor still reports the rest. `-BugReport` includes the same checks.

| Check | How | Reported as | Issue |
|---|---|---|---|
| Fettle | Version and the file's SHA-256 | info | |
| Windows and PowerShell | Version, edition and build; PowerShell version, edition and bitness | info | |
| Execution policy | `Get-ExecutionPolicy -List`; Group Policy sets the MachinePolicy and UserPolicy scopes [VERIFIED: https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_execution_policies] | warn when Group Policy sets it | `execution-policy` |
| Mark of the web | A `Zone.Identifier` stream on `Fettle.ps1` | info | `execution-policy` |
| Elevation | The token, and how many applicable items need it | warn when not elevated | `needs-admin` |
| Account | Elevated as someone other than the signed-in user | warn | `elevated-other-account` |
| Support | The build and edition against the dates of their last security updates (9.28) | warn | `os-out-of-support` |
| Management | Domain, Entra and Intune (section 10) | info | `managed-device` |
| Appx | The module loads, on Windows 8 and later | warn when it does not | `appx-module` |
| Restart | `Component Based Servicing\RebootPending` and `WindowsUpdate\Auto Update\RebootRequired` under `HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion` [INFERENCE: the keys servicing tools check; Microsoft documents neither]; then `PendingFileRenameOperations` [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-movefileexw] | warn; info for file renames alone | `pending-restart` |
| System Restore policy | `DisableSR` = 1 under `HKLM\SOFTWARE\Policies\Microsoft\Windows NT\SystemRestore` [VERIFIED: https://learn.microsoft.com/en-us/previous-versions/windows/embedded/ff793976(v=winembedded.60)] | warn | `restore-point-failed` |
| Restore points | The `SystemRestore` class in `root\default`, when elevated | warn when there are none; info when the class cannot be read (PowerShell 7.7 with `-NoRelaunch` is refused, 9.10 W8) | `restore-point-failed` |
| Controlled folder access | `EnableControlledFolderAccess` from `Get-MpPreference`, when Defender's module is present [VERIFIED: https://learn.microsoft.com/en-us/defender-endpoint/enable-controlled-folders] | warn in block mode; info in audit and partial modes | `controlled-folder-access` |
| Services | `Start` = 4, disabled [VERIFIED: https://learn.microsoft.com/windows-hardware/drivers/install/hklm-system-currentcontrolset-services-registry-tree], for Windows Modules Installer, Volume Shadow Copy, the software shadow copy provider, Windows Event Log, WMI, Task Scheduler, and from Windows 8 the AppX Deployment Service | warn | `service-disabled` |
| WMI | `Win32_OperatingSystem` through CIM | fail when it does not answer | `wmi-not-answering` |
| Run folder | Creates and deletes a test file; elevated, also whether the folder leads through a link | fail when it cannot, or when a run would refuse the folder | `log-folder` |
| Registry | Makes a key under `HKCU\Software` that is gone at the next restart, asks WMI for it, and deletes it (1.14.1) | fail when WMI does not see it | `private-registry` |
| Free space | The system drive | warn under 1 GB | `disk-full` |
| Disk Cleanup | `cleanmgr.exe` in System32 | info when missing | `tool-missing` |
| Window | SYSTEM, session 0, a non-interactive or remote session, no WPF | info | `no-desktop` |
| Antivirus | `AntiVirusProduct` in `root\SecurityCenter2` [ASSUMPTION: an undocumented namespace that Windows Security Center fills on client editions; Fettle reports nothing when it is missing] | info | |
| Loading | This PC's details, the catalog, startup apps, scheduled tasks, other installed apps, and which items apply | ok with counts, or fail with the matched fix | from the error |
| Free space, startup apps, uptime, disks | Under 10% free on the system drive; ten or more startup apps; seven or more days since the last restart; `Get-PhysicalDisk` health | warn for space and disks, info for the rest | `low-disk-space`, `startup-apps`, `long-uptime`, `disk-health` |

The performance row is new in 1.4 and only reads; if it stops on something unexpected, that becomes an info check instead of stopping the doctor. 1.6.0 removed the security posture and persistence rows that 1.4 added (4.16, 9.11).

### 11.4 Reporting a bug

`.\Fettle.ps1 -BugReport`, or "Report a bug..." in the window, writes a folder under `%LOCALAPPDATA%\Fettle\bugreports` and a zip next to it. The console prints where they are; the window opens Explorer at `BUG.md`. Fill in its first three sections, read the folder, and attach the zip to your bug. Nothing is uploaded. By default the report covers the newest run; `-RunFolder` picks another, and `-LogRoot` points it at runs kept elsewhere. When PowerShell is elevated, the folder is made so that only administrators can change it (you can still read it) and the zip goes inside it (section 9.6, F6).

| File | Contents | Limit |
|---|---|---|
| `BUG.md` | What happened, the steps and what you expected (yours to fill in), then the environment, the doctor results, the run's summary, items that failed or have a known fix, the last warnings and errors in `fettle.log`, the self-test summary, and which files were included or left out | |
| `environment.txt` | Fettle's version, SHA-256 and size; Windows version and edition; 64-bit OS and process; culture; PowerShell, CLR and .NET Framework release; execution policy; elevation; domain, Entra and Intune; the Appx module; the session; which version-specific commands exist | |
| `doctor.txt` | The `-Doctor` checks | |
| `fettle.log` | The run's log | last 4 MB |
| `report.json`, `journal.json` | The run's results, and its undo journal without the data of registry values (1.14.1) | left out above 16 MB |
| `proc-NNNN-out.txt` | Output of the Windows tools the run started | 256 KB each, 100 files and 4 MB in all |
| `window.log` | The window's log pane, from the window only | |
| `selftest.log` | The newest self-test log | last 2 MB |
| `crash.log` | The newest crash log | last 1 MB |

The run's backups (registry exports, event log archives, the hosts file, Local Group Policy, moved shortcuts and, since 1.14.0, the app files a run edited) are never included. They hold the person's data, not diagnostics, and `BUG.md` lists them as left out.

**Redaction.** Every file passes through one set of rules, applied in this order:

1. Email addresses become `<EMAIL>`, also with `%40` for the @ (1.14.1).
2. This PC's own names, longest first: OneDrive folders become `<ONEDRIVE>`, the current profile `<USERPROFILE>` and other profiles `<PROFILEn>` (8.3 short names included), accounts `<ACCOUNT>` or `<ACCOUNTn>` with or without their domain, the computer and DNS names `<COMPUTER>`, and domains `<DOMAIN>`. Paths match up to a path boundary and names as whole words (for an account an underscore or a hyphen ends one too), without regard to case, and paths also match with doubled backslashes, as JSON and command lines write them.
3. The domain part of `S-1-5-21-...` and Entra `S-1-12-1-...` SIDs becomes `<ID>`. The RID stays, so built-in accounts remain recognizable.
4. Any other folder name under `\Users\`, or under a custom profile root, becomes `<USER>`, except Public, Default, Default User and All Users.

JSON files are decoded one string at a time, so escaped paths are caught too, and strings that did not change keep their exact encoding. The static check rejects any write in the bug report code that bypasses these rules, and 48 shared cases pin each rule (section 8).

**What redaction does not catch.** It replaces identities, not content [INFERENCE: from the rules above]:

- Wi-Fi network names, IP and MAC addresses, and server, share, printer and app names stay as they are.
- An account name that is also an ordinary word is replaced wherever it appears as a word, so a log can read oddly. The exceptions are generic names such as Administrator and SYSTEM.
- A folder under `\Users\` that is not a profile on this PC and has a space in its name is only partly replaced.

Read the folder before you share it.

## Appendix A. Item inventory (generated from the catalog)

### System cleanup (26)

| Group | Item | id | Windows | Risk | Pre-checked | Admin | Effect | Evidence |
|---|---|---|---|---|---|---|---|---|
| Temporary files | Current user temp folder (%TEMP%) | `sys.temp.user` | 7 SP1 and later | safe | yes |  | frees space | verified |
| Temporary files | Temp folders of all user profiles | `sys.temp.allusers` | 7 SP1 and later | low |  | yes | frees space | verified |
| Temporary files | Windows temp folder (C:\Windows\Temp) | `sys.temp.windows` | 7 SP1 and later | safe | yes | yes | frees space | verified |
| Temporary files | Store app temporary data | `sys.temp.appx` | 8 and later | safe | yes |  | frees space | verified |
| Temporary files | WinINet cache (INetCache) | `sys.inetcache` | 8 and later | safe | yes |  | frees space | community |
| Temporary files | WinINet cache (Temporary Internet Files) | `sys.inetcache.legacy` | 7 SP1 only | safe | yes |  | frees space | community |
| Disk Cleanup (Microsoft handlers) | Active Setup Temp Folders | `sys.cleanmgr.activesetup` | 7 SP1 and later | safe | yes | yes | frees space | verified |
| Disk Cleanup (Microsoft handlers) | BranchCache | `sys.cleanmgr.branchcache` | 7 SP1 and later | safe | yes | yes | frees space | verified |
| Disk Cleanup (Microsoft handlers) | Feedback Hub Archive log files | `sys.cleanmgr.feedbackhub` | 7 SP1 and later | safe | yes | yes | frees space | verified |
| Disk Cleanup (Microsoft handlers) | RetailDemo Offline Content | `sys.cleanmgr.retaildemo` | 7 SP1 and later | safe | yes | yes | frees space | verified |
| Disk Cleanup (Microsoft handlers) | Windows Defender | `sys.cleanmgr.defender` | 7 SP1 and later | safe | yes | yes | frees space | verified |
| Disk Cleanup (Microsoft handlers) | Temporary Sync Files | `sys.cleanmgr.syncfiles` | 7 SP1 and later | safe |  | yes | frees space | verified |
| Disk Cleanup (Microsoft handlers) | Content Indexer Cleaner | `sys.cleanmgr.contentindexer` | 7 SP1 and later | safe |  | yes | frees space | verified |
| Disk Cleanup (Microsoft handlers) | Downloaded Program Files | `sys.cleanmgr.dpf` | 7 SP1 and later | safe |  | yes | frees space | verified |
| Disk Cleanup (Microsoft handlers) | Old ChkDsk Files | `sys.cleanmgr.chkdsk` | 7 SP1 and later | low |  | yes | frees space | verified |
| Disk Cleanup (Microsoft handlers) | Diagnostic Data Viewer database files | `sys.cleanmgr.ddv` | 7 SP1 and later | low |  | yes | frees space | verified |
| Disk Cleanup (Microsoft handlers) | Setup Log Files | `sys.cleanmgr.setuplogs` | 7 SP1 and later | low |  | yes | frees space | verified |
| Caches | Thumbnail cache (forensic) | `sys.thumbcache` | 7 SP1 and later | low |  |  | slower until rebuilt | verified |
| Caches | DirectX shader cache | `sys.d3dscache` | 7 SP1 and later | safe |  |  | slower until rebuilt | inference |
| Caches | NVIDIA shader caches | `sys.gpu.nvidia` | 7 SP1 and later | safe |  |  | slower until rebuilt | community |
| Caches | AMD shader caches | `sys.gpu.amd` | 7 SP1 and later | safe |  |  | slower until rebuilt | community |
| Caches | Intel shader cache | `sys.gpu.intel` | 7 SP1 and later | safe |  |  | slower until rebuilt | community |
| Caches | Delivery Optimization cache | `sys.deliveryopt` | 10 1903 and later | safe | yes | yes | frees space | verified |
| Caches | Certificate revocation URL cache (CRL/OCSP) | `sys.cryptnet` | 7 SP1 and later | low |  |  | none | verified |
| Recycle Bin | Empty your Recycle Bin (dataloss) | `sys.recyclebin.user` | 7 SP1 and later | low |  |  | frees space | verified |
| Recycle Bin | Empty every user's Recycle Bin (dataloss) | `sys.recyclebin.all` | 7 SP1 and later | moderate |  | yes | frees space | inference |

### Windows Update & servicing (7)

| Group | Item | id | Windows | Risk | Pre-checked | Admin | Effect | Evidence |
|---|---|---|---|---|---|---|---|---|
| Update caches | Windows Update download cache | `wu.download` | 7 SP1 and later | low |  | yes | frees space | verified |
| Component store | Windows Update Cleanup (Disk Cleanup) | `wu.cleanmgr.update` | 7 SP1 and later | low |  | yes | frees space | verified |
| Component store | Component store cleanup (DISM StartComponentCleanup) | `wu.componentcleanup` | 8.1 and later | low |  | yes | frees space | verified |
| Component store | Component store ResetBase (irreversible) | `wu.resetbase` | 8.1 and later | high |  | yes | frees space | verified |
| Component store | Analyze component store (report only) | `wu.analyze` | 8.1 and later | safe |  | yes | none | verified |
| Component store | Service Pack 1 backup files (Windows 7) (irreversible) | `wu.spsuperseded` | 7 SP1 only | low |  | yes | frees space | verified |
| Repair | Reset Windows Update components (reboot) | `wu.reset` | 7 SP1 and later | high |  | yes | may improve | verified |

### Logs, dumps & diagnostics (13)

| Group | Item | id | Windows | Risk | Pre-checked | Admin | Effect | Evidence |
|---|---|---|---|---|---|---|---|---|
| Crash data | Windows Error Reporting queues and archives (forensic) | `log.wer` | 7 SP1 and later | low |  |  | frees space | community |
| Crash data | Kernel memory dumps (forensic) | `log.dumps.system` | 7 SP1 and later | low |  | yes | frees space | verified |
| Crash data | Application crash dumps (forensic) | `log.dumps.user` | 7 SP1 and later | low |  |  | frees space | community |
| Servicing logs | CBS and DISM logs | `log.cbs` | 7 SP1 and later | low |  | yes | frees space | community |
| Servicing logs | Setup and upgrade logs (forensic) | `log.setup` | 7 SP1 and later | low |  | yes | frees space | community |
| Servicing logs | Windows Update ETL logs | `log.windowsupdate` | 10 and later | low |  | yes | frees space | community |
| Servicing logs | Loose *.log files in C:\Windows | `log.windows.misc` | 7 SP1 and later | low |  | yes | frees space | community |
| Event logs | Clear event logs (all except Security) (forensic, irreversible) | `log.eventlogs` | 7 SP1 and later | high |  | yes | none | verified |
| Event logs | Clear the Security event log (forensic, irreversible) | `log.eventlogs.security` | 7 SP1 and later | high |  | yes | none | verified |
| Execution traces | Prefetch files (forensic) | `log.prefetch` | 7 SP1 and later | low |  | yes | slower until rebuilt | verified |
| Execution traces | PowerShell command history (PSReadLine) (forensic) | `log.psreadline` | 7 SP1 and later | low |  |  | none | verified |
| Execution traces | Remote Desktop connection history (forensic) | `log.rdp` | 7 SP1 and later | low |  |  | none | community |
| Servicing logs | IIS web server logs older than 30 days (forensic) | `log.iis` | 7 SP1 and later | low |  | yes | frees space | verified |

### Privacy: Explorer & shell (22)

| Group | Item | id | Windows | Risk | Pre-checked | Admin | Effect | Evidence |
|---|---|---|---|---|---|---|---|---|
| Recent activity | Recent items (forensic) | `exp.recentdocs` | 7 SP1 and later | low |  |  | none | community |
| Recent activity | Jump lists (forensic) | `exp.jumplists` | 7 SP1 and later | low |  |  | none | community |
| Recent activity | Reset Quick Access to defaults (irreversible) | `exp.quickaccess` | 10 and later | low |  |  | none | inference |
| MRU lists | Run dialog history (forensic) | `exp.runmru` | 7 SP1 and later | low |  |  | none | community |
| MRU lists | Explorer address bar history (forensic) | `exp.typedpaths` | 7 SP1 and later | low |  |  | none | community |
| MRU lists | Explorer search history (forensic) | `exp.search` | 7 SP1 and later | low |  |  | none | community |
| MRU lists | Open/Save dialog history (forensic) | `exp.dialogmru` | 7 SP1 and later | low |  |  | none | community |
| MRU lists | Other Explorer MRUs | `exp.othermru` | 7 SP1 and later | low |  |  | none | community |
| Usage tracking | UserAssist and FeatureUsage (forensic) | `exp.userassist` | 7 SP1 and later | low |  |  | none | community |
| Usage tracking | Shellbags (folder view settings) (forensic) | `exp.shellbags` | 7 SP1 and later | low |  |  | none | community |
| Usage tracking | MUICache (forensic) | `exp.muicache` | 7 SP1 and later | low |  |  | none | community |
| Shell layout | Reset notification area icon cache | `exp.trayicons` | 7 SP1 and later | low |  |  | none | inference |
| Shell layout | Reset Start menu layout (irreversible) | `exp.startlayout` | 10 1703 and later | moderate |  |  | none | inference |
| Shell layout | Reset taskbar pins (irreversible) | `exp.taskbarpins` | 7 SP1 and later | moderate |  |  | none | inference |
| Session data | Clipboard and clipboard history | `exp.clipboard` | 7 SP1 and later | low |  |  | none | verified |
| Session data | Notification history database (forensic) | `exp.notifications` | 10 and later | low |  | yes | none | inference |
| Session data | Activity history (Timeline database) (forensic) | `exp.activity` | 10 1803 and later | low |  | yes | none | inference |
| Session data | Saved Windows credentials (dataloss) | `exp.credentials` | 7 SP1 and later | high |  |  | none | inference |
| Session data | Remote Desktop bitmap cache (forensic) | `exp.rdpcache` | 7 SP1 and later | low |  |  | frees space | community |
| Session data | Network connection history (forensic) | `exp.networkhistory` | 7 SP1 and later | moderate |  | yes | none | community |
| MRU lists | Paint, WordPad and Media Player recent files | `exp.applets` | 7 SP1 and later | low |  |  | none | community |
| Shell layout | Broken shortcuts on the Desktop and Start menu | `exp.shortcuts.broken` | 7 SP1 and later | low |  |  | none | community |

### Browsers (52)

| Group | Item | id | Windows | Risk | Pre-checked | Admin | Effect | Evidence |
|---|---|---|---|---|---|---|---|---|
| Microsoft Edge | Cache | `browser.edge.cache` | 7 SP1 and later | safe | yes |  | frees space | community |
| Microsoft Edge | Cookies | `browser.edge.cookies` | 7 SP1 and later | moderate |  |  | none | community |
| Microsoft Edge | Site storage | `browser.edge.sitedata` | 7 SP1 and later | moderate |  |  | frees space | community |
| Microsoft Edge | History (forensic) | `browser.edge.history` | 7 SP1 and later | low |  |  | none | community |
| Microsoft Edge | Sessions | `browser.edge.sessions` | 7 SP1 and later | low |  |  | none | community |
| Microsoft Edge | Saved passwords and autofill (dataloss) | `browser.edge.passwords` | 7 SP1 and later | high |  |  | none | community |
| Google Chrome | Cache | `browser.chrome.cache` | 7 SP1 and later | safe | yes |  | frees space | community |
| Google Chrome | Cookies | `browser.chrome.cookies` | 7 SP1 and later | moderate |  |  | none | community |
| Google Chrome | Site storage | `browser.chrome.sitedata` | 7 SP1 and later | moderate |  |  | frees space | community |
| Google Chrome | History (forensic) | `browser.chrome.history` | 7 SP1 and later | low |  |  | none | community |
| Google Chrome | Sessions | `browser.chrome.sessions` | 7 SP1 and later | low |  |  | none | community |
| Google Chrome | Saved passwords and autofill (dataloss) | `browser.chrome.passwords` | 7 SP1 and later | high |  |  | none | community |
| Brave | Cache | `browser.brave.cache` | 7 SP1 and later | safe | yes |  | frees space | community |
| Brave | Cookies | `browser.brave.cookies` | 7 SP1 and later | moderate |  |  | none | community |
| Brave | Site storage | `browser.brave.sitedata` | 7 SP1 and later | moderate |  |  | frees space | community |
| Brave | History (forensic) | `browser.brave.history` | 7 SP1 and later | low |  |  | none | community |
| Brave | Sessions | `browser.brave.sessions` | 7 SP1 and later | low |  |  | none | community |
| Brave | Saved passwords and autofill (dataloss) | `browser.brave.passwords` | 7 SP1 and later | high |  |  | none | community |
| Vivaldi | Cache | `browser.vivaldi.cache` | 7 SP1 and later | safe | yes |  | frees space | community |
| Vivaldi | Cookies | `browser.vivaldi.cookies` | 7 SP1 and later | moderate |  |  | none | community |
| Vivaldi | Site storage | `browser.vivaldi.sitedata` | 7 SP1 and later | moderate |  |  | frees space | community |
| Vivaldi | History (forensic) | `browser.vivaldi.history` | 7 SP1 and later | low |  |  | none | community |
| Vivaldi | Sessions | `browser.vivaldi.sessions` | 7 SP1 and later | low |  |  | none | community |
| Vivaldi | Saved passwords and autofill (dataloss) | `browser.vivaldi.passwords` | 7 SP1 and later | high |  |  | none | community |
| Opera | Cache | `browser.opera.cache` | 7 SP1 and later | safe | yes |  | frees space | community |
| Opera | Cookies | `browser.opera.cookies` | 7 SP1 and later | moderate |  |  | none | community |
| Opera | Site storage | `browser.opera.sitedata` | 7 SP1 and later | moderate |  |  | frees space | community |
| Opera | History (forensic) | `browser.opera.history` | 7 SP1 and later | low |  |  | none | community |
| Opera | Sessions | `browser.opera.sessions` | 7 SP1 and later | low |  |  | none | community |
| Opera | Saved passwords and autofill (dataloss) | `browser.opera.passwords` | 7 SP1 and later | high |  |  | none | community |
| Opera GX | Cache | `browser.operagx.cache` | 7 SP1 and later | safe | yes |  | frees space | community |
| Opera GX | Cookies | `browser.operagx.cookies` | 7 SP1 and later | moderate |  |  | none | community |
| Opera GX | Site storage | `browser.operagx.sitedata` | 7 SP1 and later | moderate |  |  | frees space | community |
| Opera GX | History (forensic) | `browser.operagx.history` | 7 SP1 and later | low |  |  | none | community |
| Opera GX | Sessions | `browser.operagx.sessions` | 7 SP1 and later | low |  |  | none | community |
| Opera GX | Saved passwords and autofill (dataloss) | `browser.operagx.passwords` | 7 SP1 and later | high |  |  | none | community |
| Mozilla Firefox | Cache | `browser.firefox.cache` | 7 SP1 and later | safe | yes |  | frees space | community |
| Mozilla Firefox | Cookies | `browser.firefox.cookies` | 7 SP1 and later | moderate |  |  | none | community |
| Mozilla Firefox | Site storage | `browser.firefox.sitedata` | 7 SP1 and later | moderate |  |  | frees space | community |
| Mozilla Firefox | Sessions | `browser.firefox.sessions` | 7 SP1 and later | low |  |  | none | community |
| Mozilla Firefox | Form history | `browser.firefox.formhistory` | 7 SP1 and later | low |  |  | none | community |
| Mozilla Firefox | Saved passwords (dataloss) | `browser.firefox.passwords` | 7 SP1 and later | high |  |  | none | community |
| Internet Explorer / IE mode (legacy) | History and typed URLs (forensic) | `browser.ie.history` | 7 SP1 and later | low |  |  | none | community |
| Internet Explorer / IE mode (legacy) | Cookies and DOM storage | `browser.ie.cookies` | 7 SP1 and later | moderate |  |  | none | community |
| Internet Explorer / IE mode (legacy) | Compatibility and feed caches | `browser.ie.caches` | 7 SP1 and later | safe |  |  | frees space | community |
| Internet Explorer / IE mode (legacy) | Saved form entries (IntelliForms) (dataloss) | `browser.ie.forms` | 7 SP1 and later | moderate |  |  | none | community |
| Microsoft Edge | Crash reports | `browser.edge.crash` | 7 SP1 and later | safe |  |  | frees space | community |
| Google Chrome | Crash reports | `browser.chrome.crash` | 7 SP1 and later | safe |  |  | frees space | community |
| Brave | Crash reports | `browser.brave.crash` | 7 SP1 and later | safe |  |  | frees space | community |
| Vivaldi | Crash reports | `browser.vivaldi.crash` | 7 SP1 and later | safe |  |  | frees space | community |
| Opera | Crash reports | `browser.opera.crash` | 7 SP1 and later | safe |  |  | frees space | community |
| Opera GX | Crash reports | `browser.operagx.crash` | 7 SP1 and later | safe |  |  | frees space | community |

### Applications (28)

| Group | Item | id | Windows | Risk | Pre-checked | Admin | Effect | Evidence |
|---|---|---|---|---|---|---|---|---|
| Microsoft Teams | New Teams cache | `app.teams.new` | 10 and later | low |  |  | frees space | verified |
| Microsoft Teams | Classic Teams data | `app.teams.classic` | 7 SP1 and later | low |  |  | frees space | verified |
| OneDrive | Reset OneDrive sync client (irreversible) | `app.onedrive.reset` | 10 and later | moderate |  |  | may improve | verified |
| Microsoft Office | Office recent-file shortcuts and diagnostic logs | `app.office.recent` | 7 SP1 and later | low |  |  | frees space | community |
| Developer caches | npm package cache | `app.dev.npm` | 7 SP1 and later | low |  |  | frees space | verified |
| Developer caches | pip download cache | `app.dev.pip` | 7 SP1 and later | low |  |  | frees space | verified |
| Developer caches | NuGet HTTP and plug-in caches | `app.dev.nuget` | 7 SP1 and later | low |  |  | frees space | verified |
| Developer caches | Go build cache | `app.dev.gobuild` | 7 SP1 and later | low |  |  | frees space | verified |
| 7-Zip | 7-Zip folder, archive and extraction history | `app.7zip.history` | 7 SP1 and later | low |  |  | none | verified |
| WinRAR | WinRAR archive and dialog history | `app.winrar.history` | 7 SP1 and later | low |  |  | none | community |
| PuTTY | PuTTY recent sessions | `app.putty.history` | 7 SP1 and later | low |  |  | none | verified |
| WinSCP | WinSCP history and remote folder cache | `app.winscp.history` | 7 SP1 and later | low |  |  | none | verified |
| FileZilla | FileZilla Quickconnect history (dataloss) | `app.filezilla.recent` | 7 SP1 and later | moderate |  |  | none | verified |
| Everything | Everything search and run history | `app.everything.history` | 7 SP1 and later | low |  |  | none | verified |
| MPC-HC | MPC-HC recent files and resume positions | `app.mpchc.history` | 7 SP1 and later | low |  |  | none | verified |
| MPC-BE | MPC-BE recent files, resume positions and last folders | `app.mpcbe.history` | 7 SP1 and later | low |  |  | none | verified |
| GIMP | GIMP action search history and recent images | `app.gimp.history` | 7 SP1 and later | low |  |  | none | verified |
| JetBrains | JetBrains IDE recent projects | `app.jetbrains.recent` | 7 SP1 and later | moderate |  |  | none | verified |
| Adobe Acrobat | Adobe Acrobat and Reader recent files | `app.acrobat.recent` | 7 SP1 and later | low |  |  | none | community |
| VLC | VLC recent media and last folder | `app.vlc.history` | 7 SP1 and later | low |  |  | none | verified |
| Notepad++ | Notepad++ recent files, search history and last folder | `app.notepadpp.history` | 7 SP1 and later | low |  |  | none | verified |
| LibreOffice | LibreOffice recent documents and last folders | `app.libreoffice.history` | 7 SP1 and later | low |  |  | none | verified |
| Audacity | Audacity recent files and last folders | `app.audacity.history` | 7 SP1 and later | low |  |  | none | verified |
| IrfanView | IrfanView recent files and folders | `app.irfanview.history` | 7 SP1 and later | low |  |  | none | community |
| XnView MP | XnView MP recent files, folders and searches | `app.xnviewmp.history` | 7 SP1 and later | low |  |  | none | community |
| Total Commander | Total Commander folder, command and search history | `app.totalcmd.history` | 7 SP1 and later | low |  |  | none | community |
| HandBrake | HandBrake last source and destination folders | `app.handbrake.history` | 7 SP1 and later | low |  |  | none | verified |
| Notepad | Notepad recent files | `app.notepad.recent` | 11 21H2 and later | low |  |  | none | community |

### Network (12)

| Group | Item | id | Windows | Risk | Pre-checked | Admin | Effect | Evidence |
|---|---|---|---|---|---|---|---|---|
| Caches | Flush DNS resolver cache | `net.dns` | 7 SP1 and later | safe | yes |  | none | verified |
| Caches | Flush ARP / neighbor cache | `net.arp` | 7 SP1 and later | safe |  | yes | none | community |
| Caches | Purge NetBIOS name cache | `net.netbios` | 7 SP1 and later | safe |  | yes | none | verified |
| Stack resets | Reset Winsock catalog (reboot, irreversible) | `net.winsock` | 7 SP1 and later | high |  | yes | may improve | verified |
| Stack resets | Reset TCP/IP stack (reboot, irreversible) | `net.tcpip` | 7 SP1 and later | high |  | yes | may improve | verified |
| Proxy | Reset WinHTTP proxy (irreversible) | `net.winhttp` | 7 SP1 and later | moderate |  | yes | none | verified |
| Proxy | Reset your proxy settings (WinINet) | `net.wininet` | 7 SP1 and later | moderate |  |  | none | inference |
| Name resolution | Reset hosts file to default | `net.hosts` | 7 SP1 and later | moderate |  | yes | none | verified |
| Stack resets | Reset Windows Firewall to defaults (security-control, irreversible) | `net.firewall` | 7 SP1 and later | high |  | yes | none | verified |
| Profiles | Delete saved Wi-Fi profiles (dataloss) | `net.wlan` | 7 SP1 and later | high |  | yes | none | verified |
| Stack resets | Full network reset (netcfg -d) (reboot, dataloss) | `net.reset` | 10 and later | high |  | yes | may improve | community |
| Caches | Purge Kerberos tickets (klist purge) | `net.kerberos` | 7 SP1 and later | low |  |  | none | verified |

### Repair & reset (17)

| Group | Item | id | Windows | Risk | Pre-checked | Admin | Effect | Evidence |
|---|---|---|---|---|---|---|---|---|
| Shell caches | Rebuild icon cache | `rep.iconcache` | 7 SP1 and later | safe |  |  | slower until rebuilt | inference |
| Shell caches | Rebuild font cache (reboot) | `rep.fontcache` | 10 and later | low |  | yes | slower until rebuilt | inference |
| Apps | Reset Microsoft Store cache (wsreset) | `rep.store` | 10 and later | low |  |  | may improve | community |
| Apps | Re-register your installed apps | `rep.appx.reregister` | 10 and later | high |  |  | may improve | inference |
| Search | Rebuild Windows Search index (forensic) | `rep.search` | 10 and later | moderate |  | yes | slower until rebuilt | inference |
| System settings | Restore default power plans (irreversible) | `rep.power` | 7 SP1 and later | moderate |  | yes | may improve | verified |
| System settings | Let Windows manage the page file (reboot) | `rep.pagefile` | 7 SP1 and later | moderate |  | yes | may improve | verified |
| System settings | Reset Local Group Policy (reboot) | `rep.localgpo` | 7 SP1 and later | high |  | yes | none | community |
| System settings | Verify WMI repository, salvage only if inconsistent | `rep.wmi` | 7 SP1 and later | high |  | yes | may improve | verified |
| System files | Repair the Windows image (DISM RestoreHealth) | `rep.dism` | 8 and later | low |  | yes | may improve | verified |
| System files | System File Checker (sfc /scannow) | `rep.sfc` | 7 SP1 and later | low |  | yes | may improve | verified |
| System settings | Rebuild performance counters | `rep.perfcounters` | 7 SP1 and later | low |  | yes | none | verified |
| System settings | Clear stuck print jobs (dataloss) | `rep.spooler` | 7 SP1 and later | low |  | yes | none | inference |
| System files | Scan drives for file system errors (online) | `rep.diskscan` | 8 and later | safe |  | yes | none | verified |
| App data resets | Reset Microsoft Store (dataloss) | `rep.appreset.windowsstore` | 10 and later | low |  |  | none | verified |
| App data resets | Reset Windows Security app (dataloss) | `rep.appreset.sechealthui` | 10 and later | low |  |  | none | verified |
| App data resets | Reset Photos (dataloss) | `rep.appreset.windows.photos` | 10 and later | low |  |  | none | verified |

### Storage & optimization (19)

| Group | Item | id | Windows | Risk | Pre-checked | Admin | Effect | Evidence |
|---|---|---|---|---|---|---|---|---|
| Disk Cleanup (Microsoft handlers) | Previous Installations (irreversible, dataloss) | `sto.cleanmgr.windowsold` | 7 SP1 and later | high |  | yes | frees space | verified |
| Disk Cleanup (Microsoft handlers) | Temporary Setup Files | `sto.cleanmgr.setuptemp` | 7 SP1 and later | moderate |  | yes | frees space | verified |
| Disk Cleanup (Microsoft handlers) | Windows ESD installation files | `sto.cleanmgr.esd` | 7 SP1 and later | moderate |  | yes | frees space | verified |
| Disk Cleanup (Microsoft handlers) | Windows Upgrade Log Files (forensic) | `sto.cleanmgr.upgradelogs` | 7 SP1 and later | low |  | yes | frees space | verified |
| Disk Cleanup (Microsoft handlers) | Upgrade Discarded Files (irreversible, dataloss) | `sto.cleanmgr.upgradediscarded` | 7 SP1 and later | high |  | yes | frees space | verified |
| Disk Cleanup (Microsoft handlers) | Device Driver Packages | `sto.cleanmgr.drivers` | 7 SP1 and later | moderate |  | yes | frees space | verified |
| Disk Cleanup (Microsoft handlers) | Language Pack | `sto.cleanmgr.language` | 7 SP1 and later | moderate |  | yes | frees space | verified |
| Disk Cleanup (Microsoft handlers) | User file versions (dataloss) | `sto.cleanmgr.fileversions` | 7 SP1 and later | moderate |  | yes | frees space | verified |
| Disk Cleanup (Microsoft handlers) | Windows Reset Log Files | `sto.cleanmgr.resetlogs` | 7 SP1 and later | low |  | yes | frees space | verified |
| Drivers & devices | Remove superseded third-party driver packages | `sto.drivers.old` | 10 1607 and later | high |  | yes | frees space | verified |
| Drivers & devices | Remove non-present (ghost) devices (irreversible) | `sto.ghostdevices` | 10 2004 and later | high |  | yes | none | verified |
| System files | Turn off hibernation (removes hiberfil.sys) | `sto.hibernate.off` | 7 SP1 and later | moderate |  | yes | frees space | verified |
| System files | Shrink hiberfil.sys to Fast Startup only | `sto.hibernate.reduced` | 10 and later | low |  | yes | frees space | verified |
| System files | Disable reserved storage | `sto.reserved` | 10 2004 and later | moderate |  | yes | frees space | verified |
| Restore points | Delete all but the newest restore point per volume (irreversible, forensic) | `sto.restorepoints.old` | 7 SP1 and later | high |  | yes | frees space | verified |
| Restore points | Delete all restore points and shadow copies (irreversible, forensic) | `sto.restorepoints.all` | 7 SP1 and later | high |  | yes | frees space | verified |
| System files | Compress Windows binaries (CompactOS) | `sto.compactos` | 10 and later | moderate |  | yes | frees space | verified |
| Drives | Optimize drives (TRIM or defrag per media type) | `sto.optimize` | 8 and later | safe |  | yes | may improve | verified |
| Storage Sense | Turn on Storage Sense by policy | `sto.storagesense.policy` | 10 1903 and later | low |  | yes | frees space | verified |

### Wipe (3)

| Group | Item | id | Windows | Risk | Pre-checked | Admin | Effect | Evidence |
|---|---|---|---|---|---|---|---|---|
| Free space | Wipe free space (cipher /w) (forensic) | `wipe.freespace` | 7 SP1 and later | high |  | yes | none | verified |
| Free space | Wipe free space on BitLocker volumes (manage-bde -w) (forensic) | `wipe.bitlocker` | 8 and later | high |  | yes | none | verified |
| Page file | Clear the page file at every shutdown (reboot) | `wipe.pagefile` | 7 SP1 and later | moderate |  | yes | none | verified |

### Debloat: Microsoft apps (78)

| Group | Item | id | Windows | Risk | Pre-checked | Admin | Effect | Evidence |
|---|---|---|---|---|---|---|---|---|
| Consumer & promotional | News | `bloat.ms.bingnews` | 10 and later | low | yes |  | frees space | community |
| Consumer & promotional | Weather | `bloat.ms.bingweather` | 10 and later | low | yes |  | frees space | community |
| Consumer & promotional | Bing Search app | `bloat.ms.bingsearch` | 10 and later | low |  |  | frees space | community |
| Consumer & promotional | Tips | `bloat.ms.getstarted` | 10 and later | low | yes |  | frees space | verified |
| Consumer & promotional | Microsoft 365 Copilot (Office hub), before version 150 | `bloat.ms.microsoftofficehub` | 10 and later | low |  |  | frees space | verified |
| Consumer & promotional | Solitaire Collection | `bloat.ms.microsoftsolitairecollection` | 10 and later | low | yes |  | frees space | community |
| Consumer & promotional | Feedback Hub | `bloat.ms.windowsfeedbackhub` | 10 and later | low | yes |  | frees space | community |
| Consumer & promotional | Movies & TV | `bloat.ms.zunevideo` | 10 and later | low | yes |  | frees space | community |
| Consumer & promotional | Clipchamp | `bloat.ms.clipchamp.clipchamp` | 10 and later | low | yes |  | frees space | community |
| Consumer & promotional | Family Safety | `bloat.ms.mcii.microsoftfamily` | 10 and later | low | yes |  | frees space | verified |
| Consumer & promotional | Power Automate | `bloat.ms.powerautomatedesktop` | 10 and later | low | yes |  | frees space | community |
| Consumer & promotional | Teams (personal / Chat) | `bloat.ms.microsoftteams` | 10 and later | low | yes |  | frees space | community |
| Consumer & promotional | Power BI | `bloat.ms.microsoftpowerbiforwindows` | 10 and later | low | yes |  | frees space | community |
| Consumer & promotional | Network Speed Test | `bloat.ms.networkspeedtest` | 10 and later | low | yes |  | frees space | community |
| Consumer & promotional | Edge Game Assist | `bloat.ms.edge.gameassist` | 10 and later | low |  |  | frees space | community |
| Consumer & promotional | Start experiences app | `bloat.ms.startexperiencesapp` | 10 and later | low |  |  | frees space | community |
| Consumer & promotional | Microsoft 365 companions | `bloat.ms.m365companions` | 10 and later | low |  |  | frees space | verified |
| Consumer & promotional | PC Manager | `bloat.ms.pcmanager` | 10 and later | low |  |  | frees space | community |
| Consumer & promotional | PC Manager (alt. ID) | `bloat.ms.microsoftpcmanager` | 10 and later | low |  |  | frees space | community |
| Consumer & promotional | Surface app | `bloat.ms.surfacehub` | 10 and later | low |  |  | frees space | community |
| Retired or deprecated | Mail and Calendar (dataloss) | `bloat.ms.windowscommunicationsapps` | 10 and later | moderate |  |  | frees space | verified |
| Retired or deprecated | People | `bloat.ms.people` | 10 and later | low |  |  | frees space | verified |
| Retired or deprecated | Skype | `bloat.ms.skypeapp` | 10 and later | low | yes |  | frees space | community |
| Retired or deprecated | Maps (irreversible) | `bloat.ms.windowsmaps` | 10 and later | low |  |  | frees space | verified |
| Retired or deprecated | Cortana | `bloat.ms.549981c3f5f10` | 10 and later | low | yes |  | frees space | verified |
| Retired or deprecated | Mixed Reality Portal | `bloat.ms.mixedreality.portal` | 10 and later | low | yes |  | frees space | verified |
| Retired or deprecated | 3D Viewer (irreversible) | `bloat.ms.microsoft3dviewer` | 10 and later | low |  |  | frees space | verified |
| Retired or deprecated | Paint 3D (irreversible) | `bloat.ms.mspaint` | 10 and later | low |  |  | frees space | verified |
| Retired or deprecated | Print 3D (irreversible) | `bloat.ms.print3d` | 10 and later | low |  |  | frees space | verified |
| Retired or deprecated | 3D Builder (irreversible) | `bloat.ms.3dbuilder` | 10 and later | low |  |  | frees space | verified |
| Retired or deprecated | OneNote for Windows 10 (irreversible, dataloss) | `bloat.ms.office.onenote` | 10 and later | moderate |  |  | frees space | verified |
| Retired or deprecated | Sway | `bloat.ms.office.sway` | 10 and later | low | yes |  | frees space | community |
| Retired or deprecated | Messaging | `bloat.ms.messaging` | 10 and later | low | yes |  | frees space | community |
| Retired or deprecated | Mobile Plans (irreversible) | `bloat.ms.oneconnect` | 10 and later | low |  |  | frees space | community |
| Retired or deprecated | Wallet | `bloat.ms.wallet` | 10 and later | low | yes |  | frees space | community |
| Retired or deprecated | Windows Advanced Settings (Dev Home before) | `bloat.ms.windows.devhome` | 10 and later | low |  |  | frees space | community |
| Retired or deprecated | Windows Subsystem for Android (irreversible, dataloss) | `bloat.ms.mcii.windowssubsystemforandroid` | 10 and later | moderate |  |  | frees space | verified |
| Retired or deprecated | MSN Money | `bloat.ms.bingfinance` | 10 and later | low | yes |  | frees space | community |
| Retired or deprecated | MSN Sports | `bloat.ms.bingsports` | 10 and later | low | yes |  | frees space | community |
| Retired or deprecated | MSN Travel | `bloat.ms.bingtravel` | 10 and later | low | yes |  | frees space | community |
| Retired or deprecated | MSN Food & Drink | `bloat.ms.bingfoodanddrink` | 10 and later | low | yes |  | frees space | community |
| Retired or deprecated | MSN Health & Fitness | `bloat.ms.binghealthandfitness` | 10 and later | low | yes |  | frees space | community |
| Retired or deprecated | Translator | `bloat.ms.bingtranslator` | 10 and later | low | yes |  | frees space | community |
| Utilities | Microsoft To Do | `bloat.ms.todos` | 10 and later | low |  |  | frees space | community |
| Utilities | Sticky Notes | `bloat.ms.microsoftstickynotes` | 10 and later | low |  |  | frees space | community |
| Utilities | Journal | `bloat.ms.microsoftjournal` | 10 and later | low |  |  | frees space | community |
| Utilities | Whiteboard | `bloat.ms.whiteboard` | 10 and later | low |  |  | frees space | community |
| Utilities | Clock | `bloat.ms.windowsalarms` | 10 and later | low |  |  | frees space | community |
| Utilities | Camera | `bloat.ms.windowscamera` | 10 and later | low |  |  | frees space | community |
| Utilities | Sound Recorder | `bloat.ms.windowssoundrecorder` | 10 and later | low |  |  | frees space | community |
| Utilities | Get Help | `bloat.ms.gethelp` | 10 and later | moderate |  |  | frees space | community |
| Utilities | Media Player | `bloat.ms.zunemusic` | 10 and later | moderate |  |  | frees space | community |
| Utilities | Photos | `bloat.ms.windows.photos` | 10 and later | moderate |  |  | frees space | community |
| Utilities | Calculator | `bloat.ms.windowscalculator` | 10 and later | moderate |  |  | frees space | community |
| Utilities | Notepad | `bloat.ms.windowsnotepad` | 10 and later | moderate |  |  | frees space | community |
| Utilities | Paint | `bloat.ms.paint` | 10 and later | moderate |  |  | frees space | community |
| Utilities | Snipping Tool | `bloat.ms.screensketch` | 10 and later | moderate |  |  | frees space | community |
| Utilities | Windows Terminal | `bloat.ms.windowsterminal` | 10 and later | high |  |  | frees space | community |
| Communication & cloud | Outlook (new) | `bloat.ms.outlookforwindows` | 10 and later | low |  |  | frees space | community |
| Communication & cloud | Teams (work or school) | `bloat.ms.msteams` | 10 and later | moderate |  |  | frees space | community |
| Communication & cloud | Phone Link | `bloat.ms.yourphone` | 10 and later | low |  |  | frees space | community |
| Communication & cloud | Cross Device Experience Host | `bloat.ms.microsoftwindows.crossdevice` | 10 and later | low |  |  | frees space | community |
| Communication & cloud | Windows App (Windows 365) | `bloat.ms.mcii.windows365` | 10 and later | moderate |  |  | frees space | community |
| Communication & cloud | Remote Desktop (Store) (irreversible) | `bloat.ms.remotedesktop` | 10 and later | moderate |  |  | frees space | community |
| Communication & cloud | Quick Assist | `bloat.ms.mcii.quickassist` | 10 and later | low |  |  | frees space | verified |
| AI & widgets | Copilot | `bloat.ms.copilot` | 10 and later | low | yes |  | frees space | verified |
| AI & widgets | Microsoft Copilot (desktop app) | `bloat.win32.ms.copilot` | 10 and later | high |  | yes | frees space | inference |
| AI & widgets | AI Hub | `bloat.ms.windows.aihub` | 10 and later | low | yes |  | frees space | community |
| AI & widgets | Widgets (Web Experience Pack) | `bloat.ms.microsoftwindows.client.webexperience` | 10 and later | low |  |  | less background work | community |
| AI & widgets | Widgets platform runtime | `bloat.ms.widgetsplatformruntime` | 10 and later | moderate |  |  | frees space | community |
| Gaming (Xbox) | Xbox app | `bloat.ms.gamingapp` | 10 and later | low |  |  | frees space | community |
| Gaming (Xbox) | Xbox Console Companion | `bloat.ms.xboxapp` | 10 and later | low | yes |  | frees space | community |
| Gaming (Xbox) | Xbox Game Bar | `bloat.ms.xboxgamingoverlay` | 10 and later | low |  |  | frees space | community |
| Gaming (Xbox) | Xbox Game Bar plugin | `bloat.ms.xboxgameoverlay` | 10 and later | low |  |  | frees space | community |
| Gaming (Xbox) | Xbox speech-to-text overlay | `bloat.ms.xboxspeechtotextoverlay` | 10 and later | moderate |  |  | frees space | community |
| Gaming (Xbox) | Xbox TCUI | `bloat.ms.xbox.tcui` | 10 and later | high |  |  | frees space | community |
| Gaming (Xbox) | Xbox Identity Provider | `bloat.ms.xboxidentityprovider` | 10 and later | high |  |  | frees space | community |
| Communication & cloud | OneDrive (desktop client) (dataloss) | `bloat.ms.onedrive` | 7 SP1 and later | moderate |  |  | frees space | community |

### Debloat: Third-party & OEM (102)

| Group | Item | id | Windows | Risk | Pre-checked | Admin | Effect | Evidence |
|---|---|---|---|---|---|---|---|---|
| Sponsored Store apps | King games (Candy Crush and others) | `bloat.sponsored.king-com-` | 10 and later | low | yes |  | frees space | community |
| Sponsored Store apps | Bubble Witch 3 Saga | `bloat.sponsored.bubblewitch3saga` | 10 and later | low | yes |  | frees space | community |
| Sponsored Store apps | Caesars Slots | `bloat.sponsored.caesarsslotsfreecasino` | 10 and later | low | yes |  | frees space | community |
| Sponsored Store apps | Cooking Fever | `bloat.sponsored.cookingfever` | 10 and later | low | yes |  | frees space | community |
| Sponsored Store apps | FarmVille 2 | `bloat.sponsored.farmville2countryescape` | 10 and later | low | yes |  | frees space | community |
| Sponsored Store apps | Hidden City | `bloat.sponsored.hiddencity` | 10 and later | low | yes |  | frees space | community |
| Sponsored Store apps | March of Empires | `bloat.sponsored.marchofempires` | 10 and later | low | yes |  | frees space | community |
| Sponsored Store apps | Asphalt 8 | `bloat.sponsored.asphalt8airborne` | 10 and later | low | yes |  | frees space | community |
| Sponsored Store apps | Royal Revolt | `bloat.sponsored.royalrevolt` | 10 and later | low | yes |  | frees space | community |
| Sponsored Store apps | Disney Magic Kingdoms | `bloat.sponsored.disneymagickingdoms` | 10 and later | low | yes |  | frees space | community |
| Sponsored Store apps | NYT Crossword | `bloat.sponsored.nytcrossword` | 10 and later | low | yes |  | frees space | community |
| Sponsored Store apps | Live Wallpaper | `bloat.sponsored.sidia-livewallpaper` | 10 and later | low | yes |  | frees space | community |
| Sponsored Store apps | Actipro sample apps | `bloat.sponsored.actiprosoftwarellc` | 10 and later | low | yes |  | frees space | community |
| Sponsored Store apps | Photoshop Express | `bloat.sponsored.adobephotoshopexpress` | 10 and later | low | yes |  | frees space | community |
| Sponsored Store apps | SketchBook | `bloat.sponsored.autodesksketchbook` | 10 and later | low | yes |  | frees space | community |
| Sponsored Store apps | Phototastic Collage | `bloat.sponsored.phototasticcollage` | 10 and later | low | yes |  | frees space | community |
| Sponsored Store apps | PicsArt | `bloat.sponsored.picsart-photostudio` | 10 and later | low | yes |  | frees space | community |
| Sponsored Store apps | Polarr | `bloat.sponsored.polarrphotoeditor` | 10 and later | low | yes |  | frees space | community |
| Sponsored Store apps | CyberLink Media Suite Essentials | `bloat.sponsored.cyberlinkmediasuiteessentials` | 10 and later | low | yes |  | frees space | community |
| Sponsored Store apps | Drawboard PDF | `bloat.sponsored.drawboardpdf` | 10 and later | low | yes |  | frees space | community |
| Sponsored Store apps | Duolingo | `bloat.sponsored.duolingo` | 10 and later | low | yes |  | frees space | community |
| Sponsored Store apps | Flipboard | `bloat.sponsored.flipboard` | 10 and later | low | yes |  | frees space | community |
| Sponsored Store apps | iHeartRadio | `bloat.sponsored.iheartradio` | 10 and later | low | yes |  | frees space | community |
| Sponsored Store apps | Pandora | `bloat.sponsored.pandoramediainc` | 10 and later | low | yes |  | frees space | community |
| Sponsored Store apps | TuneIn | `bloat.sponsored.tuneinradio` | 10 and later | low | yes |  | frees space | community |
| Sponsored Store apps | WinZip Universal | `bloat.sponsored.winzipuniversal` | 10 and later | low | yes |  | frees space | community |
| Sponsored Store apps | One Calendar | `bloat.sponsored.onecalendar` | 10 and later | low | yes |  | frees space | community |
| Sponsored Store apps | ACG Media Player | `bloat.sponsored.acgmediaplayer` | 10 and later | low | yes |  | frees space | community |
| Sponsored Store apps | Sling TV | `bloat.sponsored.slingtv` | 10 and later | low | yes |  | frees space | community |
| Sponsored Store apps | Spotify | `bloat.sponsored.spotifyab-spotifymusic` | 10 and later | low |  |  | frees space | community |
| Sponsored Store apps | Disney+ | `bloat.sponsored.disney-37853fc22b2ce` | 10 and later | low |  |  | frees space | community |
| Sponsored Store apps | Netflix | `bloat.sponsored.4df9e0f8-netflix` | 10 and later | low |  |  | frees space | community |
| Sponsored Store apps | Prime Video | `bloat.sponsored.amazonvideo-primevideo` | 10 and later | low |  |  | frees space | community |
| Sponsored Store apps | Amazon | `bloat.sponsored.amazon-com-amazon` | 10 and later | low |  |  | frees space | community |
| Sponsored Store apps | Hulu | `bloat.sponsored.hulullc-huluplus` | 10 and later | low |  |  | frees space | community |
| Sponsored Store apps | TikTok | `bloat.sponsored.bytedancepte-ltd-tiktok` | 10 and later | low |  |  | frees space | community |
| Sponsored Store apps | Facebook | `bloat.sponsored.facebook-facebook` | 10 and later | low |  |  | frees space | community |
| Sponsored Store apps | Instagram | `bloat.sponsored.facebook-instagram` | 10 and later | low |  |  | frees space | community |
| Sponsored Store apps | LinkedIn | `bloat.sponsored.linkedinforwindows` | 10 and later | low |  |  | frees space | community |
| OEM apps: Dell | SupportAssist (Store) | `bloat.oem.dellinc.dellsupportassistforpcs` | 10 and later | moderate |  |  | frees space | community |
| OEM apps: Dell | Digital Delivery | `bloat.oem.dellinc.delldigitaldelivery` | 10 and later | moderate |  |  | frees space | community |
| OEM apps: Dell | Mobile Connect | `bloat.oem.dellinc.dellmobileconnect` | 10 and later | moderate |  |  | frees space | community |
| OEM apps: HP | HP Support Assistant | `bloat.oem.ad2f1837.hpsupportassistant` | 10 and later | moderate |  |  | frees space | community |
| OEM apps: HP | myHP | `bloat.oem.ad2f1837.myhp` | 10 and later | moderate |  |  | frees space | community |
| OEM apps: HP | HP JumpStarts | `bloat.oem.ad2f1837.hpjumpstarts` | 10 and later | moderate |  |  | frees space | community |
| OEM apps: HP | HP Privacy Settings | `bloat.oem.ad2f1837.hpprivacysettings` | 10 and later | moderate |  |  | frees space | community |
| OEM apps: HP | HP PC Hardware Diagnostics | `bloat.oem.ad2f1837.hppchardwarediagnosticswindows` | 10 and later | moderate |  |  | frees space | community |
| OEM apps: HP | HP Power Manager | `bloat.oem.ad2f1837.hppowermanager` | 10 and later | moderate |  |  | frees space | community |
| OEM apps: HP | HP QuickDrop | `bloat.oem.ad2f1837.hpquickdrop` | 10 and later | moderate |  |  | frees space | community |
| OEM apps: HP | HP QuickTouch | `bloat.oem.ad2f1837.hpquicktouch` | 10 and later | moderate |  |  | frees space | community |
| OEM apps: HP | HP Sure Sense / Shield AI | `bloat.oem.ad2f1837.hpsureshieldai` | 10 and later | moderate |  |  | frees space | community |
| OEM apps: HP | HP System Information | `bloat.oem.ad2f1837.hpsysteminformation` | 10 and later | moderate |  |  | frees space | community |
| OEM apps: HP | HP Welcome | `bloat.oem.ad2f1837.hpwelcome` | 10 and later | moderate |  |  | frees space | community |
| OEM apps: HP | HP WorkWell | `bloat.oem.ad2f1837.hpworkwell` | 10 and later | moderate |  |  | frees space | community |
| OEM apps: HP | HP Easy Clean | `bloat.oem.ad2f1837.hpeasyclean` | 10 and later | moderate |  |  | frees space | community |
| OEM apps: HP | HP Registration | `bloat.oem.ad2f1837.hpregistration` | 10 and later | moderate |  |  | frees space | community |
| OEM apps: HP | HP AI Experience Center | `bloat.oem.ad2f1837.hpaiexperiencecenter` | 10 and later | moderate |  |  | frees space | community |
| OEM apps: HP | HP Desktop Support Utilities | `bloat.oem.ad2f1837.hpdesktopsupportutilities` | 10 and later | moderate |  |  | frees space | community |
| OEM apps: HP | OMEN Gaming Hub | `bloat.oem.ad2f1837.omencommandcenter` | 10 and later | moderate |  |  | frees space | community |
| OEM apps: HP | HP Connected Music | `bloat.oem.ad2f1837.hpconnectedmusic` | 10 and later | moderate |  |  | frees space | community |
| OEM apps: HP | HP Connected Photo | `bloat.oem.ad2f1837.hpconnectedphotopoweredbysnapfish` | 10 and later | moderate |  |  | frees space | community |
| OEM apps: HP | HP File Viewer | `bloat.oem.ad2f1837.hpfileviewer` | 10 and later | moderate |  |  | frees space | community |
| OEM apps: HP | HP Smart (package HPPrinterControl) | `bloat.oem.ad2f1837.hpprintercontrol` | 10 and later | moderate |  |  | frees space | community |
| OEM apps: Lenovo | Lenovo Vantage | `bloat.oem.e046963f.lenovocompanion` | 10 and later | moderate |  |  | frees space | community |
| OEM apps: Lenovo | Lenovo Vantage Service | `bloat.oem.lenovocompanylimited.lenovovantageservice` | 10 and later | moderate |  |  | frees space | community |
| OEM apps: Lenovo | Lenovo Smart Appearance | `bloat.oem.e0469640.smartappearance` | 10 and later | moderate |  |  | frees space | community |
| OEM apps: ASUS | MyASUS | `bloat.oem.b9eced6f.asuspcassistant` | 10 and later | moderate |  |  | frees space | community |
| OEM apps: ASUS | ScreenPad Master | `bloat.oem.b9eced6f.screenpadmaster` | 10 and later | moderate |  |  | frees space | community |
| OEM apps: ASUS | GlideX | `bloat.oem.b9eced6f.glidex` | 10 and later | moderate |  |  | frees space | community |
| OEM apps: Acer | Acer Care Center | `bloat.oem.acerincorporated.acercarecenters` | 10 and later | moderate |  |  | frees space | community |
| OEM apps: Acer | Acer Registration | `bloat.oem.acerincorporated.acerregistration` | 10 and later | moderate |  |  | frees space | community |
| OEM apps: MSI | MSI Center | `bloat.oem.9426micro-starinternation.msicenter` | 10 and later | moderate |  |  | frees space | community |
| OEM apps: MSI | MSI Center Pro | `bloat.oem.9426micro-starinternation.businesscenter` | 10 and later | moderate |  |  | frees space | community |
| OEM apps: Samsung | Samsung Welcome | `bloat.oem.samsungelectronicsco.ltd.samsungwelcome` | 10 and later | moderate |  |  | frees space | community |
| OEM apps: Samsung | Bixby | `bloat.oem.samsungelectronicsco.ltd.bixby` | 10 and later | moderate |  |  | frees space | community |
| OEM apps: Samsung | Samsung Gallery | `bloat.oem.samsungelectronicsco.ltd.pcgallery` | 10 and later | moderate |  |  | frees space | community |
| OEM apps: Samsung | Samsung Notes | `bloat.oem.samsungelectronicscoltd.samsungnotes` | 10 and later | moderate |  |  | frees space | community |
| OEM apps: Samsung | Quick Share | `bloat.oem.samsungelectronicscoltd.samsungquickshare` | 10 and later | moderate |  |  | frees space | community |
| OEM apps: Samsung | Samsung Flux | `bloat.oem.samsungelectronicscoltd.samsungflux` | 10 and later | moderate |  |  | frees space | community |
| OEM apps: Samsung | Samsung Studio | `bloat.oem.samsungelectronicsco.ltd.samsungstudio` | 10 and later | moderate |  |  | frees space | community |
| OEM apps: Samsung | Screen Recording | `bloat.oem.samsungelectronicsco.ltd.samsungscreenrecording` | 10 and later | moderate |  |  | frees space | community |
| OEM apps: Samsung | SmartThings | `bloat.oem.samsungelectronicsco.ltd.smartthingswindows` | 10 and later | moderate |  |  | frees space | community |
| OEM apps: Samsung | Multi Control | `bloat.oem.samsungelectronicscoltd.multicontrol` | 10 and later | moderate |  |  | frees space | community |
| OEM apps: Samsung | Second Screen | `bloat.oem.samsungelectronicscoltd.secondscreen` | 10 and later | moderate |  |  | frees space | community |
| OEM apps: Samsung | PENUP | `bloat.oem.samsungelectronicsco.ltd.penup` | 10 and later | moderate |  |  | frees space | community |
| OEM apps: LG | LG Monitor app | `bloat.oem.lgelectronics.lgmonitorapp` | 10 and later | moderate |  |  | frees space | community |
| OEM desktop software | Dell SupportAssist family | `bloat.win32.dell.supportassist` | 7 SP1 and later | high |  | yes | frees space | community |
| OEM desktop software | Dell Digital Delivery / Optimizer / Update | `bloat.win32.dell.misc` | 7 SP1 and later | high |  | yes | frees space | community |
| OEM desktop software | HP Wolf Security | `bloat.win32.hp.wolf` | 7 SP1 and later | high |  | yes | frees space | community |
| OEM desktop software | HP support and promo utilities | `bloat.win32.hp.misc` | 7 SP1 and later | high |  | yes | frees space | community |
| OEM desktop software | Lenovo Vantage Service and Lenovo Now | `bloat.win32.lenovo.vantage` | 7 SP1 and later | high |  | yes | frees space | community |
| OEM desktop software | ASUS DriverHub | `bloat.win32.asus.driverhub` | 7 SP1 and later | high |  | yes | frees space | community |
| OEM desktop software | ASUS Armoury Crate / GiftBox | `bloat.win32.asus.misc` | 7 SP1 and later | high |  | yes | frees space | community |
| OEM desktop software | Acer Jumpstart / Care Center / Collection | `bloat.win32.acer.misc` | 7 SP1 and later | high |  | yes | frees space | community |
| Trialware | McAfee products | `bloat.win32.trial.mcafee` | 7 SP1 and later | high |  | yes | frees space | community |
| Trialware | Norton products | `bloat.win32.trial.norton` | 7 SP1 and later | high |  | yes | frees space | community |
| Trialware | ExpressVPN (OEM bundle) | `bloat.win32.trial.expressvpn` | 7 SP1 and later | high |  | yes | frees space | community |
| Trialware | WildTangent Games | `bloat.win32.trial.wildtangent` | 7 SP1 and later | high |  | yes | frees space | community |
| Trialware | Dropbox promotion | `bloat.win32.trial.dropboxpromo` | 7 SP1 and later | high |  | yes | frees space | community |
| Trialware | Booking.com shortcut app | `bloat.win32.trial.booking` | 7 SP1 and later | high |  | yes | frees space | community |
| Microsoft desktop software | Windows PC Health Check | `bloat.win32.ms.pchealthcheck` | 10 and later | high |  | yes | frees space | community |
| Microsoft desktop software | Teams Machine-Wide Installer (classic) | `bloat.win32.ms.teamsmachinewide` | 7 SP1 and later | high |  | yes | frees space | community |

### Debloat: Optional features (28)

| Group | Item | id | Windows | Risk | Pre-checked | Admin | Effect | Evidence |
|---|---|---|---|---|---|---|---|---|
| Features on Demand | Steps Recorder | `feat.cap.app.stepsrecorder` | 10 2004 and later | low |  | yes | frees space | verified |
| Features on Demand | WordPad | `feat.cap.microsoft.windows.wordpad` | 10 2004 and later | low |  | yes | frees space | verified |
| Features on Demand | Math Input Panel | `feat.cap.mathrecognizer` | 10 1809 and later | low |  | yes | frees space | community |
| Features on Demand | PowerShell ISE | `feat.cap.microsoft.windows.powershell.ise` | 10 2004 and later | low |  | yes | frees space | community |
| Features on Demand | Windows Fax and Scan | `feat.cap.print.fax.scan` | 10 2004 and later | low |  | yes | frees space | community |
| Features on Demand | XPS Viewer | `feat.cap.xps.viewer` | 10 1803 and later | low |  | yes | frees space | community |
| Features on Demand | Windows Media Player Legacy | `feat.cap.media.windowsmediaplayer` | 10 and later | moderate |  | yes | frees space | community |
| Features on Demand | Internet Explorer 11 (used by IE mode in Edge) | `feat.cap.browser.internetexplorer` | 10 1703 and later | moderate |  | yes | frees space | community |
| Features on Demand | Quick Assist (legacy Windows 10 capability) | `feat.cap.app.support.quickassist` | 10 1607 and later | low |  | yes | frees space | community |
| Features on Demand | Exchange ActiveSync and Internet Mail sync engine | `feat.cap.onecoreuap.onesync` | 10 1709 and later | low |  | yes | frees space | community |
| Features on Demand | Mixed Reality | `feat.cap.analog.holographic.desktop` | 10 1703 and later | low |  | yes | frees space | community |
| Features on Demand | VBScript | `feat.cap.vbscript` | 11 21H2 and later | moderate |  | yes | frees space | verified |
| Features on Demand | WMIC command-line tool | `feat.cap.wmic` | 11 21H2 and later | low |  | yes | frees space | verified |
| Features on Demand | Paint (Windows 10 capability) | `feat.cap.microsoft.windows.mspaint` | 10 2004 and later | moderate |  | yes | frees space | community |
| Optional features | SMB 1.0/CIFS file sharing (reboot) | `feat.opt.smb1protocol` | 8 and later | moderate |  | yes | frees space | verified |
| Optional features | Windows PowerShell 2.0 engine (reboot) | `feat.opt.microsoftwindowspowershellv2root` | 8 and later | low |  | yes | frees space | verified |
| Optional features | Work Folders client (reboot) | `feat.opt.workfolders-client` | 8.1 and later | low |  | yes | frees space | community |
| Optional features | XPS Document Writer (reboot) | `feat.opt.printing-xpsservices-features` | 7 SP1 and later | low |  | yes | frees space | community |
| Optional features | Windows Fax and Scan (feature) (reboot) | `feat.opt.faxservicesclientpackage` | 7 SP1 and later | low |  | yes | frees space | community |
| Optional features | Media features (Windows Media Player) (reboot) | `feat.opt.mediaplayback` | 10 and later | high |  | yes | frees space | community |
| Optional features | Internet Explorer 11 (feature) (reboot) | `feat.opt.internet-explorer-optional-amd64` | 10 and later | moderate |  | yes | frees space | community |
| Optional features | Recall (Copilot+ PCs) (reboot) | `feat.opt.recall` | 10 and later | low |  | yes | frees space | verified |
| Optional features | Remote Differential Compression API (reboot) | `feat.opt.msrdc-infrastructure` | 7 SP1 and later | low |  | yes | frees space | community |
| Optional features | Telnet client (reboot) | `feat.opt.telnetclient` | 7 SP1 and later | low |  | yes | frees space | verified |
| Optional features | TFTP client (reboot) | `feat.opt.tftp` | 7 SP1 and later | low |  | yes | frees space | community |
| Optional features | Simple TCP/IP services (reboot) | `feat.opt.simpletcp` | 7 SP1 and later | low |  | yes | frees space | community |
| Optional features | Microsoft Defender Application Guard (reboot) | `feat.opt.windows-defender-applicationguard` | 10 and later | low |  | yes | frees space | verified |
| Optional features | DirectPlay (reboot) | `feat.opt.directplay` | 8 and later | low |  | yes | frees space | community |

### Debloat: Ads, AI & telemetry (71)

| Group | Item | id | Windows | Risk | Pre-checked | Admin | Effect | Evidence |
|---|---|---|---|---|---|---|---|---|
| Suggestions & sponsored apps | Stop automatic installs of suggested apps | `ads.silentinstall` | 10 and later | low |  |  | less background work | community |
| Suggestions & sponsored apps | Turn off tips, suggestions and Start recommendations | `ads.suggestions` | 10 and later | low |  |  | none | community |
| Suggestions & sponsored apps | Turn off Microsoft account notifications (policy) | `ads.accountnags` | 11 24H2 and later | low |  | yes | none | verified |
| Suggestions & sponsored apps | Turn off third-party suggestions in Windows Spotlight (policy) | `ads.spotlight` | 10 1607 and later | low |  | yes | none | verified |
| Suggestions & sponsored apps | Turn off Microsoft consumer experiences (policy) | `ads.consumer` | 10 1607 and later | low |  | yes | less background work | verified |
| Suggestions & sponsored apps | Turn off cloud optimized content (policy) | `ads.cloudcontent` | 10 20H2 and later | low |  | yes | none | verified |
| Search | Turn off web results in Start search | `ads.bingsearch` | 10 2004 and later | low |  | yes | none | community |
| Search | Turn off web results in Windows Search (policy) | `ads.websearch.policy` | 10 1607 and later | low |  | yes | none | verified |
| AI & widgets | Disable Widgets (policy) | `ads.widgets` | 11 21H2 and later | low |  | yes | less background work | verified |
| AI & widgets | Block Recall and snapshot saving (policy) (reboot) | `ads.recall` | 11 24H2 and later | low |  | yes | less background work | verified |
| AI & widgets | Hide Copilot button and set legacy TurnOffWindowsCopilot | `ads.copilot.legacy` | 11 21H2 to 11 23H2 | low |  | yes | none | verified |
| AI & widgets | Stop Microsoft Edge Update installing Copilot (policy) | `ads.copilot.noinstall` | 10 and later | low |  | yes | none | verified |
| Privacy | Turn off advertising ID | `ads.adid` | 10 and later | low |  |  | none | community |
| Privacy | Turn off tailored experiences | `ads.tailored` | 10 1703 and later | low |  |  | none | community |
| Privacy | Stop publishing activity history (policy) | `ads.activityfeed` | 10 1709 and later | low |  | yes | none | verified |
| Privacy | Never ask for feedback | `ads.feedback` | 10 and later | low |  |  | none | verified |
| Telemetry | Set diagnostic data to Required (policy) | `ads.telemetry.required` | 10 and later | low |  | yes | none | verified |
| Telemetry | Disable Connected User Experiences and Telemetry service | `ads.diagtrack` | 7 SP1 and later | moderate |  | yes | less background work | community |
| Telemetry | Disable CEIP and compatibility telemetry tasks | `ads.ceiptasks` | 7 SP1 and later | low |  | yes | less background work | community |
| AI & widgets | Turn off Click to Do (policy) | `ads.clicktodo` | 11 24H2 and later | low |  | yes | less background work | verified |
| AI & widgets | Turn off Paint AI features (policy) | `ads.paintai` | 11 22H2 and later | low |  | yes | none | verified |
| AI & widgets | Turn off Notepad AI features (policy) | `ads.notepadai` | 11 22H2 and later | low |  | yes | none | verified |
| AI & widgets | Turn off the Settings agent (policy) | `ads.settingsagent` | 11 24H2 and later | low |  | yes | none | verified |
| Microsoft Edge | Turn off Copilot and AI features in Edge (policy) | `ads.edge.ai` | 10 and later | low |  | yes | less background work | verified |
| Microsoft Edge | Turn off Edge ads, shopping and recommendations (policy) | `ads.edge.ads` | 10 and later | low |  | yes | none | verified |
| Microsoft Edge | Stop Edge running in the background (policy) | `ads.edge.background` | 10 and later | low |  | yes | less background work | verified |
| Microsoft Edge | Limit Edge diagnostic and personalization data (policy) | `ads.edge.telemetry` | 10 and later | low |  | yes | none | verified |
| Google Chrome | Remove Chrome's on-device AI model and stop re-downloads (policy) | `ads.chrome.ai` | 10 and later | low |  | yes | frees space | verified |
| Google Chrome | Turn off Gemini, AI Mode and Help me write in Chrome (policy) | `ads.chrome.gemini` | 10 and later | low |  | yes | none | verified |
| Google Chrome | Stop Chrome promotions and running after it is closed (policy) | `ads.chrome.background` | 10 and later | low |  | yes | less background work | verified |
| Suggestions & sponsored apps | Stop downloading device manufacturer apps and metadata (policy) | `ads.oemautoapps` | 10 and later | low |  | yes | less background work | verified |
| Telemetry | Stop sharing updates with other PCs (Delivery Optimization) | `ads.deliveryopt` | 10 and later | low |  | yes | less background work | verified |
| Privacy | Turn off online speech recognition | `ads.privacy.speech` | 10 and later | low |  |  | none | verified |
| Privacy | Turn off inking and typing personalization | `ads.privacy.inking` | 10 and later | low |  |  | none | verified |
| Privacy | Stop sharing your language list with websites | `ads.privacy.langlist` | 10 and later | low |  |  | none | verified |
| Privacy | Stop tracking app launches for Start and search | `ads.privacy.applaunch` | 10 and later | low |  |  | none | verified |
| Search | Turn off search highlights (policy) | `ads.searchhighlights` | 10 20H2 and later | low |  | yes | less background work | verified |
| Search | Keep Windows Search out of OneDrive, SharePoint and other cloud content (policy) | `ads.cloudsearch` | 10 1709 and later | low |  | yes | none | verified |
| Suggestions & sponsored apps | Remove website recommendations from Start (policy) | `ads.startsites` | 11 22H2 and later | low |  | yes | none | verified |
| Suggestions & sponsored apps | Remove the Recommended section from Start (policy) | `ads.startrecommended` | 11 22H2 and later | low |  | yes | none | verified |
| Suggestions & sponsored apps | Keep Microsoft News, Weather and Solitaire off this PC (policy) (dataloss) | `ads.inboxapps.policy` | 11 24H2 and later | moderate |  | yes | frees space | verified |
| Suggestions & sponsored apps | Turn off Spotlight in Settings, notifications, the desktop and after updates (policy) | `ads.spotlight.more` | 10 1803 and later | low |  | yes | less background work | verified |
| Suggestions & sponsored apps | Turn off Windows tips (policy) | `ads.tips.policy` | 10 1607 and later | low |  | yes | less background work | verified |
| Suggestions & sponsored apps | Turn off live tiles in the Windows 10 Start menu (policy) | `ads.livetiles` | 10 1803 to 10 22H2 | low |  | yes | less background work | verified |
| Suggestions & sponsored apps | Turn off Microsoft account content in Windows (policy) | `ads.accountcontent` | 11 21H2 and later | low |  | yes | none | verified |
| Suggestions & sponsored apps | Turn off Get Started (policy) | `ads.getstarted.policy` | 11 24H2 and later | low |  | yes | none | inference |
| AI & widgets | Turn off News and interests on the Windows 10 taskbar (policy) | `ads.newsinterests` | 10 1909 to 10 22H2 | low |  | yes | less background work | verified |
| AI & widgets | Remove the Meet Now icon from the Windows 10 taskbar (policy) | `ads.meetnow` | 10 1903 to 10 22H2 | low |  | yes | none | verified |
| Telemetry | Turn off the Windows Customer Experience Improvement Program (policy) | `ads.ceip` | 10 and later | low |  | yes | less background work | verified |
| Telemetry | Limit the logs and memory dumps sent with diagnostic data (policy) | `ads.diaglogs.limit` | 11 21H2 and later | low |  | yes | none | verified |
| Telemetry | Turn off app usage tracing for compatibility data (policy) | `ads.appinventory` | 11 24H2 and later | low |  | yes | less background work | verified |
| Privacy | Stop syncing the clipboard across devices (policy) | `ads.cloudclipboard` | 10 1809 and later | low |  | yes | none | verified |
| Privacy | Stop syncing Windows settings to your Microsoft account (policy) | `ads.settingsync` | 10 and later | low |  | yes | none | verified |
| Privacy | Stop Store apps running in the background (policy) | `ads.backgroundapps` | 10 1703 and later | moderate |  | yes | less background work | verified |
| Privacy | Stop sending inking and typing data to Microsoft (policy) | `ads.inking.policy` | 10 1803 and later | low |  | yes | none | verified |
| Privacy | Never ask for feedback, all accounts (policy) | `ads.feedback.policy` | 10 1607 and later | low |  | yes | none | verified |
| Privacy | Turn off the advertising ID, all accounts (policy) | `ads.adid.policy` | 10 1607 and later | low |  | yes | none | verified |
| Privacy | Turn off Windows settings backup for work accounts (policy) | `ads.settingsbackup` | 10 22H2 and later | moderate |  | yes | none | verified |
| Microsoft 365 Apps | Send only required diagnostic data from Office (policy) | `ads.office.diagdata` | 7 SP1 and later | low |  | yes | none | verified |
| Microsoft 365 Apps | Turn off optional connected experiences in Office (policy) | `ads.office.connected` | 7 SP1 and later | low |  | yes | none | verified |
| Developer tools | Opt out of PowerShell 7 telemetry | `ads.pwshtelemetry` | 7 SP1 and later | low |  |  | none | verified |
| Developer tools | Opt out of .NET SDK telemetry | `ads.dotnettelemetry` | 7 SP1 and later | low |  |  | none | verified |
| Developer tools | Turn off the Visual Studio Experience Improvement Program (policy) | `ads.vsceip` | 7 SP1 and later | low |  | yes | none | verified |
| Microsoft Edge | Stop Edge recreating its desktop shortcut (policy) | `ads.edge.shortcut` | 10 and later | low |  | yes | none | verified |
| Microsoft Edge | Keep Secure DNS on in Edge (policy) | `ads.edge.securedns` | 10 and later | low |  | yes | none | verified |
| Google Chrome | Keep Secure DNS on in Chrome (policy) | `ads.chrome.securedns` | 10 and later | low |  | yes | none | verified |
| Mozilla Firefox | Turn off Firefox sponsored content and recommendations (policy) | `ads.firefox.ads` | 10 and later | low |  | yes | none | verified |
| Mozilla Firefox | Turn off Firefox telemetry and studies (policy) | `ads.firefox.telemetry` | 10 and later | low |  | yes | less background work | verified |
| Brave | Turn off Brave Rewards, Wallet, VPN, Leo and News (policy) | `ads.brave.features` | 10 and later | low |  | yes | less background work | inference |
| Brave | Stop Brave's usage ping (policy) | `ads.brave.statsping` | 10 and later | low |  | yes | none | inference |
| Brave | Keep Secure DNS on in Brave (policy) | `ads.brave.securedns` | 10 and later | low |  | yes | none | inference |

Dynamic items added at runtime (not listed): enabled startup entries (`startup.*`), enabled scheduled tasks outside `\Microsoft\` (`task.*`), installed Store apps the catalog does not describe (`appx.*`), and imported winapp2 rules (`winapp2.*`).

## Appendix B. Sources

- https://aid.her.jp/uratan/clm/iv-keys.html
- https://app.opencve.io/cve/CVE-2025-21420
- https://attack.mitre.org/techniques/T1070/
- https://attack.mitre.org/techniques/T1070/001/
- https://attack.mitre.org/techniques/T1070/003/
- https://attack.mitre.org/techniques/T1070/004/
- https://attack.mitre.org/techniques/T1070/007/
- https://attack.mitre.org/techniques/T1485/
- https://attack.mitre.org/techniques/T1490/
- https://attack.mitre.org/techniques/T1546/011/
- https://attack.mitre.org/techniques/T1562/004/
- https://binary.ninja/2026/08/04/ucpd-dynamic-rules.html
- https://blog.chromium.org/2020/05/a-safer-and-more-private-browsing-DoH.html
- https://blog.didierstevens.com/2019/10/15/powershell-add-type-csc-exe
- https://blog.talosintelligence.com/2017/09/avast-distributes-malware.html
- https://blogs.windows.com/windows-insider/2025/06/02/updates-to-windows-for-the-digital-markets-act/
- https://chromium.googlesource.com/chromium/src/+/main/components/policy/resources/templates/policy_definitions/GenerativeAI/AIModeSettings.yaml
- https://chromium.googlesource.com/chromium/src/+/main/components/policy/resources/templates/policy_definitions/GenerativeAI/GeminiSettings.yaml
- https://chromium.googlesource.com/chromium/src/+/main/components/policy/resources/templates/policy_definitions/GenerativeAI/GenAILocalFoundationalModelSettings.yaml
- https://chromium.googlesource.com/chromium/src/+/main/components/policy/resources/templates/policy_definitions/GenerativeAI/HelpMeWriteSettings.yaml
- https://chromium.googlesource.com/chromium/src/+/main/components/policy/resources/templates/policy_definitions/Miscellaneous/BackgroundModeEnabled.yaml
- https://chromium.googlesource.com/chromium/src/+/main/components/policy/resources/templates/policy_definitions/Miscellaneous/DnsOverHttpsMode.yaml
- https://chromium.googlesource.com/chromium/src/+/main/components/policy/resources/templates/policy_definitions/Miscellaneous/PromotionsEnabled.yaml
- https://community.ccleaner.com/t/i-need-some-guidance-on-using-cc/29929
- https://community.ccleaner.com/t/wipe-free-space-user-assist-history-and-desktop-shortcuts/39283
- https://community.f-secure.com/common-home-de/kb/articles/5443-cleaning-temporary-internet-files-folder-in-microsoft-windows
- https://csrc.nist.gov/pubs/sp/800/88/r2/final
- https://detection.fyi/sigmahq/sigma/windows/builtin/taskscheduler/win_taskscheduler_susp_schtasks_delete_or_disable/
- https://detection.fyi/sigmahq/sigma/windows/process_creation/proc_creation_win_cipher_overwrite_deleted_data
- https://devblogs.microsoft.com/insidemsix/msix-servicing-while-in-use/
- https://devblogs.microsoft.com/powershell/powershell-7-coming-to-windows/
- https://devolutions.net/blog/using-rdp-without-leaving-traces-the-mstsc-public-mode/
- https://docs.bleachbit.org/cml/cleanerml.html
- https://docs.gimp.org/3.0/en/gimp-document-dialog.html
- https://docs.gimp.org/3.0/en/gimp-prefs-help.html
- https://docs.npmjs.com/cli/v10/commands/npm-cache
- https://firefox-admin-docs.mozilla.org/reference/policies/disabledefaultbrowseragent/
- https://firefox-admin-docs.mozilla.org/reference/policies/disablefirefoxstudies/
- https://firefox-admin-docs.mozilla.org/reference/policies/disabletelemetry/
- https://firefox-admin-docs.mozilla.org/reference/policies/firefoxhome/
- https://firefox-admin-docs.mozilla.org/reference/policies/firefoxsuggest/
- https://firefox-admin-docs.mozilla.org/reference/policies/usermessaging/
- https://github.com/Aleksoid1978/MPC-BE/blob/master/src/DSUtil/Profile.cpp
- https://github.com/Aleksoid1978/MPC-BE/blob/master/src/apps/mplayerc/MainFrm.cpp
- https://github.com/Aleksoid1978/MPC-BE/tree/master/src/apps/mplayerc
- https://github.com/DisplayXR/displayxr-runtime/pull/1793
- https://github.com/GNOME/gimp/tree/master/app
- https://github.com/GNOME/gtk
- https://github.com/HandBrake/HandBrake/tree/master/win/CS/HandBrakeWPF
- https://github.com/JetBrains/intellij-community/blob/master/platform/platform-impl/src/com/intellij/ide/RecentProjectsManagerBase.kt
- https://github.com/LibreOffice/core
- https://github.com/LibreOffice/core/tree/master/officecfg/registry
- https://github.com/MoscaDotTo/Winapp2
- https://github.com/PowerShell/PowerShell/issues/27358
- https://github.com/Raphire/Win11Debloat
- https://github.com/SigmaHQ/sigma/blob/master/rules/windows/process_creation/proc_creation_win_csc_susp_dynamic_compilation.yml
- https://github.com/The-Virtual-Desktop-Team/Virtual-Desktop-Optimization-Tool
- https://github.com/audacity/audacity/tree/Audacity-2.4.2/src
- https://github.com/audacity/audacity/tree/release-3.7.9/libraries
- https://github.com/audacity/audacity/tree/release-3.7.9/src
- https://github.com/bleachbit/bleachbit
- https://github.com/clsid2/mpc-hc/blob/develop/src/mpc-hc/AppSettings.cpp
- https://github.com/clsid2/mpc-hc/blob/develop/src/mpc-hc/Profile.cpp
- https://github.com/clsid2/mpc-hc/blob/develop/src/mpc-hc/mplayerc.cpp
- https://github.com/golang/go/blob/master/src/cmd/go/internal/cache/default.go
- https://github.com/hiratinspace/ScreenTail/pull/251
- https://github.com/ip7z/7zip/blob/main/CPP/7zip/UI/Common/ZipRegistry.cpp
- https://github.com/ip7z/7zip/blob/main/CPP/7zip/UI/FileManager/ViewSettings.cpp
- https://github.com/ip7z/7zip/tree/main/CPP/7zip/UI/FileManager
- https://github.com/keydet89/RegRipper3.0/blob/master/plugins/adobe.pl
- https://github.com/notepad-plus-plus/notepad-plus-plus/blob/master/PowerEditor/src/Parameters.cpp
- https://github.com/videolan/vlc/blob/3.0.x/src/win32/dirs.c
- https://github.com/videolan/vlc/tree/3.0.x/modules/gui/qt
- https://github.com/winscp/winscp/tree/master/source
- https://github.com/wxWidgets/wxWidgets/blob/master/src/common/fileconf.cpp
- https://help.libreoffice.org/latest/en-US/text/shared/01/01990000.html
- https://learn.microsoft.com/cs-cz/windows-hardware/drivers/ddi/wdm/nf-wdm-iochecklinkshareaccess
- https://learn.microsoft.com/defender-endpoint/controlled-folders
- https://learn.microsoft.com/defender-endpoint/troubleshoot-service-startup-problems
- https://learn.microsoft.com/en-ca/sysinternals/downloads/pendmoves
- https://learn.microsoft.com/en-ie/Windows/Win32/wmisdk/winmgmt
- https://learn.microsoft.com/en-sg/windows/msix/desktop/managing-your-msix-deployment-troubleshooting
- https://learn.microsoft.com/en-us/answers/a/1260848
- https://learn.microsoft.com/en-us/answers/questions/383995/clusterperformancehistory-volume-wants-to-be-repai
- https://learn.microsoft.com/en-us/answers/questions/430008/remote-desktop-cache-permanently-caching-bitmaps
- https://learn.microsoft.com/en-us/archive/blogs/embedded/master-your-quantum
- https://learn.microsoft.com/en-us/archive/blogs/joscon/fixing-component-store-corruption-in-windows-8-and-windows-server-2012
- https://learn.microsoft.com/en-us/archive/blogs/poshchap/security-focus-defending-powershell-with-the-anti-malware-scan-interface-amsi
- https://learn.microsoft.com/en-us/archive/blogs/ryanmy/misinformation-and-the-the-prefetch-flag
- https://learn.microsoft.com/en-us/defender-endpoint/controlled-folder-access-overview
- https://learn.microsoft.com/en-us/defender-endpoint/enable-controlled-folders
- https://learn.microsoft.com/en-us/deployedge/edge-ie-mode-faq
- https://learn.microsoft.com/en-us/deployedge/microsoft-edge-browser-policies/diagnosticdata
- https://learn.microsoft.com/en-us/deployedge/microsoft-edge-browser-policies/userdatasnapshotretentionlimit
- https://learn.microsoft.com/en-us/deployedge/microsoft-edge-policies
- https://learn.microsoft.com/en-us/deployedge/microsoft-edge-policies/dnsoverhttpsmode
- https://learn.microsoft.com/en-us/deployedge/microsoft-edge-update-policies
- https://learn.microsoft.com/en-us/dotnet/core/tools/telemetry
- https://learn.microsoft.com/en-us/iis/manage/provisioning-and-managing-iis/managing-iis-log-file-storage
- https://learn.microsoft.com/en-us/lifecycle/products/windows-7
- https://learn.microsoft.com/en-us/lifecycle/products/windows-81
- https://learn.microsoft.com/en-us/microsoft-365-apps/companions/overview
- https://learn.microsoft.com/en-us/microsoft-365-apps/privacy/manage-privacy-controls
- https://learn.microsoft.com/en-us/microsoftteams/custom-meeting-backgrounds
- https://learn.microsoft.com/en-us/nuget/consume-packages/managing-the-global-packages-and-cache-folders
- https://learn.microsoft.com/en-us/outlook/troubleshoot/message-body/attachments-issues-outlook
- https://learn.microsoft.com/en-us/powershell/module/appx/remove-appxpackage
- https://learn.microsoft.com/en-us/powershell/module/appx/reset-appxpackage
- https://learn.microsoft.com/en-us/powershell/module/dism/remove-appxprovisionedpackage
- https://learn.microsoft.com/en-us/powershell/module/dnsclient/clear-dnsclientcache
- https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_execution_policies
- https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_logging_windows
- https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_powershell_exe
- https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_telemetry
- https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_try_catch_finally
- https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_windows_powershell_compatibility
- https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.management/enable-computerrestore?view=powershell-5.1
- https://learn.microsoft.com/en-us/powershell/module/mmagent/enable-mmagent
- https://learn.microsoft.com/en-us/powershell/module/scheduledtasks/disable-scheduledtask
- https://learn.microsoft.com/en-us/powershell/module/storage/get-physicaldisk
- https://learn.microsoft.com/en-us/powershell/module/storage/repair-volume
- https://learn.microsoft.com/en-us/powershell/scripting/windows-powershell/wmf/setup/install-configure
- https://learn.microsoft.com/en-us/powershell/windows/module-compatibility
- https://learn.microsoft.com/en-us/previous-versions/hh852126(v=technet.10)
- https://learn.microsoft.com/en-us/previous-versions/powershell/scripting/windows-powershell/wmf/whats-new/release-notes
- https://learn.microsoft.com/en-us/previous-versions/technet-magazine/dd547078(v=msdn.10)
- https://learn.microsoft.com/en-us/previous-versions/troubleshoot/windows-client/address-disk-space-issues-caused-by-winsxs
- https://learn.microsoft.com/en-us/previous-versions/windows/embedded/ff793976(v=winembedded.60)
- https://learn.microsoft.com/en-us/previous-versions/windows/it-pro/windows-10/security/threat-protection/auditing/event-1102
- https://learn.microsoft.com/en-us/previous-versions/windows/it-pro/windows-10/security/threat-protection/security-policy-settings/shutdown-clear-virtual-memory-pagefile
- https://learn.microsoft.com/en-us/previous-versions/windows/it-pro/windows-8.1-and-8/dn251566%28v=win.10%29?redirectedfrom=MSDN
- https://learn.microsoft.com/en-us/sysinternals/downloads/handle
- https://learn.microsoft.com/en-us/troubleshoot/microsoftteams/teams-administration/clear-teams-cache
- https://learn.microsoft.com/en-us/troubleshoot/windows-client/application-management/dotnet-framework-35-installation-error
- https://learn.microsoft.com/en-us/troubleshoot/windows-client/shell-experience/modern-inbox-store-apps-troubleshooting-guidance
- https://learn.microsoft.com/en-us/troubleshoot/windows-server/backup-and-storage/automating-disk-cleanup-tool
- https://learn.microsoft.com/en-us/troubleshoot/windows-server/installing-updates-features-roles/fix-windows-update-errors
- https://learn.microsoft.com/en-us/troubleshoot/windows-server/networking/ip-default-gateway-settings-assigned-incorrectly
- https://learn.microsoft.com/en-us/troubleshoot/windows-server/networking/tcpip-performance-known-issues
- https://learn.microsoft.com/en-us/troubleshoot/windows-server/performance/memory-dump-file-options
- https://learn.microsoft.com/en-us/troubleshoot/windows-server/performance/system-shutdown-stops-responding-issues
- https://learn.microsoft.com/en-us/troubleshoot/windows-server/shell-experience/temp-folder-with-logon-session-id-deleted
- https://learn.microsoft.com/en-us/troubleshoot/windows-server/windows-security/use-cipher-to-overwrite-deleted-data
- https://learn.microsoft.com/en-us/typography/fonts/windows_7_font_list
- https://learn.microsoft.com/en-us/uwp/api/windows.applicationmodel.datatransfer.clipboard.clearhistory
- https://learn.microsoft.com/en-us/uwp/api/windows.applicationmodel.startuptaskstate
- https://learn.microsoft.com/en-us/visualstudio/ide/visual-studio-experience-improvement-program
- https://learn.microsoft.com/en-us/windows-hardware/design/device-experiences/powercfg-command-line-options
- https://learn.microsoft.com/en-us/windows-hardware/drivers/debugger/kernel-live-dump-code-reference
- https://learn.microsoft.com/en-us/windows-hardware/drivers/devtest/bcdedit--set
- https://learn.microsoft.com/en-us/windows-hardware/manufacture/desktop/clean-up-the-winsxs-folder
- https://learn.microsoft.com/en-us/windows-hardware/manufacture/desktop/compact-os
- https://learn.microsoft.com/en-us/windows-hardware/manufacture/desktop/configure-a-windows-repair-source?view=windows-11
- https://learn.microsoft.com/en-us/windows-hardware/manufacture/desktop/dism-global-options-for-command-line-syntax
- https://learn.microsoft.com/en-us/windows-hardware/manufacture/desktop/dism-storage-reserve
- https://learn.microsoft.com/en-us/windows-hardware/manufacture/desktop/features-on-demand-non-language-fod
- https://learn.microsoft.com/en-us/windows-hardware/manufacture/desktop/net-framework-35-deployment-errors-and-resolution-steps?view=windows-11
- https://learn.microsoft.com/en-us/windows-hardware/manufacture/desktop/repair-a-windows-image
- https://learn.microsoft.com/en-us/windows-server/administration/server-core/what-is-server-core
- https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/certutil
- https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/cleanmgr
- https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/gpupdate
- https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/klist
- https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/lodctr
- https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/nbtstat
- https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/netcfg
- https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/netsh
- https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/netsh-advfirewall
- https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/netsh-interface
- https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/netsh-winhttp
- https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/netsh-winsock
- https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/netsh-wlan
- https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/sfc
- https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/vssadmin
- https://learn.microsoft.com/en-us/windows-server/security/credentials-protection-and-management/configuring-additional-lsa-protection
- https://learn.microsoft.com/en-us/windows-server/storage/file-server/troubleshoot/detect-enable-and-disable-smbv1-v2-v3
- https://learn.microsoft.com/en-us/windows/android/wsa/
- https://learn.microsoft.com/en-us/windows/client-management/deploy-unified-copilot-app
- https://learn.microsoft.com/en-us/windows/client-management/manage-notepad
- https://learn.microsoft.com/en-us/windows/client-management/manage-recall
- https://learn.microsoft.com/en-us/windows/client-management/mdm/policy-csp-admx-appcompat
- https://learn.microsoft.com/en-us/windows/client-management/mdm/policy-csp-admx-icm
- https://learn.microsoft.com/en-us/windows/client-management/mdm/policy-csp-admx-windowsexplorer
- https://learn.microsoft.com/en-us/windows/client-management/mdm/policy-csp-appdeviceinventory
- https://learn.microsoft.com/en-us/windows/client-management/mdm/policy-csp-applicationmanagement#removedefaultmicrosoftstorepackages
- https://learn.microsoft.com/en-us/windows/client-management/mdm/policy-csp-experience
- https://learn.microsoft.com/en-us/windows/client-management/mdm/policy-csp-experience#allowwindowstips
- https://learn.microsoft.com/en-us/windows/client-management/mdm/policy-csp-experience#disableconsumeraccountstatecontent
- https://learn.microsoft.com/en-us/windows/client-management/mdm/policy-csp-experience#disablegetstarted
- https://learn.microsoft.com/en-us/windows/client-management/mdm/policy-csp-experience#donotshowfeedbacknotifications
- https://learn.microsoft.com/en-us/windows/client-management/mdm/policy-csp-feeds
- https://learn.microsoft.com/en-us/windows/client-management/mdm/policy-csp-notifications
- https://learn.microsoft.com/en-us/windows/client-management/mdm/policy-csp-privacy
- https://learn.microsoft.com/en-us/windows/client-management/mdm/policy-csp-privacy#disableadvertisingid
- https://learn.microsoft.com/en-us/windows/client-management/mdm/policy-csp-search
- https://learn.microsoft.com/en-us/windows/client-management/mdm/policy-csp-search#allowcloudsearch
- https://learn.microsoft.com/en-us/windows/client-management/mdm/policy-csp-settingssync#enablewindowsbackup
- https://learn.microsoft.com/en-us/windows/client-management/mdm/policy-csp-start
- https://learn.microsoft.com/en-us/windows/client-management/mdm/policy-csp-storage
- https://learn.microsoft.com/en-us/windows/client-management/mdm/policy-csp-system#limitdiagnosticlogcollection
- https://learn.microsoft.com/en-us/windows/client-management/mdm/policy-csp-system#limitdumpcollection
- https://learn.microsoft.com/en-us/windows/client-management/mdm/policy-csp-textinput#allowlinguisticdatacollection
- https://learn.microsoft.com/en-us/windows/compatibility/startup-apps
- https://learn.microsoft.com/en-us/windows/configuration/point-in-time-restore/
- https://learn.microsoft.com/en-us/windows/configuration/policy-based-inbox-app-removal/policy-based-inbox-app-removal
- https://learn.microsoft.com/en-us/windows/configuration/windows-backup/
- https://learn.microsoft.com/en-us/windows/deployment/do/waas-delivery-optimization-monitor
- https://learn.microsoft.com/en-us/windows/deployment/do/waas-delivery-optimization-reference
- https://learn.microsoft.com/en-us/windows/deployment/update/windows-update-resources
- https://learn.microsoft.com/en-us/windows/desktop/Services/interactive-services
- https://learn.microsoft.com/en-us/windows/msix/desktop/desktop-to-uwp-behind-the-scenes
- https://learn.microsoft.com/en-us/windows/msix/desktop/flexible-virtualization
- https://learn.microsoft.com/en-us/windows/privacy/configure-windows-diagnostic-data-in-your-organization
- https://learn.microsoft.com/en-us/windows/privacy/manage-connections-from-windows-operating-system-components-to-microsoft-services
- https://learn.microsoft.com/en-us/windows/privacy/manage-connections-from-windows-operating-system-components-to-microsoft-services#1824-news-and-interests
- https://learn.microsoft.com/en-us/windows/release-health/release-information
- https://learn.microsoft.com/en-us/windows/release-health/status-windows-11-26h2
- https://learn.microsoft.com/en-us/windows/release-health/windows11-release-information
- https://learn.microsoft.com/en-us/windows/whats-new/deprecated-features
- https://learn.microsoft.com/en-us/windows/whats-new/removed-features
- https://learn.microsoft.com/en-us/windows/win32/amsi/dev-audience
- https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-getfinalpathnamebyhandlew
- https://learn.microsoft.com/en-us/windows/win32/api/powrprof/nf-powrprof-powerrestoredefaultpowerschemes
- https://learn.microsoft.com/en-us/windows/win32/api/restartmanager/ne-restartmanager-rm_app_type
- https://learn.microsoft.com/en-us/windows/win32/api/restartmanager/nf-restartmanager-rmcancelcurrenttask
- https://learn.microsoft.com/en-us/windows/win32/api/restartmanager/nf-restartmanager-rmgetlist
- https://learn.microsoft.com/en-us/windows/win32/api/restartmanager/nf-restartmanager-rmregisterresources
- https://learn.microsoft.com/en-us/windows/win32/api/restartmanager/nf-restartmanager-rmrestart
- https://learn.microsoft.com/en-us/windows/win32/api/restartmanager/nf-restartmanager-rmshutdown
- https://learn.microsoft.com/en-us/windows/win32/api/restartmanager/nf-restartmanager-rmstartsession
- https://learn.microsoft.com/en-us/windows/win32/api/restartmanager/ns-restartmanager-rm_process_info
- https://learn.microsoft.com/en-us/windows/win32/api/restartmanager/ns-restartmanager-rm_unique_process
- https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-movefileexw
- https://learn.microsoft.com/en-us/windows/win32/cimwin32prov/win32-computersystem
- https://learn.microsoft.com/en-us/windows/win32/debug/system-error-codes--0-499-
- https://learn.microsoft.com/en-us/windows/win32/debug/system-error-codes--1000-1299-
- https://learn.microsoft.com/en-us/windows/win32/rstmgr/guidelines-for-applications
- https://learn.microsoft.com/en-us/windows/win32/sr/calling-srsetrestorepoint
- https://learn.microsoft.com/en-us/windows/win32/sysinfo/file-times
- https://learn.microsoft.com/en-us/windows/win32/taskschd/registeredtask-enabled
- https://learn.microsoft.com/powershell/module/microsoft.powershell.core/about/about_arrays
- https://learn.microsoft.com/powershell/module/microsoft.powershell.core/about/about_requires
- https://learn.microsoft.com/powershell/module/microsoft.powershell.management/clear-recyclebin
- https://learn.microsoft.com/powershell/module/microsoft.powershell.management/set-location
- https://learn.microsoft.com/powershell/module/microsoft.powershell.security/set-executionpolicy
- https://learn.microsoft.com/powershell/module/storage/optimize-volume
- https://learn.microsoft.com/windows-hardware/drivers/devtest/pnputil-command-syntax
- https://learn.microsoft.com/windows-hardware/drivers/install/hklm-system-currentcontrolset-services-registry-tree
- https://learn.microsoft.com/windows-server/administration/windows-commands/cleanmgr
- https://learn.microsoft.com/windows-server/administration/windows-commands/defrag
- https://learn.microsoft.com/windows-server/administration/windows-commands/manage-bde-wipefreespace
- https://learn.microsoft.com/windows-server/administration/windows-commands/wevtutil
- https://learn.microsoft.com/windows/apps/develop/data/store-and-retrieve-app-data
- https://learn.microsoft.com/windows/client-management/manage-windows-copilot
- https://learn.microsoft.com/windows/client-management/mdm/policy-csp-admx-systemrestore
- https://learn.microsoft.com/windows/client-management/mdm/policy-csp-newsandinterests
- https://learn.microsoft.com/windows/client-management/mdm/policy-csp-windowsai
- https://learn.microsoft.com/windows/deployment/do/waas-delivery-optimization-monitor
- https://learn.microsoft.com/windows/privacy/changes-to-windows-diagnostic-data-collection
- https://learn.microsoft.com/windows/security/threat-protection/auditing/event-4719
- https://learn.microsoft.com/windows/win32/api/srrestoreptapi/nf-srrestoreptapi-srsetrestorepointw
- https://learn.microsoft.com/windows/win32/api/winnt/ns-winnt-process-mitigation-redirection-trust-policy
- https://learn.microsoft.com/windows/win32/appxpkg/troubleshooting
- https://learn.microsoft.com/windows/win32/fileio/maximum-file-path-limitation
- https://lightrun.com/answers/powershell-powershell-surprising-behavior-of--array-subexpression-operator-with-arrayscollections-created-with-new-o
- https://manpages.debian.org/trixie/filezilla-common/fzdefaults.xml.5.en.html
- https://manual.audacityteam.org/man/file_menu_recent_files.html
- https://microsoft.github.io/MIDI/kb/mmcss-task-settings/
- https://msdn.microsoft.com/en-us/library/aa384138(v=vs.85)
- https://msdn.microsoft.com/en-us/library/ff469516.aspx
- https://msdn.microsoft.com/en-us/library/ff469527.aspx
- https://msrc.microsoft.com/update-guide/vulnerability/CVE-2025-21420
- https://newsgroup.xnview.com/viewtopic.php?p=181747
- https://npp-user-manual.org/docs/config-files/
- https://npp-user-manual.org/docs/preferences/
- https://nvd.nist.gov/vuln/detail/CVE-2025-3462
- https://nvd.nist.gov/vuln/detail/CVE-2025-6230
- https://ogmini.github.io/2025/06/10/Windows-Notepad-Recent-Files.html
- https://pip.pypa.io/en/stable/topics/caching/
- https://plaso.readthedocs.io/en/stable/_modules/plaso/parsers/winreg_plugins/networks.html
- https://research.splunk.com/endpoint/5f8671b6-07a7-425d-b3da-c39a53f2a6ae/
- https://seclists.org/fulldisclosure/2025/Jun/13
- https://sources.debian.org/src/filezilla/3.72.1-1/src/
- https://sources.debian.org/src/putty/0.83-3/windows/jump-list.c
- https://sources.debian.org/src/putty/0.83-3/windows/storage.c
- https://support.brave.app/hc/en-us/articles/360039248271
- https://support.microsoft.com/en-gb/windows/use-network-reset-c9131aa0-7463-427b-a13e-4a61c50708ef
- https://support.microsoft.com/en-us/help/2860880
- https://support.microsoft.com/en-us/help/4002019
- https://support.microsoft.com/en-us/help/5130367
- https://support.microsoft.com/en-us/help/972034
- https://support.microsoft.com/en-us/kb/4341045
- https://support.microsoft.com/en-us/office/reset-onedrive-34701e00-bf7b-42db-b960-84905399050c
- https://support.microsoft.com/en-us/onenote/moving-to-onenote-on-windows
- https://support.microsoft.com/en-us/topic/a255f612-2949-4373-a566-ff6f3f474613
- https://support.microsoft.com/en-us/topic/update-for-windows-management-framework-5-1-for-windows-7-and-windows-server-2008-r2-918077a1-ebc1-289f-bc04-8cc4546eafd0
- https://support.microsoft.com/en-us/windows/experience/connectivity-networking/fix-wi-fi-connection-issues-in-windows
- https://support.microsoft.com/help/3068708
- https://support.microsoft.com/help/5005357
- https://support.microsoft.com/help/5062710
- https://support.microsoft.com/help/5067470
- https://support.microsoft.com/help/5132953
- https://support.microsoft.com/help/5137172
- https://support.microsoft.com/kb/2328240
- https://support.microsoft.com/kb/2563254
- https://support.microsoft.com/kb/2852386
- https://support.microsoft.com/kb/299357
- https://support.microsoft.com/kb/929852
- https://support.microsoft.com/office/dba65c49-648d-4d76-9f88-b7bc22a2cc3d
- https://techcommunity.microsoft.com/blog/askperf/wmi-repository-corruption-or-not/375484
- https://techcommunity.microsoft.com/blog/coreinfrastructureandsecurityblog/how-to-clean-up-the-winsxs-directory-and-free-up-disk-space-on-windows-server-20/257250
- https://techcommunity.microsoft.com/blog/filecab/support-ends-for-windows-server-2008-r2-windows-7-8-1/3712704
- https://techcommunity.microsoft.com/blog/windows-itpro-blog/managing-reserved-storage-in-windows-10-environments/1297070
- https://techcommunity.microsoft.com/blog/windows-itpro-blog/point-in-time-restore-for-windows-11-is-now-generally-available/4508101
- https://techcommunity.microsoft.com/blog/windows-itpro-blog/policy-based-removal-of-pre-installed-microsoft-store-apps/4463835
- https://techcommunity.microsoft.com/blog/windows-itpro-blog/vbscript-deprecation-detectionstrategies-for-windows/4414325
- https://techcommunity.microsoft.com/discussions/edgeinsiderenterprise/found-a-bug-in-edge-87-policy/1801503
- https://techcommunity.microsoft.com/t5/configuration-manager/windows-10-0-18362-145-kb4498523-dism-fails-offline-resetbase/m-p/665329
- https://technet.microsoft.com/en-us/jj647761
- https://technet.microsoft.com/en-us/library/dd393137(v=ws.10)
- https://technet.microsoft.com/en-us/library/ff458356.aspx
- https://technet.microsoft.com/library/dd744582(v=ws.10)
- https://technet.microsoft.com/library/hh824822.aspx
- https://technet.microsoft.com/library/hh831536.aspx
- https://techshelps.github.io/WinRAR/html/HELPGeneralSettings.htm
- https://techtarget.com/searchenterprisedesktop/blog/Windows-Enterprise-Desktop/Second-Reboot-Fixes-DISM-StartComponentCleanup-Error-6824
- https://thehackernews.com/2025/05/asus-patches-driverhub-rce-flaws.html
- https://winreg-kb.readthedocs.io/en/latest/sources/application-keys/WinRAR.html
- https://winscp.net/eng/docs/config
- https://winscp.net/eng/docs/ui_cleanup
- https://www.adobe.com/devnet-docs/acrobatetk/tools/AdminGuide/preferences.html
- https://www.adobe.com/devnet-docs/acrobatetk/tools/PrefRef/Windows/AVGeneral.html
- https://www.audacityteam.org/manual/menu-bar/file/
- https://www.crowdstrike.com/en-us/blog/windows-restart-manager-part-1/
- https://www.crowdstrike.com/en-us/blog/windows-restart-manager-part-2/
- https://www.csis.com/csis-tech-blog/acrobat-reader-connector-icons
- https://www.dell.com/support/kbdoc/000186019
- https://www.ghacks.net/?p=205071
- https://www.ghisler.ch/board/viewtopic.php?p=353225
- https://www.helpnetsecurity.com/2026/06/26/microsoft-windows-10-free-security-updates-esu-program/
- https://www.hexacorn.com/blog/?p=5992
- https://www.irfanview.com/faq.htm
- https://www.irfanview.net/help/guida/hlp_propertiesx_others_3.htm
- https://www.jetbrains.com/help/idea/directories-used-by-the-ide-to-store-settings-caches-plugins-and-logs.html
- https://www.levelblue.com/blogs/spiderlabs-blog/windows-search-index-the-forensic-artifact-youve-been-searching-for/
- https://www.microsoft.com/en-us/download/details.aspx?id=54616
- https://www.microsoft.com/en-us/security/blog/2024/05/15/threat-actors-misusing-quick-assist-in-social-engineering-attacks-leading-to-ransomware/
- https://www.microsoft.com/en-us/windows/extended-security-updates
- https://www.powershellgallery.com/packages/IntuneEnrollmentRepair/1.0.8/Content/IntuneEnrollmentRepair.psm1
- https://www.sans.org/white-papers/33659/
- https://www.trishtech.com/2022/10/how-to-make-xnview-mp-auto-purge-recent-files-list/
- https://www.tweakhound.com/BadTweaks_pdfback/The%20Memory-Optimization%20Hoax%20_%20IT%20Pro.pdf
- https://www.verboon.info/2011/11/new-defrag-options-in-windows-8/
- https://www.voidtools.com/support/everything/options/
- https://www.voidtools.com/support/everything/run_history/
- https://www.voidtools.com/support/everything/search_history/
- https://www.zerodayinitiative.com/blog/2022/3/16/abusing-arbitrary-file-deletes-to-escalate-privilege-and-other-great-tricks
