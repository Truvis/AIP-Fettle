# Where Windows 11 puts temporary and removable files

Research note for Fettle, topic 02. It lists the temporary, cache, log, dump, update and upgrade-remnant locations that
Windows 11 creates and that can be removed, says under which conditions, and maps each one to the Fettle catalog. It
was written on 2026-12-14 on a test PC: Windows 11 Enterprise, build 26300 (26H2), 4 GiB of RAM, a 63 GiB system
volume, not a Copilot+ PC, not joined to a domain. It was revised the same day after an adversarial review. All work on
the PC was read-only. Nothing was deleted, stopped or changed.

Fettle and Palisade are different tools. This note covers cleanup only. It proposes no security-settings scope.

## Summary

- Build 26300 has 32 Disk Cleanup handlers under `HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Explorer\VolumeCaches`
  (22 of them also under `WOW6432Node`). Fettle drives 21 through cleanmgr. Of the 11 it does not drive, 6 have an
  equivalent Fettle item, 3 are only partly covered (Temporary Files, System error memory dump files, Windows Error
  Reporting Files), and 2 are left out: `DownloadsFolder` (user data, rightly) and `Offline Pages Files` (legacy).
- Windows' own "Temporary Files" handler is wider than its name. On 26300 it sweeps eight trees: `%TEMP%`,
  `%WINDIR%\Temp`, `%WINDIR%\Logs`, `%WINDIR%\System32\LogFiles`, `%WINDIR%\SystemTemp`, Task Manager live kernel
  dumps, `%PROGRAMDATA%\Microsoft\WDF` and `%PROGRAMDATA%\Microsoft\Windows\HiveUpload`. Its class is an undocumented
  "Temporary Files Cleaner", not the documented DataDrivenCleaner, so its exact rules are not verified. Fettle has no
  item for five of the eight trees.
- `%WINDIR%\SystemTemp` is where callers of `GetTempPath2` that run as SYSTEM put temp files (Windows 11; Windows 10
  since 2025). SYSTEM callers of the older `GetTempPath` still use `%WINDIR%\Temp`. SystemTemp also holds servicing-stack
  binaries during and after servicing sessions. Fettle has no item for it. A new item must be off by default and gated.
- Fettle's age filter reads only `LastWriteTime`. CreationTime is not a safe fix either: unpacked and copied files keep
  old times, and NTFS tunnelling reuses creation times. The age test should use the newest of LastWriteTime and
  ChangeTime, plus a per-folder activity test. On this PC, 3.1 GiB of a running application's working folder in `%TEMP%`
  passes today's 24-hour filter.
- Reserved storage holds a 5,122 MiB guarantee (reserve 1) and a 1,536 MiB guarantee (reserve 2). Reserve 2 holds temp
  files, caches and logs, and uses 4,982 MiB here. Deleting files in a reserve can refill the reserve before it adds
  visible free space, so Fettle's "bytes freed" can overstate the gain.
- Fettle counts logical length. The Delivery Optimization cache here is 5.61 GiB by length but 1.56 GiB on disk
  (sparse files). Fettle's DO handler reports the right figure because it asks the DO cmdlet.
- Point-in-time restore (PITR) keeps VSS restore points that include user files. It is off here (Enterprise edition,
  volume under 200 GB). Fettle's ShadowCopies handler deletes those points too.
- The MSI API lists 14 products, 14 cached packages and 0 orphans in `%WINDIR%\Installer`. In Windows PowerShell 5.1,
  direct property access on the MSI COM objects returns null; only `InvokeMember` works. An orphan helper that misses
  this would call every package an orphan.
- Some "temp" files are registered installer sources: the WSL, Node.js and GitHub CLI MSI products list folders in
  `%TEMP%` as their source, and the per-user Python products list `%LOCALAPPDATA%\Package Cache`.
- The largest removable bytes here are not in classic junk folders: `%TEMP%` (4.37 GiB, mostly one running app's working
  folder), the DO cache, and side-by-side Edge-engine copies (Edge 2.27 GiB, the Copilot app 2.87 GiB). The engine copies
  must not be deleted by hand.
- Recall snapshots and PITR restore points are user data or safety nets, not cache. hiberfil.sys (1.60 GiB),
  pagefile.sys (4.73 GiB) and swapfile.sys (256 MiB) are not junk.
- Recommendations (section 18): 8 engine changes (age and activity test, on-disk size, reserve-aware accounting, a
  precisely defined servicing gate, handler preflight, an MSI API helper, run-time path redirects, an installer-source
  guard), 20 new catalog items (4 of them report-only or a link) and changes to 17 existing items. Every new item is off
  by default.

## 1. Method and evidence tags

Tags:

- `[VERIFIED: Sn]` means a primary source states it: Microsoft documentation or a Microsoft blog. `Sn` is a number in
  the Sources section, which gives the URL.
- `[COMMUNITY: Sn]` means only a community, vendor or press source states it. These are not primary sources.
- `[MEASURED: test PC, build 26300, Mn]` means it was observed on the test PC. `Mn` is a probe described below.
- `[INFERENCE: ...]` is a conclusion drawn from evidence, with the reason.
- `[ASSUMPTION: ...]` is not checked.

Units and dates: sizes are binary (1 MiB = 1,048,576 bytes; 1 GiB = 1,073,741,824 bytes) unless marked "decimal".
Figures quoted from a source keep the source's unit (for example "25 GB" for Recall). All sizes were measured on
2026-12-14 unless a row says otherwise. They drift: within the day the DO cache fell from 2.20 to 1.56 GiB on disk,
and between two probes `Win32_PageFileUsage` went from about 3,400 to 4,842 MiB.

Probes (all read-only):

| Id | What was run |
|---|---|
| M1 | Folder walk with `DirectoryInfo.EnumerateFileSystemInfos` or `Get-ChildItem -Force`, reparse points skipped. Size is the sum of file lengths unless the row says "on disk". |
| M2 | `reg query` of `...\Explorer\VolumeCaches` and its `WOW6432Node` twin. Handler CLSIDs resolved through `HKCR\CLSID` (class name and DLL). Display strings resolved with `SHLoadIndirectString`. |
| M3 | `Get-ScheduledTask` and `Get-ScheduledTaskInfo` for cleanup-related tasks. |
| M4 | `reg query` of CrashControl, StoragePolicy, `Session Manager\PendingFileRenameOperations`, `Installer\InProgress`, the Uninstall keys; `Get-Service`; `Get-MpPreference`; `fsutil behavior query DisableLastAccess`. |
| M5 | `Get-Acl` on temp folders, `%SYSTEMDRIVE%\` and `%SYSTEMDRIVE%\Config.Msi`. |
| M6 | `Get-DeliveryOptimizationPerfSnap`, `Get-DeliveryOptimizationStatus`, and `GetCompressedFileSizeW` per file for on-disk size. |
| M7 | Windows PowerShell 5.1, `WindowsInstaller.Installer` COM: `ProductsEx('', 's-1-1-0', 7)`, `InstallProperty('LocalPackage')`, `PatchesEx(code, 's-1-1-0', 7, 15)`, `PatchProperty('LocalPackage')`, compared with the `*.msi` and `*.msp` files in `%WINDIR%\Installer`. |
| M8 | `pnputil /enum-drivers`. |
| M9 | `Get-AppxPackage -AllUsers`, `winget --info`. |
| M10 | Strings in `cleanmgr.exe` (10.0.26100.8115); `dism /Online /Get-ReservedStorageState`; `Win32_PageFileUsage`; `Win32_ComputerSystem`; a listing of the files in the root of `%SYSTEMDRIVE%`; `compact /CompactOS:query`. |
| M11 | `fsutil storagereserve query %SYSTEMDRIVE%` and `fsutil storagereserve findbyid %SYSTEMDRIVE% <id>`, the second grouped by folder. |
| M12 | `GetFileInformationByHandleEx` with `FileBasicInfo` (creation, last access, last write and change times) and `FileStandardInfo` (allocation size), on a handle opened for read-attributes only. |
| M13 | `vssadmin list shadows`, `vssadmin list shadowstorage`, the `SystemRestore` registry keys, `%WINDIR%\Logs\PITR\PITR.log`, and the `\Microsoft\Windows\Setup\PITRTask` task. |
| M14 | MSI `SourceList` values (`LastUsedSource`, `Net`) under `HKLM\SOFTWARE\Classes\Installer\Products\*` and `HKCU\Software\Microsoft\Installer\Products\*`. |
| M15 | Windows PowerShell 5.1 probe of the MSI COM objects: direct property access compared with `[System.__ComObject].InvokeMember`. |
| M16 | Component Based Servicing keys (`RebootPending`, `PackagesPending`, `RebootInProgress`, `SessionsPending`, value `PendingXmlIdentifier`); `Win32_Process` parent of `DismHost.exe`; process start times of TrustedInstaller and DismHost. |

Words used in the tables:

- Cache: rebuilt by its owner. Deleting it costs time, not data.
- Temp: no owner needs it once the process that wrote it has ended.
- Log or dump: no function at run time, but it is evidence. Deleting it is a forensic loss.
- Rollback data: the only way back from an update or install. Deleting it is a one-way door.
- Installer source: needed later to repair, patch or uninstall.
- User data: never delete as junk.

## 2. Disk Cleanup handlers on build 26300

Handlers are COM objects under `VolumeCaches`. Microsoft documents one generic handler, the DataDrivenCleaner
(`{C0E13E61-0CC6-11d1-BBB6-0060978B2AE6}`). It deletes items that match `Folder` and `FileList`. Its `Flags` bits are
`0x1` DOSUBDIRS ("search and remove recursively"), `0x2` REMOVEAFTERCLEAN, `0x4` REMOVEREADONLY, `0x8` REMOVESYSTEM,
`0x10` REMOVEHIDDEN, `0x20` DONTSHOWIFZERO, `0x40` REMOVEDIRS ("match the FileList value against directories and remove
matches and all of their subdirectories"), `0x80` RUNIFOUTOFDISKSPACE, `0x100` REMOVEPARENTDIR. `LastAccess` is "the
number of days that must have elapsed since a file was last accessed or a directory was created". `StateFlagsNNNN` = 2
selects the handler for `cleanmgr /sagerun:NNNN`. `CleanupString` is a command run when the cleanup completes.
[VERIFIED: S1] S1 does not document `PreCleanupString`, `Autorun`, `ReserveIDHint`, `SetupDirectories` or the `0x200`
flag bit. Those are seen only in the registry. [MEASURED: test PC, build 26300, M2]

S1 also says that when cleanmgr runs on a schedule (`EVCF_SETTINGSMODE`), a handler should "clean unneeded files
regardless of what drive they are on". S2 says `/sagerun` enumerates all drives and runs the profile on each.
[VERIFIED: S1, S2] So the `?:\` handlers that Fettle drives (Active Setup Temp Folders, Content Indexer Cleaner, Old
ChkDsk Files) act on every drive, removable drives included.

32 handlers are present. 22 of them also exist under `WOW6432Node`. No `StateFlags*` values are left behind, so no
earlier Fettle run left its `StateFlags7171` in place. [MEASURED: test PC, build 26300, M2]

"Driven" means Fettle sets `StateFlags7171` on the handler and runs `cleanmgr /sagerun:7171`. Flags are shown in hex.
"Reserve" is `ReserveIDHint` (see section 5.1).

| Handler key | Implementation (class, DLL) | Folder / FileList, or SetupDirectories | Flags | LastAccess | Autorun | Reserve | Display name or description | Fettle |
|---|---|---|---|---|---|---|---|---|
| Active Setup Temp Folders | Data Driven Cleaner, DATACLEN.DLL | `%WINDIR%\msdownld.tmp` and `?:\msdownld.tmp` / `*.tmp` | 0x7C | 2 | 1 | | "Temporary Setup Files" | driven: `sys.cleanmgr.activesetup` (every drive) |
| BranchCache | BranchCache, PeerDistCleaner.dll | (COM) | | | | | BranchCache | driven: `sys.cleanmgr.branchcache` |
| Content Indexer Cleaner | Content Indexer Cleaner `{A9B48EAC-3ED8-11d2-8216-00C04FB687DA}`, DATACLEN.DLL (its own class, not DataDrivenCleaner) | `?:\Catalog.wci` / `*.*` | 0x141 | | 1 | | Old Indexing Service catalogs | driven: `sys.cleanmgr.contentindexer` (every drive) |
| D3D Shader Cache | D3DSCache.dll | (COM) | | | 1 | 2 | DirectX Shader Cache | equivalent own item: `sys.d3dscache` |
| Delivery Optimization Files | domgmt.dll | (COM) | 0x80 (RUNIFOUTOFDISKSPACE) | | 3 | 2 | "Delivery Optimization Files" | equivalent own item: `sys.deliveryopt` (cmdlet) |
| Device Driver Packages | pnpclean.dll | (COM) | | | 1 | | "This task will remove older versions of drivers that are no longer needed. The most current version of each driver package will be kept." | driven: `sto.cleanmgr.drivers` |
| Diagnostic Data Viewer database files | Data Driven Cleaner | `%ProgramData%\Microsoft\Diagnosis\EventTranscript\` / `*.*` | 0x23D | | 0 | | PreCleanupString `rundll32.exe utcutil.dll,DiskCleanupStart`; CleanupString `rundll32.exe utcutil.dll,DiskCleanupEnd` | driven: `sys.cleanmgr.ddv` |
| Downloaded Program Files | occache.dll | (COM) | | | 1 | | ActiveX controls | driven: `sys.cleanmgr.dpf` |
| DownloadsFolder | Data Driven Cleaner | `%USERPROFILE%\Downloads` / `*.*` | 0x41 | | | | "Downloads". Its own text warns that these are files in the personal Downloads folder and that it does not respect the Storage Sense configuration. | never: user data |
| Feedback Hub Archive log files | Data Driven Cleaner | `%ProgramData%\Microsoft\Diagnosis\FeedbackArchive\` | 0x23D | | | | Feedback Hub archives | driven: `sys.cleanmgr.feedbackhub` |
| Internet Cache Files | Temporary Internet Files Cleaner, ieframe.dll | (COM) | | | 1 | | Temporary Internet Files | equivalent own items: `sys.inetcache`, `sys.inetcache.legacy` |
| Language Pack | LanguagePackDiskCleanup.dll | (COM) | | | 1 | | Unused language resources | driven: `sto.cleanmgr.language` |
| Offline Pages Files | Offline Pages Cleaner, ieframe.dll | (COM) | | | | | Legacy IE offline pages | GAP (legacy, empty) |
| Old ChkDsk Files | Data Driven Cleaner | `?:\FOUND.000`..`FOUND.009` / `*.CHK` | 0x120 | | 1 | | chkdsk fragments | driven: `sys.cleanmgr.chkdsk` (every drive) |
| Previous Installations | Temporary Setup Files Cleanup, setupcln.dll | (no SetupDirectories; `SetupPrevInst` = 1) | | | | | "Previous Windows installation(s)" | driven: `sto.cleanmgr.windowsold` (high) |
| Recycle Bin | Recycle Bin Cleaner, shell32.dll | (COM) | | | | | Recycle Bin | equivalent own items: `sys.recyclebin.user`, `sys.recyclebin.all` |
| RetailDemo Offline Content | Data Driven Cleaner | `%ProgramData%\Microsoft\Windows\RetailDemo` | 0x13F | | 1 | | Retail demo content | driven: `sys.cleanmgr.retaildemo` |
| Setup Log Files | Data Driven Cleaner | `%WINDIR%` / `setup*.log`, `setup*.old`, `setuplog.txt`, `winnt32.log` | 0x20 | 30 | 1 | | Old setup logs | driven: `sys.cleanmgr.setuplogs` |
| System error memory dump files | Data Driven Cleaner | `%WINDIR%` / `*.dmp` | 0x23C | | 3 | 1 | Memory dumps | partly: `log.dumps.system` deletes only `MEMORY.DMP`, the handler every `%WINDIR%\*.dmp` |
| System error minidump files | Data Driven Cleaner | `%WINDIR%\Minidump` / `*.dmp` | 0x27D | | 3 | 2 | Minidumps | equivalent own item: `log.dumps.system` |
| Temporary Files | Temporary Files Cleaner `{0B2C35D2-C8BC-4470-BFC0-D6BB1235E5CE}`, DATACLEN.DLL (undocumented class) | eight trees, see below / `*.*` | 0x41 (DOSUBDIRS, REMOVEDIRS) | 7 | 1 | 2 | Temporary files | partly: `sys.temp.user`, `sys.temp.windows` and some `log.*` items; GAP for SystemTemp, System32\LogFiles, LiveKernelDumps, WDF, HiveUpload |
| Temporary Setup Files | Temporary Setup Files Cleanup, setupcln.dll | `$Windows.~BT` | | | | 1 | "Installation files used by Windows setup" | driven: `sto.cleanmgr.setuptemp` |
| Temporary Sync Files | wmp.dll | (COM) | | | 1 | | Media sync temp | driven: `sys.cleanmgr.syncfiles` |
| Thumbnail Cache | Shared Bitmap Object, thumbcache.dll | (COM) | | | 3 | 2 | Thumbnails | equivalent own item: `sys.thumbcache` |
| Update Cleanup | Superseded Updates Cleanup, scavengeui.dll | (COM) | | | 3 | | "Windows Update Cleanup" (Priority 50) | driven: `wu.cleanmgr.update` |
| Upgrade Discarded Files | Temporary Setup Files Cleanup, setupcln.dll | `$WINDOWS.~Q;$INPLACE.~TR;$Windows.~LS` | | | 1 | | "Files discarded by Windows upgrade": files not moved to the new Windows; delete only "if you are sure that no user's personal files are missing" | driven: `sto.cleanmgr.upgradediscarded` (rated low: too low, see 18.3) |
| User file versions | File History staging area cleanup handler, fhcleanup.dll | (COM) | | | 1 | | File History versions | driven: `sto.cleanmgr.fileversions` |
| Windows Defender | Data Driven Cleaner | `%PROGRAMDATA%\Microsoft\Windows Defender\LocalCopy` and `...\Support` / `*.*` | 0x3D | | 1 | 2 | "Microsoft Defender Antivirus", "Non critical files" | driven: `sys.cleanmgr.defender` |
| Windows Error Reporting Files | Data Driven Cleaner | `%ALLUSERSPROFILE%\Microsoft\Windows\WER\` / `*.*` | 0x7D | | 3 | 2 | "Windows error reports and feedback diagnostics"; PreCleanupString `wermgr.exe -purgestores` | partly: `log.wer` deletes the same folders but does not run `wermgr.exe -purgestores` |
| Windows ESD installation files | Temporary Setup Files Cleanup, setupcln.dll | `ESD\Windows;$Windows.~WS;ESD\Download` | | | 1 | 1 | "You will need these files to Reset or Refresh your PC." | driven: `sto.cleanmgr.esd` (moderate) |
| Windows Reset Log Files | Temporary Setup Files Cleanup, setupcln.dll | (`ResetLogs` = 1) | | | | | "System recovery log files" | driven: `sto.cleanmgr.resetlogs` |
| Windows Upgrade Log Files | Temporary Setup Files Cleanup, setupcln.dll | `Windows\Panther` (`ValidIfUpgrade` = 1) | | | 3 | | Upgrade logs; "Deleting these files can make it difficult to troubleshoot installation issues." | driven: `sto.cleanmgr.upgradelogs` |

[MEASURED: test PC, build 26300, M2]. Paths stored as literal drive paths in the registry are shown here with
environment variables. "Equivalent" for a COM handler is an [INFERENCE: same folder or same API]; Microsoft does not
document what those handlers delete.

Notes:

- The "Temporary Files" handler stores its `Folder` as `REG_EXPAND_SZ`:
  `%TEMP%|%WINDIR%\Temp|%WINDIR%\Logs|%WINDIR%\System32\LogFiles|%WINDIR%\SystemTemp|%LOCALAPPDATA%\Microsoft\Windows\TaskManager\LiveKernelDumps|%PROGRAMDATA%\Microsoft\WDF|%PROGRAMDATA%\Microsoft\Windows\HiveUpload`,
  with `FileList` `*.*`, `Flags` 0x41, `LastAccess` 7, `Autorun` 1, `ReserveIDHint` 2. [MEASURED: test PC, build 26300,
  M2]
- Its class is "Temporary Files Cleaner", not the documented DataDrivenCleaner. Reading its values with S1's semantics
  is an [INFERENCE], not a fact. If S1's semantics apply, REMOVEDIRS with `FileList` `*.*` matches every directory, and
  `LastAccess` 7 counts from a directory's creation. Whole folders created more than 7 days ago could then go with
  their contents, not just empty folders. That would be surprising for folders such as `%WINDIR%\Logs\CBS`, which is
  itself a reason to test the handler in a VM before Fettle drives it. Microsoft's cleanmgr page describes the same
  category differently: temporary files "that haven't been modified within the last week". [VERIFIED: S2] Which time
  the handler really uses is not settled.
- Without REMOVEREADONLY, REMOVESYSTEM and REMOVEHIDDEN, read-only, system and hidden files should stay, if S1's rules
  apply. [INFERENCE: from S1]
- The handler sweeps `%WINDIR%\Logs` (including `MeasuredBoot`, `PITR` and `SystemRestore`) and
  `%WINDIR%\System32\LogFiles` (including `Firewall` and `SAM`). REFERENCE.md section 6 refuses those sweeps by Fettle's
  own code. Driving Windows' handler is a different act, because Windows decides the folders and rules, but it still
  deletes what section 6 protects. The maintainers must decide explicitly whether section 6 applies to driving it.
  [INFERENCE: from the handler values and REFERENCE.md section 6]
- Last-access updates are on: `DisableLastAccess = 2` (system managed, enabled). On a PC with last-access updates off,
  a last-access rule falls back to times that are not updated. [MEASURED: test PC, build 26300, M4] [ASSUMPTION: the
  handler's behaviour with last-access updates off was not tested]
- `Autorun` is 0, 1 or 3 and is not documented by Microsoft. Community sources say that the SilentCleanup task runs
  handlers with `Autorun` = 1, which is why Windows 10 1709 and later clear the thumbnail cache, and that `Autorun` = 0
  stops it. [COMMUNITY: S47, S63] (S47 returned HTTP 403 during review; S63 and other community sites agree.) If that is
  right, the ESD handler (`Autorun` = 1) may let Windows itself remove the files that Reset needs. [INFERENCE]
- Flag bit `0x200` (in 0x23C, 0x23D and 0x27D) is not in S1. Its meaning is unknown.

## 3. Temporary folders

| Path | Created by, purpose | Safe to delete when | Rebuild cost | Size here | Windows cleans it | Fettle |
|---|---|---|---|---|---|---|
| `%TEMP%` (`%LOCALAPPDATA%\Temp`) | Every program that runs as the user. `GetTempPath` returns it. [VERIFIED: S4] | The file is not open, nothing in its top-level folder changed recently, no running process has its image there, and it is not a registered installer source (see below). Keep `Low` (the low-integrity temp folder). | None for real temp files. Some installers unpack a payload here and use it in a later step or after a reboot. Long-running apps keep working folders here. | 4.37 GiB in 306 top-level entries. 3.56 GiB is one running application's working folder: 3.11 GiB of it has a LastWriteTime older than 24 h, although the folder changed minutes ago. 427.7 MiB is `%TEMP%\WinGet`. A 350.8 MiB `wsl.*.msi`. Many `remoteIpMoProxy_*` folders (PowerShell implicit-remoting proxy modules). Oldest LastWriteTime: 2024. [MEASURED: test PC, build 26300, M1, M12] | Temporary Files handler [MEASURED: M2]. Storage Sense "temporary files that my apps aren't using" [VERIFIED: S6] | `sys.temp.user` (default on, `-AgeHours` 24, by LastWriteTime); `sys.temp.allusers` |
| `%WINDIR%\Temp` | Elevated processes and services that use `GetTempPath`: MSI custom actions, AppX deployment, Defender signature updates, the Edge installer. The machine `TEMP` and `TMP` are `%SystemRoot%\TEMP`. [MEASURED: M4] | As above. Needs elevation. `BUILTIN\Users` can create files and folders here (`(A;CI;0x100026;;;BU)`). [MEASURED: M5] | None | 47.5 MiB, 28 files. About 40 MiB are copies of AppX deployment event logs (`*.evtx`) with `AppxErrorReport_*.txt`. Also `MpSigStub.log`, `msedge_installer.log`, `ASPNETSetup_*.log`. [MEASURED: M1] | Temporary Files handler [MEASURED: M2] | `sys.temp.windows` (default on) |
| `%WINDIR%\SystemTemp` | Callers of `GetTempPath2` that run as SYSTEM: native code that calls it, .NET 8 and later, and .NET Framework after the July 2024 updates. Windows 11 (22000+); Windows 10 1607+ since the 2025 updates. The `SYSTEMTEMP` machine variable can move it. SYSTEM callers of `GetTempPath` still get `%WINDIR%\Temp`. [VERIFIED: S4, S5] Servicing also uses it (see below). | Only through a gated item (18.2). Never a GUID folder that holds servicing binaries. | None for real temp files | 18.0 MiB, 116 files: about 100 `TS_*.tmp`, `MpCmdRun.log`, `msedge_installer.log`, `lpksetup-*.log`, `*.evtx`, folders `WinSAT`, `WinDiagEtl`, `MsEdgeCrashpad` and three GUID folders. Two GUID folders hold `ssshim.dll` ("Windows Componentization Platform Servicing API", 10.0.26100.4202). [MEASURED: M1] ACL: `O:SYG:SYD:PAI(A;OICI;FA;;;SY)(A;OICI;FA;;;BA)`; every subfolder is admin-only today, `WinSAT` has a protected DACL. `SYSTEMTEMP` is not set. [MEASURED: M4, M5] | Temporary Files handler lists it [MEASURED: M2] | GAP |
| `%WINDIR%\ServiceProfiles\LocalService\AppData\Local\Temp`, `...\NetworkService\...\Temp` | Services that run as LOCAL SERVICE or NETWORK SERVICE | As above | None | 0 B and 15 KiB [MEASURED: M1] | No handler lists them [MEASURED: M2] | GAP (tiny) |
| `%WINDIR%\System32\config\systemprofile\AppData\Local\Temp` | SYSTEM processes on the old API | As above | None | Absent [MEASURED: M1] | None | GAP (absent here) |
| `%LOCALAPPDATA%\Packages\<package>\TempState`, `\AC\Temp`, `\AC\INetCache` | Packaged apps (ApplicationData temporary folder) | App not running | None | 2.4 MiB in 72 `TempState` folders; `AC\Temp` 114 KiB; `AC\INetCache` 1.5 MiB [MEASURED: M1] | Task `\Microsoft\Windows\ApplicationData\CleanupTemporaryState`, weekly, "Cleans up each package's unused temporary files" [MEASURED: M3] | `sys.temp.appx` |
| `%LOCALAPPDATA%\Packages\<package>\LocalCache` | Packaged apps' local cache folder (`ApplicationData.LocalCacheFolder`), not removed by the TempState cleanup. Some apps keep large caches here on other PCs. | Per app, with the app closed. Not every app treats it as disposable. [ASSUMPTION] | App-specific | 0.05 MiB in all packages [MEASURED: M1] | None known | GAP (per-app research in topic 03) |
| `%USERPROFILE%\AppData\LocalLow\Microsoft\CryptnetUrlCache` and the same under the systemprofile, LocalService and NetworkService profiles | CRL and OCSP URL cache (CryptoAPI) | Any time; Windows fetches again on demand | Revocation lookups repeat | 0.3 MiB (user), under 0.1 MiB each for the three service profiles [MEASURED: M1] | None | `sys.cryptnet` (certutil for the user, files for the three service profiles) |
| `%WINDIR%\msdownld.tmp`, `%SYSTEMDRIVE%\msdownld.tmp` | Active Setup download staging | Always | None | Absent [MEASURED: M1] | Active Setup Temp Folders handler | `sys.cleanmgr.activesetup` |
| `%SYSTEMDRIVE%\Config.Msi` | Windows Installer rollback data. Microsoft says rollback files are "kept in a hidden system directory" and deleted once the install succeeds. [VERIFIED: S22] That this directory is `Config.Msi`, holding `*.rbs` scripts and `*.rbf` file backups, is community knowledge. [INFERENCE: name and extensions as seen here and widely described; S22 does not name them] | No install in progress: `_MSIExecute` mutex not held [VERIFIED: S59], no `Installer\InProgress` key, no pending reboot, files older than 7 days by the new age test. | None after the install ended. During an install it is the only way back. | 8.1 MiB: one `.rbs` from the day Windows was installed. Its CreationTime (20:01) is later than its LastWriteTime (12:01) on the same day. msiserver stopped; `InProgress` absent. Protected admin-only DACL `O:BAG:SYD:P(A;OICI;FA;;;SY)(A;OICI;FA;;;BA)`. [MEASURED: M1, M4, M5, M12] | Only for installs that finish normally [VERIFIED: S22] | GAP |
| `%PROGRAMFILES(X86)%\Microsoft\Temp` | Edge and EdgeUpdate setup | Edge updater not running | None | 11 MiB [MEASURED: M1] | None seen | GAP |
| `%WINDIR%\Microsoft.NET\Framework\v2.0.50727\Temporary ASP.NET Files`, `...\v4.0.30319\...`, and the same under `Framework64` | ASP.NET dynamic compilation output for IIS sites | Sites stopped (no `w3wp.exe`). Delete the subfolders, keep the folder. [VERIFIED: S48] [COMMUNITY: S49] | Each site recompiles on its first request | Absent in all four places (no IIS) [MEASURED: M1] | None | GAP |

Timestamps. An age filter must know which time means "recently used". On this PC none of the obvious ones is reliable
on its own [MEASURED: test PC, build 26300, M12]:

- Copied and unpacked files keep old times. `%WINDIR%\SystemTemp\IMG74BD.tmp` and `IMGCD5.tmp` have CreationTime and
  LastWriteTime 2024-04-01, but ChangeTime 2026-12-12 00:59 and 2026-12-11 12:55, on an install from 2026-12-11.
- CreationTime is not a birth time. The live `CBS.log` and all five `CbsPersist_*.log` rotations share the CreationTime
  2026-12-11 19:55. [INFERENCE: NTFS tunnelling. CBS renames the log and creates a new one with the same name, and NTFS
  gives the new file the old creation time.]
- Clock changes during setup leave CreationTime later than LastWriteTime (the `Config.Msi` `.rbs` above).
- A folder's own LastWriteTime changes only when its direct entries change. A working folder can look old while files
  deep inside it change every minute.

The newest of LastWriteTime and ChangeTime matches the real activity in every case seen here. ChangeTime is set when a
file is created, written, renamed or has its attributes changed. [INFERENCE: from the measurements above]

Registered installer sources in temp folders. Windows Installer keeps a source list for each product. On this PC the
WSL product's `LastUsedSource` is `%LOCALAPPDATA%\Temp\` (the `wsl.*.msi` above), and the Node.js and GitHub CLI
products point to `%LOCALAPPDATA%\Temp\WinGet\<id>.<version>\`. The ten per-user Python products point into
`%LOCALAPPDATA%\Package Cache\`. [MEASURED: test PC, build 26300, M14] Deleting a source does not break the product.
A later repair, patch or change that needs a file missing from the cached package may then ask for the source.
[INFERENCE: from how source lists are used; not tested here]

`PendingFileRenameOperations` holds 3 delete-at-restart entries for paths under
`%PROGRAMFILES(X86)%\Microsoft\Copilot\Temp`, written by the Copilot updater. Windows components use this mechanism
routinely, so its presence alone does not mean an update is pending. [MEASURED: test PC, build 26300, M4]

## 4. Upgrade, reset and rollback remnants

| Path | Created by, purpose | Safe to delete when | Rebuild cost | Size here | Windows cleans it | Fettle |
|---|---|---|---|---|---|---|
| `%SYSTEMDRIVE%\Windows.old` | Feature update or in-place upgrade. The previous Windows, kept for rollback. | After the uninstall window, or when the user accepts losing rollback. The window defaults to 10 days; `DISM /Set-OSUninstallWindow` takes 2 to 60; values outside fall back to 10. [VERIFIED: S11] | One-way door: no rollback. Files left in `Windows.old\Users` are lost. | Absent [MEASURED: M1] | Previous Installations handler. Windows removes it after the window [ASSUMPTION: widely reported; `%WINDIR%\Logs\SetupCleanupTask` exists here] | `sto.cleanmgr.windowsold` (high) |
| `%SYSTEMDRIVE%\$WINDOWS.~BT` | Setup working folder. Holds downlevel logs in `Sources\Panther` and rollback logs in `Sources\Rollback`. [VERIFIED: S12] | No upgrade running or pending. After a failed upgrade, only after the logs are saved. | Re-download on the next attempt | Absent [MEASURED: M1] | Temporary Setup Files handler (`SetupDirectories` = `$Windows.~BT`) [MEASURED: M2] | `sto.cleanmgr.setuptemp` |
| `%SYSTEMDRIVE%\$WINDOWS.~WS`, `%SYSTEMDRIVE%\ESD\Windows`, `%SYSTEMDRIVE%\ESD\Download` | Media Creation Tool, Update Assistant and reset sources | Rarely. The handler's own text says the files are needed to Reset or Refresh the PC. [MEASURED: M2] | Installation media needed to reset | Absent [MEASURED: M1] | Windows ESD installation files handler (`SetupDirectories` = `ESD\Windows;$Windows.~WS;ESD\Download`, `Autorun` = 1) [MEASURED: M2] | `sto.cleanmgr.esd` (moderate) |
| `%SYSTEMDRIVE%\Windows10Upgrade` | Windows 10 Update Assistant | After the upgrade finished | Re-download | Absent [MEASURED: M1] | No handler lists it [MEASURED: M2] | GAP (absent) |
| `%SYSTEMDRIVE%\$GetCurrent` | Update Assistant and dynamic update downloads | No upgrade running | Re-download | Absent | None known | GAP (absent) |
| `%SYSTEMDRIVE%\$SysReset` | Reset this PC logs and state | After a reset that finished | Logs only | Absent | Windows Reset Log Files handler ("System recovery log files") | `sto.cleanmgr.resetlogs` |
| `%SYSTEMDRIVE%\$WinREAgent` | WinRE servicing (Safe OS dynamic update) scratch | No update pending | None | Absent | Community sources say it is removed within about 10 days [COMMUNITY: S53] | GAP (absent) |
| `%SYSTEMDRIVE%\$WINDOWS.~Q`, `%SYSTEMDRIVE%\$INPLACE.~TR`, `%SYSTEMDRIVE%\$Windows.~LS` | Files an upgrade did not migrate and did not identify as system files. The handler says they may include personal files. [MEASURED: M2] | Only after the user checked that no personal files are missing | One-way door: unmigrated files are lost | All three absent [MEASURED: M1] | Upgrade Discarded Files handler (`Autorun` = 1) [MEASURED: M2] | `sto.cleanmgr.upgradediscarded` (low today; should be high, see 18.3) |
| `%WINDIR%\Panther` | Setup logs after an upgrade: `setupact.log`, `setuperr.log`, `UnattendGC` [VERIFIED: S12]. On other PCs it can also hold `unattend.xml` files, which may contain account passwords. [ASSUMPTION: common deployment practice; none present here] | Upgrade finished and nothing to debug | Upgrade diagnostics lost | 3.7 MiB (`setupact.log` 2.5 MiB, `setup.etl` 0.7 MiB). No `unattend.xml` or `autounattend.xml` in `Panther`, `Panther\Unattend`, `System32\Sysprep` or the root. [MEASURED: M1] | Windows Upgrade Log Files handler (`SetupDirectories` = `Windows\Panther`, `ValidIfUpgrade` = 1) [MEASURED: M2] | `log.setup`, `sto.cleanmgr.upgradelogs` |
| `%WINDIR%\Setup\Scripts` | `SetupComplete.cmd` and other scripts that a deployment or image placed for the end of setup | Report only. The files can reveal how the PC was deployed. Never print their contents. | | Two leftover `.cmd` files [MEASURED: M1] | None | GAP (report only) |
| `%WINDIR%\Logs\MoSetup` | Modern setup log | Upgrade finished and nothing to debug | Upgrade diagnostics lost | 33.7 MiB [MEASURED: M1] | Temporary Files handler (under `%WINDIR%\Logs`) | `log.setup` |

## 5. Windows Update, servicing and Delivery Optimization

| Path | Created by, purpose | Safe to delete when | Rebuild cost | Size here | Windows cleans it | Fettle |
|---|---|---|---|---|---|---|
| `%WINDIR%\SoftwareDistribution\Download` | Windows Update download staging | No download or install pending; `wuauserv` and `bits` stopped | Re-download | 33.8 MiB [MEASURED: M1] | WU removes content after install [ASSUMPTION] | `wu.download` (stops wuauserv and bits) |
| `%WINDIR%\SoftwareDistribution\DataStore` (`DataStore.edb`, `Logs\edb*`) | Update history database (ESE) and its transaction logs | Never file by file. Only as part of a full Windows Update reset. | Update history lost; full rescan | 43.3 MiB, of which `Logs` 8.8 MiB [MEASURED: M1] | None | `wu.reset` only; keep |
| `%WINDIR%\SoftwareDistribution\ReportingEvents.log` | WU reporting log | Any time | None | 442 KiB [MEASURED: M1] | None | GAP (not worth an item) |
| `%WINDIR%\SoftwareDistribution\DeliveryOptimization` | DO cache on older builds | | | Absent on 26300 [MEASURED: M1] | | n/a |
| `%WINDIR%\ServiceProfiles\NetworkService\AppData\Local\Microsoft\Windows\DeliveryOptimization\Cache` (default; `DOModifyCacheDrive` can move it) | DO peer cache. Kept up to `DOMaxCacheAge` (default 259,200 s, 3 days) and `DOMaxCacheSize` (default 20 % "of the available drive space", that is, of free space). [VERIFIED: S13] | Any time, through `Delete-DeliveryOptimizationCache`. Not by file, and never by a fixed path. | Peers lose a source; content is downloaded again if needed | 18 files: 5.61 GiB by length, 1.56 GiB on disk (sparse). `CacheSizeBytes` 1,673,536,029 (1.56 GiB), matching the on-disk size. The cmdlet counts 9 items. Edge, Defender platform and Windows Update content. Mode LAN. Earlier the same day: 5.75 GiB by length, 2.20 GiB on disk. [MEASURED: test PC, build 26300, M1, M6] | DO itself, by age and size. Delivery Optimization Files handler, which has the RUNIFOUTOFDISKSPACE flag. [MEASURED: M2] | `sys.deliveryopt` (handler; size from `CacheSizeBytes`, Fettle.ps1 lines 7550-7558) |
| `...\DeliveryOptimization\Logs` | DO ETL logs | Not locked; older than 7 days | None | 16.3 MiB [MEASURED: M1] | Unknown | GAP |
| `%WINDIR%\WinSxS` | Component store | Only through DISM [VERIFIED: S28] | Lost uninstall of superseded updates (`/ResetBase`) | 20.81 GiB by length, inflated by hard links. `Temp\PendingDeletes` 578 MiB, `Backup` 477.6 MiB. [MEASURED: M1] | `\Microsoft\Windows\Servicing\StartComponentCleanup` (maintenance) [MEASURED: M3]; Update Cleanup handler | `wu.componentcleanup`, `wu.resetbase`, `wu.analyze`, `wu.cleanmgr.update`; manual deletion refused |
| `%WINDIR%\servicing\Packages`, `%WINDIR%\UUS`, `%WINDIR%\WaaS`, `%PROGRAMDATA%\USOPrivate\UpdateStore` | Servicing stack and update orchestration state | Never | Servicing breaks | 112.7 MiB, 28.5 MiB, 130 KiB, 1.1 MiB [MEASURED: M1] | | keep |
| `%WINDIR%\System32\catroot2` | Catalog database (CryptSvc) | Only in a Windows Update reset | Rebuilt by CryptSvc | 133 MiB [MEASURED: M1] | | `wu.reset` only |
| `%PROGRAMDATA%\Microsoft\Network\Downloader` | BITS job queue | Never by file | Queued transfers lost | 10 MiB [MEASURED: M1] | | keep |
| Reserved storage | Space held "for use by temporary files, caches, and other files" so that updates can install [VERIFIED: S10, S56] | Only with `DISM /Set-ReservedStorageState` (build 19041+), and only when no update is pending [VERIFIED: S29] | Updates may fail for lack of space; PITR loses its pre-reserved space (section 11) | Enabled. Reserve 1: guarantee 5,122 MiB, used 0. Reserve 2: guarantee 1,536 MiB, used 4,982 MiB. Reserve 3: 0 and 0. [MEASURED: M10, M11] | Windows uses and releases it | `sto.reserved` (moderate) |

### 5.1 Reserved storage and "bytes freed"

Microsoft's design: "When apps and system processes create temporary files, these files will automatically be placed
into reserved storage." These files "won't consume free user space when they are created", and the reserve grows when
optional features or languages are installed. [VERIFIED: S56] `fsutil storagereserve query` shows the reserves as a
space guarantee and the space used. [MEASURED: test PC, build 26300, M11]

On this PC, reserve 2 holds about 9,500 file-system entries [MEASURED: M11, `findbyid %SYSTEMDRIVE% 2`]. They include
`%TEMP%` (most of them, including the running app's working folder and `%TEMP%\WinGet`), Edge and Copilot user data, the
WebExperience package, `D3DSCache` for the user and for systemprofile, the font cache, WER, Defender `Support`,
`System32\winevt\Logs`, `System32\LogFiles\WMI` and `Scm`, `System32\WDI`, `SleepStudy` and `HiveUpload`. Reserve 1 has
no entries. The `ReserveIDHint` values in section 2 tie handlers to these reserves: 2 for Temporary Files, WER, DO,
Thumbnail Cache, D3D Shader Cache, minidumps and Defender; 1 for the memory dump, Temporary Setup Files and ESD handlers.
[MEASURED: M2]

What this means for Fettle [INFERENCE: from S56 and the measured guarantees; not tested by deleting]:

- While a reserve uses less than its guarantee, the unused part is held back from visible free space. Deleting files
  in that reserve then refills the held-back part, and visible free space does not grow.
- Here reserve 2 uses 3,446 MiB more than its guarantee. Deleting reserve-2 files raises visible free space by at most
  about 3,446 MiB. Deleting all of `%TEMP%` (4.37 GiB) would add about 3.4 GiB, not 4.37 GiB.
- Fettle should therefore report two numbers: bytes deleted, and the change in visible free space measured before and
  after the run. It should not promise "bytes freed" from file sizes alone.

## 6. Logs

| Path | Created by, purpose | Safe to delete when | Rebuild cost | Size here | Windows cleans it | Fettle |
|---|---|---|---|---|---|---|
| `%WINDIR%\Logs\CBS\CBS.log` | Component-based servicing, the live log | Never. It is the current log, even when TrustedInstaller has stopped and the file is not locked. | Current servicing evidence lost | 3.1 MiB (it rotated during the day; 14.3 MiB earlier) [MEASURED: M1, M12] | Rotated by CBS | `log.cbs` (deletes it too, with no age filter: see 18.3) |
| `%WINDIR%\Logs\CBS\CbsPersist_*.log`, `*.cab` | Rotated CBS logs, later compressed to `.cab`. When compression of a log over 2 GB fails, large cab files can pile up in `%WINDIR%\Temp`. [COMMUNITY: S45, vendor] | Older than 7 days by the new age test | None | 77.8 MiB in 5 files, no `.cab`. The 5 files date from 2026-12-13 and 2026-12-14; earlier rotations are gone, so CBS appears to keep about 5. [MEASURED: M1, M12] | Temporary Files handler (7 days) | `log.cbs` |
| `%WINDIR%\Logs\DISM\dism.log` | The live DISM log | Never the live file | Current servicing evidence lost | 15.6 MiB; written minutes before the probe [MEASURED: M1, M12] | Temporary Files handler | `log.cbs` (deletes it too: see 18.3) |
| `%WINDIR%\Logs\WindowsUpdate` | WU ETL traces. `Get-WindowsUpdateLog` merges them into a readable log. [VERIFIED: S35] | Older than a few days | WU diagnostics lost | 19.6 MiB, 49 files [MEASURED: M1] | Temporary Files handler | `log.windowsupdate` |
| `%PROGRAMDATA%\USOShared\Logs` | Update Orchestrator ETL traces (`UpdateSessionOrchestration.etl` and others) [VERIFIED: S34] | Not locked; older than 7 days | WU diagnostics lost | 45.5 MiB [MEASURED: M1] | Not in any handler [MEASURED: M2] | GAP |
| `%WINDIR%\Logs\waasmedic`, `\SIH`, `\WinREAgent`, `\NetSetup` | WaaS Medic, Service Initiated Healing, WinRE servicing, network setup | Older than 30 days | Diagnostics lost | 1.7 MiB (80 files), small, 7.8 MiB, 1.9 MiB [MEASURED: M1] | Temporary Files handler | GAP |
| `%WINDIR%\Logs\MeasuredBoot` | TCG boot logs used by health attestation | Keep | | 0 B [MEASURED: M1] | Inside the Temporary Files handler's tree | refused (REFERENCE 6) |
| `%WINDIR%\Logs\SystemRestore`, `\PITR` | Restore and point-in-time-restore logs | Keep | | 0 B; 0.3 MiB (`PITR.log`, `PointInTimeRestore.etl`) [MEASURED: M1] | Same | keep |
| `%WINDIR%\System32\LogFiles` | `WMI` (49.3 MiB; autologger ETL files held open by ETW sessions), `Scm` (4.2 MiB), `setupcln`, `Firewall` (empty), `SAM` (empty), `CloudFiles`, `UnionFS`, `Windows Portable Devices` | Closed files only, and only in `Scm` and `setupcln`. Never stop an ETW session. Never `Firewall` or `SAM`. | Diagnostics lost | 53.7 MiB in 30 files [MEASURED: M1] | Temporary Files handler | GAP |
| `%WINDIR%\System32\winevt\Logs` | Event logs (in reserve 2 here) | Clearing is a forensic loss | | 142.9 MiB [MEASURED: M1, M11] | Logs wrap at their maximum size | `log.eventlogs`, `log.eventlogs.security` |
| `%WINDIR%\INF\setupapi*.log` | Device install logs | Older than a few days | Driver diagnostics lost | 2.6 MiB [MEASURED: M1] | None | `log.setup` |
| `%WINDIR%\*.log` | Assorted | Any time | None | 9 KiB [MEASURED: M1] | Setup Log Files handler (`setup*.log` and similar) | `log.windows.misc` |
| `%PROGRAMDATA%\Microsoft\Diagnosis` | `DownloadedSettings` (8.1 MiB, telemetry configuration, downloaded again), `ETLLogs`, `EventTranscript` (Diagnostic Data Viewer), `FeedbackArchive` | `EventTranscript` and `FeedbackArchive` through their handlers. Keep `DownloadedSettings`. | | 11.1 MiB; the three other folders empty [MEASURED: M1] | DDV and Feedback Hub handlers | `sys.cleanmgr.ddv`, `sys.cleanmgr.feedbackhub` |
| `%PROGRAMDATA%\Microsoft\WDF`, `%PROGRAMDATA%\Microsoft\Windows\HiveUpload` | Driver framework and registry hive upload staging | Through the handler | | 0 B [MEASURED: M1] | Temporary Files handler | GAP (empty) |
| `%WINDIR%\System32\sru` | SRUM database | Keep | | 12.3 MiB [MEASURED: M1] | | refused (REFERENCE 6) |
| `%WINDIR%\System32\SleepStudy`, `...\Power Efficiency Diagnostics` | Power diagnostics | Any time | None | 2.5 MiB, 255 KiB [MEASURED: M1] | | GAP (not worth an item) |
| `%LOCALAPPDATA%\Microsoft\OneDrive\logs`, `...\setup\logs` | OneDrive client logs | OneDrive not running | None | 1.6 MiB, 654 KiB [MEASURED: M1] | OneDrive trims them [ASSUMPTION] | GAP (small) |
| `%SYSTEMDRIVE%\inetpub\logs\LogFiles` | IIS logs | Older than 30 days | Web diagnostics lost | `inetpub` empty [MEASURED: M1] | IIS does not delete its logs by default [ASSUMPTION] | `log.iis` (30 days) |

## 7. Crash dumps and Windows Error Reporting

Several of these paths can be moved. Items should read the redirect at run time, not assume `%WINDIR%`:
CrashControl `DumpFile` and `MinidumpDir`, `CrashControl\LiveKernelReports\LiveKernelReportsPath`, and the WER
`LocalDumps` `DumpFolder`. [VERIFIED: S14, S15] Here `DumpFile` is `%SystemRoot%\MEMORY.DMP` and `MinidumpDir` is
`%SystemRoot%\Minidump`; no `LiveKernelReportsPath` is set. [MEASURED: test PC, build 26300, M4]

| Path | Created by, purpose | Safe to delete when | Rebuild cost | Size here | Windows cleans it | Fettle |
|---|---|---|---|---|---|---|
| `%WINDIR%\MEMORY.DMP` (CrashControl `DumpFile`) | Kernel dump after a bug check. `CrashDumpEnabled` = 7 (automatic memory dump), `Overwrite` = 1. [MEASURED: M4] | After the crash was analysed | Crash evidence lost | Absent [MEASURED: M1] | Windows 7 rule: kept if `AlwaysKeepMemoryDump` = 1, on Server, or on a domain-joined PC; otherwise kept only with 25 GB or more free, and the deletion logs Event 1018 (source BugCheck). [VERIFIED: S17] Not confirmed for Windows 11. | `log.dumps.system` (MEMORY.DMP only; the handler deletes every `%WINDIR%\*.dmp`) |
| `%WINDIR%\Minidump\*.dmp` (CrashControl `MinidumpDir`) | Small kernel dumps. `MinidumpsCount` = 5 here; the Windows 7 default was 50 [VERIFIED: S17]. | As above | As above | Empty [MEASURED: M1, M4] | Count cap | `log.dumps.system` |
| `%WINDIR%\LiveKernelReports` (or `LiveKernelReportsPath`) | Live kernel reports (watchdog, GPU timeouts). Defaults: `FullLiveReportsMax` 1, `ComponentThrottleThreshold` 168 h, `SystemThrottleThreshold` 120 h. [VERIFIED: S14] | As above | As above | Empty [MEASURED: M1] | Throttles | `log.dumps.system` |
| `%LOCALAPPDATA%\Microsoft\Windows\TaskManager\LiveKernelDumps` | Task Manager "Create live kernel memory dump" (from 22621.1992) [VERIFIED: S16] | As above | As above | Absent [MEASURED: M1] | Temporary Files handler [MEASURED: M2] | GAP |
| Task Manager user-mode dumps | Task Manager "Create memory dump file" writes to `%LOCALAPPDATA%\Temp` [VERIFIED: S16] | As above | As above | | Temporary Files handler | `sys.temp.user` |
| `%LOCALAPPDATA%\CrashDumps` (or LocalDumps `DumpFolder`) | WER LocalDumps. Off by default; `DumpCount` default 10. [VERIFIED: S15] | As above | As above | Absent; LocalDumps not configured [MEASURED: M1, M4] | Count cap | `log.dumps.user` |
| Service account CrashDumps: `%WINDIR%\System32\config\systemprofile\AppData\Local\CrashDumps`, `%WINDIR%\ServiceProfiles\<account>\AppData\Local\CrashDumps` [VERIFIED: S15] | LocalDumps for services | As above | As above | Absent [MEASURED: M1] | Count cap | GAP |
| `%PROGRAMDATA%\Microsoft\Windows\WER\ReportArchive`, `\ReportQueue`, `\Temp` | System WER store. `MaxArchiveCount` default 1000, `MaxQueueCount` default 50. [VERIFIED: S14] | Reports sent or not wanted | Reliability history loses detail [INFERENCE: Reliability Monitor reads WER reports] | 190 KiB (archive 91 KiB, queue 99 KiB) [MEASURED: M1] | WER handler, which first runs `wermgr.exe -purgestores` [MEASURED: M2]; `\Windows Error Reporting\QueueReporting` uploads [MEASURED: M3] | `log.wer` (forensic; does not run `-purgestores`) |
| `%LOCALAPPDATA%\Microsoft\Windows\WER\...` | Per-user WER store | As above | As above | Absent [MEASURED: M1] | `wermgr -purgestores` [ASSUMPTION: purges per-user stores too] | `log.wer` |

## 8. Shell, font and graphics caches, and Prefetch

| Path | Created by, purpose | Safe to delete when | Rebuild cost | Size here | Windows cleans it | Fettle |
|---|---|---|---|---|---|---|
| `%LOCALAPPDATA%\Microsoft\Windows\Explorer\thumbcache_*.db` | Explorer thumbnails. Also shows images of deleted files (privacy). | Explorer holds them open: delete what is free, the rest goes to `ThumbCacheToDelete` | Thumbnails regenerate (CPU, seconds to minutes) | 4.0 MiB [MEASURED: M1] | Thumbnail Cache handler. SilentCleanup clears it since Windows 10 1709 [COMMUNITY: S47, S63] | `sys.thumbcache` |
| `%LOCALAPPDATA%\Microsoft\Windows\Explorer\iconcache_*.db`, `%LOCALAPPDATA%\IconCache.db` | Explorer icon cache | Best with Explorer restarted | Icons redraw | 5.0 MiB and 12 KiB [MEASURED: M1] | None | `rep.iconcache` |
| `%WINDIR%\ServiceProfiles\LocalService\AppData\Local\FontCache\*.dat`, `...\FontCache3.0.0.0.dat`, `%WINDIR%\System32\FNTCACHE.DAT` | Windows Font Cache Service. One file per account, named by SID. Files with a `~` prefix are in use. | Services `FontCache` and `FontCache3.0.0.0` stopped; reboot after [COMMUNITY: S50] | Slower first text rendering | 40.7 MiB and 290 KiB. Includes an 8 MiB file for an account that has not signed in since setup. In reserve 2. [MEASURED: M1, M11] | None | `rep.fontcache` (stops both services) |
| `%LOCALAPPDATA%\D3DSCache` | DirectX shader cache. A systemprofile copy exists too. | GPU apps closed | Shaders recompile (stutter in games) | 695 KiB [MEASURED: M1] | D3D Shader Cache handler | `sys.d3dscache` |
| NVIDIA, AMD and Intel shader caches | GPU drivers | GPU apps closed | As above | Not present on this PC | None | `sys.gpu.nvidia`, `sys.gpu.amd`, `sys.gpu.intel` |
| `%LOCALAPPDATA%\Microsoft\Windows\INetCache` | WinINet cache | Any time | Re-download | 18 KiB [MEASURED: M1] | Internet Cache Files handler | `sys.inetcache`, `sys.inetcache.legacy` (old `Temporary Internet Files` path) |
| `%LOCALAPPDATA%\Microsoft\Windows\WebCache` | WinINet ESE database, held open by system processes | Keep | | 24.5 MiB [MEASURED: M1] | | keep |
| `%WINDIR%\Prefetch\*.pf` | SysMain launch traces. Privacy only: deleting them slows the next launches and is never a speed fix. [VERIFIED: S32] | Privacy reason only | Slower launches until traces rebuild | 28.3 MiB in all; `*.pf` 8.3 MiB in 470 files. The rest is SysMain's own databases and `Layout.ini`. [MEASURED: M1] | SysMain manages it | `log.prefetch` (`*.pf` only) |
| `%LOCALAPPDATA%\Microsoft\Windows\ActionCenterCache`, `...\Notifications` | Notification images; the notification database | Images any time; keep the database | | 592 KiB, 1.0 MiB [MEASURED: M1] | | GAP (tiny) |

## 9. Windows Installer, Package Cache, drivers and apps

| Path | Created by, purpose | Safe to delete when | Rebuild cost | Size here | Windows cleans it | Fettle |
|---|---|---|---|---|---|---|
| `%WINDIR%\Installer\*.msi`, `*.msp` | Cached packages and patches. Windows Installer needs them to repair, patch and uninstall. It "is not a temporary folder". [VERIFIED: S19] | Only orphans: files that no product (`INSTALLPROPERTY_LOCALPACKAGE`) and no patch in any state (`MsiEnumPatchesEx`, `MSIPATCHSTATE_ALL`) references, in all user contexts. [VERIFIED: S20, S21] | A missing package breaks repair, patch and uninstall, and may need a rebuild of the product's registration | 433.3 MiB: 14 `.msi`, 0 `.msp`. The API lists 14 products (4 per-machine, context 4; 10 per-user unmanaged, context 2, all Python) whose 14 `LocalPackage` values match the 14 files: 0 orphans, 0 patches. [MEASURED: test PC, build 26300, M7, M15] | None | Manual deletion refused (REFERENCE 6). GAP for an API-based report. |
| `%WINDIR%\Installer\{ProductCode}\` | Product icons and transforms | Never | Shortcuts and Apps & features lose icons | Part of the above | | keep |
| `%WINDIR%\Installer\$PatchCache$\Managed\<squished ProductCode>\` (per-machine) and `...\$PatchCache$\UnManaged\<UserSID>\<squished ProductCode>\` (per-user) | Baseline copies of files that patches replaced. Microsoft recommends keeping them when space allows. [VERIFIED: S18] The `MaxPatchCacheSize` policy (`HKLM\Software\Policies\Microsoft\Windows\Installer`, REG_DWORD, percent of disk; default 10; 0 stops new caching but "does not affect files that have already been saved") limits growth. [VERIFIED: S57] | Per product, accepting that later repair, patch or uninstall may ask for the original media [VERIFIED: S18] | Source media needed | Absent [MEASURED: M1] | None | GAP (opt-in, high) |
| `%PROGRAMDATA%\Package Cache` | WiX Burn bundles cache their packages for repair and uninstall [VERIFIED: S23]. Some bundles check only this location, so it must not be moved or emptied; policy `HKLM\Software\Policies\Wix\Burn` can redirect it [VERIFIED: S24] | Never by Fettle. Uninstall the bundle instead. | Uninstall or repair fails, or needs a download that may no longer exist | Absent; no Burn policy set [MEASURED: M1, M4] | None | refused (REFERENCE 6). Keep. |
| `%LOCALAPPDATA%\Package Cache` | Per-user Burn bundles [VERIFIED: S23]. Here it is also the registered MSI source of the ten per-user Python products. [MEASURED: M14] | Never by Fettle | As above | 29.3 MiB in 12 files (the per-user Python bundle) [MEASURED: M1] | None | keep |
| `%WINDIR%\System32\DriverStore\FileRepository` | Driver packages, including older versions of the same driver | Older versions not bound to a device. The Device Driver Packages handler removes older versions and keeps the most current one. [MEASURED: M2] `pnputil /delete-driver` without `/force` refuses drivers in use. [VERIFIED: S30] | Driver rollback lost | 486.7 MiB; 14 third-party packages; no two packages with the same original name [MEASURED: M8] | Handler | `sto.cleanmgr.drivers`, `sto.drivers.old` (high) |
| `%PROGRAMFILES%\WindowsApps` | MSIX apps and frameworks; `Deleted` holds removals pending | Never by file. Remove apps through AppX. | | 7.56 GiB, 377 folders. `Deleted` 11.5 MiB. Three versions of the UI.Xaml 2.8 framework, two of VCLibs, two of WindowsAppRuntime 1.4. [MEASURED: M1] | AppX deployment service | appx items only |
| `%WINDIR%\SystemApps` | Inbox apps | Never | | 1.58 GiB [MEASURED: M1] | | keep |
| Unused language packs | Preinstalled language packs no user uses | Through Windows | Re-download | Not measured | Task `\Microsoft\Windows\MUI\LPRemove` every 3 days [MEASURED: M3]; policy `BlockCleanupOfUnusedPreinstalledLangPacks` stops it [VERIFIED: S36]; Language Pack handler | `sto.cleanmgr.language` |
| `%WINDIR%\assembly`, `%WINDIR%\Fonts` | GAC, fonts | Never | | 719 MiB, 370 MiB [MEASURED: M1] | | keep |

Orphan detection, prior art and known false positives:

- PatchCleaner (free, community) reads Windows' list of installed packages and patches through WMI and calls every other
  `.msi` or `.msp` an orphan. Its author "cannot warrant that PatchCleaner will not find a false positive", ships an
  exclusion filter preset to "Acrobat" because Adobe Reader patches were wrongly flagged, and recommends moving files
  instead of deleting them. [COMMUNITY: S62]
- WMI's `Win32_Product` class starts a consistency check that can reconfigure every installed product. Microsoft
  advises against querying it. [VERIFIED: S58] Fettle must use the Windows Installer API, never `Win32_Product`.
- In Windows PowerShell 5.1, reading `ProductCode`, `Context` or `InstallProperty` directly on the late-bound objects
  that `ProductsEx` returns gives null for all 14 products. `[System.__ComObject].InvokeMember(..., GetProperty, ...)`
  returns the right values. A `foreach` over the collection also misbehaves (its `.Count` unrolls to one value per
  item). [MEASURED: test PC, build 26300, M15] Code that treats a null `LocalPackage` as "not referenced" would flag
  every cached package as an orphan.

## 10. Defender

Fettle keeps Defender's history and caches. That stays.

| Path | Purpose | Safe to delete when | Size here | Windows cleans it | Fettle |
|---|---|---|---|---|---|
| `%PROGRAMDATA%\Microsoft\Windows Defender\Scans\History` | Detection history and quarantine metadata | Keep | 207.3 MiB, 397 files [MEASURED: M1] | `ScanPurgeItemsAfterDelay` = 15 days, `QuarantinePurgeItemsAfterDelay` = 90 days here [MEASURED: M4] | refused (REFERENCE 6) |
| `...\Windows Defender\Scans\mpcache-*.bin*`, `mpenginedb.db` (with `-wal`, `-shm`), `DefenderEcsCache.bin64`, `RtSigs` | Defender's scan and engine caches | Keep. Defender owns and rebuilds them; tamper protection guards the folder. [INFERENCE: owned by the Defender service] | About 265 MiB of `mpcache-*`, 3.8 MiB `mpenginedb*`, 2.0 MiB `DefenderEcsCache.bin64` [MEASURED: M1] | Defender | keep (not in the catalog; must stay out) |
| `...\Windows Defender\Support` | MPLog and detection logs | Through the handler | 26.2 MiB [MEASURED: M1] | Windows Defender handler ("Non critical files"); task `\Windows Defender\Windows Defender Cleanup` (`MpCmdRun -IdleTask -TaskName WdCleanup`) [MEASURED: M2, M3] | `sys.cleanmgr.defender` |
| `...\Windows Defender\LocalCopy` | Copies of remediated files | Through the handler | 0 B | Same | `sys.cleanmgr.defender` |
| `...\Windows Defender\Quarantine` | Quarantined items | User decision in Windows Security | 0 B | Purged after 90 days | keep |
| `...\Windows Defender\Definition Updates` | Signatures. `Backup` is the previous set used for rollback. | Never | 660 MiB [MEASURED: M1] | Defender | keep |
| `...\Windows Defender\Platform\<version>` | Defender binaries. Three versions here: the one in the install image (2025), the previous one and the current one (4.18.26110.10). | Never. Tamper protection guards it. | 284 MiB [MEASURED: M1, M4] | Defender [ASSUMPTION: it removes old platform folders on its own] | keep |

## 11. Search, backup, File History and restore points

| Path | Purpose | Safe to delete when | Rebuild cost | Size here | Windows cleans it | Fettle |
|---|---|---|---|---|---|---|
| `%PROGRAMDATA%\Microsoft\Search\Data\Applications\Windows\Windows.db`, `Windows-gather.db` | Search index. SQLite on Windows 11; `Windows.edb` can remain after an upgrade. The index holds file content and names (forensic). [COMMUNITY: S43, S44] | Through a reset of the index, with `WSearch` stopped | Hours of indexing | 14.1 MiB [MEASURED: M1] | None | `rep.search` (moderate) |
| `%LOCALAPPDATA%\Microsoft\Windows\FileHistory` | File History configuration and staging | Through the handler | | Absent [MEASURED: M1] | User file versions handler | `sto.cleanmgr.fileversions` |
| Point-in-time restore points (VSS shadow copies of the OS volume) | Restore points of the whole system, "including user files, applications, settings, passwords, certificates, and keys". Taken about every 24 h when idle, kept up to 72 h, capped at 2 % of the disk (min 2 GB, max 50 GB). On by default on Home and on unmanaged Pro with an OS volume of 200 GB or more; off by default on Enterprise and Education. Restore points live in reserved storage and share VSS space with System Restore. Removed oldest first by age, by the cap, or when free space falls to 20 GB. [VERIFIED: S55] | Never as cleanup. They are the user's safety net for the last 72 hours. Turn the feature off in Settings > System > Recovery if the space is needed. | The safety net is gone until new points are taken | None. `PITR.log`: "Volume size is too small, expected 214748364800, found 67653074944"; "Feature is not active". Its settings match S55: interval 1440 min, retention 4320 min, 2 %, 2,048 to 51,200 MiB. No shadow copies and no shadow storage on any volume. [MEASURED: test PC, build 26300, M13] | PITRTask (last run 2026-12-12, result 0) | `sto.restorepoints.old` and `.all` delete them (ShadowCopies handler). Only the `.old` description mentions PITR. |
| System Restore points (VSS) | Restore points of system files and settings, kept indefinitely within their space limit [VERIFIED: S55] | User decision | | None; `SystemRestore\cfg` `DiskPercent` = 15 [MEASURED: M13] | VSS space limit | `sto.restorepoints.old`, `sto.restorepoints.all` |
| Windows Backup app temp | Not identified | | | | | open question |

Two consequences for Fettle:

- While shadow copies exist, deleted data stays in the snapshot. As freed clusters are reused, VSS copies the old blocks
  into its diff area, so the net space comes back only when the restore points age out. [INFERENCE: VSS copy-on-write;
  not measured, because no shadow copies exist here] A deep clean on a PC with PITR on gains less than it reports for
  up to 72 hours.
- Deleting restore points to "free space" removes the one way back from Fettle's own changes that does not depend on
  Fettle's journal. Fettle should never pair a deep clean with `sto.restorepoints.*` silently.

Note on review: the reviewer called point-in-time restore generally available in 2026. S55 (updated 2026-11-18) still
says "In preview" about starting a restore from WinRE; the capture and retention facts above do not depend on that.

## 12. Store, App Installer, WinGet, Terminal and PowerShell

| Path | Purpose | Safe to delete when | Rebuild cost | Size here | Windows cleans it | Fettle |
|---|---|---|---|---|---|---|
| `%LOCALAPPDATA%\Packages\Microsoft.WindowsStore_8wekyb3d8bbwe` caches | Store cache | Through `wsreset.exe` | Catalog reload | 1.1 MiB for the whole package [MEASURED: M1] | None | `rep.store`, `sys.temp.appx` |
| `%LOCALAPPDATA%\Packages\Microsoft.DesktopAppInstaller_8wekyb3d8bbwe\LocalState\DiagOutputDir` | WinGet and App Installer logs. By default WinGet removes log files older than 7 days or beyond 128 MB in total, and each file wraps at 16 MB (settings `logging.file`). [VERIFIED: S25, S26] | Not needed: WinGet trims them itself | None | 15.5 MiB [MEASURED: M1, M9] | WinGet itself | report only (no item) |
| `...\DesktopAppInstaller_8wekyb3d8bbwe\LocalState\settings.json` | WinGet settings [VERIFIED: S26] | Never: user data | | | | keep |
| `%TEMP%\WinGet` | Installer downloads (seen; not documented). MSI packages here are registered as product sources (section 3). | WinGet not running; and accept source prompts on later repair of MSI products installed from here | Re-download | 427.7 MiB [MEASURED: M1, M14] | Temporary Files handler | covered by `sys.temp.user` |
| `%LOCALAPPDATA%\Microsoft\WinGet\Packages` | Installed portable packages | Never: these are installed apps | | Not measured | | keep |
| `%LOCALAPPDATA%\Packages\Microsoft.WindowsTerminal_8wekyb3d8bbwe\LocalState` | Terminal `settings.json` and state | Never: user data | | 2 KiB (package 50 KiB) [MEASURED: M1] | | keep |
| `%LOCALAPPDATA%\Microsoft\Windows\PowerShell\ModuleAnalysisCache` (or `PSModuleAnalysisCachePath`) | Windows PowerShell 5.1 command discovery cache. Microsoft says it can be deleted and "is recreated the next time you start PowerShell". The variable `PSModuleAnalysisCachePath` can move it. Microsoft presents deleting it as a fix for broken command discovery, not as a way to save space. [VERIFIED: S27] | Locked while PowerShell runs: skip a locked file | Slower first command lookup | 85 KiB; `PSModuleAnalysisCachePath` not set [MEASURED: M1, M4] | PowerShell removes entries for modules that no longer exist [VERIFIED: S27] | GAP |
| `%LOCALAPPDATA%\Microsoft\PowerShell\ModuleAnalysisCache-<hex>` | Same for PowerShell 6+ [VERIFIED: S27] | As above | As above | Folder 734 KiB [MEASURED: M1] | As above | GAP |
| `%APPDATA%\Microsoft\Windows\PowerShell\PSReadLine\ConsoleHost_history.txt` | Command history: user data, privacy only | User choice | History lost | 1 KiB [MEASURED: M1] | | `log.psreadline` |

## 13. Edge engine copies and the Copilot app

| Path | Purpose | Safe to delete when | Size here | Windows cleans it | Fettle |
|---|---|---|---|---|---|
| `%PROGRAMFILES(X86)%\Microsoft\Edge\Application\<version>` | Edge binaries. Two versions side by side (158.0.4370.61 and 159.0.4402.55). | Never by hand | 1.14 GiB and 1.13 GiB [MEASURED: M1] | The updater removes the old one once no process uses it [ASSUMPTION] | GAP (report only) |
| `%PROGRAMFILES(X86)%\Microsoft\EdgeWebView\Application\<version>` | WebView2 runtime | Never | 1.12 GiB, one version [MEASURED: M1] | Updater | keep |
| `%PROGRAMFILES(X86)%\Microsoft\Copilot\Application` | The Copilot app. On this PC it is a Win32 install. Its Uninstall key, under `HKLM\SOFTWARE\WOW6432Node\...\Uninstall`, is named "Microsoft Copilot", but its `DisplayName` is "Copilot" (version 159.0.4402.55). Its `UninstallString` runs `%PROGRAMFILES(X86)%\Microsoft\Copilot\Application\159.0.4402.55\Installer\copilot_setup.exe --uninstall --mscopilot --channel=stable --system-level --verbose-logging`; that file has a valid Microsoft Corporation signature. No Copilot AppX package is installed. It carries its own Edge engine: versions 158 and 159 plus `undocked_copilot`. | Never by hand | 1.13 + 1.12 + 0.62 GiB = 2.87 GiB [MEASURED: M1, M4, M9] | Updater [ASSUMPTION] | `bloat.ms.copilot` targets only the AppX package `Microsoft.Copilot`, so it finds nothing here |
| `%PROGRAMFILES(X86)%\Microsoft\EdgeUpdate\Download` | Updater downloads: Edge and CopilotUndockedHost installers | Updater idle (no `MicrosoftEdgeUpdate.exe`) | 190.5 MiB in 3 files [MEASURED: M1] | None seen | GAP |
| `%PROGRAMFILES(X86)%\Microsoft\EdgeUpdate\Log` | Updater logs | Updater idle | 1.8 MiB [MEASURED: M1] | | GAP (small) |
| Edge profile caches under `%LOCALAPPDATA%\Microsoft\Edge\User Data` | `Default\Cache` 48.2 MiB, `Code Cache` 5.1 MiB, `Service Worker` 24.3 MiB, `GrShaderCache` and `ShaderCache` 0.5 MiB each, `component_crx_cache` 175.9 MiB | Edge closed | 527.5 MiB for all of User Data [MEASURED: M1] | Edge | `browser.edge.cache` (browser research covers it; `component_crx_cache` coverage is open) |

## 14. AI features in 24H2 to 26H2

Separate user data from cache here. Recall's store is a record of what the user saw. It is user data.

| Item | Where | Data or cache | Safe to delete when | Size here | Windows manages it | Fettle |
|---|---|---|---|---|---|---|
| Recall snapshots | `%LOCALAPPDATA%\CoreAIPlatform.00\UKP\{GUID}\` with `ukg.db` and `ImageStore` [COMMUNITY: S42] | User data | Only through Settings > Privacy & Security > Recall & Snapshots > Delete snapshots [VERIFIED: S37] | Absent (not a Copilot+ PC) [MEASURED: M1] | Storage cap by disk size: 25 GB (256 GB disk), 75 GB (512 GB), 150 GB (1 TB+), and smaller caps can be chosen in each tier (for example 10 GB on a 256 GB disk). Retention 30, 60, 90, 180 days or unlimited. Oldest snapshots go first. [VERIFIED: S37] | `ads.recall`, `feat.opt.recall` (policy and feature). No files item, by design. |
| Click to Do | Package `MicrosoftWindows.Client.CoreAI`; `%WINDIR%\SystemApps` CoreAI 28.8 MiB | App, not cache | Not by file | Package data 16 KiB [MEASURED: M1, M9] | | `ads.clicktodo` |
| On-device models (Phi Silica and others) | Settings > System > AI components; more than 2.5 GB [COMMUNITY: S39, press] | Model files, downloaded again on demand | Only through that Settings page | `Microsoft.AIFabric.CBS.1.6` framework and `MicrosoftWindows.Client.Photon` present [MEASURED: M9] | Windows | GAP: point to Settings |
| Copilot app | See section 13 | App | Uninstall | 2.87 GiB | | see section 13 |
| Widgets | `MicrosoftWindows.Client.WebExperience` | App and cache | Not by file | 64.8 MiB [MEASURED: M1] | | existing debloat items |
| AIX | `%WINDIR%\SystemApps` AIX | App | Never | 2.1 MiB [MEASURED: M1] | | keep |

## 15. hiberfil.sys, pagefile.sys and swapfile.sys

These are not junk. Fettle should explain them and never delete them as files.

| File | Purpose | Size here | How to shrink it safely | Fettle |
|---|---|---|---|---|
| `%SYSTEMDRIVE%\hiberfil.sys` | Hibernation image, also used by Fast Startup. A hiberfile with a custom size, or with `HiberFileSizePercent` of 40 or more, counts as "full". A "reduced" hiberfile "only supports hiberboot" (Fast Startup). [VERIFIED: S54] | 1,717,760,000 bytes (1.60 GiB; 1.72 GB decimal), exactly 40.0 % of 4,294,406,144 bytes of RAM. `HiberFileSizePercent` = 0. [MEASURED: M10] | To switch to reduced, the OS must manage the size: `powercfg /hibernate /size 0`, then `powercfg /hibernate /type reduced`. `powercfg /h off` removes the file and both features. Note that `/size` "also causes hibernation to be enabled". [VERIFIED: S54] | `sto.hibernate.reduced` (runs only `/h /type reduced`, so it fails when a custom size is set: see 18.3), `sto.hibernate.off` |
| `%SYSTEMDRIVE%\pagefile.sys` | Virtual memory backing store. Kernel crash dumps are written through it. [ASSUMPTION: standard Windows behaviour, not re-checked] | 5,077,872,640 bytes (4,842 MiB; 5.08 GB decimal), system-managed. Current use 430 MiB, peak 906 MiB. An earlier probe saw about 3,400 MiB. [MEASURED: M10] Note on review: the reviewer called 4.84 "GB (decimal)"; it is `Win32_PageFileUsage.AllocatedBaseSize`, which counts MiB. | Leave it system-managed | `rep.pagefile` (restores automatic) |
| `%SYSTEMDRIVE%\swapfile.sys` | Swap for packaged (MSIX/UWP) apps [COMMUNITY: S51] | 268,435,456 bytes (256 MiB) [MEASURED: M10] | Not needed | none needed |
| `%SYSTEMDRIVE%\DumpStack.log.tmp` | Boot-time crash dump stack log | 12 KiB [MEASURED: M10] | In use | keep |

## 16. Vendor and root leftovers

The root DACL lets Authenticated Users create folders (`(A;;LC;;;AU)`) and gives them inheritable Modify-like rights
on what they create (`(A;OICIIO;SDGXGWGR;;;AU)`). [MEASURED: test PC, build 26300, M5] So any root folder may have been
created by a standard user, and may hold that user's data. A folder name such as `%SYSTEMDRIVE%\Drivers` proves
nothing about its owner.

| Path | Created by | Safe to delete when | Size here | Fettle |
|---|---|---|---|---|
| `%SYSTEMDRIVE%\NVIDIA`, `\AMD`, `\Intel`, `\Drivers`, `\SWSetup`, `\Dell` | Driver installers unpack here | After the driver is installed, when no vendor tool runs from it, and when the folder's owner is Administrators, SYSTEM or TrustedInstaller [ASSUMPTION for the vendor behaviour; the owner rule follows from the DACL above] | All absent [MEASURED: M1] | GAP |
| `%SYSTEMDRIVE%\PerfLogs` | Created by Windows setup; default output of Performance Monitor data collector sets | The contents are logs the user made: user decision. Keep the folder. | Empty [MEASURED: M1] | GAP (report only) |
| `%SYSTEMDRIVE%\MSOCache` | Office 2007 to 2010 install source | Never by Fettle | Absent [MEASURED: M1] | refused (REFERENCE 6) |
| `?:\FOUND.000` to `FOUND.009` | Fragments of user files that chkdsk recovered: "lost file fragments" [VERIFIED: S2]. They can be the only copy of damaged user data. The handler acts on every drive. | After the user looked at them | Absent on `%SYSTEMDRIVE%` [MEASURED: M1] | `sys.cleanmgr.chkdsk` |
| `%SYSTEMDRIVE%\inetpub` | IIS | Keep the folder; logs only | Empty [MEASURED: M1] | `log.iis` (`inetpub\logs\LogFiles`, 30 days) |
| Recycle Bin | Shell | User decision | 129 B [MEASURED: M1] | `sys.recyclebin.user`, `sys.recyclebin.all` |

## 17. Microsoft's own cleaners

### 17.1 Settings > System > Storage > Temporary files

The page lists categories with sizes. The user ticks them and selects Remove. This page was not opened on the test PC.
[INFERENCE: the category names that Microsoft and the handlers use match ("Windows error reports and feedback
diagnostics", "Delivery Optimization Files", "Previous Windows installation(s)", "Temporary Windows installation
files"), and the `DownloadsFolder` handler's own text refers to the Storage Sense configuration, so Settings likely
drives the same VolumeCaches handlers.] The page includes Downloads, which is user data.

### 17.2 Cleanup recommendations

Settings > System > Storage > Cleanup recommendations suggests temporary files, large or unused files, files synced to
the cloud, and unused apps. It also lists previous Windows installations. [VERIFIED: S10, S9] A previous
installation can only be offered while it exists, that is, within the uninstall window. [INFERENCE: from S11] Fettle
should not copy the "large or unused files" part: those are user files.

### 17.3 Storage Sense

- What it does: deletes temporary files apps are not using; empties the Recycle Bin after a set age; deletes files in
  Downloads after a set age; makes OneDrive files online-only after a set age. Downloads and cloud content are touched
  only if the user sets that up. [VERIFIED: S6, S7]
- Where and when: "Storage Sense works on your system drive only". It "cannot run unless you're signed and online for
  more than 10 minutes". [VERIFIED: S7]
- Default: the support article says "Storage Sense is off by default", but that Windows may turn it on to manage select
  temporary files when the PC runs low on space and the user has never used it. [VERIFIED: S7] Microsoft Learn says it
  is on by default and runs when disk space is low [VERIFIED: S6]; that likely describes the same low-space behaviour.
  [INFERENCE]
- On this PC: `HKCU\Software\Microsoft\Windows\CurrentVersion\StorageSense\Parameters\StoragePolicy` has `01` = 1 (on),
  `04` = 1 (temporary files on), `2048` = 0. No Storage Sense policy is set. [MEASURED: test PC, build 26300, M4] Value
  `2048` is the run cadence (0 = during low free disk space) according to community sources. [ASSUMPTION: no Microsoft
  source documents the `StoragePolicy` value names]
- Policies (Storage CSP and Group Policy `System\Storage Sense`): `AllowStorageSenseGlobal`,
  `AllowStorageSenseTemporaryFilesCleanup`, `ConfigStorageSenseGlobalCadence` (0 = low disk space, the default; 1, 7,
  30 days), `ConfigStorageSenseRecycleBinCleanupThreshold`, `ConfigStorageSenseDownloadsCleanupThreshold`,
  `ConfigStorageSenseCloudContentDehydrationThreshold` (each 0 to 365 days). [VERIFIED: S8] Fettle has
  `sto.storagesense.policy`.

### 17.4 cleanmgr

- Documented switches: `/d`, `/sageset:n`, `/sagerun:n` ("All drives on the computer are enumerated and the selected
  profile runs against each drive"), `/tuneup:n`, `/lowdisk`, `/verylowdisk`, `/autoclean` ("Automatically deletes the
  files that are left behind after you upgrade Windows"). [VERIFIED: S2]
- Strings in cleanmgr.exe 10.0.26100.8115 add `/setup`, `/autocleanstoragesense` and `/autorunall`. Its own usage line
  lists `/SAGESET`, `/SAGERUN`, `TUNEUP`, `/LOWDISK`, `/VERYLOWDISK`, `/SETUP`, `/AUTOCLEAN`. [MEASURED: test PC, build
  26300, M10] A community source calls `/setup` undocumented. [COMMUNITY: S3]
- `/setup`, `/autocleanstoragesense` and `/autorunall` are not documented by Microsoft. Fettle should not use them.

### 17.5 Scheduled tasks that clean

| Task | Action | Notes |
|---|---|---|
| `\Microsoft\Windows\DiskCleanup\SilentCleanup` | `cleanmgr.exe /autocleanstoragesense /d %systemdrive%`, as Users, highest privileges | "launch a silent auto disk cleanup when running low on free disk space". Idle and maintenance triggers, 15-minute limit. Last run 2026-12-14, result 0x800710E0 (the operator or administrator has refused the request; typical when idle conditions end the run). This is the scheduled path of Storage Sense's cleanup. [INFERENCE: from the switch name] |
| `\Microsoft\Windows\DiskFootprint\StorageSense` | COM handler `{AB2A519B-03B0-43CE-940A-A73DF850B49A}`, registered as "StorageUsage State Reporter Task Handler" in StorageUsage.dll | A reporter, not the cleanup path. Last result 0x80040154 ("class not registered"), although the class is registered: the code comes from inside the handler. [MEASURED: M2, M3] |
| `\Microsoft\Windows\DiskFootprint\Diagnostics` | `disksnapshot.exe -z` | Disk usage telemetry |
| `\Microsoft\Windows\Servicing\StartComponentCleanup` | CBS COM handler | Maintenance, 7 and 14 days |
| `\Microsoft\Windows\ApplicationData\CleanupTemporaryState` | `Windows.Storage.ApplicationData.dll,CleanupTemporaryState` | "Cleans up each package's unused temporary files", weekly |
| `\Microsoft\Windows\ApplicationData\DsSvcCleanup` | `dstokenclean.exe` | Data sharing service tokens |
| `\Microsoft\Windows\Windows Defender\Windows Defender Cleanup` | `MpCmdRun -IdleTask -TaskName WdCleanup` | Defender's own cleanup |
| `\Microsoft\Windows\MUI\LPRemove` | `lpremove.exe` | Removes unused language packs, every 3 days |
| `\Microsoft\Windows\Printing\PrintJobCleanupTask`, `\RetailDemo\CleanupOfflineContent`, `\Containers\CmCleanup` | | Feature cleanups |
| `\Microsoft\Windows\Windows Error Reporting\QueueReporting` | `wermgr.exe -upload` | Sends queued reports |
| `\Microsoft\Windows\AppxDeploymentClient\Pre-staged app cleanup` | | Disabled |
| `\Microsoft\Windows\Setup\PITRTask` | COM handler | Creates and prunes point-in-time-restore points when the feature is on (section 11). Last run 2026-12-12, result 0; the feature is not active here. |

[MEASURED: test PC, build 26300, M3, M13]

### 17.6 Microsoft PC Manager

PC Manager is a separate Microsoft app. Its "Deep cleanup" lists temp files, system logs, error reports, web cache,
the Recycle Bin, Windows Update leftovers, the DirectX shader cache, upgrade logs, Prefetch and browser data.
[COMMUNITY: S41; S40, press] One reviewer says it does not remove what Disk Cleanup's Windows Update Cleanup
removes. [COMMUNITY: S40, press] It is not installed on the test PC (no package matches `*PCManager*`) and was not
examined. [MEASURED: M9] Its Prefetch cleanup is the kind of advice REFERENCE.md rejects as a speed fix.

### 17.7 Known reporting issue

In October 2024 Microsoft posted a Windows release health entry for 24H2, "Disk Cleanup might incorrectly report space
available for cleanup": after the first run, the "Windows Update Cleanup" category kept showing space (often about
8.63 GB) that was already freed. [COMMUNITY: S61, S38, press, quoting the entry] The entry is no longer on Microsoft's
resolved-issues page for 24H2, which lists only recent issues (checked 2026-12-14). [VERIFIED: S60] Press later reported
a fix; its status on 26H2 is not confirmed. Fettle's `wu.cleanmgr.update` should not promise the size cleanmgr shows.

## 18. Recommendations for Fettle

### 18.1 Engine changes

1. **Age test and activity test.** Today `Invoke-FettleFiles` compares only `LastWriteTimeUtc` with the cutoff, for
   files and for folders (Fettle.ps1 lines 2875, 2886 and 2920). Change it as follows:
   - For each file, use the newest of `LastWriteTime` and `ChangeTime` from `FILE_BASIC_INFO`
     (`GetFileInformationByHandleEx`, `FileBasicInfo`). SafeFs already declares that struct (Fettle.ps1 lines
     1025-1032) and already holds a handle. Do not use CreationTime: section 3 shows it fails on copied files and on
     tunnelled names.
   - Activity test: for every top-level child of a temp root (`%TEMP%`, `%WINDIR%\Temp`, `%WINDIR%\SystemTemp`), take
     the newest such time over everything beneath it. If anything inside changed within the window, skip the whole
     child. On this PC that protects the 3.1 GiB of a running app's working folder that today's filter would delete.
   - Skip a top-level child if a running process has its image or a loaded module inside it.
   - When last-access updates are on (`DisableLastAccess` 0 or 2), offer LastAccessTime as an extra condition, never
     as the only one.
2. **On-disk size.** Report allocated size next to length in `-Analyze` and in the journal. Use `GetCompressedFileSizeW`,
   which reports the real size of sparse and NTFS-compressed files: here it matched `FILE_STANDARD_INFO.AllocationSize`
   on the sparse DO files, and returned the plain length (not rounded to clusters) on ordinary files. [MEASURED: M12]
   WOF-compressed (CompactOS) files may differ between the two calls; CompactOS is off here, so test that in a VM.
   Count a file with several hard links once, by file ID, if a walk ever meets them.
3. **Reserve-aware results.** Record visible free space on each volume before and after a run, and report it next to
   the bytes deleted (section 5.1). In `-Analyze`, show the storage reserves (`fsutil storagereserve query` or the
   underlying API) and warn when a reserve uses less than its guarantee, because deletions there will refill the
   reserve first. Also warn when shadow copies exist (section 11).
4. **Servicing-busy gate.** Before any item that touches servicing, upgrade or installer state (`wu.*`,
   `sto.cleanmgr.windowsold`, `.setuptemp`, `.esd`, `.upgradediscarded`, `log.cbs`, the new `sys.temp.systemtemp`,
   `sys.configmsi` and the installer items), evaluate these signals. Run the gate before Fettle's own DISM and MSI
   probes, because those probes start TrustedInstaller, TiWorker, DismHost and msiserver themselves.

   Hard signals (refuse):
   - CBS: key `RebootPending`, `RebootInProgress` or `PackagesPending` present; value `PendingXmlIdentifier` present;
     a `SessionsPending` subkey without `Complete` = 1. [ASSUMPTION: that a subkey with `Complete` = 1 is a finished
     session; see the note below]
   - Windows Update: key `WindowsUpdate\Auto Update\RebootRequired` present.
   - Windows Installer: the `Global\_MSIExecute` mutex exists (held only while an execute sequence runs) [VERIFIED:
     S59], or the `Installer\InProgress` key is present.
   - Setup: `SetupHost.exe` running, or `SetupPrep.exe` from setup media. [ASSUMPTION: process names as seen in
     Windows 11 setup; not observed here]
   - DISM: a `dism.exe` process running that Fettle did not start.

   Soft signals (wait up to a set time, then show as information): `TrustedInstaller` or `TiWorker.exe` running;
   `DismHost.exe` running; `msiserver` running. These start for read-only queries too: here a `DismHost.exe` whose
   parent was a PowerShell session started within two seconds of TrustedInstaller, with no servicing in progress.
   [MEASURED: test PC, build 26300, M16] Ignore those whose parent process is Fettle's own.

   Information only: the count of `PendingFileRenameOperations` entries (Windows components write them routinely; the
   Copilot updater did here).

   Note on review: the reviewer read `SessionsPending` as a session still pending. Its only subkey here records every
   phase through `1_Complete` 2026/12/12 01:38:10 and `Complete` = 1, and no other CBS pending key exists. [MEASURED:
   M16] Key presence alone is therefore a weak signal; the gate must read the subkeys.
5. **Handler preflight.** For each cleanmgr item, read the handler key at run time. Show `Folder`, `FileList` or
   `SetupDirectories`, `Flags`, `LastAccess`, `Autorun` and the description in `-Analyze`, and the implementing class.
   Keep a fixed deny list of handler names that Fettle never drives, whatever the catalog says: `DownloadsFolder`
   first. Refuse a data-driven handler whose expanded `Folder` falls in a deny zone of Fettle's own, unless the item
   carries an explicit, reviewed exemption. For `?:\` handlers, list every drive `/sagerun` will touch, removable drives
   included, because S2 says it enumerates all of them.
6. **MSI API helper.** One read-only function that lists products and patches in all contexts (`ProductsEx('',
   's-1-1-0', 7)`, `PatchesEx(code, 's-1-1-0', 7, 15)`), with their context, `LocalPackage` paths and source lists.
   In Windows PowerShell 5.1, read every property through `[System.__ComObject].InvokeMember` and iterate with
   `Count` and `Item(i)`; direct access returns null there. [MEASURED: M15] The helper stops (and every item that uses
   it stops) when: the API throws; any product or patch returns a null or empty `ProductCode` or `LocalPackage`
   (that is an API failure, never "unreferenced"); the API returns no products while `%WINDIR%\Installer` holds `.msi`
   files; or a sanity check fails (every referenced `LocalPackage` must exist, and the count of referenced files must
   match). Advertised products and other users' unmanaged products must be included. Never use WMI `Win32_Product`.
   [VERIFIED: S58] This is the same principle the user's planned "abandoned registry entries" tier needs: decide
   "orphan" through the owner's API, never by name.
7. **Run-time path redirects.** Resolve moved locations at run time, never from fixed paths: CrashControl `DumpFile`
   and `MinidumpDir`, `LiveKernelReportsPath`, WER LocalDumps `DumpFolder`, `PSModuleAnalysisCachePath`, the machine
   `SYSTEMTEMP` variable, `DOModifyCacheDrive` (use the DO cmdlets) and the WiX Burn `PackageCache` policy. Show the
   resolved path in `-Analyze`. If a redirect points to a network path, or to a folder that fails Fettle's own deny
   zones or protected roots, refuse and say why.
8. **Installer-source guard.** Build the list of folders that MSI products register as sources (`LastUsedSource` and
   `Net` entries, all contexts) with the helper in 6. Temp items skip those folders by default and list them in
   `-Analyze` with the product name, so the user can choose to delete them knowing that a later repair may ask for the
   source.

### 18.2 New catalog items

Every new item is off by default. All use relevance hiding when the path is absent.

| Id | Category | Risk | Default | Action | Guardrails |
|---|---|---|---|---|---|
| `sys.temp.systemtemp` | System cleanup | low | off | files in the resolved SystemTemp (`SYSTEMTEMP` if set, else `%WINDIR%\SystemTemp`), recurse, remove dirs, age option | Elevated only. Servicing-busy gate (18.1.4). Activity test (18.1.1). Never remove a top-level folder that holds an executable image (`.dll`, `.exe`, `.sys`), such as the GUID folders with `ssshim.dll`. Check the resolved path's owner and DACL at run time (SYSTEM and Administrators only) before anything else. Keep off by default and unshipped until tested in a VM through a full servicing cycle. |
| `sys.temp.serviceprofiles` | System cleanup | low | off | files `%WINDIR%\ServiceProfiles\LocalService\AppData\Local\Temp` and `...\NetworkService\...\Temp`, age option | Elevated only. Activity test. |
| `sys.configmsi` | System cleanup | moderate | off | files `%SYSTEMDRIVE%\Config.Msi` `*.rbs`, `*.rbf`, age 168 h by the new age test | Servicing-busy gate, including the `_MSIExecute` mutex. Never while an install runs or a reboot is pending. |
| `sys.aspnet.temp` | Applications | low | off | files under each `Temporary ASP.NET Files` folder (4 paths), recurse, keep the root | Refuse while `w3wp.exe` or `iisexpress.exe` runs |
| `sys.cleanmgr.tempfiles` | System cleanup | moderate | off | cleanmgr `Temporary Files` | Not to ship until (a) a VM test settles its REMOVEDIRS and age semantics (section 2), and (b) the maintainers decide whether REFERENCE.md section 6 applies, because it sweeps `Logs\MeasuredBoot`, `Logs\PITR`, `Logs\SystemRestore`, `System32\LogFiles\Firewall` and `\SAM`. Behind the forensic gate. Preflight shows the folder list read from the registry. |
| `sys.cleanmgr.wer` | Logs, dumps & diagnostics | low | off | cleanmgr `Windows Error Reporting Files` (runs `wermgr.exe -purgestores` first) | Forensic. Alternative to `log.wer`. |
| `log.uso` | Logs, dumps & diagnostics | low | off | files `%PROGRAMDATA%\USOShared\Logs` `*.etl`, `*.log`, age 168 h | Skip locked files. Forensic. |
| `log.servicing.misc` | Logs, dumps & diagnostics | low | off | files `%WINDIR%\Logs\waasmedic`, `\SIH`, `\WinREAgent`, `\NetSetup` `*.log`, `*.etl`, age 720 h | Forensic. Never `MeasuredBoot`, `SystemRestore`, `PITR`. |
| `log.deliveryopt` | Logs, dumps & diagnostics | low | off | files `...\NetworkService\AppData\Local\Microsoft\Windows\DeliveryOptimization\Logs` `*`, age 168 h | Skip locked files |
| `log.system32.logfiles` | Logs, dumps & diagnostics | low | off | files `%WINDIR%\System32\LogFiles\Scm`, `\setupcln` `*`, age 720 h | Never `WMI` (ETW-owned), `Firewall`, `SAM` |
| `app.edgeupdate.download` | Applications | low | off | files `%PROGRAMFILES(X86)%\Microsoft\EdgeUpdate\Download` `*`, recurse, age 168 h | Refuse while `MicrosoftEdgeUpdate.exe` runs. The safety of this item is an assumption until tested. |
| `rep.psmodulecache` | Repair & reset | safe | off | files `ModuleAnalysisCache*` in the resolved `PSModuleAnalysisCachePath`, else `%LOCALAPPDATA%\Microsoft\Windows\PowerShell` and `%LOCALAPPDATA%\Microsoft\PowerShell` | Offered as a repair for broken command discovery, not as a space saver (under 1 MiB here). Skip locked files: Fettle itself runs in PowerShell. |
| `sto.installer.orphans` | Storage & optimization | high | off | New handler. `-Analyze` lists orphaned `.msi` and `.msp` files from the MSI API helper. `-Run` moves them to a quarantine folder on the same volume, readable only by SYSTEM and Administrators, and journals each move. `-Restore` moves them back. | Servicing-busy gate. Every stop condition of 18.1.6. Never delete outright; purging the quarantine is a separate, explicit step after a waiting period. Never touch `{ProductCode}` folders or `$PatchCache$`. Show prior-art warnings (Adobe patches; S62). |
| `sto.installer.patchcache` | Storage & optimization | high | off | New handler. Lists `$PatchCache$\Managed\<code>` and `$PatchCache$\UnManaged\<SID>\<code>` per product with the product name; removes only the products the user picks. | Warn that later repair, patch or uninstall may ask for the original media, and that Microsoft recommends keeping the cache when space allows [S18]. Journal the list. Servicing-busy gate. |
| `sto.installer.patchcache.policy` | Storage & optimization | moderate | off | Set `MaxPatchCacheSize` = 0 under `HKLM\Software\Policies\Microsoft\Windows\Installer` | Stops new baseline caching only; existing files stay [S57]. Journaled policy value, reversible. Later patches may need source media. |
| `sto.vendor.leftovers` | Storage & optimization | moderate | off | Report `%SYSTEMDRIVE%\NVIDIA`, `\AMD`, `\Intel`, `\Drivers`, `\SWSetup`, `\Dell`. Delete per folder only when picked, age 720 h. | SafeFs only; never delete-at-restart (the root lets users create folders). Refuse unless the folder's owner is Administrators, SYSTEM or TrustedInstaller. Refuse if a running process has its image inside the folder. |
| `rep.engine.oldversions` | Storage & optimization | n/a | report only | `-Analyze` lists Edge, WebView2 and Copilot engine folders whose version differs from the version in the Uninstall key, with sizes | No deletion. Advice: close the app and let its updater finish. |
| `sto.restore.report` | Storage & optimization | n/a | report only | `-Analyze` shows PITR state, shadow copies (count, newest, space used) and System Restore state | No deletion. Explains why freed space may not appear while restore points exist. |
| `rep.setup.remnants` | Repair & reset | n/a | report only | `-Analyze` lists files in `%WINDIR%\Setup\Scripts` and any `unattend.xml` or `autounattend.xml` in `Panther`, `Panther\Unattend`, `System32\Sysprep` and the root | Names and sizes only. Never read or print contents (they may hold passwords). |
| `ads.aicomponents` | Debloat: Ads, AI & telemetry | n/a | link | Opens Settings > System > AI components | No file deletion |

Dropped after review: `app.winget.logs`. WinGet already removes its logs after 7 days or beyond 128 MB [S25, S26], so
the item would repeat Windows' own work. `-Analyze` can show the folder size as information.

### 18.3 Changes to existing items

- `log.cbs`: exclude the live `CBS.log` and the live `DISM\dism.log`; keep `CbsPersist_*.log`, `*.cab` and rotated DISM
  logs; add an age of 168 h by the new age test; put the item behind the servicing-busy gate. Its description says the
  active CBS.log "is locked and skipped", but the file is not locked once TrustedInstaller has stopped. Deleting the
  live logs removes the evidence of the latest servicing session.
- `log.dumps.user`: resolve LocalDumps `DumpFolder`; add `%LOCALAPPDATA%\Microsoft\Windows\TaskManager\LiveKernelDumps`.
- `log.dumps.system`: resolve `DumpFile`, `MinidumpDir` and `LiveKernelReportsPath`; add the service-account
  CrashDumps folders. Keep deleting only the configured dump file in `%WINDIR%`, and list other `%WINDIR%\*.dmp` files
  in `-Analyze` instead of deleting them.
- `sys.temp.user`, `sys.temp.windows`, `sys.temp.appx`: use the new age and activity tests (18.1.1) and the
  installer-source guard (18.1.8). `sys.temp.user` stays default on only with these changes in place.
- `sto.hibernate.reduced`: read `HiberFileSizePercent`. When hibernation is on and the size is custom, run
  `powercfg /hibernate /size 0` first, then `/type reduced` [S54]. When hibernation is off, do nothing (`/size` would
  turn it on). Journal the previous size.
- `sto.restorepoints.old`, `sto.restorepoints.all`: both descriptions must say that they delete point-in-time restore
  points, which hold user files from the last 72 hours, as well as System Restore points. `-Analyze` shows what exists
  (`sto.restore.report`). Never select these items as part of a preset; require an explicit tick. Note on review: the
  reviewer said these items delete PITR points silently. The catalog text of `sto.restorepoints.old` already says "Also
  removes point-in-time restore snapshots"; the text of `sto.restorepoints.all` does not.
- `sto.cleanmgr.upgradediscarded`: raise the risk from low to high. Its handler warns that the files may be personal
  files the upgrade did not migrate. Preflight lists `$WINDOWS.~Q`, `$INPLACE.~TR` and `$Windows.~LS` with sizes.
- `sto.cleanmgr.esd`: say in the description that it also removes `$Windows.~WS`, and that these files are needed to
  Reset the PC.
- `sys.cleanmgr.chkdsk`, `sys.cleanmgr.contentindexer`, `sys.cleanmgr.activesetup`: say that `/sagerun` runs them on
  every drive, removable drives included. For `sys.cleanmgr.chkdsk`, describe `FOUND.xxx` as recovered fragments of
  user files and list them per drive in `-Analyze`; consider raising its risk to moderate.
- `bloat.ms.copilot`: also find the Win32 install. Match on the Uninstall key name "Microsoft Copilot" or on the
  uninstaller path, never on `DisplayName` alone (it is "Copilot"). Run the registered uninstaller only when the entry
  is under HKLM, the uninstaller lies in an admin-only folder, and its Authenticode signature is valid and from
  Microsoft. Never run an HKCU uninstall string elevated. This belongs to the debloat research; it is noted here because
  the item finds nothing on this PC.
- `wu.cleanmgr.update`: in `-Analyze`, note the 24H2 reporting issue instead of promising the shown size.
- `sto.reserved`: in `-Analyze`, show the reserves (section 5.1) and say that point-in-time restore uses reserved
  storage. Its existing note already says the latter.
- `sys.cryptnet`, `sys.inetcache.legacy`, `sto.compactos`, `log.iis`: no change; now mapped in the inventory. For
  `sto.compactos`, size reporting must follow 18.1.2.

### 18.4 Files in use (the planned opt-in tier) for these locations

- `%TEMP%` and `%WINDIR%\Temp` stay out of delete-at-restart: users can create files and folders there
  (`(A;CI;0x100026;;;BU)` on `%WINDIR%\Temp`), so a restart-delete could be redirected. This keeps REFERENCE.md section
  9.7 as designed. [MEASURED: M5]
- `%WINDIR%\SystemTemp` qualifies only after a run-time check of the resolved path and of every subfolder's owner and
  DACL, because services create subfolders with their own DACLs (`WinSAT` has a protected one). Today every subfolder
  is admin-only. [MEASURED: M5] Never schedule a restart-delete inside a folder that holds servicing binaries.
- Root vendor folders (`sto.vendor.leftovers`) never qualify: the root lets Authenticated Users create folders.
- For app temp files, Restart Manager "close and retry" works. For service-owned files (font cache) the item stops
  the named services, as `rep.fontcache` does.
- ETW-owned logs (`System32\LogFiles\WMI`, USO, DO): skip locked files. Never stop an ETW session to free a log.
- `CBS.log`, `dism.log`, `DataStore.edb`, `WebCache`, the search database, Defender's `mpcache` and `mpenginedb`: never
  close their owners for a cleanup.

### 18.5 Keep refusing

Defender `Scans\History` and Defender's scan caches (`mpcache-*`, `mpenginedb.db`), `%PROGRAMDATA%\Package Cache` and
`%LOCALAPPDATA%\Package Cache`, manual `%WINDIR%\Installer` deletion (the API-based items above are the only route),
`WinSxS` by file (including `Temp\PendingDeletes`), `WindowsApps\Deleted`, `catroot2` outside a WU reset,
`Network\Downloader`, `sru`, `MeasuredBoot`, `System32\LogFiles\Firewall` and `\SAM`, the `DownloadsFolder` handler,
Recall files, PITR and System Restore points as part of any preset, Edge and Copilot engine folders, hiberfil.sys,
pagefile.sys and swapfile.sys as files, the contents of setup scripts and unattend files, and the undocumented cleanmgr
switches.

Data sources: do not copy BleachBit (GPL-3.0) or CCleaner (proprietary) rules. winapp2.ini is CC BY-SA 4.0: its rules
could be read for paths, but importing them would bring share-alike terms into the catalog. PatchCleaner is free but
names no licence; cite its documented behaviour only.

## 19. Open questions

1. Storage Sense default on new 26H2 installs. The support article says off by default but may turn itself on when
   space is low. Here it is on three days after install, with about 9.4 GiB free on a 63 GiB disk. Did the low-space
   rule turn it on?
2. What does the "Temporary Files Cleaner" class really do on 26300? Does REMOVEDIRS remove whole folders older than 7
   days with their contents? Does it use last access, last write or creation? Does it delete under
   `Logs\MeasuredBoot`, `System32\LogFiles\Firewall` and `\SAM`? Testing needs a cleanmgr run in a VM.
3. What does `Autorun` = 3 mean, as opposed to 1? Which values does `/autocleanstoragesense` run? If it runs
   `Autorun` = 1 handlers, does Windows itself remove the ESD reset files and the Upgrade Discarded Files?
4. Why does the `DiskFootprint\StorageSense` reporter task fail with 0x80040154 although its class is registered? It is
   not the cleanup path, so this is low priority.
5. Does Windows remove `Windows.old` by itself after the uninstall window on 26300, and through which task?
6. When do the Edge and Copilot updaters remove the old engine folder? Is there a supported way to trigger it?
7. `%TEMP%\WinGet`: partly answered. MSI packages there are registered sources for the products installed from them.
   Does WinGet reuse the folder otherwise, or are the downloads single-use?
8. Where does the Windows Backup app keep its temporary data?
9. Does the 25 GB free-space rule for `MEMORY.DMP` still apply on Windows 11? Why is `MinidumpsCount` 5 here and not 50?
10. Which `ms-settings:` URI opens Settings > System > AI components?
11. Does `wermgr -purgestores` purge per-user WER stores?
12. Does `browser.edge.cache` include `component_crx_cache` (175.9 MiB here)?
13. Is `%PROGRAMFILES(X86)%\Microsoft\EdgeUpdate\Download` safe to empty while the updater is idle?
14. How does Fettle report sizes for COM cleanmgr handlers, which give no size without running them?
15. What is the reliable "servicing in progress" signal? Is a `SessionsPending` subkey with `Complete` = 1 a finished
    session that CBS leaves behind, and when is it removed?
16. When does servicing remove the `ssshim.dll` GUID folders from `%WINDIR%\SystemTemp`? Are they safe to delete once
    their session completed?
17. How much visible free space does a deletion really return when a reserve is under or over its guarantee? Measure
    with `fsutil storagereserve query` before and after a cleanup in a VM.
18. With PITR on (a VM with a 200 GB or larger volume, or the feature turned on by hand), how much of a cleanup is held
    in the VSS diff area, and for how long? Does `Win32_ShadowCopy` list PITR points as client-accessible, so that
    `sto.restorepoints.*` sees them?
19. Do `FILE_STANDARD_INFO.AllocationSize` and `GetCompressedFileSizeW` differ for WOF-compressed (CompactOS) files?
20. Does `DOModifyCacheDrive` also move the DO `Logs` folder?
21. Settings > System > Storage > Temporary files was not observed on 26300, and Microsoft PC Manager was not examined.
    Which categories does each show, and do they match the handlers?
22. Is the 24H2 Disk Cleanup reporting issue fixed on 26H2? Check the release health pages before Fettle shows a note.

## Sources

Microsoft:

- S1: Creating a Disk Cleanup Handler. https://learn.microsoft.com/en-us/windows/win32/lwef/disk-cleanup
- S2: cleanmgr. https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/cleanmgr
- S4: GetTempPath2W. https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-gettemppath2w
- S5: GetTempPath changes in the Windows February cumulative update preview. https://support.microsoft.com/en-gb/topic/gettemppath-changes-in-windows-february-cumulative-update-preview-4cc631fb-9d97-4118-ab6d-f643cd0a7259
- S6: Storage Sense (Windows configuration). https://learn.microsoft.com/windows/configuration/storage/storage-sense
- S7: Manage drive space with Storage Sense. https://support.microsoft.com/en-us/help/5000679
- S8: Policy CSP - Storage. https://learn.microsoft.com/windows/client-management/mdm/policy-csp-storage
- S9: Free up drive space in Windows. https://support.microsoft.com/en-us/windows/free-up-drive-space-in-windows-85529ccb-c365-490d-b548-831022bc9b32
- S10: Storage settings in Windows (also served for KB4496396, "How reserved storage works"). https://support.microsoft.com/en-us/windows/5bc98443-0711-8038-4621-6a18ddc904f2
- S11: DISM operating system uninstall command-line options. https://learn.microsoft.com/en-au/windows-hardware/manufacture/desktop/dism-uninstallos-command-line-options?view=windows-11
- S12: Windows upgrade log files. https://learn.microsoft.com/windows/deployment/upgrade/log-files
- S13: Delivery Optimization reference. https://learn.microsoft.com/en-us/windows/deployment/do/waas-delivery-optimization-reference
- S14: WER settings (includes `LiveKernelReportsPath`). https://learn.microsoft.com/en-us/windows/win32/wer/wer-settings
- S15: Collecting user-mode dumps. https://learn.microsoft.com/en-us/windows/win32/wer/collecting-user-mode-dumps
- S16: Task Manager live dump. https://learn.microsoft.com/en-us/windows-hardware/drivers/debugger/task-manager-live-dump
- S17: Kernel dump storage and clean up behavior in Windows 7 (WER team blog, archived). https://learn.microsoft.com/en-us/archive/blogs/wer/kernel-dump-storage-and-clean-up-behavior-in-windows-7
- S18: The Patch Cache and Freeing Space (Setup blog). https://devblogs.microsoft.com/setup/the-patch-cache-and-freeing-space/
- S19: Do not delete files from the Windows Installer folder (archived blog). https://learn.microsoft.com/en-us/archive/blogs/sqlserverfaq/do-not-delete-files-from-the-windows-installer-folder
- S20: MsiGetProductInfoExW. https://learn.microsoft.com/en-us/windows/win32/api/msi/nf-msi-msigetproductinfoexw
- S21: MsiEnumPatchesExW. https://learn.microsoft.com/en-us/windows/win32/api/msi/nf-msi-msienumpatchesexw
- S22: Rollback Installation (Windows Installer). https://learn.microsoft.com/en-us/windows/win32/msi/rollback-installation
- S23: Packaging Caching in Burn (Setup blog). https://devblogs.microsoft.com/setup/packaging-caching-in-burn/
- S24: Redirect the package cache using registry-based policy (Setup blog). https://devblogs.microsoft.com/setup/redirect-the-package-cache-using-registry-based-policy/
- S25: WinGet troubleshooting (updated 2026-07-20). https://learn.microsoft.com/windows/package-manager/winget/troubleshooting
- S26: WinGet settings (GitHub, Microsoft). https://github.com/microsoft/winget-cli/blob/master/doc/Settings.md
- S27: about_Environment_Variables (PSModuleAnalysisCachePath). https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_environment_variables
- S28: Clean up the WinSxS folder. https://learn.microsoft.com/en-us/windows-hardware/manufacture/desktop/clean-up-the-winsxs-folder
- S29: DISM reserved storage. https://learn.microsoft.com/en-us/windows-hardware/manufacture/desktop/dism-storage-reserve
- S30: PnPUtil command syntax. https://learn.microsoft.com/windows-hardware/drivers/devtest/pnputil-command-syntax
- S31: MoveFileExW. https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-movefileexw
- S32: Misinformation and the Prefetch flag (archived blog). https://learn.microsoft.com/en-us/archive/blogs/ryanmy/misinformation-and-the-the-prefetch-flag
- S34: Windows Update log files. https://support.microsoft.com/kb/902093
- S35: Get-WindowsUpdateLog. https://learn.microsoft.com/en-us/powershell/module/windowsupdate/get-windowsupdatelog
- S36: Policy CSP - TimeLanguageSettings (BlockCleanupOfUnusedPreinstalledLangPacks). https://learn.microsoft.com/windows/client-management/mdm/policy-csp-timelanguagesettings
- S37: Recall: manage snapshots and storage. https://support.microsoft.com/en-us/topic/2c35b596-5a96-4090-b791-c27fae75f660
- S48: Clearing out "temporary asp.net files" (archived Microsoft blog). https://learn.microsoft.com/en-us/archive/blogs/dougste/clearing-out-temporary-asp-net-files
- S54: Powercfg command-line options. https://learn.microsoft.com/en-us/windows-hardware/design/device-experiences/powercfg-command-line-options
- S55: Point-in-time restore for Windows (updated 2026-11-18). https://learn.microsoft.com/en-us/windows/configuration/point-in-time-restore
- S56: Windows 10 and reserved storage (FileCAB team blog, 2019). https://techcommunity.microsoft.com/blog/filecab/windows-10-and-reserved-storage/428327
- S57: MaxPatchCacheSize (Windows Installer policy). https://learn.microsoft.com/en-us/windows/win32/msi/maxpatchcachesize
- S58: Windows Installer reconfigured all applications (Win32_Product). https://learn.microsoft.com/en-us/troubleshoot/windows-server/admin-development/windows-installer-reconfigured-all-applications
- S59: _MSIExecute Mutex. https://learn.microsoft.com/en-us/windows/win32/msi/-msiexecute-mutex
- S60: Resolved issues in Windows 11, version 24H2 (release health; checked 2026-12-14). https://learn.microsoft.com/en-us/windows/release-health/resolved-issues-windows-11-24h2

Press (not primary sources):

- S38: Tom's Hardware, the 8.63 GB Windows Update Cleanup reporting error in 24H2. https://www.tomshardware.com/software/windows/microsoft-says-the-undeletable-8-63gb-cache-in-windows-11-24h2-is-a-reporting-error-space-is-freed-by-disk-cleanup
- S39: PCWorld, AI components page in Settings. https://www.pcworld.com/article/3155781/microsoft-is-quietly-testing-a-windows-11-button-to-uninstall-ai-bloat.html
- S40: PCWorld, Microsoft PC Manager. https://www.pcworld.com/article/3288680/dont-sleep-on-microsofts-free-pc-cleanup-tool.html
- S61: BornCity, Microsoft confirms wrong display in Disk Cleanup (2024-10-19). https://borncity.com/win/?p=36203

Community and vendor (not primary sources):

- S3: SS64, cleanmgr. https://ss64.com/nt/cleanmgr.html
- S41: AllThings.How, PC Manager deep cleanup. https://allthings.how/how-to-perform-a-deep-cleanup-using-pc-manager-on-windows-11-and-10
- S42: TotalRecall (Recall storage layout). https://github.com/xaitax/TotalRecall
- S43: Deskmodder, Windows 11 search index in SQLite. https://www.deskmodder.de/blog/2021/12/16/windows-edb-wird-zu-windows-db-windows-11-suchindex-wird-in-sqlite-gespeichert
- S44: Stroz Friedberg (LevelBlue), Windows Search index as a forensic artifact. https://levelblue.com/blogs/strozfriedberg/windows-search-index-the-forensic-artifact-youve-been-searching-for
- S45: Dell, CBS logs and compression failures (vendor). https://www.dell.com/support/kbdoc/en-ca/000201058/windows-cbs-logs-taking-up-too-much-disk-space-due-to-compression-failures
- S46: TechTarget, OSUninstallWindow and DISM. https://www.techtarget.com/searchenterprisedesktop/blog/Windows-Enterprise-Desktop/OSUninstallWindow-DISM-Difficulties
- S47: Winhelponline, thumbnail cache deleted by automatic maintenance (returned HTTP 403 during review). https://www.winhelponline.com/blog/thumbnail-cache-automatically-deleted-windows-maintenance/
- S49: Octopus Deploy, Temporary ASP.NET Files. https://octopus.com/blog/temporary-asp-net-files
- S50: ElevenForum, rebuild font cache in Windows 11. https://www.elevenforum.com/t/rebuild-font-cache-in-windows-11.2059/
- S51: How-To Geek, swapfile.sys. https://www.howtogeek.com/225143/what-is-swapfile.sys-and-how-do-you-delete-it/
- S52: How-To Geek, what to remove in Disk Cleanup. https://www.howtogeek.com/266337/what-should-i-remove-in-disk-cleanup-on-windows/
- S53: Windows Report, the $WinREAgent folder. https://windowsreport.com/winreagent-folder/
- S62: HomeDev, PatchCleaner. https://www.homedev.com.au/Free/PatchCleaner
- S63: gHacks, how to block the automatic cleaning of Windows 10's thumbnail cache. https://www.ghacks.net/?p=150443

S31, S46 and S52 are not cited in this revision; they keep their numbers so that other notes can still refer to them.

Licences of data sources named: BleachBit GPL-3.0; CCleaner proprietary; winapp2.ini CC BY-SA 4.0; PatchCleaner free,
no licence named.
