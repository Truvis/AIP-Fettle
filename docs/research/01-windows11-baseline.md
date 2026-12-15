# Windows 11 baseline: what a fresh install looks like

Research note for Fettle. Written 2026-12-14 and revised the same day after an adversarial review. Sections 6.7 and 10.8 were added the same day, after a completeness review, to cover stock media, Home and Pro, supported hardware and OEM images. The scope is cleaning: what Windows puts on disk, in the registry and in the startup lists, and how Fettle can tell that apart from what came later. Security settings are out of scope: Palisade covers those, and this note recommends none.

**Units.** Every size in this note is binary: 1 GB here means 1 GiB (1,073,741,824 bytes) and 1 MB means 1 MiB, as `fsutil` and Explorer report them. Microsoft's storage requirements use decimal gigabytes, so the "64 GB" requirement is about 59.6 GiB. [MEASURED: test PC, build 26300, `fsutil volume diskfree C:` reports 67,653,070,848 total bytes as "63.0 GB"]

## Summary

- **Detect the release by build number and UBR, never by name.** On 26H2 the registry `ProductName` still says "Windows 10 Enterprise", `CurrentVersion` is 6.3 and `ReleaseId` is 2009. 24H2 (26100), 25H2 (26200) and 26H2 (26300) "share a common core operating system with an identical set of system files" (KB5121794). Windows Server 2025 also reports build 26100, so Fettle must also check `InstallationType` (or WMI `ProductType`). Hotpatch months carry their own, lower UBR. Fettle's `Get-FettleContext` already corrects the name. It should add a release map and a "26100 family" flag.
- **A near-fresh 26H2 install uses about 31.5 GB of unique allocated space, plus RAM-sized files.** The RAM-sized files were 5.1 GB at first measurement and 6.7 GB a day later, because the system-managed page file grew. That excludes everything the user installed. Naive folder sizes overstate it a lot. WinSxS reads 21.3 GB logical but is 12.0 GB unique. The Edge folders read 6.4 GB logical. Edge, EdgeCore, WebView2 and the Win32 Copilot app together hold about 1.96 GB of unique files, and about 1.4 GB of that is shared between them by hardlink. The Delivery Optimization cache read 5.7 GB but only 2.3 GB was allocated. Fettle's size estimates should count each file once, use allocated size, and only claim a file for a folder when every link to it is inside that folder. The measured change in free space is the true result.
- **What grows is mostly self-limiting.** Delivery Optimization, event logs, WinSxS (30-day cleanup), Defender, and Edge or Copilot side-by-side versions all trim themselves. What does not trim itself is app-made: `%TEMP%` (4.5 GB in two days here, almost all from user tools), installer caches, app caches and leftovers of uninstalled apps. Fettle's biggest wins on a used PC are there, not in Windows.
- **Fettle has gaps that show up on a fresh install:**
  - `%WINDIR%\SystemTemp` has no catalog item.
  - Packaged-app startup tasks are not listed. Four inbox apps register enabled startup tasks on a fresh profile.
  - The Win32 Copilot app is not covered. Uninstalling it would free about 0.5 GB, not the 1.9 GB its folder appears to hold, because Edge keeps the shared files. `bloat.ms.copilot` only removes the `Microsoft.Copilot` AppX.
  - On this PC, the default-on item `bloat.ms.microsoftofficehub` targets a package whose display name is "Copilot". It is the sparse identity package of that same Win32 Copilot app. Removing it alone would leave the app installed.
  - The "Other installed apps (not in catalog)" provider would offer seven Windows runtime, codec and handwriting packages at moderate risk. Add them to `protectedAppx`.
- **A plain "not in the reference" diff gives false positives.** On this PC, `HKLM\SOFTWARE\Google`, `HKLM\SOFTWARE\Mozilla` and `HKCU\Software\Google` exist with no Google or Mozilla product installed. Windows' own sign-in and Defender browser hosts own them. Twenty-seven Windows Uninstall entries have no uninstaller. Microsoft ships `oem*.inf` driver packages too. Fettle needs an owner check on top of any reference.
- **A clean PC already has dangling references of its own.** All 38 `SharedDLLs` values point to missing .NET 1.0 and 1.1 files. 40 COM class registrations point to missing server files, among them the Update Orchestrator's `MoUsoCoreWorker` class. 13 App Paths keys have no target. A "referenced file is missing" test would flag every one of them. Fettle's abandoned-entry cleaner must keep the COM, file-association, `SharedDLLs` and Windows Installer namespaces permanently out of scope.
- **Build a per-family reference, but use it to label, not to delete.** Capture it on a clean VM from verified Microsoft media. Enumerate every edition offline. The consumer ISO has no Enterprise edition. `dism /List-Image` lists every file of an edition, ESD included, in seconds and without a mount. Every package name it showed is provisioned on the test PC: 57 of the 63, and the other 6 arrived after setup (section 6.7). Only features, capabilities and registry hives need an export to WIM and a read-only mount. Store only names: services, task paths, package family names, registry keys to a fixed depth, Uninstall key names and folder names to a fixed depth. Compressed, that is tens of KB. Compare after normalizing versions, GUIDs, SIDs and language tags. Then check for a live owner before anything is called abandoned. Never seed the shipped reference from this test PC (section 1.2).
- **Registry entries the user calls abandoned** (now in scope as opt-in) must pass three tests: not in the reference union, no live owner, and a referenced file or folder missing. The third test has traps: WOW64 path expansion already makes one Windows type library look missing on this PC. Microsoft does not support registry cleaners (KB2563254). Fettle must journal each key with its owner and security descriptor, because `reg export` keeps neither, and 95% of the 64-bit COM class keys here have protected (non-inherited) ACLs. The disk benefit is negligible: the user hive is 1.5 MB.
- **"Original Windows 11" for most users is Home or Pro on a supported PC, often an OEM image. The test PC is none of these.** Section 10.8 records what is known without a clean capture:
  - the verified 26H2 media and its SHA-256 table;
  - the defaults a supported PC adds: memory integrity, device encryption and point-in-time restore;
  - the signals of an OEM image.

  It also specifies the Home, Pro and OEM captures that are still needed. On this image most hardware-gated features ship their names whatever the hardware. So one name reference can serve both kinds of PC, plus a short static list of hardware-state keys. The capture needs a host with nested virtualization and room for a 256 GB virtual disk, which the test PC lacks.
- **When the user wants the PC "as new as possible", Fettle should name Microsoft's own tool.** "Reset this PC" with "Keep my files" rebuilds Windows from WinSxS. It removes all user-installed apps and moves AppData to `Windows.old`. Fettle is the non-destructive alternative and should say so.

## 1. Scope, method and evidence

### 1.1 Test PC

| Property | Value |
|---|---|
| Hardware | Virtual machine (QEMU, i440FX), 4 GB RAM, 63 GB NTFS system volume, 4 KB clusters |
| Firmware and disk | Legacy BIOS, MBR disk. No TPM, no Secure Boot. **The PC does not meet Windows 11 requirements.** `HKLM\SYSTEM\Setup\MoSetup` holds `AllowUpgradesWithUnsupportedTPMOrCPU`=1. |
| Partitions | 1: "System Reserved" (50 MB, active). 2: `C:`. 3: Windows RE (0.94 GB, NTFS, MBR type 0x07), which carries the drive letter `F:` and holds `\Recovery\WindowsRE\Winre.wim` (832 MB). |
| Edition | Enterprise (`EditionID` Enterprise, SKU 4), en-US only |
| Release | 26H2, build 26300.10251 (`BuildLab` 26100.ge_release.240331-1435; `BuildLabEx` 26100.1.amd64fre.ge_release.240331-1435) |
| Install source | A custom, single-edition `install.esd` (one index, "Windows 11 Enterprise"; volume label "26100.4946"), with updates added offline (component image date 2024-04-01; refresh date 2025-08-13). Not stock Microsoft media. It went to 26300 through the 26H2 enablement package. |
| Compact OS | Not compact ("may become compact as needed") |
| Age at measurement | About 2 days after setup; some values re-checked at 3 days (2026-12-14) |
| Installed by the user after setup | Git, GitHub CLI, Node.js, Python 3.13 (per user), Visual Studio Code (per user), WSL 3.0.5 (MSI), Claude (MSIX), PowerShell 7.7 (MSIX), hypervisor guest drivers and tools (VirtIO) |
| System Protection | Off: no restore points, no shadow copies |

[MEASURED: test PC, build 26300, `Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion'`, `Get-CimInstance Win32_OperatingSystem`, `fsutil fsinfo ntfsinfo C:`, `$env:firmware_type` (Legacy), `Get-Disk` (MBR), `Get-Tpm` (TpmPresent False), `Confirm-SecureBootUEFI` ("not supported on this platform"), `Get-Partition`, `Get-Volume`, `reagentc /info`, `Get-WindowsImage -ImagePath <media>\sources\install.esd`, `compact /compactos:query`]

### 1.2 Caveats

- **One edition, one language, one machine.** Microsoft publishes no per-edition app list. The Enterprise media here already carries the consumer apps (section 6.7), so the app difference between editions is not known yet. Home and Pro also receive app installs after setup that only Enterprise and Education can turn off, and other languages add packages. Sections 6.7 and 10.8 explain how a reference covers them.
- **The PC was installed with a requirements bypass.** It has Legacy BIOS, an MBR disk, no TPM and no Secure Boot, and the `MoSetup` bypass value is set. So it has none of the state a supported PC creates. Setup checked memory integrity and VBS on this PC and logged that 11 hardware conditions failed. The volume is not encrypted, and point-in-time restore is inactive. The task, service and key *names* for TPM, BitLocker, Secure Boot and point-in-time restore do exist here, because the image carries them. What differs on a supported PC is their state and a few keys (section 10.8.4). [MEASURED: see 1.1; `%WINDIR%\Panther\setupact.log` (`SYSPRP HVCI` lines); `Get-ScheduledTask`; `Get-Item` on the keys in 10.8.4]
- **The install media was not stock.** It is a custom single-edition `install.esd`. It added two scripts to `%WINDIR%\Setup\Scripts`: `SetupComplete.cmd` (61 bytes) and a third-party Windows activation script (not a Microsoft tool; not named here). Stock Microsoft media adds neither. .NET Framework 3.5 was enabled during setup, most likely by the custom image (section 6.5). Hypervisor guest drivers were added at the end of setup. [MEASURED: test PC, build 26300, `Get-ChildItem %WINDIR%\Setup\Scripts`; `pnputil /enum-drivers`]
- **The Windows RE partition has a drive letter.** Microsoft's BIOS/MBR layout gives the recovery partition type 0x27 and no drive letter. Here it is type 0x07 and appears as the fixed NTFS volume `F:`, where a `$RECYCLE.BIN` folder has already been created. [VERIFIED: https://learn.microsoft.com/en-us/windows-hardware/manufacture/desktop/configure-biosmbr-based-hard-drive-partitions ("To keep system and utility partitions from being reset, use type 0x27. Do not use ... 0x7"; "the other partitions don't receive drive letters")] [MEASURED: test PC, build 26300, `Get-Partition`, `Get-ChildItem F:\ -Force`]
- **Do not seed the shipped reference from this PC.** Its bypassed install, activation script, custom ESD and lettered recovery volume would mark non-stock artifacts as "ships with Windows". Use it only to find patterns and traps, as this note does. Section 10.3 describes a clean capture. [INFERENCE]
- **The clock moved after setup.** Folders created during setup carry times about 8 hours later than folders created by apps soon after. For example, the profile folder appears to be created after app folders inside it. The usual cause in a VM is the hardware clock being read as local time. **File and key timestamps are hints, not proof**, and section 10 treats them that way. The registry agrees: `InstallDate` is 2026-12-12 03:54Z, while the first HKCU writes (2026-12-11 20:01Z) and the Git and Node.js installs (20:16Z to 20:19Z) carry times about 8 hours earlier. [MEASURED: test PC, build 26300, `(Get-Item ...).CreationTimeUtc` on `%USERPROFILE%`, `%LOCALAPPDATA%\Claude` and `%ProgramFiles%\Git` versus `InstallDate` in `HKLM\...\Windows NT\CurrentVersion`; `RegQueryInfoKey` on `HKLM\SOFTWARE\GitForWindows` and `Node.js`]
- **The user installed tools within the first hour.** Every inventory below marks items as Windows, Microsoft-delivered after setup, user-installed or VM.

### 1.3 How sizes were measured, and why naive sizes mislead

Explorer, `Get-ChildItem | Measure-Object Length` and most cleaners add up file lengths. On Windows 11 that is wrong in four ways:

- **Hardlinks.** Most of `System32` is hardlinked into WinSxS. Microsoft says Explorer counts such files twice. [VERIFIED: https://learn.microsoft.com/en-us/windows-hardware/manufacture/desktop/determine-the-actual-size-of-the-winsxs-folder]
- **NTFS compression.** Windows compresses some files in `WindowsApps`. The Claude package compresses about 1.8:1. [MEASURED: test PC, build 26300, per-file allocation versus length]
- **Sparse files.** The Delivery Optimization cache is sparse.
- **Hardlinks between applications.** Edge, Edge WebView2 and the Win32 Copilot share files. A walker that counts each file ID once gives a shared file to whichever folder it reaches first. So a per-folder figure only says what removing that folder frees when it counts files whose every link is inside the folder ("exclusive" size). The first version of this note gave Copilot 1.9 GB this way; its exclusive size is 0.52 GB. [MEASURED: test PC, build 26300, read-only walker using `GetFileInformationByHandle` and `FILE_STANDARD_INFO` link counts over the Copilot, Edge, EdgeCore and EdgeWebView folders]

The measurer for this note:
- ran elevated with SeBackupPrivilege;
- walked every directory by handle (`GetFileInformationByHandleEx`, `FileIdBothDirectoryInfo`) and did not follow junctions;
- opened each file for attributes only and read its link count and the allocated size of every stream;
- counted each file ID once.

It saw 383,199 files in 76 seconds. Four files could not be opened. Link counts: 259,455 files had one link, 74,664 had two, and 49,076 had three or more.

| Location | Logical (sum of lengths) | Unique allocated | Why they differ |
|---|---|---|---|
| Whole `C:` | 71.5 GB | **46.6 GB** | Hardlinks, compression, sparse files |
| `%WINDIR%\WinSxS` | 21.3 GB | 12.0 GB | Hardlinks into System32 and other folders (WinSxS counted last) |
| `%ProgramFiles%\WindowsApps` | 7.7 GB | 4.6 GB | Compression; one app split into main, bundle and resource packages |
| `%ProgramFiles(x86)%` | 9.6 GB | 2.2 GB | Edge, EdgeCore, WebView2 and Copilot hardlinked to each other |
| `...\Microsoft\EdgeWebView` | 1.15 GB | 0 GB | Every file is also linked under Copilot or EdgeCore |
| Delivery Optimization cache | 5.7 GB | 2.3 GB | Sparse files |

[MEASURED: test PC, build 26300, custom read-only measurer (`GetFileInformationByHandleEx` FileIdBothDirectoryInfo, FileStandardInfo, FileStreamInfo), output in the scratchpad]

**Consequence for Fettle.** Size figures should count each file ID once and report allocated size. After a run, Fettle should report the measured change in free space (`GetDiskFreeSpaceEx` before and after) as the true result. [INFERENCE: the gaps above run from 1.6x to infinite]

### 1.4 Evidence tags

- `[VERIFIED: url]`: the source says it.
- `[MEASURED: test PC, build 26300, what was run]`: seen on the test PC.
- `[INFERENCE: why]`: reasoned from the above.
- `[ASSUMPTION: ...]`: not checked.
- `[COMMUNITY: url]`: a third-party, non-Microsoft source.

All measurements were read-only.

## 2. Detecting Windows 11 and its release

### 2.1 Build numbers

| Release | Build | Delivery | Notes |
|---|---|---|---|
| 21H2 | 22000 | Full OS | First Windows 11 release |
| 22H2 | 22621 | Full OS | |
| 23H2 | 22631 | Enablement package on 22621 | |
| 24H2 | 26100 | Full OS (new platform) | GA 2024-10-01, initial 26100.1742, latest 26100.10253. LTSC 2024 is also 26100. Home and Pro have reached end of updates; Enterprise and Education run to 2027-10-12. |
| 25H2 | 26200 | Enablement package on 26100 | GA 2025-09-30, initial 26200.6584 |
| 26H1 | 28000 | New devices only; not offered as an in-place update | GA 2026-02-10. Different platform. Hotpatch not available. |
| 26H2 | 26300 | Enablement package KB5121794 on 26100 or 26200. Needs 26100.9546 (KB5124010) or later and one restart. | GA 2026-09-29, initial 26300.9457, latest 26300.10253 (2026-12-11). End of updates 2028-10-10 (Home, Pro), 2029-10-09 (Enterprise, Education). |

[VERIFIED: https://learn.microsoft.com/en-us/windows/release-health/windows11-release-information] [VERIFIED: https://support.microsoft.com/help/5121794]

KB5121794 says the three releases "share a common core operating system with an identical set of system files". For 25H2, Microsoft says the releases "use a shared servicing branch" and that new features ship in the monthly updates in an "inactive and dormant state" until the enablement package switches them on. [VERIFIED: https://support.microsoft.com/help/5121794] [VERIFIED: https://techcommunity.microsoft.com/blog/windows-itpro-blog/an-it-pro%E2%80%99s-guide-to-windows-11-version-25h2/4457409 (covers 24H2 and 25H2 only)]

Windows Server 2025 is also build 26100. Its latest build is 26100.34034. Its UBRs have been in a separate range only since 2026 (the 2026-01 B release is 26100.32230). Before that, Server 2025 and 24H2 client UBRs overlapped, so a UBR test alone cannot separate them on older patch levels. [VERIFIED: https://learn.microsoft.com/en-us/windows/release-health/windows-server-release-info]

Hotpatch months carry their own UBR, lower than the month's cumulative update. For 26H2: 2026-11 hotpatch 26300.9911 versus the 2026-11 B update 26300.9974; 2026-12 hotpatch 26300.10185 versus 26300.10248. A UBR is therefore not one rising series per month. [VERIFIED: https://learn.microsoft.com/en-us/windows/release-health/windows11-release-information (hotpatch calendar)]

Because 24H2 Home and Pro no longer get updates, a separate 24H2 consumer reference has little value. The 26100 family reference should be captured from 25H2 or 26H2 consumer media and from Enterprise media for 24H2. [INFERENCE: from the support dates above]

### 2.2 What the registry says on 26H2

| Value (`HKLM\SOFTWARE\Microsoft\Windows NT\CurrentVersion`) | Test PC | Use it? |
|---|---|---|
| `ProductName` | `Windows 10 Enterprise` | **No.** Wrong on every Windows 11 release. |
| `CurrentVersion` | `6.3` | No. Frozen. |
| `CurrentMajorVersionNumber` / `CurrentMinorVersionNumber` | `10` / `0` | No. Same on Windows 10. |
| `ReleaseId` | `2009` | No. Frozen. |
| `DisplayVersion` | `26H2` | Display only |
| `CurrentBuildNumber` / `CurrentBuild` | `26300` | **Yes** |
| `UBR` | `10251` | **Yes**, for patch level |
| `BuildLab` | `26100.ge_release.240331-1435` | Yes, for the servicing family (26100, `ge_release`) |
| `EditionID` / `CompositionEditionID` | `Enterprise` / `Enterprise` | Yes, for edition |
| `InstallationType` | `Client` | **Yes**: separates the client from Server 2025, which shares build 26100 |
| `Win32_OperatingSystem.Caption` | `Microsoft Windows 11 Enterprise` | Display only (WMI is correct) |
| `Win32_OperatingSystem.ProductType` | `1` (workstation) | Yes: the same client test as `InstallationType` |
| `[Environment]::OSVersion` in PowerShell 5.1 and 7 | `10.0.26300.0` | Yes. Both hosts are manifested. |

[MEASURED: test PC, build 26300, `Get-ItemProperty`, `Get-CimInstance Win32_OperatingSystem`, `[Environment]::OSVersion` in powershell.exe 5.1.26100.10248 and pwsh 7]

Microsoft says Windows 11 reports version 10.0. Apps without a compatibility manifest get version 6.2 from the old version APIs. [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/sysinfo/operating-system-version]

### 2.3 Rules for Fettle

1. Windows 11 means `CurrentBuildNumber >= 22000` and `InstallationType = Client` (or WMI `ProductType = 1`). Fettle's `Get-FettleContext` already uses the first test and corrects `ProductName`. Do not use the UBR to tell client from Server 2025 (section 2.1). [MEASURED: test PC, build 26300, read `Fettle.ps1` `Get-FettleContext`]
2. Map the release from the build: 22000, 22621, 22631, 26100, 26200, 26300, 28000. For an unknown build, show "build N (newer than this Fettle)". Do not guess a name.
3. Add a `Family` value: 26100 for builds 26100, 26200 and 26300, read from the first field of `BuildLab`. Catalog gates and the reference both key on the family plus a UBR range, not on the release name. [INFERENCE: the three releases share binaries and differ only in feature switches]
4. Keep `UBR` in the run journal and the report. Hotpatch releases change the UBR without a restart, and a hotpatch UBR is lower than the same month's cumulative update. UBR gates must name the hotpatch builds too, not assume "UBR >= N" means "has month M's fixes". [VERIFIED: https://learn.microsoft.com/en-us/windows/release-health/windows11-release-information]

### 2.4 What enablement packages leave behind

The test PC holds the active 26300 packages (`Product-Data-Ge-26300`, `UpdateTargeting-ClientOS-Ge-26300`, `DisplayVersion-Ge-26h2`, state 0x70 installed). It also holds staged (0x40) enablement packages for 26200, 26220, 26320, 26141 to 26146 and a Beta channel. Earlier rollups 26100.1742 and 26100.4946 are superseded (0x50). The CBS package count is 4,896. [MEASURED: test PC, build 26300, `Get-ChildItem 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Component Based Servicing\Packages'` and the `CurrentState` values]

There is no `Windows.old` on the test PC, even though it moved from 26100 media to 26300. [MEASURED: test PC, build 26300, `Test-Path %SystemDrive%\Windows.old`; the `DisplayVersion-Ge-26h2` EKB package is in state 0x70]. [INFERENCE: enablement-package moves within the 26100 family apply like a monthly update and do not create `Windows.old`. A move to 28000, or an upgrade from 22631, does.]

Fettle must never remove staged packages. Only DISM changes servicing state, which REFERENCE.md section 6 already states.

## 3. What Microsoft says about size, space and reset

### 3.1 Install size, free space and rollback

| Statement | Source |
|---|---|
| Windows 11 needs 64 GB or more of storage. "There might be more storage requirements over time" for updates and features. | [VERIFIED: https://learn.microsoft.com/en-us/windows/whats-new/windows-11-requirements] |
| Feature updates need free space; Microsoft's guidance is in the range of 6 to 11 GB or more. The option to go back is typically kept for 10 days. | [VERIFIED: https://support.microsoft.com/topic/429b12ba-f514-be0b-4924-ca6d16fa1d65] |
| Going back to the previous version is "available for 10 days after upgrading". | [VERIFIED: https://support.microsoft.com/en-us/windows/recovery-options-in-windows-31ce2444-7de3-818c-d626-e3b5a3024da5] |
| Reserved storage sets space aside for updates, temporary files and caches. Microsoft's 2019 announcement put it at about 7 GB to start. | [VERIFIED: https://support.microsoft.com/en-gb/windows/how-reserved-storage-works-in-windows-5bc98443-0711-8038-4621-6a18ddc904f2] [VERIFIED: https://techcommunity.microsoft.com/blog/filecab/windows-10-and-reserved-storage/428327] [VERIFIED: https://techcommunity.microsoft.com/blog/windows-itpro-blog/managing-reserved-storage-in-windows-10-environments/1297070] |

Reserved storage on the test PC:
- Area 1 guarantees 5,122 MB and uses 0.
- Area 2 guarantees 1,536 MB and uses 4,972 MB.
- `fsutil volume diskfree` reports 5.0 GB reserved.

[MEASURED: test PC, build 26300, `fsutil storagereserve query C:`, `fsutil volume diskfree C:`]

Fettle's `sto.reserved` (moderate) can return about 5 GB here.

### 3.2 Component store (WinSxS)

- WinSxS holds the files that make up Windows, and most are hardlinked into System32 and other folders. Explorer overstates its size. [VERIFIED: https://learn.microsoft.com/en-us/windows-hardware/manufacture/desktop/determine-the-actual-size-of-the-winsxs-folder]
- The `StartComponentCleanup` task waits at least 30 days after an updated component installs before it removes the previous version. It runs with a 1-hour limit. `DISM /Online /Cleanup-Image /StartComponentCleanup`, which Fettle's `wu.componentcleanup` runs, deletes previous versions "immediately ... (without a 30 day grace period)" and has no 1-hour limit; Fettle's item description already says so. `/ResetBase` removes superseded versions at once, and afterwards "all existing update packages can't be uninstalled". [VERIFIED: https://learn.microsoft.com/en-us/windows-hardware/manufacture/desktop/clean-up-the-winsxs-folder]
- On the test PC, WinSxS was 12.0 GB unique allocated and 21.3 GB logical, across 227,846 files.
  - `WinSxS\Backup` was 487 MB.
  - `WinSxS\Temp` held 578 MB logical (66 MB allocated) in `PendingDeletes`, which Windows removes at the next restart.

  [MEASURED: test PC, build 26300, custom measurer]

Fettle already has `wu.componentcleanup`, `wu.resetbase` (high) and `wu.analyze`. `PendingDeletes` needs a restart, not a delete. [INFERENCE: the files are already queued by servicing]

### 3.3 "Reset this PC": what Microsoft calls fresh

How it rebuilds Windows:
- Push-button reset builds a new copy of Windows from the component store, not from a recovery image.
- It restores Windows "to an updated state" with all updates installed.
- Microsoft says marking updates permanent with `/ResetBase` is "not required nor recommended".

[VERIFIED: https://learn.microsoft.com/en-us/windows-hardware/manufacture/desktop/how-push-button-reset-features-work]

| "Keep my files" does this | To these locations or items |
|---|---|
| **Refreshes, does not keep** | `\Windows`, `\Program Files`, `\Program Files(x86)`, `\ProgramData`, and each profile's `AppData\Local`, `AppData\LocalLow` and `AppData\Roaming`. The AppData folders remain in `%SystemDrive%\Windows.old`. |
| **Keeps** | "Most folders and files that are not part of a standard Windows installation"; user accounts, domain, Windows Update, library, theme, international and Wi-Fi settings; privacy choices; File History data; other partitions |
| **Removes** | Store apps the user acquired; desktop apps the user installed |
| **Restores** | Preinstalled Windows apps, in their updated state. Preinstalled desktop apps from the OEM provisioning package, "even if users have previously uninstalled them". Drivers present at reset time. |
| **Drops** | Language packs not used within 7 days of OOBE are removed and not restored. |

[VERIFIED: https://learn.microsoft.com/en-us/windows-hardware/manufacture/desktop/how-push-button-reset-features-work]

That page is dated 2024-01. It does not describe two things that change what "fresh" means on some PCs:
- **"Cloud download".** Settings offers to download fresh Windows media instead of rebuilding from the local component store. Third-party guides say it does not bring back the OEM's preinstalled apps. [COMMUNITY: https://maketecheasier.com/cloud-download-or-local-reinstall-windows-reset] [ASSUMPTION: no current Microsoft page describing it was found]
- **Compact OS.** Windows can run from compressed system files, which changes allocated sizes. `compact /compactos:query` reports the state. Microsoft's Windows 10 1607 table shows Compact OS saving 3.7 GB on a 15 GB x64 footprint. [VERIFIED: https://learn.microsoft.com/en-us/windows-hardware/manufacture/desktop/compact-os] The test PC is not compact. A size reference must record the Compact OS state. [MEASURED: test PC, build 26300, `compact /compactos:query`]

OEM customizations come back from `%SystemDrive%\Recovery\Customizations\*.ppkg`, `%SystemDrive%\Recovery\AutoApply` and `%SystemDrive%\Recovery\OEM`. [VERIFIED: https://learn.microsoft.com/en-us/windows-hardware/manufacture/desktop/deploy-pbr-features-using-auto-apply] [VERIFIED: https://learn.microsoft.com/en-us/windows-hardware/manufacture/desktop/push-button-reset-overview]

The test PC has no OEM customizations. `%SystemDrive%\Recovery` holds only `ReAgentOld.xml`, and the `OEMInformation` key is empty. The active Windows RE image is on the separate recovery partition (section 1.2). [MEASURED: test PC, build 26300, `Get-ChildItem %SystemDrive%\Recovery -Recurse -Force`, `Get-ItemProperty ...\OEMInformation`, `reagentc /info`]

What this means for Fettle:
- Microsoft's own notion of "fresh" treats `AppData` and `ProgramData` as rebuildable state, but keeps a copy because apps store user data there. Fettle must take the same view: AppData content is never "safe" by location alone. [INFERENCE: from the note above]
- A reference built from a clean install matches what "Reset this PC" produces for Windows-owned items. OEM PCs add their provisioning package on top. [INFERENCE]

### 3.4 Defaults that set cache sizes

| Mechanism | Default | Source |
|---|---|---|
| Delivery Optimization cache | Max cache age 259,200 s (3 days). Max size "a percentage of the available drive space", default 20%: 20% of free space, not of the disk. Stored on the system drive. | [VERIFIED: https://learn.microsoft.com/en-us/windows/deployment/do/waas-delivery-optimization-reference] |
| Storage Sense | On by default. Runs only when disk space is low (cadence 0). | [VERIFIED: https://learn.microsoft.com/en-us/windows/configuration/storage/storage-sense] |
| Temp for SYSTEM processes | `GetTempPath2` returns `C:\Windows\SystemTemp` (that is, `%WINDIR%\SystemTemp`) for processes running as SYSTEM. Microsoft calls it "inaccessible to non-SYSTEM processes", but the measured ACL also gives `BUILTIN\Administrators` full control. If a `SystemTemp` environment variable is set, SYSTEM processes use its value instead. Minimum client: Windows 11 build 22000; with the March 2025 updates also Windows 10 1607 (14393.7876) and later and Windows Server 2016. | [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-gettemppath2w] [MEASURED: test PC, build 26300, `icacls %WINDIR%\SystemTemp`: SYSTEM (OI)(CI)(F), Administrators (OI)(CI)(F)] |

On the test PC:
- Storage Sense policy values are `01`=1, `04`=1 and `2048`=0, which is the documented default. [MEASURED: test PC, build 26300, `Get-ItemProperty HKCU:\Software\Microsoft\Windows\CurrentVersion\StorageSense\Parameters\StoragePolicy`]
- Delivery Optimization reported `CacheSizeBytes` 2.36 GB, with download mode LAN, and 1.67 GB a day later. That fits the 3-day expiry, and with about 10 GB free the 20% cap is about 2 GB. [MEASURED: test PC, build 26300, `Get-DeliveryOptimizationPerfSnap` (1,673,536,029 bytes on 2026-12-14), `Get-DeliveryOptimizationStatus`] [INFERENCE: cap from the default above]

### 3.5 Removed features that change the baseline

| Feature | Status | Effect on a fresh install |
|---|---|---|
| WordPad, Windows Mixed Reality, Microsoft Defender Application Guard | Removed in 24H2 | Absent from 26100-family images |
| Paint 3D | Removed from the Store 2024-11-04 | Not provisioned |
| PowerShell 2.0 | Removed starting August 2025 | `MicrosoftWindowsPowerShellV2Root` gone |
| WMIC | Removed in the August 2026 preview update for 24H2 and 25H2 and the September 2026 preview update for 26H1. "No longer available as a Feature on Demand." KB5067470 does not name 26H2; the removed-features page says "24H2 and above". | Capability absent. On the test PC, `WMIC` is not in the capability list and `%WINDIR%\System32\wbem\WMIC.exe` does not exist. |

[VERIFIED: https://learn.microsoft.com/en-us/windows/whats-new/removed-features] [VERIFIED: https://support.microsoft.com/help/5067470] [MEASURED: test PC, build 26300, `Get-WindowsCapability -Online` (424 capabilities, 47 installed), `Test-Path`]

Catalog items `feat.cap.wmic`, `feat.cap.microsoft.windows.wordpad`, `feat.opt.microsoftwindowspowershellv2root` and `feat.opt.windows-defender-applicationguard` should be gated off on the 26100 family once the UBR passes the removal. Otherwise they show "not present" rows with no purpose. [INFERENCE]

## 4. Disk footprint (measured)

### 4.1 Totals

| Measure | Value |
|---|---|
| Volume | 63.0 GB (67,653,070,848 bytes). `fsutil` reports 48.9 GB used and 9.1 GB free. |
| Unique allocated, all files | 46.6 GB |
| Of which installed or created by the user's tools | about 10.0 GB (section 4.2) |
| **Windows and Microsoft-delivered** | **about 36.6 GB** at first measurement: 31.5 GB of OS, apps and caches, plus 5.1 GB of RAM-sized system files. The RAM-sized files were 6.7 GB a day later (section 4.6). |
| MFT | 530 MB |

[MEASURED: test PC, build 26300, custom measurer; `fsutil volume diskfree C:`; `fsutil fsinfo ntfsinfo C:`]

The 31.5 GB total does not depend on walk order, because each file ID is counted once. How it splits between folders that share hardlinks does (section 1.3). [INFERENCE]

### 4.2 Top level, split by owner

Top-level totals overlap by about 1.1 GB, because some files are hardlinked across top-level folders. The grand total counts each file once.

| Folder | Unique allocated | Windows or Microsoft part | User-installed part | Fettle coverage |
|---|---|---|---|---|
| Root files: `pagefile.sys`, `hiberfil.sys`, `swapfile.sys`, `DumpStack.log.tmp` | 5.1 GB at first measurement; 6.7 GB on 2026-12-14 | All | - | `sto.hibernate.*`; the pagefile is not touched |
| `%WINDIR%` | 24.15 GB | 23.7 GB | 0.43 GB (`Installer`: user MSIs) | many; see 4.3 |
| `%ProgramFiles%` | 6.70 GB | 4.41 GB | WSL 1.17, Git 0.40, Node.js 0.11, GitHub CLI 0.04, VirtIO tools 0.003, user MSIX packages 0.57 | bloat items for inbox AppX |
| `%ProgramFiles(x86)%` | 2.24 GB | Copilot, Edge, EdgeCore and EdgeWebView together 1.96 (Copilot's own files 0.52; files hardlinked between Copilot, Edge and EdgeCore about 1.39; Edge's and EdgeCore's own files 0.03), EdgeUpdate 0.20, `Microsoft\Temp` 0.01 | - | **GAP** for Win32 Copilot (frees about 0.5 GB) |
| `%SystemDrive%\Users` | 8.00 GB | about 0.96 GB | about 7.04 GB | see 4.5 |
| `%PROGRAMDATA%` | 1.28 GB | 1.28 GB (Defender 1.13) | about 2 MB | Defender: never touch |
| `%SystemDrive%\dev` | 0.21 GB | - | 0.21 GB (source code) | user data; never touch |
| `%SystemDrive%\Config.Msi` | 8 MB | Windows Installer rollback | - | none (in use during installs) |

[MEASURED: test PC, build 26300, custom measurer; Copilot and Edge split from a second read-only walker that counts files whose every link is inside one folder]

### 4.3 Inside `%WINDIR%`

Classes used below:
- **Core**: Windows itself. Never touch.
- **Store**: servicing state. DISM only.
- **Cache**: rebuilt on demand.
- **Log**: diagnostic history.
- **Temp**: temporary files.
- **Data**: state that apps or the system need.

| Folder | Unique allocated | Notes | Class | Fettle coverage |
|---|---|---|---|---|
| `WinSxS` | 12,046 MB | 21,309 MB logical, 227,846 files | Store | `wu.componentcleanup`, `wu.resetbase`, `wu.analyze` |
| `WinSxS\Backup` | 487 MB | Copies of critical files, from the 26100.10248 era and earlier | Store | DISM only |
| `WinSxS\Temp\PendingDeletes` | 66 MB (578 MB logical) | Removed at next restart | Store | none needed; suggest a restart |
| `System32` (all) | 4,898 MB | | Core | deny zone |
| `System32\DriverStore\FileRepository` | 405 MB | 738 driver package folders, 1,578 files | Store | `sto.drivers.old` (high), non-inbox packages only (section 7.4) |
| `System32\config` | 372 MB | SOFTWARE hive 119 MB, COMPONENTS hive 116 MB | Core | never |
| `System32\winevt\Logs` | 143 MB | 423 logs, each capped (section 9) | Log | `log.eventlogs` (high) |
| `System32\LogFiles` | 55 MB | | Log | partial |
| `System32\spool` | 30 MB | | Data | `rep.*` spooler items |
| `System32\sru` | 12 MB | Resource-use database | Data | none (in use) |
| `ServiceProfiles` | 2,322 MB | 5,815 MB logical. Almost all of it is the sparse Delivery Optimization cache (`NetworkService\AppData\Local\Microsoft\Windows\DeliveryOptimization\Cache`). DO logs 16 MB. | Cache | `sys.deliveryopt`, `sys.cryptnet` |
| `SysWOW64` | 1,017 MB | | Core | deny zone |
| `SystemApps` | 970 MB | System AppX packages | Core | deny zone |
| `assembly` | 477 MB | Of which `NativeImages_v4.0.30319_64` is 125 MB | Cache | deny zone (rebuilt by ngen) |
| `Installer` | 434 MB | 14 MSI files, 0 patches, all from user-installed products; all 14 referenced by a product registration | Data | never (REFERENCE section 6) |
| `Fonts` | 371 MB | | Core | never |
| `Microsoft.NET` | 259 MB | | Core | never |
| `servicing` | 258 MB | | Store | deny zone |
| `SystemResources` | 198 MB | | Core | never |
| `Speech`, `Speech_OneCore` | 103 MB, 65 MB | | Core | never |
| `Logs` | 102 MB | CBS 93 MB logical (7 files), MoSetup 34, WindowsUpdate 20, DISM 15, WinREAgent 8, NetSetup 2, waasmedic 2 (81 files) | Log | `log.cbs` (CBS, DISM), `log.setup` (MoSetup, Panther, INF), `log.windowsupdate`; **GAP**: WinREAgent, waasmedic, NetSetup |
| `Globalization` | 85 MB | | Core | never |
| `SoftwareDistribution` | 78 MB | Download 34, DataStore 43 | Cache / Data | `wu.download` (Download only); DataStore never |
| `Boot` | 72 MB | | Core | deny zone |
| `Temp` | 48 MB | Includes about 40 MB of copied `.evtx` files from AppX deployment and Store diagnostics | Temp | `sys.temp.windows` |
| `INF` | 46 MB | `setupapi.*.log` files live here | Core / Log | `log.setup` (logs only) |
| `Prefetch` | 29 MB | 481 `.pf` files after 2 days, 490 after 3 | Cache | `log.prefetch` (low) |
| `SystemTemp` | 18 MB | 116 files: `TS_*.tmp`, `msedge_installer.log`, `{GUID}` folders. ACL: SYSTEM and Administrators full control. | Temp | **GAP** |
| `Panther` | 3.7 MB | Setup logs; no unattend file left | Log | `log.setup` |
| `LiveKernelReports`, `Minidump`, `CbsTemp` | 0 MB | Present but empty | Log / Temp | `log.dumps.system` |

[MEASURED: test PC, build 26300, custom measurer; `Get-ChildItem` on `%WINDIR%\Temp`, `%WINDIR%\SystemTemp`, `%WINDIR%\Logs`, `%WINDIR%\WinSxS\Backup`; Installer cache checked against `HKLM\...\Installer\UserData\*\Products\*\InstallProperties\LocalPackage`]

### 4.4 Program Files and ProgramData

| Location | Unique allocated | Owner | Class | Fettle coverage |
|---|---|---|---|---|
| `%ProgramFiles%\WindowsApps` (inbox packages) | about 4.0 GB | Windows | Data | per-app `bloat.ms.*` |
| `%ProgramFiles%\WindowsApps` (user packages) | 0.57 GB | User: Claude 411 MB, PowerShell 7 150 MB, WSL 5 MB, VS Code identity package 0 MB (manifest, block map and signature only) | Data | uninstall the app |
| `%ProgramFiles%\WindowsApps\Deleted` | 5.5 MB | AppX deployment | Temp | none (Windows removes it) |
| `%ProgramFiles%\Windows Defender Advanced Threat Protection`, `Windows Defender` | 254 MB, 47 MB | Windows | Core | never |
| `%ProgramFiles(x86)%\Microsoft\Copilot` | 521 MB of its own; 1,912 MB counting the files it shares with Edge and EdgeCore (2,262 files) | Microsoft, installed after setup (section 6.4) | Data | **GAP** |
| `%ProgramFiles(x86)%\Microsoft\Edge`, `EdgeCore`, `EdgeWebView` | 25 MB of their own (Edge 15, EdgeCore 10, EdgeWebView 0); about 1.39 GB shared with Copilot; 6.4 GB logical | Microsoft | Data | Edge is protected (`Microsoft.MicrosoftEdge.Stable`) |
| `%ProgramFiles(x86)%\Microsoft\EdgeUpdate` | 202 MB | Microsoft | Data | none |
| `%ProgramFiles(x86)%\Microsoft\Temp` | 11 MB | EdgeUpdate | Temp | **GAP**; low value |
| `%PROGRAMDATA%\Microsoft\Windows Defender` | 1,127 MB | Windows: Definition Updates 456, Scans 464, Platform 175 (three platform versions) | Data | never (Defender manages it) |
| `%PROGRAMDATA%\USOShared` | 49 MB | Update Orchestrator logs | Log | **GAP**; low value |
| `%PROGRAMDATA%\Microsoft\Windows` | 52 MB | | Data | WER: `log.wer` |
| `%PROGRAMDATA%\Microsoft\Search` | 14 MB | Search index | Cache | `rep.*` search rebuild |
| `%PROGRAMDATA%\Microsoft\Diagnosis` | 11 MB | | Data | none |

[MEASURED: test PC, build 26300, custom measurer; Copilot and Edge rows from a second read-only walker using `FILE_STANDARD_INFO` link counts]

Uninstalling the Win32 Copilot app would free about 0.5 GB. The 1.39 GB it shares with Edge and EdgeCore stays, because Edge still links to those files. [INFERENCE: from the exclusive sizes above]

Edge and Copilot each kept two version folders (158.0.4370.61 and 159.0.4402.55). The registered version (`pv`) is 159.0.4402.55 for both. WebView2 is still at 158.0.4370.61 and shares the `EdgeCore\158...` files. [MEASURED: test PC, build 26300, `Get-ChildItem` on `...\Edge\Application`, `...\Copilot\Application`, `...\EdgeCore`; `HKLM\SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\*\pv`]. [INFERENCE: the old Edge and Copilot folders wait for the updater to remove them after the browser restarts. Because of shared hardlinks, deleting them by hand would free little.]

### 4.5 The user profile

| Path | Unique allocated | Owner | Class | Fettle coverage |
|---|---|---|---|---|
| `%LOCALAPPDATA%\Temp` | 4,457 MB | Mostly user tools: Claude Code sessions 3,623 MB; WinGet 428 MB (including a 351 MB WSL `.msi`); PowerShell implicit-remoting folders. Some of the session folders are live working data that no process holds open. | Temp | `sys.temp.user`; only its age gate protects live tool state (see below) |
| `%LOCALAPPDATA%\Programs` | 1,227 MB | User: VS Code, Python | Data | uninstall the app |
| `%LOCALAPPDATA%\Microsoft` | 777 MB | Edge User Data 527 (Cache 48, Code Cache 5), OneDrive 157, Copilot 63, Windows 45 | Mixed | `browser.edge.*`, `app.onedrive.reset` |
| `%LOCALAPPDATA%\Packages` | 160 MB | AppX app data: Client.CBS 72, WebExperience 58 | Data | `sys.temp.appx` (TempState, AC\Temp, AC\INetCache only) |
| `%LOCALAPPDATA%\Package Cache` | 29 MB | WiX bundle cache for Python | Data | never (REFERENCE section 6) |
| `%LOCALAPPDATA%\Comms` | 18 MB | Windows | Data | none |
| `%LOCALAPPDATA%\D3DSCache` | 0.5 MB | Windows | Cache | `sys.d3dscache` |
| `%LOCALAPPDATA%\Microsoft\Windows\Explorer` | 9.5 MB | Windows | Cache | `sys.thumbcache` |
| `%LOCALAPPDATA%\Microsoft\Windows\WebCache` | 24.5 MB | Windows | Data | `browser.ie.history` |
| `%APPDATA%\Claude` | 510 MB | User app | Data | none |
| `%USERPROFILE%\.local`, `.claude` | 590 MB, 170 MB | User tools | Data | none |
| `%USERPROFILE%\Downloads`, `Documents` | 10 MB, 2 MB | User | User data | never |
| `%USERPROFILE%\AppData\LocalLow` | 0.4 MB | Windows | Data | none |
| `%SystemDrive%\Users\Default` | 2.6 MB | Windows | Template | never |

[MEASURED: test PC, build 26300, custom measurer]

A new profile costs Windows about 1 GB in the first two days. Edge's first run (527 MB, mostly not cache), OneDrive and AppX app data account for most of it. [MEASURED: test PC, build 26300, profile created at setup]

**Live tool state in `%TEMP%`.** Some tools keep working data in `%TEMP%` for hours or days without holding the files open. On this PC that is most of the 3.6 GB of session folders. In-use detection (Restart Manager, sharing violations) does not protect such files; only `sys.temp.user`'s age gate does. An "as new as possible" preset must not lower that gate, and the "delete files in use" option must never apply to `%TEMP%` as a whole. [MEASURED: test PC, build 26300, `Get-ChildItem %TEMP%` sizes and write times] [INFERENCE: files that are not open cannot be detected as in use]

### 4.6 RAM-sized system files

| File | Size | Rule | Fettle coverage |
|---|---|---|---|
| `pagefile.sys` | about 3.2 GB at first measurement; 4,841 MB (4.7 GB) on 2026-12-14 | System-managed (`AutomaticManagedPagefile` = True), so it grows and shrinks with demand | none (by design) |
| `hiberfil.sys` | 1,638 MB = 40% of 4 GB RAM | Full hibernation file type | `sto.hibernate.*` |
| `swapfile.sys` | 256 MB | Paging for Store apps [ASSUMPTION: not checked against a source] | none |

[MEASURED: test PC, build 26300, `Get-ChildItem %SystemDrive%\ -Force -File`, `Get-CimInstance Win32_ComputerSystem`, `Win32_PageFileUsage`]. Third-party sites say the full type is 40% of RAM and the reduced type is 20%. [COMMUNITY: https://www.elevenforum.com/t/specify-hibernation-file-type-as-full-or-reduced-in-windows-11.1955/post-43044] Microsoft's Compact OS page says only that `powercfg /h /type reduced` "Reduces the file by 30%". [VERIFIED: https://learn.microsoft.com/en-us/windows-hardware/manufacture/desktop/compact-os]

Because the page file is system-managed, a before-and-after free-space figure can move by gigabytes for reasons unrelated to a Fettle run. Fettle's report should show the page file size at both points. [INFERENCE]

## 5. Default folders

Origin codes:
- **Image**: in the Windows image (dates from 2024-04-01 or the 2025-08-13 media refresh on this PC).
- **Setup**: created during setup or first boot.
- **Logon**: created at first sign-in.
- **Update**: created later by Windows or a Microsoft updater.
- **User**: created by a user-installed program.

The "Fettle" column lists items that clean inside the folder. A dash means nothing should.

### 5.1 `%SystemDrive%\`

| Entry | Type | Origin | Class | Fettle |
|---|---|---|---|---|
| `$Recycle.Bin` | folder | Image (2024-04-01) | User data | `sys.recyclebin.*` |
| `Config.Msi` | folder | Setup | Installer rollback | - |
| `Documents and Settings` | junction | Setup (2026-12-12 03:54Z) | - | - |
| `inetpub` | folder | Image (2025-08-13). Windows has created it empty since the April 2025 updates. | Reserved | `log.iis` (logs only); never delete the folder |
| `PerfLogs` | folder | Image | Log | - |
| `Program Files`, `Program Files (x86)`, `ProgramData`, `Users`, `Windows` | folders | Image | Core | see section 4 |
| `Recovery` | folder | Image (2024-04-01) | Core | deny zone |
| `System Volume Information` | folder | Setup | Core | deny zone |
| `DumpStack.log.tmp`, `hiberfil.sys`, `pagefile.sys`, `swapfile.sys` | files | Setup | System | `sto.hibernate.*` only |
| Anything else (here: `dev`) | - | User | User data | never |

[MEASURED: test PC, build 26300, `Get-ChildItem %SystemDrive%\ -Force`, `CreationTimeUtc`]

The April 2025 security update creates an empty `%SystemDrive%\inetpub` folder as part of the fix for CVE-2025-21204. Microsoft says: "This folder should not be deleted regardless of whether Internet Information Services (IIS) is enabled on the target device." [VERIFIED: https://support.microsoft.com/help/5055523] Its 2025-08-13 date on the test PC fits that change.

Fettle's `log.iis` must keep to `inetpub\logs\LogFiles` and never remove `inetpub` itself. It already does.

**Other volumes.** The test PC's Windows RE partition is the lettered volume `F:` (section 1.2). It holds `\Recovery\WindowsRE\Winre.wim`, `System Volume Information` and a `$RECYCLE.BIN` folder created on 2026-12-12. Fettle's guard denies `\Recovery` and `\System Volume Information` only on the system drive (`New-FettleGuard`), while `Get-FettleContext` lists every fixed drive in `FixedDrives`. Today only `sys.recyclebin.*` (scope "all") walks every fixed drive, and it stays inside `$Recycle.Bin`. Any future all-drives or "added since Windows" walk would reach `F:\Recovery`. The partition type cannot be used to skip it here, because it is 0x07, not 0x27. [MEASURED: test PC, build 26300, `Get-Partition`, `reagentc /info` (WinRE on partition 3); read `Fettle.ps1` `New-FettleGuard` and `Invoke-FettleHandler_RecycleBin`]

### 5.2 `%WINDIR%`

**Top-level folders on the test PC (83):** `appcompat`, `apppatch`, `AppReadiness`, `assembly`, `bcastdvr`, `Boot`, `Branding`, `BrowserCore`, `CbsTemp`, `Containers`, `CSC`, `Cursors`, `debug`, `diagnostics`, `DiagTrack`, `DigitalLocker`, `Downloaded Program Files`, `ELAMBKUP`, `en-US`, `Fonts`, `GameBarPresenceWriter`, `Globalization`, `Help`, `IdentityCRL`, `IME`, `ImmersiveControlPanel`, `InboxApps`, `INF`, `InputMethod`, `Installer`, `L2Schemas`, `LanguageOverlayCache`, `LiveKernelReports`, `Logs`, `Media`, `Microsoft`, `Microsoft.NET`, `Migration`, `Minidump`, `ModemLogs`, `OCR`, `Offline Web Pages`, `Panther`, `Performance`, `PLA`, `PolicyDefinitions`, `Prefetch`, `Provisioning`, `Registration`, `RemotePackages`, `rescache`, `Resources`, `SchCache`, `schemas`, `SecureBoot`, `security`, `ServiceProfiles`, `ServiceState`, `servicing`, `Setup`, `ShellComponents`, `ShellExperiences`, `SKB`, `SoftwareDistribution`, `Speech`, `Speech_OneCore`, `System`, `System32`, `SystemApps`, `SystemResources`, `SystemTemp`, `SysWOW64`, `TAPI`, `Tasks`, `Temp`, `tracing`, `twain_32`, `UUS`, `Vss`, `WaaS`, `Web`, `WinSxS`, `WUModels`.

**Top-level files:** `bfsvc.exe`, `bootstat.dat`, `DtcInstall.log`, `Enterprise.xml`, `explorer.exe`, `HelpPane.exe`, `hh.exe`, `lsasetup.log`, `mib.bin`, `notepad.exe`, `PFRO.log`, `Professional.xml`, `regedit.exe`, `setupact.log`, `setuperr.log`, `splwow64.exe`, `system.ini`, `twain_32.dll`, `win.ini`, `WindowsShell.Manifest`, `WindowsUpdate.log`, `winhlp32.exe`, `WMSysPr9.prx`.

[MEASURED: test PC, build 26300, `Get-ChildItem $env:WINDIR -Force`; recounted 2026-12-14: 83 folders]

Folders that appeared after setup:
- `CbsTemp`, `SecureBoot` and `Minidump` (empty), all created after setup.
- `CSC`, created at setup.
- `Microsoft`, from the 2025-08-13 media refresh.

These are Windows' own. A reference captured at the media's UBR alone would miss them. [MEASURED: test PC, build 26300, creation times] [INFERENCE: the reference needs a "serviced" snapshot as well as a "media" one]

Only these `%WINDIR%` locations hold content Fettle may clean. Everything else is Core or Store.

| Location | Class | Fettle |
|---|---|---|
| `Temp` | Temp | `sys.temp.windows` |
| `SystemTemp` | Temp | **GAP** (recommend `sys.temp.systemtemp`) |
| `Prefetch` | Cache | `log.prefetch` |
| `Logs\CBS`, `Logs\DISM` | Log | `log.cbs` |
| `Logs\MoSetup`, `Panther`, `INF\setupapi*.log` | Log | `log.setup` |
| `Logs\WindowsUpdate` | Log | `log.windowsupdate` |
| `Logs\WinREAgent`, `Logs\waasmedic`, `Logs\NetSetup` | Log | **GAP** (low value, about 12 MB) |
| `*.log` in `%WINDIR%` itself | Log | `log.windows.misc` |
| `Minidump`, `LiveKernelReports`, `MEMORY.DMP` | Log | `log.dumps.system` |
| `SoftwareDistribution\Download` | Cache | `wu.download` |
| `ServiceProfiles\NetworkService\...\DeliveryOptimization\Cache` | Cache | `sys.deliveryopt` |
| `ServiceProfiles\LocalService\AppData\LocalLow\Microsoft\CryptnetUrlCache` | Cache | `sys.cryptnet` |
| `WinSxS` | Store | DISM items only |

### 5.3 `%PROGRAMDATA%`

| Entry | Origin | Class | Fettle |
|---|---|---|---|
| `Application Data`, `Desktop`, `Documents`, `Start Menu`, `Templates` | Image (junctions) | - | - |
| `Microsoft` | Image | Core / Data | see below |
| `Packages` | Setup | AppX machine data | - |
| `regid.1991-06.com.microsoft` | Image | Software ID tag | - |
| `SoftwareDistribution` (empty) | Image | - | - |
| `ssh` (empty) | Image | OpenSSH client | - |
| `USOPrivate`, `USOShared` | Setup | Update Orchestrator state and logs | **GAP** for `USOShared\Logs` |
| `Microsoft OneDrive` | Logon | OneDrive per-machine | - |
| `Whesvc` | Update (after setup) | Windows Health and Optimized Experiences service | - |
| `Claude`, `Palisade` (a separate tool) | User | App data | never by location |

`%PROGRAMDATA%\Microsoft` subfolders: `AppV`, `Crypto`, `Device Stage`, `DeviceSync`, `Diagnosis`, `DiagnosticLogCSP`, `DRM`, `EdgeUpdate`, `IdentityCRL`, `MapData`, `MF`, `MIDI` (update), `NetFramework`, `Network`, `Provisioning`, `Search`, `Settings`, `SmartCard`, `SmsRouter`, `Speech_OneCore`, `Storage Health`, `UEV`, `UOPProviders` (update), `User Account Pictures`, `Vault`, `WDF`, `Windows`, `Windows Defender`, `Windows Defender Advanced Threat Protection`, `Windows Security Health`, `WinMSIPC`, `WwanSvc`.

[MEASURED: test PC, build 26300, `Get-ChildItem $env:ProgramData -Force`, creation times]

### 5.4 Program Files

| `%ProgramFiles%` | `%ProgramFiles(x86)%` |
|---|---|
| `Common Files`, `Internet Explorer`, `ModifiableWindowsApps`, `MSBuild` (2025-08-13), `Reference Assemblies`, `Uninstall Information`, `Windows Defender`, `Windows Defender Advanced Threat Protection`, `Windows Mail`, `Windows Media Player`, `Windows NT`, `Windows Photo Viewer`, `Windows Sidebar`, `WindowsApps`, `WindowsPowerShell` | `Common Files`, `Internet Explorer`, `Microsoft` (`Copilot`, `Edge`, `EdgeCore`, `EdgeUpdate`, `EdgeWebView`, `Temp`), `Microsoft.NET`, `MSBuild`, `Reference Assemblies`, `Windows Defender`, `Windows Mail`, `Windows Media Player`, `Windows NT`, `Windows Photo Viewer`, `Windows Sidebar`, `WindowsPowerShell` |
| User on this PC: `Git`, `GitHub CLI`, `nodejs`, `WSL`, `Virtio-Win` (VM) | - |

[MEASURED: test PC, build 26300, `Get-ChildItem`]

### 5.5 Profiles

| Location | Contents on a fresh install | Origin |
|---|---|---|
| `%SystemDrive%\Users` | `All Users` (junction), `Default`, `Default User` (junction), `Public`, one folder per profile | Image |
| `Default` profile | `AppData\Local\Microsoft\{GameDVR, Windows, Windows Sidebar, WindowsApps}`, `AppData\Local\Temp`, `AppData\Roaming\Microsoft\{Internet Explorer, Spelling, Windows}` (no `LocalLow`), `Desktop`, `Documents`, `Downloads`, `Favorites`, `Links`, `Music`, `Pictures`, `Saved Games`, `Videos`, legacy junctions, `NTUSER.DAT` (0.2 MB) and its logs | Image |
| `Public` | `AccountPictures`, `Desktop`, `Documents`, `Downloads`, `Libraries`, `Music`, `Pictures`, `Videos` | Image |
| `%USERPROFILE%` (Windows-created) | `AppData`, `Contacts`, `Desktop`, `Documents`, `Downloads`, `Favorites`, `Links`, `Music`, `OneDrive`, `Pictures`, `Saved Games`, `Searches`, `Videos`, legacy junctions | Logon |
| `%LOCALAPPDATA%` (Windows) | `Comms`, `ConnectedDevicesPlatform`, `D3DSCache`, `Microsoft`, `Packages`, `PeerDistRepub`, `PlaceholderTileLogoFolder`, `Publishers`, `Temp`, `VirtualStore`, `IconCache.db` | Logon |
| `%LOCALAPPDATA%\Microsoft` (Windows) | `CLR_v4.0`, `CLR_v4.0_32`, `Credentials`, `Edge`, `Feeds`, `Feeds Cache`, `GameDVR`, `Internet Explorer`, `Media Player`, `OneDrive`, `PenWorkspace`, `PlayReady`, `PowerShell`, `TokenBroker`, `Undocked`, `Vault`, `Windows`, `Windows Sidebar`, `WindowsApps`; `Copilot` (Microsoft app, after setup); `Office\16.0\WEF` (an app after setup) | Logon or Update |
| `%APPDATA%` (Windows) | `Microsoft\{Credentials, Crypto, Installer, Internet Explorer, Network, Protect, Spelling, SystemCertificates, Vault, Windows}`; `Adobe\Flash Player\NativeCache` (empty, created in the same minute as `%LOCALAPPDATA%\Packages`) | Logon |
| `%USERPROFILE%\AppData\LocalLow` | `Microsoft` | Logon |
| User tools on this PC | `.cache`, `.claude`, `.local`, `.claude.json`, `.gitconfig`, `.lesshst`; `%LOCALAPPDATA%\{Claude, Claude-3p, Claude-Data, GitHub CLI, npm-cache, Package Cache, PackageManagement, Palisade, pip, Programs, SquirrelTemp, tree-sitter-language-pack}`; `%APPDATA%\{Claude, GitHub CLI, npm, NuGet}` | User |

[MEASURED: test PC, build 26300, `Get-ChildItem -Force` and creation times]. [INFERENCE: the empty `Adobe\Flash Player` folder is a Windows first-logon artifact. It appeared with the other logon folders, and no Adobe product is installed. Its exact creator was not identified.]

`Credentials`, `Vault`, `Protect`, `Crypto` and `SystemCertificates` hold secrets and keys. They are user data of the highest kind and must never be touched. [INFERENCE]

## 6. Apps

### 6.1 Provisioned AppX packages (installed for each new user)

The test PC has 63 provisioned packages. They are not a pure media list. All 63 entries under `HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Appx\AppxAllUserStore\Applications` were written after setup (2026-12-11 20:03Z to 2026-12-12 23:04Z), and several packages are newer than the 2025-08 media: Store updates provisioned or updated them. So the versions on any installed PC mix media and Store servicing. The names are more stable: 57 of the 63 names are on the PC's install media. Store servicing added four runtime packages; Edge setup and the user added the other two (section 6.7). "Default" means the item is pre-selected in Fettle. [MEASURED: test PC, build 26300, `RegQueryInfoKey` on each `AppxAllUserStore\Applications\*` key; `%ProgramFiles%\WindowsApps` folder creation times]

| Package | Group | Fettle coverage |
|---|---|---|
| `Clipchamp.Clipchamp` | Consumer | `bloat.ms.clipchamp.clipchamp` (low, default) |
| `Microsoft.BingNews` | Consumer | `bloat.ms.bingnews` (low, default) |
| `Microsoft.BingSearch` | Consumer | `bloat.ms.bingsearch` (low) |
| `Microsoft.BingWeather` | Consumer | `bloat.ms.bingweather` (low, default) |
| `Microsoft.GamingApp` | Gaming | `bloat.ms.gamingapp` (low) |
| `Microsoft.GetHelp` | Support | `bloat.ms.gethelp` (moderate) |
| `Microsoft.MicrosoftOfficeHub` | Consumer. **On this PC it is the Copilot app** (section 6.4): provisioned bundle 2026.1209.2115.0, whose installed main package 159.0.4402.55 has the display name "Copilot" and is the sparse identity package of the Win32 Copilot app. | `bloat.ms.microsoftofficehub` (low, default), named "Microsoft 365 (Office hub)". Removing it alone leaves the Win32 app installed. |
| `Microsoft.MicrosoftSolitaireCollection` | Consumer | `bloat.ms.microsoftsolitairecollection` (low, default) |
| `Microsoft.MicrosoftStickyNotes` | Productivity | `bloat.ms.microsoftstickynotes` (low) |
| `Microsoft.OutlookForWindows` | Communication | `bloat.ms.outlookforwindows` (low) |
| `Microsoft.Paint` | Inbox tool | `bloat.ms.paint` (moderate) |
| `Microsoft.PowerAutomateDesktop` | Productivity | `bloat.ms.powerautomatedesktop` (low, default) |
| `Microsoft.ScreenSketch` | Inbox tool | `bloat.ms.screensketch` (moderate) |
| `Microsoft.Todos` | Productivity | `bloat.ms.todos` (low) |
| `Microsoft.Windows.DevHome` | Developer | `bloat.ms.windows.devhome` (low, default) |
| `Microsoft.Windows.Photos` | Inbox tool | `bloat.ms.windows.photos` (moderate) |
| `Microsoft.WindowsAlarms` | Inbox tool | `bloat.ms.windowsalarms` (low) |
| `Microsoft.WindowsCalculator` | Inbox tool | `bloat.ms.windowscalculator` (moderate) |
| `Microsoft.WindowsCamera` | Inbox tool | `bloat.ms.windowscamera` (low) |
| `Microsoft.WindowsFeedbackHub` | Support | `bloat.ms.windowsfeedbackhub` (low, default) |
| `Microsoft.WindowsNotepad` | Inbox tool | `bloat.ms.windowsnotepad` (moderate) |
| `Microsoft.WindowsSoundRecorder` | Inbox tool | `bloat.ms.windowssoundrecorder` (low) |
| `Microsoft.WindowsTerminal` | Inbox tool | `bloat.ms.windowsterminal` (high) |
| `Microsoft.Xbox.TCUI` | Gaming | `bloat.ms.xbox.tcui` (high) |
| `Microsoft.XboxGamingOverlay` | Gaming | `bloat.ms.xboxgamingoverlay` (low) |
| `Microsoft.XboxIdentityProvider` | Gaming | `bloat.ms.xboxidentityprovider` (high) |
| `Microsoft.XboxSpeechToTextOverlay` | Gaming | `bloat.ms.xboxspeechtotextoverlay` (moderate) |
| `Microsoft.YourPhone` | Communication | `bloat.ms.yourphone` (low) |
| `Microsoft.ZuneMusic` | Media | `bloat.ms.zunemusic` (moderate) |
| `MicrosoftCorporationII.MicrosoftFamily` | Consumer | `bloat.ms.mcii.microsoftfamily` (low, default) |
| `MicrosoftCorporationII.QuickAssist` | Support | `bloat.ms.mcii.quickassist` (low) |
| `MicrosoftWindows.Client.WebExperience` | Widgets | `bloat.ms.microsoftwindows.client.webexperience` (low) |
| `MicrosoftWindows.CrossDevice` | Phone link | `bloat.ms.microsoftwindows.crossdevice` (low) |
| `MSTeams` | Communication | `bloat.ms.msteams` (moderate) |
| `Microsoft.DesktopAppInstaller`, `Microsoft.WindowsStore`, `Microsoft.StorePurchaseApp`, `Microsoft.Services.Store.Engagement` | Store | protected |
| `Microsoft.SecHealthUI` | Windows Security | protected |
| `Microsoft.MicrosoftEdge.Stable` | Edge | protected |
| `Microsoft.AV1VideoExtension`, `HEIFImageExtension`, `HEVCVideoExtension`, `MPEG2VideoExtension`, `RawImageExtension`, `VP9VideoExtensions`, `WebMediaExtensions`, `WebpImageExtension` | Codecs | protected |
| `Microsoft.NET.Native.Framework.2.2`, `Microsoft.NET.Native.Runtime.2.2`, `Microsoft.UI.Xaml.2.7`, `Microsoft.UI.Xaml.2.8`, `Microsoft.VCLibs.140.00`, `Microsoft.VCLibs.140.00.UWPDesktop`, `Microsoft.WindowsAppRuntime.1.3`, `Microsoft.WindowsAppRuntime.1.4` | Frameworks | protected |
| `Microsoft.AVCEncoderVideoExtension` | Codec | **GAP**: not protected |
| `Microsoft.ApplicationCompatibilityEnhancements` | Windows component | **GAP**: not protected; purpose not documented in the sources found |
| `Microsoft.WinAppRuntime.DDLM.8000.994.2142.0-x6`, `...-x8` | Windows App SDK runtime | **GAP**: not protected (pattern `Microsoft.WindowsAppRuntime*` does not match) |
| `MicrosoftCorporationII.WinAppRuntime.Main.1.8`, `MicrosoftCorporationII.WinAppRuntime.Singleton` | Windows App SDK runtime | **GAP**: not protected |
| `MicrosoftCorporationII.WindowsSubsystemForLinux` | User-added (WSL MSI provisions it) | none (user's) |

[MEASURED: test PC, build 26300, `Get-AppxProvisionedPackage -Online` in powershell.exe 5.1 (PowerShell 7 returned "Class not registered"); catalog mapping by `actions[].type = appx` and `protectedAppx`]

The packages in the **GAP** rows were provisioned or updated by Store updates 20 to 55 minutes after setup: `WinAppRuntime.Main.1.8`, `WinAppRuntime.Singleton`, both `DDLM` packages, `AVCEncoderVideoExtension` and `ApplicationCompatibilityEnhancements` 1.2511.9.0. They were not in the 2025-08 media in their current form. They are still Microsoft runtime and codec packages that Fettle must not offer. [MEASURED: test PC, build 26300, `%ProgramFiles%\WindowsApps` folder `CreationTimeUtc` 2026-12-11 20:13Z to 20:47Z]

Provisioned packages are installed for every new user at first sign-in. Removing a package for current users does not deprovision it. [VERIFIED: https://learn.microsoft.com/en-us/windows/application-management/overview-windows-apps] [VERIFIED: https://learn.microsoft.com/en-us/powershell/module/dism/get-appxprovisionedpackage]

### 6.2 Installed packages that are not provisioned

All users together have 144 main packages (420 counting bundles, resources and frameworks).

| Package | Origin | Fettle |
|---|---|---|
| 47 packages with `SignatureKind` System or `NonRemovable`, for example `Microsoft.AIFabric.CBS.1.6`, `Microsoft.AsyncTextService`, `Microsoft.AugLoop.CBS`, `MicrosoftWindows.Client.CoreAI`, `MicrosoftWindows.Client.FileExp`, `MicrosoftWindows.Client.OOBE`, `MicrosoftWindows.Client.Photon`, `Windows.CBSPreview`, `Windows.PrintDialog`, GUID-named packages | Windows (`%WINDIR%\SystemApps`) | Never offered: `Test-FettleAppxSystem` refuses them. Many are not in `protectedAppx` by name, which is fine. |
| `Microsoft.StartExperiencesApp` | Windows, after setup | `bloat.ms.startexperiencesapp` (low) |
| `Microsoft.WidgetsPlatformRuntime` | Windows | `bloat.ms.widgetsplatformruntime` (moderate) |
| `Microsoft.Ink.Handwriting.Main.en-US.1.0.1` and two related | Windows, for the installed handwriting language feature | **GAP**: not protected |
| `Microsoft.WindowsAppRuntime.1.1`, `1.7`, `1.8`, `2` | Frameworks | protected |
| `Microsoft.Winget.Source` | Windows | protected |
| `Claude` | User (Developer-signed MSIX) | offered as "Other installed app" |
| `Microsoft.PowerShell` | User | offered as "Other installed app" |
| `Microsoft.VisualStudioCode` | User. A sparse "identity" package for the Win32 VS Code. | offered as "Other installed app". Removing it does not uninstall VS Code. |

There is no `Microsoft.Copilot` AppX on this Enterprise install. Copilot is present as a Win32 app instead (section 6.4).

[MEASURED: test PC, build 26300, `Get-AppxPackage -AllUsers`, `-PackageTypeFilter`, `SignatureKind`, `NonRemovable`]

**Sparse (identity) packages.** A sparse package gives a desktop app a package identity; its files live outside the package. Its location does not reveal it: the VS Code identity package's `InstallLocation` is inside `%ProgramFiles%\WindowsApps` and holds only `AppxManifest.xml`, `AppxBlockMap.xml`, `AppxSignature.p7x` and `microsoft.system.package.metadata`. The manifest does: `Package.Properties.AllowExternalContent` is `true`. Of 106 main packages, three have it:

| Package | Signature | External content | Fettle today |
|---|---|---|---|
| `Microsoft.MicrosoftEdge.Stable` 158.0.4370.61 | Developer | Edge (`%ProgramFiles(x86)%\Microsoft\Edge`) | protected |
| `Microsoft.MicrosoftOfficeHub` 159.0.4402.55 (display name "Copilot") | Developer | Win32 Copilot: the manifest's executables `copilotapp_proxy.exe` and `undocked_copilot\copilotapphost.exe` exist only under `%ProgramFiles(x86)%\Microsoft\Copilot\Application` | `bloat.ms.microsoftofficehub` (low, default) |
| `Microsoft.VisualStudioCode` 1.0.149.0 | Developer | VS Code (user install) | "Other installed app" (moderate) |

[MEASURED: test PC, build 26300, `Get-AppxPackageManifest` in powershell.exe 5.1 for every main package of `Get-AppxPackage -AllUsers`; `Get-ChildItem` on the install locations and on `%ProgramFiles(x86)%\Microsoft\Copilot\Application`]

### 6.3 What Fettle's uncatalogued-app provider offers on a fresh PC

`Get-FettleAppxOtherItems` offers each installed package that meets all of the following, as a **moderate** risk "remove" item:
- not a framework or resource package;
- not System-signed or NonRemovable;
- not protected;
- not described by any catalog item.

A read-only simulation of its filter on the test PC yields 11 packages:

| Would be offered | Is it Windows? | Should it be offered? |
|---|---|---|
| `Microsoft.ApplicationCompatibilityEnhancements` | Yes (provisioned) | No, until its purpose is known |
| `Microsoft.AVCEncoderVideoExtension` | Yes (codec) | No: protect it like the other codecs |
| `Microsoft.Ink.Handwriting.Main.en-US.1.0.1` | Yes (language feature) | No: remove the language feature instead |
| `Microsoft.WinAppRuntime.DDLM.*-x6`, `*-x8` | Yes (runtime) | No |
| `MicrosoftCorporationII.WinAppRuntime.Main.1.8`, `.Singleton` | Yes (runtime) | No |
| `MicrosoftCorporationII.WindowsSubsystemForLinux` | User | Yes, but label it "WSL; uninstall from Settings" |
| `Claude`, `Microsoft.PowerShell` | User | Yes |
| `Microsoft.VisualStudioCode` | User, sparse package | Label it as "identity package of a desktop app; uninstall the app instead" |

[MEASURED: test PC, build 26300, the provider's filter re-implemented read-only in powershell.exe 5.1 against `Get-AppxPackage -AllUsers` and the catalog]

So on a clean PC, seven of the provider's eleven rows are Windows runtime, codec or language packages. That is a false positive that the protected list can fix today, without a reference.

### 6.4 Win32 programs that ship or arrive with Windows

| Program | Where | Uninstall entry | Fettle |
|---|---|---|---|
| Microsoft Edge 159 | `%ProgramFiles(x86)%\Microsoft\Edge` | `WOW6432Node\...\Uninstall\Microsoft Edge` | protected; `browser.edge.*` for data |
| Microsoft Edge Update 1.3.327.25 | `%ProgramFiles(x86)%\Microsoft\EdgeUpdate` | yes | none |
| Microsoft Edge WebView2 Runtime 158 | `%ProgramFiles(x86)%\Microsoft\EdgeWebView` | yes (`SystemComponent`=1, hidden) | none; many apps need it |
| Microsoft Copilot 159 (Win32, Edge-based) | `%ProgramFiles(x86)%\Microsoft\Copilot` | yes. Key name `Microsoft Copilot` under `HKLM\SOFTWARE\WOW6432Node\...\Uninstall`, but `DisplayName` is "Copilot"; `Publisher` "Microsoft Corporation". `UninstallString` runs `copilot_setup.exe --uninstall --mscopilot --channel=stable --system-level --verbose-logging` from `...\Copilot\Application\159.0.4402.55\Installer`. | **GAP**. Its package identity is `Microsoft.MicrosoftOfficeHub` (section 6.2). |
| OneDrive 23.081.0416.0001 (inbox version) | `%LOCALAPPDATA%\Microsoft\OneDrive` | HKCU `OneDriveSetup.exe` | `bloat.ms.onedrive` (moderate), `app.onedrive.reset` |

The EdgeUpdate `Clients` key lists Edge, Copilot, WebView2 and Edge Update. [MEASURED: test PC, build 26300, `Get-ItemProperty` on the Uninstall keys and `HKLM\SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\*`]

**Who installed the Win32 Copilot app.** The `Copilot` folder was created at 2026-12-11 20:23Z, about 22 minutes after first sign-in and inside the window when Store updates were provisioning packages (20:13Z to 20:47Z). Its package identity is the provisioned `Microsoft.MicrosoftOfficeHub` app. The `Microsoft.MicrosoftOfficeHub` package folders in `WindowsApps` (bundle 2026.1209.2115.0 and main package 159.0.4402.55) were both created at 2026-12-12 23:04Z, 26 minutes after the Copilot `159.0.4402.55` folder (22:38Z). [MEASURED: test PC, build 26300, `CreationTimeUtc` of the folders named; `Get-AppxPackage -AllUsers -Name Microsoft.MicrosoftOfficeHub -PackageTypeFilter Main,Bundle`] [INFERENCE: a Store update of the provisioned `Microsoft.MicrosoftOfficeHub` app installed the Win32 Copilot app, not the user. No Microsoft source describing this was found, so this stays an open question.]

### 6.5 Optional features and capabilities

**Enabled optional features: 15 of 137.**

| Feature | Fettle |
|---|---|
| `MediaPlayback`, `WindowsMediaPlayer` | `feat.opt.mediaplayback` (high) |
| `Microsoft-RemoteDesktopConnection`, `MSRDC-Infrastructure` | `feat.opt.msrdc-infrastructure` (low) |
| `WorkFolders-Client` | `feat.opt.workfolders-client` (low) |
| `NetFx4-AdvSrvs`, `WCF-Services45`, `WCF-TCP-PortSharing45`, `Printing-Foundation-Features`, `Printing-Foundation-InternetPrinting-Client`, `Printing-PrintToPDFServices-Features`, `SearchEngine-Client-Package`, `SmbDirect` | none (core) |
| `NetFx3` | none. Not the user's: its CBS packages (10.0.26100.4946) were installed by `S-1-5-18` at 2026-12-12 03:53:37Z, a minute before `InstallDate`, and `SetupComplete.cmd` does not touch it. [MEASURED: test PC, build 26300, `InstallTimeHigh`/`InstallTimeLow` of the `Microsoft-Windows-NetFx3-OnDemand-Package*` CBS keys; `%WINDIR%\Panther\setupact.log` shows the NetFx 3.5 components installing during setup] [INFERENCE: the custom media enabled it. Windows ships .NET Framework 4 and adds 3.5 on demand, so a stock install would not have it.] [VERIFIED: https://learn.microsoft.com/en-us/dotnet/framework/install/dotnet-35-windows ("Windows and Windows Server come with .NET Framework 4"; on 26H1, build 28000, and later, .NET Framework 3.5 "is only available as a standalone installer")] |
| `VirtualMachinePlatform` | none. [INFERENCE: enabled by the WSL install] |

**Installed capabilities: 47.**

| Capability | Fettle |
|---|---|
| `App.StepsRecorder` | `feat.cap.app.stepsrecorder` |
| `Browser.InternetExplorer` (IE mode support) | `feat.cap.browser.internetexplorer` (moderate) |
| `MathRecognizer` | `feat.cap.mathrecognizer` |
| `Media.WindowsMediaPlayer` | `feat.cap.media.windowsmediaplayer` (moderate) |
| `Microsoft.Windows.PowerShell.ISE` | `feat.cap.microsoft.windows.powershell.ise` |
| `OneCoreUAP.OneSync` | `feat.cap.onecoreuap.onesync` |
| `VBSCRIPT` | `feat.cap.vbscript` (moderate) |
| `Microsoft.Wallpapers.Extended` | GAP (low value) |
| `Microsoft.Windows.Notepad.System` | GAP. Keep it: the classic Notepad. |
| `Print.Management.Console`, `OpenSSH.Client`, `DirectX.Configuration.Database`, `Hello.Face.20134`, `Language.*` en-US (Basic, Handwriting, OCR, Speech, TextToSpeech), `Microsoft.Windows.Sense.Client` | none (core or user-facing) |
| 4 Ethernet and 23 Wi-Fi client driver capabilities (recounted on day 3) | none. Never remove: they are the inbox network drivers. |
| `NetFX3` | none (see the feature row above) |

[MEASURED: test PC, build 26300, `Get-WindowsOptionalFeature -Online`, `Get-WindowsCapability -Online`; both recounted in powershell.exe 5.1 on 2026-12-14 with the same totals]

### 6.6 Differences between 24H2, 25H2 and 26H2

| Aspect | 24H2 (26100) | 25H2 (26200) | 26H2 (26300) | Source |
|---|---|---|---|---|
| Binaries at the same UBR | Same | Same, plus the enablement switch | Same, plus the enablement switch | [VERIFIED: KB5121794 ("identical set of system files"); 25H2 IT pro guide] |
| Clean-install media | 26100.x ISO | 26200.6584 and later ISO | 26300.9457 and later ISO (the current download is "Version 26H2") | [VERIFIED: https://www.microsoft.com/en-us/software-download/windows11] |
| Provisioned app list | From 26100 media, then Store updates | From 26200 media, then Store updates | From 26300 media, then Store updates | **Stock media not read yet.** [ASSUMPTION: the media lists differ by release.] Each list can be read offline in seconds (section 6.7). The test PC's own custom 26100 Enterprise media gives 57 names, all provisioned on the PC today. |
| PowerShell 2.0 | Removed by servicing (2025-08) | Removed | Removed | [VERIFIED: removed-features] |
| WMIC | Removed from the August 2026 preview update | Removed | Absent | [VERIFIED: KB5067470] [MEASURED] |
| Policy to remove default Store apps | Ent/Edu, extended later | Ent/Edu (introduced) | Ent/Edu | [VERIFIED: links below] |

The "Remove default Microsoft Store packages" policy started on Enterprise and Education 25H2. Its list includes, among others, BingNews, BingWeather, Clipchamp, Copilot, GamingApp, Paint, Solitaire, Sticky Notes, Feedback Hub and the Xbox packages. [VERIFIED: https://support.microsoft.com/en-us/servicing/os/windows/docs/2025/08/policy-based-removal-of-pre-installed-microsoft-store-apps] [VERIFIED: https://techcommunity.microsoft.com/blog/windows-itpro-blog/policy-based-removal-of-pre-installed-microsoft-store-apps/4463835]

Since 2026-04-30, a dynamic list on Enterprise and Education 24H2 and later can "remove any preinstalled MSIX/APPX app by referencing its Package Family Name". It "can't remove system components", and it needs the April 2026 non-security update or later. Removed apps "remain blocked from reinstallation while the policy is active". Home and Pro "remain unsupported". [VERIFIED: https://techcommunity.microsoft.com/blog/windows-itpro-blog/dynamically-remove-apps-from-managed-windows-11-devices/4516291]

The file part is settled: the three releases share "an identical set of system files" [VERIFIED: https://support.microsoft.com/help/5121794], so one file and service reference per family and UBR band suffices. The app part is not: [ASSUMPTION: per-release differences on a clean install are in the media's provisioned app list and in what the enablement switch turns on]. Store servicing changes the provisioned list after setup, so a reference needs one app list per media release plus a serviced snapshot (section 10.3). Section 6.7 shows how to read a release's media offline. Running that on stock 26200 and 26300 media is still open (open question 1).

### 6.7 Apps on the install media, read without mounting

A release's provisioned app list can be read straight from its install image. No export, mount or installation is needed.

- `dism /English /List-Image /ImageFile:<media>\sources\install.esd /Index:<n>` printed all 389,836 paths of the test PC's install image in 4 seconds. It reads ESD files, which `Mount-WindowsImage` cannot open. [MEASURED: test PC, build 26300, `dism.exe` 10.0.26100.10068 on the custom media's `install.esd`, index 1]
- `Get-WindowsImageContent` is documented for the same job, but it failed on that file with "Access is denied" (0x80070005). The session was elevated, and the result was the same in powershell.exe 5.1 and in PowerShell 7. The file sits on read-only optical media. A copy on a writable disk was not tried. [MEASURED: same] The collector should call `dism.exe`.
- Each provisioned app appears as folders under `Program Files\WindowsApps`:
  - the main package, `<Name>_<version>_x64__<publisherId>`;
  - resource packages, `..._neutral_split.scale-125_...`;
  - the bundle, `<Name>_<version>_neutral_~_<publisherId>`.

  Frameworks have only a main package. Dropping the version, architecture and resource fields leaves the package name.

Applied to the test PC's own media. This is the custom 26100 Enterprise image of section 1.2, so the list below is not a stock list:

| Result | Value |
|---|---|
| Package folders in the image | 160, plus the `Deleted`, `Merged`, `Mutable`, `MutableBackup` and `Projected` folders |
| Distinct package names | 57 |
| Of those, provisioned on the PC today | 57 of 57 |
| Provisioned today but not in the image | 6: `Microsoft.MicrosoftEdge.Stable` (Edge's identity package), the four Windows App SDK runtime packages of section 6.1, and the user's WSL |
| Placeholder packages | `Microsoft.OutlookForWindows` and `MSTeams` are version `1.0.0.0` in the image. On the PC they are now provisioned as `1.2026.1026.100` and `26304.1215.5447.8183`, so updates after setup replaced the placeholders with the real apps. |
| `Microsoft.MicrosoftOfficeHub` | Version `18.2308.1034.0` in the image. On the PC it is now `159.0.4402.55`, with the display name "Copilot" (section 6.2). The image has no `Microsoft.Copilot` package. |
| Consumer apps on Enterprise media | Present: Solitaire, the Xbox apps, Clipchamp, Bing News, Bing Weather, Gaming app, Family and Dev Home |
| Edge | Present as the Win32 program (`Program Files (x86)\Microsoft\Edge`, `EdgeCore` 122.0.2365.106, `EdgeUpdate`, `EdgeWebView`), not as a package |

[MEASURED: test PC, build 26300, `dism /List-Image` output parsed in powershell.exe 5.1 and compared with `Get-AppxProvisionedPackage -Online`. Output in the scratchpad.]

What this settles, and what it does not:
- **By name, the provisioned list is the media list plus a few additions.** Store servicing changed versions and added four runtime packages. It removed no package name, but it changed what one package is (OfficeHub, next bullet). So one offline name list per media release, plus the serviced snapshot (section 10.3), is enough for names. Owner checks must still read the manifest (section 6.2). [INFERENCE: from the 57-of-57 match; one image only]
- **The Copilot app came later.** The OfficeHub row supports section 6.4. The media's Microsoft 365 hub package became the identity package of the Win32 Copilot app through an update after setup. [INFERENCE]
- **Enterprise media carries the consumer apps.** So the consumer apps are not, at least on this image, a Home and Pro difference. [ASSUMPTION: the custom builder left the app set alone. The bundle versions (`2024.401.6xx.0`) match the image's component date of 2024-04-01.] Stock media must confirm this.
- **The media lacks scheduled tasks and some setup-made folders:**
  - `Windows\System32\Tasks` in the image holds only empty folders. Setup, first sign-in or later events registered all 252 tasks on the PC.
  - The image's `%PROGRAMDATA%` lacks the five compatibility junctions (`Application Data`, `Desktop`, `Documents`, `Start Menu`, `Templates`), `Microsoft OneDrive`, `Packages` and `Whesvc`. Windows created them on the PC.

  So the offline pass gives packages, files, features, capabilities and hive keys. Task names and setup-made folders need the online snapshots. [MEASURED: the same listing compared with `Get-ScheduledTask` and `Get-ChildItem %PROGRAMDATA%`]
- **More evidence that the media is not stock.** Its `sources` folder holds only `$OEM$`, `boot.wim`, `ei.cfg`, `install.esd`, `lang.ini` and `setup.exe`. [MEASURED: `ls` of the media's `sources` folder] A `$OEM$` folder is the usual way to have Setup copy extra files into the installed system, so it is the likely route of the two `Setup\Scripts` files in section 1.2. [INFERENCE]

What Microsoft documents about Home and Pro apps:
- **No per-edition list.** The Windows apps overview only says how to list provisioned apps with `Get-AppxProvisionedPackage -Online`. [VERIFIED: https://learn.microsoft.com/en-us/windows/application-management/overview-windows-apps]
- **App installs after setup.** Home and Pro get consumer experiences such as "Start suggestions, Membership notifications, Post-OOBE app install and redirect tiles". The policy that turns them off, `Experience/AllowWindowsConsumerFeatures`, applies to Enterprise, Education and IoT Enterprise, not Pro. So Home and Pro can gain third-party apps after setup that no media lists. Fettle's `bloat.sponsored.*` items cover them, and `ads.consumer` is gated to the editions the policy supports. [VERIFIED: https://learn.microsoft.com/en-us/windows/client-management/mdm/policy-csp-experience] [MEASURED: catalog `editions` fields]
- **The setup region matters.** "Windows uses the region chosen by the customer during device setup to identify if the PC is in the EEA". That region "can only be changed by resetting the PC". In the EEA, Edge and Bing web search can be uninstalled. So the setup region is a baseline dimension. [VERIFIED: https://blogs.windows.com/windows-insider/2023/11/16/previewing-changes-in-windows-to-comply-with-the-digital-markets-act-in-the-european-economic-area/]
- **Home needs an online account.** Windows 11 Home "requires an internet connection and a Microsoft Account to complete device setup on first use". [VERIFIED: https://learn.microsoft.com/en-us/windows/whats-new/windows-11-requirements]
- **Dev Home is deprecated.** "Starting May 2025, Dev Home will no longer be supported as a feature in Windows 11." The test PC's 26100 media still provisions it. Whether 26200 and 26300 media do is open. [VERIFIED: https://learn.microsoft.com/en-us/previous-versions/windows/dev-home/]
- **Some features are Pro and above.** Client Hyper-V is "available in Windows Pro editions and greater". BitLocker To Go is available "in Windows Pro and above editions". Device encryption is "available on all Windows versions". [VERIFIED: windows-11-requirements; https://learn.microsoft.com/en-us/windows/security/operating-system-security/data-protection/bitlocker/] [ASSUMPTION: Home therefore lacks some feature, task and key names. Which ones is not known until the offline pass runs on a Home index.]

## 7. Startup, scheduled tasks, services and drivers

### 7.1 Startup entries

| Location | Entry | State | Owner | Fettle coverage |
|---|---|---|---|---|
| `HKCU\...\Run` | `OneDrive` (`%LOCALAPPDATA%\Microsoft\OneDrive\OneDrive.exe /background`) | enabled | Windows (inbox OneDrive) | `startup.<hash>` (low) |
| `HKLM\...\Run` | `SecurityHealth` (Windows Security tray) | enabled (StartupApproved first byte 04) | Windows | `startup.<hash>` (low). It is not labelled as Windows. |
| `HKLM\...\WOW6432Node\...\Run`, `RunOnce`, `Policies\...\Run`, Startup folders | empty (only `desktop.ini`) | - | - | provider covers them |
| Packaged StartupTask `MicrosoftOfficeHub` `WebViewHostStartupId` | enabled (2) | Windows (provisioned); on this PC the Copilot app (section 6.4) | **GAP** |
| Packaged StartupTask `PowerAutomateDesktop` `AutoStartTask` | enabled (2) | Windows (provisioned) | **GAP** |
| Packaged StartupTask `MicrosoftWindows.CrossDevice` `CrossDevice.Start` | enabled (2) | Windows (provisioned) | **GAP** |
| Packaged StartupTask `MSTeams` `TeamsTfwStartupTask` | enabled (2) | Windows (provisioned) | **GAP** |
| Packaged StartupTask `Claude` `ClaudeStartup` | enabled (2) | User | **GAP** |
| Packaged StartupTasks of `GamingApp`, `Todos`, `WindowsTerminal`, `YourPhone` | disabled (0) | Windows | **GAP** (nothing to do) |

Packaged-app task states live under `HKCU\Software\Classes\Local Settings\Software\Microsoft\Windows\CurrentVersion\AppModel\SystemAppData\<PackageFamilyName>\<TaskId>` in the `State` value. Some tasks also carry `UserEnabledStartupOnce` and `ShowNotification`, and `YourPhone` carries `LastDisabledTime`. The key is in the user's `UsrClass.dat` (the `Local Settings` part of `HKCU\Software\Classes`), not in `NTUSER.DAT`. Code that reads other users' profiles must load `UsrClass.dat`. [MEASURED: test PC, build 26300, `reg query`; `Get-ItemProperty` on Run keys, StartupApproved and every `SystemAppData\*\*` key]

A community report says Task Manager switches this `State` value between 1 (disabled) and 2 (enabled) for the Teams task. That supports, but does not prove, the write that Recommendation 4 proposes. [COMMUNITY: https://learn.microsoft.com/answers/questions/848850/autoruns-appears-to-not-detect-all-startup-items-e.html]

The states are:

| State | Name | Meaning |
|---|---|---|
| 0 | Disabled | The task is disabled |
| 1 | DisabledByUser | Only the user can re-enable it |
| 2 | Enabled | The task is enabled |
| 3 | DisabledByPolicy | Disabled by an administrator or policy |
| 4 | EnabledByPolicy | Enabled by an administrator or policy |

[VERIFIED: https://learn.microsoft.com/en-us/uwp/api/windows.applicationmodel.startuptaskstate]

A fresh 26H2 Enterprise profile therefore starts six things at sign-in: two Run entries and four packaged tasks. Task Manager shows all of them, but Fettle's provider sees only the two Run entries.

### 7.2 Scheduled tasks

| Count | Value |
|---|---|
| Total tasks | 251 (209 enabled) at first measurement; 252 (210 not disabled) a day later |
| Under `\Microsoft\` | 247, in 112 folders under `\Microsoft\Windows` |
| Outside `\Microsoft\` | 4 at first measurement; 5 a day later |

| Task outside `\Microsoft\` | Owner | Fettle today | Better label |
|---|---|---|---|
| `\MicrosoftEdgeUpdateTaskMachineCore{GUID}` | Edge Update | `task.<hash>`, moderate (updater) | "Microsoft Edge, WebView2 and Copilot updates" |
| `\MicrosoftEdgeUpdateTaskMachineUA{GUID}` | Edge Update | `task.<hash>`, moderate | same |
| `\OneDrive Standalone Update Task-<user SID>` | OneDrive | `task.<hash>`, moderate | "OneDrive updates (this user)" |
| `\OneDrive Reporting Task-<user SID>` (appeared on day 3) | OneDrive: runs `%LOCALAPPDATA%\Microsoft\OneDrive\OneDriveStandaloneUpdater.exe /reporting` | `task.<hash>`, moderate | "OneDrive reporting (this user)" |
| `\SoftLanding\<user SID>\SoftLandingCreativeManagementTask` | Windows (tips and suggestions content) | `task.<hash>`, low | "Windows tips content" |

[MEASURED: test PC, build 26300, `Get-ScheduledTask` (first pass and again on 2026-12-14); Fettle's `Get-FettleScheduledTaskItems` read in `Fettle.ps1`]

All five outside `\Microsoft\` belong to Windows or Microsoft. The OneDrive reporting task is a live example of a late arrival that an idle snapshot must catch (section 10.3). Their names hold GUIDs and SIDs, so a reference must normalize them (section 10.5).

### 7.3 Services

| Count | Value |
|---|---|
| `Win32_Service` | 279: Auto 67, Manual 202, Disabled 10; 102 running |
| Per-user service instances (`_xxxxx` suffix) | 24, from 16 templates |
| Non-Windows services on this PC | VM: `BalloonService`, `VirtioFsSvc`. User: `CoworkVMService` (Claude package), `WSLService`. |
| Microsoft services outside `System32` | `edgeupdate`, `edgeupdatem`, `MicrosoftEdgeElevationService`, `MicrosoftCopilotElevationService`, `WMPNetworkSvc`, Defender `WinDefend`, `WdNisSvc`, `MDCoreSvc` (run from `%PROGRAMDATA%\Microsoft\Windows Defender\Platform\4.18.26110.10-0`), `Sense` |
| `Win32_SystemDriver` | 419 |
| Keys under `HKLM\SYSTEM\CurrentControlSet\Services` | 777 |

So Windows plus Microsoft apps account for 275 service entries, or 251 without per-user instances. [MEASURED: test PC, build 26300, `Get-CimInstance Win32_Service`, `Win32_SystemDriver`, `Get-ChildItem HKLM:\SYSTEM\CurrentControlSet\Services`]

Defender runs from a versioned folder under `%PROGRAMDATA%`, not `%ProgramFiles%`. A service-path heuristic that flags "services outside Program Files or System32" would flag Defender. [INFERENCE]

### 7.4 Drivers

`pnputil /enum-drivers` lists 14 `oem*.inf` packages:

| Package | Provider | Signer |
|---|---|---|
| `oem0`, `oem2` to `oem12` (VirtIO) | Red Hat, Inc. or QEMU | Microsoft Windows Hardware Compatibility Publisher |
| `oem1` `prnms009.inf` (printer) | Microsoft | Microsoft Windows |
| `oem13` `voiceclarityep_audio_component.inf` (audio effect) | Microsoft Corporation | Microsoft Windows Hardware Compatibility Publisher |

[MEASURED: test PC, build 26300, `pnputil /enum-drivers`]

So `oem*.inf` does not mean third-party, and the signer does not separate Microsoft from third parties either: WHQL-signed third-party drivers carry the same "Microsoft Windows Hardware Compatibility Publisher" signer as Microsoft's own audio effect. The provider name is the field that separates them. `sto.drivers.old` today keys only on `Inbox = false`, so a superseded Microsoft `oem` package would be a candidate. Driver reports and `sto.drivers.old` should show the provider and label Microsoft-provided packages. [MEASURED: read `Fettle.ps1` `Invoke-FettleHandler_DriverStoreOld`] [INFERENCE]

## 8. Registry

### 8.1 `HKLM\SOFTWARE` top-level keys (19)

| Key | Origin | Notes |
|---|---|---|
| `Classes` | Image | 3,699 subkeys (509 file extensions, 3,190 other names, mostly ProgIDs); COM: 7,050 `CLSID`, 26,440 `Interface`, 258 `TypeLib`, 589 `AppID`. `WOW6432Node\Classes` adds 5,443 `CLSID` and 24,959 `Interface` keys. |
| `Clients`, `DefaultUserEnvironment`, `ODBC`, `OpenSSH`, `Partner` (Wallet), `Policies`, `RegisteredApplications`, `Setup`, `WOW6432Node` | Image | `WOW6432Node` holds Classes, Clients, Intel, Microsoft (171), ODBC, Policies and RegisteredApplications |
| `Microsoft` | Image | 250 subkeys: 169 keep the image date, 81 were written after setup |
| `Google` | Image | `Chrome\NativeMessagingHosts\com.microsoft.browsercore` points to `%WINDIR%\BrowserCore\manifest.json` (Windows sign-in). `com.microsoft.defender.browser_extension.native_message_host` points to the Defender platform folder. |
| `Mozilla` | Setup | `NativeMessagingHosts` for the Defender browser extension. Last written 2026-12-12 03:50Z, 4 minutes before `InstallDate` (03:54Z) in the same clock domain, so during setup or OOBE. |
| `Intel` | Image | `PSIS\PSIS_DECODER` |
| `OEM` | Image | `ADC`, `Cellular` |
| `GitForWindows`, `GitHub`, `Node.js` | User | |
| `VirtIO-FS` | VM | |

[MEASURED: test PC, build 26300, `Get-ChildItem HKLM:\SOFTWARE`, key last-write times via `RegQueryInfoKey`, `SubKeyCount` of the COM keys]

### 8.2 `HKCU\Software` top-level keys (18)

| Key | Origin | Notes |
|---|---|---|
| `AppDataLow` (IME, Internet Explorer), `Classes` (697 subkeys, including VS Code and Python ones), `Microsoft` (71 subkeys at first measurement, 72 on 2026-12-14), `Policies` (SystemCertificates), `RegisteredApplications`, `Wow6432Node` | Logon | |
| `ChangeTracker` | Logon | Creator not identified |
| `Google` | Logon and User | `Chrome\NativeMessagingHosts` for BrowserCore (Windows) and `com.microsoft.onedrive.nucleus.auth.provider` (OneDrive; points to `%LOCALAPPDATA%\Microsoft\OneDrive\23.081.0416.0001\...`, which exists). `Chrome\Extensions` holds two empty subkeys written by a user app. |
| `ArcBrowser`, `BraveSoftware`, `Chromium`, `Island`, `Opera Software`, `Palo Alto Networks`, `Vivaldi` | User | Empty `NativeMessagingHosts` keys, all written at 2026-12-11 20:33Z, the minute the Claude MSIX package folder was created. None of these browsers is installed. [INFERENCE: the Claude app wrote them] |
| `Node.js`, `Pester`, `Python` | User | |

The 71 subkeys of `HKCU\Software\Microsoft` are: Accessibility, Active Setup, ActiveSync, Assistance, AuthCookies, Avalon.Graphics, Clipboard, CommsAPHost, Copilot, CTF, Edge, EdgeUpdate, EdgeWebView, EventSystem, F12, Feeds, FTP, GameBar, GameBarApi, IdentityCRL, IME, input, InputMethod, InputPersonalization, Installer, Internet Connection Wizard, Internet Explorer, Keyboard, LanguageOverlay, Lighting, LiveCaptions, MediaPlayer, MobilePC, MSF, Multimedia, Narrator, Office, OneDrive, Osk, Personalization, Phone, Pim, Poom, PowerShell, RAS AutoDial, Remote Assistance, ScreenMagnifier, Sensors, SkyDrive, Speech, Speech Virtual, Speech_OneCore, Spelling, SQMClient, StigRegKey, SystemCertificates, TabletTip, Terminal Server Client, Touchpad, UEV, Unified Store, Unistore, UserData, WAB, WcmSvc, Windows, Windows NT, Windows Search, Windows Security Health, Wisp, RestartManager.

All 71 carry post-setup last-write times. Beware the clock skew of section 1.2: compared with the raw `InstallDate`, 19 of 73 keys counted on day 3 appear to predate setup, because they were written at first sign-in after the clock moved 8 hours back. Any "written after install" test must allow for that. [MEASURED: test PC, build 26300, `Get-ChildItem HKCU:\Software`, `RegQueryInfoKey` via P/Invoke in powershell.exe 5.1; earliest HKCU write 2026-12-11 20:01Z versus `InstallDate` 2026-12-12 03:54:48Z]

### 8.3 Uninstall entries

| Hive | Count | Windows entries | Other entries |
|---|---|---|---|
| `HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall` | 28 | 13 stubs with no `DisplayName` and no `UninstallString`: `AddressBook`, `Connection Manager` (`SystemComponent`=1), `DirectDrawEx`, `DXM_Runtime`, `Fontcore`, `IE40`, `IE4Data`, `IE5BAKEX`, `IEData`, `MobileOptionPack`, `MPlayer2`, `SchedulingAgent`, `WIC` (`NoRemove`=1). Also `mstsc-4b0a31aa-df6a-4307-9b47-d5cc50009643`: no `DisplayName`, but `UninstallString` `"%WINDIR%\System32\mstsc.exe" /uninstall` and `Publisher` Microsoft Corporation. | User: `Git_is1`, 9 Python 3.13 component MSIs (`SystemComponent`=1), Node.js, GitHub CLI, WSL 3.0.5 MSI. VM: VirtIO driver installer. |
| `HKLM\SOFTWARE\WOW6432Node\...\Uninstall` | 18 | The same 13 stubs; `Microsoft Edge Update` (no `DisplayName`, no `UninstallString`, `NoRemove`=1); Microsoft Edge (`NoRemove`=1); Microsoft EdgeWebView (`SystemComponent`=1, `NoRemove`=1); `Microsoft Copilot` (Win32, `DisplayName` "Copilot") | User: Python Launcher |
| `HKCU\...\Uninstall` | 3 | `OneDriveSetup.exe` | User: VS Code (user install), Python 3.13 |

MSIX apps (Claude, PowerShell 7) have no Uninstall key. [MEASURED: test PC, build 26300, `Get-ChildItem` on the three Uninstall keys and `Get-ItemProperty` on every entry]

27 Windows entries have no `UninstallString`: the 13 stubs in each view plus `Microsoft Edge Update`. A cleaner that calls such an entry "broken" would flag 27 Windows keys on a clean PC. A rule keyed on "no `DisplayName`" would also catch `mstsc`. Fettle's `Get-FettleUninstallEntries` already skips entries with no `DisplayName`, with `SystemComponent`=1 or with a `ParentKeyName`. [INFERENCE] [MEASURED: read `Fettle.ps1` `Get-FettleUninstallEntries`]

### 8.4 Other counts, hive sizes and timestamps

| Item | Value |
|---|---|
| Windows Installer products registered | 14: 4 per-machine (`UserData\S-1-5-18`, `HKLM\SOFTWARE\Classes\Installer\Products`) and 10 per-user (Python 3.13; `HKCU\Software\Microsoft\Installer\Products`) |
| `SharedDLLs` values | 12 in the 64-bit view and 26 in `WOW6432Node`. **All 38 point to missing files**: .NET Framework 1.0.3705 and 1.1.4322 DLLs and type libraries under `%WINDIR%\Microsoft.NET\Framework`. |
| `Installer\Folders` values | 995, none missing |
| App Paths | HKLM 18 and WOW6432Node 18, each with 6 keys that have no default (target) value: `cmmgr32.exe`, `dfshim.dll`, `fsquirt.exe`, `install.exe`, `setup.exe`, `table30.exe`. HKCU 22, with 1 such key: `OneDriveFileLauncher.exe`. No App Paths target is missing. |
| COM servers (`InprocServer32`, `LocalServer32`) | 64-bit view: 6,618, of which 4 point to missing files. 32-bit view: 5,217, of which 36 point to missing files (details in 8.5). |
| Type libraries (`TypeLib\...\win32`, `win64`) | 868 paths; 2 Windows ones are missing (`%WINDIR%\SysWOW64\LocationFramework.dll`, `%WINDIR%\SysWOW64\slui.exe`), and 1 only looks missing (section 8.7) |
| Hive files | SOFTWARE 118.8 MB, COMPONENTS 116.2 MB, SYSTEM 15.8 MB, DRIVERS 5.2 MB |
| User hives | `NTUSER.DAT` 1.5 MB, `UsrClass.dat` 2.2 MB; Default `NTUSER.DAT` 0.2 MB |
| Key names to depth 3 under `HKLM\SOFTWARE` and `HKCU\Software` | 47,033 (3.3 MB as JSON, 805 KB gzipped) |
| COM key names alone (64-bit `CLSID`, `Interface`, `TypeLib` and `AppID` only) | 34,337 names; 1,306 KB sorted, 651 KB gzipped. The 32-bit view adds 5,443 `CLSID` and 24,959 `Interface` names. |
| HKLM key timestamps | 169 of 250 keys under `HKLM\SOFTWARE\Microsoft` (164 at 2024-04-01, 5 at 2025-08-13) and 139 of 171 under `WOW6432Node\Microsoft` keep the image date |
| HKCU key timestamps | All 71 HKCU ones were rewritten after setup |

[MEASURED: test PC, build 26300, `reg query`, `Get-ItemProperty` and `Test-Path` on every `SharedDLLs` value, App Paths default value, `CLSID\*\InprocServer32` and `LocalServer32` default value and `TypeLib` path (both views, 16 s in total); `Get-Item` sizes; `RegQueryInfoKey`; export to scratch; `GZipStream` of the sorted COM names]

Consequences:
- **HKLM timestamps** are a usable but weak "came with Windows" hint. **HKCU timestamps carry no such signal.** [INFERENCE: from the counts above]
- **Deleting orphan keys saves no meaningful disk space.** The user hive is 1.5 MB. A hive file probably does not even shrink when keys are deleted; free cells are reused or reclaimed when Windows reorganizes the hive. [ASSUMPTION: not checked against a Microsoft source] The benefit of the user's "abandoned registry entries" feature is tidiness and fewer dead references (broken "Open with" entries, dead App Paths, stale file associations). Fettle should describe it that way, not as a speed-up. [INFERENCE]
- **Windows itself leaves dead references.** A clean, three-day-old Windows has 38 dead `SharedDLLs` values, 40 COM registrations and 2 type libraries pointing to missing files, and 13 App Paths keys with no target. They have been harmless for years. A cleaner that "fixes" them gains nothing and risks breaking servicing. [MEASURED: above] [INFERENCE]

### 8.5 Traps for an abandoned-entry cleaner, seen on a clean PC

| Pattern a naive cleaner uses | False positive on this PC |
|---|---|
| "Vendor key with no product of that vendor installed" | `HKLM\SOFTWARE\Google`, `HKLM\SOFTWARE\Mozilla`, `HKCU\Software\Google` (Windows sign-in and Defender hosts); `HKLM\SOFTWARE\Intel`, `OEM`, `Partner` (image) |
| "Uninstall entry with no uninstaller" | 27 Windows entries (section 8.3) |
| "Empty key" | Chrome `Extensions` subkeys (an installed app's) and empty `NativeMessagingHosts` keys (an installed app's). Both stop being orphans only when that app is uninstalled. |
| "Key points to a versioned folder" | The Defender host points to `Platform\4.18.26110.10-0`, and Defender rewrites it on update. The OneDrive host points to `23.081.0416.0001`. They are valid today and may dangle between an update and the next rewrite. |
| "Task or service in an odd place" | Edge Update and OneDrive tasks with GUIDs and SIDs in their names; Defender services in `%PROGRAMDATA%` |
| "Shared DLL count for a missing file" | All 38 `SharedDLLs` values (.NET 1.0 and 1.1, Windows' own) |
| "COM class whose server file is missing" (64-bit view) | `{D726464B-98F1-4627-86CD-4A082A1E5307}` "MoUsoCoreWorker COM class" (Update Orchestrator): `LocalServer32` is `%WINDIR%\System32\mousocoreworker.exe`, but the binary now lives in `%WINDIR%\UUS\amd64`. `{A530D54A-DBA0-4b17-9F99-51A7A2CC17CA}` "Tethering Setting Handler" (`TetheringSettingHandler.dll`). Two Edge Update proxy classes pointing to `psmachine_64.dll` in removed EdgeUpdate version folders 1.3.185.27 and 1.3.323.19. |
| "COM class whose server file is missing" (32-bit view) | 36 entries: 34 Windows classes that point to `%WINDIR%\SysWOW64` binaries that exist only as 64-bit files in `System32` (28 distinct files, for example `wlansvc.dll`, `CapabilityAccessManager.dll`, `smartscreen.exe`, ten `Midi2.*` transports, and `Speech_OneCore\Common\SpeechRuntime.exe` for seven classes), and the two 32-bit Edge Update proxies |
| "App Paths key with no target" | 6 + 6 Windows keys (`cmmgr32.exe`, `dfshim.dll`, `fsquirt.exe`, `install.exe`, `setup.exe`, `table30.exe`) and the inbox OneDrive's `OneDriveFileLauncher.exe` |
| "Type library file missing" | `LocationFramework.dll` and `slui.exe` under `%WINDIR%\SysWOW64` (Windows'). The DAO 3.6 type library only looks missing to a 64-bit checker (section 8.7). |

[MEASURED: test PC, build 26300, `Get-ChildItem -Recurse` on the keys above with `Test-Path` on every referenced file; for COM, every `InprocServer32` and `LocalServer32` default value in `HKLM\SOFTWARE\Classes\CLSID` and `HKLM\SOFTWARE\WOW6432Node\Classes\CLSID`, read unexpanded, then expanded, unquoted and tested, with a `System32`-to-`SysWOW64` retry for the 32-bit view]

None of these Windows entries is in a depth-2 reference, none has an owner the checks of section 10.5 would find, and all point to missing files. So all of them would pass the three tests as designed in the first version of this note. That is why the COM, `SharedDLLs`, Windows Installer and App Paths namespaces need the hard exclusions of 8.6, not just a reference lookup. [INFERENCE]

### 8.6 Microsoft's position, and what the opt-in registry cleaner must exclude

Microsoft's primary statement on the risk is KB2563254, "Microsoft support policy for the use of registry cleaning utilities". REFERENCE.md section 6 cites it for refusing registry cleaning. [VERIFIED (when REFERENCE.md was written): https://support.microsoft.com/kb/2563254] On 2026-12-14 the `kb/2563254` URL and a `support.microsoft.com/topic/` URL for the article both resolved to the generic "Windows help and learning" page, and no current Microsoft URL was found. [MEASURED: WebFetch of both URLs] Third-party quotes of the article agree on its content: Microsoft does not support registry cleaners and is not responsible for problems they cause; changes they make can leave Windows unstable enough to need a reinstall; and Microsoft cannot promise those problems can be fixed. [COMMUNITY: https://www.thewindowsclub.com/microsoft-support-registry-cleaners-windows]

The user has chosen to offer abandoned-entry removal anyway, as an opt-in setting. These are the guardrails the evidence on this PC supports:

| Rule | Why |
|---|---|
| **Never a candidate**, whatever the three tests say: everything under `HKLM\SOFTWARE\Classes`, `HKCU\Software\Classes` and both `WOW6432Node\Classes` views (`CLSID`, `Interface`, `TypeLib`, `AppID`, ProgIDs, file extensions, `Applications`), `SharedDLLs`, everything under `Installer` (machine and user), Windows' own App Paths, `Component Based Servicing`, `Appx`, `AppModel`, services and drivers | Windows' own entries in these namespaces already dangle on a clean PC (8.5). A name-only reference cannot vouch for them: the 64-bit COM names alone are 651 KB gzipped. Breaking a COM registration of a Windows component can break servicing. |
| **Never a candidate:** a key owned by `TrustedInstaller`, a key with a protected (non-inherited) DACL, or a key whose DACL does not grant `BUILTIN\Administrators` delete rights. Fettle never takes ownership of a key and never changes a key's ACL to delete it. Owner `SYSTEM` alone is not a reason to refuse: keys written by MSI installers are SYSTEM-owned (here `Node.js` and `GitHub`, while `GitForWindows` is owned by Administrators). | 6,702 of the 7,050 64-bit `CLSID` keys have protected DACLs. The one examined (`MoUsoCoreWorker`) is owned by `NT SERVICE\TrustedInstaller` and grants Administrators only read access. Such keys are Windows'. |
| **Never a candidate:** keys under Fettle's `RegDeny` roots (`HKLM\SYSTEM`, `SECURITY`, `SAM`, `HARDWARE`, `BCD00000000`) or a `RegProtected` key itself | Existing guard; unchanged |
| **Allowed namespaces only**, each with its own owner rule: vendor keys under `HKLM\SOFTWARE`, `HKLM\SOFTWARE\WOW6432Node` and `HKCU\Software` (depth 1 and 2); per-app App Paths keys that are not in the reference; Uninstall entries whose `InstallLocation` and uninstaller are both gone; Run-key values whose target is gone | These are where real leftovers of uninstalled apps sit, and the reference can vouch for them at depth 2 |
| **Show, never select.** No preset turns the cleaner on. Each candidate shows its evidence (not in reference, no owner, which path is missing and how it was resolved), last-write time and size. KB2563254's position is stated in the setting's help text. | The benefit is tidiness, not speed (8.4) |
| **Journal with full fidelity** (8.8), restore with `-Restore`, and verify the restore in the self-test corpus | `reg export` loses owner and ACL |

[INFERENCE: each rule follows from the measurements in 8.4, 8.5 and this section] [MEASURED: test PC, build 26300, `GetAccessControl()` on every `HKLM\SOFTWARE\Classes\CLSID` subkey (6,702 of 7,050 with `AreAccessRulesProtected`), `Get-Acl` on the `MoUsoCoreWorker` class key and on the top-level vendor keys in powershell.exe 5.1; read `Fettle.ps1` `$script:FettleRegDenyRoots` and `RegProtected`]

A Bloom filter of the COM names would be an alternative to the hard exclusion: about 41 KB at a 1% false-positive rate for 34,337 names, and a false positive errs toward "ships with Windows", the safe side. [INFERENCE: standard Bloom sizing, m = -n ln p / (ln 2)^2] This note recommends the hard exclusion, because COM leftovers of uninstalled apps give no disk benefit and the reference would still not tell Windows' own dangling classes apart.

### 8.7 Traps for the "referenced file is missing" test

A live entry can look dead when its path is resolved the wrong way. Each trap below must be handled before Fettle calls a target missing. When a path cannot be resolved with certainty, the answer is "unknown", which means "not a candidate".

| Trap | Example or evidence | Rule |
|---|---|---|
| WOW64 environment expansion | In a 32-bit process `%ProgramFiles%` and `%CommonProgramFiles%` expand to the `(x86)` folders. On this PC the DAO 3.6 type library is registered as `%CommonProgramFiles%\Microsoft Shared\DAO\dao360.dll`. A 64-bit check finds nothing; the file exists under `%CommonProgramFiles(x86)%`. [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/winprog64/wow64-implementation-details] [MEASURED: test PC, build 26300, `Test-Path` from 64-bit PowerShell and `ExpandEnvironmentVariables` in 32-bit powershell.exe] | Expand in the bitness of the consumer: 32-bit for `WOW6432Node` keys and `win32` type libraries. Test both views before calling a file missing. |
| WOW64 file-system redirection | A 32-bit process that opens `%WINDIR%\System32\x` gets `%WINDIR%\SysWOW64\x`. A 64-bit process does not. | Fettle runs 64-bit; map `System32` to `SysWOW64` for 32-bit entries, and use `Sysnative` only from 32-bit code. |
| WOW64 registry redirection | `HKLM\SOFTWARE` seen from a 32-bit process is `WOW6432Node`; `Classes` keys are partly shared between views. | Open keys with an explicit view (`RegistryView.Registry64` or `Registry32`) and record the view in the journal. |
| Unexpanded `REG_EXPAND_SZ` | `%SystemRoot%`, `%ProgramFiles%`, `%LOCALAPPDATA%` in values | Read with `DoNotExpandEnvironmentNames`, then expand for the right user and bitness. |
| Per-user variables while elevated as another admin | `HKCU` and `%LOCALAPPDATA%` then belong to the elevated account, not the signed-in user. Fettle already detects this (`ElevatedOther`). | Skip every per-user candidate when `ElevatedOther` is true, as per-user items already do. |
| Mapped network drives | Drive mappings belong to a logon session, and an elevated process can run in a different one. Microsoft documents that an elevated prompt does not see the user's mapped drives when UAC prompts for credentials. [VERIFIED: https://learn.microsoft.com/en-us/troubleshoot/windows-client/networking/mapped-drives-not-available-from-elevated-command] | A path on a drive letter that is not a local fixed volume, or a UNC path, is "unknown". |
| Removable, offline or locked volumes | A USB drive, an unmounted volume or a BitLocker-locked data volume | A path on any volume that is not present, mounted and unlocked is "unknown". |
| 8.3 short names | `%SystemDrive%\PROGRA~2\...` | Resolve with `GetLongPathName`; failure means "unknown", not "missing". |
| Unquoted command lines with spaces | `%ProgramFiles%\App\app.exe /x` without quotes, once expanded. `CreateProcess` itself tries several splits. [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-createprocessw] | Try every split `CreateProcess` would try; "missing" only if all are missing. |
| Host programs | `rundll32.exe x.dll,Entry`, `msiexec.exe /x {GUID}`, `svchost.exe -k group`, `regsvr32`, `cmd /c`, `powershell -File` | The target is the argument, not the host. If the argument cannot be parsed, the answer is "unknown". For `msiexec`, ask Windows Installer whether the product is registered. |
| Bare file names | `InprocServer32` = `combase.dll` | Search the system directories the loader would search; a bare name that is not found is "unknown". |
| Version-folder churn | Defender `Platform\<ver>`, OneDrive `<ver>`, Edge Update `<ver>` | Never a candidate while the vendor's current folder exists (owner rule). |

[INFERENCE: each rule follows from the trap in its row, except where a source or measurement is cited]

### 8.8 Backing up registry keys with full fidelity

`reg export` writes a `.reg` file with key paths and values only. It holds no owner, no ACL and no key flags. [MEASURED: test PC, build 26300, `reg export` of `HKLM\...\App Paths\fsquirt.exe` to the scratch folder: the file holds one key line and one value line] `reg import` of that file recreates missing keys with inherited ACLs and merges into existing keys rather than replacing them. [INFERENCE: a `.reg` file has no security data to apply, and its syntax only deletes what it names with a `-` prefix] So restoring a deleted key with a protected DACL (95% of the 64-bit `CLSID` keys here) would leave it with weaker, inherited permissions.

Microsoft's API alternatives:
- `RegSaveKeyEx` saves a key with its subkeys and values to a hive file. It needs `SeBackupPrivilege`, fails if the file exists, and "saves only nonvolatile keys". [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/api/winreg/nf-winreg-regsavekeyexw]
- `RegRestoreKey` "replaces the keys and values below the specified key" with those in the file. It needs `SeRestorePrivilege` and `SeBackupPrivilege`, and fails if subkeys are open unless forced. [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/api/winreg/nf-winreg-regrestorekeyw]
- Microsoft notes that using the two together to copy subtrees "is not recommended", because it "does not trigger notifications and can invalidate handles used by other applications". [VERIFIED: RegSaveKeyEx page]
- [ASSUMPTION: a saved hive file keeps each key's security descriptor, because the hive format stores security cells; Microsoft's API pages do not say so. Test on a VM.]

Recommended journal entry for each deleted key:
1. Refuse the key if it is volatile or a symbolic-link key; neither round-trips through a hive file or a `.reg` file. [VERIFIED: volatile keys, RegSaveKeyEx page] [ASSUMPTION: link keys; detection needs `NtQueryKey` flags]
2. Record the key's view (64 or 32), owner and full SDDL, and the same for every subkey.
3. Save the subtree with `RegSaveKeyEx` to the journal, plus a `.reg` export for people to read.
4. On `-Restore`: create the key, restore the subtree with `RegRestoreKey`, then reapply the recorded owner and SDDL to every key, and compare against the journal. Report any difference.

[INFERENCE: this order keeps a human-readable copy and the exact permissions; the VM test in Open questions must confirm it]

## 9. What grows over time

This PC is two to three days old, so rates are not measured. The table gives what each mechanism had reached after two days, the bound Microsoft sets, and Fettle's coverage. A longitudinal measurement is listed under Open questions.

| Grows | After 2 days | Bound or self-cleaning | Fettle |
|---|---|---|---|
| Delivery Optimization cache | 2.3 GB allocated (5.7 GB logical) | 3-day age, 20% of free space [VERIFIED: DO reference] | `sys.deliveryopt` |
| `pagefile.sys` | 3.2 GB | System-managed: grows and shrinks with demand | none (by design) |
| WinSxS (each cumulative update) | 12.0 GB; 578 MB pending delete | Old versions removed 30 days after update [VERIFIED: WinSxS cleanup page] | `wu.componentcleanup`, `wu.resetbase` |
| Defender definitions, scans and platforms | 1.1 GB; 3 platform versions | Managed by Defender | never |
| Edge and Copilot side-by-side versions | 2 versions each | Updater removes the old one | none needed |
| Event logs | Security log full at 20 MB in 2 days; PowerShell logs full at 15 MB | Each log capped and overwritten (Application, System, Security 20 MB; Setup 1 MB) | `log.eventlogs` (high) |
| `%WINDIR%\Logs\CBS` | 93 MB logical | Rotated into CAB archives (`CbsPersist`) [ASSUMPTION: not observed in 2 days] | `log.cbs` |
| Prefetch | 481 files | Managed by Windows | `log.prefetch` |
| `%WINDIR%\Temp`, `SystemTemp` | 48 MB, 18 MB | Not cleaned by default (Storage Sense runs only when low) | `sys.temp.windows`; **GAP** for SystemTemp |
| `%TEMP%` (user) | 4.5 GB | Not cleaned by default; almost all from user tools here, some of it live tool state (section 4.5) | `sys.temp.user` (age gate) |
| `%WINDIR%\Installer` | 434 MB (user MSIs) | Never cleaned; grows with each MSI and patch | never (refused by design) |
| `%LOCALAPPDATA%\Package Cache` | 29 MB | Never cleaned | never |
| App caches (Edge, npm, pip, WinGet) | Edge 53 MB of cache; WinGet 428 MB in `%TEMP%` | App-specific | `browser.edge.cache`, `app.dev.*`, `sys.temp.user` |
| Driver store | 738 packages | Old versions kept until removed | `sto.drivers.old` (high) |
| `Windows.old` | none | Feature upgrades only; removed after the rollback window (about 10 days) | `sto.cleanmgr.windowsold` (high) |
| Leftovers of uninstalled apps (AppData, ProgramData, registry) | none yet | Never cleaned by Windows | **GAP**: needs the reference and owner checks (section 10) |

[MEASURED: test PC, build 26300, custom measurer; `Get-WinEvent -ListLog`; `Get-ChildItem`] Sources are cited in the rows.

Changes seen between the first measurement (day 2) and a recount on 2026-12-14 (day 3):

| Item | Day 2 | Day 3 | Why |
|---|---|---|---|
| `pagefile.sys` | about 3.2 GB | 4,841 MB | System-managed size |
| Delivery Optimization cache | 2.36 GB | 1.67 GB | 3-day expiry |
| Prefetch `.pf` files | 481 | 490 | New programs run |
| Scheduled tasks | 251 | 252 | New `OneDrive Reporting Task-<SID>` |
| `HKCU\Software\Microsoft` subkeys | 71 | 72 | New per-user settings |
| `DriverStore\FileRepository` folders | 738 | 738 | No change (one recount the same day reported 752; two recounts here, with `Get-ChildItem -Directory` and `[IO.Directory]::GetDirectories`, gave 738) |

[MEASURED: test PC, build 26300, `Get-ChildItem %SystemDrive%\ -Force -File`, `Get-DeliveryOptimizationPerfSnap`, `Get-ChildItem %WINDIR%\Prefetch`, `Get-ScheduledTask`, `RegistryKey.SubKeyCount`, `[IO.Directory]::GetDirectories`]

What makes a two-year-old PC feel less new than a fresh one is mostly in the last rows. Those are app leftovers, app caches and startup or background items that apps add. Windows' own growth is bounded. [INFERENCE: every Windows mechanism above has a cap or a scheduled cleanup; the unbounded ones are app-made]

## 10. A per-build fresh-install reference for cleaning

### 10.1 Purpose and non-goals

**Purpose.** Let Fettle say, for any folder, key, task, service, startup entry, package or Uninstall entry: "this ships with Windows", "this belongs to an installed program", or "nothing owns this". It also lets Fettle offer an "added since Windows was installed" view.

**Non-goals:**
- The reference never authorizes a delete by itself.
- It is not a security baseline. It says nothing about settings values, which are Palisade's area.
- It does not replace Fettle's deny zones.

### 10.2 What to capture

Names and structure only, never file contents and never values that hold user data.

| Set | Key | Normalization | Size on the test PC (gzip) |
|---|---|---|---|
| Provisioned and installed AppX | `PackageFamilyName`, SignatureKind, NonRemovable, IsFramework | Drop version and architecture | 4.5 KB (all packages) |
| Services | Service name, start type, image path template | Strip per-user `_xxxxx` suffix | 2.2 KB |
| Scheduled tasks | Path and name | Replace `{GUID}` and `S-1-5-21-...` with tokens | 3.8 KB |
| Startup entries | Location, value name, command template | Paths as environment variables | under 1 KB |
| Uninstall keys | Key name, DisplayName, SystemComponent | Version tokens | under 1 KB |
| Registry structure | Key names under `HKLM\SOFTWARE`, `HKLM\SOFTWARE\WOW6432Node`, `HKCU\Software` to depth 2; App Paths; Run keys; native messaging hosts. **Not** the COM namespaces, ProgIDs, file associations, `SharedDLLs` or `Installer` data: the abandoned-entry cleaner never acts there (section 8.6), so the reference does not need them. | Version, GUID, SID and locale tokens | estimate 20 to 40 KB; depth 3 is 805 KB, too large to embed, and 651 KB of that is COM names |
| Folders | Names under `%WINDIR%` (depth 2), `%ProgramFiles%`, `%ProgramFiles(x86)%`, `%PROGRAMDATA%` (depth 3), Default profile, new profile `AppData` (depth 3) | Version folders, locale folders | estimate 30 to 60 KB |
| Optional features and capabilities | Name and state | Language tag token | under 2 KB |
| Driver packages | Original INF name and provider | - | under 1 KB |
| Identity | Family, build, UBR, edition, language, architecture, media SHA256; per online capture also firmware, TPM, Secure Boot, VBS state, encryption state, PITR state, setup region and account type (section 10.8.6) | - | - |

[MEASURED: test PC, build 26300, gzip -9 of the scratch exports for AppX, services, tasks and registry] Folder and depth-2 registry sizes are estimates [INFERENCE: scaled from the depth-3 export].

### 10.3 Capture procedure (reproducible)

Run this on a maintainer's machine, never on a user's PC:

1. **Get the media.**
   - Consumer editions: download the multi-edition ISO from Microsoft and check its SHA256 against the published table. [VERIFIED: https://www.microsoft.com/en-us/software-download/windows11] The download page does not list the editions. A third-party check of the current 26H2 en-US ISO lists 11 editions: Home, Home N, Home Single Language, Education and Pro Education, Pro, Pro for Workstations, and their N variants. It lists no Enterprise edition. Its hash matches Microsoft's table (section 10.8.2). [COMMUNITY: https://www.itechtics.com/download-windows-11-26h2-iso/] [COMMUNITY: https://learn.microsoft.com/en-us/answers/a/7727319] Confirm with `Get-WindowsImage` on each new ISO.
   - Enterprise: separate media (the Evaluation Center or volume-licensing media). The Evaluation Center publishes no hash (section 10.8.2). LTSC is separate again.
   - Never use the test PC's custom ESD (section 1.2), except to test the method, as section 6.7 did.
2. **Offline pass, every edition.**
   - `Get-WindowsImage` lists the editions in `install.wim` or `install.esd`.
   - `dism /English /List-Image /Index:<n>` lists every file and folder of an edition, ESD included, without a mount. Package names, folder names and driver file names come from this list (section 6.7). `Get-WindowsImageContent` was refused on read-only ESD media here, so use `dism.exe`. [MEASURED: test PC, build 26300]
   - `Mount-WindowsImage` and DISM `/Mount-Image` accept `.wim`, `.vhd`, `.vhdx` and `.ffu`, not `.esd`. For ESD media, first export each index to a new `.wim` with `Export-WindowsImage` (DISM `/Export-Image`, with a `/Compress` type, which applies when the destination is a new file). [VERIFIED: https://learn.microsoft.com/en-us/windows-hardware/manufacture/desktop/dism-image-management-command-line-options-s14]
   - For each index, mount it read-only with `Mount-WindowsImage -ReadOnly` and capture:
     - `Get-AppxProvisionedPackage -Path` (to confirm the names from the list), `Get-WindowsCapability -Path`, `Get-WindowsOptionalFeature -Path`;
     - the offline `SOFTWARE`, `SYSTEM` and `DEFAULT` hives and the Default profile's `NTUSER.DAT` (section 10.8.3 says what each one gives). `reg load` has no read-only mode, and a hive inside a read-only mount cannot be loaded for writing. So either copy the hive files out of the mount to a scratch folder and load the copies, or parse them without loading through Microsoft's Offline Registry Library (`offreg.dll`, a redistributable DLL shipped in the WDK, which reads "registry hive files without loading them into the active registry"). [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/devnotes/offline-registry-library-portal] [INFERENCE: `reg load` writes to the hive's log files]
   - Discard the mount.

   [VERIFIED: https://learn.microsoft.com/en-us/powershell/module/dism/mount-windowsimage] [VERIFIED: https://learn.microsoft.com/en-us/powershell/module/dism/get-windowsimagecontent] [VERIFIED: https://learn.microsoft.com/en-us/powershell/module/dism/get-appxprovisionedpackage]

   With the consumer ISO and Enterprise media, this covers the editions cheaply. It cannot see what setup, first logon or updates add: scheduled tasks, setup-made folders and hardware state among them (sections 6.7 and 10.8.4).
3. **Online pass: Home, Pro and Enterprise.** Section 10.8.6 gives the VM settings, accounts and regions. In short:
   - Install in a VM with UEFI, Secure Boot and a virtual TPM, so Windows 11 requirements are met without bypasses. Give it 8 GB of RAM, virtualization extensions, an SSD-type disk and an OS volume over 200 GiB, so that memory integrity and point-in-time restore get their default state.
   - Use an `autounattend.xml` that changes no settings. Add no `Setup\Scripts` and no `$OEM$` folder. Pro and Enterprise use one local account. Home needs a network and a Microsoft account to finish setup, so use a dedicated test account.
   - Use no guest tools, or record them as "VM" in the reference.
   - Record the partition layout, the Compact OS state and whether WinRE has a drive letter.
   - Snapshot A: at the first desktop. Local-account captures: network disconnected. Microsoft-account captures (every Home capture, and P2 in 10.8.6): the network was on during setup, so record the minutes since first sign-in. The offline pass stays the pure media list.
   - Snapshot B: after Windows Update and Store updates finish and one restart. This is the serviced baseline. On this PC, Store updates rewrote every provisioned entry within a day of setup, and probably installed the Win32 Copilot app (section 6.4).
   - Snapshot C: 24 hours idle later. It catches late arrivals such as the `OneDrive Reporting Task`, `Whesvc` and `UOPProviders`.
4. Run the same read-only collector Fettle will use, so field meanings match.
5. Merge into one file per family and architecture. Each entry carries a bitmask of the editions, snapshots and UBR range where it was seen.
6. Repeat each time a new ISO or enablement package ships (26200, 26300 and later), and once a quarter for UBR drift.

The collector itself is a few hundred lines. It can reuse the read-only parts of this note's measurer. [INFERENCE]

### 10.4 Storage format

The reference is Fettle's own generated data, so it carries no third-party licence. Names of Microsoft files, keys and packages are facts. [INFERENCE] Embed one gzip+base64 block per family in `Fettle.ps1`, keeping Fettle a single file. Or ship it next to the script, signed with the release.

```json
{
  "schema": "fettle.baseline/1",
  "family": 26100,
  "arch": "amd64",
  "captured": "2026-12-14",
  "builds": { "26100": [1742, 10253], "26200": [6584, 10253], "26300": [9457, 10253] },
  "editions": ["Core", "Professional", "Education", "Enterprise"],
  "snapshots": ["offline", "oobe", "serviced", "idle24h"],
  "tokens": { "{GUID}": "[0-9A-F-]{36}", "{SID}": "S-1-5-21-[0-9-]+", "{VER}": "\\d+(\\.\\d+){1,3}", "{LANG}": "[a-z]{2,3}-[A-Z]{2}" },
  "appx":    [ { "pfn": "Microsoft.BingNews_8wekyb3d8bbwe", "prov": true, "ed": 15, "snap": 15 } ],
  "services":[ { "name": "WinDefend", "start": 2, "ed": 15 } ],
  "tasks":   [ { "path": "\\MicrosoftEdgeUpdateTaskMachineCore{GUID}", "ed": 15, "snap": 12 } ],
  "regkeys": [ { "k": "HKLM\\SOFTWARE\\Google\\Chrome\\NativeMessagingHosts\\com.microsoft.browsercore", "ed": 15 } ],
  "uninstall":[ { "k": "IE40", "hive": "HKLM64", "ed": 15 } ],
  "folders": [ { "p": "%WINDIR%\\SystemTemp", "ed": 15, "snap": 15 } ]
}
```

`ed` and `snap` are bitmasks. Build ranges let one file serve all three releases. [INFERENCE] The example lists four editions for brevity. The real `editions` list uses the `EditionID` values `Get-WindowsImage` reports (11 on the consumer ISO), and entries can carry a `cond` list (section 10.8.7).

### 10.5 Comparing a used PC against it

For each object Fettle enumerates:

1. **Normalize.** Expand known environment variables back to tokens, replace GUIDs, SIDs, version strings and language tags, and lower-case. Use the package family name, never the full package name.
2. **Look up across the union.** Match against every edition, every snapshot and the whole build range of the PC's family. Do not use only the PC's own edition. A Pro PC upgraded to Enterprise carries Pro's apps. [INFERENCE]
3. If found, label it **"Ships with Windows"**. It is never offered by the "added" view or the abandoned-entry cleaner. Catalog items still apply as today.
4. If not found, look for a **live owner**:
   - a registered AppX package;
   - an MSI product or patch registration;
   - an Uninstall entry whose `InstallLocation` or `UninstallString` folder exists;
   - an EdgeUpdate client;
   - a service or task whose image file exists;
   - the Defender platform folder;
   - an OEM provisioning package in `%SystemDrive%\Recovery\Customizations`;
   - a driver package.

   If an owner is found, label the object **"Belongs to <owner>"**. It goes in the "added since Windows" report and nowhere else.
5. **Apply the hard exclusions** of section 8.6 before any path test. Objects in an excluded namespace, owned by `TrustedInstaller`, with a protected DACL, or not deletable by Administrators are never candidates, whatever steps 2 to 4 found. On this PC that excludes every Windows dangling reference listed in 8.5.
6. If there is **no owner**, check what the object points to: file paths in values, an `InstallLocation`, or a command line. Resolve each path by the rules of section 8.7. The object is an **abandoned candidate** only when every referenced file or folder is certainly missing, or it references nothing and sits in an allowed namespace tied to a product that is gone. "Unknown" is never "missing".
7. Show candidates grouped by evidence, and never select them by default. Journal each key as section 8.8 describes (view, owner and SDDL per key, a `RegSaveKeyEx` hive file and a readable `.reg` copy); `reg export` alone is not enough. Move files to the journal or the Recycle Bin. Delete only after confirmation. Fettle's existing journal and `-Restore` model fits this once the key journal keeps security data. [INFERENCE: matches REFERENCE.md sections 1 to 3]

### 10.6 Sources of false positives, and the fix for each

| Source | Example | Fix |
|---|---|---|
| Edition | Apps or features in some editions only (Home lacks client Hyper-V; N editions; Education). The Enterprise media here does carry the consumer apps (section 6.7). | Union of all editions from the offline pass |
| Hardware state | Keys that exist only when a feature is on: `Control\DeviceGuard\Scenarios\HypervisorEnforcedCodeIntegrity`, `Control\CI\State` (section 10.8.4) | A supported-VM capture, plus a static list in the engine, because a VM may not reproduce every hardware state |
| Setup region and account | EEA PCs may lack Edge and Bing search; Microsoft-account sign-in adds identity data and OneDrive state | One EEA capture and one Microsoft-account capture; `cond` tags (section 10.8.7) |
| Post-setup consumer installs | Third-party apps on Home and Pro that no media lists | Not "Windows": the existing `bloat.sponsored.*` items and the owner check handle them |
| Language | `Language.*` capabilities, handwriting packages, `en-US` folders | `{LANG}` token; capture two languages once to learn the patterns |
| Architecture | arm64 folder and package names | Separate reference per architecture |
| Updates | `MIDI`, `UOPProviders`, `Whesvc`, `SecureBoot`, the `OneDrive Reporting Task` appearing after setup; Store updates rewriting the provisioned list | Serviced and idle snapshots; re-capture each quarter; UBR range per entry |
| Enablement package | Staged EKB packages | Family-wide reference |
| OEM image | OEM apps, `%SystemDrive%\Recovery\Customizations\*.ppkg`, `OEMInformation`, OEM drivers, OEM desktop apps whose files are pointers into the recovery package | Detect an OEM image at run time and treat what it installed as "OEM", never abandoned (section 10.8.5). Ship no OEM name list. |
| Non-stock install | This PC: requirements bypass, activation script in `Setup\Scripts`, custom ESD, lettered WinRE volume | Capture only from clean media on a supported VM; never from a user's or test PC |
| Windows' own dangling references | 38 `SharedDLLs` values, 40 COM classes, 2 type libraries, 13 App Paths keys (section 8.5) | Hard exclusions of section 8.6; the reference alone cannot fix this |
| WOW64 and elevation | DAO type library that only looks missing; per-user paths when elevated as another admin | Path rules of section 8.7 |
| Shared package families | `Microsoft.MicrosoftOfficeHub` holding the Win32 Copilot app's identity | Owner check reads the manifest (`AllowExternalContent`, executables), not just the package name |
| Managed devices | Intune, Group Policy, policy-removed apps | Missing Windows items are not a problem to fix; only report extras |
| Versioned paths | Edge `159.0.x`, Defender `4.18.x`, OneDrive `23.081.x` | `{VER}` token |
| Per-user names | OneDrive task, SoftLanding task | `{SID}` token |
| Clock skew | Setup-time stamps 8 hours ahead on this PC | Timestamps only as a tie-breaker hint, never as proof |
| Windows features added later | Language packs, optional features, WSL | Owner check against CBS packages and features before "abandoned" |

[INFERENCE: each row is drawn from an observation in sections 4 to 8]

### 10.7 A local first-run snapshot complements the reference

On first run, with consent, Fettle can save the same name-only snapshot of the user's own PC. Later runs then answer "what has been added since the last clean". That works on OEM images and on releases newer than the shipped reference. [INFERENCE] The snapshot holds program names, which are personal data. Keep it local, never upload it, and delete it with `-Restore` cleanup or uninstall.

**Where to keep it.** Not under `%PROGRAMDATA%\Fettle`. The `%PROGRAMDATA%` ACL lets `BUILTIN\Users` create folders, with `CREATOR OWNER` full control on what they create. A standard user could pre-create `%PROGRAMDATA%\Fettle` as a junction or with a permissive ACL, then redirect Fettle's elevated writes and deletes or edit the snapshot that decides what counts as "added". [MEASURED: test PC, build 26300, `icacls %PROGRAMDATA%`: `BUILTIN\Users:(CI)(WD,AD,WEA,WA)`, `CREATOR OWNER:(OI)(CI)(IO)(F)`] [INFERENCE] Use Fettle's existing data root, `%LOCALAPPDATA%\Fettle`, with a run folder made by `New-FettleProtectedDir`. If a machine-wide location is ever needed, Fettle must create the folder itself with an admin-only DACL, check its owner and reparse state through an open handle, and refuse a folder that already exists and that it did not create.

### 10.8 Closing the baseline gap: stock media, Home and Pro, supported hardware, OEM images

Sections 10.2 to 10.6 describe the reference, and section 1.2 says the test PC cannot supply it. This section records what was settled on 2026-12-14 without a clean capture. It also specifies the captures that are still needed. Until they run, the Windows that most users start with is unmeasured: Home or Pro, on supported hardware, often from an OEM image.

#### 10.8.1 Why the capture cannot run on the test PC

- **No nested virtualization.** The guest has no VMX and no SLAT, so Hyper-V and Windows Sandbox cannot start (note 10, section 2). The same gap makes the test PC fail the memory-integrity check (10.8.4).
- **Not enough disk.** `C:` has 9.2 GB free. One consumer ISO is about 8 GB, and an exported single-edition WIM is about 5 to 7 GB. [MEASURED: test PC, build 26300, `Get-Volume`] [COMMUNITY: ISO size, https://www.thurrott.com/windows/windows-11/342216/tip-download-the-windows-11-version-26h2-iso] [INFERENCE: WIM size scaled from the 5.4 GB single-edition ESD]
- **No downloads.** This research run is read-only and downloads no files.

So both passes run on a maintainer host: the offline pass needs about 60 GB free, and each VM a 256 GB thin disk (10.8.6). Neither ever runs on a user's PC. [INFERENCE]

#### 10.8.2 Media and how to verify it

| Media | What Microsoft publishes | How to verify | Editions |
|---|---|---|---|
| Consumer ISO, x64 | "Windows 11 2026 Update l Version 26H2". The option "Windows 11 (multi-edition ISO for x64 devices)" has product edition ID 3813. "This download is a multi-edition ISO which uses your product key to unlock the correct edition." A SHA-256 table covers 38 languages, for example:<br>English (United States): `BD4307DF32BC8AF33B39CCECB1174AEB345386630F89A2B86C7A4E36B55EA650`<br>English International: `7E3F373BD3C2321B5D5125DFCF718DFBF1A0ABC50A267118669951890DF98A5D` | Compare `Get-FileHash -Algorithm SHA256` with the table as read on the download day. Microsoft refreshes the ISO, so record the hash in the reference's identity block. | Microsoft does not list them. A third-party check of the en-US ISO (build 26300.9457) found 11 editions in a 7.6 GB `install.wim`: Home (`Core`), Home N, Home Single Language, Education, Education N, Pro (`Professional`), Pro N, Pro Education, Pro Education N, Pro for Workstations and Pro N for Workstations. That page quotes the same SHA-256 as Microsoft. [COMMUNITY: https://www.itechtics.com/download-windows-11-26h2-iso/] Confirm with `Get-WindowsImage`. |
| Consumer ISO, Arm64 | A separate download page | The same check | The same check; needed for the arm64 reference (Recommendation 12) |
| Enterprise | The consumer page says: "Sign in to the Microsoft 365 admin center to download Enterprise editions." The Evaluation Center offers "Windows 11 Enterprise, version 26H2 \| x64 ISO and Arm64 ISO" and LTSC 2024 (x64) for a 90-day evaluation. It publishes no hash. | Download twice in separate sessions and compare the hashes. Check the Authenticode signatures of `setup.exe` and `sources\setuphost.exe`. Record the hash. | One evaluation edition. [ASSUMPTION: its `EditionID` is `EnterpriseEval`; confirm with `Get-WindowsImage`.] Fettle matches editions by prefix (`$Ctx.EditionID -like "$e*"`), so items gated to `Enterprise` already apply to it. [MEASURED: `Fettle.ps1` 1.5.2, `Update-FettleApplicability`] |
| OEM | Not public | A capture on a new OEM PC (10.8.5) | The OEM's image |

[VERIFIED: https://www.microsoft.com/en-us/software-download/windows11, read in memory 2026-12-14; the hash table is in the page HTML] [VERIFIED: https://www.microsoft.com/en-us/evalcenter/evaluate-windows-11-enterprise, read 2026-12-14; the page holds no SHA value]

#### 10.8.3 Offline pass, per edition (snapshot `offline`)

1. Run `Get-WindowsImage -ImagePath <install file>` to read the index, `EditionID`, version, languages and image size. It works on ESD.
2. Run `dism /English /List-Image /ImageFile:<file> /Index:<n>` to list every path. From the list take:
   - package names (section 6.7);
   - folder names to the depths of section 10.2;
   - the top levels of both Program Files trees;
   - the file names under `Windows\System32\drivers`.

   It works on ESD and takes seconds per index. [MEASURED: 6.7]
3. Only for features, capabilities and hives:
   - export the index to WIM (ESD media only) and mount it with `Mount-WindowsImage -ReadOnly`;
   - run `Get-WindowsOptionalFeature -Path`, `Get-WindowsCapability -Path` and `Get-AppxProvisionedPackage -Path`;
   - copy four hive files to a scratch folder, load the copies (or read them with `offreg.dll`) and record key names to the depths of section 10.2;
   - dismount with `-Discard`.

   The four hives:

   | Hive file in the image | What it gives |
   |---|---|
   | `Windows\System32\config\SOFTWARE` | Machine keys as shipped, before setup |
   | `Windows\System32\config\SYSTEM` | Service and driver names (`ControlSet001\Services`). The device services that Plug and Play adds during setup are not there yet. |
   | `Windows\System32\config\DEFAULT` | The `.DEFAULT` hive. "The .Default user is not the default user": it is the Local System account's profile, an alias of `HKEY_USERS\S-1-5-18`. Capture it, but do not treat it as the source of `HKCU` names. [VERIFIED: https://devblogs.microsoft.com/oldnewthing/20070302-00/?p=27783] |
   | `Users\Default\NTUSER.DAT` | The template that new profiles copy, so the source of `HKCU\Software` names |

   [MEASURED: all four files and their transaction logs are in the image list]
4. Never run it on a user's PC.

The offline pass cannot see:
- task names;
- folders that setup or first sign-in creates;
- services and drivers that Plug and Play adds;
- Store and Windows Update additions;
- the results of setup choices;
- hardware state.

[MEASURED: section 6.7] [INFERENCE: Plug and Play and hardware state]

#### 10.8.4 What a supported PC adds: hardware state

The rows below describe state that Fettle must recognise as Windows' own, so that it never offers it for cleaning. They are not settings for Fettle to check or change. Security posture is Palisade's area, and this note recommends no setting.

| Area | Microsoft's default | On the test PC | Names a supported PC may add | Fettle |
|---|---|---|---|---|
| Firmware and partitions | UEFI and GPT: an EFI system partition (FAT32, 100 MB, or 260 MB on 4K-sector drives), a 16 MB MSR, Windows, then a recovery partition. The recovery partition has type `de94bba4-06d1-4d40-a16a-bfd50179d6ac`, GPT attributes `0x8000000000000001` and no drive letter. [VERIFIED: https://learn.microsoft.com/en-us/windows-hardware/manufacture/desktop/deploy-push-button-reset-features] | Legacy BIOS, MBR, WinRE on a lettered NTFS volume (1.2) | No new file or key names; a different set of volumes | Recommendation 16 covers `\Recovery` on every volume. The EFI partition has no letter and is never walked. |
| Memory integrity (HVCI) and VBS | "Memory integrity is turned on by default on clean installs of Windows 11 ... on compatible hardware". "Auto-enablement pertains only to clean installs, not upgrades." The conditions:<br>- an Intel 8th-generation, AMD Zen 2 or newer processor;<br>- 8 GB of RAM (x64);<br>- an SSD of 64 GB or more;<br>- compatible drivers;<br>- virtualization enabled.<br>Setup logs its decision as `SYSPRP HVCI` lines in `setupact.log`. [VERIFIED: https://learn.microsoft.com/en-us/windows-hardware/design/device-experiences/oem-hvci-enablement] | Setup ran the check on 2026-12-11 and logged "Compatibility did not pass" with `VBSIssues 0x000245FE`. Decoded with Microsoft's bit table, the failed conditions are:<br>- SLAT;<br>- Secure Boot;<br>- IOMMU;<br>- MBEC/GMET;<br>- UEFI;<br>- the UEFI memory attributes table;<br>- the ACPI WSMT table;<br>- UEFI MOR lock;<br>- hardware virtualization;<br>- an SSD;<br>- 8 GB of RAM.<br>Today `VelocityScenarios\VbsCompatIssues` is `0x00024576`, and `Win32_DeviceGuard` reports VBS status 0. [MEASURED: test PC, build 26300, `%WINDIR%\Panther\setupact.log`, `Get-ItemProperty`, `Get-CimInstance Win32_DeviceGuard`] | Two keys:<br>- `HKLM\SYSTEM\CurrentControlSet\Control\DeviceGuard\Scenarios\HypervisorEnforcedCodeIntegrity`, absent here (only `KeyGuard` exists);<br>- the volatile `...\Control\CI\State`, absent here.<br>[VERIFIED: both key names, on the page above and on https://learn.microsoft.com/en-us/windows/security/hardware-security/enable-virtualization-based-protection-of-code-integrity] [INFERENCE: auto-enablement writes the same scenario key that the OEM page lists] | Both are under `HKLM\SYSTEM`, which `$script:FettleRegDenyRoots` already denies to every item. The "added since Windows" report must label them as Windows. |
| Device encryption | "Device encryption is available on all Windows versions". "Starting in Windows 11, version 24H2, the prerequisites of DMA and HSTI/Modern Standby are removed." After a clean install and setup, encryption starts with a clear key. With a Microsoft account that is an administrator, the recovery key is uploaded and a TPM protector is added. "If a device uses only local accounts, then it remains unprotected even though the data is encrypted." [VERIFIED: https://learn.microsoft.com/en-us/windows/security/operating-system-security/data-protection/bitlocker/] | Not encrypted. `Control\BitLocker` still holds `AutoDE`, `KeyBackupMonitor`, `PcrMon`, `RecoveryPasswordRotation` and `Telemetry`, and the four `\Microsoft\Windows\BitLocker\` tasks exist. [MEASURED] | No new names outside `System Volume Information`. [INFERENCE: the key and task names already exist; the state lives in values and volume metadata] | Record the encryption state in the identity block, never as names. `wipe.bitlocker` (high) is unchanged. |
| TPM | - | The tasks `Tpm-HASCertRetr`, `Tpm-Maintenance` and `Tpm-PreAttestationHealthCheck`, the `TPM` service key (demand start) and `%PROGRAMDATA%\Microsoft\Crypto\PCPKSP` all exist here, with no TPM. [MEASURED] | None by name. [ASSUMPTION: confirm by diff in snapshot A] | `Crypto` is never touched (section 5.5). |
| Secure Boot | - | The task `\Microsoft\Windows\PI\Secure-Boot-Update` and the `Control\SecureBoot\Servicing` key exist. `Control\SecureBoot\State` does not. [MEASURED] | `Control\SecureBoot\State`, which reports Secure Boot on UEFI PCs. [COMMUNITY: https://learn.microsoft.com/en-us/answers/questions/4015873/starting-yesterday-my-computer-no-longer-acts-like] [ASSUMPTION: created on UEFI PCs; confirm in snapshot A] | Under the `HKLM\SYSTEM` deny root |
| Point-in-time restore | On by default on Home, and on Pro that is neither domain-joined nor enrolled in management, but "Only devices with an OS volume size of 200 GB or greater". Off on Enterprise and Education. A point about every 24 hours, kept 72 hours, up to 2% of the disk (2 to 50 GB). [VERIFIED: https://learn.microsoft.com/en-us/windows/configuration/point-in-time-restore] The code's threshold is 214,748,364,800 bytes (200 GiB). [MEASURED in note 02: `PITR.log`] | Inactive (Enterprise, 63 GB volume). The task `\Microsoft\Windows\Setup\PITRTask` and `%WINDIR%\Logs\PITR` exist. [MEASURED] | Shadow copies and VSS shadow storage, inside `System Volume Information` | Already denied. Note 02 section 11 covers the effect on freed space. A VM whose OS volume is 200 GiB or smaller misses this default for Home and Pro. |
| Windows Hello and Microsoft account | Home needs a Microsoft account to finish setup (10.8.6) | `%WINDIR%\ServiceProfiles\LocalService\AppData\Local\Microsoft\Ngc` exists here, with no PIN. [MEASURED] | Identity data and OneDrive state for the account. [ASSUMPTION: the profile folder name derives from the account name] | Hello and identity data are never touched. `%USERPROFILE%` tokens hide the folder name. |
| Copilot+ PC features | Recall and Click to Do need Copilot+ hardware | The `\Microsoft\Windows\WindowsAI\Recall\` and `\ClickToDo\` tasks exist on this PC, which is not a Copilot+ PC. [MEASURED] | Data stores only where the hardware supports them | Note 02 treats Recall data as user data. `feat.opt.recall` and `ads.recall` exist. |

On this image, the task, service and key names of TPM, BitLocker, Secure Boot, point-in-time restore, Hello and Recall exist whatever the hardware. What a supported PC changes is mostly state: values, file contents and shadow copies. A few keys, such as the HVCI scenario and `CI\State`, appear only when a feature is on. So: [INFERENCE: from the measurements above, on one unsupported PC]
1. One name reference can serve supported and unsupported PCs.
2. The few hardware-state keys belong in a static "Windows-owned" list in the engine as well as in the reference, because a VM may not reproduce every hardware state.
3. The supported-VM capture must still confirm this by a diff against snapshot A.

#### 10.8.5 OEM images

| Signal | Where | Evidence | On the test PC | Use in Fettle | Coverage |
|---|---|---|---|---|---|
| Recovery provisioning packages | `%SystemDrive%\Recovery\Customizations\*.ppkg`. The ScanState `/apps` capture of the OEM's desktop apps is saved there, for example as `apps.ppkg`. | [VERIFIED: deploy-push-button-reset-features] | None. `Recovery` holds only `ReAgentOld.xml` (3.3). | Owner "OEM recovery package" for what it installs. Push-button reset brings those apps back "even if users have previously uninstalled them" (3.3). | `\Recovery` is a deny zone on the system drive; Recommendation 16 extends it to every volume |
| Desktop apps stored as pointers into that package | The OEM may run `DISM /Apply-CustomDataImage /CustomDataImage:%SystemDrive%\Recovery\Customizations\USMT.ppkg /ImagePath:%SystemDrive%\ /SingleInstance` from Windows PE. That converts installed desktop apps "into file pointers referencing the customizations package". | [VERIFIED: same page] `WofIsExternalFile` reports a file's backing provider, and `WofEnumEntries` lists the WIM data sources of a volume. [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/api/wofapi/nf-wofapi-wofisexternalfile] [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/api/wofapi/nf-wofapi-wofenumentries] | Not checked. There is no OEM package here. | A WIM-backed file in Program Files is an exact OEM owner signal. Deleting the package would break those apps. Their allocated size is close to zero, so size estimates must not credit it. [INFERENCE] | GAP: no WOF awareness |
| Reset scripts and settings | `%SystemDrive%\Recovery\OEM\ResetConfig.xml` and scripts; `%SystemDrive%\Recovery\AutoApply` | [VERIFIED: same page; section 3.3] | Absent | OEM marker | Under `\Recovery` |
| `Recovery` folder ACL | Microsoft's steps remove inheritance, grant SYSTEM and Administrators full control, make Administrators the owner and hide the folder | [VERIFIED: same page] | SYSTEM and Administrators full control, Hidden [MEASURED: `Get-Acl`, attributes] | A different ACL is a reason to refuse walking the folder, not to "fix" it | Guard |
| Start layout | `LayoutModification.json` in the Default profile's `AppData\Local\Microsoft\Windows\Shell` | [VERIFIED: https://learn.microsoft.com/en-us/windows-hardware/customize/desktop/customize-the-windows-11-start-menu] | Only Windows' `DefaultLayouts.xml` [MEASURED] | OEM marker; never delete (the Default profile is protected) | Protected root |
| OEM information | `HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\OEMInformation` | Section 3.3 | Empty [MEASURED] | Manufacturer name for labels | Read only |
| Installed provisioning packages | `Get-ProvisioningPackage -AllInstalledPackages` ("supported on Windows 11 client operating system only") | [VERIFIED: https://learn.microsoft.com/en-us/powershell/module/provisioning/get-provisioningpackage] | 0 packages [MEASURED: powershell.exe 5.1, elevated] | OEM marker and owner | GAP |
| OEM Store apps | Provisioned packages from OEM publishers (`AD2F1837.*`, `DellInc.*`, `E046963F.*` and others) | Catalog | None | Already offered as `bloat.oem.*` (moderate). Label them "OEM-provisioned; Reset this PC brings them back". | Covered |
| OEM drivers | `oem*.inf` packages whose provider is the OEM | Section 7.4 | Only VM and Microsoft packages | Recommendation 17 | Covered |
| OEM installer folders at the drive root | For example HP's `%SystemDrive%\SWSetup`, which holds the factory driver and software installers. HP's community says deleting it stops HP's recovery app from reinstalling the originals. | [COMMUNITY: https://h30434.www3.hp.com/t5/Desktop-Software-and-How-To-Questions/SWSETUP-file-revisited/m-p/7881560] | Absent | Report its size, labelled "OEM installers". Not deletable until an OEM capture confirms the name and its owner. | GAP |

**Do not ship an OEM name list.** OEM layers differ by maker, model and year, and their names can include serial numbers or service tags. Fettle should detect the signals above at run time and label what they own as "OEM", never "abandoned". [INFERENCE]

One OEM capture is still needed, to test the detector, not to seed a list:
1. Take a new mainstream Home or Pro laptop. Before first use, save a full disk image so the PC can return to factory state.
2. Run setup with region United States, then take snapshot A with the collector. Add the signals above: package names and sizes, the `WofEnumEntries` sources, `Get-ProvisioningPackage` output, the `OEMInformation` value names, the root folders and the OEM Uninstall entries.
3. Optionally run "Reset this PC" with "Remove everything" and capture again. What comes back is the OEM layer.
4. Remove any name that contains the device's serial number (from `Win32_BIOS`) before anything leaves the PC. Publish nothing but the detector test results.

#### 10.8.6 Online VM captures: settings, accounts and snapshots

| Setting | Value | Why |
|---|---|---|
| Generation and firmware | Generation 2 (UEFI), Secure Boot with the Microsoft Windows template, virtual TPM 2.0 | Microsoft's VM requirements: "Secure boot capable, virtual TPM enabled". [VERIFIED: https://learn.microsoft.com/en-us/windows/whats-new/windows-11-requirements] |
| Processor | 4 virtual processors. The host processor must be Intel 8th generation, AMD Zen 2 or newer, and must pass virtualization extensions to the guest (nested virtualization). | Without them, memory integrity cannot auto-enable. Among its 11 failed conditions, the test PC failed SLAT and hardware virtualization. [VERIFIED: oem-hvci-enablement] [MEASURED: 10.8.4] |
| Memory | 8 GB | The x64 memory-integrity condition [VERIFIED: same] |
| Disk | 256 GB, dynamically expanding, reported to the guest as an SSD | The SSD condition, and an OS volume over 214,748,364,800 bytes so that Home and Pro get point-in-time restore on by default. [VERIFIED: PITR page] Check the guest with `Get-PhysicalDisk` (`MediaType`); the test PC's QEMU disk reports `Unspecified`. [MEASURED] |
| Network | NAT, on during setup for Home | Home "requires an internet connection and a Microsoft Account" [VERIFIED: requirements] |
| Install | Let Setup partition the disk. Use no `Setup\Scripts`, no `$OEM$` folder and no drivers beyond Windows' own (record any VM drivers as "VM"). | Avoids the test PC's non-stock artifacts (1.2) |

| Capture | Edition | Account | Region | Purpose |
|---|---|---|---|---|
| H1 | Home | A dedicated test Microsoft account, never a person's | United States | The most common consumer state: device encryption with a backed-up key, PITR on, MSA |
| H2 | Home | The same test account | One EEA country | The EEA difference (section 6.7) |
| P1 | Pro | Local account through `autounattend.xml` | United States | Pro without MSA. [ASSUMPTION: Pro setup accepts an unattended local account; test it] |
| P2 | Pro | The test Microsoft account | United States | Pro as most consumers set it up |
| E1 | Enterprise (evaluation) | Local account | United States | The Enterprise reference and a check against the test PC |

On each setup page, take Microsoft's pre-selected choice and decline offers that need payment. Record every choice in the capture manifest.

Snapshots A, B and C are those of section 10.3. At each snapshot, also record the hardware state in the identity block, as facts and never as names:
- the `SYSPRP HVCI` lines of `setupact.log`;
- `Win32_DeviceGuard` (`VirtualizationBasedSecurityStatus`, `SecurityServicesRunning`);
- `Get-BitLockerVolume` (`VolumeStatus` and the protector types, never the recovery key);
- the PITR state (the last lines of `%WINDIR%\Logs\PITR\PITR.log`, `vssadmin list shadows`);
- `Get-Tpm` (`TpmPresent`, `TpmReady`) and `Confirm-SecureBootUEFI`;
- the partition layout and `compact /compactos:query`;
- the setup region and the account type.

Privacy rules for the captures:
- The test account's name and e-mail never appear in output.
- The profile folder name becomes `%USERPROFILE%`, and SIDs become `{SID}`.
- The recovery key is never read.

These match rule 4 for this public repository. [INFERENCE]

#### 10.8.7 Format additions and who uses the result

Additions to `fettle.baseline/1` (section 10.4):
- `editions`: the `EditionID` values exactly as `Get-WindowsImage` reports them: the 11 consumer editions plus the Enterprise edition of the evaluation or volume-licensing media. `ed` becomes a 16-bit mask.
- `cond`: a list on an entry seen only under some conditions. The values are `uefi`, `vbs`, `bitlocker`, `pitr`, `msa` and `eea`. An entry without `cond` was seen in every capture of its editions.
- `captures`: one identity block per capture (media SHA-256, edition, the hardware facts of 10.8.6, region, account type, VM host and guest tools).
- No OEM layer (10.8.5).

Who uses it:
- **Note 06, ownership rule 4** (key names): the offline `SOFTWARE` hive and the Default profile's `NTUSER.DAT` for every edition, the online snapshots, and the static hardware-state list (10.8.4).
- **Note 07, guard 4** (Windows-created folder names): the online snapshots only. The image lacks `Packages`, `Whesvc`, `Microsoft OneDrive` and the five `%PROGRAMDATA%` junctions (6.7).
- **The "added since Windows" report** (10.5): the union over editions, snapshots and `cond` values, as before.

#### 10.8.8 What is still open

- The offline pass on stock 26H2 consumer media (11 editions) and Enterprise evaluation media; on 25H2 media for the 26200 band; and on Arm64.
- Captures H1, H2, P1, P2 and E1 on a host with nested virtualization.
- Confirmation that a supported PC adds only the hardware-state keys of 10.8.4, by diff.
- One OEM capture, to test the run-time detector.
- Whether `Get-WindowsImageContent` works on a WIM or on an ESD copied to a writable disk. The collector does not depend on it.

## Recommendations for Fettle

Items 1 to 15 are ordered by value per effort. Items 16 to 20 were added after review; they mostly harden earlier items. Items 21 to 23 come from section 10.8. Risk uses Fettle's scale (safe, low, moderate, high).

| # | Change | Kind | Default | Risk | Guardrails | Evidence |
|---|---|---|---|---|---|---|
| 1 | Add to `protectedAppx`: `Microsoft.WinAppRuntime.*`, `MicrosoftCorporationII.WinAppRuntime.*`, `Microsoft.AVCEncoderVideoExtension`, `Microsoft.Ink.Handwriting.*`, `Microsoft.ApplicationCompatibilityEnhancements` | Catalog | - | - | None needed. This removes seven false "Other installed app" rows on a clean PC. These packages arrive through Store updates, so the list must match by name pattern, not version. | Section 6.3, measured |
| 2 | Detect sparse identity packages by reading the manifest: `Package.Properties.AllowExternalContent = true` (`Get-AppxPackageManifest`). Location does not work: the VS Code identity package sits inside `WindowsApps`. In `Get-FettleAppxOtherItems`, label such a package "identity package of a desktop app; uninstall the app instead" and raise it to high. In catalog appx items, check the same property before removal (see 18). | Engine | off | high | Never remove an identity package alone. Name the desktop app from the manifest's executables and their external location. | Section 6.2, measured (3 of 106 main packages: Edge, OfficeHub/Copilot, VS Code) |
| 3 | New item `sys.temp.systemtemp`: files in `%WINDIR%\SystemTemp` older than 24 hours and not in use; same rules as `sys.temp.windows` | Catalog | on in `deep`, off in `safe` | low | Admin only (the ACL grants Administrators full control, so no backup privilege is needed). Use the literal `%WINDIR%\SystemTemp`; never resolve it through the `SystemTemp` environment variable, which can point anywhere. Delete through SafeFs handle-based deletes and never follow reparse points. Gate on the folder existing, not on build 22000, because Windows 10 1607 and later with 2025 updates may have it. Age gate; skip locked files; never remove the folder or change its ACL. | [VERIFIED: GetTempPath2 page]; measured 18 MB and the ACL |
| 4 | Packaged-app startup tasks in the startup provider: read `...\AppModel\SystemAppData\<PFN>\<TaskId>\State`; list states 2 and 4; set 2 to 1 (DisabledByUser); journal the old value | Engine | off (per item) | low | Do not touch state 4 (policy) or 3; per-user; for other profiles the key is in `UsrClass.dat`, not `NTUSER.DAT`; check on a VM that Settings and Task Manager show the change | [VERIFIED: StartupTaskState]; measured four inbox tasks enabled; [COMMUNITY: Task Manager toggles 1 and 2]; [ASSUMPTION: writing 1 matches what Settings does] |
| 5 | New item `bloat.win32.ms.copilot` for the Win32 Copilot app. It cannot use today's win32 action: `Invoke-FettleWin32` matches only `DisplayName`, which is "Copilot", and the action has no publisher field, so `^Microsoft Copilot$` never matches and `^Copilot$` could match a third-party product and run its uninstaller elevated. First add optional `key` and `publisher` fields to the win32 action (`Get-FettleUninstallEntries` already reads both). Then match: key `Microsoft Copilot` in the HKLM `WOW6432Node` Uninstall view, `Publisher` exactly "Microsoft Corporation", and an `UninstallString` under `%ProgramFiles(x86)%\Microsoft\Copilot\Application\`. | Engine + catalog | off | low | All three conditions must match; existing win32 handler path checks (REFERENCE F5); state the real benefit (about 0.5 GB); coordinate with 18; note it may return through Store or Edge updates | Sections 4.4 and 6.4, measured; `Fettle.ps1` `Invoke-FettleWin32` |
| 6 | Release map and `Family` in `Get-FettleContext`; check `InstallationType = Client` (or `ProductType = 1`); record UBR and whether it is a hotpatch build in the journal | Engine | - | - | Unknown builds shown as "newer than this Fettle"; UBR gates list hotpatch builds | Section 2 |
| 7 | Gate removed-feature items (`feat.cap.wmic`, `feat.cap.microsoft.windows.wordpad`, `feat.opt.microsoftwindowspowershellv2root`, `feat.opt.windows-defender-applicationguard`) off on the 26100 family once their removal UBR is reached | Catalog | - | - | `os.max` or a UBR gate | Section 3.5 |
| 8 | "Ships with Windows" labels in the startup and task providers (OneDrive, SecurityHealth, Edge Update, OneDrive update and reporting, SoftLanding). Raise `SecurityHealth` to moderate. | Engine | - | - | Labels only; nothing hidden | Sections 7.1 and 7.2 |
| 9 | Hardlink-aware, allocation-based size estimates: count each file ID once, and credit a folder only with files whose every link is inside it (exclusive size). Report the measured free-space change after a run, with the page file size before and after. | Engine | - | - | Read-only | Sections 1.3, 4.4 and 4.6 |
| 10 | "Added since Windows" report (read-only): folders, keys, Uninstall entries, services, tasks, startup, AppX and drivers not in the reference, each with its owner | Engine + data | report only | - | Never selects anything; walks only the system drive's known roots unless 16 is in place | Section 10 |
| 11 | Abandoned-entry cleaner (opt-in): candidates must fail all three tests (in reference, live owner, referenced target exists) **and** pass the hard exclusions of section 8.6 | Engine | off; not in any preset | moderate (keys), high (folders under AppData or ProgramData) | Never in the COM, ProgID, file-association, `SharedDLLs`, `Installer`, CBS, Appx, services or drivers namespaces; never a key owned by TrustedInstaller, with a protected DACL, or not deletable by Administrators; never take ownership or change an ACL; resolve paths by section 8.7 ("unknown" is not "missing"); skip per-user candidates when `ElevatedOther`; journal view, owner, SDDL, a `RegSaveKeyEx` hive and a `.reg` copy (section 8.8), and reapply owner and SDDL on `-Restore`; refuse volatile and link keys; files to the journal; deny zones unchanged; never `Credentials`, `Vault`, `Protect`, `Crypto`, `SystemCertificates`; show evidence, size and last write; state KB2563254's position in the help text. Self-test corpus must include this PC's 38 `SharedDLLs`, 40 COM, 2 TypeLib and 13 App Paths entries as must-never-flag cases. | Sections 8.5 to 8.8 and 10.5 |
| 12 | Reference capture tool (`tools\capture-baseline.ps1`, maintainer only) and the `fettle.baseline/1` data for family 26100 (amd64 first, then arm64) | Tooling | - | - | Read-only collector. Names-only lists come from `dism /List-Image`, with no export or mount. ESD is exported to WIM only for features, capabilities and hives; offline mounts are `-ReadOnly`; hives are copied out of the mount or read with `offreg.dll`, never loaded from the mount. Clean media on a supported VM only (10.8.6). | Sections 6.7, 10.2 to 10.4 and 10.8 |
| 13 | Optional log items: `%WINDIR%\Logs\WinREAgent`, `waasmedic`, `NetSetup`, `%PROGRAMDATA%\USOShared\Logs`, files older than 30 days | Catalog | off | low | Age gate | Section 4.3; about 60 MB |
| 14 | An info note when the user chooses the "make it like new" presets: "Reset this PC with Keep my files rebuilds Windows and removes all apps; Fettle does not." | UI text | - | - | - | Section 3.3 |
| 15 | On Enterprise and Education 24H2 and later (April 2026 update or later), mention in the app-removal help that Microsoft's policy can remove preinstalled apps by package family name and keep them from returning; it cannot remove system components | Docs | - | - | Do not set the policy from Fettle without a separate item | Section 6.6 |
| 16 | Deny `\Recovery` and `\System Volume Information` on **every** fixed volume, not only the system drive, and skip a volume that holds the active Windows RE image (location from `reagentc /info` or `ReAgent.xml`) for every walk except `$Recycle.Bin`. Do not rely on the partition type: here it is 0x07, not 0x27. | Engine | - | - | Applies to the guard (`New-FettleGuard`) and any all-drives feature | Sections 1.2 and 5.1, measured |
| 17 | Driver reports and `sto.drivers.old`: show `ProviderName` and label Microsoft-provided `oem*.inf` packages; never treat the WHQL signer or the `oem` file name as proof of who made a driver | Engine | - | high (unchanged) | Microsoft-provided packages listed but not pre-selected | Section 7.4, measured |
| 18 | `bloat.ms.microsoftofficehub` (low, default on): when the installed main package has `AllowExternalContent` and its executables live under `%ProgramFiles(x86)%\Microsoft\Copilot`, relabel the row "Copilot app (package identity of the Win32 Copilot)", stop pre-selecting it, and offer it together with 5: run the Win32 uninstaller first, then remove and deprovision the package if it is still there. | Engine + catalog | off on such PCs | moderate | Never remove only the identity package of an installed desktop app; journal the package list; check on a VM what the Win32 uninstaller removes | Sections 6.1, 6.2 and 6.4, measured; [ASSUMPTION: the uninstaller also unregisters the identity package] |
| 19 | Keep any snapshot or reference cache under `%LOCALAPPDATA%\Fettle` in a `New-FettleProtectedDir` folder, never under a pre-existing `%PROGRAMDATA%\Fettle` | Engine | - | - | Admin-only DACL; owner and reparse checks through an open handle; refuse a folder Fettle did not create | Section 10.7, measured ACL |
| 20 | The "delete files in use" option (REFERENCE section 9.7) must not apply to `%TEMP%` as a whole: tools keep unopened live state there, and only the age gate protects it | Engine | - | - | Age gate stays on in every preset | Section 4.5 |
| 21 | Run the offline pass of 10.8.3 on stock 26H2 consumer media (all 11 editions) and on the Enterprise evaluation media, verify each against the published hash, then run captures H1, H2, P1, P2 and E1 of 10.8.6 | Tooling + data | - | - | Maintainer host only; dedicated test account; names only; identity block per capture; no publishing of account names, SIDs or recovery keys | Sections 10.8.2 to 10.8.6 |
| 22 | A static list of hardware-state keys that the engine treats as Windows-owned, whatever the reference says: `Control\DeviceGuard\Scenarios\*`, `Control\CI\State`, `Control\SecureBoot\State`, `Control\BitLocker*` | Engine | - | - | Labels only. They already sit under the `HKLM\SYSTEM` deny root. The list keeps the "added since Windows" report from calling them extra on supported PCs that the VM did not reproduce. | Section 10.8.4 |
| 23 | OEM detector, report-only. Detect an OEM image from the signals of 10.8.5: `Recovery\Customizations\*.ppkg`, WIM-backed files (`WofIsExternalFile`, `WofEnumEntries`), `Get-ProvisioningPackage -AllInstalledPackages`, `LayoutModification.json` in the Default profile and `OEMInformation`. Label what they own "OEM". Size estimates must not credit WIM-backed files. Show OEM installer folders such as `%SystemDrive%\SWSetup` with their size, but make them not deletable. | Engine | report only | - | Never "abandoned"; never delete under `\Recovery`; ship no OEM name list; never print serial numbers | Section 10.8.5 |

Things Fettle should keep refusing, now with measured reasons:
- `%WINDIR%\Installer`: all 14 files are referenced.
- `%LOCALAPPDATA%\Package Cache`.
- Defender folders: 1.1 GB, self-managed.
- `WinSxS\Backup` and `PendingDeletes`: DISM and restart only.
- Old Edge and Copilot version folders: the updater removes them, and they are hardlinked.
- The pagefile.
- Inbox Wi-Fi and Ethernet driver capabilities.
- Windows' own dangling registry references (`SharedDLLs`, COM classes, type libraries, App Paths): 93 on this clean PC, all harmless (section 8.5).
- Anything on the Windows RE volume.

## Open questions

1. **Per-release app lists.** Partly answered. Section 6.7 shows that `dism /List-Image` reads a release's package names from the media in seconds, ESD included. On the test PC's own (custom) 26100 Enterprise media:
   - all 57 names are provisioned on the PC, and Store servicing changed only versions and added runtimes;
   - there is no `Microsoft.Copilot` package;
   - `Microsoft.MicrosoftOfficeHub` 18.2308 later became the Copilot identity package;
   - Dev Home is provisioned.

   Still open:
   - the lists on stock 25H2 (26200) and 26H2 (26300.9457 and later) media, for each of the 11 consumer editions and for Enterprise;
   - whether `Microsoft.Copilot` is on Home and Pro media;
   - whether Dev Home, deprecated in May 2025, is still on 26200 and 26300 media;
   - what post-setup consumer installs add on Home and Pro;
   - whether an EEA setup region changes the list.

   Needs section 10.8.3 on a maintainer host, and captures H1 and H2.
2. **Packaged startup tasks.** Does writing `State`=1 under `SystemAppData` take effect at the next sign-in and show in Settings > Apps > Startup? Or does Windows cache the state elsewhere (for example the StateRepository)? A community report says Task Manager writes 1 and 2 there (section 7.1). Test on a VM.
3. **Win32 Copilot.** Timing points to a Store update of the provisioned `Microsoft.MicrosoftOfficeHub` app (section 6.4), but no Microsoft source confirms it. Is that how it arrives on other PCs and editions? Does the Win32 uninstaller also remove the `Microsoft.MicrosoftOfficeHub` identity package? Do Store or Edge updates reinstall it after removal? Does the default Store app removal policy, applied to `Microsoft.MicrosoftOfficeHub`, remove the Win32 build too?
4. **`Microsoft.MicrosoftOfficeHub` on other PCs.** Is the OfficeHub package family the Copilot app everywhere now, or only on some editions, regions or channels? Fettle's `bloat.ms.microsoftofficehub` name and default depend on the answer (Recommendation 18).
5. **`Microsoft.ApplicationCompatibilityEnhancements`.** What does it do, and what breaks without it? No Microsoft source was found.
6. **Growth rates.** Measure the same PC monthly for six months, especially WinSxS after each cumulative update, Defender, `%TEMP%`, Edge data, the page file and the DO cache. Is two days representative for DO, given its 3-day expiry?
7. **Reference size.** Does the depth-2 registry and depth-3 folder reference stay under about 100 KB gzipped once all editions are merged? If not, should it ship as a separate signed file?
8. **Server 2025 and LTSC 2024** share build 26100. Should Fettle support them with the same reference (LTSC lacks the Store apps), or refuse the reference on non-client SKUs?
9. **26H1 (build 28000)** is a separate platform for new devices. It needs its own reference once devices are available to test.
10. **Ownership of the empty browser keys.** The seven empty `NativeMessagingHosts` keys were written in the same minute the Claude MSIX package folder was created, so the Claude app very likely wrote them. A reliable owner rule for "empty key written by app X" still needs a way to tie keys to apps, for example install-time snapshots. Is that worth it given the near-zero benefit?
11. **Registry backup fidelity.** On a VM, does a `RegSaveKeyEx` hive file keep each key's owner and DACL? Does `RegRestoreKey` into a newly created key restore the top key's security descriptor, or only its subkeys and values? Can volatile and symbolic-link keys be detected reliably from PowerShell 5.1 (`NtQueryKey`)? Section 8.8's journal design depends on the answers.
12. **Consumer ISO editions.** Partly answered (10.8.2). Microsoft's page offers the 26H2 multi-edition ISO (product edition ID 3813) with a SHA-256 table for 38 languages. A third-party check of the en-US ISO, whose hash matches Microsoft's, found 11 editions in a 7.6 GB `install.wim` and no Enterprise. Still open:
    - confirm the list with `Get-WindowsImage` on the downloaded ISO, and again after each refresh;
    - whether other languages, the Arm64 ISO or the Media Creation Tool give `install.esd` instead;
    - the `EditionID` of the Enterprise evaluation image, which has no published hash.
13. **Lettered WinRE volume.** Why does this PC's recovery partition have type 0x07 and a drive letter: the custom media, the bypass, or something Windows did on MBR? Is it common on real PCs? Recommendation 16 is needed either way.
14. **"Cloud download" and Compact OS.** What does a "Reset this PC" cloud download leave on disk compared with a local reinstall, and how common is Compact OS on new Windows 11 PCs? Neither has a current Microsoft source in this note.
15. **Supported hardware and OEM images.** Does a supported PC differ from the test PC only in state and in the few hardware-state keys of 10.8.4? This needs a diff of capture H1 or P1 against snapshot A. Does a VM reproduce the memory-integrity, device-encryption and point-in-time-restore defaults at all? Record the `SYSPRP HVCI` lines and `Get-BitLockerVolume`. Do the OEM signals of 10.8.5 identify a real OEM image, and are its desktop apps WIM-backed pointers into `Recovery\Customizations`? Needs one OEM capture.

## Sources

Microsoft:
- https://learn.microsoft.com/en-us/windows/release-health/windows11-release-information
- https://learn.microsoft.com/en-us/windows/release-health/windows-server-release-info
- https://support.microsoft.com/help/5121794
- https://techcommunity.microsoft.com/blog/windows-itpro-blog/an-it-pro%E2%80%99s-guide-to-windows-11-version-25h2/4457409
- https://learn.microsoft.com/en-us/windows/win32/sysinfo/operating-system-version
- https://learn.microsoft.com/en-us/windows/whats-new/windows-11-requirements
- https://support.microsoft.com/topic/429b12ba-f514-be0b-4924-ca6d16fa1d65
- https://support.microsoft.com/en-us/windows/recovery-options-in-windows-31ce2444-7de3-818c-d626-e3b5a3024da5
- https://support.microsoft.com/en-gb/windows/how-reserved-storage-works-in-windows-5bc98443-0711-8038-4621-6a18ddc904f2
- https://techcommunity.microsoft.com/blog/filecab/windows-10-and-reserved-storage/428327
- https://techcommunity.microsoft.com/blog/windows-itpro-blog/managing-reserved-storage-in-windows-10-environments/1297070
- https://learn.microsoft.com/en-us/windows-hardware/manufacture/desktop/determine-the-actual-size-of-the-winsxs-folder
- https://learn.microsoft.com/en-us/windows-hardware/manufacture/desktop/clean-up-the-winsxs-folder
- https://learn.microsoft.com/en-us/windows-hardware/manufacture/desktop/push-button-reset-overview
- https://learn.microsoft.com/en-us/windows-hardware/manufacture/desktop/how-push-button-reset-features-work
- https://learn.microsoft.com/en-us/windows-hardware/manufacture/desktop/deploy-pbr-features-using-auto-apply
- https://learn.microsoft.com/en-us/windows/deployment/do/waas-delivery-optimization-reference
- https://learn.microsoft.com/en-us/windows/configuration/storage/storage-sense
- https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-gettemppath2w
- https://learn.microsoft.com/en-us/windows/whats-new/removed-features
- https://support.microsoft.com/help/5067470
- https://learn.microsoft.com/en-us/windows/application-management/overview-windows-apps
- https://learn.microsoft.com/en-us/powershell/module/dism/get-appxprovisionedpackage
- https://learn.microsoft.com/en-us/powershell/module/dism/mount-windowsimage
- https://learn.microsoft.com/en-us/powershell/module/dism/get-windowsimagecontent
- https://learn.microsoft.com/en-us/uwp/api/windows.applicationmodel.startuptaskstate
- https://support.microsoft.com/en-us/servicing/os/windows/docs/2025/08/policy-based-removal-of-pre-installed-microsoft-store-apps
- https://techcommunity.microsoft.com/blog/windows-itpro-blog/policy-based-removal-of-pre-installed-microsoft-store-apps/4463835
- https://techcommunity.microsoft.com/blog/windows-itpro-blog/dynamically-remove-apps-from-managed-windows-11-devices/4516291
- https://www.microsoft.com/en-us/software-download/windows11
- https://support.microsoft.com/kb/2563254 ("Microsoft support policy for the use of registry cleaning utilities"; cited in REFERENCE.md section 6; on 2026-12-14 the URL resolves to a generic help page and no current URL was found)
- https://support.microsoft.com/help/5055523 (April 2025 update; the `inetpub` folder "should not be deleted")
- https://learn.microsoft.com/en-us/windows-hardware/manufacture/desktop/configure-biosmbr-based-hard-drive-partitions
- https://learn.microsoft.com/en-us/windows-hardware/manufacture/desktop/compact-os
- https://learn.microsoft.com/en-us/windows-hardware/manufacture/desktop/dism-image-management-command-line-options-s14
- https://learn.microsoft.com/en-us/windows/win32/devnotes/offline-registry-library-portal
- https://learn.microsoft.com/en-us/windows/win32/api/winreg/nf-winreg-regsavekeyexw
- https://learn.microsoft.com/en-us/windows/win32/api/winreg/nf-winreg-regrestorekeyw
- https://learn.microsoft.com/en-us/windows/win32/winprog64/wow64-implementation-details
- https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-createprocessw
- https://learn.microsoft.com/en-us/troubleshoot/windows-client/networking/mapped-drives-not-available-from-elevated-command
- Added with sections 6.7 and 10.8 (read 2026-12-14):
  - https://www.microsoft.com/en-us/evalcenter/evaluate-windows-11-enterprise (no hash published)
  - https://learn.microsoft.com/en-us/windows/application-management/overview-windows-apps (updated 2026-03-30)
  - https://learn.microsoft.com/en-us/windows/client-management/mdm/policy-csp-experience (`AllowWindowsConsumerFeatures`; updated 2026-12-07)
  - https://blogs.windows.com/windows-insider/2023/11/16/previewing-changes-in-windows-to-comply-with-the-digital-markets-act-in-the-european-economic-area/
  - https://learn.microsoft.com/en-us/previous-versions/windows/dev-home/ (deprecation notice; updated 2025-07-11)
  - https://learn.microsoft.com/en-us/windows/security/hardware-security/enable-virtualization-based-protection-of-code-integrity (updated 2026-11-17)
  - https://learn.microsoft.com/en-us/windows-hardware/design/device-experiences/oem-hvci-enablement (default enablement, conditions, `VBS_COMPAT_ISSUES` bits; updated 2026-06-12)
  - https://learn.microsoft.com/en-us/windows/security/operating-system-security/data-protection/bitlocker/ (device encryption; updated 2026-11-17)
  - https://learn.microsoft.com/en-us/windows/configuration/point-in-time-restore (updated 2026-11-18)
  - https://learn.microsoft.com/en-us/windows-hardware/manufacture/desktop/deploy-push-button-reset-features (OEM recovery folders, ScanState package, `/SingleInstance`, GPT layout)
  - https://learn.microsoft.com/en-us/windows-hardware/customize/desktop/customize-the-windows-11-start-menu (`LayoutModification.json`)
  - https://learn.microsoft.com/en-us/powershell/module/provisioning/get-provisioningpackage
  - https://learn.microsoft.com/en-us/windows/win32/api/wofapi/nf-wofapi-wofisexternalfile
  - https://learn.microsoft.com/en-us/windows/win32/api/wofapi/nf-wofapi-wofenumentries
  - https://devblogs.microsoft.com/oldnewthing/20070302-00/?p=27783 ("The .Default user is not the default user")

Community (third-party, not Microsoft):
- https://www.elevenforum.com/t/specify-hibernation-file-type-as-full-or-reduced-in-windows-11.1955/post-43044 (hibernation file type sizes)
- https://www.bitdefender.com/en-gb/blog/hotforsecurity/microsoft-april-2025-security-update-creates-empty-inetpub-folder-you-shouldnt-delete (inetpub folder; superseded by KB5055523)
- https://www.theregister.com/2025/04/14/windows_update_inetpub (inetpub folder; superseded by KB5055523)
- https://learn.microsoft.com/answers/questions/848850/autoruns-appears-to-not-detect-all-startup-items-e.html (Microsoft Q&A community answer: Task Manager toggles the startup task `State` value)
- https://learn.microsoft.com/en-us/answers/a/7727319 (Microsoft Q&A: editions on the consumer ISO)
- https://www.thewindowsclub.com/microsoft-support-registry-cleaners-windows (quotes KB2563254)
- https://maketecheasier.com/cloud-download-or-local-reinstall-windows-reset ("Cloud download" versus local reinstall)
- https://www.itechtics.com/download-windows-11-26h2-iso/ (the 11 editions in the 26H2 en-US ISO; its hash matches Microsoft's table)
- https://www.thurrott.com/windows/windows-11/342216/tip-download-the-windows-11-version-26h2-iso (26H2 ISO build 26300.9457 and size)
- https://learn.microsoft.com/en-us/answers/questions/4015873/starting-yesterday-my-computer-no-longer-acts-like (Microsoft Q&A: `SecureBoot\State`)
- https://h30434.www3.hp.com/t5/Desktop-Software-and-How-To-Questions/SWSETUP-file-revisited/m-p/7881560 (HP community: `SWSetup`)

Fettle's own files read for coverage: `Fettle.ps1` v1.5.2 (`Get-FettleContext`, `New-FettleGuard`, `$script:FettleRegDenyRoots`, `Get-FettleUninstallEntries`, `Invoke-FettleWin32`, `Invoke-FettleHandler_RecycleBin`, `Invoke-FettleHandler_DriverStoreOld`, `New-FettleProtectedDir`, startup and task providers, `Get-FettleAppxOtherItems`, `Test-FettleAppxSystem`, `Update-FettleApplicability`, `$script:FettleEditionNames`) and `REFERENCE.md` sections 1 to 6, 9.7 and 10. No BleachBit, CCleaner or winapp2 content was used.
