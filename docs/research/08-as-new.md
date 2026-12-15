# Making a used Windows 11 PC feel as new as possible

Research note for Fettle, December 2026. It covers what makes a used PC feel slower than a fresh one and which remedies help. It also covers Microsoft's own "as new" tools, how to measure freshness without changing anything, and an "As new" preset for Fettle.

Related notes: the fresh-install baseline is in [01-windows11-baseline.md](01-windows11-baseline.md). Windows junk is in [02-windows-junk.md](02-windows-junk.md). App caches are in [03-app-caches-everyday.md](03-app-caches-everyday.md) and [04-app-caches-dev-games.md](04-app-caches-dev-games.md). Files in use are in [05-files-in-use.md](05-files-in-use.md), abandoned registry entries in [06-registry-orphans.md](06-registry-orphans.md), and uninstall leftovers in [07-uninstall-leftovers.md](07-uninstall-leftovers.md). This note links to those notes and does not repeat them.

Scope boundary: Fettle is a cleaner, not a security-settings tool. Nothing here proposes AIP-Palisade's hardening scope. The freshness report below adds no security checks, and the "As new" preset contains no hardening items.

## Summary

- **What makes a used PC slow is mostly what runs, not what is stored.** Programs that start at sign-in, resident background processes, security suites and their file-system filters, memory pressure, a nearly full system drive and a pending restart are the main causes. Caches and leftovers mostly cost disk space. [INFERENCE: Microsoft's tip list (S1), the Post On/Off assessment (S17), a Microsoft engineer's boot benchmarking advice (S37) and the measurements in section 5]
- **Fettle misses the newest kind of startup entry.** Packaged apps start through `StartupTask` entries. Fettle's startup provider reads three Run keys and two Startup folders only. At the latest sign-in on the test PC, Windows launched 5 programs: 2 from Run keys and 3 packaged startup tasks. Fettle's code would list only the 2 Run entries [INFERENCE: from `Get-FettleStartupItems`; Fettle 1.5.2 has never run]. Adding packaged startup tasks is the single most useful engine change for "feels new" (01, recommendation 4).
- **Measure before and after, and report numbers, not a score.** Fettle should add a read-only freshness report. It holds boot phases from Diagnostics-Performance event 100, with each boot classified as setup, update, unclean shutdown or normal. It holds the sign-in launch timeline from Shell-Core events, the startup, background and file-system filter inventory compared with the fresh baseline, and memory. It also holds free space, the search index, pending restart and pending updates, and uptime. Event 100 needs elevation and a running Diagnostic Policy Service. The Shell-Core log needs no elevation but keeps only a few days, so each run must capture it.
- **Be honest about hardware.** A 4 GB PC whose commit charge is 1.7 to 1.8 times its RAM, with under 700 MB available and constant hard faults, will not feel new after cleaning. The report should say that fewer resident programs or more RAM is the fix.
- **Add an "As new" preset with a guided order.** The order is: report, inventory, leftovers, caches, startup review, Windows cleanup, repair only when a check says so, optimize, restart, report again. Nothing in the leftovers or startup steps is pre-ticked. Component store cleanup is not ticked by default either, because a manual run deletes old component versions at once instead of after 30 days. Items that make the PC slower for a while (`slower-short`) and the event log wipe are left out.
- **"As new" is not "Reset this PC".** Fettle keeps apps, settings and drivers, and its journal can undo most changes. Reset reinstalls Windows, removes every app the user installed and, unless "Restore preinstalled apps" is No, brings back manufacturer apps the user had removed. Fettle should explain both and link to Settings > System > Recovery when only a reset will do. It must never start a reset itself.
- **The risky tiers stay opt-in and outside the preset.** The preset carries no files-in-use option and there is no saved level: the guide asks once per run whether to use "Ask programs to close" and "Delete at restart" (6.3). Leftover tiers (note 07) and abandoned registry entries (note 06) are shown unticked, with no speed claim.
- **On standard accounts and with Administrator protection, "As new" runs in two parts.** Elevation there runs as another account, so Fettle's wrong-profile rule skips every per-user item, and the user's temp files, caches, startup entries and HKCU entries would be left behind. Part 1 runs as the signed-in user without elevation; part 2 runs elevated for the PC. Each part has its own journal and undo, nothing risky crosses the hand-off, and other accounts' profiles and hives are never read (6.8). On the three-day-old test PC, per-user items are about a third of the bytes "As new" frees and all of the startup entries it can offer.
- **Myths stay out.** Registry cleaning, RAM "optimizers", Prefetch clearing and disabling the indexer do not make a PC feel new (REFERENCE sections 5 and 6).
- **Yield on a used PC is not measured yet.** Every figure here comes from one three-day-old VM. Section 8 defines an aged reference VM: stock media, a feature update, a fixed set of apps installed, used and partly uninstalled, a second account, and frozen snapshots at two ages, each measured in a throw-away clone. For each source it records allocated bytes, false positives against hand-checked lists, run time and freshness deltas over three normal boots, and its rules (8.11) order the plan's work. On the test PC, the default-on cleaning items held about 2.6 GB, and about 95% of it was the Delivery Optimization cache and `%TEMP%`, both setup-time downloads. 25 of 58 file-based items found nothing (8.9).

## 1. Scope, method and evidence

### 1.1 Test PC

| Property | Value |
|---|---|
| Windows | 11 Enterprise, build 26300 (26H2) |
| Hardware | Virtual machine (QEMU/VirtIO), 8 virtual CPUs, 4 GB RAM |
| System drive | NTFS, 63.01 GB, 9.62 GB free (15.3%) when measured; disk reports Healthy; TRIM allowed |
| Power | Balanced plan; Fast Startup on (`HiberbootEnabled` = 1, `hiberfil.sys` present) |
| Profiles | One user profile |
| Recovery | WinRE enabled; no recovery image path (image-less reset); no restore points and no shadow storage |
| Diagnostics | Diagnostic Policy Service (`DPS`) running, start type Automatic; firmware POST time not reported (`FwPOSTTime` = 0, a VM) |
| File-system filters | 14 minifilters loaded, all Windows inbox drivers (Defender's `WdFilter` among them); 24 registered |
| State | A few days old; developer tools and Claude installed; a research session was running while measuring |

[MEASURED: test PC, build 26300, `Get-CimInstance Win32_OperatingSystem`, `Get-Volume`, `Get-PhysicalDisk`, `powercfg` registry values, `reagentc`-equivalent registry reads, `Get-ComputerRestorePoint`, `vssadmin list shadowstorage`, `Get-Service DPS`, `Session Manager\Power` values, `fltmc filters`, `Services\*\Instances` keys]

### 1.2 Caveats

- It is a VM with 4 GB RAM, the Windows 11 minimum [VERIFIED: S28]. Boot times on real hardware with an SSD will be shorter. Use the numbers as a method reference, not as targets.
- **The PC was not at steady state.** It was in its first days. On day 1 the Store installed 58 updates to 48 inbox app and framework packages, plus Defender and Malicious Software Removal Tool updates. On day 2 a cumulative update, a .NET update, a Defender platform update and the Windows 11 26H2 feature update installed, and servicing work ran at the following boots [MEASURED: test PC, build 26300, System log `WindowsUpdateClient` events 19, 20 and 43; Setup log `Microsoft-Windows-Servicing` events 2 and 4]. Every reference boot in section 5.3 is a setup, servicing or post-crash boot. None is a clean "normal" boot.
- The research tooling ran during measurement: about 32 processes and about 3 GB of private memory. Process counts and commit charge are therefore higher than at true idle. The tooling's live working folder also held 3,652 MB of the 4,480 MB in `%TEMP%` (section 2, row 4). Section 8.9 measures each catalog item again without that folder.
- **Nothing here was measured on a used PC.** Section 8 defines an aged reference VM that replaces this PC for yield figures.
- The VM clock was wrong at boot and corrected later. Event timestamps from the boot were 8 hours off the uptime counter. Use durations from event data, not event timestamps, and take uptime from the tick count.
- Only five event 100 records existed. Five boots are not enough to set thresholds.

### 1.3 Evidence tags

- `[VERIFIED: Sn]`: the source says it.
- `[MEASURED: test PC, build 26300, what was run]`: seen on the test PC. Every measurement was read-only. The only process started was a `fltmc` run under a basic-user token, to test whether it needs elevation. Section 8.9 adds a read-only Python walker, started only to measure sizes.
- `[INFERENCE: why]`: reasoned from the above.
- `[ASSUMPTION: ...]`: not checked.
- `[COMMUNITY: Cn]` and `[PRESS: Cn]`: third-party sources. They are not Microsoft documentation.
- "Review note:" marks a place where an adversarial review's correction was checked and not adopted, with the evidence.

### 1.4 What "feels new" means

A user judges a PC by a few moments:
1. Power button to a usable desktop.
2. Sign-in to the moment the PC stops being busy.
3. How fast apps and File Explorer open.
4. Whether the PC stalls when several apps are open.
5. Whether it nags: low space, pending restarts, pop-ups from tray apps.

Freeing bytes changes moment 5, and moments 1 and 3 only on a nearly full or slow drive. Moments 2 to 4 depend on how many programs start and stay resident, and on filters that act on every file open. [INFERENCE: Post On/Off is the time to reach idle after the desktop appears, and Microsoft's assessment guidance says additional startup applications usually hurt it [VERIFIED: S17]]

## 2. Why a used PC feels slower, ranked by real impact

The ranking is an inference from the evidence in each row. No source ranks these causes. Section 8 defines the aged-VM measurement that can test the space rows (4 and 12 to 16) directly and the startup rows through grouped before-and-after boots. Until it has run, the ranking stays an inference.

| # | Cause | Why it slows the PC | Evidence | What actually helps | Fettle today |
|---|---|---|---|---|---|
| 1 | Programs that start at sign-in: Run keys, Startup folders, packaged `StartupTask`s, logon-triggered scheduled tasks | They compete for CPU and disk while the desktop is still loading. Many then stay resident. On the test PC Explorer launched them one after another, so one slow launch can hold up the ones after it (section 5.3). | Microsoft says startup apps "can slow boot time and increase background usage" [VERIFIED: S1]. Microsoft's Post On/Off assessment (2019, Windows 8 and 10) advises removing non-essential startup apps or starting them later, and avoiding managed-code startup apps [VERIFIED: S17]. On the test PC, 5 programs launched at the latest sign-in (2 Run entries, 3 packaged tasks), one after another, over 22.7 s; event 101 named one of them for 17.6 s of boot degradation (section 5.3). | Disable the ones the user does not need at sign-in. Uninstall unused apps. Task Manager rates impact as High above 1 s of CPU or 3 MB of disk, Low under 300 ms and 292 KB, and "Not measured" until it has data [VERIFIED: S2]. | `startup.<hash>` for Run keys and Startup folders (low, per item). `task.<hash>` for tasks outside `\Microsoft\`, a weak filter (R8). **GAP:** packaged startup tasks. |
| 2 | Resident background processes: updaters, sync clients, tray agents, WebView2 hosts, widgets, phone and cross-device hosts | Each holds memory. Some wake up on timers. On 4 to 8 GB of RAM they push other programs out of memory. | Microsoft lists turning off background apps and permissions, uninstalling unused apps and monitoring heavy processes [VERIFIED: S1]. On the test PC, 22 window-less Microsoft app processes sat in the user session: 10 Copilot, 6 WebView2, 3 Widgets, Phone Link, Cross Device and the touch keyboard host [MEASURED: test PC, build 26300, `Get-Process` by session and `MainWindowHandle`]. | Uninstall or turn off what is not used. Background permission per app is under Installed apps > Advanced options; the old page is deprecated [VERIFIED: S23]. | Debloat and ads items with `perf` = `reduces-background` (`ads.widgets`, `ads.edge.background`, `ads.backgroundapps` and others; all off). **GAP:** no report of resident processes or non-Microsoft services. |
| 3 | Memory pressure | Two different problems. When committed memory nears the commit limit (RAM plus page files), allocations fail and programs can crash or refuse to start. When the working sets of running programs exceed RAM, Windows pages heavily (hard faults) and the PC stalls. A system-managed page file grows when commit reaches 90% of the limit, so the limit itself moves. | Commit limit and page file growth [VERIFIED: S25, a page written for Windows 10]. Test PC, first reading at idle with tooling: 7,015 MB committed of an 8,710 MB limit (80%), about 750 MB available. Three days later the page file had grown from 4,614 to about 4,840 MB and the limit to about 9,370 MB; commit was 73 to 81% of it, 1.7 to 1.8 times the installed RAM; available memory was 480 to 690 MB; `\Memory\Pages Input/sec` ran at 4,000 to 36,000 in 2-second samples [MEASURED: test PC, build 26300, `Get-Counter`, `Win32_PageFileUsage`]. A percentage of a growing limit hides growing commit. | Fewer resident programs (rows 1 and 2). More RAM. Not "RAM cleaning" (section 3). | **GAP:** `-Doctor` has no memory check. `rep.pagefile` (moderate, off) restores a system-managed page file. |
| 4 | Nearly full system drive | Updates need room. A system-managed page file cannot grow. Low space "can reduce system performance". | [VERIFIED: S1]; Windows 11 may need more storage over time for updates [VERIFIED: S28]; page file growth [VERIFIED: S25]. On the test PC, `%TEMP%` held 4,480 MB, but 3,652 MB of it was the research tooling's live working folder, which a cleaner must not touch while the tool runs. The rest was a 428 MB WinGet cache, a 351 MB installer package and about 50 MB of small files [MEASURED: test PC, build 26300, top-level folder sizes with `-Force`, reparse points skipped]. A used PC's `%TEMP%` will look different. | Free space: temp files, caches, update leftovers, old installations. Storage Sense keeps doing it later. Fettle's age test and files-in-use handling (note 05) keep live working folders. | Many items, `sys.temp.user` on by default. `-Doctor` warns under 10% free (`low-disk-space`) and under 1 GB (`disk-full`). |
| 5 | Pending restart, pending updates and long uptime | Updates and file operations wait for a restart. Updates that are downloaded but not installed, and servicing work after a restart, keep the disk busy after boot. With Fast Startup, Shut down does not end the kernel session; Restart does a full boot. | Microsoft's last tip is to close apps and restart [VERIFIED: S1]. Restart uses the traditional boot; Shut down uses fast startup, which logs users off and hibernates the kernel session [VERIFIED: S19, S27]. With Fast Startup off, Shut down is a full boot too [VERIFIED: S19]. Test PC: the Copilot app's updater had queued three deletes in `PendingFileRenameOperations` (an old executable and two folders under its own `Temp` folder in `%ProgramFiles(x86)%\Microsoft\Copilot`); servicing flags were clear [MEASURED: test PC, build 26300, `Get-ItemProperty` on `Session Manager`]. An offline Windows Update search found no pending updates in 3.6 s [MEASURED: test PC, build 26300, `Microsoft.Update.Session` with `Online` = false]. | Install pending updates, then Restart (not Shut down) at the end of a cleanup. | `-Doctor` `pending-restart` (Component Based Servicing and Windows Update flags) and `long-uptime` (7 days or more). `PendingFileRenameOperations` raises an info line only. **GAP:** no other pending indicators and no pending-update check (R18). |
| 6 | Security suites, file-system filters, slow or leftover drivers and boot-time services | A file-system minifilter sees every file open, so a heavy one slows every program. A slow driver or service delays every boot. Third-party antivirus and security suites, often manufacturer trialware, add both. Filters left by uninstalled security, VPN or backup tools can still load. | Microsoft's boot benchmarking advice says antivirus may scan binaries as other processes load them and so slows those components too [VERIFIED: S37]. Diagnostics-Performance event 102 names slow drivers and event 103 slow services [VERIFIED: event descriptions from `Get-WinEvent -ListProvider`]. Test PC: Defender's engine was the largest event 101 entry, up to 31.2 s of degradation in one boot; one event 102 for a hypervisor network extension driver, 2.1 s; 14 loaded minifilters, all inbox [MEASURED: test PC, build 26300, `Get-WinEvent`, `fltmc filters`]. Microsoft lists optional driver updates first [VERIFIED: S1]. | Keep one security product. Remove a third-party suite with its vendor's removal tool if the user does not want it. Update or remove a slow driver with its vendor's tool. Note 07 covers leftover services and drivers. Never turn Defender off (REFERENCE section 6). | **GAP:** no report of events 101 to 110 and no minifilter report (R17). `sto.drivers.old` and `sto.ghostdevices` exist (both high, off) but do not address slow drivers. |
| 7 | Browser extensions, and too many open tabs | Content scripts run on every page. | DebugBear's 2020 test of the top 100 Chrome extensions (median of 7 runs) saw a simple page's CPU time rise from about 40 ms to 559 ms with one extension and 507 ms with another [COMMUNITY: C7]. Its 2021 test of about 1,000 extensions found a coupon extension added 825 ms of CPU time on e-commerce sites [COMMUNITY: C8]. Its 2024 article measured the same extension adding 1.5 s of CPU on a furniture retailer's homepage [COMMUNITY: C14]. | Remove unused extensions. Use the browser's own reset. | **GAP:** no extension report. `browser.*.cache` frees space only. |
| 8 | Shell extensions and icon overlays | Legacy context-menu handlers run inside Explorer. A slow or broken one stalls right-clicks or Explorer. Windows 11 still loads them when the user opens "Show more options". | Microsoft: "Many commands run in-process in Explorer, which can cause performance and reliability issues"; this describes the Windows 10 menu, and "Show more options" still loads the old menu [VERIFIED: S30]. Test PC: 66 static handlers, none non-Microsoft; icon overlays from OneDrive, Enhanced Storage and Offline Files [MEASURED: test PC, build 26300, `reg query` of `shellex` keys]. | Uninstall the owning program. Fettle only reports: REFERENCE section 6 refuses context-menu managers. | **GAP:** no report. |
| 9 | Oversized or broken search index | The indexer uses CPU and disk. Microsoft calls more than 400,000 items a performance problem. | Typical is under 30,000 items; a power user up to 300,000. Microsoft's remedy for too many items is excluding folders or file types. After a rebuild, the indexer may need up to 24 hours. Measure `Windows.db` (Windows 11) by Size on disk [VERIFIED: S24]. Test PC: 14.1 MB index folder, `Windows.db` 5.6 MB; about 605 indexed items visible to the user; service running; the Application log shows only the full index reset during setup [MEASURED: test PC, build 26300, folder size; OLE DB `SYSTEMINDEX` count; `Microsoft-Windows-Search` events 1003 to 1010]. | Too many items: exclude folders or file types in Settings > Privacy & security > Searching Windows. Broken: rebuild. Never turn indexing off. | `rep.search` (moderate, off, `slower-short`). It also resets indexed locations to defaults, which undoes the user's exclusions (catalog description). |
| 10 | Power mode, visual effects and notifications | Settings, not accumulated junk. | Microsoft suggests Best performance power mode, the best-performance visual effects option and fewer notifications on Windows 11; the Windows 10 tab names the High performance power plan instead [VERIFIED: S1]. | Change the setting if the user wants. | Out of scope for cleaning. REFERENCE section 6 explains why Fettle does not change visual effects. A link to the setting is enough. |
| 11 | Malware | Uses CPU and disk. | [VERIFIED: S1] | Windows Security scan. | Out of scope. |
| 12 | Leftovers of uninstalled programs | Mostly space. Leftover services, tasks, shell extensions and drivers can still run (rows 1, 2, 6, 8). | One lab study saw memory use and disk use climb over 100 install and uninstall cycles in a Windows 10 VM. Its method is weak: one VM, no repeated runs [VERIFIED: C9, journal]. | Note 07 (leftovers, tiers A to D all opt-in), note 06 (registry, opt-in). | Proposed in notes 06 and 07. |
| 13 | Component store and update leftovers | Space only. Windows cleans it itself: its `StartComponentCleanup` task waits at least 30 days after an update before it removes the previous versions, so updates can be rolled back [VERIFIED: S36]. | [VERIFIED: S26, S36]. Test PC: the task last ran on day 1 with result 0 [MEASURED: test PC, build 26300, `Get-ScheduledTaskInfo`]. | Let Windows do it. A manual `DISM /StartComponentCleanup` deletes previous versions at once, without the 30-day grace [VERIFIED: S36]. | `wu.componentcleanup` (low, deep preset), `wu.analyze` (safe). |
| 14 | Old driver packages and ghost devices | Space and clutter. No source shows a speed effect. | Test PC: DriverStore 486.7 MB; 14 `oem*.inf`; 1 non-present device [MEASURED: test PC, build 26300, `pnputil /enum-drivers`, `pnputil /enum-devices /disconnected`]. | Leave alone unless space is short. | `sto.drivers.old`, `sto.ghostdevices` (both high, off). |
| 15 | Thumbnail, icon, font and shader caches | Small. Clearing them makes Explorer and games slower until they rebuild. | REFERENCE section 5. Windows' own Disk Cleanup texts say the shader cache can speed up application load time and is regenerated as needed, and that thumbnails let folders display quickly and are recreated as needed [MEASURED: test PC, build 26300, description strings in `d3dscache.dll` and `thumbcache.dll`]. No source found quantifies the rebuild cost (open question 13). Test PC: `%LOCALAPPDATA%\Microsoft\Windows\Explorer` 9.5 MB in total. | Clear only when broken (wrong icons or thumbnails). | `sys.thumbcache` (low), `rep.iconcache`, `rep.fontcache`, `sys.d3dscache`, all `slower-short`. |
| 16 | Browser caches | Space. Clearing makes the next visits slower. | REFERENCE section 5. Test PC: Edge `User Data` 527.5 MB, of which `component_crx_cache` 175.9 MB (note 03). Chromium caps its HTTP disk cache at 320 MiB per profile on Windows by default, less when free space is low (8.10). | Clear for space only. | `browser.*.cache` (on by default). `component_crx_cache` is a gap (note 03). |

What this means for Fettle: rows 1 to 6 decide whether a PC feels new. Fettle already handles row 4 well and rows 1 and 5 partly. The largest missing pieces are packaged startup tasks, a memory check, a minifilter and security-suite report, and a report that names slow drivers, services and apps, with each boot classified.

## 3. Myths: what does not make a PC feel new

These are already settled in REFERENCE.md. This table only points to them.

| Claim | What the sources say | Where |
|---|---|---|
| Registry cleaning speeds up Windows | Microsoft does not support registry cleaners. Its policy page was withdrawn in 2026; an archived copy remains [VERIFIED: S13]. Fettle's opt-in abandoned-entry category is for tidiness and promises no speed. | [REFERENCE section 6](../../REFERENCE.md#6-what-fettle-deliberately-does-not-do), note 06 |
| "Free up RAM" or memory boost | Standby memory is a cache. Trimming it forces later re-reads. PC Manager's Boost lowered RAM use by about 5% in one review; a PCMark 10 run moved 9 points, and a later Health Check 48 points, both small [COMMUNITY: C3, summarising a PCMag review]. | [REFERENCE section 6](../../REFERENCE.md#6-what-fettle-deliberately-does-not-do) |
| Clear Prefetch for a faster boot | Prefetch speeds launches and boot. Clearing it makes the next ones slower. | [REFERENCE section 5](../../REFERENCE.md#5-performance-what-actually-helps), `log.prefetch` (`slower-short`) |
| Turn off Windows Search | Microsoft notes that some antivirus and "Optimize your PC" applications disable the Windows Search service, and recommends not running them if you want to use Search [VERIFIED: S24]. | REFERENCE section 6 |
| Clear icon, thumbnail and shader caches for speed | Clearing costs time while they rebuild. | REFERENCE section 5 |
| Remove every inbox app for speed | An app that is installed but never runs costs disk space, not speed. What runs matters (section 2, rows 1 and 2). | REFERENCE 4.11 and 4.14 |
| Disable services in bulk | Breaks features. Fettle does not do it. | REFERENCE section 6 |

Microsoft classes software as unwanted when it shows "exaggerated claims about your device's health" or "misleading or inaccurate claims about files, registry entries, or other items", or alarming claims that demand action [VERIFIED: S29, "Lack of choice"]. The criteria forbid misleading or exaggerated claims. They do not forbid scores or counts as such. Fettle's design choice is to show measured values and their source, with no health score and no "problems found" counter, because those invite exactly the claims the criteria describe. The same page's "Tampering software" section lists disrupting critical services and unauthorized registry changes [VERIFIED: S29]. That is why the files-in-use levels that end programs or close handles (note 05) and the registry tiers (note 06) stay user-initiated, visible, journaled and outside presets.

## 4. Microsoft's own "as new" tools

### 4.1 Overview

| Tool | Where | What it keeps | What it removes or changes | Versions | Relation to Fettle |
|---|---|---|---|---|---|
| Reset this PC, Keep my files, local reinstall | Settings > System > Recovery | User accounts, files, and a list of settings: domain, Windows Update, libraries, lock screen, themes, regional settings, Wi-Fi profiles, Windows Welcome and user-controlled privacy settings [VERIFIED: S16] | Desktop apps and Store apps the user installed. Windows, Program Files, ProgramData and the AppData folders are refreshed; the old AppData stays in `Windows.old` for a while. Manufacturer desktop apps captured in the provisioning package come back, even if the user had uninstalled them. The activity-history privacy setting is turned on [VERIFIED: S4, S16] | Windows 10 and 11 | Fettle's "As new" is the non-destructive alternative. Link to it; never run it. |
| Reset this PC, cloud download | Same | Same | Same, but Windows is downloaded. It reinstalls the same build, version and edition [VERIFIED: S31] | Windows 10 2004 and later, not LTSC [VERIFIED: S15, S31] | Same. Useful when the component store is damaged, because local reset rebuilds Windows from it [VERIFIED: S16]. |
| Reset this PC, Remove everything | Same | Nothing personal | Everything; optional data erasure that Microsoft says does not meet government and industry standards [VERIFIED: S16] | Windows 10 and 11 | For selling or giving away a PC. Not Fettle's job. |
| Restore preinstalled apps: No | Reset options | Same as Keep my files | Also skips the manufacturer's customisations: auto-apply folders, desktop applications and extensibility points [VERIFIED: S15] | Since Windows 10 1903, where "Preinstalled apps" arrived as a new option under Keep my files [VERIFIED: S15] | The closest Microsoft gets to "as new without OEM extras". |
| Fresh Start | Windows Security > Device performance & health, until Windows 10 2004 [PRESS: C6] | Files, some settings | Every app not in Windows | Retired; press reports quote Microsoft saying the entry moved into Reset with 2004 [PRESS: C6] | History only. S11 still mentions it; S5 now opens the reset page [VERIFIED: S5, S11]. |
| Fix problems using Windows Update (Reinstall now) | Settings > System > Recovery | Apps, files and settings [VERIFIED: S3, S6] | Reinstalls the current Windows version [VERIFIED: S3, S6] | Windows 11 with the 2022 update and the February 2024 optional update or later; not available on devices whose updates are managed (Autopatch, the deployment service, some MDM and Group Policy update settings) [VERIFIED: S6] | The right escalation when DISM and SFC cannot repair Windows. Fettle should link to it, and say when the PC's update management hides it. |
| Cloud rebuild | Settings > System > Recovery, or WinRE > Troubleshoot | Nothing | Installs fresh Windows and drivers from Windows Update; removes files, apps and settings [VERIFIED: S3] | Current Windows 11 | Last resort. Link only. |
| Point-in-time restore | WinRE | - | Returns the whole PC, personal files included, to a point up to a few days back [VERIFIED: S3] | Windows 11 24H2 and later [VERIFIED: S3] | Not a cleaner. Fettle's journal is per item. |
| System Restore | `rstrui.exe` | Personal files | System files, drivers, registry, some apps | All | Fettle already creates a restore point before a run when protection is on (REFERENCE 3). |
| Go back to the previous version | Recovery | Personal files | Apps, drivers and settings added or changed after the upgrade are removed; reverts a feature update within 10 days [VERIFIED: S3] | All | Fettle's `sto.cleanmgr.windowsold` (high) removes this option. The "As new" preset must not include it. |
| Quick machine recovery | Automatic | Everything | Helps devices recover from repeated startup failures caused by a known, widespread issue, using fixes from Windows Update in WinRE [VERIFIED: S3] | Windows 11 24H2 and later | Unrelated to cleaning. |
| Storage Sense | Settings > System > Storage | User files outside the chosen rules | Temp files, Recycle Bin after a period, optional Downloads, OneDrive files made online-only [VERIFIED: S8] | Windows 10 and 11; system drive only [VERIFIED: S8] | `sto.storagesense.policy` (low, off). Keeps a cleaned PC clean. |
| Cleanup recommendations | Settings > System > Storage | Everything until the user picks | Temporary files, large or unused files, files synced to the cloud, unused apps [VERIFIED: S7] | Windows 11 | The "unused apps" idea is useful for Fettle's inventory (open question 5). |
| Disk Cleanup | `cleanmgr.exe` | - | Handler-based categories; preselects Downloaded Program Files, Temporary Internet Files and Thumbnails [VERIFIED: S7] | All | `sys.cleanmgr.*`, `sto.cleanmgr.*` (note 02). |
| Startup apps page and Task Manager | Settings > Apps > Startup (`ms-settings:startupapps`) | - | Turns a startup app off | Windows 10 and 11 | The same list Fettle should show (section 6). |
| PC Health Check | App | - | Shows storage, startup time, battery and update status | Windows 10 and 11 | No thresholds are published [VERIFIED: S10]. |
| Clean boot | `msconfig` and Task Manager | - | Starts Windows with only Microsoft services and no startup apps, to isolate a cause [VERIFIED: S12] | All | A diagnostic. Fettle's startup review is the permanent version for chosen items. |
| Windows Backup | App | Copies Desktop, Documents, Pictures, Videos and Music to OneDrive, plus the app list and settings [VERIFIED: S9] | - | Windows 10 and 11 | Run before any reset. It does not copy AppData (section 4.5). Not needed for Fettle's in-place work. |
| Microsoft PC Manager | Microsoft Store app | - | Section 4.4 | Windows 10 19042 and later [VERIFIED: S32] | The nearest Microsoft equivalent of a Fettle run. |

How much does a clean image itself help? The only comparisons found are old press tests of Microsoft's Signature PCs, sold without trialware. They booted faster than stock PCs, and shutdown was a draw [PRESS: C10]. Another review noted that Microsoft's own speed claims came without a published method [PRESS: C11]. That supports the ranking in section 2: what runs at start-up matters most. It is not a measurement Fettle can quote as a promise.

### 4.2 Reset this PC in detail

What Keep my files keeps and loses:

- **Kept:** user accounts and group memberships; domain settings; Windows Update settings; library settings; lock screen background and desktop themes; international settings; wireless network profiles; settings configured in Windows Welcome; user-controlled privacy settings such as location, camera and microphone. The activity-history setting is turned on by default after the reset [VERIFIED: S16].
- **Refreshed:** `%WINDIR%`, Program Files, Program Files (x86), ProgramData, and `AppData\Local`, `LocalLow` and `Roaming` in each profile. The old AppData folders are available in `Windows.old` [VERIFIED: S16]. Windows Backup does not copy AppData, so browser profiles and app data the user wants must be copied out of `Windows.old` before Windows removes it [INFERENCE: S9 lists the backed-up folders and AppData is not among them]. How long a reset's `Windows.old` stays is not stated in the sources read [ASSUMPTION]. Microsoft's sources disagree here: its support article on `Windows.old`, read for section 8, says that Reset this PC does not create a `Windows.old` folder [VERIFIED: S54]. Until a VM test settles it, Fettle's reset advice says to copy wanted AppData out before the reset and not to count on `Windows.old` afterwards [INFERENCE].
- **Removed:** desktop apps and Store apps the user installed [VERIFIED: S16].
- **Restored:** preinstalled Windows apps, in their updated state. Manufacturer desktop apps captured in the provisioning package, in their factory condition, "even if users have previously uninstalled them", unless "Restore preinstalled apps" is No [VERIFIED: S15, S16].
- **Drivers:** on Windows 11, drivers installed at the time of reset are restored [VERIFIED: S16].
- **Removed-apps list:** the reset leaves a list of removed apps on the desktop [COMMUNITY: search-result summaries of a Microsoft Learn training module that now redirects to the training catalogue].
- **Source of Windows:** a local reset rebuilds Windows from the component store (WinSxS), with no separate recovery image [VERIFIED: S16]. When the reset starts from Settings, Windows first scans the component store and repairs corrupt files through Windows Update when it can [VERIFIED: S15]. Because reset restores the updated state, Microsoft says marking updates permanent with `/ResetBase` is "not required nor recommended" [VERIFIED: S16].
- **Extra apps:** language packs not used within 7 days after setup are removed [VERIFIED: S16].

What this means for Fettle:

- Reset is the only Microsoft tool that makes Windows itself as new. Its cost is every app the user installed, their settings in `AppData`, and the time to reinstall them. It can also bring back manufacturer apps that the user, or Fettle's debloat categories, had removed.
- Fettle's `wu.resetbase` (high, off) is excluded from the "As new" preset. Microsoft calls `/ResetBase` not required nor recommended for push-button reset [VERIFIED: S16]. Its documented cost is that existing update packages can no longer be uninstalled [VERIFIED: S36], which removes step 3 of the recovery order below.
- When `wu.analyze` or `rep.dism` reports a component store that cannot be repaired, Fettle should point to Fix problems using Windows Update first, then a cloud download reset. Microsoft's order for a PC that still starts is: troubleshooter, reinstall Windows, uninstall an update, point-in-time restore, reset, cloud rebuild [VERIFIED: S3, scenario A].

### 4.3 Storage Sense and cleanup recommendations

Storage Sense works on the system drive only. It deletes temp files, empties the Recycle Bin after a set time, optionally cleans Downloads, and makes old OneDrive files online-only [VERIFIED: S8]. Microsoft's FAQ says it is off by default and Windows may turn it on when space is low [VERIFIED: S8]. On the test PC it was on (`01` = 1), with the run cadence value `2048` = 0 [MEASURED: test PC, build 26300, `reg query` of `HKCU\Software\Microsoft\Windows\CurrentVersion\StorageSense\Parameters\StoragePolicy`]. Community sources map 0 to "During low free disk space" [ASSUMPTION: Microsoft does not document the value]. With that cadence Storage Sense does not clean on a schedule, so it would not keep `%TEMP%` small on its own [INFERENCE]. Review note: the review linked this cadence to the size of `%TEMP%`; most of that size was the research tooling's live folder (section 2, row 4), which no cleaner should remove.

Cleanup recommendations in Windows 11 group four kinds: temporary files, large or unused files, files synced to the cloud, and unused apps [VERIFIED: S7]. Two of them touch user data. Fettle must never select user files, but it can link to `ms-settings:storagerecommendations` [VERIFIED: S23] from the report.

### 4.4 Microsoft PC Manager

PC Manager is a Microsoft Store app (product `9PM860492SZD`, family `Microsoft.MicrosoftPCManager_8wekyb3d8bbwe`). It needs Windows 10 build 19042 or later on x64 or Arm64 [VERIFIED: S32; `MinVersion` 2814751015043072 decodes to 10.0.19042.0]. Its website did not resolve from the test network on first try (the network's DNS filter returned 0.0.0.0). A later check resolved it, and its terms of service were read in full [VERIFIED: S33]. Feature names below come from the terms; behaviour details come from press and community reviews.

| PC Manager feature (name in the terms) | What the terms and reviewers say | Fettle equivalent | Comment |
|---|---|---|---|
| Boost ("One Click Acceleration") | Clears temporary system files and optimizes memory use [VERIFIED: S33]; reviewers say it trims background processes [COMMUNITY: C3, C4; PRESS: C5] | `sys.temp.user`, `sys.temp.windows` (with Fettle's age test) | The memory half is the RAM-optimizer myth (section 3). Measured effect was small [COMMUNITY: C3]. |
| Smart Boost ("Intelligent Acceleration") | "Automatically cleans up the system's temporary files and memory when the temporary files reach 1GB" [VERIFIED: S33]; PCMag also described it reacting to high memory use [COMMUNITY: C3] | None; Storage Sense does scheduled temp cleanup | Fettle should not add a resident component. |
| Deep cleanup | Junk files including browser and app caches [VERIFIED: S33]; reviewers list logs, temp files, Recycle Bin, Windows Update leftovers and Prefetch [COMMUNITY: C4; PRESS: C5] | Most catalog categories | Prefetch is excluded in Fettle by design (REFERENCE 5). |
| Health check ("Health Checkup") | Finds useless files and risky system problems and suggests fixes [VERIFIED: S33]; reviewers list Delivery Optimization files, DirectX shader cache, temp files, thumbnails, usage traces, unused apps and restoring some defaults [COMMUNITY: C3, C4] | `sys.deliveryopt`, `sys.d3dscache`, `sys.thumbcache`, privacy items | Shader and thumbnail clearing is `slower-short` in Fettle. |
| Storage management ("Disk Analysis", "Space Management") | Disk use by file type; large, downloaded and duplicate files [VERIFIED: S33] | None | User data. Fettle may report sizes but never selects user files. |
| Process management | Closes unneeded application processes [VERIFIED: S33] | Files-in-use levels 1 and 5 (note 05), opt-in | Fettle ends programs only when a cleanup needs it and the user has allowed it. |
| Startup item management | Controls which items run when Windows starts [VERIFIED: S33] | `startup.<hash>`; packaged tasks are a **GAP** | Same direction as Fettle's startup review. |
| Application uninstallation | Uninstalls most applications; some Windows apps cannot be removed [VERIFIED: S33] | Debloat categories (`appx` and `win32` actions) for catalog apps | Fettle removes only apps its catalog knows, each with its own risk. |
| Toolbox and gadgets | Windows utilities and quick links [VERIFIED: S33] | None | Out of scope. |
| Windows Update, virus and threat protection, reset default apps, taskbar repair, app pop-up management | Present [VERIFIED: S33] | None | Out of Fettle's scope. Security scanning belongs to Windows Security. |

Lessons for Fettle:
1. Microsoft's own cleaner shows freed bytes and trace counts. A reviewer saw 9.1 GB freed and 2,915 usage traces [COMMUNITY: C3]. Large numbers look impressive but say nothing about speed. Fettle should report bytes freed and the measured before-and-after values, and keep them separate.
2. PC Manager mixes space cleanup with memory trimming. Fettle keeps memory out.
3. PC Manager runs in the background and cleans on its own trigger. Fettle is a single script that runs when asked. That is a feature: it adds nothing resident. Scheduled temp cleanup belongs to Storage Sense (REFERENCE section 6).

### 4.5 Windows Backup

Windows Backup copies Desktop, Documents, Pictures, Videos and Music to OneDrive. It also saves the list of installed apps as pins and saves settings: accessibility, accounts and Wi-Fi passwords, personalisation, language and others [VERIFIED: S9]. Store apps reinstall from their pins; other apps link to their websites. Restore happens during setup with the same personal Microsoft account; work and school accounts are not supported [VERIFIED: S9]. The `ms-settings:backup` URI is deprecated on Windows 11 [VERIFIED: S23]. AppData is not in the list, so browser profiles, app settings and app data are not backed up [INFERENCE: S9].

For Fettle this matters only in the "use Reset instead" advice (section 6.6): back up first, and copy app data the user wants before the reset. Whether a reset keeps the old AppData in `Windows.old` is disputed between Microsoft sources (4.2).

## 5. Measuring freshness (read-only)

### 5.1 The freshness report

Fettle should produce a report that reads everything below and changes nothing. Each row lists its source, whether it needs elevation, and the value on the test PC.

| Metric | Source | Admin | Test PC value | Use |
|---|---|---|---|---|
| Boot time and its phases | `Microsoft-Windows-Diagnostics-Performance/Operational`, event 100: `BootTime`, `MainPathBootTime`, `BootPostBootTime`, `BootKernelInitTime`, `BootDriverInitTime`, `BootDevicesInitTime`, `BootSmssInitTime`, `BootAutoChkTime`, `BootUserProfileProcessingTime`, `BootExplorerInitTime`, `BootNumStartupApps`, `UserLogonWaitDuration`, `BootIsRebootAfterInstall`, `BootIsDegradation`, `BootIsStepDegradation`, `BootIsGradualDegradation`, `BootImprovementDelta`, `BootDegradationDelta` | Yes. The channel grants read to Administrators, LocalService, NetworkService and service logon users (SDDL `SU`), not to Event Log Readers [MEASURED: test PC, build 26300, `wevtutil gl`; VERIFIED: S38 for `SU`]. The Diagnostic Policy Service (`DPS`, running as LocalService) writes it; with `DPS` disabled there is no boot data [MEASURED: test PC, build 26300, event 100 `ProcessId` is the `svchost` that hosts only `DPS`, user S-1-5-19] | Median of 5 boots: `BootTime` 47.2 s (28.9 to 192.7); main path 19.7 s; post-boot 30.3 s; Explorer 7.0 s. Per-column medians come from different boots and do not add up. None of the 5 is a normal boot (5.3) | Before and after, normal boots only; trend |
| Boot classification | System log: User32 1074 (who restarted and why), EventLog 6008 and Kernel-Power 41 (unclean shutdown), `WindowsUpdateClient` 19, 20 and 43 (update installed, failed, started), EventLog 104 (a log was cleared); Setup log: `Microsoft-Windows-Servicing` 2 and 4 (package state changes, restart needed) | No. Interactive users can read System and Setup [MEASURED: test PC, build 26300, `wevtutil gl`] | Boots 1 and 2 after restarts started by Settings flows during setup; boot 3 after a Windows Update restart; boot 4 after the TrustedInstaller restart of the 26H2 feature update; boot 5 after an unclean shutdown | Label each boot setup, update, unclean or normal; compare normal boots only |
| Who slowed the boot | Same log, events 101 (app), 102 (driver), 103 (service), 106 (prefetch), 107 and 108 (policy), 109 (device), 110 (session manager); 200 to 203 for shutdown | Yes | Latest boot: Claude 17.6 s and Defender's engine 4.1 s (event 101). Across boots also `svchost` (up to 27.4 s), `MsMpEng` (up to 31.2 s), `explorer`, `SearchHost`, `StartMenuExperienceHost`; event 102: one driver, 2.1 s | Names to show in the startup review. Windows and security components are labelled "Part of Windows" or "Security", with no action |
| Firmware time | `HKLM\SYSTEM\CurrentControlSet\Control\Session Manager\Power` value `FwPOSTTime` (Task Manager's "Last BIOS time") | No | 0 (VM) | Moment 1 includes it; event 100 does not |
| Diagnostic Policy Service | `Get-Service DPS` start type and status | No | Automatic, running | When off, say there is no boot data and why |
| Sign-in launch timeline | `Microsoft-Windows-Shell-Core/Operational`: 9705 and 9706 (Run key enumeration), 9707 and 9708 (each Run command), 62408 and 62409 (each packaged startup task) | No. Interactive users and Event Log Readers can read this channel [MEASURED: test PC, build 26300, `wevtutil gl`] | Run keys done in 1.1 s; packaged tasks took 21.5 s more; per-user `RunOnce` started 22.7 s after the Run keys. The log is circular, 1 MB, and was already full after three days (1,918 records), so it holds only recent sign-ins [MEASURED: test PC, build 26300, `Get-WinEvent -ListLog`] | Per-item launch time without elevation. Capture on each run. 62408 and 62409 mark when Explorer's launch call starts and returns, not the app's CPU or disk cost |
| Boot type | System log, `Microsoft-Windows-Kernel-Boot` event 27 | No | 8 boots, all type 0: 2 during setup, 6 after | Tells full boots from fast startup (open question 2) |
| Startup items beyond a fresh install | Run keys, Startup folders, packaged `StartupTask` values (`State`, `UserEnabledStartupOnce`, `ShowNotification`, `LastDisabledTime`), `StartupApproved` | No (HKLM read is allowed) | 2 Run entries; 5 packaged tasks at state 2, of which 3 launched; fresh 26H2 has 2 and 4 (note 01, 7.1) | "N more than a fresh install" with owners. Running user only (R19) |
| Services beyond a fresh install | `Win32_Service` with start mode and the signer of the image | No | 279 services, 67 automatic; 2 non-Microsoft automatic and running (VM balloon driver service, the Claude VM service) | Report only |
| File-system minifilters | `fltmc filters` (loaded, with altitude); `HKLM\SYSTEM\CurrentControlSet\Services\<name>\Instances` (registered) with the signer of the driver image | `fltmc`: yes. It failed with access denied under a basic-user token [MEASURED: test PC, build 26300]; Microsoft says to run it in an administrator prompt [VERIFIED: S40]. Registry: no | 14 loaded, 24 registered, all Windows inbox | Report non-Microsoft filters with their owner; compare with the baseline (R17) |
| Scheduled tasks beyond a fresh install | `Get-ScheduledTask`, triggers, and the signer of each action's program or COM server | No | 252 tasks; 5 outside `\Microsoft\`, all Microsoft (two Edge Update, two OneDrive per user, one SoftLanding per user); 158 of 254 actions are COM handlers [MEASURED: test PC, build 26300] | Report and `task.<hash>`; classify by signer, not by folder (R8) |
| Processes in the user session | `Get-Process` by session; window-less app processes | No | 90 in the user session, 43 of them window-less app processes (21 from the research tooling) | Resident load |
| Memory | `\Memory\Committed Bytes`, `\Memory\Commit Limit`, `\Memory\Available MBytes`, `\Memory\Pages Input/sec`, installed RAM | No | 73 to 81% of the limit across readings; commit 1.7 to 1.8 times RAM; 480 to 750 MB available; 4 GB RAM | Section 2, row 3 |
| Free space | System volume | No | 9.62 GB (15.3%) | Section 2, row 4 |
| Search index | Size on disk of `Windows.db` (Windows 11) or `Windows.edb` (Windows 10) under `%PROGRAMDATA%\Microsoft\Search\Data\Applications\Windows`; item count; `WSearch` start type and status; Application log `Microsoft-Windows-Search` events | Size: yes. Count: the user's own view without elevation. Service and events: no | 14.1 MB folder, `Windows.db` 5.6 MB; about 605 items; running; only the setup-time full reset in the log | Too many items: link to exclusions. Broken: offer a rebuild (R13) |
| Pending restart | `RebootPending`, `RebootRequired`, `PendingFileRenameOperations` (same as `-Doctor`); also `PendingFileRenameOperations2`, Component Based Servicing `PackagesPending`, `UpdateExeVolatile`, pending computer rename and domain join [ASSUMPTION: indicators used by community tools; Microsoft documents only `MoveFileEx` for the rename list] | No | 3 queued deletes from the Copilot app's updater; `-Doctor` shows these as an info line, not as a pending restart | End the "As new" run with a restart |
| Pending updates | Windows Update Agent offline search (`IUpdateSearcher` with `Online` = false) for updates not installed and whether they are downloaded [VERIFIED: S41]; servicing events since the last boot | No | 0 pending, 3.6 s; servicing events at boot 4 | Suggest installing updates before measuring "after" |
| Uptime | `[Environment]::TickCount64` or `LastBootUpTime` | No | 56 hours | `-Doctor` `long-uptime` |
| Component store | `wu.analyze` (`DISM /AnalyzeComponentStore`) fields: actual size, backups and disabled features, cache and temporary data, last cleanup, reclaimable packages, cleanup recommended [VERIFIED: S26]; last run of Windows' `StartComponentCleanup` task | `wu.analyze`: yes. Task info: no | Not run (this research did not run DISM); the task last ran on day 1 | Decide whether to offer `wu.componentcleanup` (section 6.2, step 5) |
| Drivers and devices | `pnputil /enum-drivers`, `pnputil /enum-devices /disconnected` | No | 14 `oem*.inf`; 1 ghost device | Report; no speed claim |
| Browser profiles | Profile folder sizes; extensions from `Preferences` and `Secure Preferences` (Chromium) or `extensions.json` (Firefox) | No | Edge 527.5 MB; 1 Web Store extension (Google Docs Offline, external install); the rest are built-in components | Report and link to the browser's reset |
| Shell extensions | `shellex\ContextMenuHandlers`, `DragDropHandlers`, `PropertySheetHandlers`, `CopyHookHandlers` under `*`, `AllFilesystemObjects`, `Directory`, `Directory\Background`, `Folder`, `Drive`, `DesktopBackground`; `ShellIconOverlayIdentifiers`; signer of the DLL | No | 66 handlers, 0 non-Microsoft | Report; a missing DLL is a leftover (note 07) |
| Disk | `Get-PhysicalDisk` health and media type | No | Healthy; media type unspecified (VM) | An HDD is the biggest hardware limit; say so |
| Logs cleared | System event 104 with the channel name | No | None | Say when the boot or sign-in history starts after a wipe |

### 5.2 Reading event 100 correctly

- **Phases.** Main path runs from the end of firmware start-up to the desktop [VERIFIED: S18]. Post-boot then runs until the PC is idle. Microsoft's Post On/Off assessment, a 2019 Windows Assessment Console metric for Windows 8 and 10, counts 5 s of idle gathered in 500 ms windows where CPU and disk use stay under 20%, with low-priority work ignored [VERIFIED: S17]. A Microsoft engineer's guide to Windows Performance Toolkit boot traces defines the post-boot phase as 10 s of accumulated time at 80% idle CPU and disk [VERIFIED: S37]. Microsoft does not document which rule event 100's `BootPostBootTime` uses [INFERENCE: two published rules differ]. `BootTime` equals `MainPathBootTime` plus `BootPostBootTime` in all five records [MEASURED: test PC, build 26300, event 100 XML].
- **Firmware.** Event 100 starts after firmware. Task Manager's "Last BIOS time" (`FwPOSTTime`) covers the firmware part of moment 1. It is 0 on this VM [MEASURED].
- **Sign-in wait.** `BootTime` leaves out the time the PC sits at the sign-in screen. That wait is in `UserLogonWaitDuration` [COMMUNITY: C1, C2, C12]. On the test PC boot 4 waited about 23 minutes at the sign-in screen (1,372,337 ms; about 24.8 minutes from `BootStartTime` to `BootEndTime`); its `BootTime` was still 87.8 s. Boot 4 came right after the restart that finished the 26H2 feature update [MEASURED: test PC, build 26300].
- **One phase can dominate.** In boot 3, main path was 160.1 s, of which `OtherLogonInitActivityDuration` was 144.9 s. Report the phases, not only the total. [MEASURED: test PC, build 26300, event 100 XML]
- **Other fields.** `BootAutoChkTime` is the time `autochk` spent checking disks at boot, a classic used-PC delay; it was 0 in all five records. `BootIsStepDegradation`, `BootIsGradualDegradation`, `BootDegradationDelta` and `BootImprovementDelta` show Windows' own judgement: boots 2, 3 and 4 were flagged with deltas of 12,416, 130,677 and 36,558 ms, and no boot showed an improvement [MEASURED: test PC, build 26300]. Microsoft does not document the baseline these deltas use [ASSUMPTION: a rolling per-PC baseline]. Show them as "Windows' own judgement", not as Fettle's.
- **Noise and classification.** Five boots ranged from 28.9 s to 192.7 s. Compare medians of at least three normal boots on each side [INFERENCE: a single boot after cleanup proves nothing]. `BootIsRebootAfterInstall` was false for all five, although boots 3 and 4 came right after Windows Update and TrustedInstaller restarts [MEASURED: test PC, build 26300]. The flag cannot be the only filter. Classify each boot from the System and Setup logs: the 1074 initiator and reason before it, `WindowsUpdateClient` and Servicing events between boots, and 6008 or Kernel-Power 41 for an unclean shutdown.
- **Startup app count.** `BootNumStartupApps` was 6, 7, 9, 11 and 7. At the latest boot, 7 equalled the 2 Run entries plus the 5 packaged tasks at state 2, but Shell-Core shows only 5 programs launched. At boots 3 and 4 the field matches no count built from Run entries, packaged tasks or Shell-Core launches [MEASURED: test PC, build 26300]. Its meaning is undocumented. Show it as "Windows' own count (undocumented)", never as a check on Fettle's count.
- **Missing records.** The System log held 8 Kernel-Boot event 27 records, all type 0: 2 setup (OOBE) boots before the first sign-in and 6 after. There were 5 event 100 records. The boot without one was a servicing boot: Windows Update restarted the PC, and TrustedInstaller restarted it again about 2 minutes later with no sign-in [MEASURED: test PC, build 26300, System 1074 and Kernel-Boot 27 in record order]. [INFERENCE: event 100 is written only for boots that reach a signed-in desktop and the post-boot phase]
- **Who writes it, and what erases it.** `DPS` writes event 100. Some debloat guides disable `DPS` [ASSUMPTION: community practice, not counted]; then there is no boot data at all, and the report must say so. Fettle's own `log.eventlogs` (high, off) clears every channel except Security, this one and Shell-Core included; it archives each to `.evtx` in the run folder first, and Windows writes System event 104 for each cleared log (catalog description). The report should say when the history starts after such a wipe. The "As new" preset excludes `log.eventlogs` (section 6.4).
- **Timestamps.** Use the duration fields. On the test PC the boot-time clock was 8 hours off.
- **Size.** The Diagnostics-Performance log held 25 records in 69,632 bytes of a 1,052,672-byte maximum, so it keeps a long history. Shell-Core is the opposite: full after three days [MEASURED: test PC, build 26300, `Get-WinEvent -ListLog`].
- **Deeper traces.** Windows Performance Recorder has On/Off boot profiles; a boot trace reboots the PC several times by default [VERIFIED: S20]. That is for experts, not the default report.

### 5.3 Reference values from the test PC

Event 100, oldest first, in milliseconds:

| Boot | `BootTime` | Main path | Post-boot | Explorer init | Startup apps (Windows' count) | Flagged as degraded (delta) | What came before the boot | Notes |
|---|---|---|---|---|---|---|---|---|
| 1 | 28,884 | 14,884 | 14,000 | 7,009 | 6 | No | Restart started by a Settings flow during setup (`RuntimeBroker`, "Other (Unplanned)") | |
| 2 | 46,535 | 19,735 | 26,800 | 12,225 | 7 | Yes (12,416) | Restart started by `SystemSettingsAdminFlows` during setup | |
| 3 | 192,677 | 160,077 | 32,600 | 4,449 | 9 | Yes (130,677) | Windows Update restart (`MoUsoCoreWorker`, "Service pack (Planned)") | Other logon activity 144,874; driver init 3,877 |
| 4 | 87,753 | 33,453 | 54,300 | 8,633 | 11 | Yes (36,558) | TrustedInstaller restart ("Upgrade (Planned)") that finished the 26H2 feature update, after a servicing boot with no sign-in | 23 min at the sign-in screen (excluded) |
| 5 | 47,229 | 16,929 | 30,300 | 3,985 | 7 | No | Unclean shutdown (EventLog 6008, Kernel-Power 41) | Kernel 45, drivers 943, devices 1,339, session manager 7,580, profile 302, OS loader 1,856 |
| Median | 47,229 | 19,735 | 30,300 | 7,009 | 7 | | | |

None of the five is a clean reference boot. Boots 1 and 2 are setup boots, boots 3 and 4 update boots, and boot 5 followed an unclean shutdown. `BootIsRebootAfterInstall` was false for all five. [MEASURED: test PC, build 26300, `Get-WinEvent` with event XML fields; System events 1074, 6008, 41 and Kernel-Boot 27; `WindowsUpdateClient` events]

The per-column medians come from different boots, so they do not add up: 19.7 + 30.3 is 50.0, not 47.2.

Post-boot time was larger than main-path time in 3 of 5 boots (2, 4 and 5). On this PC, what starts after the desktop appears often costs more than Windows' own start. [MEASURED: test PC, build 26300] [INFERENCE: matches S17's point that startup apps drive Post On/Off]

Sign-in launch timeline for the latest sign-in, from Shell-Core events (seconds after the HKLM Run entry finished):

| Time | Event |
|---|---|
| 0.0 | HKLM Run done (`SecurityHealthSystray.exe`) |
| 0.0 to 1.1 | HKCU Run: `OneDrive.exe /background` |
| 1.2 to 9.8 | Packaged task: Microsoft 365 Copilot hub (`copilotapp_proxy.exe`), 8.6 s |
| 9.8 to 10.2 | Packaged task: Cross Device (`CrossDeviceService.exe`), 0.4 s |
| 10.2 to 22.7 | Packaged task: Claude (`Claude.exe`), 12.5 s |
| 22.7 | Per-user `RunOnce` enumeration by Explorer starts |

[MEASURED: test PC, build 26300, `Get-WinEvent` on `Microsoft-Windows-Shell-Core/Operational`]

Packaged startup tasks for the signed-in user:

| Package (task id) | `State` | `UserEnabledStartupOnce` | `ShowNotification` | Launched at a sign-in the log still holds |
|---|---|---|---|---|
| Claude (`ClaudeStartup`) | 2 | 1 | - | Yes, 3 times |
| Microsoft 365 Copilot (`WebViewHostStartupId`) | 2 | 0 | - | Yes, 3 times |
| Cross Device (`CrossDevice.Start`) | 2 | 0 | - | Yes, 2 times |
| Teams (`TeamsTfwStartupTask`) | 2 | 0 | 1 | No |
| Power Automate (`AutoStartTask`) | 2 | 0 | 1 | No |
| Phone Link (`YourPhone.Start`) | 0 | 0 | - | Once, at the second sign-in; `LastDisabledTime` 1 s after that launch |
| Xbox (`Xbox.App.Tasks.FullTrustComponent`) | 0 | 0 | 1 | No |
| Terminal (`StartTerminalOnLoginTask`) | 0 | 0 | 1 | No |
| To Do (`ToDoStartupId`) | 0 | 0 | - | No |

[MEASURED: test PC, build 26300, `Get-ItemProperty` on `SystemAppData\<PFN>\<TaskId>`; Shell-Core 62408 and 62409. `LastDisabledTime` is stored as Unix seconds in a QWORD.]

Observations:
- Explorer launched each startup program only after the previous launch call returned. This holds for Run-key commands as well as packaged tasks: at an earlier sign-in OneDrive took 2.9 s and Edge's own Run entry 3.5 s, one after the other. The HKLM `RunOnce` ran earlier, in a separate process. [MEASURED: test PC, build 26300, Shell-Core 9705 to 9708] One slow launch therefore delays the ones after it [INFERENCE: from the order of start and finish events]. The 12.5 s for Claude is how long Explorer's launch call took to return, not the app's CPU or disk cost. Review note: the review said Edge took 3.8 s before OneDrive started; the log shows OneDrive first (2.9 s), then Edge (3.5 s).
- Two of the five state-2 tasks (Teams, Power Automate) did not appear in any launch event the log still held, across three sign-ins with packaged launches. Both carry `ShowNotification` = 1 and `UserEnabledStartupOnce` = 0. The three that launched carry no `ShowNotification` value. Microsoft says a startup task becomes active only after the user launches the app at least once or enables it in Settings [VERIFIED: S22]. [INFERENCE: `ShowNotification` = 1 marks a task Windows has not yet activated; a lead for open question 3, not verified]
- The manifest's `Enabled` attribute does not predict the state. Claude and Power Automate declare `Enabled="false"` and were at state 2. Phone Link declares `Enabled="true"` and was at state 0. Microsoft explains why: for UWP apps `Enabled` is ignored, and packaged desktop apps may call `RequestEnableAsync` with no consent dialog [VERIFIED: S22]. Phone Link launched once at the second sign-in; its `LastDisabledTime` is 1 s later and its state is 0 (Disabled), not 1 (DisabledByUser), so the app turned its own task off [INFERENCE: from the times and the state value]. A provider must read the stored values, not the manifest. [MEASURED: test PC, build 26300, `AppxManifest.xml` and `SystemAppData` reads]

Other reference values:

| Item | Value |
|---|---|
| Processes | 192 in total, 2,185 threads, 82,693 handles; 105 in session 0, 88 to 90 in the user session |
| Window-less Microsoft app processes in the user session | 22: Copilot 10, WebView2 6, Widgets 3, Phone Link 1, Cross Device 1, touch keyboard 1 |
| Memory | First reading: committed 7,015 MB of 8,710 MB; page file 4,614 MB allocated, 328 MB in use, 613 MB peak; memory compression about 907 MB. Three days later: limit about 9,370 MB, page file about 4,840 MB allocated, 906 MB peak |
| Services | 279: 67 automatic, 202 manual, 10 disabled; 103 running; 24 per-user instances |
| Scheduled tasks | 252: 210 enabled; 37 enabled Microsoft tasks with logon or boot triggers. One Windows task (`USO_UxBroker`) points to a program that is not on the PC; it is Windows-owned and must not be touched |
| Shutdown | Event 200: 142.7 s, not flagged as degraded |
| Space | `%TEMP%` 4,480 MB, of which 3,652 MB was the research tooling's live folder; `%WINDIR%\Temp` 47.5 MB; `%WINDIR%\SystemTemp` 18 MB; `SoftwareDistribution\Download` 33.8 MB; Prefetch 28.5 MB in 504 files; DriverStore 486.7 MB; `%LOCALAPPDATA%\Packages` 171.7 MB |

[MEASURED: test PC, build 26300, `Get-Process`, `Get-Counter`, `Win32_PageFileUsage`, `Get-CimInstance Win32_Service`, `Get-ScheduledTask`, `Get-WinEvent`, folder sizes]

### 5.4 Comparing before and after

1. Save the "before" report locally, numbers and item names only, under Fettle's data root: `%LOCALAPPDATA%\Fettle\freshness\`. Never upload it. Item names are personal data (note 01, 10.7). In an elevated run, create the folder the way Fettle creates elevated run folders: readable by the user, changed only by administrators (REFERENCE 11.1). When the elevated account is not the signed-in user (6.8), that data root is in the elevating account's profile, so each part of a two-part run keeps and compares its own rows (6.8.7). Refuse to write through a reparse point or into a folder with a foreign owner. Do not use `%PROGRAMDATA%`: there, standard users can create folders and become their owners, so a user could plant the folder or a junction before an elevated run, or edit the "before" report, and inherited read access would show item names to every local user [MEASURED: test PC, build 26300, `Get-Acl` on `%PROGRAMDATA%`: Users have Write on containers, CREATOR OWNER full control].
2. Copy the Shell-Core sign-in records into the report on every run. The log is circular and holds only a few days (5.1).
3. Before measuring "after", install pending updates and let servicing finish (5.1, pending updates). Otherwise the "after" boots are update boots.
4. After the run, restart with Restart, not Shut down, because Fast Startup skips the full boot [VERIFIED: S19].
5. Read the "after" report only after at least three normal boots (5.2). Until then, show "waiting for more boots".
6. Show deltas only for rows that changed beyond the before-side spread. For boot times, show the medians and both ranges, and say which boots were left out and why.
7. Never turn the result into a score.

## 6. The "As new" preset and guide

### 6.1 Goal

Bring a used PC as close as possible to how it behaved when Windows was fresh, while keeping the user's apps, files and settings. The target is the fresh baseline in note 01, not "less than new". Inbox apps belong to "new". Removing them is the job of the debloat categories, not this preset.

### 6.2 Steps

| Step | What happens | Items and features | Default | Confirmation | Undo |
|---|---|---|---|---|---|
| 0. Safety | Restore point when System Protection is on; journal opened; "before" freshness report saved. In a two-part run (6.8), part 1 opens its own journal and saves the rows it can read, and part 2 creates the restore point | Existing restore point and journal code; new report (section 7, R1) | On | None for the report. Say clearly when System Protection is off; do not turn it on | - |
| 1. Inventory | Show what was added since Windows was installed: apps, startup entries, services, tasks, file-system filters, drivers, shell and browser extensions, with owners and sizes | "Added since Windows" report (note 01, recommendation 10), labels "Ships with Windows" and "Belongs to <program>" | Read only | None | - |
| 2. Leftovers | Leftovers of programs that are no longer installed: folders, tasks, services, shell extensions, Uninstall entries; abandoned registry entries as a separate group | Note 07 tiers A to D; note 06 tiers 1 to 3 | **Nothing ticked.** Note 07 R4: all tiers off and never in presets; note 06: all tiers off | The user ticks each item; registry needs its own tick; restore point required where 06 and 07 require it | Note 07 quarantine and journal; registry exported before removal (note 06) |
| 3. Caches and temp | The safe preset plus deep space-only items | `sys.temp.*`, `sys.inetcache*`, `sys.cleanmgr.*` (safe ones), `sys.deliveryopt`, `browser.*.cache`, `wu.download`, `wu.cleanmgr.update`, `log.cbs`, `log.windowsupdate`, `sto.cleanmgr.upgradelogs`, `upgradediscarded`, `resetlogs` | On | Existing rules (close apps, forensic acknowledgment); files in use: the guide asks about Ask programs to close and Delete at restart for this run only (6.3) | Not restorable; caches regenerate |
| 4. Startup and background review | One list: Run keys, Startup folders, packaged startup tasks, tasks with logon or boot triggers that are not signed by Microsoft; with launch time from 9708/62409, degradation from event 101, and owner labels. Separate read-only lists: non-Microsoft automatic services, file-system filters, shell extensions, browser extensions | `startup.<hash>`, new `startup.pkg.<hash>` (R2, after its VM test), `task.<hash>`; `ads.edge.background`, `ads.widgets`, `ads.backgroundapps` shown as related items | **Nothing ticked** | The user ticks each item. Windows and security components named by event 101 (`MsMpEng`, `svchost`, `explorer`, `SearchHost`, `StartMenuExperienceHost`) are labelled and offer no action | Journal restores `StartupApproved`, task state and packaged task `State` |
| 5. Windows cleanup | Component store report, and cleanup only when it is worth the lost rollback window | `wu.analyze`; `wu.componentcleanup` | `wu.analyze` on. `wu.componentcleanup` **off**. It is offered only when the analysis recommends cleanup and the newest installed update is more than 30 days old; otherwise Fettle says Windows' own task will do it, and when the task last ran | Shown with its size and a plain note: a manual run removes previous component versions at once instead of after 30 days, so recent updates lose their rollback copies [VERIFIED: S36] | Not restorable (REFERENCE 4.2) |
| 6. Repair, only when a check says so | DISM and SFC when the component store or system files report damage; search index rebuild only when the index is broken; icon cache rebuild when the user reports wrong icons | `rep.dism`, `rep.sfc`, `rep.search`, `rep.iconcache` | Off unless the condition is met | Each shown with its reason. A large index gets a link to Searching Windows exclusions, not a rebuild (R13) | DISM and SFC repair only; rebuilds are not undone |
| 7. Optimize and restart | Drive optimization (TRIM on SSD, defrag on HDD); restart | `sto.optimize` | Ticked only when Windows' weekly optimization [VERIFIED: S39] has not run for more than 7 days; otherwise shown unticked | Shows the media type, when Windows last optimized the drive, and a warning that an HDD defrag can take a long time; restart prompt | - |
| 8. After | "After" report once three normal boots are recorded | R1 | Automatic on the next run, or `-Freshness -Compare` | None | - |

The order matters. Leftovers come before caches, so caches of removed programs go with them. Startup review comes before the restart, so the after-boot shows the effect. Repair comes after cleanup, so DISM works on a smaller component store. Optimize comes last, after the deletes. [INFERENCE]

### 6.3 Defaults and confirmations

- The preset uses the catalog rule "default" plus a fixed `add` list, like the deep preset. Unlike the deep preset, its `add` list does not contain `wu.componentcleanup`; step 5 offers it under conditions.
- It leaves out every item with `perf` = `slower-short`: `sys.thumbcache`, `sys.d3dscache`, `sys.gpu.*`, `log.prefetch`, `rep.iconcache`, `rep.fontcache`, `rep.search`. The deep preset adds `sys.d3dscache` and the GPU shader caches. "As new" must not inherit them. The repair step can still offer `rep.search` and `rep.iconcache` when a check calls for it.
- It leaves out `log.eventlogs`. Clearing event logs erases the boot and sign-in history that the freshness report compares.
- It leaves out privacy items (browser cookies, site data, history, passwords, sessions). A fresh PC has no history, but signing the user out of everything does not make the PC faster. Those belong to the privacy preset.
- It leaves out debloat removals and hardening. Debloat is a separate choice. Hardening is outside Fettle's purpose.
- **The preset carries no files-in-use option.** Note 05 says presets carry no options ([05 §11.3](05-files-in-use.md#113-the-setting-files-in-use)), and note 09 says risky options are never stored and never cross the elevated relaunch ([09 §4.4](09-ui-themes-about-logo.md#44-where-the-choice-is-stored), §4.5). The plan's ruling C4 adopts both. So there is no saved level to read. The guide, which runs in the window, asks once per run whether to turn on "Ask programs to close" and "Delete at restart" for this run; because the guide ends with a restart, Delete at restart is useful here. In a two-part run (6.8) each part asks for itself, and part 1 offers only Ask programs to close, because Delete at restart needs elevation and never queues user-writable paths. Move aside, Stop services, End programs and Close handles are never offered by the guide. Earlier drafts of this note spoke of a saved "level 2"; that wording is withdrawn.
- Leftover tiers (note 07 A to D) and registry tiers (note 06) are never in the preset. Step 2 shows them for the user to tick.
- Every high-risk item stays off: `wu.resetbase`, `sto.restorepoints.*`, `sto.cleanmgr.windowsold`, `sto.drivers.old`, `sto.ghostdevices`, `sto.reserved`, `sto.hibernate.off`, `rep.appx.reregister`, `wu.reset`, `log.eventlogs`, network resets.

### 6.4 What the preset leaves out, and why

| Left out | Why |
|---|---|
| `sto.cleanmgr.windowsold` | Removes Go back for 10 days after a feature update [VERIFIED: S3] |
| `wu.resetbase` | Microsoft calls `/ResetBase` "not required nor recommended" for push-button reset [VERIFIED: S16]; afterwards existing updates cannot be uninstalled [VERIFIED: S36] |
| `wu.componentcleanup` as a default | A manual run drops the 30-day rollback window [VERIFIED: S36]; offered only under step 5's conditions |
| `log.eventlogs` | Erases the event 100 and Shell-Core history the freshness report reads (5.2) |
| `sto.restorepoints.*` | Removes the user's own way back |
| `sto.drivers.old`, `sto.ghostdevices` | High risk, no measured speed effect (section 2, row 14) |
| `slower-short` items | They make the PC feel older for a while |
| `rep.search` for size | A rebuild does not reduce the item count, can index for up to 24 hours [VERIFIED: S24], and resets indexed locations (catalog) |
| Leftover tiers A to D | Note 07 R4: off, never in presets |
| Abandoned registry entries ticked by default | Note 06: opt-in, no speed effect |
| Move aside, Stop services, End programs, Close handles | Presets carry no files-in-use option (note 05, plan C4); the guide asks only about Ask programs to close and Delete at restart, per run (6.3) |
| Service changes, Defender, Windows components | REFERENCE section 6; services are only reported |

### 6.5 Risks and what the user can lose

| Step | Possible loss | Mitigation |
|---|---|---|
| Leftovers | A folder a reinstalled program still needs (licence, settings) | Nothing ticked; only programs proven absent (note 07); quarantine with retention; journal; settings folders shown separately |
| Registry entries (opt-in) | An entry another program reads | Note 06 tiers; `.reg` export; never on by default |
| Caches | Slower first launches; Store and Edge re-download components | Space-only items; no `slower-short` items |
| Startup review | Sync stops starting (OneDrive), chat notifications stop (Teams), phone link stops | Nothing ticked; label what each item does; journal undo |
| `SecurityHealth` entry | The Windows Security tray icon disappears | Label "Ships with Windows"; raise to moderate (note 01, recommendation 8) |
| Event 101 names | A user disables Defender or a Windows component because it is named as slow | No action offered for Windows and security components; label them |
| Component cleanup | Superseded update versions are removed at once; recent updates lose their rollback copies | Off by default; offered only when recommended and the newest update is over 30 days old |
| Repairs | Time; DISM needs Windows Update or a source; a search rebuild indexes for hours | Only when a check calls for it; never a rebuild for size |
| Optimize | A long defrag on an HDD | Media type and last run shown; ticked only when Windows' own run is overdue |
| Restart | Unsaved work | Explicit prompt |
| Two-part run (6.8) | Part 2 never runs (prompt cancelled or denied), so only the user's part is done; or part 2 is started directly and only the PC part is done | Each part names what the other covers; the result never says "done" while a part is missing |

### 6.6 When to say "use Reset this PC instead"

Fettle should say so, without alarm, and link to `ms-settings:recovery` [VERIFIED: S23] when:
- `rep.dism` cannot repair the component store. Suggest Fix problems using Windows Update first [VERIFIED: S3, S6]. If the PC's updates are managed, say that this option is not available there [VERIFIED: S6].
- The user wants Windows itself as new and accepts losing installed apps.
- After the guide, the freshness report still shows many unknown programs or the same slow boot. A reset then removes what Fettle cannot identify safely. [INFERENCE]

The message should state what Reset keeps and removes (section 4.2). It should suggest Windows Backup first, and copying browser profiles and other app data the user wants, because Backup does not cover AppData. It should explain the "Restore preinstalled apps" choice: with Yes, manufacturer apps the user removed come back [VERIFIED: S16]. It should mention that the activity-history setting is on after the reset [VERIFIED: S16]. Fettle must not start `systemreset.exe` or any reset itself.

### 6.7 How it differs from Reset this PC

| | Fettle "As new" | Reset this PC, Keep my files |
|---|---|---|
| Windows files | Repaired only when damaged | Rebuilt from the component store or downloaded |
| Installed apps | Kept | Removed, except preinstalled apps |
| Manufacturer apps the user removed | Stay removed | Come back, unless "Restore preinstalled apps" is No |
| App settings in AppData | Kept, except chosen caches and leftovers | Moved to `Windows.old` per S16; another Microsoft page says a reset creates no `Windows.old` (4.2) |
| Drivers | Kept | Restored as installed (Windows 11) |
| Windows settings | Kept, except chosen startup items | Kept for a listed set, others reset; activity history turned on |
| Undo | Journal and `-Restore` for most items; restore point | No undo; files in `Windows.old` for a time |
| Time | Minutes, plus restarts | An hour or more, plus reinstalling apps [ASSUMPTION: typical, not measured] |
| What it cannot fix | Unknown programs, deep corruption, malware persistence | Removes them with the apps |

### 6.8 Standard accounts, Administrator protection and other profiles: the two-part run

#### 6.8.1 The gap

Fettle's "Wrong profile" rule skips every per-user item when Fettle runs elevated as an account other than the one signed in at the console (REFERENCE section 3; `Get-FettlePreflight`, `Fettle.ps1` line 5855; `ElevatedOther` is set at line 2220). The rule is right. Such a process sees the elevated account's HKCU and `%LOCALAPPDATA%`, not the user's. But an "As new" run started that way does only the machine part. It leaves the user's `%TEMP%`, app and browser caches, HKCU entries, startup entries and AppData leftovers behind, and a banner line is the only sign. Three setups end there:

| Setup | Why elevation means another account | How common |
|---|---|---|
| The daily account is a standard user | UAC shows a credential prompt; an administrator types their name and password; the elevated program then runs as that administrator, not as the original user [VERIFIED: S43, S50]. Standard users get the credential prompt by default (`ConsentPromptBehaviorUser` = 3); 0 denies every elevation request [VERIFIED: S44] | Microsoft recommends a standard account as the primary account [VERIFIED: S43]. Families and businesses use it. |
| Windows 11 with Administrator protection | Elevation creates the admin token from a hidden, "profile-separated" system-managed account with its own SID and profile. HKCU in the elevated process is that account's hive, and app settings do not carry over between the two profiles [VERIFIED: S45, S46] | Available with KB5120998 (August 2026), off by default. On PCs that apply Microsoft's Windows security baselines, it is on by default from the October 2026 security update [VERIFIED: S45]. With it on, even a PC whose only account is an administrator elevates as another account [INFERENCE: from S45's definition]. |
| A helpdesk or family administrator elevates in someone else's session | Same as the first row | Common on shared and managed PCs [ASSUMPTION: not counted] |

Microsoft's guidance points the same way. An old compatibility-fix page tells developers not to apply per-user settings while elevated [VERIFIED: S51]. The Administrator protection guidance says HKCU should be accessed in the same user's context, and that apps should avoid sharing files between elevated and unelevated contexts [VERIFIED: S46].

Test PC: `TypeOfAdminApprovalMode` = 1 (legacy Admin Approval Mode), `ConsentPromptBehaviorEnhancedAdmin` = 1, `ConsentPromptBehaviorUser` = 3, `EnableLUA` = 1. The elevated session's user SID equals the owner of Explorer in the session, so `ElevatedOther` would be false. It has one user profile. [MEASURED: test PC, build 26300, `Get-ItemProperty` on `HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\System`; `Win32_Process.GetOwnerSid` for Explorer against the current token] So none of the three setups could be reproduced here. They need the VM cases in 6.8.10.

#### 6.8.2 How much of "As new" is per-user

Classes below use Fettle's own rule (`Test-FettleItemPerUser`): per-user path tokens, HKCU paths, Store app resets and the per-user handlers.

| Measure | Per-user: part 1 | Machine: part 2 | Evidence |
|---|---|---|---|
| Catalog items (447) | 111 per-user only. 9 more are per-user and need elevation (6.8.4) | 161 need elevation and are not per-user. 166 need neither | [MEASURED: test PC, build 26300, extracted catalog classified with the rules of `Test-FettleItemPerUser`] |
| The "As new" selection (6.3) | 11 items | 17 items, plus `net.dns`, which needs neither | Same |
| Space, today's items | About 0.88 GB: `%TEMP%` 0.83 GB without the research tooling's live folder (0.82 GB older than 24 hours), Edge caches 0.06 GB, packaged-app temp under 0.01 GB | About 1.8 GB: the Delivery Optimization cache 1.60 GB as `Get-DeliveryOptimizationPerfSnap` reports it (what `sys.deliveryopt` counts), update downloads and logs 0.15 GB, `%WINDIR%\Temp` 0.05 GB. The Disk Cleanup handler items were not measured | [MEASURED: test PC, build 26300, read-only size probe with `-Force`, reparse points skipped; `Get-DeliveryOptimizationPerfSnap`] |
| Space, planned items (notes 03, 04, R16) | About 0.38 GB: Edge `component_crx_cache` 0.18 GB, the Claude app's caches 0.15 GB, WebView2 caches 0.04 GB, Copilot 0.02 GB, pip under 0.01 GB | None planned | Same probe |
| Live tool folder, left out of the totals | 3.7 GB in `%TEMP%` (the research tooling). The planned activity test (02 §18.1) would skip it while it is in use | - | Same probe |
| Startup programs that launched at the latest sign-in and can be offered | 4 of 4: the HKCU `Run` entry (OneDrive) and 3 packaged startup tasks | 0. The one HKLM `Run` entry is Windows' `SecurityHealthSystray`, labelled with no action (6.2, step 4) | Section 5.3 |
| Non-Microsoft scheduled tasks | 3 of 5 run as the signed-in user (two OneDrive tasks, one SoftLanding task) | 2 (Edge Update, as SYSTEM) | [MEASURED: test PC, build 26300, `Get-ScheduledTask` principals] |
| Abandoned registry entries, tier 1 | 7 of 7 are in HKCU (MUICache 1, Compatibility Assistant store 6) | 0 | [06 §6.2](06-registry-orphans.md#62-results-per-category-careful-resolver) |

On this three-day-old PC, per-user items are about a third of the bytes (0.88 of 2.7 GB), about two fifths with the planned app items, and all of the startup entries that "feels new" depends on. Most of the machine bytes are the Delivery Optimization cache, which Windows trims on its own (maximum cache age 3 days by default, [01 §3.4](01-windows11-baseline.md#34-defaults-that-set-cache-sizes)). On an aged PC the per-user share should be larger, because what does not trim itself is app-made (01 summary). [INFERENCE] That has not been measured. The aged VM must measure it, and 1.5.2 can already do so without new code: on the aged VM, with a standard daily account, run `.\Fettle.ps1 -Preset deep -Analyze` twice, once as the user without elevation and once elevated with an administrator's credentials. Today's preflight already splits the work: the first run reports machine items as "needs elevation", the second reports per-user items as "elevated as a different account" [INFERENCE: from `Get-FettlePreflight`; not run]. Record bytes per item from both runs, and the per-user startup and task counts.

#### 6.8.3 When Fettle splits the run

A pure function decides, so it can have labelled corpus cases, a Python mirror and a Pester replay ([10 §2.3](10-dev-and-test.md#23-harnesses-and-corpora), R4). Inputs: elevated or not, administrator or not, the token's elevation type, `EnableLUA`, `ConsentPromptBehaviorUser`, `TypeOfAdminApprovalMode`, `ElevatedOther`, and whether the signed-in user is known. All values are readable without elevation.

| Fettle starts | Signal | Mode |
|---|---|---|
| Not elevated; not an administrator; no linked token (`TokenElevationTypeDefault`) | A standard user; elevation will be another account [VERIFIED: S48 for the token types] | Two-part run |
| Same, and `ConsentPromptBehaviorUser` = 0 | Elevation requests are denied [VERIFIED: S44] | Part 1 only. Say that an administrator must sign in with their own account and run Fettle there, which is a normal single run for that account |
| Same, and UAC is off (`EnableLUA` = 0) | There is no prompt to elevate with | Part 1 only, with the same message |
| Not elevated; a limited token (`TokenElevationTypeLimited`); `TypeOfAdminApprovalMode` = 2 | Administrator protection [VERIFIED: S47 for values 1 and 2; MEASURED: the value is stored under `Policies\System` on build 26300] | Two-part run |
| Not elevated; a limited token; `TypeOfAdminApprovalMode` = 1 or absent | Elevation is the same account | Single elevated run, as today |
| Elevated; `ElevatedOther` is true | Part 2 was started directly | Part 2 only. Name what part 1 covers and how to run it |
| Elevated; no Explorer in the session, so the signed-in user is unknown | Today `ElevatedOther` is then false (`Get-FettleInteractiveUserSid` returns `$null`), and per-user items would act on the elevated account | Fail closed: "cannot tell whose profile"; skip per-user items and say why [INFERENCE: from `Fettle.ps1` lines 2126 to 2135 and 2220] |

Part 2 always re-checks `ElevatedOther` itself. That catches an administrator who types another account's credentials when the prompt for administrators asks for credentials (`ConsentPromptBehaviorAdmin` 1 or 3 [VERIFIED: S44]). Which token type an unelevated administrator has under Administrator protection is not documented, so the policy value decides [ASSUMPTION: test on the VM]. When Administrator protection is on, the banner must say so in plain words ("Windows runs elevated programs in a separate administrator profile"), not "elevated as another account" with the hidden account's name.

#### 6.8.4 Which part does what

| Item class | Part | Notes |
|---|---|---|
| Per-user, no elevation (111 catalog items; planned app caches; HKCU registry tiers; per-user leftovers; HKCU `Run`; the user's Startup folder; packaged startup tasks, R2) | Part 1 | Runs as the user, so the owner tests, Restart Manager and "Ask programs to close" see the user's own programs (05 §8 never touches other users' programs) |
| Elevated, not per-user (161 catalog items; machine leftovers; HKLM registry groups; HKLM `Run`; the common Startup folder; tasks not tied to a user) | Part 2 | As today |
| Needs neither (166 catalog items; in "As new" only `net.dns`) | Part 1 | It needs no rights. Exception outside "As new": Store app removal runs in part 2, where `AppxScope` can remove the app for every account and the provisioned copy |
| The signed-in user's own scheduled tasks | Part 2 for now | The task file gives the user full control [MEASURED: test PC, build 26300, `Get-Acl` on a OneDrive per-user task file], so part 1 may be able to disable them. Move them to part 1 only after a VM test (open question 22) |
| Per-user and elevation (9 items: `exp.notifications`, `exp.activity`, `ads.bingsearch`, `ads.recall`, `ads.copilot.legacy`, `ads.clicktodo`, `ads.startrecommended`, `ads.office.diagdata`, `ads.office.connected`) | Neither | Seven write `HKCU\Software\Policies`, which only administrators can write (REFERENCE section 3, "Policy keys"). `exp.notifications` and `exp.activity` delete per-user database files under `%LOCALAPPDATA%` but are marked `admin` in the catalog (the reason was not checked here). Part 1 lacks the rights and part 2 has the wrong profile. None is in "As new". Show "needs this account to be an administrator without Administrator protection", not "needs elevation" (open question 20) |

Part 2 never writes the signed-in user's hive through `HKU\<SID>`. Note 09 §3.1 suggests borrowing Palisade's mapping of HKCU to `HKU\<target SID>` when elevated as another account. For Fettle's actions that is the wrong answer: the user's hive and profile are under the user's control, so an elevated process that acts there must treat them as untrusted input (links, moved cache paths, `HKCU\Environment`), and Microsoft's guidance is to use the same user's context [VERIFIED: S46]. Part 1 does that work as the user instead. [INFERENCE]

#### 6.8.5 Order of the two-part run

| Step (6.2) | Part 1: the signed-in account, not elevated | Part 2: elevated |
|---|---|---|
| 0. Safety | Journal opened. "Before" rows the user can read: Shell-Core timeline, the user's startup entries and packaged tasks, memory, free space (read before any change) | Restore point. Journal anchored in HKLM. "Before" rows that need elevation: event 100 and the degradation events (R4), loaded minifilters (R17) |
| 1. Inventory | The user's startup entries, tasks, browser extensions and per-user apps | Services, machine tasks, filters, drivers, shell extensions, machine-wide apps |
| 2. Leftovers | 07 tier A entries in per-user roots; 06 tiers 1 and 2 in HKCU | Machine leftovers; HKLM registry groups |
| 3. Caches and temp | Per-user items and app caches; the guide asks about "Ask programs to close" | Machine items; `sys.temp.allusers` shown unticked when other profiles exist (6.8.9); the guide asks about "Ask programs to close" and "Delete at restart" |
| 4. Startup review | HKCU `Run`, the user's Startup folder, packaged tasks | HKLM `Run`, the common Startup folder, tasks |
| 5 to 7 | - | Windows cleanup, repair if a check says so, optimize |
| End | Shows both parts' results, then Restart | Returns to part 1 |

Part 1 runs first. That needs one elevation prompt, puts optimization after every delete, and keeps the restart last. A standard user may restart the PC: client Windows grants the "Shut down the system" right to Users by default [VERIFIED: S49].

The restore point exists only from part 2 on. Part 1 therefore offers nothing whose rule requires one: 06 tier 3 groups in HKCU and 07 tiers B to D in per-user roots show "needs a restore point; not offered in a two-part run". 06 R4 and 07 R5 refuse them without a restore point, and a standard account cannot create one. [INFERENCE] A short third pass in part 1, after part 2 has made the restore point, could offer them (open question 19). Until that is designed and tested, they stay off.

#### 6.8.6 The hand-off

- **One direction.** Part 1 starts part 2. An elevated Fettle never starts a per-user copy of itself. Raymond Chen describes a way to start an unelevated program as the desktop user through Explorer [VERIFIED: S50], but Fettle does not use it (open question 23). Part 2 started on its own tells the user to start Fettle from their own account without "Run as administrator".
- **Fixed names only.** The relaunch command line carries `-Gui -Preset asnew -Part Machine -SplitId <GUID>` and, from note 09, `-Theme <name>`. Each value is checked against a fixed pattern or list before it is passed, and again by part 2. It reuses Palisade's injection cases for `-Theme` (09 §3.2).
- **Never carried.** Risky options (plan C4, 09 §4.5), item selections, `-Include`, `-Exclude`, `-AgeHours`, `-CatalogPath`, `-Winapp2` and `-LogRoot`. In a split, these come from a different and less trusted account; part 2 uses the embedded catalog, its own data root and its own defaults. [INFERENCE] The same-account relaunch keeps today's behaviour.
- **Part 2 reads nothing part 1 wrote.** Not its run folder, journal, freshness rows or `settings.json` [VERIFIED: S46, "avoid sharing files" between the two contexts].
- **Results come back through the protected run key.** Part 2 adds `SplitId`, `Part` and `Summary` values (item counts, bytes freed, restore point time, exit code; numbers only, no item names) to its key under `HKLM\SOFTWARE\Fettle\Runs`. Only administrators can write that key, and Users can read it (`Protect-FettleRegKey`). Part 1 finds the key by `SplitId` and checks its permissions with the same test `Get-FettleAnchoredJournal` uses.
- **Waiting.** Part 1 waits for the elevated process and reads its exit code [ASSUMPTION: the process handle that elevation returns allows waiting and reading the exit code; test on the VM, open question 18]. A cancelled or denied prompt means "the PC part did not run", said plainly.
- **Where Fettle itself lives.** In a standard user's session, `Fettle.ps1` is usually somewhere that user can change, such as Downloads. Elevating a file that a less trusted account can rewrite gives that account's programs the administrator's rights. Before it offers part 2, part 1 checks whether any account other than SYSTEM, Administrators and TrustedInstaller can change the script or a folder above it, with the chain test REFERENCE section 3 ("Elevation") already applies to binaries. If so, it says that an administrator should put Fettle in a folder only administrators can change, such as `%ProgramFiles%\Fettle`. Part 2 repeats the check at start and warns. A check cannot close the gap between check and start; the folder can. [INFERENCE]

#### 6.8.7 Journals and `-Restore` per part

| | Part 1 | Part 2 |
|---|---|---|
| Run folder | `%LOCALAPPDATA%\Fettle\runs\` of the signed-in user; `journal.json` (unprotected, as for any unelevated run) | `%LOCALAPPDATA%\Fettle\runs\` of the elevating account: an administrator's profile, or under Administrator protection the hidden account's profile; protected copy under `HKLM\SOFTWARE\Fettle\Runs` |
| New journal fields | `user` (SID), `part` = `user`, `splitId` | `elevatedAs` and `interactive` (SIDs), `part` = `machine`, `splitId` |
| Who can undo it | The same account, not elevated. An elevated undo already refuses a journal without a protected copy. New: refuse when the token's SID differs from `user`, so HKCU entries are never replayed into another account's hive | Any administrator, elevated (existing rule). Administrators have full control of profile folders [MEASURED: test PC, build 26300, `Get-Acl` on the profile folder] |
| What it may hold | HKCU values, per-user startup state, per-user quarantine entries | No HKCU entries. HKCU there is the elevating account's hive, so `-Restore` refuses a part 2 journal that holds one |
| Undo order | Independent: the two parts change different stores. The guide suggests part 2 first, then part 1 | |

The Restore list in the window groups the two runs of one split. Part 1's window offers "Undo the PC part", which starts an elevated `-Restore <run name>` with the name checked against Fettle's run-folder pattern. Part 2's window lists its own runs and says that the user's part must be undone from the user's account.

Freshness reports follow the same split. Each part saves its own rows under its own data root, as section 5.4 says for elevated runs, and `-Freshness -Compare` compares each part with its own earlier rows. Part 1's window shows part 2's headline numbers from the run key.

#### 6.8.8 How `-Analyze` and the guide show both parts

- The guide's header names both parts: "Part 1: your account (<name>), no administrator needed" and "Part 2: this PC, an administrator signs in". Each step row shows its part.
- `-Analyze` in part 1 measures part 1. Part 2's items appear as one group, "This PC (part 2)", with "measured when part 2 runs" instead of one "needs elevation" line per item. Part 2 does the same for part 1's items.
- Totals are shown per part. They are added only after both parts ran, from part 2's run key. A part that did not run is shown as "not run", never as zero.
- On the command line there is no automatic hand-off. `-Part User` and `-Part Machine` narrow a run to one part and never widen it. A part the token cannot do (`-Part Machine` without elevation; `-Part User` elevated as another account) stops with exit code 2 ("usage or precondition error", REFERENCE section 11) before anything runs. An unelevated `-Preset asnew -Analyze` ends with one line naming part 2's item count and the command for it.
- When only one part ran, the final text says which part is missing and how to run it. It never says the PC is done.

#### 6.8.9 Other profiles: what Fettle never does

"Other profiles" means accounts other than the signed-in user: other family members, other employees, a second user signed in through fast user switching, and the hidden accounts of Administrator protection.

| Action | The signed-in user | Other profiles | Why |
|---|---|---|---|
| Load a hive (`NTUSER.DAT`, `UsrClass.dat`) | Not needed: part 1 reads HKCU as the user | Never | Plan D7 |
| Read a hive that is already loaded under `HKU\<SID>` | Not from part 2 | Never | D7. The hive's content is under that user's control, links included ([06 §5.5](06-registry-orphans.md#55-scope-views-hives-and-users)), and Microsoft asks for the same user's context [VERIFIED: S46] |
| Per-user cache, browser and app items | Part 1 | Not offered and not measured | Running-owner checks and moved cache paths can be judged only in that user's context. The `cacheRoot` resolver reads the user's environment values and app config (plan 2.3), and those live in the hive D7 rules out and in files that user controls |
| `sys.temp.allusers` (low, off, existing) | Included | Included: `%LOCALAPPDATA%\Temp` of every profile, with the age test (and the planned activity test); files in use there are reported only ([05 §5.5](05-files-in-use.md#55-move-aside-into-a-held-pending-folder-move-aside)) | No hive is read. The age test protects users who are signed in. Shown unticked in part 2's step 3 when other profiles exist |
| `sys.recyclebin.all` (moderate, off, `dataloss`, existing) | Included | Included | Unchanged; in no preset and not in "As new" |
| Startup entries and packaged tasks | Part 1 | Not read; listed as "not measured" (R19) | They live in that user's hive, packaged tasks in `UsrClass.dat` (01 §7.1) |
| Their per-user scheduled tasks | - | Report only, labelled with the account | They sit in the machine task store but belong to that user. Today `task.<hash>` would offer them in an elevated run [INFERENCE: `Get-FettleScheduledTaskItems` offers every enabled task outside `\Microsoft\` and sets `perUser` to false] |
| HKCU orphans; leftovers in their AppData | Part 1 | Never | [06 §5.5](06-registry-orphans.md#55-scope-views-hives-and-users); [07 R4](07-uninstall-leftovers.md#r4-tiers-and-defaults) "Never" row |
| Files-in-use options; asking their programs to close; ending them | - | Never | [05 §8](05-files-in-use.md#8-processes-fettle-must-never-touch), [05 §9](05-files-in-use.md#9-files-fettle-must-never-force) |
| Leftovers of deleted accounts | - | Report only | [07 §5.4](07-uninstall-leftovers.md#54-appx-state-of-deleted-accounts) |
| The Default user hive | - | Unchanged: catalog items that write it still do; orphan items never | 06 §5.5 |

Part 2 shows one list: "Other accounts on this PC", with each account's name, when its profile was last used if Windows records it, and the line "To clean this account, sign in as it and run Fettle." [ASSUMPTION: `LocalProfileUnloadTimeHigh` and `LocalProfileUnloadTimeLow` under `ProfileList\<SID>` record the last use; undocumented; present for the one user profile on the test PC] The hidden profiles of Administrator protection, if `ProfileList` lists them, are labelled as such and never counted as people (open question 21).

#### 6.8.10 Tests

- **Corpus:** the decision table of 6.8.3 as labelled cases, replayed by Pester in both hosts and by the Python reference; journal cases for the new `user`, `part` and `splitId` checks; injection cases for `-SplitId`, `-Part` and the run name (`'x -Part User'`, `..\`, `;calc`), none of which may pass.
- **VM, standard user with a credential prompt:** part 1 then part 2. The inventory diff equals the two journals plus Fettle's allowed traces; the administrator's profile gains only Fettle's run folder; part 2 leaves the user's hive unchanged.
- **VM, `ConsentPromptBehaviorUser` = 0, and UAC off:** part 1 only, with the message.
- **VM, Administrator protection on** (a build with KB5120998 or later): a single administrator account. Part 2 reports `ElevatedOther`; part 1 does the per-user work; part 2's run folder lands in the hidden profile; an elevated `-Restore` of part 2 works; record what "Open run folder" does.
- **VM, fast user switching:** a second user signed in with a browser open. Part 2 never touches that user's processes or profile, except `sys.temp.allusers` with its age test when ticked.
- **VM, Explorer not running when elevated:** per-user items are skipped (fail closed).
- **VM, `Fettle.ps1` in a user-writable folder:** part 1 and part 2 both warn.
- **Restore:** part 1's journal restored by another account (refused), elevated (refused); a part 2 journal with an injected HKCU entry (refused).
- **Roaming profile:** part 1 treats HKCU as "cannot tell" (06 §5.5).

## 7. Recommendations for Fettle

| # | Change | Kind | Default | Risk | Guardrails | Evidence |
|---|---|---|---|---|---|---|
| R1 | Freshness report: `-Freshness` (read-only), with `-Freshness -Compare` against the last saved report. The `-Doctor` performance group gets a short form. | Engine | Report only | - | Changes nothing; numbers and sources only; no score; saved under `%LOCALAPPDATA%\Fettle\freshness\`, made admin-only-writable in elevated runs, no reparse points, no foreign owners (5.4); copies Shell-Core sign-in records each run; says when not elevated which rows are missing, when `DPS` is off, and when logs were cleared (System 104) | Sections 5.1, 5.4; [MEASURED: `Get-Acl` on `%PROGRAMDATA%`] |
| R2 | Packaged startup tasks in the startup provider. Read `State`, `UserEnabledStartupOnce`, `ShowNotification` and `LastDisabledTime` under `HKCU\Software\Classes\Local Settings\Software\Microsoft\Windows\CurrentVersion\AppModel\SystemAppData\<PFN>\<TaskId>`. List states 2 and 4; mark state 2 with `ShowNotification` = 1 and `UserEnabledStartupOnce` = 0 as "enabled, not yet active". Id `startup.pkg.<hash>` | Engine + catalog | Off per item | Low | Ship as report plus a link to `ms-settings:startupapps` first. Offer writing 2 to 1 (DisabledByUser) only after a VM test shows that Settings and Task Manager honour it and that it survives the next sign-in (open question 1). Never write 3 or 4 (policy). Per user; journal the old value; read the stored values, not the manifest | Path and extra values: [MEASURED: test PC, build 26300; undocumented]. State values: [VERIFIED: S21]. The `StartupTask` API lets only the app change its own task, and users use Settings or Task Manager; a task is active only after the user launches the app once or enables it [VERIFIED: S22]. Section 5.3 |
| R3 | Fix the `-Doctor` startup count: include packaged tasks, split into "active" and "enabled, not yet active". When elevated, also show `BootNumStartupApps` labelled "Windows' own count (undocumented)" | Engine | - | - | Never present Windows' count as a check on Fettle's | Section 5.2 |
| R4 | Boot check in `-Doctor`: classify the last boots from System and Setup log events (setup, update, unclean, normal); median `BootTime`, main path and post-boot of normal boots only; `BootAutoChkTime`, Windows' degradation flags and deltas; firmware time; names from events 101, 102, 103 and 109 | Engine | - | - | Info only; durations, not timestamps; needs elevation; says "no data" with the reason when `DPS` is off or the log was cleared; Windows and security components labelled, no action; `BootIsRebootAfterInstall` is not the filter | Sections 5.2, 5.3 |
| R5 | Sign-in timeline from Shell-Core events 9707/9708 and 62408/62409, per startup item | Engine | - | - | No elevation; captured on each run because the log is circular; labelled "time to launch", not "impact" | Section 5.3 |
| R6 | Memory check: report commit charge against installed RAM, commit against the current limit, available memory and hard faults (`\Memory\Pages Input/sec`) over a short idle sample. Info when commit exceeds 1.5 times RAM and available memory stays under 10% of RAM; warn when commit exceeds 90% of the limit | Engine | - | - | Advice is "fewer resident programs or more RAM"; never a RAM cleaner; a commit percentage alone is not a trigger, because the limit grows | [VERIFIED: S25]; [MEASURED: section 2, row 3]; [ASSUMPTION: thresholds; tune with data] |
| R7 | Service report: automatic services whose image is not signed by Microsoft, with owner and state | Engine | Report only | - | Classify by Authenticode signer, not `CompanyName`; no disable action (REFERENCE 6) | Company-name test misread the OpenSSH agent on the test PC [MEASURED: test PC, build 26300] |
| R8 | Scheduled-task provider: show triggers, flag logon and boot triggers, and classify each task by the signer of its action's program, or of the COM server for COM-handler actions, not by folder | Engine | - | - | Labels only. Third-party tasks can sit under `\Microsoft\`, and Microsoft tasks sit at the root; Windows-owned tasks are never offered, even when their program is missing | [MEASURED: section 5.1; 158 of 254 actions are COM handlers]; note 01, recommendation 8 |
| R9 | Shell extension report: non-Microsoft context-menu, drag-drop, property-sheet, copy-hook and overlay handlers, with signer and whether the DLL exists | Engine | Report only | - | A missing DLL is passed to the leftover finder (note 07); no disabling or blocking (REFERENCE 6) | [VERIFIED: S30]; open question 6 |
| R10 | Browser extension report: Chromium `extensions.settings` in `Preferences` and `Secure Preferences`, skipping `location` 5 (component) and 10 (external component); show 8 (command line) and 4 (unpacked) as developer installs; location 1 also covers default-installed extensions, so label it "installed from the store or by default"; Firefox `extensions.json` | Engine | Report only | - | Never edit browser files; link to the browser's own extension page and reset page (`edge://settings/reset`, Chrome's Reset settings) | [VERIFIED: S34, S35]; [COMMUNITY: C13] |
| R11 | `asnew` preset: rule "default" plus the space-only deep items; excludes `slower-short`, `log.eventlogs`, privacy, debloat, hardening and every high-risk item; `wu.componentcleanup` only through step 5; carries no files-in-use option (the guide asks per run) | Catalog | - | - | Sections 6.3, 6.4 | Section 6 |
| R12 | "As new" guide in the GUI, steps 0 to 8; CLI equivalent `-Preset asnew -Analyze` then `-Run`, with `-Part User` and `-Part Machine` for the two parts (R21) | Engine + GUI | - | - | Leftover and startup steps pre-tick nothing; each step skippable | Sections 6.2, 6.8 |
| R13 | Conditional repair: offer `rep.dism`/`rep.sfc` only when a scan reports damage. Offer `rep.search` only when the index is broken: `WSearch` set to start automatically but not running, no status reported, or Windows Search errors in the Application log. When the index is large (above 400,000 items or a large `Windows.db`), link to Searching Windows exclusions instead | Engine | Off unless indicated | Low/moderate | Show the reason; warn that a rebuild can index for up to 24 hours and resets indexed locations | [VERIFIED: S24]; [MEASURED: Search events and service state] |
| R14 | Reset advice: info text with `ms-settings:recovery` and what Reset keeps and loses, including returning manufacturer apps, AppData not in Windows Backup, and the activity-history setting | Engine | - | - | Never start a reset | Sections 4.2, 6.6 |
| R15 | Wording rules for reports: values with sources; no scores, no counts of "problems", no speed promises | Docs | - | - | Fettle's design choice; it avoids the claims Microsoft's unwanted-software criteria describe | [VERIFIED: S29] |
| R16 | Edge `component_crx_cache` and `Shared Dictionary` | Catalog | As note 03 decides | Low | Note 03 owns this | Note 03 |
| R17 | File-system filter report: loaded minifilters (`fltmc filters`, elevated) and registered ones (`Services\<name>\Instances`, no elevation), with the driver's signer and owner, compared with the fresh baseline; name third-party security suites | Engine | Report only | - | No unload, no detach, no service change; Defender is labelled "Security", never offered | [VERIFIED: S37, S40]; [MEASURED: section 5.1] |
| R18 | Pending updates and servicing: extend `Test-FettlePendingRestart` with the extra indicators in 5.1; add an offline Windows Update search for updates not installed; note servicing events since the last boot | Engine | - | - | Read-only: never download, install or start a scan that goes online; show "install updates, then restart" | [VERIFIED: S41]; [MEASURED: 3.6 s offline search] |
| R19 | Other profiles: say that startup entries, packaged tasks and per-user tasks were read for the signed-in user only; list the other accounts with "not measured" and "sign in as this account to clean it"; label other accounts' per-user scheduled tasks with the account and never offer them | Engine | - | - | Never load another user's hive and never read one that is already loaded (D7); never measure or offer their caches; only `sys.temp.allusers` and `sys.recyclebin.all` keep acting on every profile, both off and in no preset | Section 6.8.9; REFERENCE section 3 (wrong profile rule); note 06, 5.5 |
| R20 | Two-part "As new" run for standard accounts and Administrator protection: part 1 as the signed-in user, then part 2 elevated after one prompt; part 1 shows both results and offers the restart. The decision table of 6.8.3 is a pure function with corpus cases | Engine + GUI | Automatic when the table says so | Low | The hand-off carries fixed names only; risky options, selections, paths and the age are never carried; part 2 reads nothing part 1 wrote; results come back as numbers through the protected run key; part 1 offers nothing that needs a restore point | Section 6.8; [VERIFIED: S43 to S48] |
| R21 | `-Part User`, `-Part Machine` and `-SplitId <GUID>` (names proposed here): narrow a run to one part, never widen it; a part the token cannot do stops with exit code 2 | Engine | Absent: today's behaviour | - | Values checked against fixed lists and patterns in both processes | Section 6.8.8 |
| R22 | Journal fields `user`, `part`, `splitId` (part 2 also `elevatedAs`, `interactive`); `-Restore` refuses a part 1 journal under another SID and a part 2 journal that holds an HKCU entry; the Restore list groups the two runs of a split | Engine | - | - | "Undo the PC part" starts an elevated `-Restore` with a checked run name | Section 6.8.7 |
| R23 | Elevation wording and fail-closed identity: when elevated and the signed-in user is unknown, skip per-user items as "cannot tell whose profile"; when `TypeOfAdminApprovalMode` = 2, say "Administrator protection" instead of naming the hidden account; show the 9 per-user items that need elevation as "needs this account to be an administrator" | Engine | - | - | Never fall back to the elevated account's profile | Sections 6.8.3, 6.8.4 |
| R24 | Script location check: before offering part 2, and again at its start, report when an account other than SYSTEM, Administrators and TrustedInstaller can change `Fettle.ps1` or a folder above it, and advise an administrators-only folder such as `%ProgramFiles%\Fettle` | Engine | - | - | Reuse the chain test REFERENCE section 3 ("Elevation") applies to binaries; inform, never edit permissions | Section 6.8.6 |
| R25 | Aged reference VM and yield gate: build the VM of section 8 from stock media, freeze snapshots A0, U5, Age 1 and Age 2, run every read-only report and each group run (G0 to G4) in a linked clone, and record per source the allocated bytes, false positives against hand-checked lists, run time, regrowth and freshness deltas in `fettle.yield/1` records. The Age 2 snapshot is the "used VM" of the plan's 2.0 gate | Test | - | - | Never on the dev machine, and clones are thrown away (10 §5.4); credentials are never scripted or committed; only aggregates and env-form paths are committed; the decision rules of 8.11 apply | Section 8; 10 §5.4 and §6.5 |
| R26 | Byte counts by allocation: `-Analyze` and run totals add up allocated size, with each file id once, instead of `FileInfo.Length`; logical size is shown as a second figure only | Engine | - | - | Changes how sizes are counted, not what is deleted | 8.9: `log.cbs` is 101.6 MB logical and 36.7 MB allocated; `Fettle.ps1` line 2889 adds `Length` |

Not recommended: memory trimming, Prefetch clearing for speed, turning indexing off, bulk service changes, turning Defender off, automatic background cleaning, and any security setting. The first six are in REFERENCE sections 5 and 6. Security settings are outside Fettle's purpose.

## 8. Measured yield on an aged PC

Status: a protocol and an age-0 baseline only. Every figure in sections 1 to 7 comes from one test PC that was three days old (1.2). No aged PC has been measured yet. This section defines an aged reference VM, what to run on it and what to record. Its results decide the order of work in the plan (00-PLAN §7) through the rules in 8.11. Fettle's scope is unchanged: the VM measures cleaning, reports and the "As new" guide, and nothing in it tests or changes security settings.

### 8.1 What is missing

| Gap | Where |
|---|---|
| Note 07 found no leftover candidates of tiers B to D on the test PC. Its install-and-uninstall scenarios are planned, not run. | 07 summary, R9 |
| Note 06 measured abandoned registry entries on a clean PC only: 88 careful candidates, 74 of them Windows-owned. | 06 §6 |
| No boot on the test PC was a normal boot, and most of `%TEMP%` was the research tooling. | 1.2, 5.3 |
| The ranking in section 2 is an inference. | Section 2 |
| The plan's 2.0 gate needs a "guide walk-through on a used VM", and no note defines that VM. | 00-PLAN §7 |

### 8.2 The aged reference VM

| Property | Value | Why |
|---|---|---|
| Host | A hypervisor with UEFI, Secure Boot and a virtual TPM 2.0: Hyper-V on a physical PC (10 §5.4, L6), or the QEMU host with UEFI firmware and a software TPM [ASSUMPTION: the host's setup is unknown, 10 §5.4] | Windows 11 needs them [VERIFIED: S28]. It cannot run inside the test PC, which has no VMX and no SLAT (10 §5.4). |
| Size | 4 virtual CPUs, 8 GB RAM, 128 GB dynamically expanding system disk [ASSUMPTION: a proposal] | A mid-range used PC. The disk leaves room for a feature update and `Windows.old`, so low space does not decide every result. It also gives open question 7 one 8 GB data point. |
| Windows | Enterprise, from stock Microsoft media only; the route is chosen in 8.3 | Never this test PC's custom image (01 §10.3). |
| Setup | `autounattend.xml` with one local administrator; no `Setup\Scripts`; defaults everywhere else (01 §10.3) | The yield of a default PC: no tuning, no debloat, no policies, no Fettle run before a measurement. |
| Windows settings | Windows Update automatic; Storage Sense and Fast Startup as Windows sets them | Windows' own cleanup is part of what an aged PC is. |
| Clock and power | Real time, never moved forward. The VM reports AC power and has an idle window of at least 2 hours a day | Automatic Maintenance runs only when the PC is idle and on AC power, and it is deferred while the user is active [VERIFIED: S56]. Time-gated cleanups need real days (8.4). |
| Network | NAT with internet; the same virtual adapter at every measured boot | Boot and sign-in times depend on it. |
| GPU | None (basic display adapter) | `sys.gpu.*` and vendor shader caches stay untested on this VM [INFERENCE]. |
| Snapshots | A0 (clean), U5 (5 days after the feature update), Age 1 and Age 2. Each is taken powered off after a full shutdown, then frozen | A frozen snapshot is the same input for every Fettle version. |
| Clones | Every report and every run happens in a linked clone: a qcow2 overlay (`qemu-img create -f qcow2 -b <snapshot> -B qcow2 <clone>`) or a Hyper-V differencing disk. The clone is thrown away afterwards. An overlay records only the differences, and its backing file is not modified [VERIFIED: S59] | Destructive runs get their own VM, and the dev machine is never reverted (10 §5.4). |
| Manifest | Committed: media file name and SHA-256, build at each snapshot, the date of each step, and the app table (8.5) with WinGet id, version and installer SHA-256 | Makes the VM reproducible. It holds no machine name, account names, product keys or serial numbers. |

### 8.3 Windows media and the feature update

| Route | Start | Updates | Feature update | `Windows.old` | Limits |
|---|---|---|---|---|---|
| A (preferred) | Windows 11 Enterprise 23H2 (build 22631) from licensed media [ASSUMPTION: volume licensing or a Visual Studio subscription still offers it] | Monthly cumulative updates from the Microsoft Update Catalog, one per month with a restart after each, up to the last 23H2 update. 23H2 Enterprise servicing ended in November 2026 [VERIFIED: S53] | 26H2 `setup.exe`, keeping files and apps. Moving from 23H2 to the 26100 family replaces the OS [INFERENCE: 01 §2] | Yes, until Windows deletes most of it about 10 days later [VERIFIED: S54] | Needs licensed media |
| B | 24H2 (build 26100) media; 24H2 Enterprise is serviced until October 2027 [VERIFIED: S53] | Catalog updates with the checkpoint method (below) | The 26H2 enablement package (01 §2) | None (01 §2.4) | Matches PCs already on 24H2, but `sto.cleanmgr.windowsold` can only yield nothing |
| C (fallback) | 26H2 from the 90-day evaluation ISO (10 §5.4) | Windows Update only; the ISO is current | No older version is offered. Stand-in: an in-place repair upgrade from the same ISO [ASSUMPTION: it creates `Windows.old`; Microsoft Learn does not say] | Unknown until tested | Both ages must fall inside 90 days; after expiry the PC shuts down every hour (10 §5.4) |

The owner chooses the route (open question 25). Only route A has a real feature update and a real `Windows.old`.

Checkpoint method, for 24H2 and later: put the target update and the earlier checkpoint `.msu` files from its Catalog download in one folder, then run `DISM /Online /Add-Package /PackagePath:<target>.msu`. DISM finds the checkpoints and installs them in order. WUSA is not used for this [VERIFIED: S52]. On 23H2 each monthly update stands alone [INFERENCE: checkpoint updates began with 24H2, S52].

At U5, record `DISM /Online /Get-OSUninstallWindow` in the clone. Do not change the window. The default is 10 days, and values under 2 or over 60 fall back to 10 [VERIFIED: S55].

### 8.4 Timeline

| Day (about) | Step | Snapshot |
|---|---|---|
| 0 | Install, OOBE, updates for the starting version, 24 hours idle | A0 |
| 1 to 3 | Backlog of monthly updates (routes A and B); every app in 8.5 installed; second account created and signed in once | - |
| 3 to 30 | Daily use script (8.6); second account twice a week; Windows and Store updates as they arrive; uninstall wave 1 on about day 20 | - |
| 30 | Feature update (8.3) | - |
| 35 | `Windows.old` still present | U5 |
| 45 | More than 10 days after the feature update and more than 30 days after the backlog updates | Age 1 |
| 45 to 85 | Use continues; uninstall wave 2 on about day 60; a third account created, used once and deleted on about day 70 | - |
| 85 | Still inside the 90-day evaluation limit | Age 2 |

Real days matter because Windows' own cleanup is time-gated. `StartComponentCleanup` removes superseded components 30 days after an update [VERIFIED: S36]. Most of `Windows.old` goes after about 10 days [VERIFIED: S54]. Delivery Optimization entries expire within days (8.9). `SilentCleanup` and `CleanupTemporaryState` run on idle schedules (8.8). A clock moved forward would show bytes that Windows would have removed by itself [INFERENCE].

### 8.5 App set

Apps are installed on days 1 to 3 with WinGet, pinned by id and version. The installer types below come from the WinGet manifests [VERIFIED: S57; manifests read in S61 on 14 December 2026]. Office is installed with the Office Deployment Tool, with `Channel` and `Version` set [VERIFIED: S58]. Each app is removed with its own uninstaller (Settings > Apps, or `winget uninstall`, which runs it), with the default answers a user would give.

| Kind | App (WinGet id) | Installer, scope | Fettle items that should see it | Removed in |
|---|---|---|---|---|
| MSI | Zoom (`Zoom.Zoom`) | `msi`, machine | `app.zoom.cache` (03, proposed: GAP); 07 tier B | Wave 1 |
| MSI (WiX) | Node.js LTS (`OpenJS.NodeJS.LTS`) | `wix`, machine | `app.dev.npm` | Kept |
| Inno | Git (`Git.Git`) | `inno`, machine | None expected; a control for false positives | Kept |
| Inno, per user | VS Code (`Microsoft.VisualStudioCode`) | `inno`, user | `app.vscode.cache` (03: GAP); 07 tiers A to C | Wave 2 |
| NSIS | VLC (`VideoLAN.VLC`) | `nullsoft`, machine | 07 tiers B and C | Wave 1 |
| NSIS | Firefox (`Mozilla.Firefox`) | `nullsoft`, machine | `browser.firefox.cache` | Kept |
| NSIS | Steam (`Valve.Steam`) and one small free game | `nullsoft`, machine; the game through Steam | `game.steam.cache`, `game.steam.logs`, `game.steam.shadercache`, `game.steam.downloading` (04: GAP) | Kept |
| Burn | Python 3.13 (`Python.Python.3.13`) | `burn`, user | `app.dev.pip`; Package Cache (07, report only) | Wave 2 |
| Squirrel | Discord (`Discord.Discord`) | `exe`, user | `app.discord.cache`, `app.update.squirrel` (03: GAP); 07 | Wave 1 |
| MSIX desktop app | Slack (`SlackTechnologies.Slack`), MSIX build | `msix`, user | `app.slack.cache` (03: GAP); data written outside the package (07) [ASSUMPTION: this build writes unvirtualized data] | Kept |
| MSIX | New Teams | MSIX | `app.teams.new` | Kept |
| Store | One Store-only app [ASSUMPTION: chosen when the VM is built] | MSIX from the Store | `sys.temp.appx`; 07 `Packages` report | Wave 1 |
| Office | Microsoft 365 Apps (ODT) | Click-to-Run, machine | `app.office.recent` (privacy); Office caches: GAP | Kept |
| Browser | Chrome (`Google.Chrome`) | `wix`, machine | `browser.chrome.cache`, `browser.chrome.crash`; 07 tier C for its user data | Wave 2 |
| Browser | Edge (ships with Windows) | - | `browser.edge.cache`, `browser.edge.crash`, `app.update.edge` (03: GAP) | Kept |
| OEM-style suite | Intel Driver & Support Assistant (`Intel.IntelDriverAndSupportAssistant`) | `burn`, machine; adds a service, a task and a tray program [ASSUMPTION: it installs without Intel hardware] | `sys.gpu.intel.dsa` (04: GAP); `startup.<hash>`, `task.<hash>`; service report (R7: GAP); 07 | Wave 2 |
| OEM-style suite | Logitech G HUB (`Logitech.GHUB`) | `exe`, machine [ASSUMPTION: it installs without a device] | `startup.<hash>`, `task.<hash>`; service report (R7: GAP); 07 | Wave 1 |
| Small app | Notepad++ (`Notepad++.Notepad++`) | `nullsoft`, machine | None; its `%APPDATA%` settings must never be offered | Kept |

The leftover tiers of note 07, the registry tiers of note 06 and the reports of section 7 are not in the 1.5.2 catalog, so every reference to them in this table is a GAP until they ship. Note 07 R9 also asks for an MSI with a patch. No package is chosen for that yet.

Ground truth for each app is the oracle of 10 §6.5: an inventory before install, after install and first use, and after uninstall; a diff after the noise list; and a hand check of every path. These hand-checked lists are the reference for false positives in 8.7. Only env-form paths and key paths are committed.

### 8.6 Use script and accounts

- **Owner account (administrator), daily, 30 to 60 minutes.** Open a fixed list of public web pages in Edge, Firefox and Chrome. Play a fixed public video for 5 minutes. Open, edit and save five documents from a fixed corpus in Word, Excel and PowerPoint through COM. Open a fixed folder of public-domain photos in Explorer in thumbnail view. Start the game for 10 minutes. Run `npm ci` and `pip install -r` against fixed lock files in a work folder. Update a clone of a fixed public Git repository. Start and close the chat apps.
- **Sign-ins.** The owner signs in to the chat apps, Steam and Office once, by hand, with test accounts made for this VM. The script never types or stores a credential, and no credential goes into the repository. Editing in Microsoft 365 Apps needs a licence (open question 25).
- **Second account (standard user).** It signs in twice a week and runs the browser and Office parts. It tests per-user items across profiles and R19.
- **Third account.** Created on about day 70, used once and deleted in Settings. This is note 07's deleted-account case, which stays report-only.
- The script, the page list, the document and photo corpus and the lock files are committed. Pages and files must be public and licensed for reuse [ASSUMPTION: chosen when the VM is built].

### 8.7 What to run and what to record

At A0, U5, Age 1 and Age 2, each in a fresh clone:

1. **Reports, read-only.** Fettle 1.5.2 `-List`, `-Doctor`, and `-Analyze` for each preset and each category, once 10 §7 has proven those modes. In the second account, also the two `-Analyze` runs of 6.8 (user part without elevation, machine part elevated), for the per-user share (open question 24). Later versions add `-Freshness`, the leftovers report (07 phase 1), the registry report (06 phase 1), "Added since Windows" and the packaged startup task report. Every new version runs again on the same frozen snapshots, so versions are compared on the same input.
2. **Independent count.** The oracle measures each catalog item's paths itself: allocated size from the file system, each hard-linked file once, reparse points skipped (the method of 8.9). Second opinions: `Get-DeliveryOptimizationPerfSnap`, `DISM /Online /Cleanup-Image /AnalyzeComponentStore` (in the clone only) and Settings > System > Storage > Temporary files.
3. **Group runs**, each in its own clone of the same snapshot:

| Group | What runs |
|---|---|
| G0 control | Nothing; only the boot series |
| G1 space | The safe preset; later the "As new" space step (6.2, step 3) |
| G2 leftovers and registry | Every leftover and registry offer ticked: the worst case for false positives |
| G3 startup | Every non-Windows startup entry in the review turned off |
| G4 guide | The whole "As new" guide, steps 0 to 8 |

4. **App health check** after each run. Every kept app starts, is still signed in, and keeps its settings and recent files. A failure counts as a false positive of the item that touched that app's data.
5. **Regrowth.** In G1, measure the same items 1 and 7 days after the run while the use script continues. A cache that is back to its old size in a day freed nothing that lasts [INFERENCE].

Metrics per source (a catalog item id, or a report's candidate class):

| Metric | Definition |
|---|---|
| Allocated bytes | Sum of allocation sizes, each file id once; logical bytes alongside |
| Items | Files, folders, registry keys and values, or candidates offered |
| True and false positives | Offers checked against the hand-checked lists (8.5). A false positive is an offer that belongs to a kept app, to Windows or to user data |
| Unknown | An offer that is on no hand list. Each is investigated and then added to a list |
| Recall | Hand-listed leftovers or orphans that were offered, divided by all hand-listed ones (leftovers and registry only) |
| Freed space | Volume free space after the run minus before. Shown next to the summed allocated bytes: files in use, compression and the Delivery Optimization cache make them differ |
| Run time | Wall time of the report and of the run, cold (first after boot) and warm |
| Regrowth | Allocated bytes 1 and 7 days after the run, as a share of the bytes removed |
| Freshness delta | Medians of 3 normal boots before and after (5.2): `BootTime`, main path, post-boot, sign-in launch span, commit, available memory, free space; minus the G0 control's delta |

Boot protocol, from 5.2 and 5.4: pause Windows Update in the clone for the series. Keep the network the same. Run no other guest on the host, and keep the VM's CPUs and memory fixed. Use Restart, not Shut down. Sign in with autologon (on this test VM only; its password stays in the VM's own unattend file and never enters the repository), then leave the PC idle for 5 minutes. Classify each boot. Continue until each side has 3 normal boots. A delta counts only when it lies outside the G0 control's range.

Output is one record per source per run, in a `fettle.yield/1` JSON file:

```json
{ "schema": "fettle.yield/1", "vm": "aged-ref-1", "route": "A", "snapshot": "Age1", "ageDays": 45,
  "build": "<build>", "fettle": "<version>", "group": "G1", "source": "sys.temp.user",
  "allocBytes": 0, "logicalBytes": 0, "items": 0, "tp": 0, "fp": 0, "unknown": 0, "fn": 0,
  "freedBytes": 0, "ms": 0, "cold": true }
```

Only aggregates and env-form paths are committed (10 §6.5).

### 8.8 Windows' own maintenance on the test PC

How much an aged PC holds depends on whether Windows' own cleanup ran. On the test PC:

| Task | What it does | Period / deadline | Last run | Last result |
|---|---|---|---|---|
| `DiskCleanup\SilentCleanup` | Runs `cleanmgr.exe /autocleanstoragesense /d %systemdrive%`; its description says it cleans when free disk space runs low | 1 day / 1 month; only when idle | 14 December | `0x800710E0` |
| `DiskFootprint\StorageSense` | COM handler | 1 day / 7 days; only when idle | 13 December | `0x80040154` (class not registered) |
| `Servicing\StartComponentCleanup` | Superseded components, with the 30-day rule (S36) | 7 days / 14 days | 11 December | 0 |
| `ApplicationData\CleanupTemporaryState` | Its description: cleans up each package's unused temporary files | 7 days / 1 month | 11 December | 0 |
| `Defrag\ScheduledDefrag` | Optimizes drives | 7 days / 1 month | 11 December | 0 |
| `Windows Defender\Windows Defender Cleanup` | Periodic cleanup | 1 day / 7 days | 14 December | 0 |
| `AppxDeploymentClient\Pre-staged app cleanup` | - | Disabled | - | - |
| `Setup\SetupCleanupTask`, `Setup\SnapshotCleanupTask` | - | Not present on this build | - | - |

[MEASURED: test PC, build 26300, `Get-ScheduledTask`, `Get-ScheduledTaskInfo` and task settings; every task listed has `DisallowStartIfOnBatteries` set]

`0x800710E0` carries Win32 error 4320 (`ERROR_REQUEST_REFUSED`). What it means for this task is not documented [INFERENCE: possibly the idle condition ended]. The aged VM records these results at every snapshot, so a large yield can be told apart from a Windows task that did not run [INFERENCE].

### 8.9 Age-0 baseline on the test PC

This is the only measured part of section 8: the 3-day-old test PC (1.1), per catalog item, read-only. The probe expands each `files` action and the Chromium cache and crash parts, skips reparse points, and reads each file's allocation size once. The research tooling folder is excluded. `sys.temp.allusers` is left out, because its path reached the tooling folder by another spelling that the probe did not exclude. [MEASURED: test PC, build 26300, read-only Python walker over the 1.5.2 catalog; `FILE_STANDARD_INFO` allocation sizes; hard links counted once; `Get-DeliveryOptimizationPerfSnap` and `Get-DeliveryOptimizationStatus`; `VolumeCaches` folder values; 9.15 GB free when measured]

Default-on cleaning items:

| Item | Allocated MB | Files | Older than 24 h, MB | What it is | Notes |
|---|---|---|---|---|---|
| `sys.deliveryopt` | 1,596 (logical) | 9 | - | Download cache; Windows downloads again when needed | `CacheSizeBytes`. All 9 entries expire within 3 days |
| `sys.temp.user` | 834.6 | 689 | 817.6 | Temp files | 427.7 MB WinGet cache and one 350.8 MB installer package, both from setup; about 52 MB of small files |
| `browser.edge.cache` | 55.4 | 569 | 55.4 | Cache | Cache parts of all profiles |
| `sys.temp.windows` | 47.6 | 28 | 47.3 | Temp files | |
| `sys.cleanmgr.defender` | Up to 31.8 | 11 | - | Defender support files | Sum of the handler's folders; the handler's own file filter was not applied |
| `sys.temp.appx` | 4.7 | 34 | 3.0 | Packaged app temp files | 242 package folders matched |
| `sys.inetcache`, `sys.inetcache.legacy` | 0.0 | 6 | - | Cache | |
| `sys.cleanmgr.activesetup`, `sys.cleanmgr.feedbackhub`, `sys.cleanmgr.retaildemo`, `browser.firefox.cache`, the other Chromium browsers | 0 | 0 | - | - | Folders empty, or browser not installed |

Together they hold about 2,570 MB. About 95% of it is the Delivery Optimization cache and `%TEMP%`, and both hold setup-time downloads, not waste from use.

Items that are off by default and hold 1 MB or more:

| Item | `perf` | Allocated MB | Logical MB | Files | Older than 24 h, MB |
|---|---|---|---|---|---|
| `rep.fontcache` | `slower-short` | 40.7 | 40.6 | 9 | 40.7 |
| `log.setup` | space | 39.6 | 39.6 | 15 | 37.0 |
| `log.cbs` | space | 36.7 | 101.6 | 7 | 3.7 |
| `wu.download` | space | 33.5 | 33.3 | 6 | 0.7 |
| `browser.ie.history` | none | 24.5 | 24.5 | 13 | 1.5 |
| `log.windowsupdate` | space | 19.7 | 19.7 | 50 | 17.3 |
| `log.prefetch` | `slower-short` | 9.5 | 8.5 | 501 | 6.3 |
| `rep.search` | `slower-short` | 5.6 | 5.6 | 3 | 0.0 |
| `rep.iconcache` | `slower-short` | 5.0 | 5.0 | 16 | 5.0 |
| `sys.thumbcache` | `slower-short` | 4.0 | 4.0 | 15 | 4.0 |
| `app.dev.pip` | space | 2.6 | 2.6 | 15 | 2.6 |
| `exp.notifications` | none | 2.1 | 1.6 | 3 | 0.0 |
| `exp.activity` | none | 1.6 | 1.5 | 7 | 1.1 |

Notes:
- `log.cbs` is compressed on disk. Deleting it frees about 36.7 MB, not 101.6 MB. Fettle 1.5.2 adds up `FileInfo.Length`, the logical size, for both `-Analyze` and run totals, so it would report the larger figure [INFERENCE: from `Fettle.ps1` line 2889; it also counts each hard link again]. R26 addresses this.
- `log.prefetch` matches `*.pf` only: 8.5 MB of the folder's 28.7 MB in 523 files.
- 15 items are present but hold under 1 MB: `sys.d3dscache` (0.5 MB), `sys.cryptnet`, `log.wer`, `exp.jumplists`, `log.windows.misc`, `log.psreadline`, `exp.recentdocs`, `exp.quickaccess`, `exp.startlayout`, `exp.taskbarpins`, `browser.ie.cookies`, `browser.edge.crash`, `app.dev.npm` and the two `sys.inetcache` items.
- 25 of the 58 file-based items found no files: `sys.gpu.nvidia`, `sys.gpu.amd`, `sys.gpu.intel` (no GPU), `log.dumps.system`, `log.dumps.user`, `log.rdp`, `exp.rdpcache`, `rep.spooler`, `log.iis`, `browser.ie.caches`, the cache and crash items of Chrome, Brave, Vivaldi, Opera and Opera GX (10 items), `app.teams.new`, `app.teams.classic`, `app.office.recent`, `app.dev.nuget` and `app.dev.gobuild`. The Recycle Bin held one 129-byte file.
- The walk took 3.7 s for all 58 items. No item took more than 0.4 s, except the one that reached the tooling folder.
- Not measured: the other handler and `cleanmgr` items, and the registry, Appx and command items.

What age 0 shows [INFERENCE]: the largest default-on yields are setup downloads, and one of them expires by itself within days. Most of the items that found nothing lack an app, a GPU, a crash or a server role on this PC. Neither result says what a used PC holds. Age 1 and Age 2 are for that.

### 8.10 Bounds known in advance

| Source | Bound | Evidence | Consequence |
|---|---|---|---|
| Chromium HTTP disk cache | Default maximum 320 MiB per profile on Windows. With less free space it is smaller: 1% of free space from 20,000 MiB free up to that cap, 200 MiB between 2,000 and 20,000 MiB free, 10% between 800 and 2,000 MiB, 80 MiB below that. Code caches use the same sizing function with their own limits | [VERIFIED: S60]; [ASSUMPTION: Edge keeps Chromium's defaults] | `browser.*.cache` stays bounded per profile. With the test PC's 9.15 GB free, the HTTP cache cap is 200 MiB |
| Delivery Optimization cache | Entries expire within days; all 9 here within 3 days | [MEASURED: 8.9]; 01 §9 | Large right after updates, small a week later |
| `Windows.old` | Most content is deleted about 10 days after an upgrade; a later install, upgrade, refresh or reset also deletes it [VERIFIED: S54]. The go-back window is 2 to 60 days, 10 by default [VERIFIED: S55] | As stated | `sto.cleanmgr.windowsold` yields only in that window; measured at U5 |
| Superseded components | Windows removes them 30 days after an update | [VERIFIED: S36] | `wu.componentcleanup` yields only inside those 30 days |
| Event logs | Capped per channel | 5.2 | Log items stay small |
| No bound | `%TEMP%` (Windows does not clean it by default), Windows Installer cache and Package Cache (never cleaned), leftovers, app caches without a limit (Steam shader cache, npm and pip caches) | 01 §9; 04 | Where aged yield should grow [INFERENCE: to be tested at Age 1 and Age 2] |

### 8.11 How the results order the plan's work

These rules apply per source after Age 2, or after Age 1 while Age 2 is not reached [INFERENCE: proposed rules]:

1. **Defaults and presets.** A source stays on by default, or joins the "As new" defaults, only with 0 false positives at A0, Age 1 and Age 2, and with a passed app health check after G1 and G4.
2. **Engine work follows yield.** A proposed source (a GAP in 8.5) that holds under 1 MB and offers nothing at both ages moves later in the plan. So does a report that adds no entries at Age 2 compared with A0.
3. **Risky tiers.** Leftover tiers B and D with registry tier 3 (plan 2.2), and tier C (plan 2.3), ship only when the aged snapshots show at least one true positive and A0, Age 1 and Age 2 show 0 Windows-owned or kept-app offers. One false positive blocks the item until it is fixed and measured again on the same snapshot.
4. **Speed claims.** Fettle claims no speed effect for a group unless its freshness delta lies outside the G0 control's range in the medians of 3 normal boots. Otherwise it reports bytes only (R15).
5. **Bounded sources** (8.10) are shown with their bound, not as waste that keeps growing.
6. **Regrowth** is reported. The guide says when a cache comes back within a day.

### 8.12 What "used VM" means for the 2.0 gate

The plan's 2.0 gate asks for a "guide walk-through on a used VM". That VM should be the Age 2 snapshot of this reference VM (Age 1 until Age 2 exists), with its manifest committed. "Report deltas reproducible on the VM" should mean that two clones of the same snapshot give the same list of offers, freed space within 5% [ASSUMPTION: tolerance], and freshness deltas on the same side of the G0 range.

### 8.13 Limits

- One VM with one virtual hardware profile and no GPU is not a sample of used PCs. It shows which sources can yield and where false positives appear. It does not show what a typical PC holds [INFERENCE].
- Scripted use is not a person's use, and the test accounts hold no real data.
- The update backlog is installed in days, not months. Only the time-gated cleanups after day 0 run in real time.
- Route C has no real feature update.
- Data sources and licences: no third-party cleaning list is used. WinGet manifests serve as identifiers only (licence of the winget-pkgs repository: MIT [ASSUMPTION: not checked]). Chromium source is read for facts only (BSD-style licence).

## Open questions

1. **Packaged task state.** Does writing `State` = 1 under `SystemAppData` take effect at the next sign-in and show in Settings and Task Manager? Or does Windows keep the state elsewhere too, such as the StateRepository? Test on a VM (also note 01). R2 does not write until this is answered.
2. **Fast startup boots.** Does event 100 appear after a fast-startup boot? What boot types does Kernel-Boot event 27 report for them? Only type 0 was seen here. [ASSUMPTION: type 1 means fast startup; community knowledge, not verified]
3. **Missing launches.** Teams and Power Automate are at state 2 but never launched. Is `ShowNotification` = 1 the marker of a task Windows has not activated yet (5.3)? Test on a VM: install an app with a startup task, sign in, launch it once, and watch the values and Shell-Core events.
4. **Missing event 100 records.** Answered for this PC: the boot without a record was a servicing boot with no sign-in (5.2). Still open: whether any other condition, such as a post-boot phase that never reaches idle, also suppresses the record.
5. **Unused apps.** Windows' cleanup recommendations list "unused apps". Which signal do they use, and can Fettle read it without elevation and without reading Prefetch?
6. **Blocking a shell extension.** Is the `Shell Extensions\Blocked` key a supported way to block one handler, and does Windows 11's new context menu honour it? Not checked. R9 stays report-only regardless, because REFERENCE section 6 refuses context-menu managers.
7. **Thresholds.** Memory thresholds (R6) and free-space thresholds, including whether to add an absolute free-space floor, need data from real PCs with 8 and 16 GB of RAM and SSDs. The aged VM (section 8) adds one 8 GB data point on a virtual disk; it does not replace real PCs.
8. **PC Manager.** Closed in part: the terms are now read (S33). Still open: the exact categories its Deep cleanup and Health Checkup select on a real PC. That needs the app installed on a test VM.
9. **Edge reset.** What exactly does `edge://settings/reset` clear? Chrome's is documented (S35); Edge's was read only in community sources.
10. **Idle protocol.** How long after sign-in should the process and memory rows be read so they are comparable? Candidates are S17's rule (5 s of idle) and the WPT rule (10 s at 80% idle, S37).
11. **Explorer start log.** `%LOCALAPPDATA%\Microsoft\Windows\Explorer\ExplorerStartupLog.etl` (488 KB here) may hold Explorer start timings per extension. Its format is undocumented.
12. **Search item count.** Is there a way to count all indexed items, not only those the current user can see, without elevation? The Search performance counters read 0 on build 26300. `ISearchCatalogManager::NumberOfItems` and `GetCatalogStatus` exist [VERIFIED: S42]; whether they work without elevation is untested. Test them only with interface definitions checked against the SDK header, because the same interface has `Reset` and `Reindex` methods.
13. **Cache rebuild cost.** How long do thumbnail, icon, font and shader caches take to rebuild, and how much slower are the first folder opens and game launches meanwhile? No source quantifies it. Measure on a VM with a fixed photo folder and a fixed game, before and after clearing each cache. The aged VM's use script has both (8.6), so a clone of Age 1 can serve; the VM has no GPU, so vendor shader caches still need real hardware.
14. **Event 100 internals.** Which idle rule does `BootPostBootTime` use (5.2), what does `BootNumStartupApps` count, and what baseline do the degradation deltas use?
15. **On-demand component cleanup.** Microsoft states the 30-day wait for the `StartComponentCleanup` task "when run automatically" [VERIFIED: S36]. Does an on-demand run of the same task keep the wait? Review note: the review assumed it does; the source does not say. Until a VM test shows it, Fettle does not offer "run Windows' task now" as the safe alternative.
16. **Debloat and `DPS`.** How common is a disabled `DPS` on used PCs, and does any other boot-timing source remain when it is off?
17. **Other profiles.** Is there a read-only way to list another profile's startup entries without loading its hive (R19)? Answered for Fettle: no. Run entries and packaged startup tasks live in that user's `NTUSER.DAT` and `UsrClass.dat` (01 §7.1), so any way to list them reads that hive, loaded or not, and plan D7 rules that out. Only the signed-in user's own entries are read, by part 1 (6.8.5). Other accounts are listed as "not measured", with the advice to sign in as them (6.8.9).
18. **Waiting for part 2.** Does the process handle that elevation returns let part 1 wait for part 2 and read its exit code, under a standard user's credential prompt and under Administrator protection? What does part 1 see when the prompt is cancelled, denied, or times out on the secure desktop? Test on the VM before R20 ships (6.8.6).
19. **Restore point and the user's part.** Part 1 offers nothing that needs a restore point (6.8.5). Two things must be known before a third pass may offer 06 tier 3 and 07 tiers B to D in per-user roots: whether a restore point made by part 2 covers the signed-in user's hive and files (what System Restore brings back for HKCU is not checked here), and whether part 1 can rely on part 2's record of it in the run key.
20. **Per-user items that need elevation.** The 9 items in 6.8.4 cannot run on a standard account or under Administrator protection in either part. Does each have a machine-wide policy equivalent with the same effect, or should their rows say only "needs an administrator account without Administrator protection"? This is a catalog question for the next version.
21. **Hidden profiles.** Does `ProfileList` list the profiles of Administrator protection's hidden accounts, and how are they recognized without reading their hives (name prefix, SID form, a flag)? Needed so 6.8.9 does not show them as people. Test on the VM.
22. **The user's own scheduled tasks.** Can part 1 disable and re-enable a per-user task (for example a OneDrive task) without elevation? The task file gives the user full control on the test PC, but the Task Scheduler service may still refuse. Until a VM test answers it, these tasks stay in part 2.
23. **An elevated start.** When Fettle is started elevated as another account, should part 2 offer to start part 1 as the desktop user through Explorer (S50)? It would save the user a step, but the elevated process would then start a program in a less trusted session. The current answer is no: part 2 explains how to start part 1 (6.8.6).
24. **Yield on an aged PC.** The per-user share in 6.8.2 comes from a three-day-old PC. Measure it on the aged VM with the two `-Analyze` runs described there. Section 8.7 runs them at every snapshot.
25. **Aged VM choices (section 8).** Which media route (8.3): licensed 23H2 media, or the 26H2 evaluation ISO with a repair upgrade as a stand-in? Does an in-place repair upgrade create `Windows.old`? Which OEM-style suites install without their hardware, which MSI package ships patches, which Store-only app and which small Steam game to use, and who holds the Microsoft 365 licence for the use script? What does `SilentCleanup`'s result `0x800710E0` and `StorageSense`'s `0x80040154` on the test PC mean (8.8), and do these tasks complete on a VM that gets its daily idle window?

## Sources

Microsoft support:
- S1: Tips to improve PC performance in Windows. https://support.microsoft.com/help/4002019
- S2: Configure startup applications in Windows. https://support.microsoft.com/en-us/help/4026268
- S3: Recovery options in Windows. https://support.microsoft.com/en-us/windows/recovery-options-in-windows-31ce2444-7de3-818c-d626-e3b5a3024da5
- S4: Reset your PC. https://support.microsoft.com/en-us/windows/rejuvenate-your-pc-0ef73740-b927-549b-b7c9-e6f2b48d275e
- S5: Give your PC a fresh start (Windows 10); the link now opens the reset page and no longer mentions Fresh Start. https://support.microsoft.com/help/4026602
- S6: Fix issues by reinstalling the current version of Windows. https://support.microsoft.com/Windows/Deployment/Install-Upgrade/fix-issues-by-reinstalling-the-current-version-of-windows
- S7: Free up drive space in Windows. https://support.microsoft.com/en-us/windows/free-up-drive-space-in-windows-85529ccb-c365-490d-b548-831022bc9b32
- S8: Manage drive space with Storage Sense. https://support.microsoft.com/en-us/windows/manage-drive-space-with-storage-sense-654f6ada-7bfc-45e5-966b-e24aded96ad5
- S9: Back up your Windows PC. https://support.microsoft.com/en-us/windows/back-up-your-windows-pc-87a81f8a-78fa-456e-b521-ac0560e32338
- S10: How to use the PC Health Check app. https://support.microsoft.com/en-us/windows/how-to-use-the-pc-health-check-app-9c8abd9b-03ba-4e67-81ef-36f37caa7844
- S11: Device performance and health in the Windows Security app. https://support.microsoft.com/en-us/windows/device-performance-and-health-in-the-windows-security-app-59d8499d-b6fd-6930-7667-ebf8ae10e08d
- S12: How to perform a clean boot in Windows. https://support.microsoft.com/en-us/topic/how-to-perform-a-clean-boot-in-windows-da2f9573-6eec-00ad-2f8a-a97a1807f3dd
- S13: Microsoft support policy for the use of registry cleaning utilities (archived copy). https://web.archive.org/web/20260529043720/https://support.microsoft.com/en-us/topic/microsoft-support-policy-for-the-use-of-registry-cleaning-utilities-0485f4df-9520-3691-2461-7b0fd54e8b3a
- S39: Defragment / optimize your data drives in Windows ("By default, Windows automatically optimizes your drives once a week"). https://support.microsoft.com/help/4026701

Microsoft Learn and Microsoft blogs:
- S15: Push-button reset overview. https://learn.microsoft.com/en-us/windows-hardware/manufacture/desktop/push-button-reset-overview
- S16: How push-button reset features work. https://learn.microsoft.com/en-us/windows-hardware/manufacture/desktop/how-push-button-reset-features-work
- S17: Post On/Off duration (Windows Assessment Console, 2019, Windows 8 and 10). https://learn.microsoft.com/en-us/windows-hardware/test/assessments/post-on-off-duration
- S18: Main path boot duration and main path resume duration. https://learn.microsoft.com/en-us/windows-hardware/test/assessments/main-path-boot-duration-and-main-path-resume-duration
- S19: On/Off transition performance (Windows 8 and 10 era page; applying it to Windows 11 is an inference). https://learn.microsoft.com/en-us/windows-hardware/test/assessments/onoff-transition-performance
- S20: Recording On/Off transitions. https://learn.microsoft.com/en-us/windows-hardware/test/wpt/recording-onoff-transitions
- S21: StartupTaskState enum (values only; no registry location). https://learn.microsoft.com/en-us/uwp/api/windows.applicationmodel.startuptaskstate
- S22: StartupTask class. https://learn.microsoft.com/en-us/uwp/api/windows.applicationmodel.startuptask
- S23: Launch the Windows Settings app (ms-settings URIs). https://learn.microsoft.com/en-us/windows/apps/develop/launch/launch-settings-app
- S24: Troubleshoot Windows Search performance. https://learn.microsoft.com/en-us/troubleshoot/windows-client/shell-experience/windows-search-performance-issues
- S25: Introduction to the page file (written for Windows 10). https://learn.microsoft.com/en-us/troubleshoot/windows-client/performance/introduction-to-the-page-file
- S26: Determine the actual size of the WinSxS folder. https://learn.microsoft.com/en-us/windows-hardware/manufacture/desktop/determine-the-actual-size-of-the-winsxs-folder
- S27: Distinguishing fast startup from wake-from-hibernation. https://learn.microsoft.com/en-us/windows-hardware/drivers/kernel/distinguishing-fast-startup-from-wake-from-hibernation
- S28: Windows 11 requirements (VMs have the same 4 GB and 64 GB minimums). https://learn.microsoft.com/en-us/windows/whats-new/windows-11-requirements
- S29: How Microsoft identifies malware and potentially unwanted applications. https://learn.microsoft.com/en-us/defender-xdr/criteria
- S30: Extending the context menu and share dialog in Windows 11 (Windows Developer blog, 19 July 2021). https://blogs.windows.com/windowsdeveloper/2021/07/19/extending-the-context-menu-and-share-dialog-in-windows-11/
- S31: Announcing Windows 10 Insider Preview Build 18970 (cloud download). https://blogs.windows.com/windows-insider/2019/08/29/announcing-windows-10-insider-preview-build-18970/
- S32: Microsoft Store product data for PC Manager. https://storeedgefd.dsx.mp.microsoft.com/v9.0/products/9PM860492SZD?market=US&locale=en-us&deviceFamily=Windows.Desktop and https://apps.microsoft.com/detail/9pm860492szd
- S33: Microsoft PC Manager terms of service (read in full, 14 December 2026). https://pcmanager.microsoft.com/en-us/termsofservice
- S36: Clean up the WinSxS folder. https://learn.microsoft.com/en-us/windows-hardware/manufacture/desktop/clean-up-the-winsxs-folder
- S37: Windows Enterprise Client Boot and Logon Optimization, Part 3: Trace Capture and Benchmarking (archived Microsoft engineer blog, 2015). https://learn.microsoft.com/en-us/archive/blogs/markrenoden/windows-enterprise-client-boot-and-logon-optimization-part-3-trace-capture-and-benchmarking
- S38: SID strings (`SU` is SDDL_SERVICE, service logon users; `SO` is Server Operators). https://learn.microsoft.com/en-us/windows/win32/secauthz/sid-strings
- S40: Tools for minifilter development and testing (`fltmc` in an administrator prompt). https://learn.microsoft.com/en-us/windows-hardware/drivers/ifs/development-and-testing-tools
- S41: IUpdateSearcher::Online property. https://learn.microsoft.com/en-us/windows/win32/api/wuapi/nf-wuapi-iupdatesearcher-get_online
- S42: ISearchCatalogManager interface. https://learn.microsoft.com/en-us/windows/win32/api/searchapi/nn-searchapi-isearchcatalogmanager
- S43: How User Account Control works (the credential prompt is the default for standard users; Microsoft recommends a standard account as the primary account). https://learn.microsoft.com/en-us/windows/security/application-security/application-control/user-account-control/how-it-works
- S44: User Account Control settings and configuration (`ConsentPromptBehaviorUser` 0, 1 and 3, default 3; `ConsentPromptBehaviorAdmin`). https://learn.microsoft.com/en-us/windows/security/application-security/application-control/user-account-control/settings-and-configuration
- S45: Administrator protection (updated 2 December 2026: hidden, profile-separated system-managed account; settings data does not carry over between the profiles; KB5120998; off by default; on by default from the October 2026 update for PCs that apply the Windows security baselines; not supported with roaming profiles). https://learn.microsoft.com/en-us/windows/security/application-security/application-control/administrator-protection/
- S46: Enhance your application security with administrator protection (Windows Developer blog, 19 May 2025, with an editor's note of January 2026: HKCU in the elevated process maps to the hidden account's hive; access HKCU in the same user's context; avoid sharing files between elevated and unelevated contexts). https://blogs.windows.com/windowsdeveloper/2025/05/19/enhance-your-application-security-with-administrator-protection/
- S47: Policy CSP, LocalPoliciesSecurityOptions (`UserAccountControl_TypeOfAdminApprovalMode`: 1 legacy Admin Approval Mode, 2 Admin Approval Mode with Administrator protection; the elevation prompt behaviour for Administrator protection: 1 credentials, 2 consent). https://learn.microsoft.com/en-us/windows/client-management/mdm/policy-csp-localpoliciessecurityoptions
- S48: TOKEN_ELEVATION_TYPE enumeration (Default, Full, Limited). https://learn.microsoft.com/en-us/windows/win32/api/winnt/ne-winnt-token_elevation_type
- S49: Shut down the system (security policy setting; client default: Administrators, Backup Operators, Users). https://learn.microsoft.com/en-us/previous-versions/windows/it-pro/windows-10/security/threat-protection/security-policy-settings/shut-down-the-system
- S50: Raymond Chen, How can I launch an unelevated process from my elevated process, and vice versa? (The Old New Thing, 18 November 2013; with over-the-shoulder elevation the elevated program runs as the administrator, not as the original user). https://devblogs.microsoft.com/oldnewthing/20131118-00/?p=2643
- S51: CopyHKCUSettingsFromOtherUsers compatibility fix (Windows 7 era; "applications should be modified so as not to apply per-user settings while elevated"). https://learn.microsoft.com/en-us/previous-versions/windows/it-pro/windows-7/dd638375(v=ws.10)

Added for section 8 (aged reference VM), read 14 December 2026:
- S52: Install checkpoint cumulative updates from the Microsoft Update Catalog (all `.msu` files in one folder, then `DISM /Online /Add-Package` on the target; not WUSA). https://learn.microsoft.com/en-us/windows/deployment/update/catalog-checkpoint-cumulative-updates
- S53: Windows 11 Enterprise and Education lifecycle (end of servicing per version: 23H2 November 2026, 24H2 October 2027, 25H2 October 2028, 26H2 October 2029). https://learn.microsoft.com/en-us/lifecycle/products/windows-11-enterprise-and-education
- S54: Microsoft support article on retrieving files from `Windows.old` after an upgrade (10 days, then most content is deleted automatically; a later install, upgrade, refresh or reset deletes it; Reset this PC does not create one). https://support.microsoft.com/en-us/windows/f668ada4-701b-204a-73c3-952bc5ceb1c8
- S55: DISM operating system uninstall command-line options (`/Get-OSUninstallWindow`, `/Set-OSUninstallWindow`; under 2 or over 60 days falls back to 10). https://learn.microsoft.com/en-us/windows-hardware/manufacture/desktop/dism-uninstallos-command-line-options
- S56: Task maintenance (Automatic Maintenance runs when the PC is idle and on AC power, and is deferred while the user is active). https://learn.microsoft.com/en-us/windows/win32/taskschd/task-maintenence
- S57: Create your package manifest (WinGet `InstallerType` values; `InstallerSha256`; Inno and Nullsoft get silent switches automatically). https://learn.microsoft.com/en-us/windows/package-manager/package/manifest
- S58: Configuration options for the Office Deployment Tool (`Version` on the `Add` element, with `Channel` recommended alongside). https://learn.microsoft.com/en-us/microsoft-365-apps/deploy/office-deployment-tool-configuration-options

Other primary sources:
- S34: Chromium `ManifestLocation` enum (BSD-style licence; facts only). https://chromium.googlesource.com/chromium/src/+/main/extensions/common/mojom/manifest.mojom
- S35: Google Chrome Help, Reset Chrome settings to default. https://support.google.com/chrome/answer/3296214
- S59: QEMU, qemu-img documentation (`create -b`: the new image records only the differences; the backing file is not modified unless committed). https://www.qemu.org/docs/master/tools/qemu-img.html
- S60: Chromium `net/disk_cache/cache_util.cc`, `PreferredCacheSize` (BSD-style licence; facts only; read from the Debian source package of Chromium 139). https://sources.debian.org/src/chromium/139.0.7258.127-2/net/disk_cache/cache_util.cc
- S61: winget-pkgs repository, installer manifests for the apps in 8.5, read through the GitHub contents API on 14 December 2026 (used as identifiers only; licence MIT [ASSUMPTION: not checked]). https://github.com/microsoft/winget-pkgs

Community, press and studies (not Microsoft documentation):
- C1: EventLog Analyzer blog, Windows boot performance diagnostics (community). https://eventlogxp.com/blog/windows-boot-performance-diagnostics-1/
- C2: MakeUseOf, find slow startup with Windows boot logs (community). https://www.makeuseof.com/windows-boot-time-logs-find-slow-startup/
- C3: WindowsForum, PC Manager reports 9.1 GB reclaimed, Boost gains modest; summarises a PCMag review of 22 September 2026 (community). https://windowsforum.com/news/microsoft-pc-manager-reports-9-1gb-reclaimed-boost-gains-modest.445444/
- C4: WindowsForum, PC Manager for Windows 10 and 11 (community). https://windowsforum.com/news/microsoft-pc-manager-for-windows-10-and-11-boost-performance-clean-storage-and-privacy-caveats.453726/
- C5: PCWorld, Don't sleep on Microsoft's free PC cleanup tool (press). https://www.pcworld.com/article/3288680/dont-sleep-on-microsofts-free-pc-cleanup-tool.html
- C6: ghacks, Windows 10 version 2004: Fresh Start is not gone, it is just somewhere else (press); and Pureinfotech, Fresh Start versus Reset this PC (community). https://www.ghacks.net/2020/06/16/windows-10-version-2004-fresh-start-is-not-gone-it-is-just-somewhere-else/ and https://pureinfotech.com/difference-between-fresh-start-reset-this-pc-windows-10/
- C7: DebugBear, 2020 Chrome extension performance report (community; top 100 extensions, median of 7 runs). https://www.debugbear.com/blog/2020-chrome-extension-performance-report
- C8: DebugBear, Chrome extension performance report 2021 (community; about 1,000 extensions, median of 7 runs). https://www.debugbear.com/blog/chrome-extension-performance-2021
- C9: Jang, Baek and Park, 2022, study of leftover files after repeated installs and uninstalls, Computers, Materials and Continua vol. 73 no. 3 (journal). https://www.techscience.com/cmc/v73n3/49001/html
- C10: Thurrott, Microsoft Signature can save the PC industry, 2016 (press; Signature PCs booted faster, shutdown was a draw). https://www.thurrott.com/mobile/67247/microsoft-signature-can-save-pc-industry
- C11: Laptop Mag, Microsoft Signature Edition analysis (press). https://www.laptopmag.com/articles/microsoft-signature-edition-windows-10-analysis
- C12: WindowsForum, diagnosing slow Windows 11 boot times with Event Viewer (community). https://windowsforum.com/news/how-to-diagnose-slow-windows-11-boot-times-with-event-viewer.450934/
- C13: Pureinfotech, reset Microsoft Edge settings (community). https://pureinfotech.com/reset-settings-edge-chromium
- C14: DebugBear, how Chrome extensions affect website performance, May 2024, updated December 2025 (community). https://www.debugbear.com/blog/chrome-extensions-website-performance

Fettle documents: [REFERENCE.md](../../REFERENCE.md) sections 3, 4.2, 4.11, 4.14, 4.15, 5, 6, 9.8, 11.1 and 11.3; notes 01, 02, 03, 04, 05, 06, 07, 09 and 10 and the plan (00-PLAN.md) in this folder.
