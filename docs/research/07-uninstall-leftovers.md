# Leftovers of uninstalled software and other orphans on disk

Research for Fettle 1.5.2, December 2026. It answers three questions:

1. What do removed programs leave behind?
2. How can a tool tell a leftover from something still in use?
3. Which leftovers can Fettle remove so that the removal can be undone, and what should the feature look like?

Related research:

- `02-windows-junk.md`: Windows Installer cache, Package Cache, driver store.
- `03-app-caches-everyday.md`: app caches, and (4.8 to 4.12) security suites, hardware utilities, remote-support tools, management agents and how to detect a managed PC.
- `05-files-in-use.md`: files in use, the held pending folder, the NT rename.
- `06-registry-orphans.md`: abandoned registry entries and the target resolver.

This document reuses those findings and does not repeat them.

Fettle and Palisade are two different tools. Fettle cleans, resets and debloats. Nothing here audits, hardens or changes security settings. When a leftover is itself a security setting, such as a firewall rule or a service, Fettle reports it and leaves the change to the user.

Test PC:

- Windows 11 Enterprise, build 26300 (26H2), x64.
- A QEMU/virtio virtual machine, set up on 2026-12-11.
- System drive about 63 GB, with about 10 GB free.
- The session was elevated.

Every probe was read-only. The experiments (x1, x2, x4 and xu1) used only folders and processes that they created under the session's scratch folder. Those folders were deleted afterwards. Copies of six cached MSI packages were read from the scratch folder, never in place (r3).

Revision, 2026-12-14: this version applies an adversarial review. The reviewer re-ran several probes and experiments; their results are marked "verifier". The main changes: the in-use rule for tier A now follows the user's opt-in "Files in use" setting (7.4a); the quarantine gains checks against phantom paths, store squatting and tampered restores (6.4 guard 15, 7.2, 7.5, 7.6); purging of settings and Installer files is never automatic (7.7); packaged desktop apps can leave data outside `Packages` (5.3); one experiment result was wrong and is corrected (4.7).

Addition, 2026-12-14: section 8 covers programs removed before Fettle ran. It adds "Uninstall with Fettle" (8.3), removal records that Windows keeps (8.2), and a report-only search for a program the user names (8.4). It changes the summary, 4.6, 5.2, 5.16, 6.5, 6.6, the recommendations and the open questions to match, with probes u1 to u5 and experiment xu1. `06-registry-orphans.md` sections 7.1 and 7.23 point here.

## Summary

- **Add one opt-in feature, "Leftovers of removed programs".** `-Analyze` lists each candidate with its evidence, size and confidence. Nothing is pre-selected. A default run moves nothing into quarantine. The only default-on step is `sys.fettle.quarantine`, which purges expired **program-root** entries that the user moved earlier. Settings, state and Windows Installer files are never purged without a listed confirmation (7.7).
- **Judge folders by references, not by names.**
  - A BCU-style name and content score, rebuilt from BCU's published rules, rated `%PROGRAMFILES%\ModifiableWindowsApps` as the most certain junk on the test PC. That folder is empty on this PC, but it is where Windows projects modifiable Store game installs (5.5). BCU's Program Files orphan finder does no product-name matching by design; it scored `nodejs`, `WSL` and `Virtio-Win` as "Bad" only because they hold executables (6.1).
  - Fettle should read Windows Installer component key paths instead: 6,973 components in 2 seconds. They tied every MSI-installed program folder to its owner, including three that no Uninstall entry names. Key paths are one per component, not a full file list (5.16, 6.6).
- **Data folders cannot be judged by missing references.** On the test PC, 16 third-party folders in %PROGRAMDATA%, %APPDATA% and %LOCALAPPDATA% had no reference from any Uninstall entry. Every one belonged to software that is still installed, to a portable tool, or to an installed MSIX app that has no Uninstall entry at all (`%APPDATA%\Claude`). The "still used" checks must therefore include AppX package names and publishers. Data folders are offered only when there is positive evidence that their owner was removed. The best evidence is a record Fettle makes before it runs an uninstaller; weaker evidence exists for some programs removed earlier (next bullet).
- **Programs removed before Fettle ran (section 8).**
  - Offer **"Uninstall with Fettle"** for any eligible Uninstall entry, one program at a time. Every program removed this way gets a pre-uninstall record, so its leftovers reach tier A.
  - Fettle composes the command per installer type and never runs an entry's argument text elevated. Every HKLM Uninstall key on the test PC grants write access to S-1-5-13 (Terminal Server User) [MEASURED: test PC, build 26300, u2b].
  - It sets TMP and TEMP to a protected folder, because WiX Burn had two TEMP advisories (CVE-2024-24810, CVE-2024-29187).
  - It waits for the whole process tree with a job object. Inno and NSIS uninstallers hand off to a copy in TEMP and exit at once; in a measured hand-off the direct process returned after 1.2 s and the work ended at 7.8 s [MEASURED: xu1] (8.3).
  - For programs removed earlier, Windows keeps dated removal records with exact names for a limited time: MSI events in the 20 MB Application log (weeks) and, new, AppX deployment events with the package name (5 MB, about 10 to 13 quiet days) [MEASURED: u3]. These raise data folders to tier C (8.2).
  - A search for a program the user names stays report only. On the test PC, exact names gave 5 false hits for 25 programs that were never installed, and fuzzy names gave 33 [MEASURED: u5]. No tier until an aged-VM test passes (8.4).
- **Packaged apps can leave data too.** Windows removes a packaged app's `Packages` data stores at uninstall. It does not remove what a packaged desktop app writes to the real AppData or HKCU when its manifest turns write virtualization off, and Microsoft says so [VERIFIED: https://learn.microsoft.com/en-us/windows/msix/desktop/flexible-virtualization]. The installed Claude MSIX on the test PC declares exactly this [MEASURED: test PC, build 26300, r1 AppxManifest.xml]. The pre-uninstall record for packages therefore reads the manifest (6.6).
- **Move first, never delete in the same step.**
  - Leftovers go into a Fettle quarantine on the same volume. They are moved by handle and recorded in a manifest and the journal.
  - Program-root entries are kept 30 days by default and then purged by a later run. Data-root entries and Windows Installer files are kept "until I purge" by default.
  - Until the purge, `-Restore` moves them back, after checks that nothing was added, swapped or changed in the store (7.6).
- **Quarantine guardrails added after review.** A move must not leave a path that a standard user can recreate while an elevated reference still points into it (guard 15). The store and every ancestor are checked for ownership and links on every run, not only at creation (7.2). A restore recreates missing parents with their recorded permissions and refuses extra files, alternate data streams, links and reparse points (7.6).
- **In use.**
  - For tiers B to D, a folder in use is not a leftover. Fettle refuses a candidate with a running image, a loaded DLL, an open file or a process's current directory inside.
  - Windows renames a folder that holds a running EXE or a loaded DLL without complaint, process image paths stay stale after such a rename, and DLLs loaded as image resources do not appear in module lists [MEASURED: test PC, build 26300, x1, x4; verifier x1b, x1c]. Fettle therefore probes each file itself: a write open that fails with a sharing violation means the file is mapped as an image or held open without write sharing (7.3).
  - For tier A only (Fettle's own record shows the running image belongs to the removed program), the user's opt-in "Files in use" setting from 05 applies: ask the program to close, end it after confirmation, or quarantine after a restart (7.4a). Nothing is forced by default.
- **Keep these report-only:**
  - orphan profile folders (user data; the supported delete is in System Properties);
  - services and firewall rules;
  - security-suite leftovers: protected services, boot and filter drivers, network filters and Security Center entries (5.9), and suite folders (guard 19); the report names the vendor's removal tool, which Fettle never runs;
  - data folders on a managed PC (guard 18); management-agent folders are never candidates;
  - driver packages without a device;
  - installers in Downloads and the Package Cache;
  - .NET and Visual C++ runtimes;
  - AppX registrations and other leftovers of deleted accounts;
  - `Packages` folders without a package, until a VM test settles archived apps and preserved app data (5.3).
- **Add Windows Installer cache orphans as `sto.installer.orphans`** (high risk, off, quarantine, kept until the user purges), as 02 proposed. Microsoft warns against manual changes in that folder, and the item description must say so (5.6). It uses the MSI API together with the registry, and never `Win32_Product`. On the test PC there were 14 cached packages, all registered, and 0 orphans.
- **Extend `exp.shortcuts.broken`** to SendTo, Quick Launch, `.url` files with file targets, and empty vendor program groups in the Start menu whose vendor matches no installed program or package. Never touch Windows' own empty folders. Taskbar pins stay report-only.
- **Promise no space.** The freshly installed test PC had no orphan program folders, no orphan AppX data, no Installer cache orphans and no orphan profiles. The real leftovers found were all small:
  - one Windows task pointing at a missing file;
  - ten disabled Windows firewall rules for removed features;
  - two firewall rules for an uninstalled Store app;
  - leftovers of a deleted setup account: 14 AppX registrations, per-SID folders of 24 KB, 0 bytes and 0 bytes, and a 0-byte account picture placeholder.

## 1. Terms and scope

| Term | Meaning here |
|---|---|
| Leftover | A file, folder, registration or setting that a removed program created and its uninstaller did not remove. |
| Orphan | Something whose owner cannot be found. An orphan may be a leftover. It may also belong to something Fettle cannot see: a portable app, another user, or Windows. |
| Reference | A recorded path that ties a folder to an owner: an Uninstall entry, an MSI component, a service, a task, a shortcut, a Run value, a running process, and so on (6.3). |
| Live reference | A reference from something that is still installed, registered or running. |
| Dead reference | A reference whose own owner is gone, for example a Start menu shortcut whose EXE is missing. |
| Candidate | A folder with no live reference that passes every guard in 6.4. |
| Quarantine | A Fettle-owned folder on the same volume. Leftovers are renamed into it, kept for a retention period, and can be moved back. |
| Purge | Deleting quarantined entries for good. |

What the data is matters more than where it lives:

| Kind | Examples | Rule |
|---|---|---|
| Program files | `%PROGRAMFILES%\<Vendor>\<App>`, `%LOCALAPPDATA%\Programs\<App>` | Can be recreated by reinstalling. Quarantine protects against a wrong guess. |
| Cache | `%LOCALAPPDATA%\<Vendor>\<App>\Cache` | Can be recreated. Already covered by the cache items (03, 04). |
| Settings and state | `%APPDATA%\<Vendor>\<App>`, `%PROGRAMDATA%\<Vendor>\<App>` | Cannot be recreated: licences, settings, game saves, local databases. Someone who reinstalls wants them back. Quarantine with a long retention. Never delete directly. |
| User documents | Documents, Desktop, Downloads, profile folders of other accounts | This feature never moves or deletes them. Report only. |

Out of scope:

- general registry orphans (06);
- Windows junk (02);
- the files-in-use engine (05);
- all security configuration.

## 2. Method

| Probe | What it read | How |
|---|---|---|
| p1 | Uninstall entries in HKLM, WOW6432Node and HKCU | `Get-ItemProperty` on the three Uninstall keys. `Test-Path` on UninstallString, InstallLocation and DisplayIcon. |
| p2 | Top-level folders in %PROGRAMFILES%, %PROGRAMFILES(X86)%, %PROGRAMDATA%, %APPDATA%, %LOCALAPPDATA%, LocalLow and %LOCALAPPDATA%\Programs | `Get-ChildItem -Force`, skipping reparse points. Measured size, file and binary counts, newest write time, references from Uninstall entries, and name hits. |
| p3 | Packaged apps and their data | `Get-AppxPackage` (current user, `-AllUsers`, `-PackageTypeFilter Bundle`) and `Get-AppxProvisionedPackage -Online` in Windows PowerShell 5.1. Listings of %LOCALAPPDATA%\Packages, %PROGRAMDATA%\Packages and %PROGRAMFILES%\WindowsApps. `reg query` of the AppContainer `Mappings` key. |
| p4, p4b | Windows Installer products, patches and cache | `WindowsInstaller.Installer` COM: `ProductsEx('', 's-1-1-0', 7)`, `PatchesEx(code, 's-1-1-0', 7, 15)`, the `LocalPackage` property. A listing of %WINDIR%\Installer. |
| p5 | Scheduled tasks and services | `Get-ScheduledTask`. `Get-CimInstance Win32_Service` and `Win32_SystemDriver`. The Services registry keys. `sc query type= userservice`. |
| p6 | Firewall rules | The `FirewallRules` registry values in the local store and the `RestrictedServices\AppIso` store. `Get-NetFirewallRule`. |
| p7 | Shortcuts | `WScript.Shell` on `.lnk` files; parsing of `.url` files. Start menu, Desktop, taskbar pins, Quick Launch, SendTo, Recent. |
| p8 | A BCU-style confidence score | My own script, written from the rules in BCU's source. No code was copied. |
| p9 | Folder owners and hard-link counts | `Get-Acl`, `GetFileInformationByHandle`, `fsutil hardlink list`. |
| p10 | MSI component paths mapped to folders | `HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Installer\UserData\<SID>\Components`, read only. |
| p11 | AppX state per user SID | `Get-AppxPackage -AllUsers`, `PackageUserInformation`. |
| Profiles | Profiles against accounts | ProfileList, `Win32_UserProfile`, `Get-LocalUser`, a listing of the profiles folder. |
| Drivers | Third-party driver packages | `pnputil /enum-drivers`, `pnputil /enum-devices`, `Get-WindowsDriver -Online` (5.1). |
| r1 | Leftovers of the deleted account, logs as history, package-manager and per-user program roots, one MSIX manifest | Per-SID folder sizes; `%PROGRAMDATA%\Microsoft\User Account Pictures`; `$Recycle.Bin`; task paths; `Installer\UserData`; `Get-WinEvent -ListLog` and MsiInstaller event counts; `Test-Path` on package-manager roots; PE files in data roots; the `AppxManifest.xml` of one installed package, read only. |
| r2 | COM handler task actions; signer and company-name cost | `Get-ScheduledTask` and `HKCR\CLSID`, `AppID\LocalService`, `PackagedCom\ClassIndex`; `Get-AuthenticodeSignature` and `VersionInfo.CompanyName` on program files. |
| r3 | What a cached MSI package lists | Six cached packages **copied** to the scratch folder, opened read-only with `WindowsInstaller.Installer.OpenDatabase(copy, 0)`, row counts of the File, Component, Directory, CreateFolder, Registry, RemoveFile, ServiceInstall, Shortcut and Environment tables. |
| x1, x2 | Renaming my own test folders | Cases: files open with three share modes, a process's current directory inside, a running EXE, a loaded DLL. Also the security descriptor and timestamps after the move. |
| x4 | In-use probe and image paths, on my own folders and child processes | A write open (`FileAccess.Write`, share read, write and delete) of a running EXE and of DLLs loaded with five `LoadLibraryEx` flag sets; module-list visibility; deletion of my own copies; the image path from four APIs before and after a folder rename. |
| u1 to u5, xu1 | Uninstall entries by type, the elevation rule, removal records, a named-program search; waiting for an uninstaller's process tree | Listed in 8.1. |

A side finding about the shells:

- In PowerShell 7.7 on this build, `Get-AppxProvisionedPackage`, `Get-WindowsDriver` and `Get-WindowsOptionalFeature` failed with "Class not registered". The last one first ran for more than 120 seconds.
- All three worked in Windows PowerShell 5.1 [MEASURED: test PC, build 26300, the same cmdlets in pwsh 7.7 and powershell.exe 5.1].
- The verifier reproduced this for `Get-AppxProvisionedPackage` (about 130 s, then "Class not registered", in pwsh 7.7.1; fine in 5.1). A re-run for this revision reproduced the other two: `Get-WindowsDriver -Online` failed after 131 s and `Get-WindowsOptionalFeature -Online` after 131 s, both with a COMException "Class not registered" in pwsh 7.7.1 [MEASURED: test PC, build 26300, r-dism].
- Fettle runs on 5.1, so `sto.drivers.old` is not affected. Developer scripts under pwsh would be.

## 3. What Windows and installers clean up by themselves

| Installer type | What happens on removal | Evidence |
|---|---|---|
| Packaged apps (AppX, MSIX), app data stores | Windows removes the app's ApplicationData stores in `%LOCALAPPDATA%\Packages\<family>` when the app is uninstalled. The temporary store works like a cache. | [VERIFIED: https://learn.microsoft.com/en-us/windows/apps/develop/data/store-and-retrieve-app-data] |
| Packaged desktop apps, writes outside the stores | **Not cleaned.** A package that declares the `unvirtualizedResources` capability and sets `desktop6:RegistryWriteVirtualization` or `desktop6:FileSystemWriteVirtualization` to `disabled` writes to the real HKCU or AppData, and those writes are not cleaned up at uninstall. Since Windows 11 a package can instead list `ExcludedDirectories` (inside `%USERPROFILE%\AppData` only) and `ExcludedKeys` (inside HKCU only) with the same effect. Even with virtualization on, changes to AppData files that already existed go to the real files (after Windows 10 1809), and writes outside AppData land wherever the user can write. | [VERIFIED: https://learn.microsoft.com/en-us/windows/msix/desktop/flexible-virtualization, the "unvirtualizedResources" section and the "Default MSIX behavior" table] |
| Packaged apps, data kept on purpose | `Remove-AppxPackage -PreserveApplicationData` keeps the app data; the cmdlet page limits it to apps registered from loose files (development). `-PreserveRoamableApplicationData` keeps the roamable part. The MSIX team describes the same option for the `PackageManager` removal methods and says nothing else can be preserved. | [VERIFIED: https://learn.microsoft.com/en-us/powershell/module/appx/remove-appxpackage] [VERIFIED, Microsoft blog: https://devblogs.microsoft.com/insidemsix/preserveapplicationdata-msix-package-removal/] |
| Packaged apps, package files | Removing a package always deregisters it for the user. Its files are destaged only when no strong reference remains: another user's registration, provisioning, a framework dependency, a process using it, and others. Destaging is automatic but may not happen at once. | [VERIFIED, Microsoft blog: https://devblogs.microsoft.com/insidemsix/remove-is-not-uninstall/ and https://devblogs.microsoft.com/insidemsix/msix-package-lifetime/] |
| Windows 11 app archiving | Windows archives infrequently used Store apps by default; the policy `AllowAutomaticAppArchiving` turns it off. Third-party guides say an archived app keeps its data and settings. | [VERIFIED: https://learn.microsoft.com/en-us/windows/client-management/mdm/policy-csp-applicationmanagement] for the default; [community: https://www.windowscentral.com/how-enable-or-disable-archive-apps-windows-11] for the data |
| Packaged apps, deleted accounts | A packaged app can stay registered for a user whose profile was deleted. `PackageManager.CleanupPackageForUserAsync` exists for this case. The profile must be deleted before the call. It needs administrator rights and a policy ("allow deployment operations in special profiles") that is disabled by default. It removes the binaries only when no other user has the app, and it does not clear the app's registration from the user's profile. | [VERIFIED: https://learn.microsoft.com/en-us/uwp/api/windows.management.deployment.packagemanager.cleanuppackageforuserasync] |
| Windows Installer (MSI) | Removes the components its tables list. Files the program created at run time, and per-user data in other profiles, stay behind. | [INFERENCE: Windows Installer tracks only the components and files in the package's tables] |
| WiX Burn bundles | Keep their packages in a Package Cache until the bundle itself is removed. | [VERIFIED: https://devblogs.microsoft.com/setup/packaging-caching-in-burn/] |
| Other installers (Inno Setup, NSIS, custom) | Whatever the uninstaller does. There is no standard for data folders. | [INFERENCE] |
| Local accounts | Deleting a local account outside Settings leaves the profile folder and its ProfileList entry. | [ASSUMPTION: widely reported. Not tested, because creating and deleting accounts on the test PC was not allowed.] |
| Windows setup's temporary account | On the test PC, an account that setup created and deleted left AppX state and a 0-byte `User Account Pictures\defaultuser0.dat`, but no profile folder, no ProfileList entry and no Recycle Bin folder (4.1). | [MEASURED: test PC, build 26300, p11, r1] |
| Firewall rules | Installers often add rules. When a user answers No to the firewall prompt, or is not an administrator, Windows creates block rules, typically one for TCP and one for UDP. | [VERIFIED: https://learn.microsoft.com/en-us/windows/security/operating-system-security/network-security/windows-firewall/rules] |

On the test PC, Windows' own cleanup tasks were:

| Task | State |
|---|---|
| `\Microsoft\Windows\ApplicationData\CleanupTemporaryState` (`rundll32 Windows.Storage.ApplicationData.dll,CleanupTemporaryState`) | Ready |
| `\Microsoft\Windows\ApplicationData\DsSvcCleanup` | Ready |
| `\Microsoft\Windows\AppxDeploymentClient\Pre-staged app cleanup` | **Disabled** |

[MEASURED: test PC, build 26300, p3 Get-ScheduledTask]

Fettle's `sys.temp.appx` already cleans the temporary stores.

Framework packages (VCLibs, Windows App Runtime, UI.Xaml) are destaged by the same rule as any package: automatically, once no strong reference remains, but not always at once [VERIFIED, Microsoft blog: https://devblogs.microsoft.com/insidemsix/msix-package-lifetime/]. On the test PC 11 such versions stayed staged for no user (4.1). Why they stay is not known [ASSUMPTION: some other strong reference, such as provisioning or pinning, still holds them].

## 4. Measurements on the test PC

### 4.1 Packages folders without an installed package

[MEASURED: test PC, build 26300, p3 and p11, Windows PowerShell 5.1]

| Check | Result |
|---|---|
| Packages for the current user | 126, in 116 families |
| Packages for all users | 144, in 126 families. There are also 49 bundles and 63 provisioned packages. |
| Folders in %LOCALAPPDATA%\Packages | 87. This covers the running user's folder only; other profiles were not listed. |
| Folders with no package for this user | 4, all 0 KB |
| Of those, AppContainer profiles | 3: two `cr.sb.<hex>` folders, whose Mappings DisplayName is "Chrome Sandbox", and `windows_ie_ac_001` |
| Of those, created by Windows with no mapping | 1: `ActiveSync`, holding an empty `LocalState\DiagOutputDir`, created at first sign-in |
| **Genuine orphan package-data folders** | **0** |
| Packages with no data folder | 33, mostly frameworks |
| AppContainer mappings for this user | 119, of which 33 have no folder |
| Folders in %PROGRAMDATA%\Packages | 41, all for installed packages. Each holds `<SID>\SystemAppData\Helium\Cache\*.dat`, about 24 KB per SID. |
| Per-SID folders for a SID with no profile | 3 families hold folders for `S-1-5-21-<machine>-1000`: `MicrosoftWindows.Client.CBS` 24,576 bytes (4 files); `...CoreAI` and `...OOBE` 0 bytes each (only an empty `SystemAppData` folder) [MEASURED: r1; the verifier measured the same] |
| AppX registrations for that SID | 14 packages in state Installed. Every one is also installed for SYSTEM and for the current user, so cleaning up would free no package files. |
| Other traces of that SID | `%PROGRAMDATA%\Microsoft\User Account Pictures\defaultuser0.dat`: 0 bytes, owned by SYSTEM, created 19:54:46, with no matching local account. The current user has a `<user>.dat` of the same kind. No `$Recycle.Bin` folder, no task folder and no `Installer\UserData` products for RID 1000. [MEASURED: r1] |
| Packages staged for no user | 11 (old UI.Xaml, VCLibs, WindowsAppRuntime and Store Engagement versions), 266 MB |
| Package folders in WindowsApps | 371. Two match nothing registered, staged or provisioned: two 2024 bundle folders whose newer versions are provisioned, 0 to 0.1 MB. |
| `WindowsApps\Deleted` | 11.5 MB in 3 entries from the previous day. `Merged`, `MovedPackages`, `Mutable`, `MutableBackup` and `Projected` were empty. |
| A packaged desktop app with data outside `Packages` | The installed Claude MSIX (`RuntimeBehavior="win32App"`) declares `unvirtualizedResources`, sets `desktop6:RegistryWriteVirtualization` to `disabled`, and lists 4 `ExcludedDirectories` (all under `$(KnownFolder:LocalAppData)`) and 12 `ExcludedKeys`. A real `%APPDATA%\Claude` folder exists, and no Uninstall entry names the app or its publisher. [MEASURED: r1; the verifier found the same] |

The account with RID 1000 has no ProfileList entry, no profile folder, no Recycle Bin folder and no MSI products. Its AppX state and the 0-byte picture placeholder remain.

[INFERENCE: RID 1000 was the temporary `defaultuser0` account that Windows setup (OOBE) creates and deletes. Evidence: the `defaultuser0.dat` placeholder created at 19:54:46, the verifier's User Profile Service events for that SID at 19:54, and RID 1000 being the first account RID on a machine.]

### 4.2 Installer cache files against registered ones

[MEASURED: test PC, build 26300, p4 and p10, WindowsInstaller.Installer COM with 's-1-1-0', context 7, patch filter 15]

| Check | Result |
|---|---|
| Products, all users | 14: 10 per-user unmanaged, 4 per-machine |
| Patches, all states | 0 |
| Cached packages referenced by products | 14 |
| Files directly in %WINDIR%\Installer | 28: 14 `.msi` files (about 433 MB; 02 measured the same set) and 14 `SourceHash{ProductCode}` files of about 20 KB |
| `SourceHash` files whose product is installed | 14 of 14 |
| `{ProductCode}` subfolders | 3, all for installed products (1.7, 136.6 and 63.1 KB) |
| Unreferenced `.msi` and `.msp` files | **0** |
| Referenced but missing | **0** |
| Registry `UserData` | S-1-5-18: 4 products, 2,664 components. Current user: 10 products, 4,309 components. 0 patches. |
| Time for the API pass | 197 ms in Windows PowerShell 5.1. The verifier's re-run took 324 ms through COM in pwsh 7.7. |
| `PatchesEx` per product | Calling `PatchesEx` for one machine-context product with an empty or null user SID raised `DISP_E_TYPEMISMATCH` through `InvokeMember` (verifier, pwsh 7.7). `PatchesEx('', 's-1-1-0', 7, 15)` for all products returned 0 patches. An implementation must treat such a failure as "cannot tell" (5.6). |
| Time to read all component paths from `UserData` | 2.0 s for 6,973 components and 6,864 file paths. These are **key paths**, one per component (5.16). |

What the cached packages themselves list [MEASURED: test PC, build 26300, r3, read from copies in the scratch folder]:

| Package | Components | Files | Directories | CreateFolder | Registry | RemoveFile | Other | Read time |
|---|---|---|---|---|---|---|---|---|
| Virtio-Win driver installer | 93 | 206 | 15 | 0 | 2 | 0 | 10 ServiceInstall | 116 ms |
| Python Test Suite | 1,591 | 1,589 | 229 | 87 | 1 | 276 | | 124 ms |
| Python Standard Library | 583 | 580 | 97 | 44 | 2 | 132 | | 107 ms |
| Python Documentation | 607 | 602 | 25 | 2 | 3 | 7 | 1 Shortcut | 112 ms |
| GitHub CLI | 3 | 1 | 3 | 0 | 1 | 0 | 2 Environment | 221 ms |
| Node.js | 1,943 | 1,937 | 462 | 1 | 6 | 3 | 4 Shortcut, 2 Environment | 149 ms |

Most of these packages use about one file per component, so their key paths name nearly every file. Virtio-Win does not: 206 files in 93 components. Only the tables list every file, folder, registry value, service and environment change.

### 4.3 Profile folders against ProfileList

[MEASURED: test PC, build 26300, reg query ProfileList, Get-CimInstance Win32_UserProfile, Get-LocalUser, Get-ChildItem of the profiles folder]

| Check | Result |
|---|---|
| ProfileList entries | S-1-5-18, S-1-5-19, S-1-5-20 and one user (`S-1-5-21-<machine>-1001`) |
| Profiles folder | `Default`, `Public`, the user's folder, the junctions `All Users` (to %PROGRAMDATA%) and `Default User`, and `desktop.ini`. No `defaultuser0`. |
| Folders without an entry | **0** |
| Entries without a folder | **0** |
| Local accounts | RIDs 500, 501, 503, 504 (built-in) and 1001 |
| `Win32_UserProfile.LastUseTime` | The same second for all four profiles. All four were loaded (`Loaded = True`), and the value equalled the moment of the query: a loaded profile reports "now" (verifier). This PC had no unloaded profile, so the test says nothing about unloaded ones. |
| ProfileList timestamps | The user's key has `LocalProfileLoadTimeHigh/Low` and `LocalProfileUnloadTimeHigh/Low`. |
| Policy "Delete user profiles older than..." | Not set |

### 4.4 Tasks and services with missing binaries

[MEASURED: test PC, build 26300, p5, Windows PowerShell 5.1]

| Check | Result |
|---|---|
| Scheduled tasks | 252, of which 247 are under `\Microsoft\` |
| Exec actions / COM handler actions | 96 / 158 |
| Exec actions whose program is missing | **1**, a Windows task: `\Microsoft\Windows\UpdateOrchestrator\USO_UxBroker` runs `%systemroot%\system32\MusNotification.exe`, which this build does not have. Its last result is 0x80070002 (file not found). It is still scheduled daily. |
| COM handler CLSIDs with no `InprocServer32` or `LocalServer32` | 8 actions with 8 distinct CLSIDs [MEASURED: r2, matching the verifier; the first version said 5]. **Six** are hosted by services through `AppID\LocalService`: TrustedInstaller (`StartComponentCleanup`), profsvc (`HiveUploadTask`), LxpSvc, shpamsvc (`SharedPC\Account Cleanup`), WaaSMedicSvc and refsdedupsvc. **One** is packaged COM (`HKLM\SOFTWARE\Classes\PackagedCom\ClassIndex`), used by the per-user `\SoftLanding\<SID>\` task outside `\Microsoft\`. **One** has no CLSID key at all: `\Microsoft\Windows\BrokerInfrastructure\BgTaskRegistrationMaintenanceTask`. That one is "unknown", not a shown false positive. |
| Win32 services with a missing binary | **0** of 279 |
| Drivers with a missing image | **0** of 419 |
| `ServiceDll` values with a missing file | **0** of 236 |
| Services registry keys | 777. 79 are unknown to the service manager. 24 of those, with an ImagePath, are per-user service templates (types 0x50 and 0x60, for example `CDPUserSvc`), all present. `sc query type= userservice` lists 48. |

### 4.5 Program and data folders

[MEASURED: test PC, build 26300, p1, p2, p9 and p10]

- **Uninstall entries.** There are 49 keys: 28 in HKLM (14 with a display name, 11 marked SystemComponent), 18 in WOW6432Node (4 with a display name), and 3 in HKCU. No uninstaller is missing.
- **MSI entries rarely carry an InstallLocation.**
  - GitHub CLI and Node.js have none, so no Uninstall entry points at `%PROGRAMFILES%\GitHub CLI` or `%PROGRAMFILES%\nodejs`.
  - The per-user Python bundle's folder in `%LOCALAPPDATA%\Programs` had no Uninstall reference either.
  - MSI component paths tied all of them to their products: GitHub CLI 1 path, nodejs 1,938, Virtio-Win 22, WSL 622, Python 4,281.
- **Third-party data folders with no reference from any Uninstall entry: 16.**
  - In %PROGRAMDATA%: 3. In %APPDATA%: 4. In %LOCALAPPDATA%: 9.
  - Every one belongs to installed software or to a portable script tool. One example, re-checked by the verifier: `%APPDATA%\Claude` belongs to an installed MSIX package that has no Uninstall entry at all [MEASURED: r1]. A "still used" check that reads only Uninstall entries would call it orphaned.
  - The tool-named folders (`npm`, `npm-cache`, `pip`, `NuGet`) do not carry the product's name.
  - Windows itself created another 8 or more such folders in %LOCALAPPDATA%: `Comms`, `ConnectedDevicesPlatform`, `D3DSCache`, `PackageManagement`, `PeerDistRepub`, `PlaceholderTileLogoFolder`, `Publishers`, `VirtualStore`.
- **Program files inside data roots.** Besides `%LOCALAPPDATA%\Programs` (61 PE files), two data-root folders hold executables or DLLs: `%APPDATA%\Claude` and `%LOCALAPPDATA%\tree-sitter-language-pack` [MEASURED: r1, PE files to depth 2]. There were no Squirrel-style folders (`Update.exe` with `app-<version>`), no ClickOnce store (`%LOCALAPPDATA%\Apps\2.0`), and no winget portable, Scoop, Chocolatey, Steam or Oculus roots on this PC [MEASURED: r1, `Test-Path`].
- **Name traps.** `%APPDATA%\Adobe\Flash Player\NativeCache` exists, empty, created one minute after the profile, with no Adobe product installed. The Default profile has no Adobe folder, so something creates it at first sign-in.
- **Empty or near-empty folders that Windows created.**
  - `%PROGRAMFILES%\ModifiableWindowsApps`: empty here, owner TrustedInstaller, attributes "Directory" only [MEASURED: r1]. It is not an unused folder: Windows projects the install folders of modifiable Store games there (`desktop6:MutablePackageDirectories`, Windows 10 1903 and later) [VERIFIED: https://learn.microsoft.com/en-us/uwp/schemas/appxpackage/uapmanifestschema/element-desktop6-mutablepackagedirectories]. On a gaming PC it is populated.
  - `%PROGRAMFILES%\Uninstall Information`
  - `%PROGRAMFILES%\Windows Sidebar` (Hidden and System) and its x86 twin. They are not empty: each holds the empty folders `Gadgets` and `Shared Gadgets` (verifier).
  - `%PROGRAMDATA%\SoftwareDistribution`, `%PROGRAMDATA%\ssh`, `%PROGRAMDATA%\Whesvc`
- **Creation times are not install times here.** WMI's OS install date is 2026-12-11 19:54:48, the user's profile folder was created at 19:55, and Virtio-Win at 20:01. The Git, nodejs, WSL and GitHub CLI folders carry creation times of 12:16 to 12:22 the same day (verifier). The gap is about 8 hours, the same as this PC's UTC offset. [INFERENCE: the VM's clock was corrected during setup. This is a property of this test PC, not of Windows in general.]
- **Owners** (verifier, `Get-Acl` of every top-level folder):
  - Windows folders at the top of both Program Files trees are owned by TrustedInstaller, except `MSBuild`, `Microsoft.NET` (x86) and `Uninstall Information`, which SYSTEM owns.
  - In %PROGRAMDATA%, `Whesvc`, `USOShared` and `SoftwareDistribution` are owned by SYSTEM, and `ssh` by Administrators.
  - Third-party folders are owned by SYSTEM (`GitHub CLI`, `nodejs`, `Virtio-Win`, `WSL`) or by Administrators (`Git`, `%PROGRAMFILES(X86)%\Microsoft`).
  - So only TrustedInstaller ownership separates Windows folders from third-party ones. SYSTEM- and Administrators-owned Windows folders need the clean-install baseline (guard 4).
  - One per-user OneDrive folder in %PROGRAMDATA% is owned by the user.
- **Hard links** (not re-checked by the verifier).
  - Files in Windows folders have a second name in `%WINDIR%\WinSxS`. Examples: `MSBuild`, `WindowsPowerShell`, `Common Files`, and parts of `%PROGRAMDATA%\Microsoft`.
  - Git (`git-lfs.exe`, two names inside the Git folder) and Edge (up to seven names inside `%PROGRAMFILES(X86)%\Microsoft`) use hard links inside their own trees.
  - WindowsApps deduplicates files between packages with hard links.
- **Signers and company names of program files** [MEASURED: test PC, build 26300, r2, Windows PowerShell 5.1]:
  - `Get-AuthenticodeSignature` took 5.6 s for 300 PE files in the Git folder (about 19 ms each); 255 were unsigned, 44 had a valid Authenticode signature. It took 2.3 s for 200 System32 EXEs, all valid through a catalog.
  - Reading `VersionInfo.CompanyName` for the same 300 Git files took 7.0 s and gave 14 different company names, mostly of bundled libraries.
  - The signer matched the Uninstall entry's Publisher exactly for GitHub CLI, Python and WSL ("Microsoft Corporation"); after punctuation was removed for Virtio-Win ("Red Hat Inc." and "Red Hat, Inc."); and not at all for Git (signer "Johannes Schindelin", Publisher "The Git Development Community") or Node.js (signer "OpenJS Foundation", Publisher "Node.js Foundation").
- **Sizes.**
  - `%PROGRAMFILES%\WindowsApps` 7.7 GB;
  - `%PROGRAMFILES(X86)%\Microsoft` 9.6 GB;
  - `%PROGRAMFILES%\WSL` 1.2 GB;
  - the per-user VS Code install 1.1 GB.

### 4.6 Other classes

| Class | Result | Measured with |
|---|---|---|
| Firewall, local store | 508 rules (271 inbound allow, 237 outbound allow, 0 block). 423 carry `App=`; 137 of those are `System`, which leaves 286 program rules. **10 name a missing program, all Windows defaults, all disabled**, all in `@FirewallAPI.dll` groups: Peer to Peer Collaboration (`%SystemRoot%\system32\p2phost.exe`, 4) and Media Center Extenders (`%SystemRoot%\ehome\*.exe`, 6). 85 rules carry `PFN=`, all for installed packages. | p6, registry and `Get-NetFirewallRule`; detail by the verifier |
| Firewall, AppIso store | 379 rules, all with `PFN=`. 9 name a PFN that is not an installed package. **2 are real leftovers**: `Microsoft.Copilot_8wekyb3d8bbwe`. No Copilot package is installed, staged or provisioned; Copilot is a desktop Uninstall entry here. AppX deployment events date the package's removal to setup day (8.2). **7 are false positives**: AppContainer names that are not packages (`windows_ie_ac_001` ×3, `microsoft.windows.fontdrvhost` ×2, `defenderaiplatformhost` ×2). | p6; verifier with `Get-AppxProvisionedPackage` in 5.1 |
| Shortcuts | User Start menu: 18 `.lnk` (3 with no TargetPath). All-users Start menu: 38 `.lnk` and 3 `.url`. Taskbar pins 2, Quick Launch 3, SendTo 1, Recent 4. **Broken: 0.** Windows folders with no shortcuts (7): user Start menu `Accessories`, `Administrative Tools`, `Maintenance`, `Startup`; all-users `Accessibility`, `Maintenance`, `Startup`. `System Tools` and `Windows PowerShell` hold shortcuts here. **One vendor's empty program group**: the user Start menu folder `Anthropic`. It belongs to an installed MSIX app that has no Uninstall entry, so it is not a leftover. | p7; verifier with `Get-AppxPackage` |
| App Paths, Run keys | App Paths: HKLM 18, WOW 18, HKCU 22, none missing. Run: 1, 0 and 1 values, none missing. | p7 |
| Driver packages | 14 third-party INFs (virtio balloon, fwcfg, pvpanic, viofs, vioinput, viorng, vioscsi, vioser, viostor, netkvm, viogpudo; a QEMU serial driver; a Microsoft printer driver, `prnms009.inf`; a Microsoft voice-clarity audio effect). **No duplicate original names**, so `sto.drivers.old` would do nothing. 5 are bound to present devices. There is 1 non-present device. `FileRepository` has 738 folders. | `pnputil /enum-drivers`, `Get-WindowsDriver -Online` (5.1). A per-device `Get-PnpDevice` property probe took 141 s. |
| Runtimes | .NET Framework 4 Release 534296. .NET Framework 3.5 enabled. No `%PROGRAMFILES%\dotnet`. **No Visual C++ Redistributable installed**: no Uninstall entries, no `VC\Runtimes` key, no `vcruntime140.dll` in System32 or SysWOW64. VCLibs AppX frameworks: 3 versions, each in x86 and x64. | registry, file checks, `Get-AppxPackage` |
| Downloads | 3 files, 10 MB: an installer EXE of 7.8 MB, an `.ini` and a `.ps1`. No `Zone.Identifier` streams. | `Get-ChildItem`, `Get-Item -Stream` |
| Event logs as an install history | Application log: 20 MB, circular, 1,777 records in 3.2 MB after three days, oldest record from setup. MsiInstaller events: 14 × 1033 (installed), 14 × 11707 (installation completed successfully), 14 × 1040 and 14 × 1042 (transaction start and end); 0 × 1034 (removal), because nothing was removed. `Microsoft-Windows-AppXDeploymentServer/Operational`: 5 MB, 6,816 records in three days; it records package removals with the full package name (8.2). | r1, u3, `Get-WinEvent -ListLog`, `-FilterHashtable` |
| Leftovers of deleted accounts | RID 1000: 3 per-SID AppX folders (24,576, 0 and 0 bytes), 14 AppX registrations, `defaultuser0.dat` (0 bytes). No profile, ProfileList entry, Recycle Bin folder, task folder or MSI products. | p11, r1 |

### 4.7 Experiments: renaming a folder on the same volume

[MEASURED: test PC, build 26300, Windows PowerShell 5.1, on folders and processes the experiments created: x1, x2 and x4 for this document; x1b, x1c and x3 by the verifier]

| Case | Folder rename on the same volume | Delete of the file itself | In the process's module list | Write open of the file (x4) |
|---|---|---|---|---|
| Nothing open | Moved | | | OK |
| A file in a subfolder open with share Read | Refused, access denied | | | |
| The same, share ReadWrite | Refused | | | |
| The same, share ReadWrite plus Delete | Refused | | | |
| Another process's current directory inside | Refused | | | |
| An EXE inside is running | **Moved** | Refused | yes (main module) | **Refused, sharing violation 0x80070020**, before and after the folder was renamed; OK again after the process ended |
| A DLL loaded normally (`LoadLibraryEx` flags 0) | **Moved** (verifier) | Refused | yes | **Refused, 0x80070020** |
| A DLL loaded with `LOAD_LIBRARY_AS_IMAGE_RESOURCE` (0x20, and 0x22 with datafile) | **Moved** (verifier) | **Refused** | **no** | **Refused, 0x80070020** |
| A DLL loaded with `LOAD_LIBRARY_AS_DATAFILE` (0x2) | | OK | no | OK |
| A DLL loaded with `LOAD_LIBRARY_AS_DATAFILE_EXCLUSIVE` (0x40) | Refused: the load keeps a handle open (verifier) | OK | no | Refused, 0x80070020 |
| Moved into a folder whose protected ACL holds an inheritable allow entry | Security descriptor kept: yes. Inherited the new parent's entry: no. Creation time unchanged: yes. | | | |

Correction: the first version of this table said that a DLL loaded as an image resource could be deleted. The holder process in that run (x2) never checked that its `LoadLibraryEx` call had worked, so the DLL was most likely never loaded. The verifier's re-run with a checked loader, and x4, both show that an image-resource load blocks deletion like a normal load.

Image paths after the rename [MEASURED: x4]. After the folder holding a running EXE was renamed, all four ways to ask for the image path still returned the **old** path: `Get-Process` `.Path`, `QueryFullProcessImageName`, `GetModuleFileNameEx` and `GetMappedFileName` on the image base. A path-based sweep is therefore wrong whenever a folder above a running image was renamed after the process started.

File IDs [MEASURED: verifier x3]. A file opened with `OpenFileById` and then asked for `GetFinalPathNameByHandle` revealed a random folder name whose parent could not be listed. File IDs survive a same-volume rename.

What this means for the design:

- Windows protects open files and current directories by refusing the rename.
- Windows does not protect a running program or a loaded module. The program keeps running from the new place and later fails to find sibling files by their old path (05, 5.5).
- Module lists miss image-resource loads, and image paths go stale. Neither can be the in-use test. A write open of each file can: it failed with a sharing violation in every case where the file was mapped as an image or held open without write sharing, and it succeeded for the idle file and the plain datafile load. The one load it misses, a plain datafile load, does not block deletion, and the process keeps its mapped copy [INFERENCE: a mapped data view stays valid after the file's name is gone]. An access-denied answer (for example a read-only file) means "cannot tell".
- A moved tree keeps its old permissions. A file that standard users could change before the move can still be changed after it by anyone who knows its path or its file ID. Every user holds the right to bypass traverse checking by default [VERIFIED: https://learn.microsoft.com/en-us/previous-versions/windows/it-pro/windows-10/security/threat-protection/security-policy-settings/bypass-traverse-checking]. A random store name is therefore not a security boundary.

## 5. Inventory by class

### 5.0 Overview

| Class | Test PC | Typical value | Risk of removal | Proposal | Fettle coverage |
|---|---|---|---|---|---|
| Program folders | 0 candidates | MB to GB | Moderate | Quarantine, opt-in | GAP: `leftover.<hash>` |
| Per-user program folders inside data roots (Squirrel, `%APPDATA%\<App>` with binaries) | 2 data-root folders hold PE files, both live | MB to GB | Moderate | Treat as program roots (5.1) | GAP: `leftover.<hash>` |
| Program data folders | 0 real; 16 false positives for a naive rule | KB to GB | Moderate (settings and state) | Quarantine only with removed-owner evidence | GAP: `leftover.<hash>` |
| Data that packaged desktop apps write outside `Packages` | 1 live app does this | KB to GB | Moderate (settings and state) | Only from the pre-uninstall record (manifest) | GAP: `leftover.<hash>` |
| AppX data folders without a package | 0 real; 4 false positives | KB to GB | Moderate (data may be kept on purpose) | Report only until a VM test; then quarantine, opt-in | GAP (`sys.temp.appx` cleans temporary stores only) |
| AppContainer profiles | 3 folders, all live | KB | Moderate | Never | n/a |
| AppX per-SID folders and registrations of deleted accounts | 3 folders (24,576, 0 and 0 bytes); 14 registrations | about 0 | Moderate | Report only | GAP: report |
| Other leftovers of deleted accounts (picture placeholder, Recycle Bin, task folder, MSI products) | 1 placeholder of 0 bytes | KB to GB | Moderate to high | Report only | GAP: report |
| WindowsApps `Deleted` and staged packages | 11.5 MB; 266 MB staged | 0.1 to 1 GB | High by file | Never by file | n/a (02) |
| `ModifiableWindowsApps` and the ClickOnce store | empty; absent | MB to GB | High | Never | n/a |
| Windows Installer cache | 0 orphans of 14 | 0 to GB | High | Quarantine, opt-in, kept until the user purges | GAP: `sto.installer.orphans` (02) |
| User profiles | 0 orphans | GB | High (user data) | Report only | GAP: report |
| Scheduled tasks | 1 dead Exec action (Windows); 8 COM actions flagged by a naive rule: 7 live, 1 unknown | none | Moderate | Report. Later: unregister with XML export. | Partial: `task.*` disable |
| Services | 0 | none | High | Report only | GAP: report (06) |
| Shortcuts and Start menu groups | 0 broken; 1 vendor's empty group | none | Low | Extend item | Partial: `exp.shortcuts.broken` |
| Firewall rules | 10 dead (Windows, disabled); 2 for an uninstalled package | none | Security setting | Report only | `net.firewall` (full reset only) |
| Driver packages | 14, 0 superseded | MB to GB | High | Keep the existing item | `sto.drivers.old`, `sto.cleanmgr.drivers` |
| .NET and VC++ runtimes | nothing removable | | High | Never | Guard list |
| Installers in Downloads | 3 files, 10 MB | MB to GB | User data | Report only | GAP: report |
| Package Cache | 29 MB per user | MB to GB | High | Report only | 02 (refused) |
| Vendor registry keys | not scanned machine-wide (06) | KB | Moderate | Only from the pre-uninstall record | 06's `orphan.*` |

### 5.1 Program folders of removed programs

| Field | Detail |
|---|---|
| Location | `%PROGRAMFILES%\*`, `%PROGRAMFILES(X86)%\*`, `%LOCALAPPDATA%\Programs\*`, one or two levels deep (`<Vendor>\<App>`). Also per-user program folders that sit inside data roots, which are judged as program roots: a Squirrel install (`%LOCALAPPDATA%\<App>` holding `Update.exe`, `packages` and `app-<version>` folders) [VERIFIED: https://github.com/Squirrel/Squirrel.Windows/blob/develop/docs/using/install-process.md], and any `%APPDATA%\<App>` or `%LOCALAPPDATA%\<App>` folder that holds PE files [MEASURED: 2 on the test PC, 4.5]. |
| Detection rule | No live reference into the folder from the reference index (6.3). The folder passes every guard (6.4). Confidence is Certain or Likely (6.5). |
| False-positive traps | Windows folders that are empty or look unused (`Uninstall Information`, `Windows Sidebar`, `MSBuild`, `Microsoft.NET\RedistList`) [MEASURED: p8 scored them VeryGood or Questionable]. `ModifiableWindowsApps`, which is the projection root for modifiable Store games and is on the Never list (5.5). MSI programs with no InstallLocation [MEASURED: nodejs, GitHub CLI]. Names that do not match the product (`nodejs` and "Node.js", `WSL` and "Windows Subsystem for Linux") [MEASURED: p8]. Shared vendor folders. Portable apps unpacked into Program Files. Programs that package managers and game stores installed without an ordinary Uninstall entry: winget portable packages (default roots `%LOCALAPPDATA%\Microsoft\WinGet\Packages` per user and `%PROGRAMFILES%\WinGet\Packages` per machine) [VERIFIED: https://github.com/microsoft/winget-cli/blob/master/doc/Settings.md], Scoop, Chocolatey, Steam and Oculus libraries, which BCU scans as separate sources [VERIFIED: BCU `UninstallToolsGlobalConfig.cs`, `ScanSteam`, `ScanScoop`, `ScanChocolatey`, `ScanOculus`]. The ClickOnce store (`%LOCALAPPDATA%\Apps\2.0`) [VERIFIED: https://learn.microsoft.com/en-us/troubleshoot/developer/dotnet/framework/installation/clickonce-application-fails-update], which is never a candidate. Programs installed per user by another account. Programs registered only in another user's HKCU. |
| Risk | Moderate. A wrong guess breaks the program until it is restored or reinstalled. |
| Value | MB to GB per folder. 0 on the test PC. |
| Reversible | Yes, while in quarantine: a same-volume rename plus the manifest and journal (section 7). |
| Fettle coverage | GAP. Proposed: the dynamic item family `leftover.<hash>` (R1). |

### 5.2 Program data folders

| Field | Detail |
|---|---|
| Location | `%PROGRAMDATA%\*`, `%APPDATA%\*`, `%LOCALAPPDATA%\*`, `%USERPROFILE%\AppData\LocalLow\*`, one or two levels deep. |
| Detection rule | Missing references prove nothing here. Programs compute their data paths at run time and record them nowhere. A folder is offered only with positive evidence that its owner was removed (6.5, 8.5): Fettle's pre-uninstall record (tier A); or an exact name match to a program that a removal record names (Fettle's journal, MsiInstaller 1034 or 11724, an AppX Remove event; 8.2); or a dead reference into the folder (tier C). In every case there must be no installed program **or AppX package** of the same name or publisher. A hit from the named search (8.4) alone stays report only until its gate passes. A folder that holds PE files is judged as a program root (5.1). |
| False-positive traps | 16 third-party folders of installed or portable software, with no Uninstall reference [MEASURED: 4.5]. Data of installed MSIX desktop apps, which have no Uninstall entry (`%APPDATA%\Claude`) [MEASURED: r1]. Tool-named folders (`npm`, `pip`, `NuGet`). Folders Windows creates at first sign-in (`Adobe\Flash Player\NativeCache`, `Comms`, `PeerDistRepub`, `PlaceholderTileLogoFolder`). Vendor folders shared by several products (`%APPDATA%\Microsoft`, `%PROGRAMDATA%\Microsoft`). Data a user keeps on purpose after uninstalling: game saves, licences. Microsoft gives game saves as the example of data that a packaged app writes outside its store so that it outlives the app [VERIFIED: https://learn.microsoft.com/en-us/windows/msix/desktop/flexible-virtualization]. |
| Risk | Moderate. This is the user's settings and state. |
| Value | KB to GB. 0 on the test PC. |
| Reversible | Yes, while in quarantine. The retention is long because a loss shows up only when the program is reinstalled. |
| Fettle coverage | GAP. Proposed: `leftover.<hash>`, data roots only with removed-owner evidence (R4, tier C). |

### 5.3 AppX data folders and AppContainer profiles

| Field | Detail |
|---|---|
| Location | `%LOCALAPPDATA%\Packages\<folder>` for the running user only. |
| Detection rule | All of these must hold: the folder name parses as a family name (`<Name>_<13-character publisher ID>`); no package of that family is installed or staged for any user, and none is provisioned; the name is not an AppContainer moniker in the user's `HKCU\Software\Classes\Local Settings\Software\Microsoft\Windows\CurrentVersion\AppContainer\Mappings`; the name is not on the list of folders Windows creates (`ActiveSync`). |
| False-positive traps | AppContainer profiles that programs create with `CreateAppContainerProfile` also live here, with names that are not families: Chromium's `cr.sb.*` sandbox, `windows_ie_ac_001` [MEASURED: 3 of 4 folders without a package] [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/api/userenv/nf-userenv-createappcontainerprofile]. Only the owning program should delete those, with `DeleteAppContainerProfile` [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/api/userenv/nf-userenv-deleteappcontainerprofile]. Folders Windows creates. Packages being updated or re-registered at the moment of the scan. **Data kept on purpose**: removal with `PreserveApplicationData` or `PreserveRoamableApplicationData` (section 3). **Windows 11 archived apps**: archiving is on by default [VERIFIED: policy CSP `AllowAutomaticAppArchiving`], and third-party guides say an archived app keeps its data [community]. Whether an archived app stays registered, so that the folder still has a package, is not verified [ASSUMPTION: verify in a VM]. |
| Risk | Moderate. The first version said Low. The folder may hold data that someone kept on purpose, and the archived-app case is not settled. |
| Value | Usually KB. Can be large for apps with local databases. 0 on the test PC. |
| Reversible | Yes, through the per-user quarantine, once offered. |
| Fettle coverage | GAP. Report only until a VM test settles archived apps and preserved data (R9). Then `leftover.<hash>` with source "packaged app data" (R1). AppContainer profiles: never. |

**Data that packaged desktop apps write outside `Packages`.** This is a separate case and is not detected from the `Packages` folder at all.

| Field | Detail |
|---|---|
| Location | Whatever the manifest declares as unvirtualized: all of HKCU or all of AppData (`desktop6:RegistryWriteVirtualization` or `desktop6:FileSystemWriteVirtualization` set to `disabled`, with the `unvirtualizedResources` capability), or the `ExcludedDirectories` under `%USERPROFILE%\AppData` and `ExcludedKeys` under HKCU (Windows 11) [VERIFIED: https://learn.microsoft.com/en-us/windows/msix/desktop/flexible-virtualization]. Also changes to AppData files that existed before, and writes anywhere else the user can write [VERIFIED: same page]. |
| Detection rule | Only from Fettle's pre-uninstall record: before an `appx` removal, read the package's `AppxManifest.xml` and record each declared location that exists (6.6). After the removal, a recorded `ExcludedDirectory` or `ExcludedKey` that still exists is Certain. When the manifest disables virtualization for all of AppData or HKCU, only name-matched folders and keys (`<Publisher>\<App>`, `<App>`) are recorded, and they are Likely. |
| False-positive traps | The same publisher's other apps. Excluded locations that belong to another product, for example `%LOCALAPPDATA%\Microsoft\Office\16.0\WEF` in the Claude manifest [MEASURED: r1]. Such shared locations are never recorded. |
| Risk | Moderate: settings and state. |
| Reversible | Yes, through the per-user quarantine (files) and 06's export-first tier (keys). |
| Fettle coverage | GAP. Tier A only (R4). |

### 5.4 AppX state of deleted accounts

| Field | Detail |
|---|---|
| Location | `%PROGRAMDATA%\Packages\<family>\<SID>`, and package registrations for that SID. |
| Detection rule | The SID starts with this machine's account-domain prefix, is absent from the local account database and from ProfileList, and appears in `PackageUserInformation` or as a per-SID folder. |
| False-positive traps | Domain and Entra ID accounts (`S-1-12-1-...`) cannot be resolved offline and must count as unknown. SYSTEM (S-1-5-18) legitimately has Installed and Staged packages [MEASURED: 50 Installed, 11 Staged]. |
| Risk | Moderate. The registration lives in Windows' deployment state. The only supported cleanup is `CleanupPackageForUserAsync`, which needs a policy change, runs only after the profile is deleted, and does not clear the registration from the user's profile [VERIFIED: https://learn.microsoft.com/en-us/uwp/api/windows.management.deployment.packagemanager.cleanuppackageforuserasync]. |
| Value | About 0. The 14 packages were also installed for other users, and the folders held 24,576, 0 and 0 bytes [MEASURED: 4.1]. |
| Reversible | No. |
| Fettle coverage | GAP. Report only. Do not enable the policy: changing deployment policy to tidy kilobytes is not worth it. |

**Other leftovers of deleted accounts.** All are report-only, listed with the SID and the size:

| Leftover | Where | Test PC | Why report only |
|---|---|---|---|
| Account picture placeholder | `%PROGRAMDATA%\Microsoft\User Account Pictures\<name>.dat` | `defaultuser0.dat`, 0 bytes, SYSTEM-owned [MEASURED: r1] | No space; the name is all that links it to an account [INFERENCE] |
| Recycle Bin of the account | `<drive>:\$Recycle.Bin\<SID>` on every volume | none for RID 1000 | The deleted user's files; user data |
| Per-user task folder | `\<SID>\` folders in Task Scheduler, such as `\SoftLanding\<SID>\` | none for RID 1000; one for the live user | Tasks are handled by 5.8 |
| Per-user MSI products | `HKLM\...\Installer\UserData\<SID>\Products` | none for RID 1000 | Their cached packages in `%WINDIR%\Installer` stay referenced, so 5.6 never offers them, and Windows Installer cannot uninstall them in the normal way once the account is gone [INFERENCE: a per-user product is removed in its user's context]. Point the user to a supported repair. |
| Packaged app state | 5.4 above | 14 registrations, 3 folders | See above |

Detection uses the SID resolver (R3): a local SID with this machine's prefix that is absent from the local account database. Domain and Entra ID SIDs are "unknown" when offline.

### 5.5 WindowsApps, `Deleted` and staged packages

| Field | Detail |
|---|---|
| Location | `%PROGRAMFILES%\WindowsApps`, including `Deleted`. Also `%PROGRAMFILES%\ModifiableWindowsApps`, where Windows projects the install folders of Store games that declare `desktop6:MutablePackageDirectories` (Windows 10 1903 and later, restricted capability `modifiableApp`) [VERIFIED: https://learn.microsoft.com/en-us/uwp/schemas/appxpackage/uapmanifestschema/element-desktop6-mutablepackagedirectories]. |
| Detection rule | None for removal. |
| False-positive traps | Package folders that match nothing registered can still be bundles or resource packs of provisioned packages [MEASURED: 2 such folders]. WindowsApps uses hard links between packages [MEASURED: p9]. `ModifiableWindowsApps` is empty on a PC without such games and looks unused [MEASURED: p8 rated it VeryGood]. |
| Risk | High. Both folders are TrustedInstaller-owned packaging state. |
| Value | 11.5 MB in `Deleted`; 266 MB staged on the test PC. |
| Reversible | No. |
| Fettle coverage | Never by file; both folders are on the Never list (R4) and in guard 5. Windows destages packages that have no strong reference left, automatically but not always at once [VERIFIED, Microsoft blog: https://devblogs.microsoft.com/insidemsix/msix-package-lifetime/]. The "Pre-staged app cleanup" task is disabled by default [MEASURED]. Report sizes only (02). |

### 5.6 Windows Installer cache orphans

| Field | Detail |
|---|---|
| Location | `.msi` and `.msp` files directly in `%WINDIR%\Installer`. |
| Detection rule | **Referenced set:** the union of two sources. (1) The API: `MsiEnumProductsEx` with `s-1-1-0` and all contexts, `LocalPackage` from `MsiGetProductInfoEx`, and `MsiEnumPatchesEx` with all states, `MSIPATCHSTATE_ALL` = 15. (2) The registry: `LocalPackage` values under `Installer\UserData\<SID>\Products\<code>\InstallProperties` and `UserData\<SID>\Patches\<code>`. **Candidate:** a top-level `.msi` or `.msp` file in neither set, older than 7 days. **Abort the whole item**, and say "cannot tell", when the API fails or returns access denied (enumerating other users' products and patches needs administrator rights; otherwise `ERROR_ACCESS_DENIED`), when any per-product call fails (for example the `DISP_E_TYPEMISMATCH` that `PatchesEx` raised for a machine-context product with an empty user SID, 4.2), or when the API and the registry disagree about a product or patch. |
| False-positive traps | Across all users, `MsiEnumProductsEx` skips per-user-unmanaged products that are only advertised [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/api/msi/nf-msi-msienumproductsexw]. `MsiEnumPatchesEx` misses some patches of other users: per-user-unmanaged patches applied by Windows Installer before 3.0, and, for `MSIPATCHSTATE_REGISTERED`, patches registered for other users and applied per-user-unmanaged [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/api/msi/nf-msi-msienumpatchesexw]. The registry union covers both gaps. Packages of per-user products of deleted accounts stay referenced and are never orphans (5.4). `Win32_Product` runs a consistency check that can reconfigure every product and logs event 1035 for each one [VERIFIED: https://learn.microsoft.com/en-us/troubleshoot/windows-server/admin-development/windows-installer-reconfigured-all-applications], so it is never used. An install in progress has cached its package but not yet registered it: check the servicing gate and the 7-day age. Never touch `{ProductCode}` subfolders (shortcut and Add/Remove icons), `SourceHash{...}` files, or `$PatchCache$`, which has its own item in 02. PatchCleaner ships a default exclusion filter, "Acrobat", and warns about false positives [VERIFIED: https://www.homedev.com.au/free/patchcleaner]. |
| Risk | High. A missing cached package makes repair, patching and uninstall fail, often long after the files went missing. The cached files are unique to each computer and cannot be copied from another one. Microsoft's fixes are a repair from the original media, the FixMissingMSI tool, a manual restore from the original media or update package, or a restore from a system-state backup. The same page warns that "Manual changes in this directory can cause problems", and tells administrators with repeated cache damage to look for third-party cleanup tools that prune the folder [VERIFIED: https://learn.microsoft.com/en-us/troubleshoot/sql/database-engine/install/windows/restore-missing-windows-installer-cache-files; the older URL in the first version redirects there]. That warning is aimed at tools like this item. |
| Value | 0 on the test PC. It can be large on old PCs with many removed products and patches [ASSUMPTION]. |
| Reversible | Yes, while in quarantine. The file keeps its exact name, because `LocalPackage` stores that name. Retention is "until I purge" by default (7.7): a wrongly judged package shows up only at that product's next patch, repair or uninstall, which can be more than a year away for a rarely serviced product [INFERENCE]. |
| Fettle coverage | GAP. 02 already proposes `sto.installer.orphans` (high risk, off, quarantine). This document supplies the quarantine. The item's description must quote Microsoft's warning above. REFERENCE.md section 6 keeps refusing plain deletion from this folder. |

How others do it:

- PatchCleaner reads the installed products and patches through WMI and compares them with the folder. It recommends moving files rather than deleting them [VERIFIED: https://www.homedev.com.au/free/patchcleaner].
- Its last version is 1.4.2.0, dated 3 March 2016. It is freeware, closed source, and needs VBScript and .NET 4.5.2 [VERIFIED: same page].

### 5.7 User profiles

| Field | Detail |
|---|---|
| Location | The profiles folder, which is `ProfilesDirectory` in `HKLM\SOFTWARE\Microsoft\Windows NT\CurrentVersion\ProfileList`, and the ProfileList keys. |
| Detection rule | **Orphan folder:** a folder under the profiles folder that no `ProfileImagePath` names. Skip `Default`, `Public`, the `All Users` and `Default User` junctions, and `desktop.ini`. **Stale entry:** a ProfileList key whose folder is missing. **Deleted account:** a local SID (this machine's prefix) that is absent from the local account database. |
| False-positive traps | Domain and Entra ID SIDs cannot be resolved while offline; that never proves an account is deleted. `<SID>.bak` keys are part of Windows' temporary-profile recovery. Folders named `<user>.<DOMAIN>` or `<user>.000` belong to live accounts. Special profiles. `Win32_UserProfile.LastUseTime` of a loaded profile is simply the time of the query [MEASURED: 4.3]; its value for unloaded profiles was not tested. Since Windows 10 and Server 2019, profile age is tracked in the ProfileList load and unload timestamps, not in the `NTUSER.DAT` time, which any program that loads the hive changes [VERIFIED: https://learn.microsoft.com/en-us/troubleshoot/windows-server/support-tools/scripts-retrieve-profile-age-delete-aged-copies]. Fettle uses the ProfileList timestamps because that page says so, not because of the measurement here. |
| Risk | High. A profile folder holds a person's documents. |
| Value | Often GB. 0 on the test PC. |
| Reversible | No. `DeleteProfileW` and the supported UI delete the profile. |
| Fettle coverage | GAP. Report only, with the folder size and the supported way to delete. |

Ways to delete a profile:

1. Supported: System Properties, Advanced, User Profiles, Delete. This needs an administrator [VERIFIED: https://learn.microsoft.com/en-us/troubleshoot/windows-server/user-profiles-and-logon/delete-user-profile].
2. Supported API: `DeleteProfileW`, for administrators [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/api/userenv/nf-userenv-deleteprofilew].
3. Supported policy: "Delete user profiles older than a specified number of days on system restart" [VERIFIED: https://learn.microsoft.com/en-us/windows/client-management/mdm/policy-csp-admx-userprofiles].
4. **Not supported**, an example only: Microsoft's sample script, which the page itself marks as not supported under any Microsoft standard support program. It selects `Win32_UserProfile` instances with `Loaded = 'False'` and `Special = 'False'`, calls `Win32_UserProfile.Delete()`, and warns that a profile may be only partly deleted. It reads `LocalProfileUnloadTime` for local computers but `LocalProfileLoadTime` for remote ones; Fettle should not copy that inconsistency [VERIFIED: https://learn.microsoft.com/en-us/troubleshoot/windows-server/support-tools/scripts-retrieve-profile-age-delete-aged-copies].

Fettle should name the account (when known), the folder size and the last-use time from the ProfileList timestamps. It should open System Properties (`SystemPropertiesAdvanced.exe`) on request. It should not delete profiles itself.

### 5.8 Scheduled tasks

| Field | Detail |
|---|---|
| Location | Task Scheduler. Never edit `Schedule\TaskCache` directly (06, 7.15). |
| Detection rule | An Exec action whose program, after expanding environment variables, resolves to a missing file on a fixed local drive. 06's resolver decides "missing" against "unknown". COM handler actions are not judged by registry lookups (see traps). |
| False-positive traps | COM handlers hosted by a service through `AppID\LocalService`, or by packaged COM (`HKLM\SOFTWARE\Classes\PackagedCom\ClassIndex`) [MEASURED: 7 of 8 flagged COM actions were live; the eighth has no CLSID key and is unknown]. Windows tasks for components the build lacks (`USO_UxBroker`) [MEASURED]. Bare program names resolved through PATH. Per-user task folders such as `\SoftLanding\<SID>\`. |
| Risk | Moderate. Tasks often run as SYSTEM, and deleting one cannot be undone without its definition. |
| Value | No space. Fewer failed runs. |
| Reversible | Disable: yes (the existing `task.*` items). Unregister: only with the XML saved first. `Export-ScheduledTask` returns the definition as XML [VERIFIED: https://learn.microsoft.com/en-us/powershell/module/scheduledtasks/export-scheduledtask], and `Register-ScheduledTask -Xml` re-creates it. The password is ignored for SYSTEM, LocalService and NetworkService [VERIFIED: https://learn.microsoft.com/en-us/powershell/module/scheduledtasks/register-scheduledtask]. Only the logon types `Password` (1) and `InteractiveTokenOrPassword` (6) need a password at registration; S4U stores none, and InteractiveToken, Group and ServiceAccount principals need none [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/taskschd/principal-logontype]. The logon type in the exported XML is therefore the gate. |
| Fettle coverage | Partial. Report dead actions, and offer the existing `task.*` disable item for non-Microsoft tasks. Phase 4 (R10), only if 06's open question about unregistering settles: `task.orphan.<hash>`, unregister with the XML in the journal, only for tasks outside `\Microsoft\` whose logon type is not 1 or 6. On Windows 7 the ScheduledTasks module does not exist; read and export through the `Schedule.Service` COM object [INFERENCE: the module ships with Windows 8 and Server 2012]. |

### 5.9 Services

| Field | Detail |
|---|---|
| Location | `HKLM\SYSTEM\CurrentControlSet\Services`. |
| Detection rule | `ImagePath` or `Parameters\ServiceDll` resolves to a missing file (06, 7.14). |
| False-positive traps | Kernel-relative and `\SystemRoot\` paths. Per-user service templates (types 0x50 and 0x60) and their instances [MEASURED: 24 templates]. Filter drivers named in class `UpperFilters` and `LowerFilters` (06). Windows' own protected services, ELAM drivers and minifilters, including filters in the anti-virus altitude range (see "Security suites" below). |
| Risk | High. `HKLM\SYSTEM` is a Fettle deny root, and a service cannot be put back without its full configuration. Those two facts, not the API's semantics, are why this stays report-only. `DeleteService` only marks a service for deletion. Windows removes the entry when every handle is closed and the service has stopped, or else at restart, and it deletes the whole service key [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/api/winsvc/nf-winsvc-deleteservice]. |
| In use after uninstall | The same remarks show that "in use" does not prove "still installed": when an uninstaller cannot stop its service, the entry stays until restart, and the service binary keeps running from the removed program's folder. That is the common case behind tier A's in-use path (7.4a). The report says "marked for deletion; restart to finish". |
| Value | No space. A dead service whose path a standard user could create is a security issue. Auditing that belongs to a security tool, not to Fettle. Fettle must still never create that situation itself (guard 15). |
| Reversible | Not in practice. Re-creating a service needs its full configuration: account, security descriptor, failure actions and triggers. |
| Fettle coverage | GAP. Report only. This matches 06 R2. |

**Security suites.** A suite's uninstaller has more to undo than most programs: protected services, boot drivers, file system filters, network filters and its Security Center entry. When it fails part way, these stay. The vendors ship removal tools for that case (03, 4.8). Fettle reports what is left and names the tool. It never stops, changes, deletes or unloads any of it, and it never downloads or runs a removal tool. Judging a suite is not Fettle's job; this is leftover reporting only.

| Leftover | Where | What a failed uninstall leaves | Read-only detection | Traps | Fettle |
|---|---|---|---|---|---|
| Protected anti-malware service | `Services\<name>`, value `LaunchProtected` = 3 (antimalware light) | A service that stays protected. Other processes, "even admins", cannot stop it. Before uninstall the service must unprotect itself through `ChangeServiceConfig2`, and only the service itself can make that call [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/services/protecting-anti-malware-services-]. A failed uninstall can therefore leave a service that nothing but the vendor's tool or Safe Mode can remove [INFERENCE] | `LaunchProtected`, `ImagePath` missing, signer of the image if present | Windows' own protected services. On the test PC: 3 for `WinDefend`, `WdNisSvc`, `MDCoreSvc`; 2 for `AppIDSvc`, `AppXSvc`, `ClipSVC`, `DoSvc`, `SecurityHealthService`, `Sense`, `WaaSMedicSvc`, `wscsvc`; 1 for `sppsvc` [MEASURED: test PC, build 26300, `reg query`]. A protected value alone means nothing | Report "protected service of <vendor> left behind; use <vendor tool>". Never try to stop, reconfigure or delete it |
| Early-launch (ELAM) driver | `Services\<name>` with `Group` = `Early-Launch`, boot start | A boot driver of the removed product. A protected anti-malware service needs one [VERIFIED: same page] | Group, `ImagePath`, signer | Windows ships `WdBoot` and, on this build, `wespelam` (`wesp_elam.sys`) [MEASURED: 2 ELAM drivers, both Microsoft] | Report only. Fettle never touches boot-start drivers |
| File system minifilter | `Services\<name>\Instances\<instance>\Altitude` | A filter that is still registered while its image is gone, or one that still loads and slows file access (08, section 2 row 6, R17) | Altitude, `ImagePath`, signer; the filter's file name in Microsoft's allocation list, which names the company | Altitude ranges do not identify a vendor. The FSFilter Anti-Virus group is 320000 to 329999 [VERIFIED: https://learn.microsoft.com/en-us/windows-hardware/drivers/ifs/load-order-groups-and-altitudes-for-minifilter-drivers], but suites also register filters far outside it: Kaspersky from 87200 to 389510, Malwarebytes up to 400920, ESET up to 400800.3 [VERIFIED: https://learn.microsoft.com/en-us/windows-hardware/drivers/ifs/allocated-altitudes]. And Microsoft's own `wesp` filter ("Windows Endpoint Security Platform Driver", signed by Microsoft Windows, not loaded) sits at 329500, inside the Anti-Virus range [MEASURED]. Match by the allocation list and the signer, never by range alone | Report only, as 08 R17 proposes |
| Network filters in WFP | Base Filtering Engine persistent store, `HKLM\SYSTEM\CurrentControlSet\Services\BFE\Parameters\Policy\Persistent` (`Provider`, `SubLayer`, `Filter`, `Callout` and others) | Persistent providers, sublayers and filters. BFE adds persistent filters each time it starts. "By default filters that reference callouts that have been added but have not yet registered with the filter engine are treated as 'Block' filters", and a persistent callout must register every time its driver starts [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/fwp/basic-operation]. So a filter left behind whose callout driver is gone can block traffic [INFERENCE] | `netsh wfp show state` writes an XML file of providers, sublayers, callouts (with "persistent" and "registered" flags) and filters; run it in the run folder. Count persistent objects per provider | Windows' firewall owns persistent objects too. On the test PC: 13 providers, 1 persistent (the firewall service's); 22 sublayers, 1 persistent; 89 callouts, 0 persistent, 85 registered and 4 not registered; 48 persistent filter values [MEASURED: `netsh wfp show state`, `reg query`]. Unregistered Windows callouts are normal | Report only: "network filters of <provider> remain". Never delete WFP objects; they are security configuration (5.11). The existing `net.winsock` resets the Winsock catalog; it does not touch WFP [INFERENCE] |
| Network adapter filter drivers | Bindings of each adapter (`Get-NetAdapterBinding`) | A lightweight filter of a suite's firewall or web shield still bound to adapters | Bindings whose component is not `ms_*`, with the driver's signer | VPN clients and virtualization tools bind filters too | Report only [ASSUMPTION: not measured here; no third-party binding on the test PC was checked] |
| Security Center entry | WMI `root/SecurityCenter2`, `AntiVirusProduct` and `FirewallProduct` | The product is still listed after removal. Users report that Defender then stays off [COMMUNITY: https://learn.microsoft.com/en-us/answers/questions/5703983/uninstalled-antivirus-still-shows-in-windows-secur]. Defender is meant to come back by itself when another product "expires, is uninstalled, or otherwise stops providing real-time protection" [VERIFIED: https://learn.microsoft.com/en-us/defender-endpoint/microsoft-defender-antivirus-compatibility] | `pathToSignedProductExe` or `pathToSignedReportingExe` is an absolute path to a missing file | Defender's value is `windowsdefender://`, not a file [MEASURED] | Report only, in `-Doctor` (03, 4.8). Never delete the instance; never change Defender's state |

The test PC has no third-party security software. Its baseline: 2 ELAM drivers, 24 registered minifilters (14 loaded, 2 in the Anti-Virus group: `WdFilter` at 328010 and `wesp` at 329500), the WFP counts above, and one Security Center entry, Defender [MEASURED: test PC, build 26300, `fltmc filters`, `reg query`, `netsh wfp show state`, `Get-CimInstance -Namespace root/SecurityCenter2`]. The VM baselines in R9 should add a machine with each common suite, before and after its uninstall.

### 5.10 Shortcuts and Start menu groups

| Field | Detail |
|---|---|
| Location | Today: the user's Desktop (top level), the user's and all users' Start menu (recursive), and the Public Desktop when elevated. Proposed additions: `%APPDATA%\Microsoft\Windows\SendTo`, `%APPDATA%\Microsoft\Internet Explorer\Quick Launch` (not `User Pinned`), `.url` files whose URL is `file:`, and empty program groups. |
| Detection rule | The existing `Get-FettleMissingShortcutTarget` rule: absolute fixed-drive targets only, `%WINDIR%\Installer` icons skipped, the two Program Files trees swapped. It should switch to 06's resolver, because `File.Exists` reports access-denied paths as missing. An empty program group is a Start menu subfolder with no shortcuts and no subfolders that is not a Windows folder and whose name matches no installed program or publisher, in the Uninstall entries **or** among AppX package names and publishers. |
| False-positive traps | Windows' own folders hold no shortcuts on a clean system but must stay. Measured empty here: `Accessories`, `Administrative Tools`, `Maintenance`, `Startup` (user) and `Accessibility`, `Maintenance`, `Startup` (all users) [MEASURED: 7 folders, p7]. `System Tools` and `Windows PowerShell` hold shortcuts on this PC but stay on the list [INFERENCE: they can be empty on other builds and editions]. Never remove a known folder (Startup, Administrative Tools), or a folder whose `desktop.ini` localizes its name through a system DLL. An empty vendor group can belong to an installed MSIX app with no Uninstall entry [MEASURED: the user Start menu folder `Anthropic`]. Installer-advertised shortcuts have no TargetPath [MEASURED: 3], and the handler already leaves them alone. Folders synced by OneDrive are already skipped. Removing a taskbar pin's `.lnk` may not remove the pin [ASSUMPTION], so pins stay report-only. `.appref-ms` (ClickOnce) and `.url` web links cannot be judged. |
| Risk | Low. |
| Value | No space. Tidier menus. |
| Reversible | Yes. Shortcuts are already moved to `<RunDir>\shortcuts` and journaled. Empty folders get a journal record that `-Restore` uses to recreate them. |
| Fettle coverage | `exp.shortcuts.broken` (low, off). Extend it as described. A shortcut whose target exists is a live reference, so the folder it points into is never a candidate (6.3); the first version's rule "run after leftover moves, because quarantining breaks shortcuts" was inconsistent and is dropped. In tier A only, shortcuts named in the pre-uninstall record are quarantined together with the folder they point into, in the same entry group, and are restored with it (7.5). |

### 5.11 Firewall rules

| Field | Detail |
|---|---|
| Location | `HKLM\SYSTEM\CurrentControlSet\Services\SharedAccess\Parameters\FirewallPolicy\FirewallRules` and `...\RestrictedServices\AppIso\FirewallRules`. Group Policy and MDM rules live elsewhere and come back. |
| Detection rule | A rule's `App=` resolves to a missing file, or its `PFN=` names a family that is not installed for any user and is not an AppContainer moniker. |
| False-positive traps | Windows' default rules for removed features are disabled and in `@FirewallAPI.dll` groups [MEASURED: 10]. AppContainer names look like PFNs [MEASURED: 7 of 9]. Service-scoped rules. Block rules created by the firewall prompt: Microsoft says they must be deleted before the prompt appears again [VERIFIED: https://learn.microsoft.com/en-us/windows/security/operating-system-security/network-security/windows-firewall/rules], so removing one changes what happens if the program returns. |
| Risk | Firewall rules are security configuration. Changing them is not Fettle's job. |
| Value | No space. |
| Reversible | Not proposed. |
| Fettle coverage | `net.firewall` (full reset, high) stays. Leftover rules are report-only. When Fettle's own uninstall leaves rules behind, the report names them and points to "Windows Defender Firewall with Advanced Security". This matches 06 R2 and the scope: Fettle is not a security tool. |
| Interaction with quarantine | An allow rule whose `App=` points into a folder Fettle quarantines has the same phantom-path problem as a service: if a standard user can recreate the path, a program they plant there gets the rule's network access. Guard 15 refuses such a move (6.4). |
| Windows 7 | Read the rules from the registry or the `HNetCfg.FwPolicy2` COM object. `Get-NetFirewallRule` (NetSecurity module) does not exist there [INFERENCE: the module ships with Windows 8 and Server 2012]. |

### 5.12 Driver packages

| Field | Detail |
|---|---|
| Location | Driver store (`%WINDIR%\System32\DriverStore\FileRepository`) and `oem*.inf`. |
| Detection rule | Unchanged: `sto.drivers.old` groups third-party packages by original INF, provider and class, keeps the newest, and runs `pnputil /delete-driver` without `/force`. Windows refuses packages in use [VERIFIED: https://learn.microsoft.com/windows-hardware/drivers/devtest/pnputil-command-syntax]. |
| False-positive traps | A package bound to no present device is not an orphan. Printer drivers serve print queues, not devices (the `prnms009.inf` printer driver here). Drivers are staged for docks, USB devices and hot-added virtual hardware. Boot storage drivers (viostor and vioscsi on this VM) must never be removed. More traps for suites and peripherals are in the next table. |
| Risk | High. |
| Value | MB to GB on PCs with many GPU driver updates. 0 here [MEASURED: no duplicates]. |
| Reversible | No (02). |
| Fettle coverage | `sto.drivers.old`, `sto.cleanmgr.drivers`, `sto.ghostdevices`. Add no item. Report "third-party packages with no present device" as information only. |

**Packages from security suites, peripherals and printers.**

| Kind | What it is | Leftover behaviour | Fettle |
|---|---|---|---|
| Security-suite drivers (ELAM, minifilter, WFP callout, network filter) | Boot or system start drivers (5.9). Some suites install them as services from their own folders rather than as driver-store packages [ASSUMPTION: not measured here] | A failed uninstall can leave the service entry, the driver file or both. `pnputil /delete-driver` without `/force` refuses packages in use [VERIFIED: https://learn.microsoft.com/windows-hardware/drivers/devtest/pnputil-command-syntax] | Report only. Point to the vendor's removal tool. Proposed guard for `sto.drivers.old`: skip packages whose INF installs a boot-start (0) or system-start (1) service, an ELAM driver or a file system filter, even when a newer version exists [INFERENCE: older versions are normally unused, but a wrong judgment here can stop Windows from starting; this extends the existing rule for boot storage drivers] |
| Extension INFs and software components (peripheral and audio utilities) | An extension INF can name software components. Windows creates a software-enumerated child device for each one, and the component INF (class `SoftwareComponent`) installs an MSI or EXE, a Win32 service, or files. The user can uninstall a component apart from its parent device [VERIFIED: https://learn.microsoft.com/en-us/windows-hardware/drivers/install/using-a-component-inf-file] | Removing only the app leaves the package in the driver store, so Windows Update or the next driver install can bring it back [COMMUNITY: https://learn.microsoft.com/en-us/answers/questions/4225027/nahimic-companion-keeps-reinstalling]. A component package looks "bound" while its parent device is present and "no present device" when it is not | Report only. A tier A leftover of such an app is expected to return; the report says so instead of offering it again and again. REFERENCE.md section 6 already refuses blocking these apps |
| Printer drivers, port monitors and print processors | Printer driver packages in the driver store; monitors under `HKLM\SYSTEM\CurrentControlSet\Control\Print\Monitors`; processors under `...\Print\Environments\<env>\Print Processors`, loaded by the spooler | `DeletePrinterDriverPackage` returns "in use" while a package is used, and refuses packages that shipped with Windows [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/printdocs/deleteprinterdriverpackage]. Vendor monitors and processors can stay after the printer software is gone [ASSUMPTION] | Report only, with a pointer to Print Management or `Remove-PrinterDriver -RemoveFromDriverStore`. Fettle never edits the Print keys |

On the test PC: 0 `SoftwareComponent` devices; 7 printer drivers, all Microsoft's; 6 monitors (`Appmon`, `Local Port`, `Standard TCP/IP Port`, `USB Monitor`, `Virtual Port Monitor`, `WSD Port`) and one processor (`winprint`) [MEASURED: test PC, build 26300, `Get-PnpDevice -Class SoftwareComponent`, `Get-PrinterDriver`, registry reads].

### 5.13 .NET and Visual C++ runtimes: never

| Field | Detail |
|---|---|
| Location | Visual C++ Redistributable Uninstall entries; `%PROGRAMFILES%\dotnet`; the .NET Framework in `%WINDIR%\Microsoft.NET`. |
| Why never | **Visual C++:** Visual Studio 2017 to 2026 (v14) share one redistributable, which also upgrades the 2015 redistributable in place. An app needs one at least as new as the tools that built it. Redistributables for 2013 and earlier stay installed side by side [VERIFIED: https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist]. On x64 Windows the x86 and x64 redistributables are both needed, for 32-bit and 64-bit programs (verifier, same page). Several "Visual C++ 20xx" entries are therefore not duplicates. Each serves programs built with that version, and nothing records which programs those are. **.NET Framework:** on Windows 8 and later it is an operating system component that cannot be uninstalled on its own, and Microsoft advises against uninstalling versions because apps may depend on them [VERIFIED: https://learn.microsoft.com/en-us/dotnet/framework/install/troubleshoot-blocked-installations-and-uninstallations]. **.NET (5 and later):** older patch versions can usually be removed, but only through Installed Apps, the Visual Studio Installer, the .NET Uninstall Tool or the .NET Install Manager (DNIM). Deleting the `dotnet` folder removes global tools, breaks Visual Studio 2019 version 16.3 and later (Repair recovers it), and orphans the SDK entries in Installed Apps [VERIFIED: https://learn.microsoft.com/en-us/dotnet/core/install/remove-runtime-sdk-versions]. **VCLibs and Windows App Runtime AppX frameworks:** Windows destages a framework once no strong reference remains, but not always at once [VERIFIED, Microsoft blog: https://devblogs.microsoft.com/insidemsix/msix-package-lifetime/]; 11 such versions stayed staged on the test PC (section 3). |
| Risk | High. Programs fail to start with missing-DLL errors. |
| Value | Small for VC++ (tens of MB). Can be hundreds of MB for old .NET SDKs. |
| Fettle coverage | Never. Put these names on the guard list (6.4), so the leftover scan never offers their folders. Report older .NET SDK and runtime patch versions, with a pointer to Installed Apps. |

### 5.14 Installers in Downloads

| Field | Detail |
|---|---|
| Location | The user's Downloads folder. |
| Detection rule | `.exe`, `.msi`, `.msix`, `.msixbundle`, `.appx` and `.zip` files, with signer, size and date, and whether an installed program has the same publisher and name. |
| False-positive traps | Everything in Downloads is user data. An installer may be the only copy of an old version someone keeps on purpose. Some MSI products name a Downloads file as their install source, which repair may ask for. |
| Risk | User data. |
| Value | 10 MB on the test PC. |
| Fettle coverage | GAP. Report only: name, size, date and signer, sorted by size. Never move or delete. |

### 5.15 Package Cache and other installer caches

Report only. 02 refuses both Package Cache folders because some bundles look only there for repair and uninstall [VERIFIED: https://devblogs.microsoft.com/setup/packaging-caching-in-burn/]. The per-user Package Cache was 29 MB on the test PC [MEASURED: p2]. When the Uninstall entry that owns a Package Cache subfolder is gone, the report says so and suggests reinstalling and then uninstalling the product.

### 5.16 Vendor registry keys

06 found that a machine-wide search for leftover vendor keys produced only false positives on the test PC: 22 of 22.

This feature finds such keys from the removed program outward instead. The pre-uninstall record (6.6) captures:

- `HKLM\SOFTWARE\<Publisher>\<Product>`, its WOW6432Node twin, and `HKCU\Software\<Publisher>\<Product>`, when they exist before the uninstall;
- for MSI products, the rows of the cached package's `Registry` table, resolved to real keys. Component key paths are not enough: `MsiGetComponentPathEx` returns one key path per component, and a registry key only when that component's key path is a registry key [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/api/msi/nf-msi-msigetcomponentpathexw]. The six packages read in r3 had 1 to 6 `Registry` rows each [MEASURED: 4.2];
- for packaged desktop apps, the manifest's `ExcludedKeys`, or the name-matched `HKCU\Software\<Publisher>\<App>` when the manifest disables registry write virtualization (5.3).

Keys still present after the uninstall are offered through 06's machinery: tier 2, export first, journal, shape allowlist. The parent `<Publisher>` key is offered only when it is empty.

The record exists for the `bloat.win32.*` items, the `appx` action and "Uninstall with Fettle" (8.3). For programs removed before Fettle ran there is no record, and a matching name is weak evidence for keys:

- Three of the five exact-name false hits in the named-program test were `<Publisher>\<Product>` keys of browsers that were never installed. Windows, OneDrive, Defender and an installed app's browser bridge had written `NativeMessagingHosts` keys there [MEASURED: u5, 8.4].
- Such keys are therefore report only, even with a dated removal record (8.2), until the named search passes its aged-VM gate.
- After the gate, only `<Publisher>\<Product>` keys that pass 8.4's content rule are offered: no value that points to an existing file, and no shared-registration subkey such as `NativeMessagingHosts` or `Extensions`. They go through 06's tier 2.

## 6. Detection: references, not names

### 6.1 Why name and content scoring fails here

p8 rebuilt BCU's published confidence rules and ran them on the top-level folders [MEASURED: test PC, build 26300, p8]:

| Folder | Score | Level | Reality |
|---|---|---|---|
| `%PROGRAMFILES%\ModifiableWindowsApps` | +6 (empty +4, no subfolders +2, level 0) | VeryGood | Windows folder, owned by TrustedInstaller; the projection root for modifiable Store games (5.5) |
| `%PROGRAMFILES%\MSBuild` | 0 | Questionable | Windows folder with WinSxS hard links |
| `%PROGRAMFILES(X86)%\Microsoft.NET\RedistList` | 0 | Questionable | Windows folder |
| `%PROGRAMFILES%\nodejs` | -6 (executables -4, many files -2) | Bad | Installed; name differs from "Node.js" |
| `%PROGRAMFILES%\WSL` | -6 | Bad | Installed; name differs from "Windows Subsystem for Linux" |
| `%PROGRAMFILES%\Virtio-Win` and subfolders | -4 | Bad | Installed |

The installed programs came out "Bad" only because they contain executables. That is BCU's design, not a failed match: its Program Files orphan finder (`ProgramFilesOrphans.cs`) does no product-name matching. It skips folders that contain an Uninstall entry's InstallLocation or uninstaller folder, and subtracts points when the folder name contains the name or publisher of any installed program (a plain substring test). Fuzzy name matching (Sift4) lives elsewhere, in the scorer for junk of one known program (`ConfidenceGenerators.cs`) [VERIFIED: BCU source, 6.2]. The most confident result was a Windows folder.

BCU itself avoids part of this with a list of directory names it never touches and by skipping folders with the System attribute (6.2). Its `IsSystemDirectory` test checks only the System attribute, %WINDIR%, Downloads and the never-touch names [VERIFIED: BCU `UninstallToolsGlobalConfig.cs`]. `ModifiableWindowsApps` has neither the System attribute nor a listed name [MEASURED: p8 attributes; verifier], so BCU would flag it too.

The lesson for Fettle: names and contents decide nothing; references decide.

### 6.2 How BCU and Revo decide

**BCU** (Bulk Crap Uninstaller, Apache-2.0) [VERIFIED: https://github.com/Klocman/Bulk-Crap-Uninstaller, files `source/UninstallTools/Junk/Confidence/ConfidenceRecords.cs`, `ConfidenceLevel.cs`, `ConfidenceGenerators.cs`, `source/UninstallTools/Junk/ProgramFilesOrphans.cs`, `source/UninstallTools/Junk/Finders/Drive/CommonDriveJunkScanner.cs`]:

- **Weights.**
  - Positive: company name matches +4; all subfolders matched +4; explicit connection +4; empty folder +4; product name perfect match +2; no subfolders +2; is the uninstaller's registry key +20.
  - Negative: directory still used -7; executables present -4; program name still used -4; publisher still used -4; questionable directory name -3; company name did not match -2; dodgy product-name match -2; item name equals company name -2; more than 100 files -2; used by a similarly named app -2; directly inside a known folder -1; store app -10.
  - Depth, which the first version summarized wrongly: the per-program scorer (`GenerateConfidence`) adds `2 - 2 × level`, so +2 at level 0 and 0 at level 1; the Program Files orphan finder adds `-2 × level` [VERIFIED: `ConfidenceGenerators.cs`, `ProgramFilesOrphans.cs`].
- **Levels.** Below 0 Bad, below 2 Questionable, below 5 Good, otherwise VeryGood [VERIFIED: `ConfidenceCollection.cs`].
- **Name matching.** Only in the per-program scorer. Uses the Sift4 distance. Strings of 4 characters or fewer are not matched, and the cut-off is one third of the length.
- **Never-touch names.** `Microsoft`, `Microsoft Games`, `Temp`, `Programs`, `Common`, `Common Files`, `Clients`, `Downloads`, `Desktop`, `Internet Explorer`, `Windows`, `Windows NT`, `Windows Photo Viewer`, `Windows Mail`, `Windows Defender`, `Windows Media Player`, `Uninstall Information`, `Reference Assemblies`, `InstallShield Installation Information`, `Installer`, `winsxs`, `WindowsApps`, `DirectX`, `DirectXRedist`.
- **Questionable names.** `install`, `settings`, `config`, `configuration`, `users`, `data`.
- **Program Files orphans.** Folders with the System attribute, %WINDIR%, Downloads and the never-touch names are skipped (`IsSystemDirectory`), as are folders inside any InstallLocation or uninstaller folder. Leftovers of known programs are searched in both Programs menus, %APPDATA%, %PROGRAMDATA%, %LOCALAPPDATA%, LocalLow and VirtualStore.
- **Sources beyond the Uninstall key.** BCU reads Steam, Scoop, Chocolatey and Oculus installs, Store apps, Windows features and updates as separate sources, each with its own switch (`ScanSteam`, `ScanScoop`, `ScanChocolatey`, `ScanOculus`, `ScanStoreApps`, `ScanWinFeatures`, `ScanWinUpdates`) [VERIFIED: `UninstallToolsGlobalConfig.cs`]. Fettle's reference index needs the same breadth (6.3).

**Revo Uninstaller** (proprietary) [VERIFIED: https://www.revouninstaller.com/online-manual/uninstaller/]:

- It offers three scan modes: Safe, Moderate (recommended) and Advanced.
- It shows leftovers after the vendor's uninstaller has run, and only items shown in bold are selected for deletion.
- It backs up the registry items it removes, moves files to the Recycle Bin, and creates a restore point first.

Fettle borrows the ideas, not the code:

- explicit connections outrank names;
- the "still used" checks for publisher and product name, extended to AppX packages;
- a never-touch name list;
- package managers and game stores as reference sources;
- scanning right after an uninstall, when the evidence is fresh.

If Fettle ships a name list derived from BCU's, Apache-2.0 requires attribution in a NOTICE. The simpler path is Fettle's own list, built from clean-install baselines.

### 6.3 The reference index

`Get-FettleReferenceIndex` builds one set of referenced paths per `-Analyze`, read-only, with a time budget. A source that fails or times out turns every result it could affect into "unknown".

| Source | How to read it | Test PC | Notes |
|---|---|---|---|
| Uninstall entries | `Get-FettleUninstallEntries` (exists): HKLM, WOW6432Node, HKCU of the running user | 49 keys | InstallLocation, InstallSource, UninstallString and ModifyPath are values that Windows Installer writes [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/msi/uninstall-registry-key]. QuietUninstallString and DisplayIcon are not on that page; other installers write them [community: https://nsis.sourceforge.io/Add_uninstall_information_to_Add/Remove_Programs]. |
| MSI component key paths | `Installer\UserData\<SID>\Components` read directly, or `MsiEnumComponentsEx` plus `MsiGetComponentPathEx` | 6,973 components in 2.0 s | One key path per component: a file, a folder or a registry key, not every file [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/api/msi/nf-msi-msigetcomponentpathexw]. Enough to tie a folder to its product. The API needs Windows Installer 5.0, which Windows 7 has [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/api/msi/nf-msi-msienumcomponentsexw; the same requirement is on the `MsiGetComponentPathEx`, `MsiEnumProductsEx` and `MsiEnumPatchesEx` pages]. The registry layout is internal [INFERENCE], so the API is the reference and the registry is the fast path, checked against each other in `-SelfTest`. |
| MSI source lists | `SourceList` and `InstallSource` | | A folder that is an install source may be needed for repair. |
| Services and drivers | `ImagePath`, `Parameters\ServiceDll` | 279 and 419 | |
| Scheduled tasks | Exec paths; COM servers | 96 and 158 | On Windows 7, read through the `Schedule.Service` COM object [INFERENCE: the ScheduledTasks module ships with Windows 8]. |
| Startup | Run, RunOnce and the Startup folders (the existing startup provider) | 2 values | |
| App Paths | HKLM, WOW6432Node, HKCU | 58 | |
| Shortcuts | Start menus, Desktops, SendTo, Quick Launch, pins | 65 | |
| COM, shell extensions, associations | 06's resolver | | |
| Firewall programs | Both stores | 286 | On Windows 7 through the registry or `HNetCfg.FwPolicy2` [INFERENCE: the NetSecurity module ships with Windows 8]. |
| Packaged apps | InstallLocation of every package of every user; family names; **package names and publisher display names** for the "still used" checks | 144 | Skipped on Windows 7, which has no packaged apps [INFERENCE: AppX arrived with Windows 8]. |
| Package managers and game stores | winget portable roots and their links; Scoop `apps`; Chocolatey `lib`; Steam library folders; Oculus library | none present | Default roots: winget [VERIFIED: https://github.com/microsoft/winget-cli/blob/master/doc/Settings.md, `portablePackageUserRoot` and `portablePackageMachineRoot`]; `%USERPROFILE%\scoop\apps`, `%PROGRAMDATA%\chocolatey\lib`, `<Steam>\steamapps\common` and the libraries listed in `steamapps\libraryfolders.vdf` [ASSUMPTION: the tools' documented defaults; verify on a VM with each installed]. A folder under a live package-manager root is referenced. |
| Per-user program roots | Squirrel folders (`Update.exe` with `app-<version>`), the ClickOnce store, any data-root folder holding PE files | 2 data-root folders with PE files | These turn a data-root folder into a program root (5.1). The ClickOnce store is never a candidate. |
| Signers and company names | Authenticode signer and `VersionInfo.CompanyName` of the executables in a candidate, matched against installed publishers (Uninstall entries and AppX) after removing punctuation and legal suffixes | 300 files: 5.6 s signatures, 7.0 s company names | A "still used" guard only (guard 16), never evidence of removal: 2 of 6 installed programs' signers did not match their own Publisher [MEASURED: 4.5]. 85 percent of the Git folder's PE files were unsigned. Catalog-signed files resolve through the catalog at about 12 ms each [MEASURED: r2]. Budget: at most 50 executables per candidate. |
| PATH | Machine and user | | A folder on PATH is in use. |
| Running processes | Image paths of all processes (elevated); loaded modules where readable | | A hint only: image paths go stale after a rename and module lists miss resource loads [MEASURED: x4]. The binding test is the write-open probe at move time (7.3). |
| Whole-registry string search | Optional last pass, within a budget | not measured | Any value that contains the folder's path marks it referenced. A timeout means unknown. |

Matching rules:

- Expand environment variables. Resolve 8.3 short names. Strip `\\?\` and `\??\`. Compare without case.
- A reference marks the folder that contains it and every parent up to the root.
- A prefix matches only at a path separator, so `App` does not match `App2`.
- Check both Program Files trees, because 32-bit programs see `%PROGRAMFILES(X86)%` under the name `%ProgramFiles%`. The shortcut handler already swaps them.
- Record for each reference whether it is **machine-level** (service, driver, task running as SYSTEM or an administrator, HKLM Run or App Path, HKLM COM server, firewall rule) and whether it is live or dead. Guard 15 needs both.

### 6.4 Guards

Each guard removes a folder from consideration and counts it in the report.

| # | Guard | Why | Evidence |
|---|---|---|---|
| 1 | The folder is owned by TrustedInstaller | Windows component | [MEASURED: p9, every Windows folder at the top of both Program Files trees except three; verifier]. Third-party folders are owned by SYSTEM or Administrators, as are some Windows folders, so ownership by those two proves nothing either way. |
| 2 | Any file in the tree has a hard link in `%WINDIR%\WinSxS` | Component store file | [MEASURED: p9, MSBuild, WindowsPowerShell, Common Files, `%PROGRAMDATA%\Microsoft`] |
| 3 | Any file has a hard link outside the candidate (other than 2) | Shared file. Removing one name frees nothing. | [INFERENCE]. Links inside the candidate are fine [MEASURED: Git, Edge]. |
| 4 | The name is on the clean-install baseline for this Windows version | Windows creates it, sometimes empty | [MEASURED: `Uninstall Information`, `SoftwareDistribution`, `ssh`, `Whesvc`, `USOShared`, `Packages` are owned by SYSTEM or Administrators and pass guards 1 and 2] |
| 5 | Protected names: BCU-style never-touch names, runtimes (`dotnet`, `Microsoft.NET`, `Reference Assemblies`, `MSBuild`, `Microsoft Visual C++*`, `DirectX`), `Package Cache`, `Packages`, `WindowsApps`, `ModifiableWindowsApps`, `Installer`, `VirtualStore`, `Temp`, the ClickOnce store `Apps\2.0`, package-manager roots (`WinGet`, `scoop`, `chocolatey`, `steamapps`), and hardware vendors (Intel, AMD, NVIDIA, Realtek and similar) | Shared, system-critical, or managed by another tool | [VERIFIED: BCU list; 5.5 for `ModifiableWindowsApps`] plus [ASSUMPTION: the vendor list needs VM baselines] |
| 6 | Shared parents: `Common Files` never; a vendor folder only when every child is itself a candidate and no file directly in it is referenced | Several products share vendor folders | [INFERENCE] |
| 7 | Portable-app rule: executables (PE files or scripts) and no installer marker | A portable app has no Uninstall entry by design | [MEASURED: a portable script tool's data folders in %PROGRAMDATA% and %LOCALAPPDATA%] |
| 8 | Newest write time in the tree within 90 days | Something still writes there | [INFERENCE]. Creation times are not install times on the test PC, most likely because of a VM clock correction [MEASURED: 4.5]. |
| 9 | In use: any file in the tree fails the write-open probe with a sharing violation (a running image, a loaded DLL including resource loads, or a file open without write sharing), or the image sweep shows a process inside | Tiers B to D: in use, so not a leftover. Tier A: see 7.4a. | [MEASURED: x1, x4; verifier x1b, x1c. Windows does not stop the move, module lists miss resource loads, image paths go stale] |
| 10 | The candidate is a reparse point or a cloud placeholder, or sits under a sync root | Moving it may follow, hydrate or sync a deletion | [INFERENCE]. The shortcut handler already skips OneDrive folders. |
| 11 | Other users' references are not visible (more than one non-special profile) | Their HKCU may register the folder | [INFERENCE]. Lower to Possible for machine data roots. Program roots stay Likely, with a note. |
| 12 | Fettle's own folders, the run folder, the quarantine | Self-protection | |
| 13 | Existing deny zones and protected roots | SafeFs rules | REFERENCE.md section 3 |
| 14 | Servicing busy: Windows Installer's `_MSIExecute` mutex held, file renames pending at restart, or TrustedInstaller servicing | Installs and uninstalls in progress | 02, 06 R3 |
| 15 | **Phantom path.** A machine-level reference, live or dead, points into the candidate (6.3), and the nearest existing parent that would remain after the move lets non-administrators create folders | After the move a standard user could recreate the path and plant a program that a service, SYSTEM task, HKLM Run value, App Path or COM server then runs elevated, or that a firewall allow rule lets through | [MEASURED: verifier, `Get-Acl %PROGRAMDATA%`: Users may create folders (container inherit) and CREATOR OWNER gets full control]. [INFERENCE: Program Files parents are admin-only, so program roots there pass]. Tier B uses dead references as evidence, so this guard matters most there. |
| 16 | A signer or company name of an executable inside matches an installed program's or package's publisher | Still used | [MEASURED: r2]. Lowers to Possible; never raises confidence. |
| 17 | The folder name equals or contains an installed AppX package's name or publisher display name | Still used | [MEASURED: `%APPDATA%\Claude` and the `Anthropic` Start menu group belong to an installed MSIX app with no Uninstall entry] |
| 18 | **Managed PC.** Domain joined, MDM registered (`IsDeviceRegisteredWithManagement`), Intune enrolled, or an Intune Management Extension or Configuration Manager client present; or the management state is unknown (03, 4.12) | Apps arrive, leave and return by policy, so a missing owner may be back at the next deployment. The organization may expect the program's data and logs. Agents keep content that they track apart from the file system | [VERIFIED: https://learn.microsoft.com/en-us/intune/configmgr/core/clients/manage/configure-client-cache; https://learn.microsoft.com/en-us/intune/device-management/tools/management-extension-windows]. [MEASURED: this PC is unmanaged, yet `HKLM\SOFTWARE\Microsoft\Enrollments` has about 34 subkeys, so that key alone is not a signal]. Lowers data roots to Possible. Program roots stay at most Likely, with a note. Tier A stays Certain, with the note "your organization may install it again" |
| 19 | **Security product or management agent.** The folder belongs to a security suite (the vendor list in 03, 4.8, or an executable inside signed by one), or it is an agent folder (`CCM`, `ccmcache`, `ccmsetup`, `IMECache`, `Microsoft Intune Management Extension`, `IntuneManagementExtension`, other vendors' agent folders) | A suite's folder can hold its quarantine and detection history (security state), and a filter driver left behind may still guard it until restart. The vendor's removal tool knows the layout. Agent folders belong to the organization | [VERIFIED for agents: https://learn.microsoft.com/en-us/intune/configmgr/core/clients/manage/configure-client-cache]. [INFERENCE for suites]. Suite folders: Possible at most (report only), with the vendor's tool named, until the VM tests (R9) show what each uninstall leaves. Agent folders: excluded, counted only |

### 6.5 Confidence levels

| Level | Program roots (`%PROGRAMFILES%`, `%PROGRAMFILES(X86)%`, `%LOCALAPPDATA%\Programs`) | Data roots (`%PROGRAMDATA%`, `%APPDATA%`, `%LOCALAPPDATA%`, LocalLow) | Shown as |
|---|---|---|---|
| Certain | Named in a pre-uninstall record (6.6) of a program Fettle removed, still on disk, no live reference except from the same record (for example its own leftover shortcut), guards 1 to 6, 10 to 15 and 19 pass. Guard 9 (in use) is handled by 7.4a. Guard 18 adds a note. A security suite that Fettle removed (`bloat.win32.trial.mcafee`, `.norton`, `bloat.win32.hp.wolf`) fails guard 19, so its folders are Possible: report only, with the vendor's tool named. | Same | Selectable item, not pre-selected |
| Likely | No live reference; guards 1 to 17 and 19 pass (guard 18 adds a note); and either an installer marker (`unins*.exe`, `uninstall.exe`, an InstallShield-style `Uninstall` subfolder) with no matching Uninstall entry, or a dead reference into the folder (a shortcut, Run value, App Path or service pointing at a missing file inside it) | Either an exact name match to a program that a removal record names (Fettle's journal of earlier uninstalls, MsiInstaller 1034 or 11724, an AppX Remove event; 8.2), or a dead reference into the folder (8.5); and no installed program or AppX package with that name or publisher (BCU's "still used" checks, extended); guards 1 to 19 pass | Selectable item, not pre-selected |
| Possible | No live reference, but guard 7, 8, 11, 16, 17 or 19 fails | No live reference and no removed-owner evidence; or only a named-search hit (8.4) before its gate passes; or guard 18 or 19 fails | Report only |
| Excluded | Any other guard; agent folders (guard 19) | Any other guard; agent folders (guard 19) | Counted only |

Applied to the test PC:

- Every folder in the program roots is either referenced or excluded by guards 1, 2, 4 or 5. `ModifiableWindowsApps` is excluded by guards 1 and 5. Result: 0 candidates.
- The 16 third-party data folders without an Uninstall reference are Possible at most, so they are report-only. `%APPDATA%\Claude` is Possible through guard 17 and is judged as a program root because it holds a PE file. The 8 Windows-created ones are excluded by guard 4.
- Guards 18 and 19 do not apply. The PC is not domain joined, not Entra joined and not MDM registered, has no management agent, and has no third-party security software [MEASURED: test PC, build 26300, see 03, 4.12].
- [INFERENCE: from 4.5 and p9; to be confirmed by the VM baselines in R9]

Fuzzy matching (Sift4 and similar) is not used. Fettle prefers missing a leftover to taking a wrong folder. Names of 4 characters or fewer never match, as in BCU. On the test PC, fuzzy matching gave 33 false hits for 25 programs that were never installed, and exact matching gave 5 [MEASURED: u5, 8.4].

### 6.6 The pre-uninstall record

The best evidence exists only before the uninstall. Today `Invoke-FettleWin32` runs vendor uninstallers for the 16 `bloat.win32.*` items, and the `appx` action removes packages. Neither keeps a record; the function's header says "Not journaled" [Fettle.ps1, `Invoke-FettleWin32`, lines 4547 to 4579]. An elevated run also skips per-user (HKCU) Uninstall entries entirely, because an elevated process must not run a command line that the user's programs could have written. So per-user programs would never get a record from an elevated run. They are uninstalled, and recorded, only in a non-elevated run; an elevated run lists them in the report.

"Uninstall with Fettle" (8.3) extends the record to any eligible Uninstall entry the user picks, not only the 16 catalog items. It also fixes two weaknesses of today's runner for this purpose: it composes the command instead of passing the registry's argument text, and it waits for the whole process tree, because Inno Setup and NSIS uninstallers return before their work is done.

Before each uninstall, Fettle should record:

- DisplayName, Publisher, InstallLocation, the folders of UninstallString and DisplayIcon, and the product code;
- for MSI products, the cached package's tables, read-only from `LocalPackage`: `File`, `Directory`, `CreateFolder`, `Registry`, `RemoveFile`, `ServiceInstall`, `Shortcut` and `Environment`. Component key paths alone name one item per component and resolve each `Directory` row to a real folder; the tables name everything else. Reading one package took 107 to 221 ms [MEASURED: r3]. Virtio-Win's package listed 206 files in 93 components, so key paths alone would have missed more than half of its files [MEASURED: 4.2];
- services, tasks, Run values, App Paths, shortcuts and firewall rules that point into those folders;
- for packages, the family name, and from `AppxManifest.xml`: the `unvirtualizedResources` capability, `desktop6:RegistryWriteVirtualization` and `desktop6:FileSystemWriteVirtualization`, every `ExcludedDirectory` and `ExcludedKey`, and `desktop6:MutablePackageDirectories` (5.3);
- the existence of `HKLM` and `HKCU` `Software\<Publisher>\<Product>`;
- `%APPDATA%`, `%LOCALAPPDATA%` and `%PROGRAMDATA%` folders named `<Publisher>\<Product>` or `<Product>`, flagged as name-based;
- the image paths and file IDs of processes running from the recorded folders, so that 7.4a can tell the removed program's own processes from others.

After the uninstall, Fettle checks each recorded item again:

- What still exists, has no live reference and passes the guards becomes **Certain**.
- Name-based data folders, and name-matched folders of a package whose manifest disables virtualization for all of AppData or HKCU, become **Likely**.
- Firewall rules and services are named in the report only. A service the uninstaller marked for deletion is reported as "removed at the next restart" (5.9).

The record goes into the run folder and the journal, so a later run can still use it. That is the "removed program" history that data roots need.

**Event logs as history for programs removed outside Fettle.** Partly answered here; 8.2 adds AppX deployment events, Reliability records and measured retention:

- Windows Installer writes event 1034 when a removal completes, with the status, product name, version and manufacturer, and 1033 for installs [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/msi/event-logging]. It also logs each Error-table message as its number plus 10,000, for example 11707 for a successful install [VERIFIED: same page]; 11724 for a successful removal follows from that rule [INFERENCE: Error-table message 1724 is the successful-removal message].
- On the test PC the 14 installs left 14 × 1033 and 14 × 11707, plus 1040 and 1042 transaction events [MEASURED: r1].
- The Application log is 20 MB and circular. It held 3.2 MB after three days on a quiet PC, so it may cover weeks, not months [INFERENCE: from the measured rate; busier PCs wrap faster]. 8.2 puts it at roughly 2 to 8 weeks.
- MsiInstaller events cover MSI products only. Inno Setup, NSIS and custom uninstallers log nothing standard [INFERENCE]. Packages are covered by the AppX deployment log, which names the removed package (8.2).
- Use: a 1034 event for a product whose name exactly matches a candidate data folder, with no installed program of that name, is removed-owner evidence for tier C. It is weaker than Fettle's own record, which can make leftovers Certain (tier A). Its absence proves nothing.

### 6.7 Timestamps

- Creation times say little. On the test PC, program folders had creation times about 8 hours older than the OS install date, most likely because the VM's clock was corrected during setup [MEASURED: 4.5]. Clocks can be wrong on real PCs too [INFERENCE].
- The newest write time in the tree is used only as an age gate (guard 8), never as positive evidence.
- Last-access times are not used. [INFERENCE: last-access updates are often disabled or coarse, so absent updates prove nothing.]

## 7. Quarantine and purge later

### 7.1 Why a Fettle quarantine, not the Recycle Bin

Revo sends files to the Recycle Bin [VERIFIED: https://www.revouninstaller.com/online-manual/uninstaller/]. Fettle should not, for these reasons:

- The Recycle Bin belongs to the user who deletes. In an elevated run that is the administrator, not the program's user.
- It may drop items that exceed its size quota.
- The user can empty it without seeing what is inside.
- It works by path, not by handle, so it cannot use SafeFs' race checks.

[INFERENCE for all four points]

A Fettle quarantine is handle-based, has an admin-only ACL, carries a manifest, and is tied to the journal and `-Restore`.

### 7.2 Store layout and permissions

| Rule | Why |
|---|---|
| Machine store: `%PROGRAMDATA%\Fettle\Quarantine`. Per-user store: `%LOCALAPPDATA%\Fettle\Quarantine`. Both sit next to 05's `Pending` folders and share their code. | Same volume as the roots they serve. Renames cannot cross volumes (05, 5.5). |
| Candidates on another volume: report "on another drive" in phase 1 | A store at another volume's root needs its own ownership checks (Open questions) |
| The machine store is created protected in one step (`SafeFs.CreateProtected`): owner Administrators; SYSTEM and Administrators full control; no inheritance. **Its parent `%PROGRAMDATA%\Fettle` is created the same way.** Today `New-FettleProtectedDir` creates a missing parent with a plain `CreateDirectory`, which inherits `%PROGRAMDATA%`'s ACL, and protects only the leaf [Fettle.ps1, lines 2028 to 2057]. The per-user store adds the user. | Nobody else can add, rename or replace entries. `%PROGRAMDATA%` lets Users create folders and gives CREATOR OWNER full control [MEASURED: verifier, `Get-Acl`], so an inherited parent would belong to whoever made it. |
| **Reuse check on every run**, before any move, restore or purge: `%PROGRAMDATA%\Fettle`, `...\Quarantine` and each store run folder must be owned by SYSTEM, Administrators or TrustedInstaller; must grant no write, append, delete-child, delete, `WRITE_DAC` or `WRITE_OWNER` right to anyone else; must not be a reparse point; and must have the expected final path. Otherwise the whole feature stops with "Fettle's quarantine folder is not safe" and `-Doctor` explains. | A standard user can pre-create `%PROGRAMDATA%\Fettle` before Fettle's first run and own it. The quarantine lives across runs, so a check at creation time is not enough. |
| The per-user store sits in the user-writable `%LOCALAPPDATA%`. Per-user store operations run in a non-elevated run where possible. When an elevated run must touch it, every open goes through SafeFs with `FILE_FLAG_OPEN_REPARSE_POINT`, every rename and delete is relative to a held handle, and the file ID is checked on the same handle that is renamed or deleted. Per-user entries are never restored into machine locations. | The user (or any program running as the user) can swap folders there for junctions. An elevated process must not be steered by them [INFERENCE: the same reason 1.5 refuses restart deletes in user-writable paths, REFERENCE.md 9.7]. |
| Each run gets a subfolder with a random 128-bit name. The run folder records the mapping. | Keeps names short and unguessable for casual listing. **It is not a security boundary**: opening a file by its file ID and asking for its final path revealed a random folder name whose parent could not be listed [MEASURED: verifier x3], and file IDs survive the move. The boundary is the ACL of new entries plus the restore checks (7.6). |
| Entries are numbered (`0001`, `0002`, ...). The original name lives in the manifest. | Avoids long paths and name clashes |
| The store is marked not content-indexed | Keeps quarantined data out of search [INFERENCE] |
| Separate from `Pending` | Pending files are deleted at the next run; quarantine entries are kept for the retention period |

### 7.3 Moving an entry

1. Run the store reuse check (7.2). Check the candidate again: fast references, guards (including guard 15, the phantom path) and size. Stop if anything changed since `-Analyze`.
2. Open the candidate with SafeFs (`FILE_FLAG_OPEN_REPARSE_POINT`, `GetFinalPathNameByHandle`, `IsUnder` its root), with DELETE access.
3. Sweep processes as a hint: refuse when any process image or loaded module path is under the candidate. This is not enough on its own, because paths go stale after a rename and resource loads are not modules [MEASURED: x4; verifier x1b, x1c].
4. Walk the tree through SafeFs, without following reparse points. Record each file's relative path, size, last write time, file ID, attributes, link count and stream names. Refuse on guard 2 or 3 and over the caps (7.4).
5. **Write-open probe** on each file, through the handle-relative SafeFs open: request write data access, share read, write and delete, open existing, never truncate, write nothing, close at once. A sharing violation (32) means the file is in use: a running image, a loaded DLL (including resource loads), or an open handle without write sharing [MEASURED: x4]. Access denied (5) means "cannot tell" and counts as in use. Both stop the move (tier A: 7.4a).
6. Record the owner and SDDL of every ancestor of the original path, from the candidate's parent up to its root (7.5).
7. Hash the files that need it (7.5).
8. Write a journal record with state `intent`.
9. Rename by handle: `NtSetInformationFile(FileRenameInformation)`, with `RootDirectory` set to the held store run folder and the entry number as the name, `ReplaceIfExists` false. 05 measured that the Win32 `SetFileInformationByHandle(FileRenameInfo)` with a root handle returns error 87, and that the NT call works (05, 5.5).
10. If Windows refuses with access denied or sharing violation, a file inside is open or a process's current directory is inside [MEASURED: x1]. Name the holders with 05's discovery (`FileProcessIdsUsingFileInformation`, Restart Manager). Tiers B to D: report "in use, so not a leftover", and never escalate to 05's levels. Tier A: 7.4a.
11. Check that the moved folder's final path is in the store and the original path is free. Set the journal state to `moved`.

The write-open probe and the rename are not atomic: a program could start between them. That window is the same as for any delete, and the program then runs from the store, where its path tells the user what happened [INFERENCE]. Step 11's state and a later restore cover it.

### 7.4 When Fettle refuses

| Condition | What Windows does | Fettle |
|---|---|---|
| A file inside is open, with any share mode | Refuses the folder rename [MEASURED: x1] | Report the holders; skip |
| A process's current directory is inside | Refuses [MEASURED: x1] | Report; skip |
| A running EXE inside | **Allows** the folder rename [MEASURED: x1, x4] | Refuse before trying: the write-open probe fails with 32 (step 5) |
| A DLL inside is loaded normally or as an image resource | **Allows** the folder rename [MEASURED: verifier x1b, x1c] | Refuse: the write-open probe fails with 32, even though a resource load is not in any module list [MEASURED: x4] |
| A DLL inside is loaded as a plain data file | Allows the rename, and even the delete [MEASURED: verifier x1c, x4] | Nothing to protect: the program keeps its mapped copy [INFERENCE] |
| A DLL inside is loaded as an exclusive data file | Refuses the folder rename (a handle stays open) [MEASURED: verifier x1c] | Report the holder; skip |
| A hard link leaves the tree | Allows it | Refuse (guards 2 and 3) |
| A machine-level reference points into the candidate and the remaining parent lets standard users create folders | Allows it | Refuse (guard 15). Optional, after a VM test: leave an admin-only placeholder folder (7.5). |
| The store or one of its ancestors fails the reuse check | | Stop the whole feature (7.2) |
| Candidate on another volume | Rename fails | Report "on another drive" |
| A reparse point, placeholder or sync root | | Report only |
| More than 100,000 files, or more than 25 entries in one run | | Report only; the rest wait for the next run |

### 7.4a Tier A and the "Files in use" setting

The user wants an opt-in way to remove files that are in use. 05 designs that setting with named levels (05, 11.3). For leftovers it applies only where Fettle can show that the running program is the removed program itself:

- **Tier A only.** The pre-uninstall record names the folder, and every process found holding something inside it runs an image whose path and file ID the record lists (6.6). Uninstallers often leave exactly this: a tray program, an updater, or a service that could not be stopped and is marked for deletion until restart [VERIFIED: DeleteService remarks, 5.9].
- **Tiers B to D: never.** Without the record, a running image is strong evidence that the folder is not a leftover. "In use" stays a hard stop.

| 05 level | What it does for a tier A leftover | Default |
|---|---|---|
| 0 Report | Report "still running from the removed program's folder: <program> (PID <n>)". Keep the entry in the journal as `deferred`, with its record, so the next run offers it again. Suggest a restart. | Yes |
| 1 Ask programs to close | Restart Manager asks the windowed program to close; then re-run 7.3 from step 1 | No |
| 2 Delete at restart, here "quarantine at restart" | Elevated, program roots only (admin-only parents). Queue one `MoveFileEx(MOVEFILE_DELAY_UNTIL_REBOOT)` rename of the top folder into the held store run folder, never a delete. The boot-time rename works by path, without Fettle's handles, so both the candidate's parents and the store must be admin-only, as 1.5 already requires for restart deletes (REFERENCE.md 9.7). Journal state `queued`; the next run checks that the entry arrived, verifies it against the manifest, and sets `moved`. **Needs a VM test first**: Microsoft documents that restart deletes remove only empty folders [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-movefileexw], and whether a restart rename moves a non-empty folder is not documented. Until then this level reports "restart, then run Fettle again". | No |
| 3 Move aside | Not used for leftovers: moving a folder with a running image leaves the program running from the quarantine | n/a |
| 4 Stop services | Not used: a leftover service marked for deletion goes away at restart; Fettle does not stop or delete services (5.9) | n/a |
| 5 End programs | After the confirmation that 05 requires in every run, end only processes whose image the record lists; then re-run 7.3 | No |
| 6 Close handles | Never for leftovers | n/a |

Every action is journaled. The quarantine itself stays reversible; ending a program does not. Presets and `-Force` never select levels above 0 for leftovers.

### 7.5 Manifest and journal

**Journal record**, new type `quarantine`. Elevated runs use the protected `HKLM\SOFTWARE\Fettle\Runs` journal, as 05 describes. Fields:

- run id, time, item id;
- confidence level and the evidence list;
- original path in environment-variable form, and the volume serial;
- store run folder and entry number;
- file ID of the top folder; total size and file count;
- owner and SDDL of the top folder, and of **every ancestor** of the original path up to its root (7.3 step 6);
- the entry's class: `program-root`, `data-root` or `installer` (7.7), and the tier;
- for tier A, the entry group: the shortcuts and other files from the same pre-uninstall record that moved with it;
- an optional placeholder: path, owner and SDDL of an admin-only folder left at the original path (guard 15, after a VM test);
- path and SHA-256 of the manifest;
- retention end date, or "until I purge";
- state: `intent`, `queued` (7.4a), `deferred` (7.4a), `moved`, `restored`, `purged` or `purge-failed`.

**Manifest**: a file in the store run folder (admin-only), with a copy in the run folder. One line per file and folder: relative path, size, last write time, file ID, attributes, link count, the names of alternate data streams, and SHA-256 where the hash rule requires it. Each folder line also states whether someone other than SYSTEM, Administrators and TrustedInstaller can add to it.

**Hash rule:**

- **Per-user store:** no hashes. Restoring into the user's own profile puts back only what the same user could have written anyway. The structure check in 7.6 still applies, because an elevated restore must not follow a junction planted in the store.
- **Machine store:** SHA-256 of every file that someone other than SYSTEM, Administrators and TrustedInstaller could change. `Test-FettleUserWritablePath` already answers that question. Size, file ID and write time for the rest.
- **Why:** the move keeps each file's DACL [MEASURED: x2], and a user who knows a file's ID can open it without listing the store [MEASURED: verifier x3]. Without the hash, a standard user who could change a file in `%PROGRAMDATA%\<Vendor>` before the move could change it in the quarantine, and an elevated restore would put the changed file back. The write time and change time can be set from user mode, so they do not prove anything [INFERENCE]. A hash covers changed files only; additions, streams and links are covered by the structure check (7.6).

### 7.6 Restore

- `-Restore` lists quarantine entries with their state, age and size.
- A restore proceeds only when all of these hold:
  - the store passes the reuse check (7.2);
  - the store entry exists;
  - the manifest's hash matches the journal;
  - every file matches the manifest (hash where required; otherwise size, file ID and write time);
  - **structure check**: the walk, done through SafeFs without following links, finds no file or folder that the manifest does not list, no alternate data stream it does not list, no reparse point, and no changed link count or file ID. In the machine store this covers every folder that non-administrators could add to; in the per-user store, every folder;
  - the original path is free, apart from Fettle's own placeholder, which is removed first after its owner and SDDL are checked against the journal;
  - the volume is the same.
- **Missing parents.** If the original parent is gone, as when an uninstaller removed `%PROGRAMFILES%\<Vendor>`, Fettle recreates each missing ancestor with the owner and SDDL recorded at move time, not with inherited permissions. In `%PROGRAMDATA%`, inheritance would give Users write rights, and a standard user could pre-create the missing parent and own it.
- **Hostile parents.** Refuse a machine-store restore when an existing ancestor is owned by, or writable by, someone other than SYSTEM, Administrators and TrustedInstaller, unless the same was recorded at move time and the entry holds no executables. A user-owned parent above a restored program folder would let that user swap the folder later.
- The entry moves back by handle (NT rename, with the root set to the held original parent).
- If the original path is taken, for example because the program was reinstalled, the restore is refused and the store path is shown. An administrator can copy settings by hand. Fettle never merges and never overwrites.
- A tier A entry group comes back together: the folder and its recorded shortcuts.
- Windows Installer files go back under their exact cached name.

### 7.7 Retention and purge

The purge is the one step that cannot be undone. The first version made a default-on item purge every expired entry, including settings, in unattended runs, which contradicted "the default run removes nothing". Retention and purge therefore depend on what the entry is:

| Entry class | What it holds | Default retention | Who purges it |
|---|---|---|---|
| `program-root` | Program files from tiers A and B (5.1): reinstalling brings them back | 30 days (choices 7, 30, 90, "until I purge") | `sys.fettle.quarantine`, automatically once expired, in the window and in unattended runs |
| `data-root` | Settings and state from tiers A and C (5.2, 5.3): cannot be recreated | Until I purge | Only the user: the window lists each entry and asks; on the command line `-PurgeQuarantine -Id <entry>` with `-Force`. Never `sys.fettle.quarantine`, never unattended |
| `installer` | Windows Installer files from tier D (5.6): a wrong guess shows up only at that product's next patch, repair or uninstall | Until I purge | Same as `data-root` |

- **`sys.fettle.quarantine`** ("Purge expired program files in quarantine", low risk, on by default) purges expired `program-root` entries at the start of a run. It never purges anything that is not expired, and never another class. The window shows the expired entries and their sizes first, with "Keep 30 more days".
- **Purge now:** `-PurgeQuarantine` purges before retention ends. In the window it asks, listing each entry. On the command line it needs `-Force` and explicit entry ids for `data-root` and `installer` entries, and the log names every entry.
- **Every purge** first runs the store reuse check (7.2) and the per-user store rules for elevated runs.
- **No background job:** no scheduled task and no service. Purging happens only when Fettle runs.
- **How it deletes:** through SafeFs, with the store as root, using 05's POSIX delete. What cannot be deleted stays, the entry is marked `purge-failed`, and the next run tries again.
- **Records:** the journal state becomes `purged`. The manifest copy stays in the run folder as the record of what was removed.
- **Doctor:** `-Doctor` reports the store size, expired entries and failed purges.

### 7.8 Space and low disk

- A quarantine frees nothing until the purge.
- `-Analyze` says "X GB in quarantine, freed when purged on <date>" for program-root entries and "Y GB kept until you purge" for the rest. The totals of a run count both under "pending purge", not "freed".
- When the volume has less than 10 percent or less than 5 GB free, the window suggests purging early. Fettle never purges early by itself.
- The test PC had about 16 percent free.

### 7.9 Leftovers that are not files

| Leftover | Undo | Proposal |
|---|---|---|
| Registry keys | `reg export` plus the `regimport` journal record (06 R5) | Only keys from the pre-uninstall record, through 06's tiers |
| Scheduled tasks | `Export-ScheduledTask` XML; `Register-ScheduledTask -Xml` | Phase 4, only for logon types other than Password (1) and InteractiveTokenOrPassword (6) |
| Services | Needs the full configuration | Report only |
| Protected services, ELAM drivers, minifilters, network filters of security suites | Only the vendor's tool or Safe Mode can remove some of them (5.9) | Report only, with the vendor's tool named |
| WFP providers, sublayers and filters | Security configuration | Report only |
| Security Center entries whose program is gone | WMI instance owned by Security Center | Report only, in `-Doctor` |
| Firewall rules | Security setting | Report only |
| User profiles | None (deletion is final) | Report only |
| AppX registrations and other leftovers of deleted accounts | None (needs a policy change, or is user data) | Report only |

## 8. Programs removed before Fettle ran, and "Uninstall with Fettle"

### 8.1 The gap

- Tier A needs Fettle's own pre-uninstall record (6.6). Today only the 16 `bloat.win32.*` items and the `appx` action could make one.
- Data roots need evidence that the owner was removed: Fettle's journal, or an MSI 1034 event in a 20 MB circular log (6.5, 6.6).
- Most programs are removed before Fettle runs: from Settings, by the vendor's uninstaller, or by another tool. Inno Setup, NSIS and Squirrel apps write no 1034 event. So their AppData leftovers stay Possible, which is report only, and their vendor keys are never offered (5.16).

Three changes close most of the gap:

| Change | What it gives | Highest tier | Section |
|---|---|---|---|
| "Uninstall with Fettle" for any eligible Uninstall entry | A pre-uninstall record for every program removed from now on | A | 8.3 |
| More removal records that Windows keeps, with measured retention | A dated removal with an exact product or package name, for some programs removed earlier | C for data roots; B for program roots, as today | 8.2 |
| "Find what a program left behind", for a program the user names | Candidates for a program with no record at all | Report only until the aged-VM gate passes, then C | 8.4 |

The probes and the experiment for this section:

| Probe | What it read | How |
|---|---|---|
| u1 | Uninstall entries by installer type | The three Uninstall keys; type from key names, values and uninstaller names |
| u2, u2b | The elevation rule against each uninstaller; the Uninstall keys' permissions | Fettle's masks and depth rules (`Test-FettleWritableChain`), re-implemented read-only; `Get-Acl` on every Uninstall key |
| u3 | Event logs as removal history | `Get-WinEvent -ListLog`; record counts per day and per event ID; AppX deployment events; `Win32_ReliabilityRecords` |
| u4 | Registry records of removals | `AppxAllUserStore` subkeys, `ARPCache`, `Installer\Folders` |
| u5 | A named-program search as a negative control | 1,014 folders and 60 registry keys at depth 1 and 2; 25 programs never installed, 11 installed (8.4) |
| xu1 | Waiting for an uninstaller that hands off to a copy of itself; TEMP for the child | My own child processes only: a job object, and `ProcessStartInfo` with TMP and TEMP set to my own folder |

All probes were read-only. xu1 created and deleted only its own folder under the session's scratch folder.

### 8.2 Removal records that Windows keeps

A source qualifies when it names the product or package exactly, or points into the folder by path, and when it is a documented Windows record or a value Fettle already reads.

Usage-history stores do not qualify: Amcache, ShimCache (AppCompatCache), BAM, UserAssist, Prefetch and SRUM. They record what ran, not what was removed. Most of their formats are undocumented. Fettle treats such traces as forensic artifacts: its items that clear them carry the `forensic` flag and need `-AcknowledgeForensic` [Fettle.ps1, the forensic gate]. Reading them to profile past use is not a cleaner's job.

| Source | What it records | Retention | Use |
|---|---|---|---|
| Fettle's journal: pre-uninstall records (6.6, 8.3) | Everything 6.6 lists | Kept with the journal | Tier A |
| Application log, MsiInstaller 1034 and 11724 | Removal of an MSI product: name, version, manufacturer, status [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/msi/event-logging; 11724 by INFERENCE, 6.6] | 20 MB, circular. 1,784 records in 3.1 MB after three days, about 1.8 KB a record, so about 11,000 records fit. 772 records on the setup day, then 525, 211 and 276 a day. That is roughly 2 to 8 weeks [MEASURED: test PC, build 26300, u3; INFERENCE for the weeks: busier PCs wrap sooner] | Tier C for data roots (6.5, as before) |
| `Microsoft-Windows-AppXDeploymentServer/Operational`: 603 (Remove started, with the package full name), 607 (de-queued for a user SID), 400 (Remove finished), 472 (package folder moved to `WindowsApps\Deleted`) | Removal of a package for a user | 5 MB, circular, already full after three days: 6,844 records, about 770 bytes each, so about 6,500 fit. 3,862 records on the setup day, then 1,799, 662 and 521 a day. About 10 to 13 quiet days [MEASURED: u3; INFERENCE for the days] | Owner and date for package leftovers: firewall rules, `Packages` folders, AppContainer mappings (all report only). Tier C for data roots only with an exact package-name match |
| `HKLM\...\Appx\AppxAllUserStore\Deprovisioned\<family>` | A provisioned app removed so that a Windows update does not bring it back. Microsoft notes that the issue applies only to first-party inbox apps [VERIFIED: https://learn.microsoft.com/en-us/windows/application-management/remove-provisioned-apps-during-update] | Durable (a registry key) | Owner of report rows. Absent on the test PC [MEASURED: u4] |
| `Win32_ReliabilityRecords` (Reliability Monitor) | Selected events, including MsiInstaller 1033 with `ProductName` [MEASURED: u3, 110 records in 0.6 s]. Microsoft: the class holds event-log information, and more detail "might also be present in Win32_NTLogEvent if the record still exists"; the providers are on by default on clients [VERIFIED: https://learn.microsoft.com/en-us/previous-versions/windows/desktop/racwmiprov/win32-reliabilityrecords] | Not documented. Could not be measured on a three-day-old PC: the Application log's first record is stamped 19:50 and later records 12:01, the clock correction noted in 6.7 [MEASURED: u3] | Like the Application log, once a VM test shows it keeps removals longer |
| Dead references: a shortcut, Run value, App Path, `DisplayIcon` or service that points at a missing file inside the folder | That a program lived there and its file is gone | No limit; lasts until someone cleans it. 0 on the test PC [MEASURED: 4.6] | Tier B for program roots (6.5, as before). Proposed: tier C for data roots (8.5) |
| `Installer\Folders` | Folders that Windows Installer created or uses | 995 values, 0 missing [MEASURED: u4]. Internal and undocumented; whether an uninstall removes its values is not known | Not used until a VM test |
| `Installer\UserData\<SID>\Components` remnants | A component whose key path points into the folder after a failed removal | 0 orphan components (06) | Counted as a live reference (6.3) until a VM test |
| `Microsoft-Windows-Application-Experience/Program-Inventory` | Install and removal of programs on older Windows | Enabled, 0 records on build 26300 [MEASURED: u3] | Not usable on Windows 11 |
| `ARPCache` keys | Older Windows' cache of Programs and Features data | Absent in HKLM and HKCU [MEASURED: u4] | Not usable on this build |
| Amcache, ShimCache, BAM, UserAssist, Prefetch, SRUM | What ran and when | Varies | Not used |

**Measured case.** The Store package `Microsoft.Copilot_0.4.2.0_neutral__8wekyb3d8bbwe` was destaged for SYSTEM at 12:24 and removed for the user at 12:31 on setup day. A desktop Copilot came in its place. The 603, 607, 400 and 472 events were still in the log three days later [MEASURED: u3]. They name the family `Microsoft.Copilot_8wekyb3d8bbwe` of the two leftover AppIso firewall rules in 4.6. The report can therefore say "left by Microsoft.Copilot, removed 2026-12-11" instead of "package not installed". The rules stay report only (5.11).

The same case shows the limit of a name. `%LOCALAPPDATA%\Microsoft\Copilot` matches the removed package's name exactly, but it belongs to the installed desktop Copilot. The "still used" checks catch it [MEASURED: u5]. An exact name is necessary, never enough.

Rules for using these records:

- **Read at every `-Analyze`, and do not keep a copy.** The evidence is attached to the candidate, and the candidate's hash covers it (R1). Fettle does not copy Windows' removal history into its own files. A user who clears the event logs wants that history gone.
- **Order within a run.** `log.eventlogs` clears these logs; it exports them to `.evtx` in the run folder first unless archiving is off. In a run that has both, leftover items run first. The re-check before a move (R5) checks the folder and its references again, not that the event still exists.
- **Programs removed by other tools.** BCU, Revo and Settings all end in the same records: MSI events for MSI products, AppX events for packages [INFERENCE: they run the same uninstallers and package APIs]. A Burn bundle removes its MSI packages through Windows Installer, so those packages leave 1034 events, although the bundle itself writes none [INFERENCE]. Inno Setup, NSIS, Squirrel and other uninstallers write no standard event [INFERENCE: their documentation describes none]. For those, only dead references (8.5) and the named search (8.4) remain.

Fettle coverage: GAP. Proposed: `Get-FettleRemovalEvidence` (R3) and a "Removed programs" list in the Leftovers report.

### 8.3 Uninstall with Fettle

The goal: every program that is removed from now on gets a pre-uninstall record, so its leftovers can reach tier A. The feature is one action per program, chosen by the user from a list of installed programs. It is not a bulk uninstaller.

Fettle coverage today: `Invoke-FettleWin32` runs uninstallers for the 16 `bloat.win32.*` items only. It is not journaled and keeps no record [Fettle.ps1, lines 4547 to 4592]. Proposed: the dynamic item family `uninstall.<hash>` (R1).

#### 8.3.1 Which entries Fettle may run

| Entry | Non-elevated run | Elevated run |
|---|---|---|
| HKCU entry of the running user | Yes, as the user | No. Listed with "run Fettle without administrator rights to uninstall this". This is today's rule. |
| Per-user MSI product (registered under the user's SID) | Yes: `msiexec /x` as the user | No |
| Per-machine MSI product | No. Listed with "needs administrator rights". | Yes, when the product's folders (InstallLocation and the folders of its component key paths) pass `Test-FettleWritableChain`. Deferred custom actions can run files from those folders as SYSTEM [INFERENCE], so a user-writable product folder means no elevated uninstall. |
| HKLM entry of a known type (Inno Setup, NSIS, Burn, InstallShield, Chromium-style setup; 8.3.2) | No. Listed with "needs administrator rights". | Yes, when REFERENCE section 3's rule passes for the uninstaller and the uninstaller sits where its type puts it |
| HKLM entry of an unknown type | No | No. Report: "uninstall it from Settings > Apps". |
| `SystemComponent = 1`; `ParentKeyName` (updates); `NoRemove = 1`; Edge and WebView2; ClickOnce (`rundll32 dfshim.dll,ShArpMaintain`), which has no quiet mode [community: https://www.nuget.org/packages/ClickOnceUninstaller/1.0.0]; any entry whose uninstaller is a Windows tool or host (`sdbinst`, `rundll32`, `regsvr32`, `cmd`, `powershell`, `pwsh`, `wscript`, `cscript`, `mshta`, `dism`, `pnputil`). Fettle calls `msiexec` itself (MSI row). | Never | Never |
| Security suites and management agents (guard 19's vendor and agent lists) | Never through this feature. The report names the vendor's removal tool. The existing catalog items for trial suites keep their own rules. | Same |
| Any entry on a managed PC (guard 18) | Allowed, with the note "your organization may install it again" | Same |

**Scope comes from the MSI API, not from the hive.** The 10 per-user Python MSI products (06, 7.22) have their Uninstall entries under HKLM: 9 in the 64-bit view and the launcher in the 32-bit view [MEASURED: test PC, build 26300, u1, and a read-only `ProductsEx` call]. "HKLM entry" therefore does not mean "per machine". Fettle takes the install context from `MsiEnumProductsEx` (per machine, per user managed, per user unmanaged, and which SID) and applies the rows above to that.

Today's `Invoke-FettleWin32` runs `msiexec /x {code}` for any entry whose key is a product code, and counts exit 1605 ("only valid for products that are currently installed") as done. An elevated run under a different administrator account does not see another user's per-user product. It would get 1605 and report the program as removed while nothing changed [INFERENCE: from the per-user context and the 1605 text]. With the context known beforehand, 1605 means "not installed for this account" and is reported as such.

Why Windows tools are refused: on the test PC, "Microsoft Windows Application Compatibility Fix Database" is an Uninstall entry whose command is `%WINDIR%\system32\sdbinst.exe -u "%WINDIR%\AppPatch\CustomSDB\{GUID}.sdb"`. `sdbinst.exe` passes the elevation rule because it is a Windows file. Running it would remove a shim database, which 06 section 7.25 forbids [MEASURED: u1, u2b]. Its `InstalledSDB` record dates from setup; what installed it was not traced. 06 had measured `InstalledSDB` as absent, so it appeared after that probe.

The test PC (22 entries with a display name) [MEASURED: test PC, build 26300, u1, u2b]:

| Entries | Type | Uninstaller and elevation rule | Elevated run | Non-elevated run |
|---|---|---|---|---|
| Git | Inno Setup (`Git_is1`) | `unins000.exe` in Program Files: passes | Quiet | No |
| Node.js, GitHub CLI, Virtio-Win, WSL | MSI, per machine | Fettle's System32 `msiexec`: passes. Product folders are under Program Files [INFERENCE: admin-only; checked at run time]. | Quiet | No |
| Python Launcher | MSI, **per user**, but its Uninstall entry is in the HKLM 32-bit view | `msiexec`: passes | No (per-user product) | Quiet |
| 9 Python component MSIs | MSI, **per user**, Uninstall entries in the HKLM 64-bit view, `SystemComponent = 1` | | Never (bundle-owned) | Never; the bundle removes them |
| Python 3.13 bundle | Burn, HKCU; uninstaller in `%LOCALAPPDATA%\Package Cache` | Fails (user-writable, as expected) | No | Quiet |
| VS Code (User) | Inno Setup, HKCU | Fails (user-writable) | No | Quiet |
| OneDrive | Other, HKCU (`OneDriveSetup.exe /uninstall`) | Fails (folder owned by the user) | No | Interactive, the entry's own command |
| Edge, WebView2 | Chromium-style setup | Passes | Never | Never |
| Copilot | Chromium-style setup | Passes | Interactive, allow-listed switches | No |
| Application Compatibility Fix Database | Windows tool (`sdbinst`) | Passes | Never | Never |

**Fettle composes the command; it does not run the entry's argument text elevated.**

- Every HKLM Uninstall key read on the test PC, 30 in the 64-bit view and 19 in the 32-bit view, carries an access entry for S-1-5-13 (Terminal Server User). On the `Uninstall` key itself the entry grants set-value, create-subkey and delete rights (0x3001F), and an inheritable entry passes generic read, write and delete to the subkeys [MEASURED: u2b, `Get-Acl`].
- Microsoft describes S-1-5-13 as "A group that includes all users who sign in to a server with Remote Desktop Services enabled" [VERIFIED: https://learn.microsoft.com/en-us/windows-server/identity/ad-ds/manage/understand-security-identifiers]. The current console token does not hold it. `TerminalServerMode` is 0 and Remote Desktop is allowed on the test PC [MEASURED: u2b]. Whether a Remote Desktop session on a Windows client gets this SID was not tested (open question 26).
- Fettle does not need the answer. An elevated tool must not let a registry value it does not control choose arguments. Inno's `/LOG="filename"` overwrites any file it is given [VERIFIED: https://jrsoftware.org/ishelp/topic_uninstcmdline.htm], so a planted switch would write a file anywhere as administrator.
- The rule:
  - MSI: the product code comes from the MSI API as a checked GUID. Fettle supplies the path and switches, as `Invoke-FettleWin32` already does.
  - Known types: the uninstaller path comes from the entry, then is checked. It must exist, be a regular file and not a reparse point. It must sit inside the folder its type requires, which is not the InstallLocation value but the folder the type itself defines: the `.dat` beside an Inno `unins*.exe`, the bundle cache folder for Burn, `InstallShield Installation Information\{GUID}`. It must pass `Test-FettleWritableChain`. The arguments come from Fettle's table (8.3.2).
  - Unknown types: never elevated.
  - Non-elevated runs of HKCU entries may run the entry's own command, because the user could run it anyway; no rights are gained. For known types Fettle still composes, to get the quiet mode and the wait right.
- Today's `Invoke-FettleWin32` passes the registry's quiet string through verbatim after splitting off the program. Composing per type applies there too (R7).

#### 8.3.2 Installer types

| Type | How Fettle recognizes it | Quiet command Fettle composes | Interactive | Waiting | Exit codes | Restart |
|---|---|---|---|---|---|---|
| MSI | `WindowsInstaller = 1` or a product-code key name, **and** the MSI API knows the product (`MsiQueryProductState`) | `%WINDIR%\System32\msiexec.exe /x {code} /qn /norestart` (today's command) | `msiexec /x {code}`: Windows Installer's own dialogs | msiexec returns at the end. Deferred custom actions run in processes that the Windows Installer service starts, outside Fettle's job [INFERENCE], so Fettle also waits until the `_MSIExecute` mutex is free (guard 14). | 0 done; 1602 cancelled by the user; 1605 not installed; 1614 uninstalled; 1618 another installation in progress; 1641 restart started; 3010 restart required. 1641 and 3010 mean success [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/msi/error-codes] | `/norestart`; 3010 means "complete after restart" |
| WiX Burn bundle | Values `BundleCachePath`, `BundleProviderKey`, `BundleUpgradeCode` [MEASURED: u1, Python bundle] | `"<BundleCachePath>" /uninstall /quiet /norestart`. The bundle's own quiet string is `/uninstall /quiet` [MEASURED: u1]; `/norestart` is a standard bootstrapper switch, and the switch set depends on the bundle's bootstrapper application [community: Stack Overflow answer quoting the WiX standard bootstrapper's help; the WiX page could not be fetched] | `"<BundleCachePath>" /uninstall` | The engine runs its packages through Windows Installer; a per-machine bundle starts an elevated companion process. Job object, then the `_MSIExecute` check. | By the after-compare (8.3.4) [INFERENCE: Burn returns Windows error codes such as 0, 1602 and 3010] | `/norestart` |
| Inno Setup | Key name ends `_is1`; values `Inno Setup: App Path`, `Inno Setup: User`; uninstaller `unins<nnn>.exe` with `unins<nnn>.dat` beside it [MEASURED: u1, Git and VS Code (User)] | `"<dir>\unins<nnn>.exe" /VERYSILENT /SUPPRESSMSGBOXES /NORESTART`. `/SUPPRESSMSGBOXES` works only with `/SILENT` or `/VERYSILENT` [VERIFIED: https://jrsoftware.org/ishelp/topic_uninstcmdline.htm]. BCU generates the same string [VERIFIED: BCU `InnoSetupQuietUninstallStringGenerator.cs`] | No switch | The uninstaller starts a copy of itself in TEMP; the copy ends the original. So the exit code comes back while the uninstall may still run [VERIFIED: https://jrsoftware.org/ishelp/topic_uninstexitcodes.htm]. Job object. | Non-zero means cancelled or a fatal error; Inno says not to test for specific values [VERIFIED: same page] | `/VERYSILENT` restarts without asking when a restart is needed, unless `/NORESTART` is given [VERIFIED: command-line page] |
| NSIS | The uninstaller contains the string "Nullsoft"; BCU scans the file for it [VERIFIED: BCU `UninstallerTypeAdder.cs`] | `"<dir>\<uninstaller>" /S _?=<dir>`. `/S` runs it silently. `_?=` sets `$INSTDIR`, stops the copy to TEMP, must come last and must not be quoted, even with spaces [VERIFIED: https://nsis.sourceforge.io/Docs/Chapter3.html]. With `_?=` the uninstaller cannot delete itself, so its file and folder stay. Fettle recorded them, so they become tier A. | No switch | Without `_?=` it copies itself to TEMP and the original ends at once [VERIFIED: https://nsis.sourceforge.io/Docs/AppendixD.html]. Job object either way. | 0 normal; 1 cancelled by the user; 2 aborted by the script [VERIFIED: Appendix D]. Without `_?=` the launcher sees only whether the copy to TEMP worked [VERIFIED: same page]. | Set by the script; `/S` does not stop a scripted restart [ASSUMPTION] |
| InstallShield (InstallScript) | Uninstaller under `%PROGRAMFILES(X86)%\InstallShield Installation Information\{GUID}\` [VERIFIED: BCU `UninstallerTypeAdder.cs`]. InstallShield projects built on MSI are handled as MSI. | None. A silent uninstall needs a response file recorded beforehand (`setup.exe /r`, then `/s /f1"<file>"`), and only for InstallScript MSI projects [Revenera documentation, "Silent Uninstallations from the Command Line (InstallScript MSI Only)", seen through a search result: the page returned 403; community examples agree] | `setup.exe` with switches from an allow-list taken from the entry: `-runfromtemp`, `-l0x<hex>`, `-removeonly` [community examples] | `-runfromtemp` copies to TEMP. Job object. | By the after-compare | Set by the script |
| Squirrel | HKCU entry; uninstaller `%LOCALAPPDATA%\<app>\Update.exe` with `app-<version>` folders beside it | `"<root>\Update.exe" --uninstall -s`. Squirrel writes exactly this as `QuietUninstallString` [VERIFIED: Squirrel.Windows source, MIT, `UpdateManager.InstallHelpers.cs` and `StartupOption.cs`] | `--uninstall` | `Update.exe` ends the app's running processes itself, without asking, before it removes the app [VERIFIED: `UpdateManager.FullUninstall` calls `KillAllExecutablesBelongingToPackage`]. Fettle says so in the confirmation. Job object. | By the after-compare | None |
| Chromium-style setup | `...\Application\<version>\Installer\setup.exe` or `<name>_setup.exe` with `--uninstall` [MEASURED: u1, Edge and Copilot] | None | Only switches from the entry that are `--<word>` or `--<word>=<word>`, with no paths: for example `--uninstall`, `--system-level`, `--channel=stable`, `--verbose-logging`. Never `--force-uninstall`. | Job object | By the after-compare | None |
| Other | Anything else | None | HKCU entries in a non-elevated run: the entry's own command. Never elevated. | Job object | By the after-compare | None |

BCU, by comparison, watches the uninstaller's child processes and any new process whose image or command line contains the InstallLocation. It treats NSIS exit codes 1 and 2 and msiexec 1602 as "cancelled" [VERIFIED: BCU `BulkUninstallEntry.cs`, Apache-2.0]. A job object follows every descendant that `CreateProcess` starts (8.3.3). It does not need name or path matching.

#### 8.3.3 How Fettle runs an uninstaller

1. **One program at a time.** Show the user one confirmation: the program, the exact command, the uninstaller's signer, and whether the uninstaller ends the program by itself (Squirrel). Not while Windows is installing something (guard 14). A restore point before the first uninstall of a run. Only after that, the pre-uninstall record (8.3.4).
2. **Running processes.** Name the processes whose image is inside the recorded folders and ask the user to close them. Fettle does not end them unless the user's "Files in use" setting allows it, as in 7.4a.
3. **Protected TEMP.** Start the uninstaller with TMP and TEMP set to a new folder in the run folder. Elevated runs create it admin-only with `New-FettleProtectedDir` (7.2).
   - Why: Inno, NSIS and InstallShield copy themselves to TEMP and run from there. WiX Burn had two advisories about exactly this:
     - CVE-2024-24810: a bundle run without elevation used the user's TEMP, and a DLL planted in its `.be` folder gained elevation when the engine elevated. Fixed in WiX 3.14.0 and 4.0.4 [VERIFIED: https://github.com/wixtoolset/issues/security/advisories/GHSA-7wh2-wxc7-9ph5].
     - CVE-2024-29187: "Burn uses an unprotected C:\Windows\Temp directory" when run as SYSTEM. Fixed in 3.14.1 and 4.0.5 [VERIFIED: https://github.com/wixtoolset/issues/security/advisories/GHSA-rf39-3f98-xr7r].
   - Old bundles stay on PCs for years with the flaw inside [INFERENCE].
   - `GetTempPathW` takes TMP first, then TEMP, then USERPROFILE, then the Windows folder, and does not check the result [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-gettemppathw].
   - A child started through `ProcessStartInfo` with both variables set reported that folder from `GetTempPath` [MEASURED: test PC, build 26300, xu1].
   - `Invoke-FettleProcess` uses `Start-Process`. In Windows PowerShell 5.1 that cmdlet has no parameter for a child's environment, only `-UseNewEnvironment`; PowerShell 7.7 has `-Environment` [MEASURED: `(Get-Command Start-Process).Parameters` in powershell.exe 5.1.26100 and pwsh 7.7.1]. The uninstaller runner therefore uses `ProcessStartInfo` or `CreateProcess`.
   - Delete the folder after the after-compare. A file left there that is in use goes into the report.
4. **Wait for the whole tree.** Create a job object. Start the uninstaller suspended, assign it to the job, then resume it, so no child can start before the assignment.
   - Microsoft: child processes that a job's process creates with `CreateProcess` join the job by default. Processes created through `Win32_Process.Create` do not. Breakaway needs limits that Fettle does not set [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/procthread/job-objects].
   - Measured on my own processes: a child that started a grandchild and exited returned after 1.2 s with exit code 0. The job still had 2 active processes. It emptied after 7.8 s, when the grandchild finished [MEASURED: xu1]. `Invoke-FettleProcess`, which waits only for the direct process, would have reported success after 1.2 s.
   - Done means: the job is empty, Windows Installer is idle (MSI and Burn), and the Uninstall entry is gone or the MSI API reports the product unknown.
   - Job empty but the entry still there: "the uninstaller finished, but <program> is still installed". There is no after-compare.
   - Do not set `JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE`. A Fettle crash must not kill an uninstaller halfway.
5. **Timeouts.** Today's runner kills the process tree on timeout or cancel. For an uninstaller, that can leave a half-removed program. After the timeout (60 minutes, the current MSI value), the window asks "keep waiting or stop waiting". Stopping leaves the uninstaller running and skips the after-compare. Unattended runs stop waiting and report. Fettle ends an uninstaller only when the user asks.
6. **Quiet or interactive.** Quiet when Fettle has a quiet command for the type. The user can choose "show the uninstaller" for each program. Unattended runs (`-Run` without the window) take only entries with a quiet command, by explicit id; others are skipped with the reason.
7. **Restart.** Restart suppression switches as in the table. On 1641 or 3010, or when `PendingFileRenameOperations` gains entries inside the recorded folders, the record is marked "complete after restart". The after-compare then runs on the first run after a restart, as in 7.4a.
8. **Journal.** One record per uninstall: the pre-uninstall record, the command, the exit code, the duration and the result. The record says plainly that Fettle cannot undo an uninstall. The restore point is the only rollback, and it does not bring back files in user profiles [INFERENCE: System Restore excludes user documents]. The item carries the `irreversible` flag.

#### 8.3.4 Record before, compare after

- **Before:** the record of 6.6, plus all values of the Uninstall entry, the detected type, the composed command, a listing of the recorded folders (path, size and file ID, capped as in 7.4), and the current `PendingFileRenameOperations`.
- **After:** check each recorded item again (6.6). Folders, files and keys still present with no live reference become **Certain** (tier A). They are shown right after the uninstall, nothing pre-selected: "<Program> was removed. It left 3 folders (12 MB) and 2 registry keys. Move them to the quarantine?" Vendor keys go through 06's machinery (5.16).
- **Uninstall entry left behind** with both targets gone: shown in the same place, and handled as 06 section 7.1 describes.

### 8.4 Find what a program left behind (a program the user names)

For a program with no record at all. The user types a name or picks one from the "Removed programs" list (8.2).

**Matching rules.** These are Fettle's own rules, compared with BCU's for reference (6.2). BCU's per-program scorer uses Sift4 distance with a cut-off of a third of the length, skips strings of 4 characters or fewer, strips the publisher from the product name, and penalizes hits that a similarly named app also matches [VERIFIED: BCU `ConfidenceGenerators.cs`, Apache-2.0; facts only, no code].

- **Normalize:** lower case; `_ . - ( ) , & +` become spaces; digits (versions), legal suffixes (`Inc`, `Ltd`, `LLC`, `GmbH`, `Corporation`, `Foundation`, `Software` and similar) and generic words (`setup`, `installer`, `x64`, `64-bit`, `version`, `desktop`, `app`) are dropped; spaces are removed.
- **Exact match only**, of the normalized name or of the name without its publisher prefix. At least 5 characters, as in BCU.
- **Where:** depth 1 under the program roots, the data roots and both Start menu folders; depth 2 only under a folder named exactly like the publisher. Registry: `Software\<Publisher>\<Product>` and `Software\<Product>` in HKLM (both views) and HKCU.
- **Still used:** no installed Uninstall entry, Uninstall publisher or AppX package with the same normalized name; every guard of 6.4 (1 to 19) passes.
- **Content rule for keys:** refuse a key whose subtree holds a value that points to an existing file, or a subkey on the shared-registration list (`NativeMessagingHosts`, `Extensions`, the traps of 06 section 7.23).
- **Folders:** guard 4 (names Windows creates) and the protected names of guard 5 apply as usual.

**Negative control on the test PC** [MEASURED: test PC, build 26300, u5, read-only, 16 s]. 1,014 folders and 60 registry keys at depth 1 and 2. 25 widely used programs that were never installed here, and 11 that are installed.

| Rule | 25 never-installed names | 11 installed names |
|---|---|---|
| Exact, at depth 1 or under the publisher | 5 hits, all false | 14 hits, all data of the installed program; the still-used check flags all 14 |
| Exact, under another parent | 0 | 1: a folder in `%LOCALAPPDATA%\Temp` |
| Fuzzy: a substring either way, or edit distance under a third of the shorter name | 33 hits, all false; the still-used check catches 22 | 45 hits: other programs or shared vendor folders |

The 5 exact hits for programs that were never installed:

| Hit | Cause |
|---|---|
| `HKCU\Software\Google\Chrome`, `HKLM\SOFTWARE\Google\Chrome` | `NativeMessagingHosts` values that Windows (`com.microsoft.browsercore`), OneDrive and Defender write for their own components, plus two `Extensions\<id>` keys. Chrome was never installed. |
| `HKCU\Software\Opera Software\Opera Stable`, `HKCU\Software\Vivaldi` | Empty `NativeMessagingHosts` keys from an installed app's browser bridge (06 section 7.23) |
| `%APPDATA%\Adobe\Flash Player` | An empty `NativeCache` folder that Windows creates at first sign-in (5.2). Flash was never installed. |

Examples of fuzzy false hits:

- "Steam" matched the `MSTeams` package folders: edit distance 2.
- "Notepad++" matched `Microsoft.WindowsNotepad`.
- "VLC media player" matched `%LOCALAPPDATA%\Microsoft\Media Player`.
- "Opera Stable" matched Edge's `Microsoft.MicrosoftEdge.Stable` folders once the publisher was stripped.
- "Intel Driver & Support Assistant" matched Windows' own `Intel` key, which holds only `PSIS` (06 lists it as an inbox key).

Names of 4 characters or fewer after normalization cannot be searched at all: "Git" and "7-Zip" [MEASURED: u5].

Conclusions:

- Fuzzy matching stays out (6.5): 33 false hits for 25 absent programs.
- Exact matching alone gave 5 false hits, for 4 of the 25 absent programs, on a three-day-old PC. The content rule for keys and guard 4 remove all 5 [INFERENCE: the rules applied by hand to the five hits]. A three-day-old PC is not an aged PC.
- The named search is no evidence that the program was removed; the user may be wrong. It only says where a program of that name would have kept its files.

**Gate before any tier.** The named search stays report only ("Possible", with its evidence) until it passes on the aged VM (R9). Then, and only for exact hits that pass every rule above:

- data roots: tier C, kept until the user purges;
- registry keys: 06's tier 2, with export first;
- program roots: only with tier B's own evidence (an installer marker or a dead reference).

Pass condition: 0 hits that survive all rules among at least 50 never-installed names, and 0 hits inside a folder or key that an installed program uses, on an image with at least 40 programs installed and 20 removed over at least six months of use.

Fettle coverage: GAP. Proposed: `Find-FettleProgramLeftovers`, report only (R3, R10).

### 8.5 What changes in the tiers

| Evidence | Program roots | Data roots | Vendor keys (5.16) |
|---|---|---|---|
| Fettle's pre-uninstall record (`bloat.win32.*`, `appx`, Uninstall with Fettle) | A | A | 06 tier 2 |
| A Windows removal record with an exact name (MSI 1034 or 11724; AppX Remove events; Reliability records after the VM test), plus the still-used checks | B with its own evidence; the record adds the owner's name and date | C | Report only until the 8.4 gate; then 06 tier 2 for `<Publisher>\<Product>` keys that pass the content rule |
| A dead reference into the folder, no live reference | B (as before) | C (new), with all guards, including the 90-day age gate (guard 8) | Report only |
| Named search only | Report only | Report only until the 8.4 gate; then C | Report only until the 8.4 gate; then 06 tier 2 |
| Nothing | Possible, report only | Possible, report only | Not shown |

## Recommendations for Fettle

### R1. Feature shape

- **New category "Leftovers of removed programs"** with the dynamic item family `leftover.<hash>`.
  - `Get-FettleLeftoverItems` generates it during `-Analyze`, in the style of `Get-FettleStartupItems`.
  - Add the prefix to `$script:FettleDynamicIdPrefixes`, next to 06's `orphan.`.
- **One item per candidate.**
  - Name: the folder in environment-variable form.
  - Description: the owner if known ("left by <program>, removed <date>") or the evidence, the size, and either "Moved to Fettle's quarantine for <n> days, then deleted" (program files) or "Moved to Fettle's quarantine and kept until you delete it" (settings and data).
- **Fields:**
  - `kind = clean`, `default = false`, `perf = space`, `os.min = 7601`;
  - `admin = true` for machine roots;
  - action: handler `QuarantineFolder`.
- **Windows 7.** The item family runs on Windows 7 SP1, but its parts are gated: no AppX resolver and no packaged-app sources (Windows 7 has no packaged apps); tasks read through `Schedule.Service`; firewall rules through the registry or `HNetCfg.FwPolicy2`; MSI through the Windows Installer 5.0 API, which Windows 7 has [INFERENCE for the first three; VERIFIED for MSI, 6.3]. A part that is gated off turns its results into "unknown", never "missing".
- **The hash** covers the volume serial, the folder's file ID, the path and the evidence. An `-Include` list from an old analysis therefore cannot act on a different folder.
- **Unattended runs:** `-Run` takes leftover items only by explicit id from an analysis of the same machine. There is no "select all leftovers".
- **"Uninstall with Fettle"** (8.3): a second dynamic family, `uninstall.<hash>`, in the category "Debloat: Third-party & OEM", group "Uninstall a program".
  - One item per eligible Uninstall entry (8.3.1). Ineligible entries are listed with the reason, never as items.
  - Fields: `kind = remove`, `risk = high`, `default = false`, `admin` from the entry's scope (true for HKLM entries and per-machine MSI, false for HKCU entries and per-user MSI), flag `irreversible`, `os.min = 7601`.
  - Action: handler `UninstallProgram`. It takes the pre-uninstall record (6.6, 8.3.4), runs the composed command (8.3.3), compares, and adds the tier A leftovers as `leftover.<hash>` items.
  - The hash covers the Uninstall key path, its view, DisplayName, DisplayVersion and the uninstaller's file ID. An old `-Include` list cannot uninstall a different program.
  - The window runs one program at a time, after a confirmation that shows the command. `-Run` takes these items by explicit id only and runs only those with a quiet command. Presets and `-Force` never select them.
- **Removal evidence** (8.2) appears in the Leftovers report as a "Removed programs" list: name, date and source. It is read fresh at every `-Analyze` and never stored by Fettle.

### R2. Static catalog items

| Id | Name | Category | Risk | Default | Admin | os.min | What it does | Guardrails |
|---|---|---|---|---|---|---|---|---|
| `sys.fettle.quarantine` | Purge expired program files in quarantine | System cleanup | low | on | per store | 7601 | Deletes `program-root` quarantine entries past their retention | Expired `program-root` entries only, never `data-root` or `installer` entries (7.7); store reuse check first; notice first; journal |
| `sto.installer.orphans` (02) | Unused Windows Installer cache files | Storage & optimization | high | off | yes | 7601 | Quarantines unreferenced top-level `.msi` and `.msp` files, kept until the user purges them | The description quotes Microsoft's warning about manual changes in that folder (5.6); API plus registry union; abort on any error or disagreement; files older than 7 days; never subfolders, `SourceHash`, `$PatchCache$`; servicing gate; never `Win32_Product` |
| `exp.shortcuts.broken` (extended) | Broken shortcuts and empty program groups | Privacy: Explorer & shell | low | off | no (all-users parts need admin) | 7601 | Adds SendTo, Quick Launch, `file:` `.url` files and empty vendor groups; uses 06's resolver | Never Windows' folders or known folders; a vendor group only when no Uninstall entry or AppX package matches; pins report only |
| `task.orphan.<hash>` (phase 4) | Unregister a scheduled task whose program is missing | Same category as the existing `task.*` items | moderate | off | yes | 7601 | Saves the task XML to the journal, then unregisters | Outside `\Microsoft\`; logon type not Password or InteractiveTokenOrPassword; only if 06's open question settles |

**Report-only sections** go in the `-Analyze` "Leftovers report" and in `-Doctor`. They are never items:

- Possible folders, with their evidence;
- orphan profile folders and stale ProfileList entries, with sizes and the supported way to delete;
- AppX registrations, per-SID folders and other leftovers of deleted accounts (5.4);
- `Packages` folders without a package, until the VM test (5.3);
- tier A leftovers that are still in use, with the program and "restart, then run Fettle again" (7.4a);
- services and tasks with missing programs (06);
- security-suite leftovers: protected services, ELAM drivers, minifilters, network filters, WFP objects by provider, and Security Center entries whose program is gone, each with the vendor's removal tool named (5.9);
- security-suite folders, at most Possible (guard 19), and management-agent folders as a count only;
- on a managed PC, a banner that names the signal (guard 18), and the note that data folders are report only there;
- firewall rules for missing programs or uninstalled packages;
- driver packages with no present device, including software components and printer packages (5.12);
- installers in Downloads;
- Package Cache sizes;
- older .NET SDK and runtime patch versions, with a pointer to Installed Apps;
- "Removed programs" from Windows' removal records (8.2), with the age of the oldest record each source still holds;
- named-search results (8.4), as Possible, until the aged-VM gate passes;
- Uninstall entries that "Uninstall with Fettle" will not run, with the reason (8.3.1).

### R3. Engine features

1. **`Get-FettleReferenceIndex`** (6.3). Read-only, cached per run, 60-second budget; "unknown" on failure. Each reference carries "machine-level" and "live or dead" for guard 15.
2. **Quarantine store in SafeFs**: `QuarantineMove`, `QuarantineRestore`, `QuarantinePurge`, sharing the held-folder rename with 05's move-aside. Plus:
   - `Test-FettleStoreSafe`: the reuse check of 7.2, run before every move, restore and purge;
   - `New-FettleProtectedDir` creates missing parents protected too (7.2);
   - the structure walk and checks of 7.6 (extra entries, streams, reparse points, link counts, file IDs);
   - recreation of missing ancestors from recorded SDDL (7.6).
3. **Write-open probe** (`SafeFs.ProbeInUse`): the per-file in-use test of 7.3 step 5. Sharing violation means in use; access denied means cannot tell.
4. **Phantom-path check** (guard 15): the effective rights of non-administrators on the nearest remaining parent, through the same code as `Test-FettleUserWritablePath`.
5. **MSI helper** (02, 18.1.5), extended with component key paths, the registry cross-check, and a read-only table reader for the pre-uninstall record (6.6). A per-product call that fails makes the whole result "cannot tell".
6. **AppX resolver**:
   - families for all users, plus staged and provisioned packages;
   - package names and publisher display names for the "still used" checks;
   - AppContainer mappings for the running user;
   - Windows-created folder names;
   - a manifest reader for unvirtualized locations (5.3).
7. **SID resolver**:
   - this machine's account-domain prefix and the local account database;
   - ProfileList;
   - domain and Entra ID SIDs (`S-1-12-1-...`) count as unknown when offline.
8. **Pre-uninstall record** in `Invoke-FettleWin32`, the `appx` action and "Uninstall with Fettle" (6.6, 8.3.4). Per-user programs are recorded and uninstalled in non-elevated runs only.
9. **Process image sweep**, used as a hint for the index and at move time; never the only in-use test.
10. **Uninstaller runner** (8.3.3), separate from `Invoke-FettleProcess`:
    - `Get-FettleUninstallerType`: MSI by the API, then Burn, Inno Setup, NSIS, InstallShield, Squirrel, Chromium-style, other (8.3.2);
    - `New-FettleUninstallCommand`: the per-type template table. It is the only source of arguments for elevated runs, and the static lint checks it like `FettleCommandAllow`;
    - start through `CreateProcess` with `CREATE_SUSPENDED`, TMP and TEMP set to a protected folder in the run folder, assign to a job object without breakaway limits, then resume;
    - wait until the job is empty and Windows Installer is idle; never kill on timeout without the user's word;
    - the same runner replaces the direct `Invoke-FettleProcess` call in `Invoke-FettleWin32`.
11. **`Get-FettleRemovalEvidence`** (8.2): MsiInstaller 1034 and 11724, AppX deployment events 603, 607, 400 and 472, the `Deprovisioned` key, and, after the VM test, `Win32_ReliabilityRecords`. Read-only, within the 60-second index budget. Each result carries its source and date. Nothing is cached across runs.
12. **`Find-FettleProgramLeftovers`** (8.4): the named search with exact normalized names, the still-used checks and the content rule for keys. Report only until the gate.

### R4. Tiers and defaults

| Tier | Contents | Risk | Default | Conditions |
|---|---|---|---|---|
| A | Certain leftovers, any root, including data that a removed packaged desktop app wrote outside `Packages` | low (per-user), moderate (machine) | off | Pre-uninstall record from `bloat.win32.*`, the `appx` action or "Uninstall with Fettle" (8.3); guards; in use handled by 7.4a |
| B | Likely leftovers in program roots | moderate | off | No live reference; installer marker or dead reference; guards, including guard 15; age gate; in use is a hard stop |
| C | Likely leftovers in data roots | moderate | off | An exact removed-owner match from a removal record (Fettle's journal, MsiInstaller 1034 or 11724, an AppX Remove event; 8.2), or a dead reference into the folder (8.5); "still used" checks, including AppX; guards; in use is a hard stop; kept until the user purges. A named-search hit (8.4) qualifies only after its aged-VM gate passes. |
| D | Windows Installer cache orphans | high | off | 5.6 rules; in use is a hard stop; kept until the user purges |
| Report only | Possible folders; profiles; services; security-suite leftovers (services, drivers, filters, WFP objects, Security Center entries) and suite folders; firewall rules; tasks (until phase 4); unbound drivers; AppX state and other leftovers of deleted accounts; `Packages` folders without a package (until the VM test); tier A entries still in use at level 0; data roots on a managed PC; Downloads; Package Cache; runtimes | n/a | n/a | Shown with the reason |
| Never | Runtimes' folders; WindowsApps and its `Deleted` folder; `ModifiableWindowsApps`; the ClickOnce store; package-manager roots; management-agent folders; AppContainer profiles; `{ProductCode}` folders; `$PatchCache$`; Package Cache; deny roots; other users' profiles | n/a | n/a | Not listed as actions |

Presets never include tiers A to D. `-Force` does not select them, and does not raise tier A's in-use level above 0.

`uninstall.<hash>` items (8.3) are not a tier. They are high risk, irreversible and off. They run one at a time after a confirmation, and presets and `-Force` never select them.

### R5. Guardrails at run time

1. Check the store (7.2) and the candidate again just before the move (7.3, step 1).
2. **In use.** Tiers B to D: in use means not a leftover, at every level of the "Files in use" setting. Tier A: the setting applies as 7.4a describes, only to processes the pre-uninstall record names; level 0 (report) is the default.
3. **In-use test by file, not by path:** the write-open probe on every file (7.3 step 5). Module lists and image paths are hints only.
4. **No phantom paths** (guard 15): never leave a path that a standard user can recreate while a machine-level reference points into it.
5. **Restore integrity** (7.6): structure check, recorded parent permissions, no hostile parents.
6. Caps: 25 entries per run; 100,000 files per entry.
7. Skip the whole feature while the servicing gate is closed.
8. Machine roots require an elevated run. Per-user roots belong to the running user only, never to another profile; their store operations run non-elevated where possible (7.2).
9. A restore point is required for tiers B to D, as 06 requires for its tier 3.
10. No automatic selection, no "fix all", no counts styled as errors.
11. Every quarantine move is journaled before it is reported as done.
12. Settings, state and Installer files are never purged without a listed confirmation (7.7).
13. **Uninstall with Fettle** (8.3):
    - eligibility by scope and elevation (8.3.1); no Windows tools, security suites or management agents;
    - elevated runs: composed arguments only, never the entry's argument text; the uninstaller sits where its type requires and passes `Test-FettleWritableChain`;
    - protected TEMP; job object; no kill on timeout without the user's word;
    - one program at a time, confirmation with the exact command, restore point, journal record;
    - the pre-uninstall record is written before the uninstaller starts; no record, no uninstall.

### R6. Wording

- **Category text:** "Folders that programs you removed left behind. Fettle moves them to its quarantine. You can put program files back for <n> days; after that, a later run deletes them. Settings and saved data stay in the quarantine until you delete them."
- **Data-folder warning:** "This folder may hold the program's settings or saved data. If you reinstall the program later, restore it first."
- **In use (tiers B to D):** "<Folder> is used by <program> (PID <n>), so it is not a leftover."
- **In use (tier A, level 0):** "<Program> was removed, but <process> (PID <n>) is still running from its folder. Restart Windows, then run Fettle again to move the folder."
- **Installer files:** quote Microsoft's warning (5.6), then "Fettle moves these files to its quarantine and keeps them until you delete them. If a program later asks for its installation files, restore them first."
- **What not to say:** never "junk", "error" or "problem". Say "no program uses this folder any more" only when Fettle can show the evidence.
- **Uninstall confirmation:** "Fettle will run <program>'s own uninstaller: <command>. Fettle cannot undo an uninstall. It records what the program has on disk first, so that it can offer what the uninstaller leaves behind." For Squirrel: "This uninstaller closes <program> by itself."
- **Removed programs list:** "Windows recorded these removals. Its records last about <n> days here." Never "history of your activity".
- **Named search:** "Folders and keys named like <program>. A name alone does not show who owns a folder, so Fettle only lists them."

### R7. Changes to REFERENCE.md

- **Section 6:**
  - Keep "deleting files from %WINDIR%\Installer" refused. Note that `sto.installer.orphans` quarantines unreferenced files after an API check (02).
  - Add "Leftover detection by folder names alone".
  - Add "Deleting user profiles, services and firewall rules". These are report only.
  - Add "Removing a security suite's services, drivers, filters, WFP objects or Security Center entry, or running its removal tool". Report only; the report names the tool.
  - Add "Deleting, moving or quarantining management-agent folders (`ccmcache`, `CCM`, `ccmsetup`, `IMECache`, the Intune Management Extension's folders)".
- **Section 10 (Managed PCs):** add MDM registration through `IsDeviceRegisteredWithManagement`, the Intune Management Extension and the Configuration Manager client as signals, note that `Enrollments` subkeys exist on unmanaged PCs, and add guard 18's effect on leftover verdicts (03, 4.12).
- **New subsection** on the leftover feature: the reference model, the guards (including the phantom-path guard), the confidence levels, the quarantine store with its reuse check, restore integrity, retention by class and purge.
- **Section 3 (safety model):** add the quarantine as a reversible action type next to the journal. Add the write-open probe as the in-use test for folder moves.
- **Section 3, "Elevation" row:** add that elevated Fettle never runs an Uninstall entry's argument text. It composes the arguments per installer type, because the HKLM Uninstall keys grant write access to S-1-5-13 (8.3.1). It sets TMP and TEMP for every uninstaller to a protected folder, and it waits for the uninstaller's whole process tree (8.3.3). This applies to the existing `bloat.win32.*` items too.
- **Section 9.7 (files in use):** add that leftovers use the "Files in use" levels only in tier A and only for processes the pre-uninstall record names (7.4a).

### R8. Licensing

- **BCU** is Apache-2.0 (the verifier confirmed the licence through the GitHub API). Fettle cites facts about its rules and copies no code. A name list derived from BCU's needs NOTICE attribution, so prefer Fettle's own baseline list.
- **PatchCleaner** is closed-source freeware. Revo is proprietary. Fettle takes nothing from either beyond documented behavior.
- **winget-cli and Squirrel.Windows** documentation is cited for default paths only. Squirrel.Windows (MIT, `COPYING`, confirmed through the GitHub API) source is also cited for the switches it writes and for what its `--uninstall` does (8.3.2). Fettle ships nothing from either project.
- **NSIS wiki** is a community source, cited for which values installers write. The NSIS manual is cited for command-line switches and error levels.
- **Inno Setup** help pages (jrsoftware.org) are cited for switches and exit-code behavior, facts only.
- **WiX** security advisories on GitHub are cited for facts only.
- **Revenera (InstallShield)** documentation was seen only through a search result (the page returned 403). The fact used is that a silent uninstall needs a recorded response file. Community examples agree.
- **BCU** source is also cited for how it composes Inno Setup quiet strings, recognizes installer types and treats exit codes (8.3.2). These are facts, and Fettle's table is its own.
- **Microsoft documentation and the Inside MSIX blog** are cited for facts only. The one direct quote (5.6) is a single sentence.

### R9. Tests

1. **Python mirror** in `dev/fettle_ref.py`, with shared corpus cases:
   - `normalize_ref_path()`: environment variables, 8.3 names, `\\?\`, trailing separators, case;
   - `ref_covers()`: separator-boundary prefixes, both Program Files trees;
   - `classify_packages_folder()`: families against AppContainer monikers (`cr.sb.*`, `windows_ie_ac_001`, `ActiveSync`);
   - `sid_state()`: local deleted, local live, special, domain, Entra;
   - `msi_orphans()`: union logic, abort on disagreement, extension and subfolder filters, the age rule;
   - `task_action_dead()` and `firewall_rule_dead()`: COM hosts, `@FirewallAPI.dll` groups, PFN against moniker;
   - `leftover_level()`: every row of 6.5, including guards 15 to 17;
   - `quarantine_target()` and `restore_gate()`: occupied path, manifest mismatch, other volume, extra file, unlisted stream, reparse point, changed link count or file ID, hostile parent;
   - `retention_class()`: program-root, data-root and installer entries; `sys.fettle.quarantine` never selects the last two;
   - `task_restorable()`: logon types 1 and 6 refused, all others allowed;
   - `msix_unvirtualized()`: manifests with and without `unvirtualizedResources`, the two `desktop6` flags, `ExcludedDirectories` and `ExcludedKeys`;
   - `signer_matches_publisher()`: the measured pairs from 4.5, including the two mismatches;
   - `uninstaller_type()` and `uninstall_command()`: the 22 entries of u1, one case per row of 8.3.2, and hostile entries (an Inno string with `/LOG="..."`, a `QuietUninstallString` with `& cmd`, an uninstaller outside its type's folder, an `sdbinst` entry). Elevated output must never contain a token from the registry other than the checked uninstaller path;
   - `uninstall_eligible()`: every row of 8.3.1, elevated and not;
   - `named_match()`: the normalization, the 5-character minimum and the u5 results (the 5 exact false hits must be refused by the content rule or guard 4; "Steam" must not match `MSTeams`; "Git" and "7-Zip" must return "too short").
2. **Corpus from this PC's traps:**
   - `ModifiableWindowsApps`, `MSBuild`, `Uninstall Information`;
   - `nodejs` (no InstallLocation), Python per user;
   - `npm` and `pip`, `Adobe\Flash Player\NativeCache`, a portable tool's folders;
   - `%APPDATA%\Claude` and the `Anthropic` Start menu group (an MSIX app with no Uninstall entry);
   - the 8 COM handler actions, with `BgTaskRegistrationMaintenanceTask` as "unknown";
   - the 10 Windows firewall rules and 7 AppContainer PFNs;
   - RID 1000 and its picture placeholder;
   - the `PatchesEx` type-mismatch failure, which must yield "cannot tell";
   - the 34 `Enrollments` subkeys of an unmanaged PC, which must not trip guard 18; an API failure, which must make guard 18 apply (unknown counts as managed);
   - Windows' protected services and `wesp` at altitude 329500, which must never be reported as a suite's leftovers (5.9);
   - fake folders named `Malwarebytes`, `AVAST Software` and `ccmcache` under a scratch root, which guard 19 must lower to Possible or exclude;
   - the `Google\Chrome`, `Mozilla`, `Opera Software\Opera Stable` and `Vivaldi` keys that hold only other vendors' `NativeMessagingHosts` (8.4);
   - the Copilot case: an AppX Remove event for `Microsoft.Copilot` while a desktop Copilot is installed, so that `%LOCALAPPDATA%\Microsoft\Copilot` stays "still used" (8.2).
3. **Mutation tests:**
   - drop the WinSxS hard-link guard;
   - treat "unknown" as "missing";
   - match names fuzzily;
   - skip the write-open probe and rely on the image sweep;
   - drop guard 15;
   - let `sys.fettle.quarantine` purge data-root entries;
   - skip the store reuse check;
   - pass the registry's argument text to an elevated uninstaller;
   - wait for the direct process instead of the job;
   - start the uninstaller without the TEMP override;
   - let a named-search hit reach tier C before the gate.

   Each mutation must make the corpus or `-SelfTest` fail.
4. **Static lint:**
   - leftover and orphan items are `default: false`;
   - no `Win32_Product` anywhere in `Fettle.ps1`;
   - the quarantine handler uses only SafeFs calls, never `Remove-Item` or `Move-Item`;
   - every report-only class has no action path;
   - `New-FettleProtectedDir` has no plain `CreateDirectory` for a parent;
   - every argument in `New-FettleUninstallCommand`'s templates is a literal or a checked placeholder (product code, uninstaller path, install folder).
5. **`-SelfTest`**, on fixtures it builds in its own temp folder:
   - a folder with a file held open, a running copy of a small EXE, and a process whose current directory is inside; expect: refused, refused by the write-open probe, refused;
   - a DLL loaded as an image resource (`LoadLibraryEx` flag 0x20) and as a plain data file (flag 0x2) by a child process; expect: the first refused by the probe although it is in no module list, the second movable [MEASURED: x4];
   - a running EXE renamed by the test: expect the image sweep to report the old path and the probe to still refuse [MEASURED: x4];
   - a clean folder: move, verify, change one byte in the store copy, expect restore refused, put the byte back, expect restore to succeed;
   - the same folder after adding a file, an alternate data stream, a junction, and a new hard link to a file in the store: each one must make the restore refuse;
   - a file in the store opened by its file ID from a non-elevated child: expect the final path to be readable, which shows the random name is not a boundary and the restore checks must catch what follows;
   - a store folder created first by a non-elevated child (squatting): expect the reuse check to stop the feature;
   - a fake machine-level reference (a fixture registry value read only by the test resolver) into a folder whose parent lets Users create folders: expect guard 15 to refuse;
   - the uninstaller runner on a fixture that starts a grandchild and exits (xu1): expect the runner to return only after the grandchild ends, and the grandchild to report the protected TEMP folder from `GetTempPath`.

   It must also compare the MSI component paths from the API and from the registry on the running machine, and treat a failed `MsiEnumPatchesEx` as "cannot tell".
6. **VM scenarios** on Windows 7 SP1, 10 22H2, 11 24H2 and 25H2, and the current Insider build:
   - **Clean install:** expect 0 offers in tiers A to D.
   - **Install and uninstall a fixed set of programs:** an Inno Setup app, an NSIS app, an MSI app with a patch, a Burn bundle, a per-user Electron app, a Squirrel app, a Store app, and an MSIX packaged desktop app that writes unvirtualized data. Compare the offers with a hand-checked list.
   - **An uninstaller that leaves its service running** (marked for deletion): expect tier A to report "restart, then run Fettle again" at level 0, and the entry to move on the run after the restart.
   - **Tier A level 2 (quarantine at restart):** test whether a delayed rename moves a non-empty folder; enable the level only if it does.
   - **Create and delete a local account.** Expect report entries only.
   - **Remove a Store app.** Expect its `Packages` data gone for a plain UWP app, and data outside `Packages` left behind by a packaged desktop app whose manifest disables virtualization (5.3). Also test `-PreserveApplicationData` and an archived app.
   - **Read `LastUseTime` of an unloaded profile** after a logoff, to settle 4.3.
   - **Windows 7:** expect every AppX, `ScheduledTasks` and `NetSecurity` path gated off, and the COM and registry fallbacks to give the same answers as on Windows 10 for tasks and firewall rules.
   - **Uninstall with Fettle**, for each type in 8.3.2, quiet and interactive, elevated and not: the record, the job wait, the TEMP override (including across a UAC prompt in a non-elevated run), exit codes, a restart case (3010), a cancelled uninstall (1602, NSIS 1), and the after-compare against a hand-checked list.
   - **Retention of removal records:** remove an MSI app, an Inno app and a Store app, then read the Application log, the AppX deployment log and `Win32_ReliabilityRecords` weekly until each record is gone. Also clear the logs with `log.eventlogs` and check whether the Reliability records survive.
   - **Aged-VM gate for the named search (8.4):** an image with at least 40 programs installed and 20 removed over at least six months of use. Search 50 removed and 50 never-installed names. Pass: 0 surviving hits for never-installed names, and 0 hits inside a folder or key that an installed program uses. Record recall on the removed names too.
   - **`Installer\Folders` and `UserData` after an uninstall:** whether their values for the product go away; decide whether they can serve as removal evidence (8.2).

### R10. Phasing

1. **Phase 1, report only:** the reference index, the guards, the confidence levels and the report sections. No moves. Also the "Removed programs" list (8.2) and the named search as report only (8.4).
2. **Phase 2:**
   - the quarantine store with its reuse check, restore integrity, `-Restore` and `sys.fettle.quarantine`;
   - the write-open probe and guard 15;
   - the pre-uninstall record and tier A, with in-use levels 0, 1 and 5 (7.4a);
   - the uninstaller runner (job object, protected TEMP, composed commands) for the existing `bloat.win32.*` items, then "Uninstall with Fettle" for MSI, Inno Setup and Burn entries; NSIS, InstallShield and Squirrel after their VM scenarios pass;
   - the `exp.shortcuts.broken` extensions.
3. **Phase 3:** tier B and `sto.installer.orphans` (tier D), after the VM baselines show 0 offers on clean installs. Tier A level 2 (quarantine at restart), only after the VM test of delayed folder renames.
4. **Phase 4:** tier C, including AppX Remove events and dead references as evidence (8.5), and, if 06 agrees, `task.orphan.<hash>`. `Packages` folders move from report-only to tier C only if the VM tests in R9 show that Windows leaves them behind. Named-search hits reach tier C, and their keys 06's tier 2, only after the aged-VM gate passes.

## Open questions

1. Event logs as history: mostly answered (6.6, 8.2). MsiInstaller 1033 and 1034 and the plus-10,000 rule are documented; the Application log is 20 MB and circular. AppX deployment events do record removals with the full package name and the user SID (603, 607, 400, 472); the 5 MB log was full after three days and keeps about 10 to 13 quiet days [MEASURED: u3]. Still open: how long aged, busy PCs keep both logs; how long `Win32_ReliabilityRecords` keeps removals, and whether it survives `log.eventlogs` (R9).
2. Windows 11 app archiving: the policy and its default are documented (5.3). Whether an archived app keeps its `Packages` data and its registration is reported only by community sources. To verify in a VM.
3. Candidates on other volumes: should Fettle create a protected store at that volume's root (refusing if one already exists with a non-admin owner), or keep them report-only?
4. Retention is now set by class (7.7). Is 30 days right for program roots, and should "until I purge" entries get a reminder in `-Doctor` after some months?
5. Should elevated runs load other users' hives, read-only, to see their references? That needs `SeRestorePrivilege` and touches hive files. The current proposal is no, with lower confidence instead (guard 11).
6. What does a whole-registry string search cost in Windows PowerShell 5.1 on a typical PC? To measure in phase 1 before it becomes part of the index.
7. Does Windows ever clean `%PROGRAMDATA%\Packages\<family>\<SID>` folders and AppX registrations of deleted accounts by itself, for example in maintenance? The RID 1000 state on the test PC suggests it does not, at least within three days. Microsoft documents `CleanupPackageForUserAsync` for deleted accounts, but not whether Windows calls it on its own.
8. Does deleting a taskbar pin's `.lnk` remove the pin? If not, pins stay report-only for good.
9. How common are per-user-unmanaged, advertised-only MSI products, the API's blind spot, on real PCs? The registry union covers them, but a count would size the risk.
10. Entra ID-joined devices: what is the right offline rule for `S-1-12-1-...` profiles, beyond "unknown"?
11. Does a `MOVEFILE_DELAY_UNTIL_REBOOT` rename move a non-empty folder? Microsoft documents only that restart deletes need empty folders. Tier A level 2 (7.4a) depends on the answer. The earlier question, whether "in use" may ever be overridden for leftovers, is settled: the user wants the opt-in, and 7.4a designs it for tier A only.
12. Should `USO_UxBroker`'s missing program and the disabled Windows firewall rules be hidden from the report as Windows-owned (as 06 does), or shown as information?
13. Phantom paths (guard 15): refuse the move, or leave an admin-only placeholder folder at the original path and remove it on restore? The placeholder keeps more leftovers movable, but adds a folder to a place the user asked to clean. Refusal is the phase 2 default.
14. Could Fettle lock a quarantined user-writable tree by setting an admin-only DACL on the moved entry (recorded and restored with it), instead of relying on hashes and the structure check? That changes files' permissions, which the restore must put back exactly.
15. Signer matching (guard 16): which normalization (case, punctuation, legal suffixes such as "Inc.", "Ltd", "Foundation") keeps false matches low? Measured mismatches (Git, Node.js) show it can only ever be a "still used" signal.
16. Default roots of Scoop, Chocolatey, Steam and Oculus are taken from the tools' own defaults, not verified here [ASSUMPTION]. To check on a VM with each tool installed, including moved libraries.
17. `LastUseTime` of unloaded profiles: the test PC showed "now" for loaded profiles only. To measure after a logoff on a VM.
18. Why did 11 framework package versions stay staged on the test PC with no dependent package visible? Microsoft's blog says destaging is not always immediate; the strong reference that keeps them is not known [ASSUMPTION].
19. `BgTaskRegistrationMaintenanceTask` points at a CLSID with no registry key on this build. Is that handled by a server that registers at run time, or is it a dead Windows task? Report-only either way.
20. Per-user MSI products of deleted accounts: their cached packages stay referenced in `Installer\UserData\<SID>`. Should they count as referenced (safe, the current rule) or as orphans of a dead SID? The safe rule stands until a VM test shows what Windows Installer does with them.
21. `Remove-AppxPackage -PreserveApplicationData`: the cmdlet page restricts it to loose-file (development) registrations, while the MSIX team's blog describes it more generally. Which applies to Store-installed packages? To test in a VM.
22. Security suites: what does each common suite (Norton, McAfee, Kaspersky, Bitdefender, ESET, Avast, AVG, Malwarebytes) leave after a normal uninstall, and after its removal tool? Record services and their `LaunchProtected` values, ELAM and filter drivers, WFP objects by provider, adapter bindings, Security Center entries and folders, on VMs. Guard 19 keeps suite folders at Possible until then.
23. Does a persistent WFP filter left by a removed suite really block traffic once its callout driver is gone, or do vendors mark such filters so that they fail open? The "Block" default is documented; vendor practice is not.
24. Can a protected (`LaunchProtected` = 3) service whose image was deleted still block anything, or is it only a dead registry entry until the vendor's tool or Safe Mode removes it?
25. Managed PCs (guard 18): should a managed PC hide the leftover feature entirely instead of lowering confidence? Organizations that use Configuration Manager or Intune may not want a local tool to move program folders at all.
26. S-1-5-13 (Terminal Server User) has write access to every HKLM Uninstall key on the test PC (8.3.1). Does a Remote Desktop session on a Windows client, with `TerminalServerMode` 0, get this SID in its token? If it does, any user who can sign in through Remote Desktop can rewrite every Uninstall entry, and today's `Invoke-FettleWin32` runs those strings elevated. To test on a VM with a second, standard account signing in through Remote Desktop. 8.3 removes the dependency either way.
27. Does a TMP and TEMP override reach an uninstaller that elevates itself through UAC from a non-elevated run? The elevated process is created by the AppInfo service, not by Fettle [ASSUMPTION: the environment may not carry over]. If it does not, non-elevated runs fall back to the user's TEMP, which is the user's own risk only.
28. Chromium-style uninstallers: is a switch allow-list (8.3.2) safe and stable enough, or should Fettle only open Settings > Apps for them? Copilot's switches on the test PC were `--uninstall --mscopilot` plus channel and logging switches [MEASURED: u1].
29. Should Fettle read its own `.evtx` archives from earlier `log.eventlogs` runs as removal evidence? They are Fettle's files, but the user cleared the logs on purpose. The current proposal is no (8.2).
30. Dead references as tier C evidence for data roots (8.5): how often does an aged PC have a dead Run value or shortcut into a data folder whose owner is still installed, for example after an update moved the program? To count on the aged VM before phase 4.
31. The shim database Uninstall entry ("Microsoft Windows Application Compatibility Fix Database", `sdbinst -u`) appeared on the test PC after 06's probe; its `InstalledSDB` record dates from setup day. What installed it? Report only either way (06, 7.25).

## Sources

Microsoft documentation:

1. https://learn.microsoft.com/en-us/windows/win32/api/msi/nf-msi-msienumproductsexw
2. https://learn.microsoft.com/en-us/windows/win32/api/msi/nf-msi-msienumpatchesexw
3. https://learn.microsoft.com/en-us/windows/win32/api/msi/nf-msi-msigetproductinfoexw (via 02)
4. https://learn.microsoft.com/en-us/windows/win32/api/msi/nf-msi-msienumcomponentsexw
5. https://learn.microsoft.com/en-us/windows/win32/api/msi/nf-msi-msigetcomponentpathexw
6. https://learn.microsoft.com/en-us/windows/win32/msi/uninstall-registry-key
7. https://learn.microsoft.com/en-us/troubleshoot/windows-server/admin-development/windows-installer-reconfigured-all-applications
8. https://learn.microsoft.com/en-us/troubleshoot/sql/database-engine/install/windows/restore-missing-windows-installer-cache-files (the first version cited an older URL that now redirects)
9. https://devblogs.microsoft.com/setup/the-patch-cache-and-freeing-space/ (via 02)
10. https://learn.microsoft.com/en-us/archive/blogs/sqlserverfaq/do-not-delete-files-from-the-windows-installer-folder (via 02)
11. https://devblogs.microsoft.com/setup/packaging-caching-in-burn/
12. https://learn.microsoft.com/en-us/windows/apps/develop/data/store-and-retrieve-app-data
13. https://learn.microsoft.com/en-us/uwp/api/windows.management.deployment.packagemanager.cleanuppackageforuserasync
14. https://learn.microsoft.com/en-us/windows/win32/api/userenv/nf-userenv-createappcontainerprofile
15. https://learn.microsoft.com/en-us/windows/win32/api/userenv/nf-userenv-deleteappcontainerprofile
16. https://learn.microsoft.com/en-us/windows/win32/api/userenv/nf-userenv-deleteprofilew
17. https://learn.microsoft.com/en-us/troubleshoot/windows-server/user-profiles-and-logon/delete-user-profile
18. https://learn.microsoft.com/en-us/previous-versions/windows/desktop/legacy/ee886409(v=vs.85) (`Win32_UserProfile`)
19. https://learn.microsoft.com/en-us/troubleshoot/windows-server/support-tools/scripts-retrieve-profile-age-delete-aged-copies
20. https://learn.microsoft.com/en-us/windows/client-management/mdm/policy-csp-admx-userprofiles
21. https://learn.microsoft.com/en-us/powershell/module/scheduledtasks/export-scheduledtask
22. https://learn.microsoft.com/en-us/powershell/module/scheduledtasks/register-scheduledtask
23. https://learn.microsoft.com/en-us/windows/win32/api/winsvc/nf-winsvc-deleteservice
24. https://learn.microsoft.com/en-us/windows/security/operating-system-security/network-security/windows-firewall/rules
25. https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist
26. https://learn.microsoft.com/en-us/dotnet/core/install/remove-runtime-sdk-versions
27. https://learn.microsoft.com/en-us/dotnet/framework/install/troubleshoot-blocked-installations-and-uninstallations
28. https://learn.microsoft.com/en-us/previous-versions/windows/it-pro/windows-10/security/threat-protection/security-policy-settings/bypass-traverse-checking
29. https://learn.microsoft.com/windows-hardware/drivers/devtest/pnputil-command-syntax
30. https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-movefileexw (via 02)
31. https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/ntifs/ns-ntifs-_file_rename_information (via 05)
32. https://learn.microsoft.com/en-us/windows/win32/api/winbase/ns-winbase-file_rename_info (via 05)

Added in the revision:

33. https://learn.microsoft.com/en-us/windows/msix/desktop/flexible-virtualization
34. https://learn.microsoft.com/en-us/uwp/schemas/appxpackage/uapmanifestschema/element-desktop6-mutablepackagedirectories
35. https://learn.microsoft.com/en-us/powershell/module/appx/remove-appxpackage
36. https://devblogs.microsoft.com/insidemsix/msix-package-lifetime/ (Microsoft blog, MSIX team)
37. https://devblogs.microsoft.com/insidemsix/remove-is-not-uninstall/ (Microsoft blog, MSIX team)
38. https://devblogs.microsoft.com/insidemsix/preserveapplicationdata-msix-package-removal/ (Microsoft blog, MSIX team)
39. https://learn.microsoft.com/en-us/windows/client-management/mdm/policy-csp-applicationmanagement (`AllowAutomaticAppArchiving`)
40. https://learn.microsoft.com/en-us/windows/win32/msi/event-logging
41. https://learn.microsoft.com/en-us/windows/win32/taskschd/principal-logontype
42. https://learn.microsoft.com/en-us/troubleshoot/developer/dotnet/framework/installation/clickonce-application-fails-update (ClickOnce store path)

Other tools and community sources (facts only; licences stated):

43. https://github.com/Klocman/Bulk-Crap-Uninstaller (Apache-2.0). Files read: `source/UninstallTools/Junk/Confidence/ConfidenceRecords.cs`, `source/UninstallTools/Junk/Confidence/ConfidenceLevel.cs`, `source/UninstallTools/Junk/Confidence/ConfidenceCollection.cs`, `source/UninstallTools/Junk/Confidence/ConfidenceGenerators.cs`, `source/UninstallTools/Junk/ProgramFilesOrphans.cs`, `source/UninstallTools/Junk/Finders/Drive/CommonDriveJunkScanner.cs`, `source/UninstallTools/UninstallToolsGlobalConfig.cs`.
44. https://www.homedev.com.au/free/patchcleaner (PatchCleaner, freeware, closed source)
45. https://www.revouninstaller.com/online-manual/uninstaller/ (Revo Uninstaller, proprietary)
46. https://github.com/microsoft/winget-cli/blob/master/doc/Settings.md (winget-cli, MIT; default portable roots)
47. https://github.com/Squirrel/Squirrel.Windows/blob/develop/docs/using/install-process.md (Squirrel.Windows, MIT; install layout)
48. https://nsis.sourceforge.io/Add_uninstall_information_to_Add/Remove_Programs (community wiki; Uninstall values that installers write)
49. https://www.windowscentral.com/how-enable-or-disable-archive-apps-windows-11 (community; app archiving behavior)

Added for security suites, peripherals and managed PCs (5.9, 5.12, guards 18 and 19):

50. https://learn.microsoft.com/en-us/windows/win32/services/protecting-anti-malware-services-
51. https://learn.microsoft.com/en-us/windows-hardware/drivers/ifs/load-order-groups-and-altitudes-for-minifilter-drivers
52. https://learn.microsoft.com/en-us/windows-hardware/drivers/ifs/allocated-altitudes
53. https://learn.microsoft.com/en-us/windows/win32/fwp/basic-operation
54. https://learn.microsoft.com/en-us/defender-endpoint/microsoft-defender-antivirus-compatibility
55. https://learn.microsoft.com/en-us/windows-hardware/drivers/install/using-a-component-inf-file
56. https://learn.microsoft.com/en-us/windows/win32/printdocs/deleteprinterdriverpackage
57. https://learn.microsoft.com/en-us/intune/configmgr/core/clients/manage/configure-client-cache
58. https://learn.microsoft.com/en-us/intune/device-management/tools/management-extension-windows
59. https://learn.microsoft.com/en-us/answers/questions/5703983/uninstalled-antivirus-still-shows-in-windows-secur (Microsoft Q&A, community)
60. https://learn.microsoft.com/en-us/answers/questions/4225027/nahimic-companion-keeps-reinstalling (Microsoft Q&A, community)

Vendor removal tools, quarantine paths and the MDM detection API are cited in `03-app-caches-everyday.md` (S62 to S81, C22 to C29).

Added for removals before Fettle and "Uninstall with Fettle" (section 8):

61. https://learn.microsoft.com/en-us/windows/win32/msi/command-line-options
62. https://learn.microsoft.com/en-us/windows/win32/msi/error-codes
63. https://learn.microsoft.com/en-us/windows/win32/procthread/job-objects
64. https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-gettemppathw
65. https://learn.microsoft.com/en-us/windows-server/identity/ad-ds/manage/understand-security-identifiers (S-1-5-13)
66. https://learn.microsoft.com/en-us/windows/application-management/remove-provisioned-apps-during-update (`Deprovisioned` key)
67. https://learn.microsoft.com/en-us/previous-versions/windows/desktop/racwmiprov/win32-reliabilityrecords
68. https://jrsoftware.org/ishelp/topic_uninstcmdline.htm (Inno Setup uninstaller switches)
69. https://jrsoftware.org/ishelp/topic_uninstexitcodes.htm (Inno Setup uninstaller exit codes and the copy in TEMP)
70. https://nsis.sourceforge.io/Docs/Chapter3.html (NSIS `/S` and `_?=`; zlib/libpng licence)
71. https://nsis.sourceforge.io/Docs/AppendixD.html (NSIS error levels)
72. https://github.com/wixtoolset/issues/security/advisories/GHSA-7wh2-wxc7-9ph5 (CVE-2024-24810)
73. https://github.com/wixtoolset/issues/security/advisories/GHSA-rf39-3f98-xr7r (CVE-2024-29187)
74. https://github.com/Squirrel/Squirrel.Windows (MIT). Files read: `src/Update/StartupOption.cs`, `src/Update/Program.cs`, `src/Squirrel/UpdateManager.cs`, `src/Squirrel/UpdateManager.InstallHelpers.cs`
75. https://github.com/Klocman/Bulk-Crap-Uninstaller (Apache-2.0), further files read: `source/UninstallTools/Factory/InfoAdders/UninstallerTypeAdder.cs`, `InnoSetupQuietUninstallStringGenerator.cs`, `NsisQuietUninstallStringGenerator.cs`, `source/UninstallTools/Uninstaller/BulkUninstallEntry.cs`, `source/UninstallTools/Junk/Confidence/ConfidenceGenerators.cs`
76. https://docs.revenera.com/installshield/helplibrary/SilentUninstall.htm (Revenera, proprietary documentation; returned 403, seen through a search result)
77. https://www.nuget.org/packages/ClickOnceUninstaller/1.0.0 (community; ClickOnce uninstall always shows the maintenance dialog)

Related Fettle research: `02-windows-junk.md`, `03-app-caches-everyday.md`, `05-files-in-use.md`, `06-registry-orphans.md`.
