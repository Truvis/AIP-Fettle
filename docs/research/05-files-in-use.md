# Deleting files that are in use or mapped into memory

Research for the "remove files even if attached to memory" setting. Measured on a Windows 11 Enterprise test PC, build 26300, with Windows PowerShell 5.1 (CLR 4.0.30319.42000, 64-bit), December 2026. Every experiment used only files created for it in a scratch folder under `%TEMP%`, and processes started for it. Probes of system files only opened them for attributes, which conflicts with no share mode.

Revised after an adversarial verification, which re-ran most experiments on the same PC. Where its re-runs add data, they are tagged "verification re-run". New experiments E21 to E27 cover the points it raised.

## Summary

- Most of what people call "files attached to memory" is three different things. They need three different answers:
  - An open handle that does not share delete. Nothing removes the file except the holder closing it. Closing the program does that; so does closing the handle from outside, which can corrupt data.
  - A mapped data view. On build 26300, a POSIX-style delete without FORCE_IMAGE_SECTION_CHECK removed the name while the view lived, and the holder's later writes were lost. With that flag Windows refused the delete instead [MEASURED: E6, E20]. Microsoft documents neither behaviour, nor the build that introduced it.
  - An image section, a running EXE or a loaded DLL. No delete works, POSIX included. A rename on the same volume does work. The file can then be deleted once the program ends.
- Closing a handle inside another process (what Unlocker-style tools and `handle -c` do) does not help with mapped or loaded files. A section keeps the file in use after every handle is gone. It was measured to corrupt data: after a remote close, the child's new file opens soon reused the old handle value, and a write meant for file A landed in file B. Reuse came within 2 to 37 opens across six runs [MEASURED: E15].
- **Change the delete itself, but make it holder-aware.** Fettle's `SafeFs.Delete` uses the legacy `FileDispositionInfo`. Switching it to `FileDispositionInfoEx` with flags `0x17` (DELETE, POSIX_SEMANTICS, FORCE_IMAGE_SECTION_CHECK, IGNORE_READONLY_ATTRIBUTE) has three effects on build 26300 [MEASURED: E3, E6, E11, E20]:
  - It removes the name at once when every holder shares delete.
  - It still refuses mapped data files and images.
  - It deletes read-only files without first clearing the attribute.

  The first effect is also a new risk. Once the name is gone, Fettle's empty-folder pass can remove the holder's folder, and the holder's next file create there fails with error 3. With the legacy delete the folder stayed [MEASURED: E21]. So the default must keep every folder above a file that another process still holds. With that rule the change needs no new setting.
- With a POSIX delete, the space is freed only when the last holder closes. A 512 MB file freed 0 MB while held and 512 MB when the holder ended [MEASURED: E12]. Fettle's "space freed" figure must say so.
- **Holder discovery.** Restart Manager misses two cases: a read-only view of a file with no handle left, and a folder that is a process's current directory. It does name holders of writable views (type 5) [MEASURED: E5, E9, E22]. `NtQueryInformationFile(FileProcessIdsUsingFileInformation)` names the process in every case, with no elevation needed for files the user can open.
- **Polite closing reaches further than 1.5 uses it.** A holder that Restart Manager cannot find by file can still be registered by process ID and start time, as Fettle 1.5 already registers holders. Restart Manager then reports its window and asks it to close in the normal way. A windowed test holder closed that way [MEASURED: E23].
- **"Move aside" works for loaded images.** Fettle renames the file by handle into a pending folder that it holds open on the same volume. The program keeps running, and the file is deleted on the next run. `NtSetInformationFile(FileRenameInformation)` with a held target directory handle worked. The hold can be narrow: traverse, read attributes and synchronize [MEASURED: E8, E24]. Win32 `SetFileInformationByHandle(FileRenameInfo)` with a root handle returned `ERROR_INVALID_PARAMETER`, although Microsoft's Win32 page documents a root handle [MEASURED: E8].
- **Ending a program is the honest last resort.** Microsoft's own PowerToys File Locksmith offers "End task" and `--kill`, not handle closing [VERIFIED: https://learn.microsoft.com/en-us/windows/powertoys/file-locksmith]. Fettle already kills `closeApps` programs two seconds after `CloseMainWindow()` when `-CloseApps` is set. That existing kill should move under the same guardrails.
- **Never-touch processes should be found by property, not only by name.** On the test PC, processes with 15 different names were protected (PP or PPL) and the critical ones included four `svchost` instances. Fettle's `FettleNeverClose` name list misses three of the Defender PPL processes [MEASURED: E16, E17].
- **Refuse outright:** remote `FreeLibrary` (a remote thread) and cross-process unmapping (`UnmapViewOfFile2` with a process handle, the primitive of process hollowing), both treated as process injection (ATT&CK T1055); kernel unlock drivers (IObit Unlocker's driver is listed as blocked by Microsoft, per LOLDrivers); and `BootExecute` native programs. Offline deletion from WinRE stays a manual procedure.
- **Proposed setting:** "Files in use". The default deletes only what programs allow. Six techniques are separate options, each off by default, and choosing one never turns on another:
  - Ask programs to close
  - Delete at restart
  - Move aside
  - Stop services
  - End programs
  - Close handles (expert, kept out of the default build)

  Presets carry none of them. Unattended runs may use only the first three, and "Move aside" then moves only program images. Each option is journaled and capped. "End programs" and "Close handles" need a fresh confirmation in the window on every run. "Stop services", "End programs" and "Close handles" are skipped while a Windows Installer package is installing, and "Stop services" also while Windows servicing runs.

## 1. What the request means, and what it does not

The request is to "remove file hooks so we can remove files even if attached to memory", as a setting. In this document a file is "hooked" when Windows will not delete it because a process:

- holds a handle to it,
- maps it into memory as data, or
- runs it as code (an EXE or a loaded DLL).

It does not mean API hooking. Nothing here changes a security setting, turns off a protection or touches Defender's configuration. AIP-Palisade is a different tool with a different scope; this is cleanup only.

REFERENCE.md sections 3, 6 and 9.7 are the baseline:

- Fettle names holders with Restart Manager.
- It asks windowed programs to close (`-CloseLockingApps`).
- It queues deletes at restart in admin-only paths (`-DeleteAtRestart`).
- It refuses to close handles in other programs.

This document designs the opt-in setting the user asked for. It does not argue against having one. For each option it states what can go wrong, and it lists the few requests no guardrail makes safe (section 5.9).

## 2. How Windows keeps a file from being deleted

### 2.1 Share modes and FILE_SHARE_DELETE

Every open names the access it wants and the sharing it allows. Without `FILE_SHARE_DELETE`, "no process can open the file or device if it requests delete access". Delete access "allows both delete and rename operations" [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-createfilew].

A conflicting open fails with `ERROR_SHARING_VIOLATION` (32) [VERIFIED: same page]. Share modes belong to the open handle and last "until that handle is closed, regardless of process context" [VERIFIED: same page].

So a file opened with share mode 0 or 3 (read and write) cannot be deleted or renamed by anyone. The legacy delete, a POSIX delete, `DeleteFileW` and a rename all failed with 32 [MEASURED: E1].

### 2.2 Two kinds of delete

**Legacy delete** (`FileDispositionInfo`, Win32 class 4). This is what Fettle 1.5.2 uses. It marks the file delete-pending. The name stays until the last handle closes. While it is pending:

- opening it fails with `ERROR_ACCESS_DENIED` [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-createfilew];
- creating a new file with that name fails;
- its folder cannot be removed (145, directory not empty) [MEASURED: E2];
- in Windows PowerShell 5.1, `Test-Path` throws "Access is denied" on the name [MEASURED: E2, and the verification re-run].

The name goes once the holder exits [MEASURED: E2]. Raymond Chen confirms that a delete disposition can be cleared again, but the `FILE_FLAG_DELETE_ON_CLOSE` creation flag cannot [VERIFIED: https://devblogs.microsoft.com/oldnewthing/20260706-00/?p=112506].

**POSIX delete** (`FileDispositionInfoEx`, Win32 class 21, NT class 64). The flags are:

- `0x1` DELETE
- `0x2` POSIX_SEMANTICS
- `0x4` FORCE_IMAGE_SECTION_CHECK
- `0x8` ON_CLOSE
- `0x10` IGNORE_READONLY_ATTRIBUTE

[VERIFIED: https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/ntddk/ns-ntddk-_file_disposition_information_ex]

The NT information classes 64 and 65 are "available starting with Windows 10, version 1709" [VERIFIED: https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/wdm/ne-wdm-_file_information_class]. The Win32 page for `FILE_INFO_BY_HANDLE_CLASS` lists `FileDispositionInfoEx` (21) but gives no version for it [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/api/minwinbase/ne-minwinbase-file_info_by_handle_class].

With POSIX semantics the name leaves the folder. Microsoft says the link is removed "as soon as the POSIX delete handle has been closed", while other handles keep the data until the last one closes [VERIFIED: https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/ntddk/ns-ntddk-_file_disposition_information_ex]. `SafeFs.Delete` closes its handle at once, so for Fettle the name goes immediately; code that keeps the handle open would see it later. Holders keep working on the unlinked file. The same name can be created again, and the folder can be removed while the file is still held [MEASURED: E3].

That last point cuts both ways. After the folder was removed, the holder could still write to its open file, but its attempt to create a sibling file in the same folder failed with error 3 (path not found). With the legacy delete the folder stayed (145) and the same create succeeded [MEASURED: E21]. A program that works in a temp subfolder therefore breaks if Fettle removes that subfolder under it. Section 5.1 keeps those folders.

`DeleteFileW` itself appears to use POSIX semantics on current builds. Fettle does not depend on this, because it sets the disposition itself:

- Microsoft's `DeleteFileW` page still describes the mark-for-deletion behaviour. It mentions POSIX delete only in general terms: "The use of POSIX delete causes the file to be deleted while handles remain open", after which `CreateFile` fails with `ERROR_FILE_NOT_FOUND` [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-deletefilew].
- On build 26300, `DeleteFileW` freed the name of a held file at once [MEASURED: E3].
- A Japanese trade article dates the change of default to Windows 10 1903. The article itself says it found no official documentation, and it discusses the default delete and the `del` command, not `DeleteFileW` by name [community: https://atmarkit.itmedia.co.jp/ait/articles/2210/05/news006.html].
- `IGNORE_READONLY_ATTRIBUTE` arrived in 1809 ("Redstone 5"), according to a Cygwin patch by Ben Wijen, reviewed by a Cygwin maintainer [community: https://sourceware.org/pipermail/cygwin-patches/2021q1/010937.html].
- `fsutil fsinfo volumeinfo C:` reports "Supports POSIX-style Unlink and Rename" on the test PC [MEASURED: test PC, build 26300, read-only fsutil query].

| Build | What a delete can use | Source |
|---|---|---|
| Windows 7 SP1 to Windows 10 1703 | Legacy `FileDispositionInfo` only | [INFERENCE: class 64 is documented from 1709] |
| 1709 (16299) and 1803 (17134) | NT class 64 with DELETE and POSIX_SEMANTICS. Whether the Win32 class 21 works on these builds is unverified | [VERIFIED: https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/wdm/ne-wdm-_file_information_class] [ASSUMPTION: Win32 class 21] |
| 1809 (17763) and later | Adds IGNORE_READONLY_ATTRIBUTE | [community: Cygwin, above] |
| 1903 (18362) and later | `DeleteFileW` reported to use POSIX semantics by default on NTFS | [community: ITmedia, above; no primary source] |
| 26300 (26H2) | 0x13 and 0x17 behave as in section 10 | [MEASURED: E3, E6, E11, E20, E21] |

The simplest safe rule is the legacy delete below build 17763 (section 11.1). Which build first honours FORCE_IMAGE_SECTION_CHECK for data sections is not documented (see Open questions).

Note on the verification: it cited a Wine merge-request thread for "1809". That thread, read on 2026-12-14, names no Windows version. A Wine bug report, seen only through a search summary, says early Windows 10 builds failed the class and 1809 passed [community, not fetched]. Neither changes the rule above.

### 2.3 Sections: data views and images

A process can map a file into memory. The mapping is a section object. Once the file and mapping handles are closed, no handle is left. The view still keeps the file in use.

**Data views.** For a data view, the two kinds of delete behave differently. The legacy delete was refused with 5 [MEASURED: E5, E6].

A POSIX delete with flags 0x13 succeeded and the name vanished. The view still read its data [MEASURED: E5]. The holder in E6 had opened the file **without** `FILE_SHARE_DELETE`. It then closed its handles, kept a writable view and wrote to it after the delete. That write went into a file that no longer had a name, and was lost when the process ended [MEASURED: E6]. Share modes no longer protect a file once its handles are closed; only the section does.

With 0x17, which adds FORCE_IMAGE_SECTION_CHECK, the same delete was refused with 5. It was refused for both a read-only and a writable view [MEASURED: E6, E20]. A view plus an open handle without share delete blocked every delete with 32 [MEASURED: E5]. The verification re-run reproduced all of this on build 26300.

Both results are measured behaviour, not documented behaviour. Microsoft documents only that `STATUS_CANNOT_DELETE` means "either the file is read-only, or there is an existing mapped view to the file" [VERIFIED: https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/ntddk/ns-ntddk-_file_disposition_information_ex]. It does not say that a POSIX delete without FORCE_IMAGE_SECTION_CHECK skips that check, nor that the flag restores it for data views. The per-build gate in section 11.1 is therefore essential.

**Images.** A running EXE, a DLL loaded with `LoadLibrary` and a .NET assembly loaded with `Assembly.LoadFrom` all behaved the same way:

- The legacy delete, POSIX 0x13 and 0x17 and `DeleteFileW` all failed with 5 [MEASURED: E7].
- The file could be opened for DELETE, and a rename on the same volume succeeded [MEASURED: E7].
- After the rename, the moved file still could not be deleted until the process ended. `FileProcessIdsUsingFileInformation` still listed the process [MEASURED: E7].
- The assembly loaded with `LoadFrom` did not appear in `Process.Modules`, yet it was locked [MEASURED: E7].
- After the rename, `QueryFullProcessImageName` still reported the old path [MEASURED: E7].

The verification re-run confirmed the EXE and `LoadLibrary` cases on build 26300; it did not repeat the `LoadFrom` case.

### 2.4 Folders

- **Current directory.** A folder that is a process's current directory cannot be removed, renamed or opened for a POSIX delete (32) [MEASURED: E9]. Microsoft documents that the current directory is locked this way [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-setcurrentdirectory]. Raymond Chen describes the same problem for programs that leave their current directory on a folder someone wants to delete [VERIFIED: https://devblogs.microsoft.com/oldnewthing/20101109-00/?p=12323].
- **A folder above an open file.** A folder above a file that is open cannot be renamed (5). This held even when the file was opened with share mode 7 [MEASURED: E10]. The NT rename rules say the same: "A directory cannot be renamed if it or any of its subdirectories contains a file that has open handles" [VERIFIED: https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/ntifs/ns-ntifs-_file_rename_information].
- **The same page and share mode 7.** That page also says a file "cannot be renamed if it has any open handles". That was not true on build 26300 for handles that share delete: the rename succeeded [MEASURED: E4]. Fettle should trust the measurement plus a fallback, not that sentence.
- **Folder handles that do not share delete.** These block folder deletion like any file handle (32). Fettle's own `SafeFs.Hold` relies on this [MEASURED: E8, where a held folder could not be renamed from outside].

### 2.5 Files the kernel holds

Some files are held by the kernel or by system processes, not by programs Fettle could close. On the test PC:

- `pagefile.sys`, `swapfile.sys`, `hiberfil.sys` and `DumpStack.log.tmp` refused even an attributes-only open with 32. In Windows PowerShell 5.1, `Test-Path` returned False for all four, while `[IO.File]::Exists` returned True [MEASURED: E27]. Fettle's `path` detect uses `File.Exists`, so it is right today; any new code must not switch to `Test-Path`.
- The `SOFTWARE` hive, `NTUSER.DAT` and `UsrClass.dat` were held by System (PID 4) and Registry.
- `Application.evtx` was held by the `svchost` that runs EventLog.
- The newest WMI `.etl` was held by System.
- The Windows Search database was held by `SearchIndexer`.
- `ntdll.dll` was mapped by nearly every process.

[MEASURED: E18]

None of these can be freed by any user-mode technique short of a restart or a supported command. Fettle already uses supported commands for hibernation and the page file (`sto.hibernate.off`, `sto.hibernate.reduced`, `rep.pagefile`).

### 2.6 Scanners, the indexer and oplocks

Microsoft describes oplocks as the way "a content indexer or other scanner" learns that another program wants a file. The scanner can "close its handle and get out of the way ... and avoid causing sharing violations" [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/fileio/opportunistic-locks]. The Search indexer's `IOpLockStatus` reports whether its oplock is still held. The indexer releases the file when another program asks for an incompatible access mode [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/api/searchapi/nn-searchapi-ioplockstatus].

So a 32 from a scanner is usually brief. A single retry after a short pause is enough [INFERENCE: oplock breaks are synchronous with the conflicting open; antimalware filters that open files during on-access scans hold them only for the scan]. Fettle must never stop or exclude a scanner to delete a file.

### 2.7 Byte-range locks, read-only, delete-pending

- **Byte-range locks.** A byte-range lock (`LockFileEx`) makes reads and writes in the range fail with 33 (`ERROR_LOCK_VIOLATION`, 0x80070021). It does not stop a delete: a POSIX delete of a file locked this way succeeded [MEASURED: E13].
- **Read-only files.** A read-only file refuses the legacy delete and POSIX 0x3 and 0x7 with 5. POSIX 0x13 and 0x17 delete it [MEASURED: E11]. Fettle 1.5.2 clears the attribute through the handle first. If the delete then fails (an image, for example), the file is left without its read-only bit [INFERENCE: the attribute is set before the disposition in `SafeFs.Delete`, Fettle.ps1 around line 1196]. IGNORE_READONLY_ATTRIBUTE removes that side effect.
- **Delete-pending files.** A file someone else marked delete-pending cannot be opened (5) [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-createfilew]. In Windows PowerShell 5.1, `Test-Path` threw "Access is denied" on such a name instead of returning true or false [MEASURED: E2]. For kernel-held files it returns False although the file exists [MEASURED: E27]. Fettle's own checks should enumerate the folder or use `[IO.File]::Exists` and `[IO.Directory]::Exists`, never `Test-Path`, on names that may be held or delete-pending.

### 2.8 Lock inventory

"RM" means Restart Manager `RmGetList` with the file registered. "FPI" means `NtQueryInformationFile` class 47, `FileProcessIdsUsingFileInformation`. "Move aside" means a rename to another folder on the same volume. Fettle coverage is what 1.5.2 does today.

| Cause | Example seen in Fettle's folders | What fails | Legacy delete | POSIX 0x17 | Move aside | RM names it | FPI names it | Fettle 1.5.2 coverage | Evidence |
|---|---|---|---|---|---|---|---|---|---|
| Handle without FILE_SHARE_DELETE | App databases and `.tmp` files in `%TEMP%` (section 3) | Every open for DELETE: 32 | 32 | 32 | 32 | Yes (type 5 for a console child) | Yes | Reported with holders; `-CloseLockingApps` for windowed holders | [MEASURED: E1] |
| Handle with FILE_SHARE_DELETE | Logs and caches written by well-behaved apps | Nothing; name stays with legacy | Pending; name stays; folder 145 | Name gone; folder removable (which breaks the holder's next create there, 3); space freed on release | Works | Yes | Yes | Partial: delete-pending, then folder 145 | [MEASURED: E2, E3, E4, E12, E21] |
| Mapped data view, no handle left | Memory-mapped indexes and caches | Legacy disposition: 5 | 5 | 5 (refused, as wanted) | Works | Read-only view: **No** (0 holders). Writable view: Yes (type 5) | Yes | Reported as "in use"; no holder named for read-only views | [MEASURED: E5, E6, E22] |
| Image section (EXE running, DLL or assembly loaded) | Installers and plugins run from `%TEMP%` | Every disposition: 5 | 5 | 5 | Works; delete after exit | Yes | Yes | Reported; queued at restart only in admin-only paths | [MEASURED: E7] |
| Folder is a current directory | A console or installer started in a temp subfolder | Remove, rename, POSIX open: 32 | 32 | 32 | 32 | **No** by folder (`RmGetList` error 5); Yes once the PID that FPI found is registered | Yes (on the folder) | Folder left; no holder named | [MEASURED: E9, E23] |
| Open file below a folder | Any of the above | Rename of an ancestor: 5 | n/a | n/a | Ancestor cannot move | n/a | n/a | Not attempted (Fettle does not rename folders here) | [MEASURED: E10] |
| Byte-range lock | Databases | Reads and writes in range: 33 | Depends on share mode | Works | Works | Yes | Yes | As the share mode decides | [MEASURED: E13] |
| Read-only attribute | Extracted installer files | Legacy, 0x3, 0x7: 5 | Fettle clears the attribute first | Works without clearing | Works | n/a | n/a | Covered, with a side effect | [MEASURED: E11] |
| Kernel or system-process holder | Page file, hives, `.evtx`, active `.etl`, Search DB | Open: 32 even for attributes, or every delete | No | No | No | Sometimes (critical type) | Yes (System, Registry, EventLog `svchost`) | Deny zones and supported commands | [MEASURED: E18, E27] |
| Scanner or indexer, brief | Any file being scanned | 32 for a moment | Retry | Retry | Retry | Sometimes | Sometimes | No retry today | [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/fileio/opportunistic-locks] |

## 3. How often Fettle meets files in use

A read-only census on the test PC opened each file for attributes only. It asked FPI which processes use it, without opening any file for delete [MEASURED: E19].

| Folder | Fettle item | Files checked | In use | Holders | Note |
|---|---|---|---|---|---|
| `%TEMP%` (outside the experiment folder) | `sys.temp.user` | 1,638 | 16 | An AI assistant app's host: SQLite `.db`, `.db-wal`, `.db-shm`, `.log`; the same app: four `.tmp` (largest 10 MB); System (PID 4): one 2.7 MB `.tmp` and three small tool output files; OneDrive: one `.tmp` | App state databases are in use, not abandoned. The age threshold (`age: option`) skips most of them. |
| `%WINDIR%\Temp` | `sys.temp.windows` | 28 | 0 | none | |
| `%LOCALAPPDATA%\Microsoft\Windows\INetCache` | `sys.inetcache` | 6 | 0 | none | |
| `%WINDIR%\SoftwareDistribution\Download` | `wu.download` | 7 | 0 | none | The item stops `wuauserv` and `bits` anyway. |
| `%PROGRAMDATA%\Microsoft\Windows\WER` | `log.wer` | 8 | 0 | none | |
| `%WINDIR%\Logs` | `log.windowsupdate` (`%WINDIR%\Logs\WindowsUpdate` only); rest GAP by design | 160 | 0 | none | |
| `%WINDIR%\Prefetch` | `log.prefetch` | 501 | 0 | none | |
| `%LOCALAPPDATA%\Packages\*\TempState`, `AC\Temp`, `AC\INetCache` | `sys.temp.appx` | 33 | 5 | SearchHost 2, StartMenuExperienceHost 2, msedgewebview2 1 | Shell hosts that are in `FettleNeverClose`. |

The counts are one snapshot. The verification re-run, which skipped the research tools' own temp folders, found 14 of 682 files in use in `%TEMP%`, held by the same kinds of program (an AI assistant app and its host, OneDrive, the OneDrive standalone updater, System). It found none in `%WINDIR%\Temp`, `%WINDIR%\SoftwareDistribution\Download`, the WER folder, `%WINDIR%\Prefetch` or INetCache. It did not recheck the Store app temp folders.

The lesson is plain. On a normal PC, files in use are few. They are mostly live state of running programs: databases, their write-ahead logs and shared-memory files. Removing those would break the program or lose its data.

None of the 21 in-use files was a loaded image. The case "move aside" solves is real but uncommon in these folders [INFERENCE: one PC, one moment; the VM matrix in section 11.9 should repeat the census during an installer run].

## 4. Finding the holders

| Technique | What it sees | What it misses | Rights | Risks and costs | PS 5.1 / C# 5 | Fettle coverage |
|---|---|---|---|---|---|---|
| Restart Manager (`RmStartSession`, `RmRegisterResources`, `RmGetList`) | Processes and services using registered files, with an app type: 1 and 2 windowed, 3 service, 4 Explorer, 5 console, 1000 critical, 0 unknown [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/api/restartmanager/ne-restartmanager-rm_app_type] | Read-only mapped views with no handle (0 holders), folders that are a current directory (`RmGetList` error 5) [MEASURED: E5, E9, E22]. It does name writable views with no handle (type 5) [MEASURED: E22]. Both missed holders are found once their PID and start time are registered instead of the file [MEASURED: E23] | None for the user's own files; each registration writes to the registry [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/api/restartmanager/nf-restartmanager-rmregisterresources]; at most 64 sessions per user session [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/api/restartmanager/nf-restartmanager-rmstartsession] | Application log events 10000 and 10001 per session (REFERENCE section 7), seen on the test PC | Built (`Fettle.Locks`) | Built, always on, 200 files per item |
| `NtQueryInformationFile`, class 47 `FileProcessIdsUsingFileInformation` | PIDs of every process using the file, including mapped views, images and folders used as a current directory [MEASURED: E1, E5, E7, E9] | Names and app types (only PIDs); whether a holder shares delete | `FILE_READ_ATTRIBUTES` on the file; no process access. Works through the handle `SafeFs.Delete` already holds, and then lists only the other processes, not Fettle's own [MEASURED: E24] | Documented as "reserved for system use", present since Vista [VERIFIED: https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/wdm/ne-wdm-_file_information_class]; returns access denied on delete-pending files [MEASURED: E2] | Measured working via `Add-Type` | **GAP** |
| `IFileIsInUse` through the running object table (ROT) | The program's own name for itself, how it uses the file, and whether it can close it or switch to its window; Explorer's "File In Use" dialog uses it [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/api/shobjidl_core/nn-shobjidl_core-ifileisinuse] | Every program that does not register the file. An entry registered without `ROTFLAGS_ALLOWANYCLIENT` works "only within its own security level", and that flag needs an explicit AppUserModelID [VERIFIED: same page]. An elevated process saw an empty ROT on the test PC [MEASURED: E26] | None | One COM call per file | Possible (COM interop) | **GAP** |
| `NtQuerySystemInformation` class 64 `SystemExtendedHandleInformation`, then duplicate and query each handle | Every handle in the system: 82,980 handles in 39 ms on the test PC; 40-byte entries on x64 [MEASURED: E14] | Sections with no handle; images | `PROCESS_DUP_HANDLE` on each holder; refused by protected processes. A process with that right "can duplicate the pseudo handle" of the target and so gain "maximum access" to it [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/procthread/process-security-and-access-rights] | Queries through a duplicated handle can hang on synchronous pipes: a name query timed out after 2,014 ms [MEASURED: E14]. psutil abandons such worker threads rather than terminating them, because a thread stuck on a busy pipe cannot be killed cleanly [community: https://github.com/giampaolo/psutil/pull/2894, merged 2026-07-25; earlier https://github.com/giampaolo/psutil/pull/2190, closed]. Since Windows 11 24H2, kernel addresses in these results are reported as visible only with SeDebugPrivilege [community: https://windows-internals.com/kaslr-leaks-restriction/] | Measured working | GAP (needed only for "Close handles") |
| Sysinternals `handle` | Same as above, from a kernel driver | Sections | Administrator [VERIFIED: https://learn.microsoft.com/en-us/sysinternals/downloads/handle] | Licence forbids publishing it for others to copy or transferring it [VERIFIED: https://learn.microsoft.com/en-us/sysinternals/license-terms]; not on PATH on the test PC | External only | Never bundle |
| `openfiles /query` | Remote opens through shares; local opens only after `openfiles /local on` and a restart, which "might slow down your system" [VERIFIED: https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/openfiles] | Everything local by default (`GlobalFlag` 0 on the test PC) | Administrator | Changing the global flag is a system setting | Possible | Never: changing the flag is out of scope |
| `Process.Modules` | Native DLLs in a process | Assemblies loaded with `LoadFrom` [MEASURED: E7] | Query and VM read | Throws across bitness | Yes | Not used; FPI is better |
| Process Explorer, PowerToys File Locksmith | GUI views of handles and DLLs; File Locksmith scans processes it can access and offers "End task" [VERIFIED: https://learn.microsoft.com/en-us/sysinternals/downloads/process-explorer] [VERIFIED: https://learn.microsoft.com/en-us/windows/powertoys/file-locksmith] | Other users' processes unless elevated (File Locksmith) | Varies | n/a | n/a | Reference only |

The best combination for Fettle is three steps:

1. FPI, through the handle SafeFs already holds, to learn that a file is in use and by which PIDs.
2. RM for those files, to get names and app types where RM can see them. For PIDs that FPI found and RM did not, register the PID and start time with RM instead of the file; RM then reports the program and its app type [MEASURED: E23].
3. Process data (start time, session, user, elevation, protection, critical flag) for each PID, to decide what may be done.

`IFileIsInUse` adds a program's own description and a polite close for programs that implement it. It is cheap but rarely useful, and an elevated Fettle sees only entries registered for any client (E26). Handle enumeration is needed only to close handles. Even then it can be limited to the PIDs that FPI named.

## 5. Removal techniques, safest first

| Rank | Technique | Solves | Cannot solve | What can go wrong | Rights | Telemetry | Verdict for Fettle | Fettle 1.5.2 coverage |
|---|---|---|---|---|---|---|---|---|
| 1 | Holder-aware POSIX delete with 0x17 | Holders that share delete; read-only files | Handles without share delete; sections | Space freed only on release [MEASURED: E12]. Removing the folder of a held file breaks the holder's next create there (3) [MEASURED: E21], so those folders are kept | None beyond delete access | Normal file delete | Adopt as the default delete | GAP (legacy delete) |
| 2 | Retry after a pause | Scanners and indexers | Real holders | Slower run | None | None | Adopt: one retry after 500 ms for 32 | GAP |
| 3 | Ask the program to close (Restart Manager) | Windowed programs that agree, including holders found only by FPI and registered by PID and start time [MEASURED: E23] | Services, consoles, declined requests | The program may prompt the user | None | RM events 10000 and 10001 | Keep ("Ask programs to close") and extend to FPI-found holders | Built (holders RM finds by file) |
| 4 | Ask through `IFileIsInUse::CloseFile` | Programs that registered the file in the ROT | Everything else; for an elevated Fettle, entries not registered for any client | The program may prompt the user | None | A COM call | Optional, inside "Ask programs to close"; low yield [MEASURED: E26] | GAP |
| 5 | Delete at restart (`MOVEFILE_DELAY_UNTIL_REBOOT`) | Everything a restart releases | Files recreated at boot | Redirect through a planted junction in user-writable paths. Windows then reports a restart as pending, which some installers check | Administrators or LocalSystem [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-movefileexw] | Registry write to `PendingFileRenameOperations` | Keep ("Delete at restart"), admin-only paths only | Built, admin-only paths |
| 6 | Move aside into a held pending folder, delete later | Images, mapped views; frees the name and the folder | Handles without share delete | The program may look for the file again by its old name | DELETE on the file; traverse and read attributes on the held pending folder; same volume | Rename (Sysmon has no rename event) | Adopt ("Move aside"); unattended runs move only program images | GAP |
| 7 | Stop and restart a service | Files a service holds | Services that refuse to stop; protected services | Features stop for a while; dependents stop too; harm while an installation or servicing is in progress | Administrator | Service events, EDR service telemetry | Extend carefully ("Stop services") | Built per catalog item |
| 8 | End the program | Everything that program held | Protected and critical processes | Unsaved work lost; data files half-written; a broken installation if the program was an installer | Same user, same session; Fettle refuses elevated targets | Sysmon 5 and 10 (`0x1`) | Adopt with guardrails ("End programs") | Partly built (closeApps, Explorer, OneDrive kills) |
| 9 | Close the handle inside the program (`DuplicateHandle` with `DUPLICATE_CLOSE_SOURCE`) | Plain open handles | Sections: mapped views, images | Silent corruption through handle reuse [MEASURED: E15]; a crash in programs with strict handle checks [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/api/winnt/ns-winnt-process_mitigation_strict_handle_check_policy] | `PROCESS_DUP_HANDLE`, which in effect grants full access to the target; refused by protected processes | Sysmon 10 (`0x40`) | Expert only, last ("Close handles"), outside the default build | Refused (REFERENCE section 6) |
| 10 | Remote `FreeLibrary`, or unmapping a view in another process (`UnmapViewOfFile2`) | Loaded DLLs, views | Running EXEs | Crashes when code or data is used after unload | `FreeLibrary`: thread creation in the target. Unmapping: only a process handle; no code in the target [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/api/memoryapi/nf-memoryapi-unmapviewoffile2] | Remote thread: Sysmon 8. Unmapping: process-tampering telemetry [INFERENCE]. Both are process injection, T1055 | Refuse | Refused |
| 11 | Native program at boot (`BootExecute`) | Everything | n/a | A bad entry stops boot | Administrator; registry deny zone | Registry writes to Session Manager | Refuse | Refused (deny list) |
| 12 | Offline deletion from WinRE | Everything | n/a | Wrong drive letters; BitLocker key needed | Physical access | None in the OS logs | Document as manual only | Not offered |
| 13 | Kernel unlock driver | Everything | n/a | Driver vulnerabilities; blocklist; HVCI | Driver installation | Sysmon 6, service install | Refuse | Refused |

### 5.1 Holder-aware POSIX delete (the default)

It works through the handle SafeFs already opened and checked, so the junction protection is unchanged. With 0x17:

- **Holders that share delete.** The name goes at once. The holder keeps reading and writing its now-nameless file. The folder above could be removed while the file is still held [MEASURED: E3, E20], but that breaks the holder's next create in it [MEASURED: E21].
- **Mapped data views and images.** These are refused with 5, as the legacy delete refuses them [MEASURED: E6, E7, E20]. This keeps the legacy consent rule: a program that maps a file has not agreed to its deletion.
- **Read-only files.** They go without the attribute being changed first [MEASURED: E11].
- **Folders.** An empty folder is deleted; a non-empty folder gives 145 [MEASURED: E20].

**The holder rule.** Before each delete, Fettle queries FPI through the handle it already holds. That query lists only other processes, not Fettle's own [MEASURED: E24].

- When FPI lists another PID for a file, Fettle still deletes it with 0x17, which is what the holder allowed by sharing delete. It then keeps every folder from that file up to the item's root for the rest of the run. This matches 1.5, where the legacy delete left the folder (145); the difference is only that the name goes at once.
- When FPI lists another PID for a folder (for example a current directory), the folder is kept.
- When FPI fails (for example on a file system that does not support it), Fettle treats the file as held.
- A later run removes the kept folders once nothing holds them.

There is a small race: a program can open a file with share delete between the FPI query and the delete, because SafeFs opens with full sharing. It is the same race the legacy delete has, and the result is the same: the holder keeps an unnamed file [INFERENCE].

The one behaviour change users will notice: space is freed only when the holder closes. In E12, a 512 MB file freed 0 MB while held and 512 MB about two seconds after the holder ended [MEASURED: E12; the verification re-run reproduced it with 256 MB]. To report this honestly, bytes of files FPI showed as held are reported as "freed when <program> closes" instead of "freed".

**Fallbacks.**

- Below build 17763 Fettle uses the legacy disposition only, as 1.5 does. That avoids the unverified Win32 class 21 on 1709 and 1803 (section 2.2).
- Where 0x17 returns 87 (invalid parameter), 50 (not supported) or 1 (invalid function), the file system lacks the flags. Fettle falls back to the legacy disposition, after clearing read-only through the handle.
- Never fall back on 5. A 5 means a section or a permission, and the legacy delete would refuse it too.
- A second safe pattern was also measured: the legacy disposition first, then POSIX 0x13 on the same handle, only if the legacy step succeeded. It frees the name for share-delete holders and refuses mapped files [MEASURED: E6]. It is a fallback for builds where FORCE_IMAGE_SECTION_CHECK turns out to be ignored.

FAT32, exFAT, ReFS and network drives were not measured (Open questions).

### 5.2 Retry once

One retry after 500 ms for 32 lets an oplock-holding scanner step aside [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/fileio/opportunistic-locks]. Do it once per file and at most 200 files per item, so a folder full of truly held files does not stall the run [INFERENCE].

### 5.3 Ask the program to close ("Ask programs to close")

The mechanism is unchanged from 1.5. `RmShutdown` without `RmForceShutdown` lets a program decline [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/rstmgr/guidelines-for-applications]. Only windowed programs are asked. Services are not asked: Restart Manager ends a service's process even when the stop fails [community, vendor blog: https://www.crowdstrike.com/en-us/blog/windows-restart-manager-part-1/]. Consoles are not asked either, because they get Ctrl+C [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/rstmgr/guidelines-for-applications].

**New input: FPI-found holders.** FPI names holders that RM cannot find by file: read-only mapped views and current directories. RM still accepts those processes when they are registered by `RM_UNIQUE_PROCESS` (PID and start time), which is how 1.5 already registers every holder it asks (REFERENCE section 9.7). In E23, a windowed test holder that RM could not find by file (0 holders for its view, error 5 for its current directory) was reported as type 1 once its PID was registered. `RmShutdown` without force then closed it (its WinForms close reason was `WindowsShutDown`), and its folder could be removed [MEASURED: E23]. So "Ask programs to close" should offer FPI-found holders with windows the same polite request, after the same checks. That reduces how often the riskier options are needed.

The first version of this document said RM could not shut down a process it had not reported. That inference was wrong and is withdrawn.

**`IFileIsInUse`.** A program that implements it registers the open file in the running object table; Explorer's "File In Use" dialog finds it there and can ask it to close the file [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/api/shobjidl_core/nn-shobjidl_core-ifileisinuse]. Fettle can do the same before Restart Manager: look up a file moniker for the path, and if an entry exists, show `GetAppName` and call `CloseFile` when `GetCapabilities` reports that the program can close it. The yield is low. Registrations without `ROTFLAGS_ALLOWANYCLIENT` work only within the program's own security level, and that flag needs an explicit AppUserModelID [VERIFIED: same page]. An elevated process on the test PC saw no ROT entries at all [MEASURED: E26]. Treat it as an optional first step inside "Ask programs to close", mainly for unelevated runs.

### 5.4 Delete at restart ("Delete at restart")

This is unchanged from 1.5. Windows records each entry in `PendingFileRenameOperations` and runs it after AUTOCHK. Folders are deleted only if empty [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-movefileexw]. Sysinternals' `movefile` and `pendmoves` do the same from the command line [VERIFIED: https://learn.microsoft.com/en-us/sysinternals/downloads/pendmoves].

The junction risk in user-writable folders is why 1.5 refuses them, and never queues anything under `C:\Users` (REFERENCE section 9.7). "Move aside" does not change that:

- Files moved into the per-user pending folder (`%LOCALAPPDATA%\Fettle\Pending`) are never queued. That folder is under `C:\Users`, and the user controls every folder above it. Resetting the moved file's owner and DACL would not help: the user could rename `%LOCALAPPDATA%\Fettle` and plant a junction before the restart. The next run's sweep deletes those files instead.
- A file moved into the machine pending folder (`%PROGRAMDATA%\Fettle\Pending`) may be queued only when that folder passes the verification in section 5.5 and the file itself passes 1.5's gate unchanged. Fettle never rewrites a file's owner or DACL to make it pass. That would need `WRITE_OWNER` and `WRITE_DAC` on a handle that `SafeFs.Delete` does not open, and reopening by path would bring back a race. A file that fails the gate (for example one a standard user owns, from `%WINDIR%\Temp`) waits for the next run's sweep.

The first version of this document proposed moving files from user-writable roots into a protected folder, resetting their owner and DACL, and queueing them. That route contradicted 1.5's gate and is withdrawn.

### 5.5 Move aside into a held pending folder ("Move aside")

**What was measured.**

- Renaming within the volume works for:
  - images [MEASURED: E7, E24]
  - mapped views [MEASURED: E5]
  - share-delete holders [MEASURED: E4, E24]
- The original name is free at once, and the folder the file came from could then be removed. The program keeps running [MEASURED: E7, E8, E24].
- After the program ended, the moved file was deleted with POSIX 0x13 [MEASURED: E7, E8].

Share-delete holders do not need moving: the default delete already removes their names (5.1). "Move aside" is for images and mapped data views.

The holder rule of 5.1 applies here too. After moving a file whose holder still runs, Fettle keeps the folders it came from for the rest of the run, because the holder may create files there later (E21). What "Move aside" gains is that the item's root no longer contains the file, and the next run's sweep of the pending folder deletes it once the program has closed, whether or not that item runs again.

**How to move without a race.** Fettle must avoid a swap of the target folder between the check and the move.

1. Open the pending folder (the per-run subfolder, see the rules below) and hold it with `FILE_TRAVERSE | FILE_READ_ATTRIBUTES | SYNCHRONIZE`, share read and write but not delete, and `FILE_FLAG_BACKUP_SEMANTICS`. The NT rename page describes this narrow open ("traverse | read-attribute") for `RootDirectory`; the rename then opens the target relative to it with `FILE_WRITE_DATA | SYNCHRONIZE`, and the two opens do not conflict [VERIFIED: https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/ntifs/ns-ntifs-_file_rename_information]. While held this way, the folder could not be renamed or removed from outside (32) [MEASURED: E24]. The broader hold used in E8 (`FILE_LIST_DIRECTORY | FILE_ADD_FILE | FILE_TRAVERSE`) is not needed.
2. Check its final path with `GetFinalPathNameByHandle`, as `SafeFs.Hold` callers already do. It works on the narrow handle [MEASURED: E24].
3. Rename the file through the handle SafeFs opened and checked: `NtSetInformationFile(FileRenameInformation = 10)` with `RootDirectory` set to the held folder and a simple file name. The NT page documents exactly this form: "a relative file name ... the RootDirectory member contains a handle to the target directory" [VERIFIED: same page]. This worked for a running EXE and for a held data file through the narrow hold [MEASURED: E8, E24].

The Win32 `SetFileInformationByHandle(FileRenameInfo)` with the same root handle and a relative name returned 87, also for a plain file nobody held [MEASURED: E8, and the verification re-run]. This departs from Microsoft's Win32 page, which says `RootDirectory` "can be a handle to the directory relative to which the new name is resolved" when `FileName` is relative. The same page also lists "A path relative to the process's current directory" among the forms `FileName` can take [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/api/winbase/ns-winbase-file_rename_info, updated 2026-05-15]. Why the Win32 layer rejects the root handle is unknown; an earlier version of this document guessed that it resolves the name against the current directory first, which remains an [INFERENCE]. The Win32 call with a NULL root and a full path did work [MEASURED: E8], but it resolves the target by path again. So use the NT call, and add a lint rule against "simplifying" it to the Win32 call.

**Rules for the pending folder.**

| Rule | Why |
|---|---|
| Same volume only: `%LOCALAPPDATA%\Fettle\Pending` for the current user's roots, `%PROGRAMDATA%\Fettle\Pending` for machine roots; otherwise report "in use, on another drive" | Renames cannot cross volumes [VERIFIED: https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/ntifs/ns-ntifs-_file_rename_information] |
| Never for other users' profiles (`sys.temp.allusers` and any `allUsers` action): report their files in use instead | Their holders are other signed-in users' programs, which Fettle never acts on. Moving one user's files into another profile, or into a machine folder, crosses profiles |
| The machine folder is created with `SafeFs.CreateProtected` (owner Administrators; SYSTEM and Administrators only). When it already exists (`CreateProtected` returns 183), Fettle opens and holds it, then checks by handle that it is not a link, that its owner is Administrators or SYSTEM, and that only SYSTEM, Administrators and TrustedInstaller can write, add, delete or re-permission it, plus 1.5's parent-chain check. Any failure: refuse "Move aside" for machine roots this run and report it. Never repair or reuse a folder that fails | `%PROGRAMDATA%` lets standard users create folders (Users: write data and append data, and `CREATOR OWNER` gets full control of what they create) [MEASURED: test PC, build 26300, read-only `icacls %PROGRAMDATA%`], so someone could create `%PROGRAMDATA%\Fettle` first and keep control of it |
| Per-run and per-source subfolders: `<pending>\<run id>\<n>\<original name>`, where `<n>` is a number per original parent folder, recorded in the journal. Each subfolder is created by path, then held and checked by final path before any rename into it. Original names kept, no extension changes, `ReplaceIfExists` false | Two `setup.exe` from different temp subfolders must not collide; a mass rename with new extensions looks like ransomware [INFERENCE: ransomware heuristics watch for bulk extension changes] |
| Skip files with more than one hard link (`FILE_STANDARD_INFO.NumberOfLinks > 1`) | Moving one link frees nothing and surprises the other name's owner [INFERENCE] |
| Skip the whole folder when a holder's **main EXE** lives in it | A running installer or portable app expects its sibling files by path; moving or deleting them breaks it [INFERENCE: the image path stays the old one, E7] |
| Never move a file whose holder is in a never-touch list (section 8), is PID 4, Registry or Memory Compression, or is `msiexec`, `TiWorker` or `TrustedInstaller` | Kernel, system and servicing state |
| Never move databases and their companions: SQLite (`*.db`, `*.sqlite`, `*-wal`, `*-shm`, `*-journal`), ESE (`*.edb`, `*.jrs`, `*.chk`), LevelDB and IndexedDB folders (`LOCK`, `CURRENT`, `MANIFEST-*`, `LOG`, `LOG.old`, `*.log`, `*.ldb`), LMDB (`data.mdb`, `lock.mdb`, `*-lock`). Skip the whole folder when any of these is present | Seen in use in `%TEMP%` (section 3); a moved WAL loses data [INFERENCE]. LevelDB names [community: https://github.com/google/leveldb/blob/main/doc/impl.md]; LMDB default names [ASSUMPTION: the `-lock` suffix is documented for `MDB_NOSUBDIR`, the default `data.mdb` and `lock.mdb` names were not confirmed in a fetched source] |
| Unattended runs (`-Force`, scheduled) move only program images: the file must start with an `MZ` header whose `e_lfanew` points to `PE\0\0`, read through `ReOpenFile` on the handle SafeFs checked. Mapped data files need the window and its confirmation | A program that maps a data file has not agreed to its deletion (5.1); moving its cache or index makes it rebuild or lose state. `ReOpenFile` read the header of a running image and of a held data file [MEASURED: E24] |
| Cap: 200 files and 2 GB per run; the pending folder total is shown in the report and by `-Doctor` | A pending folder must not become a second temp folder |
| Next run: delete from the pending folders first, through SafeFs with the pending folder as root | Same junction checks as any other root |
| Restart queue: only from the verified machine folder, only for files that pass 1.5's gate as they are (5.4). Never from the per-user folder | The per-user folder is under `C:\Users`, which 1.5's gate refuses outright |
| `-Restore` moves files back by handle when the original name is still free, otherwise into the original folder as `<name> (restored)` | Undo must never overwrite |

**What can go wrong.**

- A program that reopens its file by name finds it gone. That happens with a legacy delete too, once the delete completes.
- A program that loads a sibling DLL later by path fails if that sibling was deleted.
- A program that maps a cache or index and reopens it later by name rebuilds it, or loses what it had not written back.

The second case is why the main-EXE folder rule exists. The third is why unattended runs move only images.

### 5.6 Stop and restart services ("Stop services")

1.5 stops the services a catalog item lists, then restarts them in a `finally` block (`Stop-FettleItemServices` and `Start-FettleServices`). Examples: `wu.download` stops `wuauserv` and `bits`; `rep.search` stops `WSearch`; `rep.fontcache` stops `FontCache`.

"Stop services" would add holders that FPI names and that are services, but only when all of these hold:

- the service accepts stop;
- it is not in a protected process (section 8);
- it is not RPC, DCOM, EventLog, Plug and Play, Power, BFE or the firewall;
- nothing else in its `svchost` is critical.

On the test PC, four `svchost` instances were critical. They hosted:

- BrokerInfrastructure, DcomLaunch, PlugPlay, Power and SystemEventsBroker
- RpcEptMapper and RpcSs
- CoreMessagingRegistrar
- BFE and mpssvc

[MEASURED: E17]

Shared hosts are the trap. A service listed by FPI may share a process with ten others [INFERENCE].

**Install and servicing guard.** Stopping services while Windows Installer or Windows servicing is working can leave an installation half done [INFERENCE: both depend on services such as `msiserver`, `TrustedInstaller`, `wuauserv`, `bits` and `CryptSvc`]. Before stopping any discovered service, Fettle checks, read-only:

- the `_MSIExecute` mutex, which is set "only while processing" the install, admin or advertise execute sequence tables [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/msi/-msiexecute-mutex]; Fettle opens `Global\_MSIExecute` for `SYNCHRONIZE` only, to see whether it exists [ASSUMPTION: the `Global\` name is the one in common use; the page names only `_MSIExecute`];
- whether the Windows Installer service runs (the same page: `dwControlsAccepted` from `QueryServiceStatusEx` is `SERVICE_ACCEPT_SHUTDOWN`);
- whether `TrustedInstaller` runs or a `TiWorker` process exists (servicing).

If any is true, "Stop services" is skipped for this run and the report says why. This will happen often on new or freshly updated PCs: on the test PC, three days after installation, `TrustedInstaller` and `TiWorker` were running at the time of the check, while the mutex was absent and `msiserver` was stopped [MEASURED: E26]. Catalog items that list their own services (such as `wu.download`) keep 1.5's behaviour; the guard applies to services Fettle discovers. Whether those catalog items should get the same guard is an open question (section 12).

Windows does not log a stop reliably. The System log on the test PC held only 7040 and 7045 among its latest 30 Service Control Manager events, and no 7036 [MEASURED: test PC, build 26300, read-only `Get-WinEvent`]. So Fettle's own journal and Application events are the record.

### 5.7 End programs ("End programs")

`TerminateProcess` releases every handle and section of that process. It is the only user-mode way to release a handle without share delete that does not risk silent corruption. The cost is unsaved work and possibly half-written files.

Microsoft's File Locksmith offers exactly this, as "End task" and `--kill` [VERIFIED: https://learn.microsoft.com/en-us/windows/powertoys/file-locksmith].

Fettle already ends programs in four places:

- `closeApps` items: `CloseMainWindow()`, a 2-second wait, then `Kill()` (Fettle.ps1 around line 5893)
- Explorer before the `explorer` items (around line 4194)
- `process` actions such as StartMenuExperienceHost (around line 4183)
- OneDrive before its uninstaller (around line 7967)

The closeApps kill runs only when `-CloseApps` is set; otherwise the item is skipped. Even so, the README's feature line "Never forces files open" (README.md line 87) is a general claim, and these kills already make it misleading. Its switch table (line 254) describes `-CloseLockingApps` correctly. "End programs" should become the single code path for all of these kills, with the same never-touch, elevation and install checks. The catalog's own `closeApps` and `process` actions keep their own consent (`-CloseApps` and the item selection, reviewed per item as section 8 says), so existing unattended runs behave as before; only holders discovered at run time need the "End programs" option and its confirmation.

Requirements for "End programs":

- The process is in Fettle's session and runs as the signed-in user.
- It is not elevated: its token has no elevation and its integrity level is not above medium. An elevated Fettle could otherwise end the user's own elevated installer; "same user" alone does not exclude it.
- It is identified by PID and start time, as `Fettle.Locks.Prepare` already does.
- It passes the never-touch rules in section 8.
- It is not `msiexec`, `TiWorker` or `TrustedInstaller`, nor a process started by one of them.
- No Windows Installer package is installing: the `_MSIExecute` check from 5.6 is clear. (Windows servicing alone does not block it, because servicing runs as SYSTEM and Fettle never ends SYSTEM processes [INFERENCE].)
- RM was asked first, for FPI-found holders too (5.3), and the program declined or has no window.
- The user confirmed this run, in the window, naming each program.

Non-MSI installers (for example a `setup.exe` from `%TEMP%`) do not set the mutex. Most elevate, so the elevation rule keeps them out; one that runs unelevated is named in the confirmation like any other program [INFERENCE].

### 5.8 Close handles inside other programs ("Close handles", expert)

`DuplicateHandle` with `DUPLICATE_CLOSE_SOURCE` closes the source handle "regardless of any error status returned" [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/api/handleapi/nf-handleapi-duplicatehandle]. It needs `PROCESS_DUP_HANDLE`, which protected processes do not grant. Microsoft warns that this right is worth more than it looks: a process with it "can duplicate the pseudo handle" of the target, which "creates a handle that has maximum access" to it [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/procthread/process-security-and-access-rights]. Fettle must treat a `PROCESS_DUP_HANDLE` handle as full access to the program.

**What was measured.**

- The remote close worked, and a POSIX delete then removed the file [MEASURED: E14].
- The danger was measured too. After the close, the child opened file B repeatedly until a new handle had the old value of A's handle, then wrote "MEANT-FOR-FILE-A" through its old handle for A. The write succeeded and landed in B; A stayed empty [MEASURED: E15]. Reuse came on the 6th open in the first run and on the 37th, 4th, 2nd, 2nd and 2nd in five verification runs. The test loops until the values match, so it forces the reuse; the point is that reuse comes within a few opens and the count varies from run to run. No reuse window is safe.

This is the failure Raymond Chen described [VERIFIED: https://learn.microsoft.com/en-us/previous-versions/technet-magazine/dd547078(v=msdn.10)]. Sysinternals warns that closing handles "can cause application or system instability" [VERIFIED: https://learn.microsoft.com/en-us/sysinternals/downloads/handle].

**Strict handle checks turn corruption into crashes.** A process can enable `PROCESS_MITIGATION_STRICT_HANDLE_CHECK_POLICY`. Microsoft says the process then "will receive a fatal error if it manipulates a handle that is not valid", and that the policy "cannot be turned off once it is turned on" [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-getprocessmitigationpolicy] [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/api/winnt/ns-winnt-process_mitigation_strict_handle_check_policy]. In such a program, a closed handle that is used before it is reused crashes the program; one that is reused first corrupts data as in E15. On the test PC, 114 of the 190 processes an elevated session could query had the policy permanently on. They included `svchost`, `dwm`, `sihost`, `RuntimeBroker`, `taskhostw`, `fontdrvhost`, `msedgewebview2`, `winlogon`, the Start and search shell hosts, and several Store and desktop apps [MEASURED: E25].

It also does not solve the memory case. A mapped view or image keeps the file in use after every handle is closed [MEASURED: E5, E7].

**Design, if built.**

- Expert only. Never in a preset, never in `-Force` or scheduled runs, never from a catalog.
- Not in the default build. The code that enumerates the system handle table and closes handles in other processes ships, if at all, in a separate expert build. Embedding it in the single script every user runs may trigger AMSI or Defender for users who never enable it [INFERENCE: AMSI scans PowerShell script content, including the C# source that `Add-Type` compiles]. The VM matrix scans each build with Defender (11.9).
- A typed confirmation in the window, each run.
- Only for handles to regular files found among the PIDs FPI named, in the same session and user, after "End programs" was offered for that program and declined.
- Refused for a program with strict handle checks on (`GetProcessMitigationPolicy`, `ProcessStrictHandleCheckPolicy`, which needs `PROCESS_QUERY_INFORMATION` and Windows 8 or later [VERIFIED: GetProcessMitigationPolicy page above]). Refused on Windows 7, where the policy cannot be read.
- Refused for elevated programs and while a Windows Installer package is installing (5.7).
- Every query through a duplicated handle runs on a worker thread with a timeout: the name query, and also the file-identity queries below, which are requests on the same file object and can block the same way. A timed-out thread is abandoned, never terminated, and a run stops using "Close handles" after 4 abandoned threads. psutil uses a 100 ms timeout and abandons the thread for the same reason [community: https://github.com/giampaolo/psutil/pull/2894]. Skip handles whose `GetFileType` is a pipe or a character device before any other query [INFERENCE: those are the types that hang; whether `GetFileType` itself can block was not measured].
- Match handles by file identity (volume serial number and file ID through the duplicated handle), not by name text [INFERENCE: avoids path-normalisation mismatches].
- Refused in a 32-bit process on 64-bit Windows [INFERENCE: the handle table entries hold 64-bit values].
- After closing, Fettle tells the user to restart that program before using it again, and journals the PID, handle value, file and time.

### 5.9 What the remaining rows mean

- **Remote `FreeLibrary` or unmap.** LockHunter says it can unload DLLs [vendor claim: https://lockhunter.com/]. Neither needs code planted in the target, but both reach into it:
  - `FreeLibrary` from outside means a remote thread that starts at `FreeLibrary` (`CreateRemoteThread`, Sysmon event 8).
  - `UnmapViewOfFile2` (Windows 10 1703 and later) takes "a handle to the process from which the section will be unmapped" [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/api/memoryapi/nf-memoryapi-unmapviewoffile2]. It needs only a process handle with address-space rights [INFERENCE: `PROCESS_VM_OPERATION` is "required to perform an operation on the address space of a process", https://learn.microsoft.com/en-us/windows/win32/procthread/process-security-and-access-rights]. Unmapping memory in another process is the step that process hollowing uses: ATT&CK names `ZwUnmapViewOfSection` and `NtUnmapViewOfSection` [VERIFIED: https://attack.mitre.org/techniques/T1055/012/]. Expect process-tampering telemetry from EDR products [INFERENCE].

  Both are remote thread creation or cross-process memory tampering, which defenders treat as process injection (T1055) [VERIFIED: https://attack.mitre.org/techniques/T1055/]. The T1055.001 page describes `LoadLibrary`-based injection through a remote thread and does not mention `FreeLibrary` or unmapping [VERIFIED: https://attack.mitre.org/techniques/T1055/001/]. Code still using the unloaded DLL or unmapped view crashes. Refuse.
- **`BootExecute`.** Session Manager runs native programs listed there before Windows starts. Writing it is a startup-program registry write that Fettle's deny list refuses (REFERENCE section 3). Refuse.
- **WinRE.** Windows RE runs tools outside the installed Windows, so nothing holds files. Most tools there run without an administrator password, but on Windows 11 "encrypted files won't be accessible unless the user has the key to decrypt the volume" [VERIFIED: https://learn.microsoft.com/en-us/windows-hardware/manufacture/desktop/windows-recovery-environment--windows-re--technical-reference]. Drive letters differ, Fettle's checks do not run, and a mistake there cannot be undone. Document it as a manual procedure for experts. Never automate it.
- **Kernel drivers.**
  - New kernel drivers must be signed through Microsoft's dev portal from Windows 10 1607, with exceptions [VERIFIED: https://learn.microsoft.com/en-us/windows-hardware/drivers/install/kernel-mode-code-signing-policy--windows-vista-and-later-].
  - Microsoft's vulnerable driver blocklist is on by default since the Windows 11 2022 update, and is enforced with memory integrity, Smart App Control or S mode [VERIFIED: https://learn.microsoft.com/en-us/windows/security/application-security/application-control/app-control-for-business/design/microsoft-recommended-driver-block-rules].
  - The same page also recommends the attack surface reduction rule "Block abuse of exploited vulnerable signed drivers", which stops a vulnerable driver from being written to disk but not one already present from loading [VERIFIED: same page].
  - The test PC had memory integrity off, `VulnerableDriverBlocklistEnable` 1 and Smart App Control in evaluation mode (2) [MEASURED: test PC, build 26300, read-only `reg query` of `HKLM\SYSTEM\CurrentControlSet\Control\CI\Config` and `...\CI\Policy`, and `Win32_DeviceGuard`; verification re-run].
  - A tool that loads its own driver is a different product with a different risk. Refuse.

## 6. What existing unlock tools do

| Tool | Licence | Finds holders by | Removes by | Risk notes | Evidence |
|---|---|---|---|---|---|
| LockHunter | Freeware, proprietary [ASSUMPTION: from the vendor site's download terms, not checked in detail] | Its own scan | Unloading DLLs, killing the locking process, deleting to the Recycle Bin, deleting at restart; Windows 11, 10, 8.1, 7 | DLL unload means a remote thread in the target (5.9); killing loses work | [vendor claim: https://lockhunter.com/] |
| Unlocker (Cedrick Collomb) | Freeware, proprietary [ASSUMPTION] | A kernel driver service (`UnlockerDriver5`) | Closing handles, unloading DLLs, killing processes; delete, rename, move [ASSUMPTION: widely described; the sources at right cover only the driver service and the bundling] | Installers were bundled with adware, which Trend Micro detects | [vendor: https://trendmicro.com/vinfo/us/threat-encyclopedia/malware/adware.win32.adon.a] [community: https://www.freefixer.com/library/file/unlockerdriver5.sys-28070/] |
| IObit Unlocker | Freeware, proprietary [ASSUMPTION] | Its driver, device `\\.\IOBitUnlockerDevice` | IOCTLs to unlock, delete, rename, move and copy, and to kill holders | In IOBit Unlocker 1.1.2, any low-privileged user could use IOCTL 0x222124 of the driver. CVE-2020-14974: unlock a file and kill the processes holding it, even SYSTEM ones. CVE-2020-14975: delete, move or copy arbitrary files. LOLDrivers lists the driver as a "Confirmed vulnerable driver from Microsoft Block List"; Microsoft's blocklist itself is a Download Center file and was not checked | [community: https://theevilbit.github.io/posts/iobit_unlocker_lpe] [VERIFIED: https://cveawg.mitre.org/api/cve/CVE-2020-14974] [VERIFIED: https://cveawg.mitre.org/api/cve/CVE-2020-14975] [community: https://www.loldrivers.io/drivers/e368efc7-cf69-47ae-8204-f69dac000b22/] |
| Process Explorer | Sysinternals licence (no redistribution) | Handle and DLL views, search | Close handle and kill process from its menus [ASSUMPTION: from the tool's menus; the download page describes only the views and search] | Same handle-reuse risk | [VERIFIED: https://learn.microsoft.com/en-us/sysinternals/downloads/process-explorer] [VERIFIED: https://learn.microsoft.com/en-us/sysinternals/license-terms] |
| Sysinternals `handle` | Sysinternals licence | Driver-backed handle listing; administrator | `-c <handle> -p <pid>`, with the instability warning | As above | [VERIFIED: https://learn.microsoft.com/en-us/sysinternals/downloads/handle] |
| Sysinternals `movefile`, `pendmoves` | Sysinternals licence | n/a | Queue and list restart moves and deletes | Same as `MoveFileEx` | [VERIFIED: https://learn.microsoft.com/en-us/sysinternals/downloads/pendmoves] |
| `openfiles` | Part of Windows | Shares; local only with the global flag and a restart | `/disconnect` for files opened through shares | Global flag costs performance | [VERIFIED: https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/openfiles] |
| PowerToys File Locksmith | MIT (PowerToys) | Scans the processes it can access; elevate to see all | "End task"; on the command line `--kill`, `--wait`, `--timeout` and `--json`. No handle closing is described | Ending tasks loses work | [VERIFIED: https://learn.microsoft.com/en-us/windows/powertoys/file-locksmith] [ASSUMPTION: licence from the PowerToys repository, not rechecked here] |

The pattern is clear:

- The vendor-neutral tools (File Locksmith, Restart Manager, Explorer's `IFileIsInUse` dialog) end or ask; they do not reach inside processes.
- The tools that reach inside processes rely on drivers, remote threads or handle duplication.

Fettle should copy no code from any of them. The facts above come from their public pages.

## 7. How Defender and EDR products see each technique

Sysmon's events used here are:

- 1 (process create)
- 5 (process terminated)
- 6 (driver loaded)
- 8 (CreateRemoteThread)
- 10 (ProcessAccess, with `GrantedAccess`)
- 13 (registry value set)
- 23 and 26 (file delete)

Sysmon has no rename event [VERIFIED: https://learn.microsoft.com/en-us/sysinternals/downloads/sysmon]. The access masks come from the process rights page [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/procthread/process-security-and-access-rights]:

- `PROCESS_TERMINATE` = 0x1
- `PROCESS_DUP_HANDLE` = 0x40
- `PROCESS_QUERY_LIMITED_INFORMATION` = 0x1000

| Technique | What a sensor sees | ATT&CK | Likely verdict |
|---|---|---|---|
| POSIX or legacy delete | Sysmon 23 or 26 where configured | T1070.004 ("Indicator Removal: File Deletion") only when the files are logs or artefacts (already noted per item in REFERENCE section 7) [VERIFIED: https://attack.mitre.org/techniques/T1070/004/] | Normal |
| FPI and RM queries | No process access; RM events 10000 and 10001 | none | Normal |
| `IFileIsInUse` | A COM call into the program that registered the file; no process access | none | Normal |
| Move aside | No Sysmon event; minifilter-based EDRs see renames | none | Normal at Fettle's caps [INFERENCE: bulk renames with new extensions are what ransomware heuristics watch, so keep names] |
| Delete at restart | Sysmon 13 on `PendingFileRenameOperations` | Already in REFERENCE section 7 | Explainable |
| Stop a service | Service state change; no 7036 in the test PC's recent System log [MEASURED] | T1489 "Service Stop", which covers stopping services "to render those services unavailable" and to reach the data they hold [VERIFIED: https://attack.mitre.org/techniques/T1489/] | Explainable when catalog-listed; suspicious for security services (refused anyway) |
| End a program | Sysmon 10 with `0x1`, then Sysmon 5; Security 4689 only when process termination auditing is on, which it was not on the test PC [MEASURED: `auditpol`] | T1685 "Disable or Modify Tools" if the target were a security tool; it lists "killing processes" and "stopping specific services". The old ID T1562.001 now redirects there [VERIFIED: https://attack.mitre.org/techniques/T1685/, checked 2026-12-14] | Normal for user apps; protected processes refuse |
| Enumerate and close handles | `NtQuerySystemInformation` handle table read; Sysmon 10 with `0x40` on each holder | `0x40` access to `lsass` is a common credential-theft detection [INFERENCE] | Suspicious if it ever touched `lsass`; never allow it |
| Remote `FreeLibrary` | Sysmon 8 (a remote thread starting at `FreeLibrary`), then 10 with thread rights | T1055 "Process Injection" [VERIFIED: https://attack.mitre.org/techniques/T1055/] | Alerts |
| Cross-process unmapping (`UnmapViewOfFile2`) | Sysmon 10 with address-space rights; process-tampering telemetry in EDR products [INFERENCE] | The unmapping step of T1055.012 "Process Hollowing" [VERIFIED: https://attack.mitre.org/techniques/T1055/012/] | Alerts [INFERENCE] |
| Kernel unlock driver | Sysmon 6, a new kernel service | T1068 "Exploitation for Privilege Escalation", which names "Bring Your Own Vulnerable Driver" [VERIFIED: https://attack.mitre.org/techniques/T1068/] | Blocked by the blocklist where enforced; alerts |

On the test PC, Defender (`WinDefend`) was running, Defender for Endpoint (`Sense`) was stopped and Sysmon was not installed [MEASURED: read-only `Get-Service`]. No alert was raised by any experiment, but none touched a process Fettle did not start.

## 8. Processes Fettle must never touch

The rule should be by property first and by name second. Fettle refuses a process when **any** of these is true:

- its PID is 0 or 4;
- it is PP or PPL (`NtQueryInformationProcess` class 61, `PS_PROTECTION`). Microsoft also documents a Win32 route, `PROCESS_PROTECTION_LEVEL_INFORMATION` [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/ns-processthreadsapi-process_protection_level_information];
- `IsProcessCritical` says so [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-isprocesscritical], which needs Windows 8.1;
- it cannot be opened with `PROCESS_QUERY_INFORMATION`. Protected processes refuse that right [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/procthread/process-security-and-access-rights]. This is the property rule on Windows 7 and 8.0, where class 61 is not available [INFERENCE: protected services for antimalware, and so the PPL levels class 61 reports, arrived in Windows 8.1, https://learn.microsoft.com/en-us/windows/win32/services/protecting-anti-malware-services-]; there the name list covers critical processes;
- it is in another session or runs as another user;
- it is elevated, for "End programs" and "Close handles" (5.7);
- it is in Fettle's own process lineage;
- its name is on the list below.

Even administrators cannot stop protected antimalware services [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/services/protecting-anti-malware-services-]. Ending a critical process stops Windows with bug check 0xEF. That page lists csrss, wininit, logonui, smss, services, conhost and winlogon as built-in critical services [VERIFIED: https://learn.microsoft.com/en-us/windows-hardware/drivers/debugger/bug-check-0xef--critical-process-died]; all are in `FettleNeverClose`.

| Process | Why | Measured on the test PC (E16, E17) | In `FettleNeverClose` |
|---|---|---|---|
| System (4), Registry, Memory Compression, Idle (0) | Kernel | PP WinSystem; Idle cannot be opened (87) | No (add the PID and protection rule) |
| smss, csrss, wininit, services | Session and service control; bug check 0xEF | PPL WinTcb; critical | Yes |
| lsass | Credentials | PPL Lsa; not flagged critical | Yes |
| winlogon, logonui | Sign-in | Not flagged critical; listed in the 0xEF documentation | Yes |
| svchost (all) | Shared service hosts; four were critical | Critical: DcomLaunch group, RpcSs group, CoreMessagingRegistrar, BFE and mpssvc; PPL Windows: AppIDSvc, AppXSvc, ClipSVC, DoSvc, wscsvc | Yes |
| MsMpEng, NisSrv, MpDefenderCoreService, DefenderSessionHelper, DefenderAiPlatformHost, MsSense | Defender | PPL Antimalware (MsSense not running) | Partly: `msmpeng`, `nissrv`, `mssense` only (Fettle.ps1 lines 2985 to 2991). **GAP**: the other three. Small impact today: 1.5 refuses by Restart Manager type first, and these are service or session helpers the protection rule catches. The names still matter for any path that relies on the list |
| SecurityHealthService, SecurityHealthSystray | Windows Security | PPL Windows (service) | Yes |
| dwm, fontdrvhost, audiodg, conhost, ctfmon, sihost, explorer, StartMenuExperienceHost, SearchHost, ShellExperienceHost, TextInputHost, RuntimeBroker, taskhostw, dllhost, WUDFHost, LockApp, userinit, ApplicationFrameHost, smartscreen | Desktop, shell, input, drivers | Not protected | Yes |
| Third-party antivirus and EDR | Self-protection | Usually PPL Antimalware through ELAM [INFERENCE] | Covered by the protection rule |
| powershell, pwsh, cmd, Windows Terminal, OpenConsole | Fettle's own host and the user's shells | n/a | Yes |

The catalog's own `process` and `closeApps` actions (Explorer, StartMenuExperienceHost, browsers, Teams, OneDrive) are reviewed per item. The never-touch list governs holders Fettle discovers at run time. REFERENCE should state that distinction.

## 9. Files Fettle must never force

| File or folder | Holder seen | Rule |
|---|---|---|
| `pagefile.sys`, `swapfile.sys`, `hiberfil.sys`, `DumpStack.log.tmp` | Kernel (attributes-only open: 32; `Test-Path` says False) | Only through supported commands (`rep.pagefile`, `sto.hibernate.*`) |
| Registry hives (`%WINDIR%\System32\config`, `NTUSER.DAT`, `UsrClass.dat`) | System, Registry | Deny zone and profile-root rules |
| Event logs (`%WINDIR%\System32\winevt\Logs\*.evtx`) | EventLog `svchost` | Deny zone (System32) |
| Active `.etl` traces | System | Leave any `.etl` with a holder |
| Windows Search database | SearchIndexer | Only `rep.search`, which stops `WSearch` first |
| Defender, Crypto, `System Volume Information`, `Recovery` | Defender and system | Deny zones |
| SRUM, Amcache, USN journal | System | REFERENCE section 6 |
| Live app databases and companions (SQLite, ESE, LevelDB and IndexedDB, LMDB; list in 5.5) | The app | Never moved aside, never "Close handles" |
| Files of installations in progress (holder `msiexec`, `TiWorker`, `TrustedInstaller`, or an elevated installer) | The installer | Never moved aside; holders never ended or stopped (5.6, 5.7) |
| Other users' profiles | Their programs | Reported only; no option acts on them |
| User data, OneDrive and cloud placeholders | n/a | Never, with any option |
| Fettle's own folder, log, journal and pending folder (except the pending sweep) | Fettle | Never |
| Anything an option would act on outside the item's root | n/a | SafeFs `IsUnder` check, unchanged |

## 10. Experiments

All experiments ran in Windows PowerShell 5.1, elevated, on build 26300. Helpers were compiled with `Add-Type` (C# 5). Holders were child processes compiled the same way. Files lived in a scratch folder under `%TEMP%`. "set:N" and "open:N" are Win32 errors from `SetFileInformationByHandle` and `CreateFile`.

| Id | Setup | Action | Result |
|---|---|---|---|
| E1 | Child holds a file open read/write with share 0, then 3 | Legacy delete, POSIX 0x13, `DeleteFileW`, rename | All 32. FPI lists the PID; RM reports 1 holder, type 5. After the child exits, POSIX delete works |
| E2 | Share 7 | Legacy delete | ok; name still listed; creating the same name: access denied; FPI on it: 5; removing the folder: 145; `Test-Path` throws. After exit the name goes |
| E3 | Share 7 | POSIX 0x3, 0x13 and `DeleteFileW` | Name gone at once; same name can be created; the folder can be removed while held; the child still writes and reads its data |
| E4 | Share 7 | `MoveFileEx` to another folder, same volume | ok; the child's later writes and reads work on the moved file |
| E5 | Child maps a read-only view (opened with share 7), closes file and mapping handles | Legacy; POSIX 0x3 and 0x13; `DeleteFileW`; rename | Legacy set:5; the others ok; the view still reads `65,66,67,68`. RM: 0 holders; FPI: the PID. With an extra share-3 handle: open:32 |
| E6 | Child opens with share 3, maps a **writable** view, closes its handles | Legacy; POSIX 0x13; legacy then 0x13 on one handle; 0x17 | Legacy set:5 and the child's later write is kept (`ZBCD`). POSIX 0x13 ok; the name is gone and the later write is lost. Legacy-then-POSIX: refused at the legacy step (5). 0x17: set:5 |
| E7 | Running copied EXE; DLL via `LoadLibrary`; assembly via `Assembly.LoadFrom` | Legacy, 0x13, `DeleteFileW`, rename | Deletes 5; rename ok; the moved file is still undeletable (set:5) until exit; FPI lists the PID; RM type 5; `LoadFrom` assembly absent from `Process.Modules`; `QueryFullProcessImageName` keeps the old path; after exit POSIX delete ok |
| E8 | Pending folder held open (share 3); running EXE, loaded DLL, share-3 file | Rename the held folder from outside; Win32 `FileRenameInfo` with a root handle; NT `FileRenameInformation` with a root handle; Win32 with a full path | Outside rename 32. Win32 with root: set:87. NT with root: ok. Win32 full path: ok. Share-3 file: open:32. After exit both moved files deleted with 0x13 |
| E9 | Child's current directory | `RemoveDirectory`, POSIX on the folder, rename; FPI and RM on the folder | 32, open:32, 32; FPI lists the PID; RM `RmGetList` error 5; after exit `RemoveDirectory` ok |
| E10 | File open with share 3 or 7 in a subfolder | Rename the subfolder | 5 in both cases |
| E11 | Read-only file, no holder | 0x3, 0x7, 0x13, 0x17, legacy, legacy-then-POSIX | 5, 5, ok, ok, 5, 5 |
| E12 | 512 MB file, child holds it with share 7 | POSIX 0x13; free space before, after, and after the child exits | Name gone; free space +0 MB while held; +512 MB two seconds after exit. Verification re-run with 256 MB: +0.0 MB while held, +256.0 MB three seconds after exit |
| E13 | Child holds with share 7 and locks bytes 0 to 99 | Read bytes 0 to 9; POSIX 0x13 | Read: 0x80070021 (33); delete ok |
| E14 | Child holds a file | `NtQuerySystemInformation` class 64; duplicate and name each handle; pipe test | 82,980 handles, 208 in the child, 39 ms; kernel addresses visible in this elevated process; target handle found (type index 42, access 0x12019F); remote close ok, then POSIX delete ok. A name query on a pipe that another thread was reading timed out after 2,014 ms |
| E15 | Child holds A; after a signal opens B up to 4,096 times until the handle value matches A's, then writes through its old A handle | Remote `DUPLICATE_CLOSE_SOURCE` on A | Reuse on the 6th open; the write "MEANT-FOR-FILE-A" succeeded into B; A empty. (A first version that opened B once got a different value and its write failed with error 6.) Verification re-runs: reuse on opens 37, 4, 2, 2 and 2, and the misdirected write succeeded each time. The loop forces the reuse, so only "within a few opens" is a finding, not a count |
| E16 | Every process | `NtQueryInformationProcess` class 61 with query-limited access (read-only) | Protected processes under 15 different names (PP: System, Registry, Memory Compression; PPL: the rest), listed in section 8 |
| E17 | Every process | `IsProcessCritical` (read-only) | csrss, services, smss, wininit and four `svchost` hosts critical; lsass and winlogon not flagged |
| E18 | System files | Attributes-only open and FPI (read-only) | Section 2.5 |
| E19 | Fettle's cleanable folders | Attributes-only open and FPI for each file, 90 s cap per folder (read-only) | Section 3 |
| E20 | Folders and 0x17 | Held share-7 file in a subfolder; 0x17 on the file, then remove the subfolder; empty and non-empty folders | File ok and subfolder removed while held; read-only data view set:5 with 0x17 but ok with 0x13; empty folder ok; non-empty 145 |
| E21 | Verification re-run: child holds its own file with share 7 in a subfolder | 0x17 on the file, remove the subfolder, then the child writes to its file and creates a sibling file in the subfolder; the same with the legacy delete | 0x17: ok; listing empty; subfolder removed; the child's write and read work (`ABCDMORE`); its sibling create fails with 3. Legacy: subfolder removal 145; the sibling create succeeds |
| E22 | Verification re-run: child maps a view and closes its handles, opened with share 3 or 7, view read-only or writable | RM by file; FPI | Writable view: RM 1 holder, type 5, under both share modes. Read-only view: RM 0 holders under both. FPI lists the PID in all four |
| E23 | Windowed child (WinForms, minimized) maps a read-only view of a file and closes its handles; its current directory is a subfolder | RM by file and by folder; FPI on both; RM with the child registered by PID and start time; then `RmShutdown` without force | RM by file: 0 holders; by folder: `RmGetList` 5. FPI: the PID for both. By PID: 1 holder, type 1, not restartable. `RmShutdown`: 0; the child got `FormClosing` with reason `WindowsShutDown` and exited; the subfolder was then removed |
| E24 | Pending folder held with `FILE_TRAVERSE \| FILE_READ_ATTRIBUTES \| SYNCHRONIZE`, share 3; a running copy of the E23 child EXE; a data file the child holds with share 7 | Rename and remove the held folder from outside; open each file like `SafeFs.Delete` (DELETE, read and write attributes, share 7); FPI through that handle; `ReOpenFile` for read and check for a PE header; NT rename with the narrow hold as `RootDirectory` | Outside rename 32, outside remove 32; `GetFinalPathNameByHandle` works on the narrow handle. FPI through the delete handle lists only the child, not the caller. PE check: image `pe`, data file `not-pe`. NT rename: ok for both; the source folder could then be removed while the program ran |
| E25 | Every process (read-only) | `GetProcessMitigationPolicy(ProcessStrictHandleCheckPolicy)` with `PROCESS_QUERY_INFORMATION` | 212 processes; 22 could not be opened; of 190, 114 had flags 3 (on, permanently) and 76 had 0; none had 1 |
| E26 | Read-only checks | `OpenMutex(SYNCHRONIZE)` on `Global\_MSIExecute`; service states; `TiWorker` present; running object table enumerated from the elevated session | Mutex absent (2); `msiserver` stopped; `TrustedInstaller` running and `TiWorker` present; ROT: 0 entries |
| E27 | Kernel-held files (read-only) | `Test-Path` and `[IO.File]::Exists` in PS 5.1 | `pagefile.sys`, `swapfile.sys`, `hiberfil.sys`, `DumpStack.log.tmp`: `Test-Path` False, `File.Exists` True (matches the verification re-run) |

Restart Manager queries on the experiment's own files created transient session keys, removed by `RmEndSession`. Nothing outside the scratch folder was opened for anything but attributes or query-limited process access, except E25, which opened processes for `PROCESS_QUERY_INFORMATION` to read one policy. Every child process was ended by the experiment. E21 and E22 come from the verification's own scripts and children; E23 to E27 were run for this revision.

## 11. Recommendations for Fettle

### 11.1 Engine change, no setting: a holder-aware POSIX delete

| Change | Default | Risk | Guardrail |
|---|---|---|---|
| `SafeFs.Delete` (and the `WriteNew` rollback) use `FileDispositionInfoEx` 0x17 on build 17763 and later. Use the legacy class 4 below 17763, and wherever 0x17 returns 87, 50 or 1. | On | low | Never fall back on 5. Keep `IsUnder` and the reparse checks before the disposition. Turn the build gate on only after the VM matrix confirms that 1809 to 22H2 refuse mapped data files with 0x17 (Open questions); until then, legacy-then-0x13 (5.1) is the fallback |
| Before deleting an entry, query FPI through the handle SafeFs holds. When another PID holds a file: delete it, keep every folder from it up to the item's root for this run, and report its bytes as "freed when <program> closes". When another PID holds a folder, or FPI fails: keep it | On | low | Count held bytes once, in a separate "pending release" total. This is what keeps a running program's working folder in `%TEMP%` (`sys.temp.user` has `removeDirs: true`) from being removed under it (E21) |
| One retry after 500 ms for error 32 | On | safe | 200 retries per item at most |
| `Test-Path` is not used on names that may be held, kernel-held or delete-pending; `[IO.File]::Exists`, `[IO.Directory]::Exists` or folder enumeration is (E2, E27) | On | safe | Static rule in the lint |

The first version of this document called this change "safe" with no setting needed. With `removeDirs: true` that was wrong: a running program's working subfolder in `%TEMP%` would be emptied and removed when its open files share delete, and the program's next create there fails (E21). The holder rule above fixes it. The engine change is now rated low rather than safe.

### 11.2 Holder discovery

Add `Locks.ProcessIdsUsing(handle)` (FPI) next to `Locks.Query`. It covers the holders RM misses by file (read-only views and current directories, E5, E9, E22).

Each PID gets these, through query-limited access:

- image name
- start time
- session
- user
- elevation and integrity level (from the token, `TOKEN_QUERY`)
- protection (class 61, or the `PROCESS_QUERY_INFORMATION` test on Windows 7 and 8.0)
- critical flag

This is read-only, needs no elevation and adds no RM registry writes. Cap it at the existing `LockQueryCap` of 200 files per item.

For "Ask programs to close", FPI-found holders that pass the same checks as 1.5's holders are registered with RM by `RM_UNIQUE_PROCESS`, never by file (E23). Optionally, before RM, look the file up in the running object table for an `IFileIsInUse` entry (5.3).

### 11.3 The setting: "Files in use"

One setting made of independent options, not cumulative levels. Choosing one option never turns on another. Cumulative levels would have changed existing command lines: if `-DeleteAtRestart` meant "level 2 and everything below", scripts that used only `-DeleteAtRestart` would start asking programs to close, and choosing "End programs" would silently imply "Stop services". So each existing switch maps to exactly one option: `-CloseLockingApps` is `-InUse AskToClose` and nothing more, and `-DeleteAtRestart` is `-InUse RestartDelete` and nothing more.

| Option | Name in the window | CLI | Default | Elevation | Unattended (`-Force`, scheduled) | What it does | Risk | Journal |
|---|---|---|---|---|---|---|---|---|
| (base) | Delete only what programs allow | none | Always on | No | Yes | Holder-aware POSIX delete (11.1); names holders with FPI and RM; deletes nothing held without share delete; keeps folders of held files | low | Held files and kept folders, with holders |
| AskToClose | Ask programs to close | `-InUse AskToClose` (`-CloseLockingApps`) | Off | No | Yes, as in 1.5 (the command line is consent) | 1.5's `-CloseLockingApps`, extended to FPI-found holders (5.3) | low | RM sessions already logged |
| RestartDelete | Delete at restart | `-InUse RestartDelete` (`-DeleteAtRestart`) | Off | Yes | Yes, as in 1.5 | 1.5's `-DeleteAtRestart`; may also queue files moved into the verified machine pending folder that pass 1.5's gate as they are (5.4) | low | Each queued path |
| MoveAside | Move aside | `-InUse MoveAside` | Off | No (current user's roots); yes (machine roots) | Program images only | Section 5.5 | moderate | Each move: from, to, file ID, size, holders |
| StopServices | Stop services | `-InUse StopServices` | Off | Yes | No | Section 5.6, restarted in `finally`; skipped during installs and servicing | moderate | Each service, its start state, and whether it restarted |
| EndPrograms | End programs | `-InUse EndPrograms` | Off | No | No | Section 5.7, after confirmation; skipped during installs | high | Each process: name, PID, start time, why |
| CloseHandles | Close handles (expert) | `-InUse CloseHandles` | Off; only in the expert build | Yes | No | Section 5.8, after typed confirmation | high | Each handle: PID, value, file, time |

When several options are chosen, Fettle tries them per file in a fixed order, least harmful first: retry, ask to close, move aside, stop services, end programs, close handles. Delete at restart takes whatever is left at the end of the run.

Rules for every option:

- **Ceilings by context, not by level.**
  - Presets carry no files-in-use options at all; today's presets select items only, and they stay that way. A preset must not create a pending restart without saying so, because some installers check for one (REFERENCE section 9.7).
  - Unattended runs may use AskToClose and RestartDelete as 1.5 does, and MoveAside for program images only.
  - EndPrograms and CloseHandles need the window and a fresh confirmation in every run. A saved setting cannot pre-approve them.
- **Install and servicing guard.** StopServices, EndPrograms and CloseHandles check for a Windows Installer package in progress first; StopServices also checks for servicing (5.6, 5.7).
- `-Analyze` reports what each option would do, holder by holder, and changes nothing.
- Every option acts only on files inside the item's root, after SafeFs has opened them and checked them with `IsUnder`.
- No option acts on other users' profiles (5.5).
- Caps:
  - MoveAside: 200 files and 2 GB per run;
  - StopServices: services the item lists plus 4 discovered ones;
  - EndPrograms: 5 programs per run;
  - CloseHandles: 1 program and 16 handles per run, and a 30-second total query budget.
- A new catalog item, `sys.fettle.pending` ("Fettle's pending folder", safe, default on), empties the pending folders through SafeFs at the start of every run.
- A `-Doctor` check reports, read-only:
  - the size of the pending folders;
  - the number of entries in `PendingFileRenameOperations`;
  - whether `%PROGRAMDATA%\Fettle\Pending` passes the checks in 5.5.

### 11.4 Confirmation wording

Short, specific, and with the safe choice as the default button.

- **Move aside:** "3 files Fettle is cleaning are in use by running programs (Setup Helper, Plugin Host). Fettle can move them to its pending folder now and delete them when those programs have closed. Their 42 MB is freed only then. The programs keep running. [Move aside] [Leave them]" When a file is a mapped data file rather than a program file, add: "Plugin Host may rebuild its cache or lose recent changes."
- **Stop services:** "Windows Search is using files this item cleans. Fettle can stop the Windows Search service, clean, and start it again. Search results may be incomplete until it has caught up. [Stop and restart it] [Skip]"
- **End programs:** "These programs hold files Fettle wants to delete, and did not close when asked: Report Viewer (PID 4120, started 09:12), Sync Tool (PID 7788, started 08:03). Ending a program closes it at once without saving. Anything unsaved in it is lost. [Skip these files] [End these programs]"
- **Close handles:** "Expert: close file handles inside Report Viewer. The program keeps running but loses the file. If it opens something else later, Windows can give it the same handle number, and its next write can land in the wrong file. Fettle's tests showed exactly that. Restart the program before you use it again. Type CLOSE to continue. [Cancel]"
- **Skipped by the guard:** "Windows is installing software right now (Windows Installer). Fettle did not stop services or end programs. Run Fettle again when the installation has finished."

### 11.5 Journal records

One record per action in Fettle's existing journal. Elevated runs already use the protected `HKLM\SOFTWARE\Fettle\Runs`. Fields:

- run id and time
- option
- item id
- action
- original path in environment-variable form where possible
- volume serial and file ID
- size
- holder PIDs with names and start times
- pending path or service name
- result code

`-Restore` replays moves aside (back by handle, never overwriting) and the start states of stopped services. Ended programs and closed handles are reported as not undoable: a process cannot be un-ended, and a handle cannot be reopened for another program. Folders the base delete kept need no undo.

### 11.6 SafeFs and the junction rules

- Every option starts from the handle SafeFs opened with `FILE_FLAG_OPEN_REPARSE_POINT` and checked with `GetFinalPathNameByHandle` and `IsUnder`. The disposition, the FPI query, the PE check (`ReOpenFile`) and the rename go through that handle, so a swap after the check cannot redirect them.
- The pending folder is held with the narrow rights (5.5) and checked like `SafeFs.Hold` callers do today. The rename names it by handle, never by path.
- The restart queue keeps 1.5's admin-only gate unchanged, including "never under `C:\Users`". Nothing from the per-user pending folder is ever queued. From the machine pending folder, a file is queued only if the folder passed the checks in 5.5 and the file passes the gate as it is. Fettle never rewrites an owner or DACL to make a file pass.
- A pre-existing `%PROGRAMDATA%\Fettle\Pending` that fails the checks is refused, not reused or repaired.
- RedirectionGuard stays on for elevated runs.

### 11.7 Feasibility in Windows PowerShell 5.1 and C# 5

Every call in this document compiled and ran through `Add-Type` with the default C# 5 compiler:

- `SetFileInformationByHandle` classes 4, 21 and 3
- `NtSetInformationFile` class 10
- `NtQueryInformationFile` class 47
- `NtQuerySystemInformation` class 64
- `NtQueryInformationProcess` class 61
- `IsProcessCritical`
- `DuplicateHandle`
- Restart Manager, including registration by `RM_UNIQUE_PROCESS` and `RmShutdown`
- `ReOpenFile`, `GetProcessMitigationPolicy`, `OpenMutex` and the running object table

[MEASURED: E1 to E27. The verification re-run compiled and ran all of these except `NtQuerySystemInformation` class 64, which it did not repeat.]

Two limits apply to Fettle as a whole, not only to this design:

- `Add-Type` is not allowed in Constrained Language Mode. App Control for Business and AppLocker put PowerShell scripts their policy does not allow into that mode [VERIFIED: https://learn.microsoft.com/en-us/windows/security/application-security/application-control/app-control-for-business/design/script-enforcement]. Fettle 1.5 already depends on `Add-Type`, so this adds no new limit.
- Smart App Control, which is built on App Control, blocks unsigned code that its cloud service cannot predict is safe [VERIFIED: https://learn.microsoft.com/en-us/windows/security/application-security/application-control/app-control-for-business/appcontrol]. Test children compiled at test time are unsigned EXEs, so in enforcement mode they would be blocked. The test PC is in evaluation mode, which is why E23 and E24 ran. Section 11.9 keeps compiled children out of the shipped self-test.

Struct layouts that matter on x64:

- `FILE_RENAME_INFORMATION`: flags at 0, `RootDirectory` at 8, `FileNameLength` at 16, `FileName` at 20, at least 24 bytes.
- Handle table entries: 40 bytes.

On x86 the offsets are 4, 8 and 12 for the rename structure, and entries are 28 bytes [INFERENCE: from the structure definitions]. Add the new structures to the `StructSizes` self-check that 1.5 has.

### 11.8 Documentation changes that go with this

- **REFERENCE section 3, "Files in use" row:** describe the holder-aware POSIX delete, FPI, and the options.
- **REFERENCE section 6:**
  - "Closing handles inside other programs" becomes "only with the expert option in the expert build, never automated", keeping its evidence plus E15 and E25.
  - "Forcing programs closed" becomes "only with 'End programs', after asking and a confirmation".
  - Remote `FreeLibrary`, cross-process unmapping, kernel drivers and `BootExecute` become new refusal rows.
- **REFERENCE section 7:** new detection rows from section 7 of this document. REFERENCE and the catalog cite T1562.001 and T1562.004. On 2026-12-14, attack.mitre.org redirected those pages to T1685 ("Disable or Modify Tools") and T1686 ("Disable or Modify System Firewall") [VERIFIED: read-only fetches of the old and new URLs]. Re-map every ATT&CK ID in one pass rather than piecemeal.
- **REFERENCE section 8:** static rule L1 ("never forces a program closed or closes a handle in another process") becomes "only inside the End programs and Close handles functions, which check the option, the confirmation token, the install guard and the never-touch verdict first". Add a mutation for each check.
- **README:** fix the feature line "Never forces files open" now, independently of this design: 1.5 already ends `closeApps` programs (with `-CloseApps`), Explorer, `process` actions and OneDrive. Once the options exist, say plainly that Fettle never closes handles inside another process by default, and only in the expert build when asked.

### 11.9 Test plan

- **Python reference functions and corpus cases.** Mirror these as pure functions:
  - flag choice by build and error;
  - the never-touch verdict from (name, PID, session, user, elevation, protection, critical, lineage);
  - the option gate (preset, `-Force`, scheduled, interactive, elevation, install guard), including that each old switch maps to exactly one option;
  - the holder rule of the base delete (which folders are kept);
  - the pending-folder rules (same volume, other profiles, squat check, naming, link count, main-EXE folder, database names, images only when unattended, restart-queue eligibility);
  - the caps;
  - the confirmation text;
  - the journal record.

  Pin each with corpus cases that `-SelfTest` replays against the engine.
- **`-SelfTest` children (shipped).** Port only the data cases: E1 to E6, E9, E11 to E13, E20 and E21, under `%TEMP%\Fettle-SelfTest`. Host the children in a signed host, `powershell.exe` running .NET calls (`FileStream` share modes, `MemoryMappedFile`, `FileStream.Lock`, a current directory), never in EXEs compiled at test time. Compiled children are unsigned code that Smart App Control in enforcement mode and App Control would block, and that EDR products see running from `%TEMP%` [VERIFIED: https://learn.microsoft.com/en-us/windows/security/application-security/application-control/app-control-for-business/appcontrol]. That `MemoryMappedFile` can keep a view after its file and section handles are closed is an [INFERENCE] to confirm. Assert the outcomes in section 10, never a reuse count.
- **Dev and VM harness (not shipped).** The image cases (E7, E8, E24), Restart Manager by process (E23), handle enumeration (E14) and the corruption demonstration (E15) run only here, on VMs. E15 must show the misdirected write, proving the harness can see the danger "Close handles" brings; it must never run in a user's `-SelfTest`, because it performs a remote handle close (Sysmon 10 with `0x40`) and writes into the wrong file.
- **Mutation tests.** Each must make a test fail:
  - drop FORCE_IMAGE_SECTION_CHECK (E6 must fail);
  - fall back to legacy on 5;
  - drop the holder rule, so a held file's folder is removed (E21 must fail);
  - allow a cross-volume pending folder;
  - allow "Move aside" on another user's profile;
  - reuse a `%PROGRAMDATA%\Fettle\Pending` that fails the checks;
  - queue a file from the per-user pending folder at restart;
  - let an unattended run move a file without a PE header;
  - skip the link-count rule;
  - remove the protection rule;
  - remove the session rule;
  - remove the elevation rule of "End programs";
  - remove the install guard;
  - remove the strict-handle check of "Close handles";
  - let a preset carry any option;
  - let `-Force` enable "End programs";
  - make `-DeleteAtRestart` also turn on "Ask programs to close";
  - drop the timeout on name or file-identity queries;
  - replace the NT rename with Win32 `FileRenameInfo` and a root handle (E24 must fail with 87).
- **VM matrix.**
  - Builds: Windows 7 SP1, 8.1, 10 1607, 1709, 1803, 1809, 1903 and 22H2, 11 23H2, 24H2, 25H2 and 26H2.
  - File systems: NTFS, ReFS, FAT32 and exFAT.
  - Accounts: standard user and administrator.
  - Security: Defender on; memory integrity on; Smart App Control in enforcement mode; an App Control policy with script enforcement, to check that Fettle reports Constrained Language Mode cleanly; Sysmon with a public configuration (check its licence first).
  - Scan each built script (default and expert) with Defender, and run it once with AMSI logging, before release.
  - Record: every Sysmon and Defender event per option.
- **Hostile cases.**
  - A junction swapped in during the move (race harness from 1.5).
  - A standard user creating `%PROGRAMDATA%\Fettle` before Fettle's first elevated run.
  - Two files with the same name from different temp subfolders moved in one run.
  - A running program's working subfolder in `%TEMP%` during the base delete (E21 in a real program).
  - An MSI installation, and an elevated non-MSI installer from `%TEMP%`, running while "Stop services" or "End programs" is chosen.
  - Hard links, long paths, alternate data streams, EFS files.
  - OneDrive placeholders, which must be untouched.
  - A pending folder on a full disk.
  - An installer running from `%TEMP%` during the census.
- **Pester tests** for the PowerShell glue: switch mapping (`-CloseLockingApps` and `-DeleteAtRestart` each enable one option only), reports, journal replay.

## 12. Open questions

- Which builds honour FORCE_IMAGE_SECTION_CHECK for **data** sections, as build 26300 does (E6, E20)? If an older build ignores the bit, 0x17 there would delete mapped files. The legacy-then-POSIX pattern (E6) is the fallback until the VM matrix answers this.
- Does the Win32 class 21 (`FileDispositionInfoEx`) work on 1709 and 1803? Microsoft gives no version; the only hint is a community report seen through a search summary. Fettle avoids the question by using the legacy delete below 17763.
- What do FAT32, exFAT, ReFS and SMB shares return for class 21 with POSIX flags: 87, 50, 1 or something else? And does FPI work there? The fallback, and the "treat as held when FPI fails" rule, must match.
- Does FPI list processes of other users and other sessions when Fettle runs unelevated? It is expected (the list comes from the file, not from process access) but was measured only elevated.
- Why did FPI through Fettle's own delete handle not list Fettle's process (E24)? Fettle should still drop its own PID from every list, in case other builds or file systems behave differently.
- Is the SeDebugPrivilege gate on kernel addresses in handle information (24H2 and later) relevant to Fettle? "Close handles" as designed matches handles by file identity and never needs addresses. This needs confirming on 24H2 and 25H2 unelevated.
- Why did the Win32 `FileRenameInfo` with a root handle return 87 (E8), when Microsoft's Win32 page documents a root handle? The NT call works, so this only matters if someone later "simplifies" the code to the Win32 call. The lint rule and the mutation test in 11.9 prevent that.
- Which share modes did the holders in the `%TEMP%` census (section 3) use? Testing that needs a DELETE open on files Fettle did not create, which this read-only research did not do.
- Does `RmShutdown` close FPI-found console holders (type 5) as it closed the windowed one in E23? Fettle does not ask consoles, so this matters only for the report.
- How many real programs register files for `IFileIsInUse` with `ROTFLAGS_ALLOWANYCLIENT`? The elevated test session saw an empty ROT (E26). An unelevated run on a PC with Office and other document apps open would answer whether the step is worth building.
- Does Smart App Control in enforcement mode put Windows PowerShell 5.1 scripts into Constrained Language Mode, as an App Control policy with script enforcement does? If so, Fettle itself (not only its tests) cannot run there. The VM matrix answers this.
- Which access right does `UnmapViewOfFile2` need on the target process? The page does not say; `PROCESS_VM_OPERATION` is the inference. It matters only for detection notes, since Fettle refuses the technique.
- Can `GetFileType` on a duplicated pipe handle block, like a name query? "Close handles" uses it as the first filter (5.8).
- Can a .NET `MemoryMappedFile` in a `powershell.exe` child keep a view after its file and section handles are closed, so the shipped self-test can cover E5 and E6 without a compiled child?
- Is IObit Unlocker's driver in Microsoft's current blocklist file? Only LOLDrivers says so; the Microsoft file is a Download Center package that was not downloaded.
- How often is `TrustedInstaller` or `TiWorker` running on an ordinary PC? On the three-day-old test PC it was (E26). If it is common, the servicing guard makes "Stop services" rarely available; a short wait with a timeout may be better than skipping.
- Should 1.5's catalog-listed service stops (for example `wu.download` stopping `wuauserv` and `bits`) also wait for the install and servicing guard? They predate this design and were not reviewed against it.
- Ending `lsass` restarts Windows even though `IsProcessCritical` does not flag it (E17). It stays on the name list regardless, but the mechanism was not checked here.
- Does Defender for Endpoint, when onboarded, flag FPI queries or "Move aside" renames at Fettle's caps? Only the VM matrix with `Sense` running can answer.
- Do the default build's AMSI and Defender scans stay clean once FPI, Restart Manager by process and `ReOpenFile` are added, even without the expert code? The VM matrix scan answers this.

Answered since the first version: the level-3 restart question (whether to reset a moved file's owner and DACL) is settled as "never" (5.4); and RM can shut down a process it did not find by file, once that process is registered by PID and start time (E23).

## Sources

Microsoft documentation:

- https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-createfilew
- https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-deletefilew
- https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/ntddk/ns-ntddk-_file_disposition_information_ex
- https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/wdm/ne-wdm-_file_information_class
- https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/ntifs/nf-ntifs-ntsetinformationfile
- https://learn.microsoft.com/en-us/windows/win32/api/minwinbase/ne-minwinbase-file_info_by_handle_class
- https://learn.microsoft.com/en-us/windows/win32/api/winbase/ns-winbase-file_rename_info
- https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/ntifs/ns-ntifs-_file_rename_information
- https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-movefileexw
- https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-setcurrentdirectory
- https://learn.microsoft.com/en-us/windows/win32/api/handleapi/nf-handleapi-duplicatehandle
- https://learn.microsoft.com/en-us/windows/win32/procthread/process-security-and-access-rights
- https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-isprocesscritical
- https://learn.microsoft.com/en-us/windows/win32/services/protecting-anti-malware-services-
- https://learn.microsoft.com/en-us/windows-hardware/drivers/debugger/bug-check-0xef--critical-process-died
- https://learn.microsoft.com/en-us/windows-hardware/drivers/install/kernel-mode-code-signing-policy--windows-vista-and-later-
- https://learn.microsoft.com/en-us/windows/security/application-security/application-control/app-control-for-business/design/microsoft-recommended-driver-block-rules
- https://learn.microsoft.com/en-us/windows/win32/fileio/opportunistic-locks
- https://learn.microsoft.com/en-us/windows/win32/api/searchapi/nn-searchapi-ioplockstatus
- https://learn.microsoft.com/en-us/windows/win32/api/restartmanager/nf-restartmanager-rmgetlist
- https://learn.microsoft.com/en-us/windows/win32/api/restartmanager/nf-restartmanager-rmshutdown
- https://learn.microsoft.com/en-us/windows/win32/api/restartmanager/ne-restartmanager-rm_app_type
- https://learn.microsoft.com/en-us/windows/win32/api/restartmanager/nf-restartmanager-rmregisterresources
- https://learn.microsoft.com/en-us/windows/win32/api/restartmanager/nf-restartmanager-rmstartsession
- https://learn.microsoft.com/en-us/windows/win32/rstmgr/guidelines-for-applications
- https://learn.microsoft.com/en-us/windows-hardware/manufacture/desktop/windows-recovery-environment--windows-re--technical-reference
- https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/openfiles
- https://learn.microsoft.com/en-us/windows/powertoys/file-locksmith
- https://learn.microsoft.com/en-us/previous-versions/technet-magazine/dd547078(v=msdn.10)
- https://devblogs.microsoft.com/oldnewthing/20101109-00/?p=12323
- https://devblogs.microsoft.com/oldnewthing/20260706-00/?p=112506
- https://learn.microsoft.com/en-us/windows/win32/api/shobjidl_core/nn-shobjidl_core-ifileisinuse
- https://learn.microsoft.com/en-us/windows/win32/api/winnt/ns-winnt-process_mitigation_strict_handle_check_policy
- https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-getprocessmitigationpolicy
- https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/ns-processthreadsapi-process_protection_level_information
- https://learn.microsoft.com/en-us/windows/win32/api/memoryapi/nf-memoryapi-unmapviewoffile2
- https://learn.microsoft.com/en-us/windows/win32/msi/-msiexecute-mutex
- https://learn.microsoft.com/en-us/windows/security/application-security/application-control/app-control-for-business/appcontrol
- https://learn.microsoft.com/en-us/windows/security/application-security/application-control/app-control-for-business/design/script-enforcement

Sysinternals:

- https://learn.microsoft.com/en-us/sysinternals/downloads/sysmon
- https://learn.microsoft.com/en-us/sysinternals/downloads/handle
- https://learn.microsoft.com/en-us/sysinternals/downloads/pendmoves
- https://learn.microsoft.com/en-us/sysinternals/downloads/process-explorer
- https://learn.microsoft.com/en-us/sysinternals/license-terms

MITRE ATT&CK:

All fetched on 2026-12-14.

- https://attack.mitre.org/techniques/T1055/
- https://attack.mitre.org/techniques/T1055/001/
- https://attack.mitre.org/techniques/T1055/012/
- https://attack.mitre.org/techniques/T1685/ (https://attack.mitre.org/techniques/T1562/001/ now redirects here)
- https://attack.mitre.org/techniques/T1489/
- https://attack.mitre.org/techniques/T1068/
- https://attack.mitre.org/techniques/T1070/004/

Vulnerability records (CVE Program):

- https://cveawg.mitre.org/api/cve/CVE-2020-14974
- https://cveawg.mitre.org/api/cve/CVE-2020-14975

Vendor pages and blogs (claims by the vendor or a security company):

- https://lockhunter.com/
- https://trendmicro.com/vinfo/us/threat-encyclopedia/malware/adware.win32.adon.a
- https://www.crowdstrike.com/en-us/blog/windows-restart-manager-part-1/

Community and secondary sources (not Microsoft documentation):

- https://atmarkit.itmedia.co.jp/ait/articles/2210/05/news006.html (trade press; says it found no official documentation)
- https://sourceware.org/pipermail/cygwin-patches/2021q1/010937.html (Cygwin patch by Ben Wijen)
- https://github.com/giampaolo/psutil/pull/2894 (psutil project, merged 2026-07-25)
- https://github.com/giampaolo/psutil/pull/2190 (psutil project, closed)
- https://github.com/google/leveldb/blob/main/doc/impl.md (LevelDB project)
- https://list.winehq.org/hyperkitty/list/wine-gitlab@list.winehq.org/thread/HGQVGPGX6QABR3V6PAZUY65ZO5ZFFTVT/ (Wine merge request, cited by the verification; names no Windows version)
- https://theevilbit.github.io/posts/iobit_unlocker_lpe (security researcher)
- https://www.loldrivers.io/drivers/e368efc7-cf69-47ae-8204-f69dac000b22/ (LOLDrivers project)
- https://www.freefixer.com/library/file/unlockerdriver5.sys-28070/ (file reputation site)
- https://windows-internals.com/kaslr-leaks-restriction/ (seen through a search summary only, not fetched)
