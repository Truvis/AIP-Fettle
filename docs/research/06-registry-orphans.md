# Finding and removing abandoned registry entries

Research note for Fettle (Windows PowerShell 5.1, Windows 7 SP1 to Windows 11). It covers how to find registry entries that point at things that no longer exist, which of them are worth removing, and how to remove them without the failure modes that gave "registry cleaners" their reputation. The user has decided Fettle should offer this as an opt-in feature; this note does not argue that decision again. It works out how to do it safely and says plainly where the risks are.

All measurements come from one test PC: Windows 11 Enterprise, build 26300, x64, installed three days before the probes, with a few developer tools (Git, GitHub CLI, Python, Node.js, PowerShell 7, WSL) and one desktop app. Every probe was read-only. Paths are written with environment variables.

Revision note: an adversarial review re-checked most measurements on the same PC. It found one false positive in the careful resolver (section 6.3), a wrong ownership rule (5.3), gaps in Fettle's existing registry guards (9.1), and missing categories. This version corrects them and adds a follow-up probe (6.5).

## Summary

- Add an opt-in category, "Abandoned registry entries". Every item is off by default. `-Analyze` lists each candidate with the missing target and the reason, and nothing is pre-selected.
- Call a target "missing" only when every way Windows could read the entry fails with file-not-found or path-not-found on a judged local volume. Anything else is "cannot tell" and is never offered. Network, WebDAV and UNC paths are never probed at all, because the probe itself can leak credentials or hang. On the test PC a naive checker reported 665 missing targets in nine categories; the careful resolver reported 8 (section 6.3). A ninth "careful" hit was itself a false positive and led to a new rule (rundll32 and regsvr32 modules without an extension get `.dll`, as LoadLibrary does).
- Never touch entries that Windows owns. Key ownership alone does not decide it: inbox components under Program Files have SYSTEM-owned keys, and Windows event publishers have Administrators-owned keys. Section 5.3 combines the key owner, the target folder, a list of Windows folders under Program Files and clean-install baselines. On the test PC 74 of the 88 careful candidates were Windows' own leftovers of removed or on-demand features.
- Offer third-party orphans in three tiers: inert caches (MUICache, Compatibility Assistant store, compatibility layers), broken launch points (Run values, App Paths, Uninstall entries, open commands, Active Setup stubs) and COM or shell registrations, which are removed as whole groups. Rate them low to moderate. Delete values with the per-value `regvalue` mechanism, back up keys with an export, refuse to run without a backup, and check the target again just before deleting.
- Mark dangling registrations whose missing target lies in a folder a standard user can create (a missing `%SystemDrive%\Vendor\` or `%PROGRAMDATA%\Vendor\` folder). These "plantable" entries are the one kind with a benefit beyond tidiness: removing the dead entry closes a file-plant hijack. Fettle only removes the dead entry. It does not audit live registrations, change ACLs or harden settings; that is a different tool's job (Palisade).
- Never offer entries that belong to security subsystems, even when dead: AMSI providers, credential providers, crypto SIP and trust providers, shim databases, codecs in `Drivers32`, Group Policy extensions, IFEO, Winlogon, AppInit and Defender. Changing them is security configuration, which is not Fettle's job.
- Promise no speed. The orphans are a few kilobytes in hives of more than 100 MB. Microsoft withdrew KB 2563254 between May and August 2026, but its warnings still describe the risk, and Microsoft's unwanted-software criteria name exaggerated registry claims as a mark of unwanted software. The UI shows a neutral list, never an "errors found" score.
- Keep report-only: services, drivers, scheduled tasks (the existing `task.*` disable items remain), firewall rules, event log sources and manifest event publishers, SharedDLLs, Windows Installer registration, AppID keys, TypeLib and Interface entries on their own, and the Explorer Approved list. Keep forbidden: the security subsystems above and anything under `HKLM\SYSTEM`, with one narrow exception for the machine `Path` value (next point).
- Dead PATH folders are abandoned entries too (7.35). Remove only segments of the machine or user `Path` value that name a missing folder on a judged local volume, keep every other character and the value kind, journal the whole value, and broadcast `WM_SETTINGCHANGE` once. Expand variables the way Windows builds the environment, not the way Fettle's own process sees them; per-user variables in the machine value, undefined variables, quoted, relative, network and removable segments are "cannot tell". A dead machine segment whose folder a standard user can create (at the drive root or in %PROGRAMDATA%) is plantable for every process, SYSTEM services and elevated programs included. Start report-only. The test PC had 16 segments and none dead; an aged PC was not measured.
- Fix Fettle's existing registry code before any delete path ships. Today the key guard allows whole trees such as `HKLM\SOFTWARE\Classes\CLSID`, any `HKCR` or `HKU` path and the WOW6432Node class links; `regkey` "values" mode skips the value deny list; and `-NoRegistryBackup` silently turns the backup off (section 9).
- Do not hunt leftover vendor keys machine-wide: all 22 name-based hits on the test PC were false positives, and a second run reproduced the 22. Leftover keys are found from the uninstalled program outward, in the uninstall-leftovers feature (`07-uninstall-leftovers.md`).

## 1. Scope and terms

| Term | Meaning in this note | Can Fettle decide it? |
|---|---|---|
| Dangling reference | A value whose data names a file, folder, CLSID or ProgID that does not exist. Example: an App Paths entry for a deleted EXE. | Yes, with the resolver in section 5. |
| Unreferenced registration | A key nothing points at, such as a CLSID no installed program uses. Programs create COM objects from GUIDs compiled into their code, so the registry alone cannot show that a CLSID is unused. | No. Not offered. |
| Leftover data | Settings a program left behind after its uninstall, such as `HKCU\Software\Vendor\App`. The key is not dangling; it is just unowned. | Only from the uninstalled program outward (`07-uninstall-leftovers.md`). |
| Orphan group | All keys and values that belong to one dead registration: a CLSID with its ProgIDs, AppID, Interface and TypeLib keys and the shell lists that name it. | Yes, when every member is dangling. |
| Windows-owned | Written by Windows setup or servicing. Decided from several signals: a TrustedInstaller key owner, a target under %WINDIR% or a Windows folder under Program Files, a SYSTEM-owned key with no third-party evidence, or a key that a clean install also has. | Yes, conservatively (section 5.3). |
| Plantable | The missing target's nearest existing folder lets non-administrators create files or folders, so someone could put a program where the dead entry points. | Yes, from the folder ACL, with Fettle's existing ACL code (section 5.4). |

Boundary with Palisade: this feature deletes dead entries. It does not judge whether a live registration is malicious, does not change permissions, policies or security settings, does not audit live PATH folders, and does not monitor anything. The plantable flag only decides how prominently Fettle shows an orphan it would offer anyway. Registrations that belong to security subsystems (AMSI, credential providers, crypto providers, shims) are never offered even when dead, because removing them changes security configuration (section 7.25).

## 2. What Microsoft says

### 2.1 KB 2563254, the registry cleaner policy (withdrawn in 2026)

KB 2563254, "Microsoft support policy for the use of registry cleaning utilities", said that Microsoft does not support registry cleaners, that cleaners can cause problems that need a reinstall of Windows, that such problems may not be repairable, and that free cleaners may carry spyware, adware or viruses. It told users to change only values they understand, and to back up the registry and create a restore point first [VERIFIED: https://web.archive.org/web/20260529043720/https://support.microsoft.com/en-us/topic/microsoft-support-policy-for-the-use-of-registry-cleaning-utilities-0485f4df-9520-3691-2461-7b0fd54e8b3a]. Its "Applies to" list named Windows XP Home and Professional, Windows Vista (Enterprise, Home Basic, Ultimate), Windows 7 editions, Windows 8.1 and Windows 10. Windows 8 and Windows 11 were not listed, although the body linked a Windows 8 backup article [VERIFIED: same archived copy].

The article is gone. The Wayback Machine has fourteen captures with status 200 in 2026, the last on 29 May 2026, and only 301 redirects from 18 August 2026 on [VERIFIED: https://web.archive.org/cdx/search/cdx?url=support.microsoft.com/en-us/topic/microsoft-support-policy-for-the-use-of-registry-cleaning-utilities-0485f4df-9520-3691-2461-7b0fd54e8b3a&from=2026&fl=timestamp,statuscode]. Today `https://support.microsoft.com/kb/2563254` redirects through `/en-US/help/2563254` to the topic URL and on to the generic Windows help page [MEASURED: test PC, build 26300, Invoke-WebRequest -MaximumRedirection 0 on the KB URL]. No replacement statement was found. Every product in its "Applies to" list was out of support when it was withdrawn (Windows 10 support ended on 14 October 2025), so it was probably retired with other old articles rather than reversed [INFERENCE: timing and Applies-to list; no statement from Microsoft].

What this means for Fettle:

- The withdrawal is not an endorsement. The failure modes the article describes are real, and section 4 shows them on the test PC [INFERENCE: the article was retired without a successor; nothing in it was contradicted].
- REFERENCE.md section 6 cites the old URL, which now lands on an unrelated page. Cite the archived copy instead.
- The article's advice (change only what you understand, back up first, create a restore point) is the minimum bar for this feature. Section "Recommendations" goes further: per-entry selection, a reason for each entry, a key export plus an ACL record, and a restore point.

### 2.2 Microsoft's unwanted-software criteria

Under "Unwanted software", in the "Lack of choice" section, Microsoft's criteria say such software might display exaggerated claims about the device's health, make misleading or inaccurate claims about files, registry entries or other items, or display claims in an alarming way and then require payment or action [VERIFIED: https://learn.microsoft.com/en-us/defender-xdr/criteria, updated 2026-12-05]. A separate "Tampering software" section lists unauthorized registry changes that affect the device's security posture [VERIFIED: same page].

Consequences for Fettle's UI: no "N registry errors found" banner, no health score, no red counts for ordinary orphans, no claim of speed, and no automatic selection. The report says what an entry is, what it points at, and why Fettle thinks it is dead. The page bans misleading, exaggerated or alarming claims, not neutral counts; showing no error-style count at all is Fettle's own stricter choice [INFERENCE].

### 2.3 Microsoft's own fixers are narrow and product-specific

- Microsoft's page on programs that cannot be installed or removed has separate Windows 11 and Windows 10 sections. For Windows 11 it recommends restarting, Settings > Apps > Installed apps > Advanced options > Repair or Reset, uninstalling from Settings, the troubleshooters Windows itself suggests, contacting the publisher, and Reset this PC. Only the Windows 10 section offers the Program Install and Uninstall troubleshooter download (`MicrosoftProgram_Install_and_Uninstall.meta.diagcab`), which repairs corrupt registry keys on 64-bit systems, corrupt keys that control update data, and problems that block a complete uninstall, for a product the user picks [VERIFIED: https://support.microsoft.com/en-us/windows/fix-problems-that-block-programs-from-being-installed-or-removed-cca7d1b6-65a9-3d98-426b-e9f927e1eb4d]. The `.diagcab` needs the Microsoft Support Diagnostic Tool, which Microsoft is retiring [VERIFIED: https://support.microsoft.com/en-us/windows/deprecation-of-microsoft-support-diagnostic-tool-msdt-and-msdt-troubleshooters-0c5ac9a2-1600-4539-b9d0-069e71f9040a]. On the test PC `%WINDIR%\System32\msdt.exe` still exists and `.diagcab` still maps to `Diagnostic.Cabinet` [MEASURED: test PC, build 26300, Test-Path on msdt.exe and the default value of HKCR\.diagcab]. Windows 10 is out of support, so Fettle's pointer on Windows 11 is Settings (Repair, Reset, Uninstall) and the vendor's removal tool; it mentions the `.diagcab` only on Windows 10 or where `msdt.exe` exists.
- The older Windows Installer CleanUp Utility was a front end to `msizap.exe`. It removed a product's Windows Installer registration, but not the program's own files and registry settings, and the product then vanished from Add/Remove Programs [VERIFIED: https://learn.microsoft.com/en-us/previous-versions/technet-magazine/cc671182(v=msdn.10), a TechNet Magazine column by an outside consultant, published by Microsoft]. Microsoft's setup team warned that MSIZap is not an uninstaller, can leave a machine corrupted, and is a last resort [VERIFIED: https://devblogs.microsoft.com/setup/?p=1083]. The utility was pulled from the Download Center in 2010 after it damaged other installations [community: https://answers.microsoft.com/en-us/windows/forum/all/the-microsoft-installer-cleanup-utility-has-been/0a43b78b-0176-455c-9f9e-cee6136eec57].

Lesson: even Microsoft's sanctioned registry repair works on one product the user names. Fettle's design follows that shape: one entry or one group at a time, with a reason, never "fix all".

### 2.4 Packaged apps mostly clean up after themselves

MSIX packages keep their registry in a `registry.dat` file that Windows merges into a virtual view; per-user writes go to a per-package location, and uninstalling the package removes both. Microsoft notes that classic uninstallers cannot reach the HKCU of users who are logged off, because those hives are not loaded [VERIFIED: https://learn.microsoft.com/en-us/windows/msix/desktop/desktop-to-uwp-behind-the-scenes].

There is an exception. A packaged app that declares the `unvirtualizedResources` restricted capability with `RegistryWriteVirtualization` disabled (Windows 10 1903 and later), or that lists excluded keys under Windows 11 flexible virtualization, writes to the real HKCU. Microsoft says those writes "are not cleaned up on app uninstall" [VERIFIED: https://learn.microsoft.com/en-us/windows/msix/desktop/flexible-virtualization]. Such keys look like any desktop app's leftovers and belong to the target-driven feature (`07-uninstall-leftovers.md`), not to this one.

App-V stages machine registry under `HKLM\SOFTWARE\Microsoft\AppV\Client\Packages\<package>\Versions\<version>\REGISTRY`. Per-user data lives under both `HKCU\SOFTWARE\Microsoft\AppV\Client\Packages\<package>\Registry\User` and `HKCU\SOFTWARE\Classes\AppV\Client\Packages` [VERIFIED: https://learn.microsoft.com/en-us/microsoft-desktop-optimization-pack/app-v/appv-application-publishing-and-client-interaction]. The packaged-app repository under `HKCU\Software\Classes\Local Settings\Software\Microsoft\Windows\CurrentVersion\AppModel` belongs to the AppX deployment service. All of these are owned by their platform. Fettle must skip them in both hives.

## 3. What removing orphans gains, and what it does not

| Claim seen in cleaner marketing | What holds | Evidence |
|---|---|---|
| A faster PC | No effect to expect from size. The orphans are tiny next to the hives Windows already reads. Only size was measured, not speed. One real exception: a shell handler, Run value or Active Setup stub that points at a disconnected network share or removable drive can stall Explorer or logon while Windows waits for the path. This design leaves exactly those entries alone as "cannot tell" (5.1 steps 0 and 10), so it does not claim that gain either. | The SOFTWARE hive is 118.8 MB, COMPONENTS 116.2 MB, SYSTEM 15.8 MB, the user's `NTUSER.DAT` 1.5 MB and `UsrClass.dat` 2.2 MB; one orphan CLSID registration is 2 keys and about 208 bytes of data [MEASURED: test PC, build 26300, file sizes under %WINDIR%\System32\config and the profile; value byte count of one orphan key]. Lookups go by key name, so unrelated keys are not scanned [INFERENCE: registry access is by path, not by search]. Stalls on unreachable paths [INFERENCE: path lookups on an absent share wait for a network timeout; not measured here]. |
| A smaller registry | Negligible. A whole category of orphans on the test PC is a few kilobytes. | Same measurement. |
| No more errors at logon | True for some entries. A Run value that starts `rundll32.exe` with a missing DLL shows an error dialog at each logon. | [INFERENCE: rundll32 reports a missing module in a message box; widely reported by users, not measured here] |
| A clean Apps list | True. Uninstall entries for removed programs show up in Settings and fail when clicked. | [INFERENCE: Settings and Programs and Features read the Uninstall keys; see 7.1] |
| Working "Open with" lists and context menus | Small gain. Dead verbs and handlers do nothing when chosen. | [INFERENCE] |
| Free icon overlay slots | Possible. Windows has 15 overlay slots, 4 reserved, so only the first 11 handlers are used; OneDrive alone registers several (the article says five; the test PC has seven OneDrive identifiers). | [VERIFIED: https://learn.microsoft.com/en-us/previous-versions/troubleshoot/windows/win32/icon-overlay-handlers-windows-shell, KB 3106961, now under previous versions, written for Windows 10, 8.1 and 8, updated 2023-12-22]. Whether a handler whose DLL is missing still takes a slot is not known (Open questions). |
| Security | Real, for plantable entries only. A dead registration that a program still loads becomes a hijack point once someone creates the missing file. | Section 5.4 and 7.9. |

On the near-fresh test PC there was almost nothing to remove: 14 non-Windows candidates, all harmless, none plantable (section 6.4); the follow-up probe of more categories found none (6.5). The feature earns its keep on machines with years of installs and uninstalls, which this note could not measure.

## 4. What goes wrong

1. **False "missing".** Registry strings are command lines, resource references, kernel paths and bare DLL names, not plain paths. Treating them as paths fails badly: 665 naive "missing" results against 8 careful ones on the test PC (section 6.3). Every false positive is a deletion of a working entry. Even the careful resolver got one wrong at first: `ms-rdx-document` runs `rundll32.exe %SystemRoot%\system32\RDXService,OpenRDXDocument`, and LoadLibrary loads `RDXService.dll`, which exists. Only its TrustedInstaller owner kept it from being offered; a third-party entry of the same shape would have been offered while working.
2. **Deleting Windows' own placeholders.** Windows keeps registrations for features that are removed or installed on demand. On the test PC, `mousocoreworker.exe` (a COM LocalServer32 target) and `UsbccidDriver.dll` (an event log message file and an event publisher's resource file) are missing from System32 but present in the component store under %WINDIR%\WinSxS, while `TetheringSettingHandler.dll`, `MusNotification.exe` and `p2phost.exe` are not present anywhere [MEASURED: test PC, build 26300, File.Exists over every %WINDIR%\WinSxS subfolder for the five names; 42 s in the first run, 31 s in the review's run]. Servicing owns these entries. The TrustedInstaller-owned CLSID keys give Administrators read access only [MEASURED: test PC, build 26300, Get-Acl on HKLM\SOFTWARE\Classes\CLSID\{A530D54A-DBA0-4b17-9F99-51A7A2CC17CA}; one key sampled], so a tool that deletes them has to take ownership first. Fettle must never do that. Not every Windows key is TrustedInstaller-owned, though: inbox App Paths keys and AutoPlay handlers are SYSTEM-owned and Windows event publishers are Administrators-owned (5.3).
3. **Registrations that live in another place.** Seven icon overlay identifiers under `HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Explorer\ShellIconOverlayIdentifiers` (OneDrive1 to OneDrive7) name CLSIDs that HKLM does not register. They are registered in the user's `HKCU\Software\Classes\CLSID`, pointing at `%LOCALAPPDATA%\Microsoft\OneDrive\<version>\FileSyncShell64.dll`, which exists [MEASURED: test PC, build 26300, RegistryKey reads of both hives]. An HKLM-only scan would call all seven dead. The other two identifiers, EnhancedStorageShell and Offline Files, are registered in HKLM (9 in total). Ten of the fourteen Windows Installer products on the test PC are registered per user (`HKCU\Software\Microsoft\Installer\Products`) and are absent from `HKLM\SOFTWARE\Classes\Installer\Products` [MEASURED: test PC, build 26300, WindowsInstaller.Installer Products plus registry reads]. Another account would not see them.
4. **Shared reference counts.** SharedDLLs counts and Windows Installer component counts decide when an uninstaller may delete a shared file. Removing or lowering a count lets a later uninstall delete a file another program still needs [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/msi/component-table].
5. **Drives that are not there right now.** A program on an unplugged USB disk, a locked BitLocker volume, a network share or an unmounted VHD looks missing but is not.
6. **Half-removed COM groups.** Removing a CLSID but leaving Interface keys that name it as their proxy, or removing a TypeLib that live interfaces use for marshaling, breaks calls between processes [INFERENCE: COM marshaling reads ProxyStubClsid32 and TypeLib entries at call time].
7. **Lossy undo.** `reg export` writes names and data, not the key's owner or ACL. A key imported back inherits its parent's permissions and gets the importing token's default owner [INFERENCE: a new key takes its owner from the creating token; not measured, because it needs a write], so an HKLM key with explicit permissions or a SYSTEM owner comes back different. `RegSaveKeyEx` needs `SE_BACKUP_NAME`, and `RegRestoreKey` needs `SE_RESTORE_NAME` and `SE_BACKUP_NAME` [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/api/winreg/nf-winreg-regsavekeyexw] [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/api/winreg/nf-winreg-regrestorekeyw]. An elevated administrator already holds both privileges, disabled until enabled [MEASURED: test PC, build 26300, whoami /priv in an elevated session], so they are not a hurdle. The reason to avoid them is that they bypass permission checks. Setting a recorded owner such as SYSTEM back also needs the restore privilege, because that right "determines which users can set valid security principals as the owner of an object" [VERIFIED: https://learn.microsoft.com/en-us/previous-versions/windows/it-pro/windows-10/security/threat-protection/security-policy-settings/restore-files-and-directories]. Section R5 chooses to restore the DACL only.
8. **Races with installers.** During an update a target can be missing for a moment (versioned folders such as Edge Update's `1.3.x`, or Defender's platform folder `%PROGRAMDATA%\Microsoft\Windows Defender\Platform\<version>`). A scan that runs during an install, then deletes later, can remove a registration that is about to be valid [INFERENCE].
9. **Security software.** Deleting values under Run or Classes looks like registry tampering (ATT&CK T1112) to monitoring tools, and Sysmon logs it as registry events [INFERENCE: registry deletions are what those rules watch]. Deleting MUICache or Compatibility Assistant values removes execution evidence (ATT&CK T1070), which is why the catalog flags `exp.muicache` as `forensic`.
10. **Virtualized and packaged apps.** App-V and MSIX registry data lives in platform-owned locations (2.4). Editing it corrupts the package.
11. **The check itself does harm.** A value that names `\\server\share\x.exe` makes a naive existence check open an SMB connection and authenticate with the user's credentials, and it can hang for the network timeout. An attacker who can write an HKCU value can plant such a path so that an elevated Fettle sends an NTLM negotiation to the attacker's server, which can relay it. Microsoft described the same pattern for a UNC path in an Outlook reminder property in CVE-2023-23397 [VERIFIED: https://www.microsoft.com/en-us/msrc/blog/2023/03/microsoft-mitigates-outlook-elevation-of-privilege-vulnerability] [INFERENCE: any file API call on a UNC path starts SMB authentication]. The resolver must decide a path is local before it calls any file API (5.1 step 0).
12. **Registry links.** Some keys are symbolic links: `HKLM\SOFTWARE\WOW6432Node\Classes` points to `HKLM\SOFTWARE\Classes\Wow6432Node`, and `Classes\Wow6432Node\AppID`, `TypeLib` and `PROTOCOLS` point to the 64-bit keys [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/winprog64/shared-registry-keys] [MEASURED: test PC, build 26300, RegOpenKeyEx with REG_OPTION_OPEN_LINK and the SymbolicLinkValue of each key]. A key opened without `REG_OPTION_OPEN_LINK` is its target [VERIFIED: https://learn.microsoft.com/en-us/openspecs/windows_protocols/ms-rrp/d5ce9dcc-1f90-4f5a-b076-cc1d2c9b4195, for the remote registry protocol]. Deleting "the 32-bit copy" of a TypeLib through `Wow6432Node\TypeLib` therefore deletes the only copy [INFERENCE: local opens follow links the same way; .NET `DeleteSubKeyTree` opens the named subkey without the link flag].
13. **Settings that follow the user.** With roaming profiles, FSLogix profile containers or UE-V, HKCU moves between PCs. A target missing on this PC may exist on another, so deleting an HKCU entry is a change on every PC the user signs in to [INFERENCE].
14. **Security subsystems.** AMSI providers, credential providers, crypto SIP and trust providers are COM or DLL registrations too. Removing one, dead or not, weakens a defence (ATT&CK T1562) and is security configuration, which is out of Fettle's scope [INFERENCE].

## 5. Telling "missing" from "cannot tell": the resolver

### 5.1 Resolution steps

For each value Fettle wants to judge:

0. Classify every candidate path before any file API call, and repeat this for every candidate the later steps produce. Only an absolute drive-letter path on a judged volume (step 10) may be checked. UNC paths (`\\server\share`, `\\?\UNC\`), WebDAV paths (`\\server@SSL\...`, `\\server@port\...`), device paths (`\\.\`) and URLs return "cannot tell" without touching the file system (section 4, item 11).
1. Read the data with its type. Expand `REG_EXPAND_SZ` with the process environment. If a `%VAR%` remains after expansion, the result is "cannot tell" [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/sysinfo/registry-value-types]. Per-user variables (`%USERPROFILE%`, `%LOCALAPPDATA%`, `%APPDATA%`, `%TEMP%`, `%TMP%`, `%USERNAME%`, `%HOMEDRIVE%`, `%HOMEPATH%`, `%OneDrive%`) in machine-wide data (HKLM, services, tasks) are also "cannot tell": an elevated Fettle expands them to its own or SYSTEM's profile, not to the profile of whoever reads the entry. On the test PC none of 12,220 HKLM values checked (CLSID servers in both views, Run, App Paths, Uninstall, Active Setup) used one [MEASURED: test PC, build 26300, probe-rev.ps1, raw values read with DoNotExpandEnvironmentNames].
2. Strip resource references. `@<path>,-<id>` names a module and a string resource [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/intl/using-registry-string-redirection] [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/api/winreg/nf-winreg-regloadmuistringw]. Icon references end in `,<index>`.
3. Strip known suffixes. TypeLib paths may end in `\<n>` to pick a type library resource inside a DLL or EXE [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/api/oleauto/nf-oleauto-loadtypelib]. `EventMessageFile` and similar values hold several files separated by semicolons [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/eventlog/event-sources]; judge each file.
4. Parse a command line the way CreateProcess does. A quoted first token is the program. An unquoted path with spaces is tried left to right at each space [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-createprocessw]. Also try the token with `.exe` appended, even when it contains a folder. The CreateProcess page says `.exe` is not appended when the name contains a path [VERIFIED: same page, raw Markdown in MicrosoftDocs/sdk-api], but on the test PC CreateProcess started `%WINDIR%\System32\cmd` with no extension [MEASURED: test PC, build 26300, Process.Start with UseShellExecute = false; the child ran and returned exit code 7]. Trying both errs toward "present". If any candidate exists, the entry is alive. Shell verb commands are run through ShellExecute, which builds the same kind of command line [INFERENCE].
5. Look through host programs. For `rundll32.exe`, `regsvr32.exe`, `wscript.exe`, `cscript.exe`, `mshta.exe`, `powershell.exe -File`, `cmd.exe /c`, `msiexec.exe`, `svchost.exe`, `dllhost.exe` and `sc.exe`, judge the argument, not the host. For `rundll32.exe` the module ends at the first comma; for `rundll32.exe` and `regsvr32.exe` a module with no extension gets `.dll` appended, because LoadLibrary appends ".dll" when no extension is given and a trailing period means "no extension" [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/api/libloaderapi/nf-libloaderapi-loadlibraryw]. The page's parameter section words this for names without a path and its remarks state it generally; the resolver applies it in both cases, which errs toward "present". Measured case: `ms-rdx-document` names `%SystemRoot%\system32\RDXService`; `RDXService.dll` exists and `RDXService` and `RDXService.exe` do not [MEASURED: test PC, build 26300, File.Exists on the three names]. If the argument cannot be parsed, skip the entry.
6. Translate kernel paths: `\SystemRoot\`, `\??\`, `\\?\`, paths relative to %WINDIR% such as `System32\drivers\x.sys`, and drivers with no ImagePath (which default to `System32\drivers\<service>.sys`). `\\?\UNC\` becomes a UNC path and goes back to step 0.
7. Bare file names (no folder) are searched in System32, SysWOW64 for 32-bit consumers, %WINDIR%, `%WINDIR%\System32\wbem`, App Paths and PATH. PATH here means the machine and user `Path` values expanded as in 7.35.2; Fettle's own process PATH holds folders its parent processes added (7.35.3). Each folder is classified by step 0 first: PATH entries on network, WebDAV or unjudged volumes are skipped, not probed. Not found means "cannot tell", never "missing": a DLL can come from the loader's search order or the program's own folder.
8. Relative paths and placeholders such as `"%1"` mean "cannot tell".
9. Apply WOW64 rules. In a 32-bit process `%ProgramFiles%` expands to `Program Files (x86)` [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/winprog64/wow64-implementation-details]; `System32` is redirected to `SysWOW64` except `catroot`, `catroot2`, `driverstore`, `drivers\etc`, `logfiles` and `spool`; `Sysnative` exists only for 32-bit processes [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/winprog64/file-system-redirector]. Fettle refuses to run in a 32-bit host on 64-bit Windows (the `Is64BitProcess` check in Fettle.ps1, near line 449), but it does not know the consumer's bitness for sure, so a target is missing only when it is missing in both System32 and SysWOW64, and in both Program Files trees. These rules are for x64 Windows. ARM64 Windows 11 differs: x64 programs run under emulation with no WOW64 layer, use the native System32 (Arm64X binaries) and the native registry view; x86 programs use WOW64 as on x64; 32-bit Arm programs used `SysArm32`, `Program Files (Arm)` and the `WowAA32Node` registry view, and are no longer supported in future versions [VERIFIED: https://learn.microsoft.com/en-us/windows/arm/apps-on-arm-x86-emulation] [VERIFIED: https://learn.microsoft.com/en-us/windows/arm/faq] [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/winprog64/registry-redirector]. Until an ARM64 baseline exists, orphan items are report-only on ARM64.
10. Check the volume. Judge only paths whose drive letter exists, whose volume is fixed and ready, and which is not a `subst` drive (QueryDosDevice returns a `\??\` path), not a volume mount-point folder whose volume is offline, and not on a disk whose bus type is USB (7), IEEE 1394 (4), SD (12), MMC (13), iSCSI (9) or File Backed Virtual (15, a mounted VHD or VHDX) [VERIFIED: https://learn.microsoft.com/en-us/windows-hardware/drivers/storage/msft-disk, BusType]. External USB disks often report as fixed, and a letter can move to another disk, so a "fixed" drive letter alone proves nothing [INFERENCE]. MSFT_Disk exists from Windows 8; on Windows 7, judge only %SystemDrive% [ASSUMPTION: Win32_DiskDrive InterfaceType could serve, not checked]. Everything else is "cannot tell". On the test PC: one SAS disk (a virtual machine) with C: and F:, two CD-ROM drives, no subst drives [MEASURED: test PC, build 26300, Get-Disk, Get-Volume, Get-Partition, subst].
11. Check existence with error codes. `GetFileAttributes` failing with ERROR_FILE_NOT_FOUND or ERROR_PATH_NOT_FOUND means missing. Access denied, sharing violations, device errors and anything else mean "cannot tell". A reparse point counts as present; app execution aliases in `%LOCALAPPDATA%\Microsoft\WindowsApps` are zero-byte reparse points [MEASURED: test PC, build 26300, Get-ChildItem -Force on that folder]. Do not open or follow them.
12. Return present, missing or cannot-tell, with the reason. Only "missing" can become an offer.

### 5.2 Traps, with what the careful rules avoided on the test PC

| Trap | Example (as stored) | Rule | Naive false positives avoided on the test PC |
|---|---|---|---|
| WOW64 file mapping | `%WINDIR%\System32\x.dll` read from the 32-bit view | Missing only if missing in System32 and SysWOW64 | 53 CLSID servers |
| Bare DLL names | `combase.dll`, `coml2.dll` | Search path; not found means cannot tell | 39 CLSID servers, 4 open commands (for example `PrintBrmUI.exe`), 1 task (`BthUdTask.exe`) |
| 32-bit view entries for 64-bit-only files | `%WINDIR%\SysWOW64\LocationFramework.dll`, `%CommonProgramFiles%\microsoft shared\ink\tipskins.dll` in the 32-bit view | Check the other system folder and the other Program Files tree | 34 InprocServer32 plus 12 Program Files entries (46); 11 LocalServer32 such as `SysWOW64\Speech_OneCore\Common\SpeechRuntime.exe` |
| LocalServer32 runs in the native view | 32-bit view LocalServer32 naming System32 | COM's launcher is a 64-bit service, so the path is not redirected [INFERENCE]; check real System32 as well | Included above |
| TypeLib resource index | `...\x.dll\2` | Strip a trailing `\<digits>` when the base file exists | 37 TypeLib paths |
| No extension | `%WINDIR%\system32\perfmon` | Also try `.exe`, even with a folder (CreateProcess does, whatever its page says) | 3 open commands |
| Host module without extension | `rundll32.exe %SystemRoot%\system32\RDXService,OpenRDXDocument %1` | Append `.dll` to rundll32 and regsvr32 modules, as LoadLibrary does | 1 open command (`ms-rdx-document`); the careful resolver lacked this rule at first and called it missing |
| `%1` commands | `"%1" %*` for exefile and batfile | Cannot tell | 6 open commands |
| Host commands | `rundll32.exe x.dll,Entry`, `sc.exe start ...` | Judge the argument | 1 open command, 1 task |
| Per-user variables in machine data | `%LOCALAPPDATA%\...` in an HKLM value | Cannot tell | 0 present on the test PC |
| UNC, WebDAV and network PATH entries | `\\server\share\x.exe`; a PATH folder on a share | Never probe; cannot tell | 0 present on the test PC |
| Kernel paths | `\SystemRoot\System32\drivers\x.sys`, `System32\drivers\x.sys`, `\??\C:\...` | Translate, then check | 407 service ImagePaths |
| Semicolon lists | `EventMessageFile` with two or three DLLs | Judge each file | 64 event log sources |
| Icon index | `DisplayIcon = C:\...\app.exe,0` | Strip `,<n>` | 3 Uninstall icons |
| Extension default is a CLSID | `.desklink`, `.mapimail`, `.mydocs`, `.zfsendtotarget` default to `CLSID\{guid}` | Resolve as a CLSID reference | 4 extensions |
| HKLM reference, HKCU registration | OneDrive overlay identifiers | Look in the merged view of the users who load it; with several profiles, cannot tell | 7 overlay identifiers |
| Per-user installs | Python MSI products in HKCU | Judge HKCU only for the current user | 10 MSI products |
| MSI advertised entries | Darwin descriptor in a `REG_MULTI_SZ` value named `InprocServer32` or `command` | Skip; ask the MSI API | 0 present on the test PC |
| App packages | `AppX...` ProgIDs with `DelegateExecute` and no command; `PackagedCom` | Skip | 111 AppX ProgIDs in HKCU |
| Files kept only in the component store | `mousocoreworker.exe`, `UsbccidDriver.dll` | Target under %WINDIR%: Windows-owned, never offered | 2 |
| Non-path data | Active Setup `StubPath` of `/UserInstall` or `U` | Not a path: skip | 2 |
| Shared key read through the 32-bit view | HKLM `RegisteredApplications` value naming `Software\Microsoft\WindowsAppRuntimeApplications\...\Capabilities` | `RegisteredApplications` is shared; resolve the Capabilities path in the 64-bit view | 1 |
| Packaged-app capabilities | HKCU `RegisteredApplications` values named `AppX...` that name Capabilities keys of older package versions in the AppModel repository | AppX-owned: skip | 5 |
| Windows pseudo ProgID | Inbox AutoPlay handlers naming `Shell.AutoplaySpecial`, which is not registered | Windows-owned (SYSTEM or TrustedInstaller key, no third-party target): never offered | 4 |
| Windows key owned by Administrators | WINEVT publishers for Windows components with a missing file | Target under %WINDIR% decides | 2 publishers (4 values) |
| Windows key owned by SYSTEM, no target | ControlPanel `NameSpace` entry "Company Settings Sync" naming an unregistered CLSID | SYSTEM-owned with no third-party evidence: Windows | 1 |

Count source: [MEASURED: test PC, build 26300, probe-naive.ps1 comparing a naive resolver (ExpandEnvironmentVariables, strip quotes, first token, File.Exists) with the careful resolver over the same values; probe-main.ps1 for the other rows; probe-rev.ps1 for the rows on host modules without extension, per-user variables, UNC paths and the last five rows].

### 5.3 Ownership: who wrote the entry

The first version of this note said the key owner is a hint and the target's location decides. That rule was wrong. Measurements show that ownership and location each fail alone:

| Entry (test PC) | Key owner | Target | What a single rule would conclude |
|---|---|---|---|
| Inbox CLSIDs for `TetheringSettingHandler.dll`, `mousocoreworker.exe`; `ms-rdx-document` | TrustedInstaller | %WINDIR% | Windows (both rules agree) |
| App Paths `IEXPLORE.EXE`, `IEDIAG.EXE`, `IEDIAGCMD.EXE`, `wab.exe`, `wabmig.exe`, `wmplayer.exe`, `mplayer2.exe` | SYSTEM | `%ProgramFiles%\Internet Explorer`, `\Windows Mail`, `%ProgramFiles(x86)%\Windows Media Player` | "Third-party" by location, although these are inbox components; after an optional feature such as Windows Media Player Legacy is removed they would be offered |
| App Paths `TabTip.exe` | TrustedInstaller | `%CommonProgramFiles%\microsoft shared\ink` | Windows |
| WINEVT publishers for Windows components (`WDAG-PolicyEvaluator-GP`, `USB-CCID`) | Administrators | %WINDIR% | "Third-party" by owner |
| AutoPlay handlers (19) | SYSTEM (16), TrustedInstaller (3) | none (ProgID names) | No location to judge |
| ControlPanel `NameSpace` "Company Settings Sync" | SYSTEM | none (unregistered CLSID) | No location to judge |
| `HKLM\SOFTWARE\Node.js`, written by the Node.js MSI | SYSTEM | `%ProgramFiles%\nodejs` | "Windows" by owner, although third-party |
| Microsoft Edge, Edge WebView2 and Copilot Uninstall keys; `HKLM\SOFTWARE\Microsoft\EdgeUpdate` | SYSTEM | `%ProgramFiles(x86)%\Microsoft\...` | "Windows" by owner, although these are not Windows components |
| HKLM Uninstall keys flagged `WindowsInstaller = 1` (14 across both views, 10 of them for per-user Python packages) | Administrators | Program Files or the user's profile | Third-party |
| The four dead Edge Update proxy CLSIDs | Administrators, inherited ACL | `%ProgramFiles(x86)%\Microsoft\EdgeUpdate\<old version>` | Third-party |

Source: [MEASURED: test PC, build 26300, Get-Acl and RegistryKey.GetAccessControl on each key, probe-rev.ps1 and probe-owners.ps1]. The SharedDLLs key is SYSTEM-owned and its 38 values name .NET 1.x files under %WINDIR%.

Rule used from now on. An entry is Windows-owned, and never offered, when any of these holds for the entry or any member of its group:

1. A key is owned by `NT SERVICE\TrustedInstaller`.
2. A target lies under %WINDIR% (System32, SysWOW64, WinSxS, Microsoft.NET, ehome and so on).
3. A target lies under a Windows folder in Program Files: `Internet Explorer`, `Windows Mail`, `Windows Media Player`, `Windows NT`, `Windows Defender`, `Windows Defender Advanced Threat Protection`, `Windows Photo Viewer`, `Windows Sidebar`, `Windows Portable Devices`, `Windows Security`, `WindowsPowerShell`, `WindowsApps`, `ModifiableWindowsApps`, `Reference Assemblies`, `Common Files\microsoft shared`, `Common Files\System`, in both Program Files trees; plus any top-level Program Files folder that TrustedInstaller owns at scan time. On the test PC every listed folder that exists is owned by TrustedInstaller [MEASURED: test PC, build 26300, Get-Acl on each top-level folder of both Program Files and both Common Files trees]. The static list matters because the folder is often gone once the feature is removed.
4. The key name (CLSID, ProgID, App Paths name, Uninstall key name, handler name) is in Fettle's clean-install baseline for that Windows family (R8, item 8).
5. A key is owned by SYSTEM and there is no third-party evidence. Third-party evidence means a target under a folder that rules 2 and 3 do not cover: another Program Files subfolder, %PROGRAMDATA%, a user profile, or a folder such as `%SystemDrive%\Vendor`. An entry with no file target (a reference to an unregistered CLSID or ProgID) has no evidence.
6. A key is owned by any account other than TrustedInstaller, SYSTEM, Administrators or, in HKCU, the current user. That is not "Windows" but it is unusual, so the entry is "cannot tell" and not offered.

Everything else is third-party. Rule 5 loses some real third-party orphans whose keys an MSI custom action or an updater service wrote as SYSTEM with no surviving path evidence. That is the intended trade: a missed orphan costs nothing, a deleted Windows registration can break a feature. Microsoft products that are not part of Windows (Edge, Edge Update, Copilot, Office) count as third-party here; their targets under `%ProgramFiles(x86)%\Microsoft` are third-party evidence.

### 5.4 Plantable targets

A dangling registration is a security problem only if something still loads it and someone without admin rights can create the missing file. Security researchers call registrations with no implementation file on disk "phantom" COM objects [VERIFIED: https://cyberbit.com/?p=4914], and press coverage of that research reported hundreds of such keys on Windows [community: https://siliconangle.com/?p=447207]. MITRE ATT&CK T1546.015 (Component Object Model Hijacking, version 1.3, modified 24 October 2025) describes how COM lookups can be redirected and says the technique cannot easily be mitigated with preventive controls [VERIFIED: https://attack.mitre.org/techniques/T1546/015/].

Two different vectors must not be mixed up:

- **HKCU override.** COM's merged view prefers `HKCU\Software\Classes` over HKLM for the same key [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/sysinfo/merged-view-of-hkey-classes-root] [community: https://specterops.io/blog/2025/05/28/revisiting-com-hijacking/]. A user can therefore claim any CLSID for their own processes, live or dead, registered in HKLM or not. Deleting a dead HKLM registration neither closes nor opens this vector; it can leave a CLSID that programs still request and nobody registers, which HKCU could claim just as it could claim the registered one. The same page notes that COM ignores per-user configuration for programs run with administrator rights when UAC is disabled [VERIFIED: same page].
- **File plant.** A dead registration whose missing file lies in a folder a standard user can write lets that user put code where Windows or another account will load it, including SYSTEM services and elevated processes that read only HKLM. This is the vector that deleting the dead entry closes, and the only one the plantable flag is about.

Rule: walk up from the missing target to the nearest existing folder, then reuse Fettle's existing ACL code: `Test-FettleUserWritablePath` and `Test-FettleWritableChain` with `Get-FettleAclWriters` (Fettle.ps1 lines 4531, 3089 and 1904; mirrored in `dev/fettle_ref.py` and tested by the shared corpus). That code already handles untrusted owners, `WRITE_DAC` and `WRITE_OWNER`, `OWNER RIGHTS` entries, inherit-only entries and deny entries (ignored, so it errs toward "writable"), and it treats an unreadable ACL as writable. Start the walk at the nearest existing folder, so its write mask (which includes create-file and create-folder) applies there. Do not write a second list of SIDs and rights. Show the flag only when the consumer runs as someone else than the account that can write the folder: HKLM registrations, services, tasks, Active Setup and HKLM Run values. An HKCU entry whose target is in the same user's profile is not flagged, because that user can already run anything as themselves. The chain treats everything under `%SystemDrive%\Users` as writable, which is right for those consumers.

Measured folder rights that matter:

- The system drive root grants Authenticated Users "create folders" on the root itself, plus an inherit-only entry (mask 0xE0010000, container and object inherit) that gives them modify rights on everything created below it [MEASURED: test PC, build 26300, Get-Acl %SystemDrive%\, re-checked in the review]. A missing `%SystemDrive%\Vendor\app.exe` is therefore plantable by any signed-in user.
- %PROGRAMDATA% grants Users write with container inherit [MEASURED: test PC, build 26300, Get-Acl %PROGRAMDATA%]. A missing `%PROGRAMDATA%\Vendor\x.dll` is plantable.
- Program Files and %WINDIR% are not writable by Users.

On the test PC no HKLM or HKCU registration was plantable [MEASURED: test PC, build 26300, probe-main.ps1 ACL walk]. The seven cache entries under `%LOCALAPPDATA%\Temp\WinGet` were "plantable" by the user but nothing loads them, so the flag does not apply to caches.

### 5.5 Scope: views, hives and users

- Read `HKLM\SOFTWARE` in both the 64-bit and 32-bit views. Keys that are shared on Windows 7 and later (App Paths, most of `SOFTWARE\Classes`) must be read once with 64-bit semantics; reading App Paths through the 32-bit view with 32-bit path rules produced a false "missing" during this research [MEASURED: test PC, build 26300, the 64-bit view, the 32-bit view and WOW6432Node all show the same 18 App Paths names]. `Classes\CLSID` and `Classes\Interface` are redirected per view; `TypeLib` is linked between them [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/winprog64/shared-registry-keys] [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/winprog64/registry-redirector].
- Judge HKCU only for the account Fettle runs as, and only when that account is the signed-in user. An elevated Fettle started by a standard user with another administrator's credentials sees that administrator's HKCU, not the user's [INFERENCE: HKCU maps to the process token's user]. Orphan items must say whose HKCU they read and skip HKCU when the token's user differs from the user of the interactive session [ASSUMPTION: compare the token SID with the console session's user; not built yet]. Fettle's existing `Invoke-FettleWin32` skips per-user Uninstall entries when elevated, but for another reason: an elevated process must not run a command line that any unelevated process could have written (Fettle.ps1 lines 4561-4565). `Get-FettleUninstallEntries` itself still reads HKCU (lines 4477-4480).
- Do not load other users' hives to delete from them. When the PC has more than one profile, an HKLM reference to a CLSID or ProgID that HKLM does not register is "cannot tell": another user may register it per user (the OneDrive case).
- Treat HKCU as "cannot tell" when the profile travels: a roaming profile (`Win32_UserProfile.Status` flag 0x2, or `RoamingConfigured` with `RoamingPreference`) [VERIFIED: https://learn.microsoft.com/en-us/previous-versions/windows/desktop/usm/win32-userprofile], FSLogix profile containers (`HKLM\SOFTWARE\FSLogix\Profiles`, `Enabled` = 1) [VERIFIED: https://learn.microsoft.com/en-us/fslogix/reference-configuration-settings], or UE-V (`UevAgentService` running). Deleting an HKCU entry there changes every PC the user signs in to. `Win32_UserProfile` in its current form needs Windows 8; on Windows 7 treat a `CentralProfile` value under `HKLM\SOFTWARE\Microsoft\Windows NT\CurrentVersion\ProfileList\<SID>` as roaming [ASSUMPTION: not checked on Windows 7]. Test PC: 4 profiles, 3 of them system profiles, none roaming; no FSLogix key; `UevAgentService` present but disabled [MEASURED: test PC, build 26300, Get-CimInstance Win32_UserProfile, registry and Get-Service].
- The Default user hive (`%SystemDrive%\Users\Default\NTUSER.DAT`) and `HKU\.DEFAULT` are out of scope. New accounts copy whatever the Default hive holds, orphans included, but Fettle does not judge or delete there. Fettle does load the Default hive for some catalog items (journal hive `DefaultUser`); orphan items never use that path.
- Skip `SOFTWARE\Microsoft\AppV` in both HKLM and HKCU, `HKCU\Software\Classes\AppV`, `PackagedCom`, the AppModel repository (`HKCU\Software\Classes\Local Settings\Software\Microsoft\Windows\CurrentVersion\AppModel`), `AppX*` ProgIDs and `RegisteredApplications` values, and targets under `%ProgramFiles%\WindowsApps`, `%LOCALAPPDATA%\Microsoft\WindowsApps` and `%LOCALAPPDATA%\Packages`.
- Address keys only by their canonical paths: `HKLM\SOFTWARE\Classes\...` for the 64-bit and shared class keys, `HKLM\SOFTWARE\Classes\WOW6432Node\CLSID` and `...\Interface` for the redirected 32-bit ones, and `HKCU\Software\Classes\...`. Never go through `HKLM\SOFTWARE\WOW6432Node\Classes` or `Classes\WOW6432Node\AppID`, `TypeLib` or `PROTOCOLS`, which are links, and never through `HKCR`, where a delete lands in HKCU or HKLM depending on what exists. Measured links: `HKLM\SOFTWARE\WOW6432Node\Classes`, `Classes\WOW6432Node\AppID`, `TypeLib`, `PROTOCOLS`, `HKLM\SYSTEM\CurrentControlSet` and `HKCU\Software\Classes` (to `HKU\<SID>_Classes`); `Classes\WOW6432Node`, `Classes\WOW6432Node\CLSID` and `Interface` are real keys. A walk of 8,889 HKCU keys found no other link [MEASURED: test PC, build 26300, probe-rev.ps1, RegOpenKeyEx with REG_OPTION_OPEN_LINK]. A user can create links in their own HKCU, so the delete path checks each key with `REG_OPTION_OPEN_LINK` (9.2).

## 6. Measurements on the test PC

### 6.1 Method

Three PowerShell scripts in a scratch folder: a helper library (redaction, view-aware expansion, the resolver of section 5.1, drive and existence checks, the ACL walk, key owner), a main probe for 25 categories, and a naive-versus-careful comparison. They ran in Windows PowerShell 5.1.26100.10248, 64-bit, elevated, using `RegistryKey.OpenBaseKey` with explicit views, `File.GetAttributes`, `Get-Acl`, `Get-ScheduledTask`, `Get-NetFirewallApplicationFilter` and the `WindowsInstaller.Installer` COM object. Nothing was written. The full probe took about 39 seconds: CLSID 17.4 s, Windows Installer 4.1 s, Interface 3.3 s, Installer\Folders 2.6 s, firewall 2.2 s, everything else under 2 s each [MEASURED: test PC, build 26300, probe-main.ps1 timings]. A second run during the revision gave 38.5 s summed over the categories and 39.6 s wall time, with CLSID again at 17.4 s [MEASURED: test PC, build 26300, probe-main.ps1 re-run]. The review's partial re-checks agree in size (Interface scan 3.8 s; WinSxS search 31 s against 42 s first).

For the revision, a fourth script (`probe-rev.ps1`, read-only, 55 s) covered the categories the review found missing, registry links, the security lists, key owners and the profile and drive facts (section 6.5). A fifth (`probe-owners.ps1`) read key owners of Uninstall and vendor keys.

### 6.2 Results per category (careful resolver)

| Category | Checked | Missing | Cannot tell | Missing entries are | Fettle coverage |
|---|---|---|---|---|---|
| Uninstall entries | 49 entries; 14 MSI (all installed per the MSI API); 8 non-MSI with an uninstaller checked | 0 | 0 | None. 27 entries have no UninstallString: Windows placeholders (AddressBook, Connection Manager, DirectDrawEx, DXM_Runtime, Fontcore, IE40, IE4Data, IE5BAKEX, IEData, MobileOptionPack, MPlayer2, SchedulingAgent, WIC, in both views) and Microsoft Edge Update | GAP |
| App Paths | 40 | 0 | 0 | None; 7 entries have no default value | GAP |
| SharedDLLs | 38 values (12 in the 64-bit view, 26 in the 32-bit view; the key is redirected) | 38 | 0 | Windows: .NET 1.0.3705 and 1.1.4322 files under %WINDIR%\Microsoft.NET, each with count 4096; probably setup placeholders [INFERENCE] | GAP (keep) |
| MUICache | 9 | 1 | 0 | Cache: a deleted WinGet temp installer | exp.muicache |
| Compatibility Assistant store | 14 | 6 | 0 | Cache: deleted WinGet temp installers under %LOCALAPPDATA%\Temp\WinGet | GAP |
| AppCompatFlags Layers | 0 | 0 | 0 | No values on this PC | GAP |
| Extension default ProgID | 817 extension keys, 245 with a default | 4 (8 flagged, 4 were `CLSID\{guid}` and resolve) | 0 | `.eml` to "Microsoft Email Message" (Windows); `.gitattributes`, `.gitignore`, `.gitmodules` to `txtfile`, which this build does not register (written by the Git installer) | GAP |
| OpenWithProgids values | 490 | 0 | 0 | None | GAP |
| ProgID and Applications open commands | 509 | 0 | 20 (7 unexpanded variable, 13 relative) | None. The probe first reported `ms-rdx-document` (`rundll32` on `%WINDIR%\system32\RDXService`, TrustedInstaller-owned) as missing; `RDXService.dll` exists, so the entry works (5.1 step 5). 180 skipped (170 without a command, 10 host commands) | GAP |
| COM CLSID servers | 12,552 keys; 11,900 server values (11,512 InprocServer32, 388 LocalServer32) | 6 | 78 | 4 Edge Update proxy DLLs (`psmachine.dll`, `psmachine_64.dll`) of updater versions 1.3.185.27 and 1.3.323.19, both views; current version 1.3.327.25 is present and no Interface key names them. 2 Windows (TetheringSettingHandler.dll, mousocoreworker.exe) | GAP |
| HKCU CLSIDs overriding HKLM | 34 HKCU CLSIDs | 0 overrides | 0 | None | GAP |
| TypeLib | 265 libraries, 279 versions, 442 paths | 0 | 14 | None (44 paths use the `\<n>` resource suffix) | GAP |
| Interface | 51,399 keys, 51,168 with ProxyStubClsid32 | 18 name an unregistered CLSID | 0 | Windows, including malformed values with a doubled closing brace | GAP (keep) |
| Run and RunOnce | 2 | 0 | 0 | None | startup.* (disable only) |
| StartupApproved | 1 | 0 orphans | 0 | None | GAP |
| Services and drivers | 723 services (420 kernel drivers, 13 without ImagePath, 256 svchost-hosted) | 0 | 0 | None | GAP (keep, deny zone) |
| Scheduled task Exec actions | 252 tasks, 96 Exec and 158 COM actions | 1 | 1 | Windows: `\Microsoft\Windows\UpdateOrchestrator\USO_UxBroker` to `%WINDIR%\system32\MusNotification.exe`. 7 host commands skipped | task.* (disable non-Microsoft) |
| Shell extensions | 101 (71 handlers, 19 Approved values, SSODL, BHO) | 3 | 0 | Windows: 2 Approved values for unregistered CLSIDs (Contacts folder, WebCheck), 1 ShellServiceObjectDelayLoad value for WebCheck | GAP |
| Icon overlay identifiers | 9 | 0 (7 would be "missing" in an HKLM-only scan) | 0 | OneDrive overlays registered per user | GAP |
| Firewall rules with a program path | 508 application filters, 286 with a path | 10 | 0 | Windows, all disabled: 4 Collab P2PHost rules (`p2phost.exe`) and 6 Media Center rules (`%WINDIR%\ehome\...`) | net.firewall (resets all) |
| Help files | 4 | 0 | 0 | None | GAP |
| Fonts | 153 | 0 | 0 | None | GAP |
| Sound events | 98 | 0 | 0 | None | GAP |
| Event log sources | 451 | 1 | 0 | Windows: `Microsoft-Windows-USB-CCID` to `UsbccidDriver.dll` (kept in WinSxS) | GAP (keep, deny zone) |
| Windows Installer | 14 products, 6,973 components, 6,976 component clients, 995 Installer\Folders values | 0 | 0 | None. 3 permanent-component markers (all-zero product code) are normal | GAP (keep) |
| Active Setup | 22 components, 10 StubPath values across both views | 0 | 0 | None; 2 stubs are not paths | GAP |
| Vendor keys by name | 28 top-level keys | 22 "unmatched" (same 22 in a second run) | n/a | All 22 false positives (section 7.23) | GAP (07) |
| IFEO Debugger values | 0 | 0 | 0 | None | Forbidden |

Sources: [MEASURED: test PC, build 26300, probe-main.ps1 and follow-up RegistryKey and Get-Acl reads; Active Setup and overlay rows from separate read-only queries].

### 6.3 Naive against careful

| Category | Values checked | Naive "missing" | Careful "missing" | Why the naive ones were wrong |
|---|---|---|---|---|
| CLSID InprocServer32 | 11,478 | 120 | 5 | 53 WOW64 mapping, 39 bare DLL names, 23 file only in the other system folder |
| CLSID LocalServer32 | 357 | 12 | 1 | 11 file only in the other system folder |
| TypeLib paths | 434 | 41 | 0 | 37 resource index, 3 other system folder, 1 found by search path (`dao360.dll`) |
| ProgID open commands | 174 | 14 | 0 | 6 `%1`, 4 bare names, 3 no extension, 1 rundll32 host |
| App Paths, both views | 24 | 0 | 0 | |
| Service ImagePath | 710 | 407 | 0 | Kernel and relative driver paths |
| Task Exec actions | 96 | 3 | 1 | 1 `sc.exe` host, 1 bare name |
| EventMessageFile | 451 | 65 | 1 | 64 semicolon lists |
| Uninstall DisplayIcon | 5 | 3 | 0 | Icon index suffix |
| **Total** | | **665** | **8** | |

[MEASURED: test PC, build 26300, probe-naive.ps1; the review reproduced the 407 service ImagePaths among 710]. The probe's own careful count was 9. The ninth, `ms-rdx-document`, was not among the naive hits (the naive resolver saw only `rundll32.exe`, which exists) and was itself a false positive of the careful resolver (5.1 step 5). All 8 remaining careful hits are also naive hits. A cleaner that treats registry strings as plain paths would have offered 657 working entries for deletion on a three-day-old Windows install, including 407 driver and service entries.

### 6.4 What the numbers say

- Careful candidates: 88 (38 SharedDLLs, 18 Interface, 10 firewall rules, 7 cache values, 6 CLSIDs, 4 extension defaults, 3 shell extension values, and one each of scheduled task and event log source).
- Windows-owned: 74 of 88. None should ever be offered.
- Not Windows: 14. Four Edge Update proxy registrations (dead, harmless, not plantable), seven cache values (inert), three Git file associations (cosmetic).
- Plantable: 0.
- A fresh Windows install gives a clean baseline. Any Windows-owned entry that a future build adds to the "missing" list is a test failure for Fettle's ownership rules, not something to clean.

### 6.5 Follow-up probe: categories added in the revision

| Category | Checked | Dead | What the dead entries are | Fettle coverage |
|---|---|---|---|---|
| Manifest event publishers (`HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\WINEVT\Publishers`) | 959 publishers, 2,022 file values | 4 values in 2 publishers; 2 relative (cannot tell) | Windows: `WDAG-PolicyEvaluator-GP` (`hvsigpext.dll`) and `USB-CCID` (`UsbccidDriver.dll`). The publisher keys are owned by Administrators, the parent key by SYSTEM | GAP (keep; hard deny) |
| AMSI providers | 1 | 0 | Defender's provider, TrustedInstaller-owned, server `%PROGRAMDATA%\Microsoft\Windows Defender\Platform\<version>\MpOav.dll` | Forbidden |
| Credential providers, filters, PLAP providers | 22, 2, 1 | 0 | All registered and present | Forbidden |
| Crypto SIP providers (`Cryptography\OID\EncodingType 0\CryptSIPDll*`) | 19 subject GUIDs, 120 `Dll` values in 8 function keys, per view | 0 | All present in both views | Forbidden |
| Crypto trust providers (`Cryptography\Providers\Trust`) | 97 `$DLL` values | 0 | All present | Forbidden |
| Group Policy client extensions (`Winlogon\GPExtensions`) | 57 | 0 | 56 with a present `DllName`, 1 without one | Forbidden |
| Shims (`AppCompatFlags\InstalledSDB`, `Custom`) | key absent; key empty | 0 | None | Forbidden |
| Codecs (`Windows NT\CurrentVersion\Drivers32`) | 21 values per view | 0 | 1 relative name (cannot tell) | Forbidden |
| Office test DLL (`Office test\Special\Perf`), `RunOnceEx`, `AppCertDlls` | absent | 0 | None | Forbidden (`RunOnceEx`: report only) |
| WER `RuntimeExceptionHelperModules` (value names are DLL paths) | 6 values | 0 | 4 Windows DLLs; 2 `msedge_wer.dll` under versioned Edge and Copilot folders (a version race like Edge Update's) | Forbidden |
| Explorer namespace (`Desktop`, `MyComputer`, `ControlPanel` `\NameSpace`, both views and HKCU) | 32/29/2, 11/11/0, 41/28/0 | 1 | Windows: ControlPanel entry "Company Settings Sync" names an unregistered CLSID; key SYSTEM-owned | GAP |
| Navigation-pane pins in HKCU (`System.IsPinnedToNameSpaceTree`) | 1 | 0 | OneDrive | GAP |
| `RegisteredApplications` | HKLM 8 (shared), HKCU 48 | 0 real | 1 false positive when read through the 32-bit view; 5 HKCU `AppX...` values naming Capabilities of older package versions (Notepad, App Installer, Microsoft 365 hub, Outlook, Phone Link): AppX-owned, skipped | GAP |
| `Clients\StartMenuInternet` | 2 | 0 | None | GAP |
| Control Panel `Cpls` | 0 | 0 | None | GAP |
| New-menu templates (`ShellNew`) | 4 keys (2 `NullFile`, 1 `Data`, 1 `Command`) | 0 | None | GAP |
| AutoPlay handlers | 19 | 4 references | Windows: `MSAutoRun`, `MSDoDxp`, `MSTakeNoAction`, `MSUseAdvancedStorageOptions` name `Shell.AutoplaySpecial`, which is not registered | GAP |
| Notification settings (`HKCU\...\Notifications\Settings`) | 5 keys (3 packaged, 2 desktop) | 0 | No packaged app that is no longer installed | GAP |
| Browser native messaging hosts (Chrome, Edge, Mozilla and others) | 6 hosts with a manifest path | 0 | None | GAP |
| ProgID `DefaultIcon` | 721 | 0 | 209 relative and 5 other-system-folder (cannot tell) | GAP |
| Office and VSTO add-ins | 0 | 0 | Office not installed | GAP |
| Burn dependency providers (`Classes\Installer\Dependencies`) | 0 | 0 | None | GAP (hard deny) |
| Uninstall entries with `SystemComponent = 1` | 13 | 0 | None | GAP (report only) |
| `AppID` keys | 589 (506 GUID, 83 EXE-name); 321 GUID keys hold `LaunchPermission` or `AccessPermission`, 162 hold `RunAs`; owners TrustedInstaller 545, SYSTEM 39, Administrators 5 | not judged | n/a | GAP (report only) |
| PATH segments (machine and user `Path`, 7.35) | 16 (9 machine, 7 user) | 0 | None; 0 duplicates, 0 empty, 0 quoted. Measured later with probe-path.ps1 | GAP |

Source: [MEASURED: test PC, build 26300, probe-rev.ps1 and probe-owners.ps1, RegistryKey reads in both views, Get-Acl, Get-AppxPackage; a separate read of the WER key with Test-Path on each value name]. Timing: 55 s, of which `DefaultIcon` took 41 s, mostly bare-name searches; a run-wide existence cache is needed. None of these categories produced a third-party candidate on the test PC.

## 7. Orphan categories

Each category lists where it lives, what makes an entry orphaned, the exact detection rule, the false-positive traps, the value and risk of removal, confidence in the rule, and Fettle's coverage today. Risk uses Fettle's scale (safe, low, moderate, high).

### 7.1 Uninstall entries for removed programs

| Field | Detail |
|---|---|
| Location | `HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\<id>` in both views; `HKCU\Software\Microsoft\Windows\CurrentVersion\Uninstall\<id>` |
| Orphan when | Non-MSI: the uninstaller is missing and `InstallLocation` (when set) is missing. MSI: the product code is unknown to Windows Installer for every user. |
| Detection | Skip entries without `UninstallString`. Resolve `UninstallString` and `QuietUninstallString` (section 5.1). Require `InstallLocation` missing or empty, and `DisplayIcon` missing or empty. For entries with `WindowsInstaller = 1` or a product-code key name, call `MsiEnumProductsEx` for all users and `MsiQueryProductState`; only `INSTALLSTATE_UNKNOWN` counts [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/api/msi/nf-msi-msienumproductsexw] [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/api/msi/nf-msi-msiqueryproductstatew]. Never judge an MSI entry by its files. |
| Traps | Windows placeholders without an uninstaller (13 names per view on the test PC); `ParentKeyName` and update entries; per-user installs of other accounts; `MsiExec.exe /X{GUID}` (a host command, judge with the MSI API); bundles whose uninstaller lives in `%PROGRAMDATA%\Package Cache` (a Fettle-protected folder); Burn bundles' dependency providers under `HKLM\SOFTWARE\Classes\Installer\Dependencies` (hard deny, 0 on the test PC); other installers that read Uninstall keys to detect prerequisites, so a "ghost" entry can be what keeps another product's installer working [INFERENCE]; ClickOnce (`rundll32 dfshim.dll`); launcher URLs such as `steam://`; programs on removable or network drives; an uninstall that is still running. `Get-FettleUninstallEntries` skips `SystemComponent = 1` entries (13 on the test PC), so the orphan scan reads the keys itself and keeps those entries report-only: they are not shown in Settings, so removing them has no visible gain. |
| Value | A ghost entry leaves Settings and Programs and Features. |
| Risk | Low for non-MSI entries with both targets missing. MSI entries: report only. On Windows 11, point to Settings > Apps > Installed apps (Repair, Reset, Uninstall) and the vendor's removal tool; mention the Program Install and Uninstall troubleshooter only on Windows 10 or where `msdt.exe` exists (2.3). |
| Confidence | High for non-MSI; the MSI API is authoritative for MSI. |
| Test PC | 49 entries, 0 orphans. |
| Fettle today | GAP. Overlaps with `07-uninstall-leftovers.md`, which handles leftovers after a program is gone. When Fettle runs the uninstaller itself ("Uninstall with Fettle", 07 section 8.3), it checks afterwards whether the entry is gone and reports one left behind there. |

### 7.2 App Paths

| Field | Detail |
|---|---|
| Location | `HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\<name>.exe` (shared between views on Windows 7 and later); `HKCU\Software\Microsoft\Windows\CurrentVersion\App Paths\<name>.exe` [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/shell/app-registration] |
| Orphan when | The default value names a missing EXE. |
| Detection | Default value present; resolve it once with 64-bit rules plus the dual Program Files check. |
| Traps | Keys with no default value (7 on the test PC) that only add `Path`, `DropTarget` or `UseUrl`; app execution aliases (reparse points, present); reading through the 32-bit view (5.5); inbox keys owned by SYSTEM with targets in Windows folders under Program Files (Internet Explorer, Windows Mail, Windows Media Player), which become "missing" when an optional feature is removed (5.3, rules 3 and 5). |
| Value | `Win+R` and ShellExecute stop finding a dead program; plantable targets close a launch hijack. |
| Risk | Low. Deleting the key passes the key guard; the `app-paths` value rule is not consulted for keys and is a write rule anyway. The path must also pass the shape allowlist (9.2). |
| Confidence | High. |
| Test PC | 40 checked, 0 orphans. |
| Fettle today | GAP. |

### 7.3 SharedDLLs

| Field | Detail |
|---|---|
| Location | `HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\SharedDLLs` (both views); value name is a file path, data is a count. |
| Orphan when | The file is missing. |
| Detection | Plain path check. |
| Traps | Windows writes counts for .NET 1.x files that never exist (38 values, count 4096 each, on the test PC: 12 in the 64-bit view, 26 in the 32-bit view, because the key is redirected; that they are setup placeholders is an inference). Windows Installer raises counts for components marked with the shared-DLL attribute and for files in the System folder [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/msi/component-table]. A deleted value resets the count, and a later uninstall may then delete a file another program uses. |
| Value | None a user can see. This is the classic "Missing Shared DLLs" cleaner category. |
| Risk | Moderate, for no gain. |
| Confidence | High that the file is missing; low that removal is useful. |
| Test PC | 38 values, all Windows placeholders. |
| Fettle today | GAP. Keep it that way: report only, never offered. |

### 7.4 MUICache

| Field | Detail |
|---|---|
| Location | `HKCU\Software\Classes\Local Settings\Software\Microsoft\Windows\Shell\MuiCache` (and the older `ShellNoRoam\MUICache`); value names are `<path>.FriendlyAppName` and `<path>.ApplicationCompany`. |
| Orphan when | The path part is missing. |
| Detection | Strip the suffix after the last `.exe`, `.dll` or similar extension; judged volumes only (5.1 steps 0 and 10); skip non-path names. |
| Traps | Network and removable paths; values without a path. |
| Value | Privacy and tidiness: it records programs that ran. Cache: Windows rebuilds it. |
| Risk | Low, the catalog's rating for `exp.muicache`. Flags `privacy` and `forensic`, attack `T1070`, as that item has: the values are execution evidence. |
| Confidence | High. |
| Test PC | 9 values, 1 orphan. |
| Fettle today | `exp.muicache` clears the whole key (default off). A per-value orphan variant is optional; the whole-key item already covers the privacy case. |

### 7.5 Program Compatibility Assistant store

| Field | Detail |
|---|---|
| Location | `HKCU\Software\Microsoft\Windows NT\CurrentVersion\AppCompatFlags\Compatibility Assistant\Store`; value names are EXE paths, data is binary. |
| Orphan when | The EXE is missing. |
| Detection | Path check on the value name. |
| Traps | Removable and network paths. It is execution evidence, so it has forensic value like MUICache. |
| Value | Privacy and tidiness. Cache. |
| Risk | Low. Flags `privacy` and `forensic`, attack `T1070`, as for MUICache. |
| Confidence | High. |
| Test PC | 14 values, 6 orphans (all deleted WinGet temp installers). |
| Fettle today | GAP. Add as a privacy item with the `forensic` flag (whole store), plus orphan values in this category. |

### 7.6 AppCompatFlags Layers

| Field | Detail |
|---|---|
| Location | `HKCU\Software\Microsoft\Windows NT\CurrentVersion\AppCompatFlags\Layers` and the HKLM equivalent; value name is the EXE path, data is the flags (for example `~ RUNASADMIN WIN7RTM`) [community: https://community.flexera.com/t5/InstallShield-Knowledge-Base/How-to-Set-Compatibility-Flags-for-Your-Application/ta-p/4153]. |
| Orphan when | The EXE is missing. |
| Detection | Path check on the value name. |
| Traps | EXEs on removable or network drives; a reinstall to the same path would get the old flags back, which is a reason to remove them rather than a trap. |
| Value | Tidiness, and no surprise "run as administrator" flag if a program reappears at the same path. |
| Risk | Low. |
| Confidence | High. |
| Test PC | 0 values. |
| Fettle today | GAP. |

### 7.7 File extension associations

| Field | Detail |
|---|---|
| Location | `HKCU\Software\Classes\.<ext>` and `HKLM\SOFTWARE\Classes\.<ext>`: the default value (a ProgID) and `OpenWithProgids` values [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/shell/fa-progids]. Explorer's `FileExts\.<ext>\OpenWithProgids` under `HKCU\...\Explorer`. |
| Orphan when | The named ProgID is not registered in the merged view. |
| Detection | Look up the ProgID in HKCU then HKLM Classes. A default of `CLSID\{guid}` is a CLSID reference. |
| Traps | `CLSID\{guid}` defaults (4 on the test PC); `AppX` ProgIDs; per-user ProgIDs of other accounts; `UserChoice` keys, which the UserChoice Protection Driver guards and Fettle never touches (REFERENCE.md section 6); `txtfile` is used by installers but not registered on build 26300. |
| Value | Low: a generic icon or a dead "Open with" entry. |
| Risk | Low for `OpenWithProgids` values (value delete). Changing an extension's default value is a write, not a cleanup: report only. |
| Confidence | High. |
| Test PC | 4 dangling defaults (1 Windows, 3 Git), 0 dangling `OpenWithProgids`. |
| Fettle today | GAP. |

### 7.8 ProgID, Applications and protocol handler commands

| Field | Detail |
|---|---|
| Location | `<Classes>\<ProgID>\shell\<verb>\command`, `<Classes>\Applications\<exe>\shell\<verb>\command`, URL protocol keys with a `URL Protocol` value, where `<Classes>` is `HKCU\Software\Classes` or `HKLM\SOFTWARE\Classes` (read through the merged view, deleted only through the real hive path, never through `HKCR`). |
| Orphan when | Every verb's program is missing and no verb uses `DelegateExecute`. |
| Detection | Resolve each command (5.1). The group is the ProgID key, `OpenWithProgids` values that name it, and its `Applications` key. |
| Traps | `"%1"` commands; `DelegateExecute` verbs; host commands; `perfmon` without extension; rundll32 modules without `.dll` (`ms-rdx-document`, which works); bare names found by search path; darwin descriptors in a `command` value; Windows protocol handlers owned by TrustedInstaller. A dead `DefaultIcon` alone does not make a ProgID dead; it goes with the group (721 checked on the test PC, 0 dead). |
| Value | Dead menu verbs disappear. A protocol handler that points at a plantable missing EXE can be launched from a web page, so removing it has security value. |
| Risk | Low in HKCU, moderate in HKLM. |
| Confidence | High once every verb is judged. |
| Test PC | 509 commands, 0 dead. The first probe reported 1 (`ms-rdx-document`); it was the resolver's error. |
| Fettle today | GAP. |

### 7.9 COM classes (CLSID) and phantom COM

| Field | Detail |
|---|---|
| Location | `HKLM\SOFTWARE\Classes\CLSID` (64-bit), `HKLM\SOFTWARE\Classes\WOW6432Node\CLSID` (32-bit; never addressed through the `HKLM\SOFTWARE\WOW6432Node\Classes` link), `HKCU\Software\Classes\CLSID`; values `InprocServer32`, `LocalServer32`, `LocalServer32\ServerExecutable`, `InprocHandler32` [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/com/inprocserver32] [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/com/localserver32]. |
| Orphan when | The server file is missing in both views, and the class has no darwin descriptor, no surrogate `AppID`, and no `TreatAs`. |
| Detection | Resolve the server value. `LocalServer32` may carry arguments and COM adds ` -Embedding`; `ServerExecutable` is unquoted. For .NET classes (`mscoree.dll` with `Assembly` and `CodeBase`), judge `CodeBase` and treat GAC assemblies as cannot-tell. Group: the CLSID key; `ProgID` and `VersionIndependentProgID` keys that point back; `Interface` keys whose `ProxyStubClsid32` is this CLSID; the `TypeLib` if its file is also missing; every shell list that names the CLSID (7.16, 7.26). Remove the group only if every member is dead. The class's `AppID` key is listed in the report but never deleted: AppID is shared between the views, can also be named by `AppID\<exe>` keys, and holds DCOM `LaunchPermission` and `AccessPermission`, which are security configuration (321 of 506 GUID AppIDs on the test PC hold one). A leftover AppID without its class is inert. |
| Never offered | A CLSID that any security or logon list names, in either view: `AMSI\Providers`, `Authentication\Credential Providers`, `Credential Provider Filters`, `PLAP Providers`, `Winlogon\GPExtensions`, `ShellServiceObjects`, and any key under the hard deny list (9.2). Defender's AMSI provider lives in a versioned `%PROGRAMDATA%\Microsoft\Windows Defender\Platform\<version>` folder, so a scan during a platform update could see it missing; TrustedInstaller ownership protects Defender's key, but a third-party antivirus provider would have no such protection [MEASURED: test PC, build 26300, owner and server of the one AMSI provider]. |
| Traps | Section 5.2 rows 1 to 4; HKLM references to HKCU registrations; classes with only ProgID or AppID data and no server (not orphans). |
| Value | Plantable (5.4): removing the dead group closes the file-plant vector for every process that still requests the class. It does not change the HKCU-override vector, which works for any CLSID. Otherwise tidiness only. |
| Risk | Moderate. |
| Confidence | High for third-party groups with every member dead. |
| Test PC | 6 dead: 4 Edge Update proxy registrations (non-Windows, not plantable), 2 Windows. |
| Fettle today | GAP. |

### 7.10 Type libraries

| Field | Detail |
|---|---|
| Location | `HKLM\SOFTWARE\Classes\TypeLib\{libid}\<version>\<lcid>\win32`, `win64`, and `arm64` on ARM64 PCs, plus the HKCU equivalent (shared between views through the `Classes\WOW6432Node\TypeLib` link). |
| Orphan when | The file is missing after removing a `\<n>` resource suffix. |
| Detection | 5.1 step 3. |
| Traps | Resource index (44 paths on the test PC); `HELPDIR` and `FLAGS` subkeys; several versions under one library ID. |
| Value | None on its own. |
| Risk | Moderate if removed alone: marshaling of automation interfaces reads it. |
| Confidence | High for the file check. |
| Test PC | 442 paths, 0 dead, 14 cannot-tell. |
| Fettle today | GAP. Only as part of a CLSID group. |

### 7.11 Interfaces

| Field | Detail |
|---|---|
| Location | `HKLM\SOFTWARE\Classes\Interface\{iid}` and `HKLM\SOFTWARE\Classes\WOW6432Node\Interface\{iid}` (separate per view), plus HKCU: `ProxyStubClsid32`, `TypeLib`. |
| Orphan when | `ProxyStubClsid32` names an unregistered CLSID and the interface's TypeLib is missing. |
| Detection | CLSID lookup in both views. |
| Traps | Malformed inbox values (doubled braces) on the test PC; the standard marshalers are registered by Windows. |
| Value | None on its own. |
| Risk | Moderate. |
| Confidence | Medium. |
| Test PC | 51,399 keys, 18 dangling, all Windows. |
| Fettle today | GAP. Keep report-only except inside a CLSID group. |

### 7.12 Run and RunOnce

| Field | Detail |
|---|---|
| Location | `HKCU` and `HKLM\Software\Microsoft\Windows\CurrentVersion\Run`, `RunOnce`, the WOW6432Node `Run`, and `Policies\Explorer\Run`. `RunOnceEx` (absent on the test PC) is report-only: its entries are transient setup steps. |
| Orphan when | The program (or the host's argument) is missing. |
| Detection | 5.1, including hosts. Windows deletes a `RunOnce` value before running it; a name starting with `!` defers the deletion until after the command runs, so a failed command can be tried again at the next start [INFERENCE: the page says that without the prefix a failed command is not asked to run again]; `*` runs it in Safe Mode; HKLM `RunOnce` runs only when members of the Administrators group log on; the command line is limited to 260 characters [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/setupapi/run-and-runonce-registry-keys]. |
| Traps | A dangling `RunOnce` is usually transient; `Policies\Explorer\Run` comes back from Group Policy (report only); removable drives. |
| Value | Removes failing autostarts and rundll32 error dialogs. An HKLM `Run` value pointing at a plantable path runs in every user's session, administrators included, so removal has security value [INFERENCE: Run values start in the context of each user who logs on]. |
| Risk | Low. Delete with a `regvalue` action of kind `Delete`, which the `run-key` deny rule allows (a write rule) and which journals the one value. Never with `regkey` "values" mode: it skips the deny list, and its undo re-imports the whole Run key as it was at export time, bringing back autostarts that the user, an uninstaller or antivirus removed later (9.1). Remove the matching `StartupApproved` value in the same step. |
| Confidence | High. |
| Test PC | 2 values, 0 orphans. |
| Fettle today | `startup.*` items disable entries through `StartupApproved` and never delete. Removal of dead entries is a GAP. Show dead entries in the Startup category with a "program missing" note. |

### 7.13 StartupApproved

| Field | Detail |
|---|---|
| Location | `HKCU` and `HKLM\Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run`, `Run32`, `StartupFolder`. |
| Orphan when | No matching Run value (`Run32` matches the WOW6432Node Run key) or Startup folder item (both the user's and the common Startup folder). |
| Detection | Name match. |
| Traps | Fettle's own `startup.*` disables write here, and their journal entries must keep working. |
| Value | Tidiness in Task Manager's Startup list. |
| Risk | Low. One value, deleted through a `regvalue` action. |
| Confidence | High. |
| Test PC | 1 value, 0 orphans. |
| Fettle today | GAP. |

### 7.14 Services and drivers

| Field | Detail |
|---|---|
| Location | `HKLM\SYSTEM\CurrentControlSet\Services\<name>`: `ImagePath`, `Parameters\ServiceDll`. |
| Orphan when | The binary is missing. |
| Detection | Kernel path rules (5.1 step 6); svchost-hosted services are judged by `ServiceDll`. |
| Traps | Kernel and relative paths (407 naive false positives); boot drivers; filter drivers listed in device class `UpperFilters` and `LowerFilters`, where removing the service breaks the device stack and can stop Windows from booting [INFERENCE: a filter listed for a class but not loadable fails the stack]. |
| Value | A service whose missing binary is plantable is a privilege escalation path. |
| Risk | High. `HKLM\SYSTEM` is a Fettle deny root, and REFERENCE.md section 6 refuses service managers. |
| Confidence | High for the file check. |
| Test PC | 723 services, 0 dead. |
| Fettle today | GAP. Report only, with the plantable warning when it applies. |

### 7.15 Scheduled tasks

| Field | Detail |
|---|---|
| Location | Task Scheduler (`Get-ScheduledTask`); the registry cache under `HKLM\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Schedule\TaskCache` must never be edited directly. |
| Orphan when | An Exec action's program is missing. |
| Detection | Resolve `Execute` with `Arguments`; COM handler actions go through the CLSID check. |
| Traps | COM actions (158 on the test PC); host commands; bare names (`BthUdTask.exe`); Windows tasks for features not installed (`USO_UxBroker`). |
| Value | Fewer failing runs; plantable targets are a security issue (tasks often run as SYSTEM). |
| Risk | Moderate. |
| Confidence | High for Exec actions. |
| Test PC | 96 Exec actions, 1 dead (Windows). |
| Fettle today | `task.*` disables non-Microsoft tasks. Report dead actions and offer the existing disable item; unregistering stays out unless the task's XML is exported first (Open questions). |

### 7.16 Shell extensions, context menus and overlays

| Field | Detail |
|---|---|
| Location | `shellex\ContextMenuHandlers` (and other handler types) under `*`, `Directory`, `Folder`, `Drive`, `AllFilesystemObjects` and ProgIDs; `...\Explorer\ShellIconOverlayIdentifiers`; `...\Shell Extensions\Approved`; `ShellServiceObjectDelayLoad`; Browser Helper Objects; `ShellExecuteHooks`; property, thumbnail and preview handler lists [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/shell/reg-shell-exts]. |
| Orphan when | The handler CLSID is not registered in the merged view, or is registered with a missing server. |
| Detection | CLSID lookup in HKCU then HKLM, then 7.9. Remove only as part of the CLSID group, or as a single value when the CLSID is not registered anywhere and only one profile exists. |
| Traps | OneDrive overlays (HKLM identifiers, HKCU classes); overlay names with leading spaces used for ordering; the Approved list is an input to the `EnforceShellExtensionSecurity` policy, which reportedly has no effect after Vista [community: https://learn.microsoft.com/en-us/answers/questions/875036/does-the-enforceshellextensionsecurity-policy-work]. |
| Value | Explorer stops trying to load dead handlers; overlay slots may be freed (3); Explorer loads handlers in every session, so plantable ones matter. |
| Risk | Moderate. `shell-extension` deny rules are write rules; overlay and Approved keys sit below the protected `Explorer` key, so deleting their subkeys or values passes the key guard. |
| Confidence | High with the merged-view rule. |
| Test PC | 101 checked, 3 dead (Windows), 7 overlay false positives avoided. |
| Fettle today | GAP. Leave the Approved list alone (Windows-owned entries, policy input). |

### 7.17 Firewall rules for missing programs

| Field | Detail |
|---|---|
| Location | `HKLM\SYSTEM\CurrentControlSet\Services\SharedAccess\Parameters\FirewallPolicy\FirewallRules` (deny root); readable through `Get-NetFirewallApplicationFilter`. |
| Orphan when | The rule's program is missing. |
| Detection | Path check after expanding `%SystemRoot%`; skip `System` and `Any`. |
| Traps | Inbox rules for removed features; Group Policy and Intune rules, which come back. |
| Value | Tidiness. An enabled allow rule for a plantable path is a small security issue. |
| Risk | Moderate, and firewall configuration is security configuration: changing it belongs to a hardening tool, not to Fettle. |
| Confidence | High. |
| Test PC | 286 rules with paths, 10 dead, all Windows and disabled. |
| Fettle today | `net.firewall` resets everything (high risk). Targeted removal: report only. |

### 7.18 Help files

| Field | Detail |
|---|---|
| Location | `HKLM\SOFTWARE\Microsoft\Windows\HTML Help`, `HKLM\SOFTWARE\Microsoft\Windows\Help` (values: file name, data: folder). |
| Orphan when | The file is missing from the named folder. |
| Detection | Join folder and value name. |
| Traps | Old 16-bit style entries with relative folders. |
| Value | None a user notices. |
| Risk | Low. |
| Confidence | High. |
| Test PC | 4 entries, all present. |
| Fettle today | GAP. Low priority; offer only third-party entries. |

### 7.19 Fonts

| Field | Detail |
|---|---|
| Location | `HKLM\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Fonts` and the per-user `HKCU` key (per-user fonts in `%LOCALAPPDATA%\Microsoft\Windows\Fonts`). |
| Orphan when | The font file is missing. |
| Detection | Bare names are relative to %WINDIR%\Fonts; full paths as given. |
| Traps | Font names with collection files; per-user fonts. |
| Value | A stale entry in font lists. |
| Risk | Low for per-user fonts; moderate for HKLM. Never for files under %WINDIR%. |
| Confidence | High. |
| Test PC | 153 entries, all present. |
| Fettle today | GAP. HKCU only. |

### 7.20 Sound events

`HKCU\AppEvents\Schemes\Apps\<app>\<event>\.Current` holds a WAV path. A missing file means the event is silent. The value is a user setting, and clearing it is a write. Not offered. Test PC: 98 entries, all present [MEASURED: test PC, build 26300, probe-main.ps1]. Fettle today: GAP, by design.

### 7.21 Event log sources

`HKLM\SYSTEM\CurrentControlSet\Services\EventLog\<log>\<source>` with `EventMessageFile`, `CategoryMessageFile` and `ParameterMessageFile`. A missing file makes Event Viewer say the description cannot be found. The key is in a deny root, the files are usually Windows', and the one measured case (`UsbccidDriver.dll`) is kept in the component store. Report only. Test PC: 451 sources, 1 dead (Windows).

Manifest-based providers are registered elsewhere: `HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\WINEVT\Publishers\{guid}` (`MessageFileName`, `ResourceFileName`, `ParameterFileName`) and `WINEVT\Channels`. That key is not under a deny root, and its Windows publisher keys are owned by Administrators, so neither the key guard nor the owner rule would stop a delete. Test PC: 959 publishers, 2 dead (Windows, 5.2). Add `WINEVT` to the hard deny list (9.2) and keep it report-only.

### 7.22 Windows Installer registration

| Field | Detail |
|---|---|
| Location | `HKLM\SOFTWARE\Classes\Installer\Products`, `Features`, `Components`, `UpgradeCodes`, `Patches`; `HKCU\Software\Microsoft\Installer\Products` (per-user); `HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Installer\UserData\<SID>\Products` and `Components`; `...\Installer\Folders`. Product codes appear as packed GUIDs. |
| Orphan when | A registered product's cached package (`LocalPackage` under %WINDIR%\Installer) is gone, or a component client names a product that is not installed. |
| Detection | Only through the MSI API: `MsiEnumProductsEx`, `MsiQueryProductState`, `MsiGetProductInfoEx` (`LocalPackage`, `InstallLocation`), `MsiGetComponentPath` [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/api/msi/nf-msi-msigetproductinfoexw] [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/api/msi/nf-msi-msigetcomponentpathw]. |
| Traps | Packed GUIDs; per-user products (10 of 14 on the test PC); the all-zero product code that marks permanent components; advertised products [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/msi/advertisement]; Office Click-to-Run. |
| Value | Real when it blocks an install or uninstall, but the right fix is Windows' own repair path or the vendor's removal tool (2.3). |
| Risk | High (the MSIZap lesson, 2.3). |
| Confidence | High through the API. |
| Test PC | 14 products, 6,973 components, 0 orphans. 10 of the 14 (the Python packages) are registered per user: they appear under `HKCU\Software\Microsoft\Installer\Products` and `Installer\UserData\<user SID>`, not under `HKLM\SOFTWARE\Classes\Installer\Products`, which holds the other 4 [MEASURED: test PC, build 26300, registry reads of the three keys during the revision]. A scan of the HKLM product key alone would miss them, and one that compared HKLM Uninstall keys with it would call them orphans. |
| Fettle today | GAP. Report only. Pointer on Windows 11: Settings > Apps > Installed apps (Repair, Reset, Uninstall) and the vendor's removal tool; the Program Install and Uninstall troubleshooter only on Windows 10 or where `msdt.exe` exists. `%WINDIR%\Installer` is already off limits, and `Classes\Installer` (including `Dependencies`) and `CurrentVersion\Installer` (including `UserData`) go on the hard deny list (9.2). |

### 7.23 Vendor keys left by uninstalled programs

| Field | Detail |
|---|---|
| Location | `HKCU\Software\<Vendor>`, `HKLM\SOFTWARE\<Vendor>`, `HKLM\SOFTWARE\WOW6432Node\<Vendor>`. |
| Orphan when | No installed program uses it. The registry cannot show this. |
| Detection tried | Match top-level key names against Uninstall `Publisher` and `DisplayName`, excluding `Classes`, `Clients`, `Policies`, `RegisteredApplications`, `WOW6432Node` and `Microsoft`. |
| Traps (all measured) | Windows and Defender write `NativeMessagingHosts` keys under `Google` and `Mozilla` for their own browser components even when those browsers are absent (`com.microsoft.browsercore` is TrustedInstaller-owned, the Defender host keys SYSTEM-owned); installed apps write `HKCU\Software\Google\Chrome\Extensions\<id>` keys for Chrome extensions; inbox keys `Intel`, `ODBC`, `OEM`, `OpenSSH`, `Partner`, `Setup`, `DefaultUserEnvironment` and HKCU `appdatalow`; installed tools under other names (`GitForWindows` for Git); an installed desktop app's browser-extension bridge writes `NativeMessagingHosts` keys under several browser vendors that are not installed (`ArcBrowser`, `BraveSoftware`, `Chromium`, `Island`, `Palo Alto Networks`, `Vivaldi`); test framework keys (`Pester`); an empty `ChangeTracker` key. |
| Value | Tidiness and some privacy (settings of a removed program). |
| Risk | Moderate to high by heuristic. |
| Confidence | Low: 22 of 22 name mismatches were false positives on the test PC [MEASURED: test PC, build 26300, probe-main.ps1 vendor heuristic, run twice with the same 22 names; Get-ChildItem of each key's subkeys and the author's review of what wrote them]. |
| Fettle today | GAP. Not offered here. Handle in `07-uninstall-leftovers.md`, from a program Fettle saw uninstalled or the user names, with scoring like Bulk Crap Uninstaller's (section 8). See 07 section 8: keys recorded before "Uninstall with Fettle" runs (07, 8.3) are offered after the uninstall through this document's tier 2 (07, 5.16). For programs removed before Fettle ran, 07's named search (07, 8.4) found the same `NativeMessagingHosts` traps listed above: 3 of its 5 exact-name false hits were `<Publisher>\<Product>` keys of browsers that were never installed. Such keys stay report only until that search passes an aged-VM test, and afterwards only keys with no value pointing to an existing file and no shared-registration subkey are offered. |

### 7.24 Active Setup

| Field | Detail |
|---|---|
| Location | `HKLM\SOFTWARE\Microsoft\Active Setup\Installed Components\<GUID>` (both views): `StubPath`, run once per user at logon. |
| Orphan when | The `StubPath` program is missing. |
| Detection | 5.1 with hosts. |
| Traps | Non-path stubs (`/UserInstall`, `U`); versioned paths (Edge's `setup.exe` under a version folder); `>`-prefixed keys. |
| Value | Low; plantable stubs run in every new user's session. |
| Risk | Low. Deleting the component key passes the key guard; the `active-setup` value rule is not consulted for keys, and as a write rule it would allow deletes anyway. Delete in both views when both hold the GUID. |
| Confidence | High. |
| Test PC | 22 components, 10 stubs, 0 dead. |
| Fettle today | GAP. |

### 7.25 Forbidden even when dangling

Image File Execution Options, SilentProcessExit, Winlogon (`Userinit`, `Shell`, notification packages and `GPExtensions`), AppInit (`AppInit_DLLs`, `Load`, `Run` under `Windows NT\CurrentVersion\Windows`) and Defender settings carry `all` rules in `$script:FettleRegValueDeny`: no write and no delete. Credential providers, netsh helpers and the error-reporting debugger keys carry write rules, but they sit on the logon and network paths and an orphan there is either harmless or a sign of tampering; deleting evidence is the wrong response. LSA packages, Winsock providers, print monitors, `AppCertDlls` and KnownDLLs are under `HKLM\SYSTEM`. None of these are offered. Test PC: 0 IFEO `Debugger` values.

Other locations under `SOFTWARE` that are not in `$script:FettleRegValueDeny` today and must be forbidden too:

| Location | Why | Test PC |
|---|---|---|
| `Microsoft\AMSI\Providers` and the CLSIDs it names | Antimalware scan interface; removing a provider weakens scanning (ATT&CK T1562) | 1 provider, present |
| `Windows\CurrentVersion\Authentication\Credential Provider Filters`, `PLAP Providers` (next to `Credential Providers`) | Logon user interface | 2 and 1, present |
| `Microsoft\Cryptography\OID` (SIP functions) and `Cryptography\Providers\Trust` | Signature checks (Authenticode subject interface packages and trust providers) | 120 `Dll` values per view and 97 trust DLLs, present |
| `Windows NT\CurrentVersion\AppCompatFlags\InstalledSDB` and `\Custom` | Application shimming (ATT&CK T1546.011, which names both keys) [VERIFIED: https://attack.mitre.org/techniques/T1546/011/] | absent; empty |
| `Windows NT\CurrentVersion\Drivers32` (both views) | Codecs loaded into media programs | 21 values per view, present |
| `Microsoft\Office test\Special\Perf` (HKCU and HKLM) | Office loads the DLL at start; ATT&CK T1137.002 (Office Test) names both keys [VERIFIED: https://attack.mitre.org/techniques/T1137/002/] | absent |
| `Windows\Windows Error Reporting\RuntimeExceptionHelperModules` (and `Hangs`, already a write rule) | DLLs loaded by Windows Error Reporting | 6 values, present |
| `Windows\CurrentVersion\WINEVT` | Event publishers and channels (7.21) | 959 publishers, 2 dead (Windows) |

A CLSID group is never offered when any of these lists names its CLSID (7.9). Deleting a dead entry here would not be cleaning; it would be changing security configuration, which belongs to a security tool, not to Fettle. The verdict is the same whether the entry looks dead or not.

### Categories added after review

The first version left out several user-visible orphan kinds that a thorough catalog would expect. Each is measured in 6.5.

### 7.26 Explorer namespace and navigation-pane entries

| Field | Detail |
|---|---|
| Location | `...\CurrentVersion\Explorer\Desktop\NameSpace\{clsid}`, `MyComputer\NameSpace`, `ControlPanel\NameSpace` in HKLM (both views) and HKCU; navigation-pane roots in `HKCU\Software\Classes\CLSID\{clsid}` with `System.IsPinnedToNameSpaceTree` and an `Instance\InitPropertyBag\TargetFolderPath`, as cloud-storage apps create them. |
| Orphan when | The CLSID is not registered in the merged view, or its server is missing, or a pinned root's `TargetFolderPath` is missing on a judged volume. |
| Detection | CLSID lookup in HKCU then both HKLM views, then 7.9. |
| Traps | Windows entries for removed features (ControlPanel "Company Settings Sync" on the test PC, SYSTEM-owned); cloud folders on removable or network locations; roaming profiles (5.5). |
| Value | A dead "This PC" or navigation-pane entry left by an uninstalled cloud-storage app disappears. Users notice these. |
| Risk | Low in HKCU, moderate in HKLM. Remove the namespace subkey together with the CLSID group. |
| Test PC | 1 dead entry (Windows); 1 HKCU pin (OneDrive, present). |
| Fettle today | GAP. Tier 3 for HKLM, Tier 2 for an HKCU pin whose class and target are both dead. |

### 7.27 Registered applications and default-app capabilities

| Field | Detail |
|---|---|
| Location | `HKLM\SOFTWARE\RegisteredApplications` (shared between views) and `HKCU\Software\RegisteredApplications`: value name is the app, data is the path of its `Capabilities` key; `Clients\StartMenuInternet\<name>` (browser registrations, `shell\open\command`). |
| Orphan when | The `Capabilities` key is missing in the same hive (64-bit view), or every program its associations name is missing; for `StartMenuInternet`, the open command is missing. |
| Traps | Reading through the 32-bit view (1 false positive on the test PC); `AppX...` values that name Capabilities of older package versions (5 on the test PC, AppX-owned, skip); Bulk Crap Uninstaller treats these as leftovers of a named program (`RegisteredApplicationsFinder`, section 8). |
| Value | Ghost entries leave Settings > Apps > Default apps. |
| Risk | Low (one value, journaled). |
| Test PC | 56 values, 0 real orphans; 2 browser registrations, present. |
| Fettle today | GAP. Tier 2. |

### 7.28 Control Panel applets

`HKLM` and `HKCU\Software\Microsoft\Windows\CurrentVersion\Control Panel\Cpls` hold `.cpl` paths; `ControlPanel\NameSpace` holds CLSID-based applets (7.26). A missing `.cpl` leaves a dead icon. Low risk, value delete, Tier 2. Test PC: no `Cpls` values. Fettle today: GAP.

### 7.29 New-menu templates (ShellNew)

`<Classes>\.<ext>\ShellNew` or `<Classes>\.<ext>\<ProgID>\ShellNew` with `FileName` (a template, searched in `%WINDIR%\ShellNew` and the Templates folders), `Command`, `NullFile` or `Data`. A missing template or command leaves a broken "New" menu entry. Judge `FileName` and `Command` only; `NullFile` and `Data` have nothing to miss. Low risk, Tier 2, removed with the extension's ProgID group or alone in HKCU. Test PC: 4 keys, 0 dead. Fettle today: GAP.

### 7.30 AutoPlay handlers

`HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Explorer\AutoplayHandlers\Handlers\<name>` (shared) with `InvokeProgID` and `InvokeVerb`, or `ProgID` plus a CLSID, and `EventHandlers\<event>` values that name handlers. A handler whose ProgID or CLSID is gone shows a dead AutoPlay choice. Trap: inbox handlers name the internal pseudo ProgID `Shell.AutoplaySpecial`, which is not registered (4 on the test PC, SYSTEM and TrustedInstaller keys); 5.3 rule 5 keeps them. Moderate risk (HKLM), Tier 3 with the CLSID or ProgID group. Test PC: 19 handlers, 0 third-party orphans. Fettle today: GAP.

### 7.31 Notification settings of removed apps

`HKCU\Software\Microsoft\Windows\CurrentVersion\Notifications\Settings\<AppUserModelID>` stores per-app notification choices. For packaged apps the name starts with the package family name (`<name>_<publisher hash>!App`), so "not installed" can be checked with `Get-AppxPackage`; desktop AUMIDs cannot be judged and are "cannot tell". Removing a stale key only tidies Settings > Notifications. Low risk, Tier 1 (a settings cache). Test PC: 5 keys (3 packaged, all installed; 2 desktop). Fettle today: GAP.

### 7.32 Office and VSTO add-ins

`Software\Microsoft\Office\<app>\Addins\<ProgID>` in HKCU and HKLM (both views), with `LoadBehavior` and, for VSTO, a `Manifest` path. A dead add-in makes Office report a load error at start. Judge the ProgID's server or the manifest path (`|vstolocal` suffix stripped). Low risk in HKCU, moderate in HKLM; Tier 2. Test PC: Office not installed, 0 entries. Fettle today: GAP.

### 7.33 Browser native messaging hosts

`Software\Google\Chrome\NativeMessagingHosts\<name>`, `Microsoft\Edge\...`, `Mozilla\NativeMessagingHosts\<name>` and other Chromium vendors, in HKCU and HKLM: the default value is the path of a JSON manifest, which names the host program. Orphan when the manifest is missing, or the manifest exists and its `path` is missing. Traps: Windows and Defender hosts (TrustedInstaller and SYSTEM keys); hosts written for browsers that are not installed are not orphans while their manifest exists (7.23). Low risk in HKCU, Tier 2. Test PC: 6 hosts with a manifest path, 0 dead. Fettle today: GAP.

### 7.34 Packaged-app registry left in the real HKCU

Packaged apps with `RegistryWriteVirtualization` disabled or with flexible-virtualization excluded keys leave real HKCU keys after uninstall (2.4). They are leftover data, not dangling references, so this feature cannot find them; `07-uninstall-leftovers.md` can, from the removed package's manifest. Fettle today: GAP (07).

### 7.35 Dead PATH folders (machine and user `Path`)

The first version of this note used PATH only to resolve bare file names (5.1 step 7) and kept "PATH cleanup" refused in R7 (now narrowed) for the reasons REFERENCE.md section 6 gives for CCleaner-style Tools features. Those reasons are about tools that add, reorder and rewrite PATH freely. This section evaluates a much narrower action: remove only the segments that name a folder which is missing on a judged local volume, from two registry values, and keep every other character of the value as it was. It starts report-only.

| Field | Detail |
|---|---|
| Location | Machine: `HKLM\SYSTEM\CurrentControlSet\Control\Session Manager\Environment`, value `Path`. User: `HKCU\Environment`, value `Path`. Both are normally `REG_EXPAND_SZ`. The `Environment` keys of `HKU\.DEFAULT` and the service accounts (S-1-5-18, -19, -20) and the Default user hive are out of scope (5.5). |
| Orphan when | One segment, after the expansion Windows itself would do (7.35.2), is an absolute path on a judged volume (5.1 step 10) and `GetFileAttributes` fails with file-not-found or path-not-found. |
| Detection | 7.35.4 (per segment) and 7.35.5 (per value). Read the raw value with `DoNotExpandEnvironmentNames`, never Fettle's own `$env:Path` and never `[Environment]::GetEnvironmentVariable(..., 'Machine')`, which returns the value already expanded. |
| Traps | Variables that Windows does not expand at that step; per-user variables in the machine value; quoted segments, which only `cmd.exe` honours; trailing spaces; relative segments and undefined variables, which resolve against the current folder; placeholder folders that an installed tool creates later; values cut at 1,024 characters by `setx`; removable, network and `subst` drives; Group Policy Preferences that add segments back; installers that change the value between the scan and the write. |
| Value | Tidiness, which nobody sees. Security, when the dead folder is plantable (7.35.1): removing the segment closes a plant point that every process inheriting that PATH searches, elevated and SYSTEM processes included for the machine value. No speed claim. |
| Risk | Low for the user value. Moderate for the machine value: one wrong write changes the PATH of every program started afterwards, and services after the next restart. |
| Confidence | High for the existence check on judged volumes. Medium for the expansion model (7.35.2), which rests on a Microsoft developer blog and was not tested with a write. |
| Test PC | 16 segments (9 machine, 7 user), 0 dead, 0 duplicates in the registry values (7.35.3). |
| Fettle today | GAP. REFERENCE.md section 3 puts the machine value inside the `HKLM\SYSTEM` deny zone, and the `HKCU\Environment` allowlist admits only two telemetry opt-outs. Both need narrow exceptions (7.35.7). |

#### 7.35.1 Why a dead segment matters

- **What reads PATH.** `CreateProcess` searches PATH for a program named without a folder [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-createprocessw]. The DLL loader's standard search order for unpackaged apps ends with "the directories that are listed in the `PATH` environment variable", after the application folder, the system folders and the current folder [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/dlls/dynamic-link-library-search-order]. `cmd.exe` searches it for commands.
- **Planting.** A DLL that a program asks for by name and that exists nowhere earlier in that order is looked for in every PATH folder. MITRE lists "Path Interception by PATH Environment Variable" (T1574.007, version 2.0, modified 3 November 2026) and phantom DLL hijacking under T1574.001 (version 3.0); T1574.007's audit mitigation says to "find and eliminate path interception weaknesses in ... the PATH environment variable" [VERIFIED: https://attack.mitre.org/techniques/T1574/007/] [VERIFIED: https://attack.mitre.org/techniques/T1574/001/]. Microsoft's security response team treats DLL planting through PATH directories as "won't fix", and adds that a world-writable directory exposed via PATH "is a bigger issue" than one planting case [VERIFIED: https://www.microsoft.com/en-us/msrc/blog/2018/04/triaging-a-dll-planting-vulnerability, 4 April 2018].
- **Who can create the missing folder.** The system drive root lets Authenticated Users create folders, and %PROGRAMDATA% lets Users create files and folders (02 section 16; 5.4). With the rules of 7.35.4 run over in-memory segment strings, `%SystemDrive%\NoSuchVendor\bin` and `%PROGRAMDATA%\NoSuchVendor\bin` in the machine value came out "missing, plantable" (Authenticated Users and Users can create the nearest existing folder), `%ProgramFiles%\NoSuchVendor\bin` written as a literal drive path came out "missing" (only administrators can create it), and `%SystemDrive%\NoSuchVendor\bin` in the user value came out plantable by Authenticated Users, that is, by other accounts too [MEASURED: test PC, build 26300, probe-synthetic.ps1: the 7.35.4 rules over in-memory strings, Get-Acl on the nearest existing folder; nothing written].
- **Consumers.** The user value is appended to the machine value [VERIFIED: https://devblogs.microsoft.com/oldnewthing/20231212-00/?p=109137, Microsoft developer blog]. Every process of every user inherits the machine value. LocalSystem, LocalService and NetworkService get it too, plus their own user value, which on the test PC is `%USERPROFILE%\AppData\Local\Microsoft\WindowsApps;` (present) [MEASURED: test PC, build 26300, reads of `HKU\.DEFAULT\Environment` and `HKU\S-1-5-18`, `-19`, `-20\Environment`]. A user's elevated programs inherit that user's value. So a plantable dead machine segment reaches SYSTEM services and elevated programs; a plantable dead user segment reaches that user's elevated programs.
- **Fettle's own exposure.** None: Fettle resolves system tools in System32 only (REFERENCE.md section 3, Tools).
- **Boundary.** Fettle removes dead segments. It does not report or change live PATH folders that standard users can write, does not change folder permissions, and does not reorder, add or de-duplicate segments. Auditing live PATH folders is hardening, which belongs to a security tool, not to Fettle.

#### 7.35.2 How Windows builds PATH, and what that means for expansion

Raymond Chen describes the order in which Windows builds a user's environment from the registry: core system variables (`ALLUSERSPROFILE`, `ProgramData`, `PUBLIC`, `SystemDrive`, `SystemRoot`); system `REG_SZ` values; system `REG_EXPAND_SZ` values; core user variables (`APPDATA`, `COMPUTERNAME`, `LOCALAPPDATA`, `ProgramFiles`, `USERPROFILE`); user `REG_SZ` values; user `REG_EXPAND_SZ` values; account variables (`USERDNSDOMAIN`, `USERDOMAIN`, `USERNAME`). A `REG_EXPAND_SZ` value "cannot depend on variables set elsewhere within the same step or by a future step" [VERIFIED: https://devblogs.microsoft.com/oldnewthing/20231212-00/?p=109137, Microsoft developer blog, 12 December 2023]. `ExpandEnvironmentStrings` leaves a name it cannot find as `%name%` [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/api/processenv/nf-processenv-expandenvironmentstringsw].

Consequences [INFERENCE: from that order; not tested, because it needs a registry write]:

- In the machine value, only `%SystemRoot%`, `%SystemDrive%`, `%ProgramData%`, `%ALLUSERSPROFILE%`, `%PUBLIC%` and machine `REG_SZ` variables expand reliably. `%ProgramFiles%`, `%USERPROFILE%`, `%LOCALAPPDATA%` and `%windir%` (a machine `REG_EXPAND_SZ` value, so the same step) may stay literal.
- In the user value, those plus machine `REG_EXPAND_SZ` values, the core user variables and user `REG_SZ` values expand. `%USERNAME%` and `%ProgramFiles(x86)%` are not on the list.
- A segment that keeps a literal `%name%` is a relative path to every program that searches it (7.35.3, experiment). Fettle running elevated would expand the same text to a real folder and judge the wrong path. The resolver therefore expands only with a table of the variables defined before that step, read from known folders and the registry, never from its own process environment. Any other `%name%` makes the segment "cannot tell".
- Per-user variables in the machine value are "cannot tell" twice over: they are not defined at that step, and they would name a different folder for every account (5.1 step 1).

#### 7.35.3 Measurements on the test PC

| Value | Kind, length | Segments | Notes |
|---|---|---|---|
| Machine `Path` | `REG_EXPAND_SZ`, 239 characters | 9, all present | 5 Windows segments: `%SystemRoot%\system32`, `%SystemRoot%`, `%SystemRoot%\System32\Wbem`, `%SYSTEMROOT%\System32\WindowsPowerShell\v1.0\`, `%SYSTEMROOT%\System32\OpenSSH\`. 4 third-party segments (Git `cmd`, GitHub CLI, Node.js, WSL), all stored as literal drive paths under %ProgramFiles%, not as `%ProgramFiles%`. 5 segments end in a backslash. No empty, quoted or duplicate segment. |
| User `Path` | `REG_EXPAND_SZ`, 428 characters | 7, all present | 1 Windows segment, `%USERPROFILE%\AppData\Local\Microsoft\WindowsApps`, uses the variable. The other 6 (three Python, two VS Code, `%APPDATA%\npm`) store the profile path literally. 3 end in a backslash. No duplicate within the value or with the machine value. |
| `.DEFAULT` and the three service accounts | `REG_EXPAND_SZ` | `%USERPROFILE%\AppData\Local\Microsoft\WindowsApps;` | A trailing semicolon, so Windows itself writes an empty last segment. The folders exist for all three accounts. |
| The probe's own process PATH | 935 characters | 22 | 6 segments that are in neither registry value: a PowerShell 7 package alias folder put in front, and Python, Node.js, two Git `bin` folders and GitHub CLI added at the end by the processes that started the probe. 3 of them repeat a registry segment without its trailing backslash. |

Sources: [MEASURED: test PC, build 26300, probe-path.ps1: RegistryKey reads with `DoNotExpandEnvironmentNames`, `GetFileAttributesW`, `GetDriveTypeW` and `QueryDosDeviceW` per segment; `$env:Path` of the probe]. Key permissions: the machine key is owned by SYSTEM, with full control for SYSTEM and Administrators and read for Users (inherited); `HKCU\Environment` is owned by SYSTEM, with explicit full control for the user, SYSTEM and Administrators and read for RESTRICTED and app packages [MEASURED: test PC, build 26300, Get-Acl on both keys]. The machine key holds 15 values, of which `Path` and `PSModulePath` are lists; `HKCU\Environment` holds `Path`, `TEMP`, `TMP` and `OneDrive`. The PC is not domain-joined.

What this shows: the process environment is not the registry. Parents add, repeat and reorder segments, so judging `$env:Path` would offer segments that are in no value Fettle could change. A near-fresh PC has nothing to remove. How many dead segments an aged PC has was not measured: no aged virtual machine was available to this research, so R8 item 11 asks for it. Uninstallers that add a folder to PATH but do not remove it are the expected source [INFERENCE].

How Windows' search code reads odd segment shapes was tested with a child Windows PowerShell 5.1 process whose PATH was set in memory, own copies of `findstr.exe` and `version.dll` in folders the probe created under the scratch folder, `LoadLibraryW`, `Process.Start` with `UseShellExecute = false` (CreateProcess) and `cmd.exe /c`:

| Segment shape | LoadLibrary | CreateProcess | `cmd.exe` | Existence check on the segment text |
|---|---|---|---|---|
| Folder with a space, unquoted | found | found | found | present |
| Same folder in double quotes | not found (126) | not found (2) | found | present once the quotes are stripped |
| Quoted, with a `;` inside the quotes | not found | not found | found | split at the `;`, so absent |
| Trailing backslash | found | found | found | present |
| Forward slashes | found | found | found | present |
| Trailing space, with or without a backslash before it | not found | not found | not found | present (Win32 strips the trailing space) |
| Relative (`rel`) | found only while the current folder holds `rel\` | same | same | depends on the current folder |
| Undefined variable (`%FETTLE_UNDEF%`) | found only while the current folder holds a folder of that literal name | same | same | depends on the current folder |

[MEASURED: test PC, build 26300, exp-search.ps1; the files and folders were deleted afterwards].

Lessons: quotes work only for `cmd.exe`, so a quoted segment is alive for batch files and dead for the loader; Fettle keeps it. A trailing space makes a segment dead for every consumer while the existence check says "present", so a plain existence check errs toward keeping it, which is the safe direction. An unexpanded variable is not "missing": it is a relative search location, which no Fettle rule can judge.

#### 7.35.4 Per-segment rules

For each segment, in order. The first rule that matches decides.

1. **Split** the raw value at `;`. If any `"` appears, the value goes to 7.35.5 rule 2 first. Keep the index and the exact text of every segment, empty ones included.
2. **Empty** segment: keep, never offered. Windows writes one itself (7.35.3).
3. **Quoted** segment: "cannot tell (quoted)". Judge the unquoted folder only to say whether `cmd.exe` can use it; never offered.
4. **Leading or trailing spaces or dots**, or control characters: "cannot tell (malformed)"; report-only with the note "no program can use this folder name as written".
5. **Variables.** Expand with the step table of 7.35.2 for that value (machine or user), from known-folder APIs and the raw registry values, never from Fettle's environment. Any `%name%` not in the table: "cannot tell (variable not defined when Windows builds this value)". This covers per-user variables in the machine value, variables that expand differently when Fettle runs elevated or as another account, and variables an uninstaller deleted. A literal profile path in the user value is fine: it names one folder whoever expands it. A literal profile path in the machine value is judged like any other absolute path.
6. **Classify** before any file call (5.1 step 0): UNC, `\\?\`, device, WebDAV and URL forms are "cannot tell (network or device)" and are never probed. A path without a drive letter and root is "cannot tell (relative: resolved against the current folder)".
7. **Volume** (5.1 step 10): only fixed, ready, non-`subst` volumes that are not on USB, IEEE 1394, SD, MMC, iSCSI or a mounted VHD count. Anything else: "cannot tell (volume)".
8. **Existence** with `GetFileAttributes` (5.1 step 11): found, whether file, folder or reparse point, means "present"; file-not-found or path-not-found means "missing"; any other error means "cannot tell". Normalize nothing before the call except one trailing backslash, which every consumer accepts.
9. **Windows-owned** (never offered): the folder lies under %WINDIR% (for example `%SystemRoot%\System32\OpenSSH\` after the OpenSSH client capability is removed, or `%SystemRoot%\System32\WindowsPowerShell\v1.0\`), under a Windows folder in Program Files (5.3 rule 3), or the segment is in Fettle's clean-install baseline for that Windows family (the five machine segments and the `WindowsApps` user segment on the test PC), or it is under `%LOCALAPPDATA%\Microsoft\WindowsApps`.
10. **Placeholders of installed tools** (never offered while the owner is installed):

    | Segment | Owner | Owner present when |
    |---|---|---|
    | `%USERPROFILE%\.dotnet\tools` | .NET SDK: "This location is added to the user's path when the SDK is first run", before any tool is installed [VERIFIED: https://learn.microsoft.com/en-us/dotnet/core/tools/global-tools] | `%ProgramFiles%\dotnet\sdk` has a subfolder |
    | `%APPDATA%\npm` | Node.js: the test PC's user value holds it next to Node's machine segment [INFERENCE: written by the Node.js installer; it exists here] | `%ProgramFiles%\nodejs\node.exe` exists |
    | `%USERPROFILE%\go\bin` | Go [ASSUMPTION: Go's installer adds it; not checked] | `%ProgramFiles%\Go\bin\go.exe` exists |

    The table ships with Fettle and grows from the virtual machine tests (R8 item 11). A segment that is a placeholder of a tool that is not installed is a normal orphan.
11. **Plantable**: walk up from the missing folder to the nearest existing folder and use the ACL code of 5.4 (`Test-FettleUserWritablePath`, `Get-FettleAclWriters`). Machine value: plantable when any account other than SYSTEM, Administrators and TrustedInstaller can create files or folders there. User value: plantable when an account other than this user and those three can, for example a dead `%SystemDrive%\Tools\bin` in the user value. A dead folder inside the user's own profile is never plantable for the user value: the user can already write the value itself. Fettle's helpers count every account outside those three and treat all of `%SystemDrive%\Users` as writable (5.4), so the user-value check applies the own-profile rule first and needs a variant that also ignores the user's own SID.
12. **Duplicates**: compare segments after rule 5, case-insensitively, with one trailing backslash removed. When a dead segment occurs more than once in a value, the item removes every occurrence in that value and says how many. A dead segment in both values gives two items, because the machine one needs elevation. Duplicates of live segments are left alone: removing them changes nothing a program sees.

#### 7.35.5 Per-value rules

A value-level finding makes every segment of that value report-only:

1. The kind is not `REG_SZ` or `REG_EXPAND_SZ`. A `REG_SZ` value that contains `%name%` is reported as "Windows does not expand variables in this value", the result of a tool that rewrote it as `REG_SZ` (see below); Fettle does not repair it.
2. A `"` is unbalanced, or a quoted part contains `;`. The split positions are then ambiguous, and a removal could cut a quoted segment in two.
3. The value is exactly 1,024 characters long. `setx` crops anything longer to 1,024 characters and Microsoft warns this "can result in loss of data" [VERIFIED: https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/setx]. A cropped last segment looks like a dead folder; the report says the value may have been cut and that the lost text is not recoverable from the registry.
4. The value is longer than 32,767 characters, the documented maximum for a variable [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/procthread/environment-variables]. On Windows 7 and Vista, a variable over 2,047 characters breaks the environment block that Windows builds, and Microsoft's fix is a hotfix or a restart [VERIFIED: https://support.microsoft.com/kb/2685893]. Raymond Chen describes the same 2,048-character limit in the code that builds the environment from the registry [VERIFIED: https://devblogs.microsoft.com/oldnewthing/20100203-00/?p=15083, Microsoft developer blog, 2010]. Fettle only shortens values, so it can only help there; it still writes on Windows 7 only when the result is under 2,048 characters.
5. The machine is domain-joined: Group Policy Preferences can add "a semicolon-delimited segment to the PATH variable" [VERIFIED: https://learn.microsoft.com/en-us/previous-versions/windows/it-pro/windows-server-2008-R2-and-2008/cc772047(v=ws.11)], so a removed segment may come back at the next refresh. This is a note, not a block.

Fettle must never edit PATH through .NET's environment calls or `setx`. In both .NET Framework 4.x and current .NET, `Environment.GetEnvironmentVariable(name, Machine or User)` reads the value with `GetValue(name)`, which expands it, and `Environment.SetEnvironmentVariable` writes with `RegistryKey.SetValue(name, value)` and then broadcasts `WM_SETTINGCHANGE` [VERIFIED: https://github.com/microsoft/referencesource/blob/main/mscorlib/system/environment.cs] [VERIFIED: https://github.com/dotnet/runtime/blob/main/src/libraries/System.Private.CoreLib/src/System/Environment.Windows.cs]. That overload "stores all string values as `RegistryValueKind.String`, even if they contain expandable references to environment variables" [VERIFIED: https://learn.microsoft.com/en-us/dotnet/api/microsoft.win32.registrykey.setvalue]. A read-modify-write through these calls therefore turns `%SystemRoot%\system32` into a fixed path and `REG_EXPAND_SZ` into `REG_SZ`, the case rule 1 reports. `setx` crops at 1,024 characters and also expands variables [VERIFIED: setx page above].

#### 7.35.6 Writing, broadcasting and undo

Phase 2 only (R9); phase 1 reports.

1. One write per value, however many segments the user ticked. Re-read the raw value and its kind immediately before the write. If either differs from what the analysis read, skip the value and say "PATH changed since the analysis". The registry has no compare-and-swap, so a few milliseconds of race remain [INFERENCE]. Do not write while Windows Installer's `_MSIExecute` mutex is held (R3).
2. Re-resolve each ticked segment. One that is no longer "missing" is dropped from the write and logged ("folder exists now").
3. Build the new value by deleting exactly the ticked segment occurrences and one `;` each. Keep every other character: case, variables, trailing backslashes, empty segments and a trailing `;`. Check that the new value split at `;` equals the old segment list minus the removed indexes, and that it is shorter.
4. Write with `RegistryKey.SetValue(name, value, <original kind>)`. Read it back raw; if it differs, write the old value back at once and stop with an error.
5. Journal a new entry type, `pathvalue`: hive, the whole previous raw value and kind, the value written, and each removed segment with its index and left neighbour. The whole value is kept because a partial journal cannot rebuild a value that was damaged.
6. After all PATH writes of a run, broadcast once: `SendMessageTimeout(HWND_BROADCAST, WM_SETTINGCHANGE, 0, "Environment", SMTO_ABORTIFHUNG, 1000 ms)`. Microsoft says to broadcast `WM_SETTINGCHANGE` with `lParam` "Environment" after changing the environment [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/winmsg/wm-settingchange] [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/procthread/environment-variables]. A broadcast waits for each top-level window, so the total wait "can be up to the value of uTimeout multiplied by the number of top-level windows"; `SMTO_ABORTIFHUNG` skips hung ones [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-sendmessagetimeoutw]. .NET's own call uses 1,000 ms without that flag (sources above).
7. Tell the user what changes when: "Programs you start from now on use the shorter PATH. Programs that are already open, including command prompts, keep the old one. Services use it after the next restart." Explorer is the only common program that reacts to the broadcast; running programs keep the environment they started with [VERIFIED: https://devblogs.microsoft.com/oldnewthing/20150915-00/?p=91591, Microsoft developer blog]. LocalSystem services inherit their environment from `services.exe`, which reads it at boot, so they need a restart [community: https://mskb.pkisolutions.com/kb/821761, an unofficial archive of a retired Windows XP and Server 2003 KB article] [ASSUMPTION: unchanged on Windows 10 and 11]. Other signed-in users get the change at their next sign-in [INFERENCE: the broadcast reaches only the current desktop's windows].
8. Undo. If the current raw value equals the value Fettle wrote, write the whole previous value back with its kind and broadcast. Otherwise re-insert each removed segment after its recorded left neighbour (or at its recorded index when that neighbour is gone), skip segments that are already there, keep every later change, and log both. Undo never removes or reorders anything. An elevated `-Restore` replays only the HKLM copy of the journal (REFERENCE.md section 3). The undo note says plainly when a re-inserted folder is plantable.
9. Restore point: the machine value follows R4 item 4 (an HKLM change). The user value does not need one.

#### 7.35.7 Exceptions REFERENCE.md needs

| Rule today | Exception | Limits |
|---|---|---|
| Section 3, Registry: no value writes under `HKLM\SYSTEM` except `ClearPageFileAtShutdown` and WDigest `UseLogonCredential` | Third exception: `HKLM\SYSTEM\CurrentControlSet\Control\Session Manager\Environment`, value `Path` | Only through a new built-in action, `pathsegment`, which only removes segments that the resolver judged missing, keeps the value kind and adds no text. It is not added to `$script:FettleSystemValueAllow`, so no catalog `regvalue` action, and no catalog loaded with `-CatalogPath`, can write it. The restore check accepts it only in a `pathvalue` journal entry, not in a `regvalue` entry. Elevated. `CurrentControlSet` is a registry link (5.5); this exception names that documented path and nothing else under `HKLM\SYSTEM`. |
| Section 3, Environment variables: `HKCU\Environment` accepts only two telemetry opt-outs | `Path` in `HKCU\Environment`, through `pathsegment` only | `$script:FettleEnvValueAllow` keeps its two names. HKCU only for the signed-in user (5.5). Refuse when `HKCU\Environment` is itself a registry link (9.2 item 5); a user can create links in their own hive. |
| Section 6: "PATH cleanup, context-menu and service managers" refused | Narrow the row (R7) | Still refused: adding, reordering or de-duplicating segments, removing live or "cannot tell" segments, editing `PSModulePath` or any other variable, writing PATH in other users' hives, the Default user hive, `HKU\.DEFAULT` or the service accounts' keys. |
| Linting | New rules | `pathsegment` is dynamic only: the catalog lint refuses it in any catalog item. `dev/fettle_ref.py` and `dev/lint_catalog.py` mirror the two allowed `(key, value)` pairs, like `SYSTEM_VALUE_RESTORE` today. |

#### 7.35.8 Tiers and defaults

- Phase 1: report only, with the plantable flag. Each finding shows the value (machine or user), the segment as written and as Windows would expand it, the reason, the nearest existing folder, and who could create the missing folder.
- Phase 2, after the virtual machine tests (R8 item 11): dynamic items `orphan.<hash>` in the "Abandoned registry entries" category, group "PATH folders", one item per dead segment. Fields: `kind = clean`, `default = false`, `risk` low for the user value and moderate for the machine value, `admin = true` for the machine value, `attack = ["T1112"]`, `os.min = 7601`. Plantable items are listed first with the plain note "A standard user could create this folder. Programs, including ones that run as administrator, would then look in it for programs and DLLs." No item is pre-ticked, and `-Run` takes them only by explicit id (R1).
- Report only, always: every "cannot tell" segment, Windows-owned segments, placeholders of installed tools, value-level findings (7.35.5), live duplicates and empty segments.

## 8. How other tools do it

| Tool | Licence | Approach | Confidence and safety model | Backup | Notes for Fettle |
|---|---|---|---|---|---|
| CCleaner Registry | Proprietary | Scans the whole registry by category: missing shared DLLs, unused file extensions, ActiveX and class issues, type libraries, applications, fonts, application paths, help files, installer, obsolete software, run at startup, start menu ordering, MUI cache [community: https://community.ccleaner.com/t/registry-check-boxes/24075]; later versions add sound events and Windows services [community]. | Category checkboxes; per-issue review is optional. Rules are not published. | Offers a `.reg` file of the selected issues before fixing [community: https://community.ccleaner.com/topic/16691-question-re-ccleaners-backup-option/]. | Scan-the-world model. Several of its categories (Shared DLLs, Installer) are ones this note keeps report-only. |
| Wise Registry Cleaner | Proprietary | Fast and deep scans, custom areas, exclusions; checks invalid ActiveX/COM, obsolete startup entries, invalid software paths and image file execution entries [VERIFIED: https://www.wisecleaner.com/wise-registry-cleaner.html]. | Says it scans safely (the page documents no per-item safety marking); offers automatic cleaning on a daily, weekly, monthly, idle or logon schedule, registry defragmentation, and claims faster boot and shutdown [VERIFIED: same page]. | Automatic backup before cleaning; restore point before defragmentation [VERIFIED: same page]. | IFEO cleaning and scheduled unattended cleaning are both things Fettle refuses. Speed claims meet the criteria in 2.2. |
| Revo Uninstaller | Proprietary | Target-driven: runs the program's uninstaller, then scans for leftovers in Safe, Moderate (recommended) or Advanced mode [VERIFIED: https://www.revouninstaller.com/online-manual/uninstaller/]. | Shows leftovers in a tree; bold items were created by the program, and only checked bold items are deleted; items shown in red are never deleted [VERIFIED: same manual]. | Backups kept in a Backup Manager; Forced Uninstall needs the exact name or path and creates a registry backup and restore point [VERIFIED: same manual]. | The model `07-uninstall-leftovers.md` should follow: start from one program, show the evidence, delete only checked items. |
| Bulk Crap Uninstaller | Apache-2.0 [VERIFIED: https://github.com/Klocman/Bulk-Crap-Uninstaller] | Target-driven leftover search per uninstalled app with separate scanners. Registry: AppCompat flags, audio policy, COM (CLSID, TypeLib, ProgIDs, extension handlers, Interface proxies, but only entries inside the app's install folder and never system folders), debug tracing, event log, firewall rules, heap leak detection, installer folders, registered applications, software keys (HKLM and HKCU Software, WOW6432Node and VirtualStore, depth-limited, skipping Microsoft, Windows, Classes and similar), tracing, uninstaller keys, UserAssist. Drive: common folders, install location, Prefetch, uninstaller location, Windows Error Reporting. Other: shortcuts and startup entries [VERIFIED: same repository, file names under source/UninstallTools/Junk/Finders read through the GitHub API]. | Additive confidence: for example +20 when the item is the uninstaller's own registry key, +4 for a matching company name, -4 when executables are still present, -4 when the publisher or program name is still used by another app, -7 when the folder is still used, -10 for Store apps; totals below 0 are Bad, below 2 Questionable, below 5 Good, 5 and above Very Good [VERIFIED: same repository, source/UninstallTools/Junk/Confidence]. | Offers a registry backup before removal. | Scores are explainable and visible, which fits Fettle. Fettle is MIT-licensed; Apache-2.0 code or weight tables copied verbatim would need the Apache licence text and attribution kept. Re-implementing the idea with Fettle's own weights avoids that. |
| Geek Uninstaller | Proprietary freeware | Uninstall, then a leftover scan; "Force Removal" skips the uninstaller and scans for leftovers [community: https://www.ghacks.net/2016/06/22/geek-uninstaller-remove-windows-apps/]. | Not documented publicly. | Not documented publicly. | Nothing to adopt beyond the target-driven shape. |

Pattern: the tools that users trust for registry leftovers (Revo, BCU) start from one program and show evidence for each item. The whole-registry scanners are the ones Microsoft's support policy and criteria were written about. Fettle's orphan feature is a whole-registry scan, so it compensates with the strict "missing" definition, the Windows-owned exclusion and per-entry selection; leftover vendor keys go to the target-driven feature.

## 9. Fit with Fettle's safety model

### 9.1 What the current guards say about each removal

What the code does today (Fettle.ps1 1.5.2):

- `Test-FettleRegKeyAllowed` (line 909) refuses keys under the deny roots (`HKLM\SYSTEM`, `SECURITY`, `SAM`, `HARDWARE`, `BCD00000000`), keys that are or contain a protected key, and keys fewer than three levels deep. It compares the path as written: it does not map `HKCR` to the two `Classes` keys, `HKU\<SID>` to HKCU, or link paths to their targets, and it does not consult the value deny list.
- `$script:FettleRegValueDeny` (`all` rules refuse writes and deletes, `write` rules allow deletion as cleanup) is checked only by `Invoke-FettleRegValue`, for `regvalue` actions (line 3743).
- `Invoke-FettleRegKey` in `values` mode checks only the deny roots (lines 3459-3461). A value deny rule does not protect anything from a values-mode delete.
- `Invoke-FettleRegKey` in `delete` mode calls `DeleteSubKeyTree` on the parent (line 3494), which opens the named key without `REG_OPTION_OPEN_LINK` (4, item 12).
- `Backup-FettleRegKey` returns without doing anything under `-NoRegistryBackup` or without a run folder (line 3432); the delete then goes ahead with no backup.
- Undo of a `regimport` entry runs `reg import` of the whole exported key, without checking what changed since (lines 5750-5760).

| Removal | Key guard | Value deny rule | Verdict |
|---|---|---|---|
| `HKLM\SOFTWARE\Classes\CLSID\{guid}` | Allowed (below protected `Classes`) | `classes` is a value rule; not consulted for keys | Allowed, once the shape rule (9.2) passes |
| `HKLM\SOFTWARE\Classes\CLSID` itself | Allowed: the guard only refuses the protected key and its ancestors | not consulted | Must be refused by the shape rule |
| `HKLM\SOFTWARE\Classes\WOW6432Node` itself | Allowed | not consulted | Must be refused: every 32-bit class at once |
| `HKLM\SOFTWARE\WOW6432Node\Classes` (a link) | Allowed (below protected `WOW6432Node`) | not consulted | Must be refused: the delete would land on `Classes\Wow6432Node` |
| `HKCR\CLSID\{guid}`, `HKCR\Installer\Products` | Allowed: `HKCR` is not mapped to the protected `Classes` keys | not consulted | Must be refused: no `HKCR` paths in orphan actions |
| `HKU\<SID>\Software\Microsoft`, `HKU\<SID>_Classes\CLSID` | Allowed: `HKU\<SID>` is not mapped to HKCU | not consulted | Must be refused: no `HKU` paths in orphan actions |
| `Run` value through a `regvalue` action, kind `Delete` | n/a | `run-key`, write: delete allowed | Allowed: the right path |
| `Run` value through `regkey` `values` mode | Deny roots only | not consulted | Works today, but skips the deny list and its undo re-imports the whole key; orphan items must not use it |
| `Winlogon` `Shell` or `Userinit` through `regkey` `values` mode | Deny roots only | `winlogon`, `all`: not consulted | Passes every guard today. Must be refused (9.2 item 2) |
| `App Paths\x.exe` | Allowed | not consulted | Allowed |
| `Uninstall\<id>` | Allowed (below protected `CurrentVersion`) | None | Allowed |
| `ShellIconOverlayIdentifiers\<name>` | Allowed (below protected `Explorer`) | None | Allowed |
| `ShellServiceObjectDelayLoad` value | `regvalue` Delete | `shell-extension`, write | Allowed |
| `Active Setup\Installed Components\<GUID>` | Allowed | not consulted | Allowed |
| `AppCompatFlags\Layers` value | `regvalue` Delete | None | Allowed |
| `HKLM\SOFTWARE\Classes\Installer\Products\<packed>`, `CurrentVersion\Installer\UserData\...` | Allowed | not consulted | Must be refused (7.22) |
| `CurrentVersion\WINEVT\Publishers\{guid}` | Allowed | None | Must be refused (7.21) |
| IFEO, SilentProcessExit, Winlogon keys | Allowed by the key guard | `all`: not consulted for keys | Must be refused: the key guard has to check `all` rules too |
| Services, event log sources, firewall rules | Refused (deny root) | n/a | Report only |
| Machine `Path` through a `regvalue` action | Refused (deny root; not on the system-value allowlist) | n/a | Stays refused. Only the new `pathsegment` action may remove dead segments (7.35.7) |
| User `Path` through a `regvalue` action | n/a | Refused by the `HKCU\Environment` allowlist | Stays refused. Only `pathsegment` (7.35.7) |

Source: reading Fettle.ps1 1.5.2 at the lines named above, and [MEASURED: test PC, build 26300, a read-only script that calls `check_regkey()` in `dev/fettle_ref.py` (the Python mirror of the key guard) under `python -I` for 13 paths: `HKLM\SOFTWARE\Classes\CLSID`, `Classes\Installer\Products`, `Classes\WOW6432Node`, `SOFTWARE\WOW6432Node\Classes`, `HKCR\Installer\Products`, `HKCR\CLSID\{...}`, an `HKU\<SID>\Software\Microsoft` path, an `HKU\<SID>_Classes\CLSID` path, `Winlogon`, `Image File Execution Options`, `ShellIconOverlayIdentifiers`, `WINEVT\Publishers` and `Installer\UserData`; all 13 returned "allowed"].

### 9.2 Additions the orphan engine needs

1. **Shape allowlist.** Every orphan action path must match a per-category pattern that is anchored at both ends, compared case-insensitively, names `HKLM` or `HKCU` only (never `HKCR`, `HKU` or a `Registry::` form), and spells the view out (`WOW6432Node` in the path, opened from the 64-bit base). Examples: `^HKLM\\SOFTWARE\\Classes(\\WOW6432Node)?\\CLSID\\\{[0-9A-F-]{36}\}$`, `^HKCU\\Software\\Classes\\CLSID\\\{[0-9A-F-]{36}\}$`. Paths with `..`, `/`, doubled or trailing backslashes, or control characters are refused before matching. Nothing shallower than the pattern is ever deleted.
2. **Value deny list for every value delete.** Orphan value deletes use `regvalue` actions with kind `Delete`, which pass `Test-FettleRegValueDenied`. Also make `Invoke-FettleRegKey` call `Test-FettleRegValueDenied` for each name in `values` mode, which closes the same hole for catalog items, and add a lint rule that orphan items never use `values` mode.
3. **`all` rules for keys.** Before deleting a key, refuse it when it is at, under or above any `all` rule's key (`ConvertTo-FettleRegRuleKey`, line 3689, already drops the hive and the `HKU` user, maps `HKCR` to `SOFTWARE\Classes`, and removes a `WOW6432Node` right after `SOFTWARE`. It does not map `HKU\<SID>_Classes` to `SOFTWARE\Classes` or remove `Classes\WOW6432Node`; the orphan checks need both).
4. **Hard deny list for this feature**, applied after normalizing the path (HKCR and HKU forms and both views) and in both hives: `SOFTWARE\Classes\Installer`, `SOFTWARE\Microsoft\Windows\CurrentVersion\Installer`, `SOFTWARE\Microsoft\AppV`, `Classes\AppV`, `Classes\PackagedCom`, `Classes\Local Settings`, `AppX*` ProgIDs, `Classes\AppID` (never deleted, 7.9), `SOFTWARE\Policies`, `Shell Extensions\Approved`, `Schedule\TaskCache`, `SharedDLLs`, `CurrentVersion\WINEVT`, `Microsoft\AMSI`, `CurrentVersion\Authentication`, `Microsoft\Cryptography`, `AppCompatFlags\InstalledSDB`, `AppCompatFlags\Custom`, `Windows NT\CurrentVersion\Drivers32`, `Windows NT\CurrentVersion\Winlogon`, `Windows NT\CurrentVersion\Windows`, `Image File Execution Options`, `SilentProcessExit`, `Microsoft\Windows Defender`, `Microsoft\Office test`, `Windows Error Reporting`, and the link sources `SOFTWARE\WOW6432Node\Classes` and `Classes\WOW6432Node\AppID`, `TypeLib`, `PROTOCOLS`.
5. **Registry links.** Before a delete, open the key and each ancestor below the hive root with `REG_OPTION_OPEN_LINK` and refuse when any of them is a link, except `HKCU\Software\Classes`, the one documented link a user path may cross. .NET's `RegistryKey` cannot pass that flag, so this needs a `RegOpenKeyEx` call in Fettle's existing Add-Type helpers (`Initialize-FettleSafeFs`, near line 953). Re-check immediately before the delete, because the user can create links in HKCU.
6. **No forced access.** If a delete fails with access denied, record it and stop the group. Never take ownership, never change a DACL to make a delete work, and never enable `SeBackupPrivilege`, `SeRestorePrivilege`, `SeTakeOwnershipPrivilege` or `SeSecurityPrivilege`, which an elevated administrator token holds disabled (4, item 7). TrustedInstaller-owned keys are excluded before this point anyway.
7. **Backup required.** Orphan items refuse to run under `-NoRegistryBackup` or without a run folder, because `Backup-FettleRegKey` silently skips the export then.
8. **Python mirror.** `check_orphan_key()` in `dev/fettle_ref.py`, next to `check_regkey()`, with shared corpus cases: the 13 paths above, each shape pattern, the link sources, `HKCR` and `HKU` spellings, and mixed-case and trailing-backslash variants.
9. **PATH values.** A separate `pathsegment` action with its own two-entry allowlist (machine and user `Path`), outside `$script:FettleSystemValueAllow` and `$script:FettleEnvValueAllow`; a `pathvalue` journal type that the restore check accepts only for those two values; compare-and-swap, same-kind write, read-back and a single broadcast (7.35.6). Never `setx` and never `Environment.SetEnvironmentVariable`.

## Recommendations for Fettle

### R1. Feature shape

- New dynamic item family `orphan.<hash>` (add the prefix to `$script:FettleDynamicIdPrefixes`, next to `startup.`, `task.`, `appx.` and `winapp2.`), category "Abandoned registry entries", generated during `-Analyze` by a `Get-FettleOrphanItems` function in the style of `Get-FettleStartupItems`.
- One item per orphan group. Name: the entry's display name or key name. Description: "Points to <target>, which is not on this PC (<reason>)". Fields: `kind = clean`, `default = false`, `admin = true` for HKLM groups, `risk` from the tier (R2), `attack = ["T1112"]`, `os.min = 7601`.
- Items that delete execution evidence (MUICache, Compatibility Assistant store and `Layers` values) follow `exp.muicache`: flags `privacy` and `forensic`, attack `["T1112", "T1070"]`, so Fettle's existing forensic warning and event 1002 cover them. No orphan item ever carries `security-control`, because nothing in 7.25 is offered.
- The hash covers hive, view, key path and the dead target, so an id changes if the entry changes, and an `-Include` list from an old analysis cannot delete a different entry.
- No category-wide selection in unattended runs: `-Run` takes orphan items only by explicit id from an analysis of the same machine.
- Not on ARM64 until an ARM64 baseline exists (5.1 step 9): there the items are report-only.

### R2. Tiers, defaults and risk

| Tier | Contents | Risk | Default | Conditions |
|---|---|---|---|---|
| 1. Caches | MUICache values, Compatibility Assistant store values, AppCompatFlags `Layers` values for missing EXEs; notification settings of packaged apps that are no longer installed (7.31) | Low | Off | Judged volumes only (5.1 step 10); per value, through `regvalue` Delete. The whole-store PCA privacy item (7.5) is a separate catalog item with the `forensic` flag. |
| 2. Broken launch points | Run and RunOnce values (not `Policies`, not `RunOnceEx`) plus their StartupApproved values; orphan StartupApproved values; App Paths; non-MSI Uninstall entries (both targets missing, not `SystemComponent`); HKCU ProgIDs, Applications keys and protocol handlers with every verb dead; `OpenWithProgids` values; Active Setup stubs; help file entries; HKCU fonts; `RegisteredApplications` values and `StartMenuInternet` keys (7.27); `Cpls` values (7.28); `ShellNew` keys (7.29); HKCU navigation-pane pins (7.26); HKCU Office add-ins (7.32); HKCU native messaging hosts (7.33) | Low | Off | Third-party only (5.3); HKCU only for the signed-in user and not on roaming, FSLogix or UE-V profiles (5.5); single profile for HKLM references to per-user data; values through `regvalue` Delete, keys through `regkey` delete with a backup. |
| 3. Registrations | CLSID groups (7.9) with TypeLib, Interface, ProgIDs and shell list values (AppID listed, never deleted); shell extension handler values; overlay identifiers; HKLM ProgIDs; HKLM namespace entries (7.26); AutoPlay handlers (7.30); HKLM Office add-ins (7.32) | Moderate | Off | Every member of the group dead; both views; third-party only; restore point required (R4). |
| PATH folders (7.35) | Dead segments of the machine and user `Path` values | Low (user), moderate (machine) | Off | Report-only in phase 1. Then one item per dead segment through the `pathsegment` action; per-segment and per-value rules of 7.35.4 and 7.35.5; compare-and-swap write of the whole value, kind kept, journaled whole; restore point for the machine value. |
| Plantable flag | Any Tier 2 or 3 entry, or PATH folder, whose missing target is plantable (5.4, 7.35.4 rule 11) and whose consumer runs as another account | Same as its tier | Off | Listed first, with a plain note: "a program placed at this path would be started by Windows" (for PATH: "programs would look in this folder for programs and DLLs"). Still opt-in. |
| Report only | Services and drivers; scheduled tasks (existing `task.*` disable stays); firewall rules; event log sources and manifest event publishers (7.21); SharedDLLs; Windows Installer data; TypeLib and Interface on their own; `AppID` keys; Explorer Approved list; `Policies\Explorer\Run`; `RunOnceEx`; Uninstall entries with `SystemComponent = 1`; extension default values; everything on ARM64 | n/a | n/a | Shown in `-Analyze` and `-Doctor` with the reason. For MSI data on Windows 11 the pointer is Settings > Apps > Installed apps and the vendor's removal tool; Microsoft's troubleshooter only on Windows 10 or where `msdt.exe` exists (2.3). |
| Forbidden | 7.25 (security and logon subsystems, whatever their state); anything Windows-owned (5.3); App-V, MSIX and AppX data; deny roots; the hard deny list (9.2) | n/a | n/a | Never listed as an action. |

### R3. Detection engine

- Implement the resolver in section 5.1 as one function used by every category, returning `present`, `missing` or `unknown:<reason>`. Reuse it for `exp.shortcuts.broken`, whose handler checks `File.Exists`, which reports access-denied paths as missing; the error-code rule (5.1 step 11) is stricter.
- Ownership check (5.3, all six rules) before anything is offered, applied to every member of a group: a TrustedInstaller owner, a %WINDIR% target, a Windows Program Files folder, a baseline name, or a SYSTEM owner without third-party evidence removes the group from consideration and from counts; an unusual owner makes it "cannot tell".
- Scope rules (5.5): HKCU only for the signed-in user and never in an elevated run under another account; HKCU is "cannot tell" on roaming, FSLogix and UE-V profiles; HKLM references to per-user registrations are unknown when more than one profile exists; skip virtualized platforms; address keys by canonical paths only, never through links, `HKCR` or `HKU`.
- Network safety (5.1 step 0): classify every path before any file call. UNC, WebDAV, device and URL paths, PATH folders on such locations, and drives that fail the volume rule are "cannot tell" and are never opened, so a planted value cannot make an elevated Fettle authenticate to a remote server or hang.
- Do not scan while an installer runs (Windows Installer's `_MSIExecute` mutex is held, or a reboot is pending for file renames) [INFERENCE: avoids the race in section 4, item 8].
- Budget: the main probe took 39 seconds on the test PC and the follow-up categories 55 seconds, 41 of them in `DefaultIcon` bare-name searches. Cache existence results per path for the whole run, read each key once per view, judge `DefaultIcon` only for ProgIDs that are already candidates, and show progress per category.

### R4. Guardrails at run time

1. Re-resolve the target immediately before each delete. If it now exists or is unknown, skip and log "target came back". Re-check the key owner and the link status at the same time.
2. Apply 9.2: shape allowlist, value deny list, `all` rules, hard deny list, link check, no forced access.
3. Refuse every orphan item under `-NoRegistryBackup` or without a run folder.
4. Restore point for Tier 3 and for any HKLM group. `New-FettleRestorePoint` (line 5269) returns `created`, `skipped: a restore point from <time> is under 24 hours old`, or `failed ...` (for example when System Protection is off). Accept `created`. Accept the 24-hour skip only when that point is still listed, and show its time so the user knows what a rollback would undo. Refuse those items on `failed`, when not elevated, and under `-NoRestorePoint`, with a clear message. The test PC had no restore points and no shadow storage [MEASURED: test PC, build 26300, `Get-CimInstance -Namespace root/default -ClassName SystemRestore` and `vssadmin list shadowstorage`], which suggests System Protection is off [INFERENCE], so Tier 3 would be refused there. That is the intended result.
5. Delete groups in a fixed order (shell list values, then Interface, TypeLib, ProgIDs, CLSID) and stop the group on the first failure; the journal records what was done so `-Restore` can bring back the partial group.
6. No scheduling, no "fix all", no automatic selection, no counts styled as errors.

### R5. Backup, journal and undo

- Keys: use the existing path. `Backup-FettleRegKey` exports each key with `reg.exe export`, hashes the file, and writes a `regimport` journal entry; the delete is skipped when the export fails (and refused when the export is switched off, R4 item 3).
- Values: use `regvalue` actions with kind `Delete`. `Set-FettleRegValueCore` journals exactly one value (hive, key, name, whether it existed, kind, data), so undo brings back that value and nothing else. Do not use `regkey` `values` mode: its undo re-imports the whole key as exported, which brings back values that the user, an uninstaller or antivirus removed after the run.
- Restore of a key: if the key exists again when `-Restore` runs (the program was reinstalled), skip it and say so, instead of merging old data into a new install. Today `regimport` undo imports without that check (lines 5750-5760); add it for orphan entries.
- Add the key owner and SDDL to the journal entry. On `-Restore`, after the import, re-apply the recorded DACL when it differs. Never set the owner: a key created by `reg import` in an elevated run gets the Administrators group as owner [INFERENCE: the default owner of an elevated administrator token], and setting SYSTEM or TrustedInstaller back would need `SeRestorePrivilege` (4, item 7), because `SetSecurityInfo` accepts only an owner the caller can assign [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/api/aclapi/nf-aclapi-setsecurityinfo]. Log "owner was SYSTEM, is now Administrators" so the difference is visible. This covers the `reg export` gap without the privileges that `RegSaveKeyEx` and `RegRestoreKey` need.
- Group journal entries under one group id so `-Restore` restores a CLSID group as a unit.
- Add the orphan report (target, reason, owner, plantable flag) to the run folder so a user can see later why an entry was removed.

### R6. Wording

- Category text: "Registry entries that point to programs or files that are no longer on this PC. Removing them tidies menus, startup lists and the Apps list. It does not make Windows faster."
- Never say "error", "problem", "issue" or "repair" for an orphan. Say "points to a missing file".
- Plantable note in plain words, without alarm colors.

### R7. Changes to REFERENCE.md

- Section 6: replace the "Registry cleaning" row with "Whole-registry 'error' scans and automatic fixes", keep the reasons, and cite the archived KB 2563254 copy and the unwanted-software criteria.
- New subsection describing the orphan feature: tiers, the "missing" definition, the Windows-owned exclusion, backups and the report-only list.
- Narrow the "PATH cleanup, context-menu and service managers" row to "PATH editing beyond removing missing folders (adding, reordering or de-duplicating segments, removing live or unjudged ones, other variables such as `PSModulePath`), context-menu and service managers". Orphan removal deletes dead entries only; it is not a PATH editor, a context-menu manager or a service manager.
- Section 3, Registry row: add the third `HKLM\SYSTEM` exception, the machine `Path` value, writable only by the `pathsegment` action and only to remove segments judged missing (7.35.7). Environment variables row: the catalog allowlist keeps its two telemetry opt-outs; add that `pathsegment` may remove judged-missing segments from `HKCU\Environment\Path` and nothing else there. Journal row: add the `pathvalue` entry (whole previous value, kind, removed segments) and its merge-style undo (7.35.6).
- State that the feature never touches security and logon registrations (7.25), dead or alive, and does not audit or harden live entries. The plantable flag only explains why a dead entry is worth removing; hardening belongs to a separate security tool.

### R8. Tests

1. **Python mirror** `resolve_reg_target()` in `dev/fettle_ref.py`, in the style of `missing_shortcut_target()`, with an injected `exists` function and corpus cases for every row of the trap table in 5.2: quoted and unquoted paths with spaces, CreateProcess order with `.exe` appended (also with a folder), `%1`, each host program, rundll32 and regsvr32 modules without an extension (the `RDXService` case), `@`-resources, `\<n>` and `,<n>` suffixes, semicolon lists, `\SystemRoot\`, `\??\`, `\\?\UNC\`, relative driver paths, Sysnative, `drivers\etc`, both WOW views, both Program Files trees, per-user variables in HKLM data, network, removable, subst, VHD and not-ready drives, access denied as unknown, `CLSID\{guid}` extension defaults, darwin descriptors, AppX ProgIDs and `AppX...` `RegisteredApplications` values, `DelegateExecute`, non-path Active Setup stubs.
2. **No-probe cases**: UNC, `\\?\UNC\`, WebDAV (`\\host@SSL\...`), device and URL paths, and PATH entries on a share, run with an `exists` function that fails the test if it is ever called.
3. **Ownership corpus**: each of the six rules in 5.3, with the measured cases (inbox App Paths owned by SYSTEM, WINEVT publishers owned by Administrators, the Node.js key owned by SYSTEM, Edge keys owned by SYSTEM with targets under `%ProgramFiles(x86)%\Microsoft`, the unregistered `Shell.AutoplaySpecial`).
4. **Guard corpus**: `check_orphan_key()` cases for each shape pattern, the `CLSID` parent key, `Classes\WOW6432Node`, the link sources, `HKCR` and `HKU` spellings, Installer keys, `WINEVT`, IFEO, Winlogon, AMSI, AppV; and the 13 paths in 9.1 that `check_regkey()` allows today. Add a values-mode case (`Winlogon`, `Shell`) to `regDenyCases` once 9.2 item 2 is in.
5. **Catalog lint** (`dev/lint_catalog.py`): orphan items must be `default: false`; every orphan action path must match a shape pattern; no orphan action may touch a key covered by an `all` rule or the hard deny list; orphan value deletes must be `regvalue` actions; items that delete execution evidence carry `forensic` and `T1070`.
6. **Mutation lint**: mutate the resolver (drop the WOW check, treat unknown as missing, drop the `.dll` rule, allow UNC probing) and the ownership rule (drop rule 3 or 5), and confirm the corpus fails.
7. **`-SelfTest`**: build throwaway keys under `HKCU\Software\Fettle\SelfTest` and files under the run's temp folder, run the resolver and the guard against them, export, delete and restore one key, and compare values and DACL. Include one link created under the self-test key and check that the guard refuses it. Do not write under real `Classes` keys.
8. **Clean-install baselines** in virtual machines: Windows 7 SP1, Windows 10 22H2, Windows 11 24H2 and 25H2, Windows 11 on ARM64, and the current Insider build. Expected result: no Tier 1 to 3 offers that come from Windows-owned entries, also after removing optional features such as Windows Media Player Legacy and Internet Explorer mode. The baselines also produce the shipped list of Windows key names (5.3 rule 4). Then install and uninstall a fixed set of programs known to leave entries, and compare the offers with a hand-checked list.
9. **PATH corpus** `resolve_path_segment()` and `split_path_value()` in `dev/fettle_ref.py`, with an injected `exists` function and the step tables of 7.35.2 as data: every row of the 7.35.3 shape table; empty and trailing `;`; one trailing backslash; quoted, unbalanced quotes and `;` inside quotes (whole value report-only); trailing space and dot; `%SystemRoot%` in each value; `%ProgramFiles%`, `%USERPROFILE%` and `%windir%` in the machine value (cannot tell); undefined variables; UNC, `\\?\`, WebDAV and relative segments, with an `exists` that fails the test if called; Windows-owned segments (`OpenSSH`, `WindowsApps`); each placeholder with and without its owner; duplicates within and across values; a value of exactly 1,024 characters; over 2,047 characters on Windows 7; a `REG_SZ` value holding `%name%`. Plus `remove_segments()` cases that check the result is the old value minus exactly the chosen occurrences, byte for byte, and `merge_restore()` cases for an unchanged value, a value an installer extended, and a value from which a neighbour was removed.
10. **`-SelfTest`** for the writer only, never on the real values: a throwaway `REG_EXPAND_SZ` value under `HKCU\Software\Fettle\SelfTest` holding a PATH-like list with `%SystemRoot%` and a folder the self-test created and then deleted; remove the dead segment, check kind and text by read-back, then undo both ways (unchanged and changed in between). No broadcast in the self-test.
11. **Virtual machine tests for PATH**: (a) on a snapshot, add `%ProgramFiles%\X`, `%windir%\X` and `%USERPROFILE%\X` segments to the machine value and `%USERNAME%` and `%ProgramFiles(x86)%` segments to the user value, sign in again, and read a new process's PATH to confirm or correct the expansion table of 7.35.2; (b) check that a LocalSystem service sees a changed machine value only after a restart; (c) measure dead segments on an aged VM with years of installs and uninstalls, with the plantable flag, and grow the placeholder table (7.35.4 rule 10) from what the uninstalls leave; (d) Windows 7 SP1 with a value near 2,047 characters.

### R9. Phasing

0. Guard fixes in the existing registry code, worth doing on their own: the value deny check in `values` mode (9.2 item 2), `all` rules for keys (item 3), and the restore check for re-created keys (R5). They protect today's catalog items too.
1. Report-only: the resolver, the categories and the report in `-Analyze` and `-Doctor`, including dead PATH folders with the plantable flag (7.35). No deletes and no PATH writes.
2. Tiers 1 and 2 with the shape allowlist, hard deny list, link check, backups, journal, DACL and restore. PATH segment removal joins this phase only after R8 items 9 to 11 pass, and with the REFERENCE.md exceptions of 7.35.7.
3. Tier 3 COM groups, after the virtual machine baselines show zero Windows-owned offers.

## Open questions

- Has Microsoft replaced KB 2563254 with any statement on registry cleaners? None was found; the old URL now lands on the Windows help home page.
- How many third-party orphans does a PC with years of installs and uninstalls have? The test PC was three days old and had 14.
- Should Fettle read other users' hives (loaded read-only) to judge HKLM references to per-user registrations, or always treat them as unknown on multi-profile PCs?
- Is re-applying the DACL after `reg import`, and logging the owner change, enough, or should HKLM groups be saved with `RegSaveKeyEx` despite the privilege requirement? Who owns a key that an elevated `reg import` creates was inferred, not measured (no writes were allowed on the test PC).
- Windows 7 and Windows 10 were not measured. The WOW64 key layout (TypeLib links, shared Classes) changed at Windows 7; Fettle's minimum is 7601.
- ARM64 was not measured. Which registry view and System32 does an x64 COM server registered on ARM64 use, which processes load ARM64EC or Arm64X modules, and does Windows PowerShell 5.1 run as a native ARM64 process there (Fettle refuses a 32-bit host, line 449)? Until a baseline answers this, orphan items stay report-only on ARM64.
- CreateProcess appended `.exe` to a name with a folder on build 26300, against its documentation. Is that the same on Windows 7 and 10? The resolver tries both forms either way, so the answer changes only the report text.
- Does `DeleteSubKeyTree` (local `RegDeleteKeyEx` and `RegDeleteTree`) follow a registry link the way the remote registry protocol documents? Not tested, because creating a link is a registry write. A virtual machine test with a self-made link under `HKCU\Software\Fettle\SelfTest` would settle it; 9.2 item 5 refuses links either way.
- Which parts of HKCU travel with a roaming profile? `HKCU\Software\Classes` lives in `UsrClass.dat` under %LOCALAPPDATA%, which classic roaming profiles do not copy [ASSUMPTION: not checked on a roaming profile], while `NTUSER.DAT` roams. If so, per-user COM entries could be judged on roaming profiles and Run values could not. Until checked, all HKCU entries are "cannot tell" there.
- How should Windows 7 detect a roaming profile? `Win32_UserProfile` in its documented form needs Windows 8; `ProfileList\<SID>\CentralProfile` is an assumption.
- How should the clean-install baselines (5.3 rule 4) ship: inside Fettle.ps1, as a signed data file next to it, or not at all (rules 1 to 3 and 5 only)? Fettle is a single file today. The names are facts read from Microsoft installs; no third-party data source is needed.
- Should Tier 3 really be refused when System Protection is off, given that every key is exported first? Fettle must not turn System Protection on by itself (a system setting); the user can.
- Should the Default user hive be reported (not cleaned), since new accounts copy its orphans?
- Does an icon overlay identifier whose DLL is missing still take one of the 11 slots?
- Should the Compatibility Assistant store become a privacy item like `exp.muicache` (with the `forensic` flag)?
- Should Fettle ever remove dead firewall rules through the firewall API, or is all firewall editing out of scope as security configuration?
- Should dead scheduled tasks be unregistered after an XML export, or only disabled as today?
- Can a junction or symbolic link in a target's parent path make the existence check report "present" or "missing" wrongly, and should the check refuse to cross reparse points in parent folders?
- How does `MsiGetComponentPath` behave for components whose key path is a registry value, and does that matter for any category offered?
- Does `EnforceShellExtensionSecurity` still have any effect on Windows 10 and 11? It matters only if Fettle ever touches the Approved list, which this note advises against.
- PATH: is the expansion order of 7.35.2 still exact on Windows 11? In particular, does `%ProgramFiles%` in the machine value stay literal, and does Explorer's rebuild after `WM_SETTINGCHANGE` use the same order as sign-in? Not tested, because it needs a registry write (R8 item 11a).
- PATH: do LocalSystem services on Windows 10 and 11 still keep the boot-time environment until a restart? The only source is a retired XP and Server 2003 article on an unofficial archive.
- PATH: how many dead segments, and how many plantable ones, does an aged PC have? The test PC had none.
- PATH: should a relative segment or one with an undefined variable, which every loader resolves against the current folder (7.35.3), ever be offered? It is arguably worse than a dead one, but Fettle cannot prove the variable is undefined for every process (logon scripts and Group Policy can set variables). Report-only until a rule exists.
- PATH: should a dead segment be offered on domain-joined PCs, where Group Policy Preferences may add it back at each refresh?
- Should `PSModulePath`, the other list value in the machine environment, get the same treatment? A dead module folder there is a planting point for PowerShell sessions, elevated ones included [INFERENCE]. Out of scope here.

## Sources

Microsoft:

- https://support.microsoft.com/kb/2563254
- https://web.archive.org/web/20260529043720/https://support.microsoft.com/en-us/topic/microsoft-support-policy-for-the-use-of-registry-cleaning-utilities-0485f4df-9520-3691-2461-7b0fd54e8b3a
- https://web.archive.org/cdx/search/cdx?url=support.microsoft.com/en-us/topic/microsoft-support-policy-for-the-use-of-registry-cleaning-utilities-0485f4df-9520-3691-2461-7b0fd54e8b3a&from=2026&fl=timestamp,statuscode
- https://learn.microsoft.com/en-us/defender-xdr/criteria
- https://support.microsoft.com/en-us/windows/fix-problems-that-block-programs-from-being-installed-or-removed-cca7d1b6-65a9-3d98-426b-e9f927e1eb4d
- https://support.microsoft.com/en-us/windows/deprecation-of-microsoft-support-diagnostic-tool-msdt-and-msdt-troubleshooters-0c5ac9a2-1600-4539-b9d0-069e71f9040a
- https://learn.microsoft.com/en-us/previous-versions/technet-magazine/cc671182(v=msdn.10) (column by an outside consultant)
- https://devblogs.microsoft.com/setup/?p=1083
- https://learn.microsoft.com/en-us/windows/msix/desktop/desktop-to-uwp-behind-the-scenes
- https://learn.microsoft.com/en-us/windows/msix/desktop/flexible-virtualization
- https://learn.microsoft.com/en-us/microsoft-desktop-optimization-pack/app-v/appv-application-publishing-and-client-interaction
- https://learn.microsoft.com/en-us/previous-versions/troubleshoot/windows/win32/icon-overlay-handlers-windows-shell (the page's current address; the first version cited it under `/troubleshoot/`)
- https://learn.microsoft.com/en-us/windows/win32/sysinfo/merged-view-of-hkey-classes-root
- https://learn.microsoft.com/en-us/windows/win32/sysinfo/registry-value-types
- https://learn.microsoft.com/en-us/windows/win32/winprog64/registry-redirector
- https://learn.microsoft.com/en-us/windows/win32/winprog64/shared-registry-keys
- https://learn.microsoft.com/en-us/windows/win32/winprog64/file-system-redirector
- https://learn.microsoft.com/en-us/windows/win32/winprog64/wow64-implementation-details
- https://learn.microsoft.com/en-us/windows/arm/apps-on-arm-x86-emulation
- https://learn.microsoft.com/en-us/windows/arm/faq
- https://learn.microsoft.com/en-us/openspecs/windows_protocols/ms-rrp/d5ce9dcc-1f90-4f5a-b076-cc1d2c9b4195 (MS-RRP, symbolic links)
- https://learn.microsoft.com/en-us/windows-hardware/drivers/storage/msft-disk
- https://learn.microsoft.com/en-us/previous-versions/windows/desktop/usm/win32-userprofile
- https://learn.microsoft.com/en-us/fslogix/reference-configuration-settings
- https://learn.microsoft.com/en-us/previous-versions/windows/it-pro/windows-10/security/threat-protection/security-policy-settings/restore-files-and-directories
- https://learn.microsoft.com/en-us/windows/win32/api/aclapi/nf-aclapi-setsecurityinfo
- https://learn.microsoft.com/en-us/windows/win32/api/libloaderapi/nf-libloaderapi-loadlibraryw
- https://www.microsoft.com/en-us/msrc/blog/2023/03/microsoft-mitigates-outlook-elevation-of-privilege-vulnerability
- https://learn.microsoft.com/en-us/windows/win32/shell/app-registration
- https://learn.microsoft.com/en-us/windows/win32/shell/fa-progids
- https://learn.microsoft.com/en-us/windows/win32/shell/reg-shell-exts
- https://learn.microsoft.com/en-us/windows/win32/setupapi/run-and-runonce-registry-keys
- https://learn.microsoft.com/en-us/windows/win32/intl/using-registry-string-redirection
- https://learn.microsoft.com/en-us/windows/win32/eventlog/event-sources
- https://learn.microsoft.com/en-us/windows/win32/com/inprocserver32
- https://learn.microsoft.com/en-us/windows/win32/com/localserver32
- https://learn.microsoft.com/en-us/windows/win32/msi/uninstall-registry-key
- https://learn.microsoft.com/en-us/windows/win32/msi/component-table
- https://learn.microsoft.com/en-us/windows/win32/msi/advertisement
- https://learn.microsoft.com/en-us/windows/win32/api/msi/nf-msi-msiqueryproductstatew
- https://learn.microsoft.com/en-us/windows/win32/api/msi/nf-msi-msienumproductsexw
- https://learn.microsoft.com/en-us/windows/win32/api/msi/nf-msi-msigetproductinfoexw
- https://learn.microsoft.com/en-us/windows/win32/api/msi/nf-msi-msigetcomponentpathw
- https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-createprocessw
- https://learn.microsoft.com/en-us/windows/win32/api/oleauto/nf-oleauto-loadtypelib
- https://learn.microsoft.com/en-us/windows/win32/api/winreg/nf-winreg-regsavekeyexw
- https://learn.microsoft.com/en-us/windows/win32/api/winreg/nf-winreg-regrestorekeyw
- https://learn.microsoft.com/en-us/windows/win32/api/winreg/nf-winreg-regloadmuistringw
- https://github.com/MicrosoftDocs/win32 (raw Markdown of the Win32 pages above, docs branch)
- https://github.com/MicrosoftDocs/sdk-api (raw Markdown of the API pages above, docs branch)

Microsoft, for PATH (7.35):

- https://learn.microsoft.com/en-us/windows/win32/procthread/environment-variables
- https://learn.microsoft.com/en-us/windows/win32/winmsg/wm-settingchange
- https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-sendmessagetimeoutw
- https://learn.microsoft.com/en-us/windows/win32/api/processenv/nf-processenv-expandenvironmentstringsw
- https://learn.microsoft.com/en-us/windows/win32/dlls/dynamic-link-library-search-order
- https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/setx
- https://support.microsoft.com/kb/2685893 (2,047-character limit, Windows Vista and 7)
- https://learn.microsoft.com/en-us/previous-versions/windows/it-pro/windows-server-2008-R2-and-2008/cc772047(v=ws.11) (Group Policy Preferences, Environment items)
- https://learn.microsoft.com/en-us/dotnet/core/tools/global-tools
- https://learn.microsoft.com/en-us/dotnet/api/microsoft.win32.registrykey.setvalue
- https://github.com/dotnet/runtime/blob/main/src/libraries/System.Private.CoreLib/src/System/Environment.Windows.cs (MIT; read, not copied)
- https://github.com/microsoft/referencesource/blob/main/mscorlib/system/environment.cs (.NET Framework reference source; read, not copied)
- https://www.microsoft.com/en-us/msrc/blog/2018/04/triaging-a-dll-planting-vulnerability
- https://devblogs.microsoft.com/oldnewthing/20231212-00/?p=109137 (Microsoft developer blog)
- https://devblogs.microsoft.com/oldnewthing/20150915-00/?p=91591 (Microsoft developer blog)
- https://devblogs.microsoft.com/oldnewthing/20100203-00/?p=15083 (Microsoft developer blog)
- https://mskb.pkisolutions.com/kb/821761 (unofficial archive of a retired Microsoft KB article; community)

Security research:

- https://attack.mitre.org/techniques/T1546/015/
- https://attack.mitre.org/techniques/T1546/011/
- https://attack.mitre.org/techniques/T1137/002/
- https://attack.mitre.org/techniques/T1574/007/
- https://attack.mitre.org/techniques/T1574/001/
- https://cyberbit.com/?p=4914 (vendor research)
- https://specterops.io/blog/2025/05/28/revisiting-com-hijacking/ (community)
- https://siliconangle.com/?p=447207 (press, community)
- https://www.darkreading.com/threat-intelligence/hundreds-of-registry-keys-exposed-to-microsoft-com-hijacking/d/d-id/1332441 (press; returned 403, not used for facts)

Other tools (vendor pages, source and community):

- https://github.com/Klocman/Bulk-Crap-Uninstaller (Apache-2.0; scanner list from source/UninstallTools/Junk/Finders, read through the GitHub API)
- https://www.revouninstaller.com/online-manual/uninstaller/
- https://www.wisecleaner.com/wise-registry-cleaner.html
- https://community.ccleaner.com/t/registry-check-boxes/24075 (community)
- https://community.ccleaner.com/topic/16691-question-re-ccleaners-backup-option/ (community)
- https://askleo.com/registry-scan/ (community)
- https://www.ghacks.net/2016/06/22/geek-uninstaller-remove-windows-apps/ (press, community)
- https://answers.microsoft.com/en-us/windows/forum/all/the-microsoft-installer-cleanup-utility-has-been/0a43b78b-0176-455c-9f9e-cee6136eec57 (community)
- https://learn.microsoft.com/en-us/answers/questions/875036/does-the-enforceshellextensionsecurity-policy-work (community)
- https://community.flexera.com/t5/InstallShield-Knowledge-Base/How-to-Set-Compatibility-Flags-for-Your-Application/ta-p/4153 (community)
