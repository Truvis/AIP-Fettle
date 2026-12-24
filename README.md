# <img src="docs/images/logo.svg" alt="" width="40" height="40"> Fettle

**Cleanup, reset and debloat for Windows 7 SP1, 8.1, 10 and 11, in one PowerShell file.**

Version 1.14.4 · Windows PowerShell 5.1 · no installer, no dependencies, no telemetry · MIT licence

![The Fettle window in its Light theme, just opened, with the Safe cleanup preset selected: the header with the logo and the Settings, Undo a run, Run folder, Report a bug and About buttons; Selection report and Run report beside the count of 12 selected; 262 of 501 items apply to this PC; the tree's two sections, File cleanup with 3.75 GB and OS cleanup with 91.2 MB, and their categories with what each would free, System cleanup 3.47 GB; on the right the Selection report: 12 items, 3.56 GB to free measured on 6 items, 5 counted only when they run, with Copy and Save as CSV and a table of the items by size, risk and whether selected, the current user temp folder first with 3.46 GB; and at the bottom At least 3.56 GB to free beside Analyze, Run selected and Cancel](docs/images/window-start.png)

<sub>Captured on Windows 11; see [About the screenshots](#about-the-screenshots).</sub>

## Run it now

Paste this line into PowerShell (Windows PowerShell or PowerShell 7). It downloads `Fettle.ps1` from `main` into
`%LOCALAPPDATA%\Fettle`, checks it against `SHA256SUMS`, and opens the window only if it matches. Nothing on the PC
changes until you press **Run selected**, and **Analyze (dry run)** shows first what a run would do. For the system
items, run it in an elevated PowerShell or use **Restart as administrator** in the window.

```powershell
$d="$env:LOCALAPPDATA\Fettle"; $u='https://raw.githubusercontent.com/Truvis/AIP-Fettle/main'; [Net.ServicePointManager]::SecurityProtocol=[Net.ServicePointManager]::SecurityProtocol -bor 3072; $null=md $d -Force; iwr "$u/Fettle.ps1" -OutFile "$d\Fettle.ps1" -UseBasicParsing; if ((Get-FileHash "$d\Fettle.ps1").Hash -eq (iwr "$u/SHA256SUMS" -UseBasicParsing).Content.Split(' ')[0]) { powershell -NoProfile -ExecutionPolicy Bypass -File "$d\Fettle.ps1" } else { Write-Warning 'Fettle.ps1 does not match SHA256SUMS; not started' }
```

The same copy from the command line, here a dry run of the Safe cleanup preset that changes nothing:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$env:LOCALAPPDATA\Fettle\Fettle.ps1" -Analyze -Preset safe
```

The hash check catches a broken download; both files come from this repository, so it does not prove who published
them. [Quick start](#quick-start) does the same by hand and suggests a safe order.

## Contents

- [Run it now](#run-it-now)
- [New in 1.14](#new-in-114)
- [What it does](#what-it-does)
- [Why use Fettle](#why-use-fettle)
- [Screenshots](#screenshots)
- [Quick start](#quick-start)
- [Using the window](#using-the-window)
- [Using the command line](#using-the-command-line)
- [How it keeps you safe](#how-it-keeps-you-safe)
- [For defenders and SOC teams](#for-defenders-and-soc-teams)
- [When something goes wrong](#when-something-goes-wrong)
- [What is in this repository](#what-is-in-this-repository)
- [Development](#development)
- [Limits and ideas](#limits-and-ideas)
- [About the screenshots](#about-the-screenshots)
- [Third-party rules and licence](#third-party-rules-and-licence)

## New in 1.14

Two reviews of the whole script, 1.14.0 and 1.14.1, on Windows 11 26H2, and a third, 1.14.2, for Windows 10 22H2;
1.14.3 fixes one comparison that the third saw in passing, and 1.14.4 is a second round for Windows 10.
[CHANGELOG.md](CHANGELOG.md) has the rest, and `REFERENCE.md` 9.27 to 9.31 the reason and the source of each change.

- **Harder to lose something by accident.** Upgrade Discarded Files, which can hold your own files, is high risk and
  out of the Deep cleanup preset. Attachments opened from classic Outlook and your Teams meeting backgrounds are kept.
  Community rules that delete saved passwords, history or cookies are high risk and say what is lost.
- **21 new items, none pre-checked.** The Copilot desktop app, and policies for Gemini in Chrome, Firefox's sponsored
  content and telemetry, web and cloud results in Search, Spotlight, tips, account notifications, the advertising ID,
  inking and typing data, feedback, and Microsoft News, Weather and Solitaire.
- **It says when it cannot work.** Started from a terminal inside another packaged app, where Windows keeps registry
  changes in a private copy, Fettle refuses to run or to undo and says where to start it instead.
- **It says when Windows is out of support,** by release and edition, for Windows 10 and 11 too.
- **A safer undo.** Undoing an edit of an app's settings or of the hosts file keeps a copy of what you changed since,
  and Ctrl+C in the middle of an item keeps the undo of what was already done.
- **Stricter guardrails.** Every drive root is protected, more registry values that start programs or switch off a
  protection are refused, and Windows Installer only gets a product code or a package that only administrators can
  change.
- **Windows 10 is shown what fits Windows 10** (1.14.2). Two Features on Demand that only Windows 11 has are no
  longer offered there, one policy that Windows 10 has is, and apps and tabs carry the names Windows 10 gives them:
  Snip & Sketch, Voice Recorder, Task Manager's Startup tab. Nothing changes on Windows 11.
- **Two items for Windows 10 alone** (1.14.4): live tiles off, and the Meet Now icon off the taskbar. The legacy
  Copilot item is hidden there, where the Copilot app has replaced what it turned off, and the long-term editions
  (LTSC 2019 and 2021) are offered what their own policy templates have. Windows 11 is offered what it was.
- **Faster.** The list with the community rules redraws in about an eighth of a second, where it took almost a whole
  one, and loading the rules takes about a third less time in Windows PowerShell 5.1.

## What it does

Fettle covers the same ground as CCleaner and BleachBit, plus Windows resets, bloatware removal and the privacy, ads
and AI settings. Everything it can do is an **item** in the catalog embedded in `Fettle.ps1`: 478 items in 14
categories. Each item records its risk, what it touches, whether it needs elevation, the Windows versions it was
checked for, and the sources behind it.

In the window the categories sit in two sections. **File cleanup** holds the first six: temp files, caches, logs,
and the history Windows, browsers and apps keep. **OS cleanup** holds the other eight: network and system repair,
storage, and removing apps, features, services and startup entries. A third section, **Community rules**, holds the
`winapp2.ini` rules when Settings shows them (below).

| Category | Items | What is in it |
|---|---:|---|
| System cleanup | 26 | Temporary files, Disk Cleanup handlers, caches, Recycle Bin |
| Windows Update & servicing | 7 | Update caches, component store, repair |
| Logs, dumps & diagnostics | 13 | Crash data, servicing logs, event logs, execution traces |
| Privacy: Explorer & shell | 22 | Recent activity, MRU lists, usage tracking, shell layout, session data |
| Browsers | 52 | Edge, Chrome, Brave, Vivaldi, Opera, Opera GX, Firefox, Internet Explorer / IE mode |
| Applications | 28 | Teams, OneDrive, Office, developer caches, the history lists of 20 other apps |
| Network | 12 | Caches, stack resets, proxy, name resolution, profiles |
| Repair & reset | 17 | Shell caches, apps, Search, system settings, system files, app data resets |
| Storage & optimization | 19 | Disk Cleanup handlers, drivers and devices, restore points, drives, Storage Sense |
| Wipe | 3 | Free space, page file |
| Debloat: Microsoft apps | 78 | Consumer and promotional, retired, utilities, AI and widgets, Xbox |
| Debloat: Third-party & OEM | 102 | Sponsored Store apps, Dell, HP, Lenovo, ASUS, Acer, MSI, Samsung and LG apps, trialware |
| Debloat: Optional features | 28 | Features on Demand, optional features |
| Debloat: Ads, AI & telemetry | 71 | Suggestions and sponsored apps, Copilot, Recall and other AI features, widgets, web results in Search, telemetry and privacy, and policies for Edge, Chrome, Firefox, Brave and Office |

At start-up Fettle also offers your enabled startup apps (those from the Store too), enabled scheduled tasks outside `\Microsoft\`, and Store
apps the catalog does not describe.

**Community rules.** Settings can download `winapp2.ini`, the community cleaning rules that CCleaner and BleachBit
can also use, and show them in a third section: 4,068 rules for the caches, logs and history of other apps. They are
sorted by kind (Web browsers, Applications, Internet, Multimedia, Utilities, Games, Windows), then by app, and a long
list is split by first letter. Only the rules for apps found on this PC are listed (112 on the test PC); **Show items
that do not apply here** lists them all. Fettle downloads the file only when you ask, checks that it is whole before
it replaces the copy it has, and remembers whether you want the rules shown. `-Winapp2 <path>` uses a copy of your
own instead. The rules run under stricter guardrails than Fettle's own items, and a rule that would also delete
unsaved work (Office's AutoRecover copies among them), saved passwords, history, cookies, bookmarks or an app's
library is marked high risk and "loses data", so Fettle names it before the run.

**App history.** Twenty items, all off by default, clear the recent-file and history lists that 7-Zip, WinRAR,
PuTTY, WinSCP, FileZilla, Everything, MPC-HC, MPC-BE, GIMP, the JetBrains IDEs, Adobe Acrobat, VLC, Notepad++,
LibreOffice, Audacity, IrfanView, XnView MP, Total Commander, HandBrake and the Windows 11 Notepad keep, and leave
their settings, favorites and saved sessions alone. Each app has its own group under Applications. Fettle never
closes these apps: an item waits until you close its app. Where the history sits inside the app's settings file,
Fettle edits that file in place: it removes only the history entries, refuses a file it cannot read exactly, keeps
a backup for `-Restore` and checks the result. Apps whose history shares a file or database with your work or your
library, such as VS Code, Sublime Text, the Store Media Player and SumatraPDF, are not offered. Sixteen of these
apps were installed on the Windows test PC: thirteen were used until they wrote their own history, and three got
entries written in their own format. Fettle cleared it, and each app still started normally (REFERENCE.md 9.16).
[docs/research](docs/research/README.md) notes 11 and 12 say where 39 apps keep their history.

**It shows only what applies to the PC it runs on.** An item is hidden when Microsoft documents it for another
Windows build or edition, when the app it belongs to is not installed, or when there is nothing to clean or every
value is already set. The window says how many items apply and why the rest are hidden.

How many of the 478 items a Windows version and edition can use, before Fettle looks at what is installed:

| Windows | Home | Pro | Enterprise, Education |
|---|---:|---:|---:|
| Windows 11 24H2, 25H2 and 26H2 | 445 | 463 | 472 |
| Windows 11 23H2 | 446 | 460 | 466 |
| Windows 10 22H2 | 439 | 450 | 455 |
| Windows 8.1 | 207 | 207 | 207 |
| Windows 7 SP1 | 196 | 196 | 196 |

The editions differ because Windows ignores some policies on Home or Pro; Fettle does not offer an item there, since it
would do nothing. The long-term (LTSC) editions get what Enterprise gets, one item less on IoT Enterprise LTSC 2024.
Windows 10 has no `Reset-AppxPackage`, so the three items that reset an app are not counted there. Two items are for
Windows 10 alone and so are counted in no other row: live tiles and the Meet Now icon.

## Why use Fettle

- **One file you can read.** No installer, service, driver, updater or account. `Fettle.ps1` is the engine, the
  window, the catalog, the known-issues table and the self-test. Check its SHA-256 and you know exactly what runs.
- **Official sources.** Each catalog entry links the official pages it is based on: Microsoft's documentation, the
  maker's own pages for the app or device it is about, or MITRE ATT&CK, never forums, blogs or other cleaners. The 29
  items that no official page documents say so, and what they rest on. Each item rates its own evidence (181
  verified, 277 community, 20 inference), and `REFERENCE.md` holds the research behind every item.
- **Dry run first, by design.** `-Analyze`, or the window's **Analyze (dry run)** button, reports what a run would
  delete or change, and how much, without changing anything on the PC (it writes only its own log and report).
  The window measures everything it shows the same way once it opens (or with **Measure space**), so each item and
  category shows how much it would free, and the bottom bar adds up what the selection would free.
- **Undo for what can be undone.** Registry values and keys, service start types, scheduled tasks, the hosts file,
  the page file setting, Local Group Policy and more are journaled during the run; `-Restore` replays the journal in
  reverse. A restore point is made first when a run changes settings or apps.
- **Guardrails a catalog cannot override.** Fettle refuses to recurse at or above drive roots and profile roots,
  never follows links or junctions, deletes through handles that Windows has confirmed still point inside the
  folder being cleaned, and refuses to write the registry values attackers use for persistence or to switch off
  UAC, Defender or PowerShell logging. This holds for any catalog loaded with `-CatalogPath`.
- **Honest about risk.** Items are rated safe, low, moderate or high. Items that destroy forensic evidence are
  skipped unless you explicitly acknowledge them, and 38 items are mapped to MITRE ATT&CK so defenders know what
  they overlap with.
- **Tells you how to fix a failure.** 64 known issues (DISM waiting for a restart, apps Windows refuses to remove,
  files in use, access denied and more) are matched against every failed, partial or skipped item, and each match
  prints its fix.
- **Never forces files open.** Fettle names the programs holding a file, can ask them to close the way installers
  do, and never closes handles inside another process.
- **Tested against a reference.** A Python reference implementation and a shared corpus of 894 test cases hold the
  PowerShell engine to the same answers, a mutation test plants 292 bugs to prove the checks catch them, and every
  pull request runs items for real, undo included, on Windows Server 2022 and 2025.

## Screenshots

### Finding an item: the forensic gate at work

Typing in **Filter** expands every match. The details pane shows the item's risk, flags (here `forensic` and
`irreversible` in red), the ATT&CK technique it overlaps with, what it does, and its sources.

![The Fettle window filtered on "event log": File cleanup, Logs, dumps & diagnostics and Event logs open on two items, and the Clear event logs item selected, marked high risk, needs admin, forensic and irreversible, mapped to ATT&CK T1070.001; its details say each log is exported first and that Windows writes System event 104 for every cleared log](docs/images/window-forensic.png)

### App history: one group per app

With **Show items that do not apply here** ticked, every item appears, and the ones that do not apply are greyed
with the reason. Each app whose history Fettle clears has its own group under Applications. The VLC item says
which entries it removes from VLC's settings file and what stays, and that a run skips it while VLC is open.

![The Fettle window with hidden items shown, 239 of 501 of them: Applications lists one group per app, from Microsoft Teams to VLC, and the VLC recent media item is selected, with its details on the right: what it removes from vlc-qt-interface.ini, what stays, the link to the file, and that it is skipped while VLC runs](docs/images/window-apps.png)

### Community rules from winapp2.ini

With the community rules shown in Settings, the third section lists the `winapp2.ini` rules for apps found on this
PC, by kind and then by app. The details pane shows each rule's file rules in plain words and names its source. A
rule that would also delete unsaved work is high risk and marked `dataloss`, and the run confirmation names it.

![The Fettle window with the Community rules section open below File cleanup and OS cleanup: 112 rules and 5.26 GB, Web browsers with 23 rules and Applications with 14, open on the Adobe group and the rules for Claude, GIMP, HandBrake, LibreOffice, Microsoft Office, OneDrive, To Do and Notepad++, each with its size. The Notepad++ backups and unsaved files rule is selected and marked high risk and dataloss, and its details say it also deletes Notepad++ unsaved files and that the run confirmation names it](docs/images/window-winapp2.png)

### How much space each part frees, and a report on it

Once the window opens, it dry-runs every item the list shows that Fettle can measure, without changing the
selection, and the list stays usable meanwhile; **Measure space** does it again. Each section, category, group and
item then shows how much it would free, and the bottom bar shows the selection's total. The total says "At least"
while the selection holds items whose space is counted only when they run: Disk Cleanup, and removing apps, Windows
features and shadow copies. Files that two items or community rules clean are in a total once. Settings turns the measure at opening off.

Click a section, category or group and the right panel reports on its items: how many apply here and are selected,
what they would free, and a table of every item, largest first, with its risk and whether it is selected. Each name
opens the item's details, which lead back to the report. **Selection report** does the same for the selected items,
and the panel starts with it. **Copy** puts the report on the clipboard as text that pastes into a spreadsheet, and
**Save as CSV** writes it to a file.

![The Fettle window after the measure at opening: the tree open on File cleanup 3.75 GB, System cleanup 3.47 GB and Temporary files 3.46 GB, with each item's size beside its name, the current user temp folder 3.46 GB; System cleanup is clicked, and the right panel reports on its 22 items: all apply to this PC, 10 selected, 3.47 GB to free measured on 11 items, 11 counted only when they run, the selected ones at least 3.47 GB, and the table starts with the temp folders of all user profiles, the current user temp folder, the Delivery Optimization cache and the Thumbnail cache](docs/images/window-report.png)

### A report on what a run did

After a run the right panel says what it did: when it ran, the space freed, how many items finished, failed or were
skipped, and a table of every item with its result, the space it freed, what it changed, and the fix for a known
problem. **Run report** brings it back, also for the newest run after Fettle was closed, and after a dry run it says
what a run would do. **Copy** and **Save as CSV** work as above, and **Open web page** opens the same report as a page
to keep, print or send.

Every run and dry run saves both files in its run folder, `report.html` and `report.csv`, beside the `report.json`
that programs can read. The page is one file with no scripts and nothing loaded from elsewhere. `-RunReport` prints
the report of the newest run, or of the one `-RunFolder` names, on the command line; a run made by an older version
gets its two files in `...\Fettle\reports`. The reports name your PC, your account and some of your folders: read one before
you send it, or use `-BugReport`, which redacts.

![The Fettle window after a run of two items: the right panel is headed Run of 2026-12-23 17:33:33 with the run folder, the version, the system and the account, 2 items: 2 done, Space freed 327.7 MB, the buttons Copy, Save as CSV and Open web page, and a table with Current user temp folder, done, 327.7 MB, 43 files, and Run dialog history, done, 1 keys/1 values; the log ends with the path of report.html, and the status line says Run finished](docs/images/window-run-report.png)

### Where an item works

The details of an item that works on folders or files list them under **Locations on this PC**, with any wildcards
resolved to the folders that exist. Each is a link that opens it in File Explorer: a folder opens, a file is shown
selected in its folder, and Empty your Recycle Bin opens the Recycle Bin. An item that works on more than 12 places
lists the first 12 and says so; What it does, further down, gives every path.

![The Fettle window with the current user temp folder item selected: beside its name in the tree, 3.46 GB; in its details, Space: 3.46 GB to free in 31588 files, as last measured, then Locations on this PC with the link C:\Users\ClaudeWin11\AppData\Local\Temp, the last measure, what it does and its source at Microsoft](docs/images/window-item.png)

### A dry run

**Analyze (dry run)** walks the selected items and changes nothing. Each item shows what a run would do, here how
many files and how much space, and the log underneath records every step. This window was elevated, so the items that need an
administrator are in it too; without elevation they are skipped and say so, and **Restart as administrator** appears.

![The Fettle window after Analyze on the Safe cleanup preset: each item of Temporary files shows its size and its result, the current user temp folder done, 31588 files, 3.46 GB, the Windows temp folder done, 8 files, 454 KB, Store app temporary data done, 17 files, 1.5 MB; the details say Last analyze; the log lists 12 items and 3.56 GB in total and the space by category; the status line names the report; and the bottom bar says At least 3.56 GB to free](docs/images/window-analyze.png)

### Settings and About

The options for a run sit in **Settings**, out of the way of the item list: the safety copies made before a run,
what to do with programs and files in use, the file age to keep, the scope of app removal, whether to measure space
when the window opens, the community rules, and the theme. The Settings button's tooltip lists the current choices.
**About** shows the version, the SHA-256 of the file to compare with `SHA256SUMS`, where Fettle keeps its files, the
everyday command lines and the licence, and copies it all for a bug report, with the profile paths written as
`%LOCALAPPDATA%` and `%USERPROFILE%`.

<p>
<img src="docs/images/settings.png" width="44%" alt="The Settings dialog in the Light theme: Safety copies before a run (restore point, registry backup, event log archive, all ticked), Programs and files in use (close running apps, ask programs holding files to close, and delete files still in use at the next restart, none ticked), Files and apps (keep files newer than 24 hours, remove apps for all users and new users, and Measure space when Fettle opens, ticked), Community rules (winapp2.ini) with its box not ticked, not downloaded yet, and Download latest, Appearance (theme Light), and OK and Cancel">
<img src="docs/images/about.png" width="54%" alt="The About Fettle dialog: the broom logo, version 1.14.1, Copyright 2026 TRUValue Information Security, the MIT licence, links to the project and its issues, and a text box with the catalog, the SHA-256, the folders written with %LOCALAPPDATA%, the settings file and the community rules file, PowerShell and Windows, the theme, the everyday command lines and the licence, with Copy and Close buttons">
</p>

### Themes

Nine themes, all with the same layout. Light, Sand and Ocean are light; Graphite, Midnight, Forest, Cyberpunk,
Starship and Phosphor are dark, with a dark title bar Fettle draws itself. By default Fettle follows Windows: Light
or Graphite as the Windows app mode is set, and the colours of the Windows contrast theme when one is on. Pick a
theme in Settings (it shows at once; Cancel puts the old one back) or start with `-Theme <name>`. In every theme,
text meets the WCAG 2.2 contrast of 4.5 to 1, and icons, outlines and the focus ring 3 to 1.

![The Fettle main window in each of the nine themes, in three rows: Light, Graphite and Sand; Ocean, Midnight and Forest; Cyberpunk, Starship and Phosphor. Each shows the same tree and details, with the current user temp folder item selected](docs/images/themes.png)

### Checking the PC first

`-Doctor` changes nothing on the PC; it only creates its run folder when that is missing, and deletes the test file and
the test registry key it makes. It checks the conditions behind Fettle's known problems and prints a fix for each
warning or failure. Here it was started from a terminal inside another packaged app, so it says that changes made from
there would not reach Windows, and where to start Fettle instead. It also found no restore point, and says how to turn
System Protection on.

![Windows PowerShell running Fettle.ps1 -Doctor: the catalog loads 476 items, Fettle's version and SHA-256, the Windows build, then a list of checks. One failed: changes made from here would not reach Windows, because Fettle was started from inside a packaged app; one is a warning: no restore points exist. Each has its fix](docs/images/doctor.png)

### What the catalog covers

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/catalog-dark.png">
  <img alt="Horizontal stacked bar chart of the 478 catalog items per category, split by risk. Totals: 39 safe, 279 low, 111 moderate, 49 high. The full numbers are in the table below." src="docs/images/catalog-light.png">
</picture>

<details>
<summary>The chart as a table</summary>

| Category | Safe | Low | Moderate | High | Total |
|---|---:|---:|---:|---:|---:|
| Debloat: Third-party & OEM | 0 | 39 | 47 | 16 | 102 |
| Debloat: Microsoft apps | 0 | 58 | 16 | 4 | 78 |
| Debloat: Ads, AI & telemetry | 0 | 67 | 4 | 0 | 71 |
| Browsers | 14 | 15 | 16 | 7 | 52 |
| Applications | 0 | 25 | 3 | 0 | 28 |
| Debloat: Optional features | 0 | 21 | 6 | 1 | 28 |
| System cleanup | 18 | 7 | 1 | 0 | 26 |
| Privacy: Explorer & shell | 0 | 18 | 3 | 1 | 22 |
| Storage & optimization | 1 | 4 | 8 | 6 | 19 |
| Repair & reset | 2 | 9 | 3 | 3 | 17 |
| Logs, dumps & diagnostics | 0 | 11 | 0 | 2 | 13 |
| Network | 3 | 1 | 3 | 5 | 12 |
| Windows Update & servicing | 1 | 4 | 0 | 2 | 7 |
| Wipe | 0 | 0 | 1 | 2 | 3 |
| **All** | **39** | **279** | **111** | **49** | **478** |

</details>

### The development checks

The four checks in `dev/` run without PowerShell. The image is their real output for 1.14.1, in Git Bash on the
Windows test PC; the table under [Development](#development) says what each one checks.

![Terminal output: SHA256SUMS OK; lint_catalog 0 errors with 894 of 894 reference cases passing; ps_static_check 0 errors; ps_audit 84 review notes and no errors; mutation_lint 282 of 282 planted bugs caught](docs/images/dev-checks.png)

## Quick start

**Requirements.** Windows PowerShell 5.1, which Windows 10 includes from version 1607 and Windows 11 includes.
Windows 7 SP1 and 8.1 need Windows Management Framework 5.1 installed first. Use the PowerShell that matches the OS
(64-bit on 64-bit Windows) in FullLanguage mode. Most system items need an elevated PowerShell; per-user items work
without one. Started from PowerShell 7, Fettle relaunches itself in Windows PowerShell 5.1 when it is installed.
Windows in S mode does not run PowerShell, so Fettle cannot start there; switching out of S mode is free and cannot be
undone.
Where Windows 11's Administrator protection is on, Windows elevates programs as a hidden account: run Fettle elevated
for system items, and once more without elevation for per-user items, which it skips under that account. Fettle keeps
its files in your own folder all the same; where it cannot, it says so and prints the command that copies the file to you.

**Start it from the Start menu, Explorer or Windows Terminal**, not from a terminal inside another app that is installed
as a package, such as one from the Microsoft Store. Windows can give the programs such an app starts a private copy of the
registry, and then nothing Fettle changes there reaches Windows. Fettle checks this, and refuses to run or to undo.

**The quickest way** is the one line under [Run it now](#run-it-now). That copy stays in `%LOCALAPPDATA%\Fettle`.
To run the doctor, or any step below, from it, give its full path:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$env:LOCALAPPDATA\Fettle\Fettle.ps1" -Doctor
```

The steps below do the same by hand, from a clone or a download.

**1. Get it.** Clone the repository, download `Fettle.ps1` and `SHA256SUMS`, or download a version's zip from
[Releases](https://github.com/Truvis/AIP-Fettle/releases), which holds both with the licence and the docs.

```powershell
git clone https://github.com/Truvis/AIP-Fettle.git
cd AIP-Fettle
```

**2. Check the file** on the machine that will run it, and compare the result with `SHA256SUMS`
(`Get-FileHash` prints upper case, the others lower case):

```powershell
# Windows (PowerShell)
(Get-FileHash .\Fettle.ps1 -Algorithm SHA256).Hash
```

```bash
# macOS: shasum -a 256 -c SHA256SUMS
# Linux:
sha256sum -c SHA256SUMS
```

**3. Unblock it and start with the doctor.** `Unblock-File` is needed once for a copy downloaded with a browser,
which carries the mark of the web; a `git clone` does not add it. `-ExecutionPolicy Bypass` on the command line
applies to that one PowerShell process and changes nothing else on the PC.

```powershell
Unblock-File .\Fettle.ps1
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\Fettle.ps1 -Doctor
```

**4. Follow a safe order**, each step only after the one before it came back clean:

1. `-Doctor` changes nothing on the PC. Fix every `fail` and read every `warn`.
2. `-SelfTest` exits 0 when every test passes and saves its output under `%LOCALAPPDATA%\Fettle\selftest`.
3. `-List`, then `-Analyze -Preset safe`, show what applies to this PC and what a run would do, without changing
   anything.
4. `-Run -Category 'System cleanup' -MaxRisk low`, one category at a time, in a virtual machine or after a backup;
   then read the run's `fettle.log`.
5. `-Restore <run folder>` once, to see the undo work before you need it.

**5. Open the window** by running it with no arguments. The Safe cleanup items are pre-selected.

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\Fettle.ps1
```

## Using the window

| Area | What it is for |
|---|---|
| **Header** | The logo, the version, the number of items and the Windows build, and the commands that are not about the selection: **Settings**, **Undo a run...** (`-Restore`), **Run folder** (every run's logs and backups), **Report a bug...** (`-BugReport`) and **About**. |
| **Banner** (only when needed) | Not elevated, elevated as another account, a managed PC, Windows without security updates or a pending restart. **Restart as administrator** relaunches Fettle elevated. |
| **Preset**, **Select preset** | Replaces the selection with a named preset (see the table below), within the **Max risk** limit. |
| **Filter** | Shows items whose name, id, group, category or description contains the text, with every match expanded. |
| **Max risk** | Hides items riskier than safe, low, moderate or high. |
| **Select all**, **Clear selection** | Select all selects every item the tree shows that applies to this PC, within Max risk and the filter; with Max risk at high it includes high-risk items. Clear selection selects nothing. The count beside them says how many are selected. |
| **Selection report**, **Run report** | Show in the right panel the report on the selected items, or on what the last run or dry run did (see Details). |
| **Show items that do not apply here** | Shows hidden items greyed out, each with the reason it does not apply. **Re-check this PC** runs detection again. |
| **Measure space** | A dry run of every item the tree shows that Fettle can measure (it deletes files), without changing the selection. The window does it by itself once it opens, unless Settings turned that off; the tree, the selection, the filter and the reports stay usable while it runs, and the status line starts with "Measuring space". Each section, category, group and item then shows how much it would free. Analyze updates the sizes of the items it measures, a run forgets the sizes of what it freed, and a new file age in Settings clears them. Its log and report go to a run folder ending in `-measure`, which `-BugReport` passes over. |
| **Tree** (left) | Sections, then category, then group, then item. **File cleanup** holds temp files, caches, logs, and the history Windows, browsers and apps keep; **OS cleanup** holds network and system repair, storage, and removing apps, features, services and startup entries; **Community rules**, when Settings shows them, holds the `winapp2.ini` rules by kind and app, with a long list split by first letter. Each item has its risk badge and its flags: `admin`, `irreversible`, `forensic`, `reboot`, `sign-out`. After Measure space or Analyze, each item shows beside its name how much it would free, and each section, category and group how much its measured items would. Section, category and group boxes select everything under them that applies here, within Max risk and the filter. Every box also works with the keyboard (space bar) and with a screen reader. |
| **Details** (right) | For an item: its description and notes, badges, the space it would free as last measured, **Locations on this PC** (the folders and files it works on, each a link that opens it in File Explorer), ATT&CK overlap, each action in plain words, its sources (or, for an item that no official page documents, what it rests on), and after a run its result and the fix for any known issue. For a section, category, group or letter group, and for the selection: a report of its items, how many apply and are selected, the space measured and not, and a table by size with each item's risk and whether it is selected; each name opens the item, which leads back. After a run, the report on what it did, item by item, with **Open web page**. **Copy** puts the report on the clipboard as tab-separated text, and **Save as CSV** writes it as a file (UTF-8, with cells that start like a formula quoted so a spreadsheet does not run them). The panel starts with the selection's report. |
| **Log** (under the tree) | The live log of the current analysis or run. |
| **Bottom bar** | The status and the progress of the current analysis or run; what the selection would free, as last measured ("At least" while some selected items are not measured or cannot be, such as Disk Cleanup and app removal); then **Analyze (dry run)**, a dry run; **Run selected**, the real run, which first lists what cannot be undone and asks; and **Cancel**, which stops after the current step. |
| **Settings** | The options for the next Analyze or Run: a restore point, the registry backup and the event log archive; closing running apps, asking programs that hold files to close, and deleting files still in use at the next restart (elevated only); the file age to keep, the scope of app removal, and whether to measure space when the window opens; whether to show the `winapp2.ini` community rules, with **Download latest**; and the theme. They start from the command line switches each time the window opens, and the Settings button's tooltip lists them. Only the theme, whether to show the community rules and whether to measure space when the window opens are remembered, in `%LOCALAPPDATA%\Fettle\settings.json`; the downloaded rules are `%LOCALAPPDATA%\Fettle\winapp2.ini`. |
| **About** | The version, the SHA-256 of `Fettle.ps1`, its folders, the settings file and the community rules file (downloaded or not), PowerShell and Windows, the theme, the everyday command lines, the copyright and the licence, with **Copy**. `-About` prints the same text. |

## Using the command line

Run any of these from the folder that holds `Fettle.ps1`, in an elevated Windows PowerShell for system items.
The help block at the top of the file documents every switch: `Get-Help .\Fettle.ps1 -Full`.

### Modes

| Switch | What it does | Changes the PC |
|---|---|:---:|
| *(none)* or `-Gui` | Opens the window with the Safe items pre-selected | When you click Run |
| `-List` | Lists the items that apply here and why the rest are hidden; add `-All` for every item | No |
| `-Analyze` | Dry run of the selection: what would be deleted or changed, and how much, with the space by category | No (writes only its own log and reports) |
| `-Run` | Runs the selection; asks for confirmation unless `-Force` | Yes |
| `-Restore <run folder>` | Undoes a run from its journal | Yes |
| `-Doctor` | Checks the PC for the conditions behind known problems, plus free space, startup apps, uptime and disk health, and prints each fix | No (it creates the run folder if missing, and deletes the test file and test registry key it makes) |
| `-SelfTest` | Runs the built-in tests; parts 1 to 6 also run under `pwsh` on macOS and Linux | No (temporary files and a throwaway HKCU key, both deleted; it creates `...\Fettle\runs` if missing, for the doctor's write check, and its log stays in `...\Fettle\selftest`) |
| `-RunReport` | Prints what the newest finished run or dry run did, with its web page and CSV file; `-RunFolder <folder>` names another run | No |
| `-BugReport` | Packages the newest run, redacted, with the doctor results and a `BUG.md` | No |
| `-ExportCatalog <file.csv>` | Writes every item to a CSV file | No |
| `-About` | Prints the version, the SHA-256 of the file, its folders, the everyday command lines and the licence, as the window's About box shows them | No |

### Choosing items

| Switch | Meaning |
|---|---|
| `-Preset <name>` | One of the presets below. `-Analyze` and `-Run` use `safe` when nothing else is selected. For the window, this and the switches below choose what is selected when it opens. |
| `-Category <names>` | Categories by name, wildcards allowed (`'Debloat*'`). |
| `-Include <ids>` | Item ids, wildcards allowed (`'browser.*.cache'`). |
| `-Exclude <ids>` | Ids to drop. An empty value or a pattern that matches nothing stops the run, because a typo would leave the item unprotected (patterns for the start-up items, `startup.`, `task.`, `appx.` and `winapp2.`, only warn). |
| `-MaxRisk <level>` | `safe`, `low`, `moderate` or `high` (the default). Applied last, so nothing riskier gets in. |

| Preset | Name | What it selects |
|---|---|---|
| `safe` | Safe cleanup | Pre-checked cleanup items only: regenerating caches and temp files. No apps removed, no settings changed. |
| `deep` | Deep cleanup | Safe cleanup plus servicing cleanup, shader caches, logs and Disk Cleanup extras. |
| `privacy` | Privacy sweep | Usage traces in Explorer, shell and browsers. Includes items that destroy forensic artifacts. |
| `debloat` | Debloat (recommended) | Pre-checked Microsoft consumer, retired and sponsored game apps, plus stopping sponsored reinstalls. |
| `network` | Network repair | DNS, ARP and NetBIOS caches plus Winsock and TCP/IP resets (reboot needed). |
| `repair` | System repair | DISM RestoreHealth, SFC, icon and font cache rebuilds, Store cache reset. |

### Run options

| Switch | Meaning |
|---|---|
| `-AgeHours <n>` | Keep files made or changed in the last this many hours (default 24). |
| `-AppxScope <scope>` | `CurrentUser`, `AllUsers` or `AllUsersAndNew` (default; also deprovisions for new accounts). |
| `-AcknowledgeForensic` | Allow items that destroy forensic artifacts. Without it they are skipped. |
| `-CloseApps` | Close running apps (browsers, Teams) that would block their items. |
| `-CloseLockingApps` | Ask programs holding files to close, delete the files, then reopen the programs. Nothing is forced. Does nothing in a dry run. |
| `-DeleteAtRestart` | Elevated only: queue files still in use for deletion at the next restart, only where only administrators can write. Does nothing in a dry run. |
| `-NoRestorePoint`, `-NoRegistryBackup`, `-NoEventLogArchive` | Skip the restore point, the registry export or the event log archive. Not recommended. |
| `-Winapp2 <path>` | Use this `winapp2.ini` for the community rules. With `-List`, `-Analyze` and `-Run` its rules are items in the categories `winapp2: Web browsers` to `winapp2: Other` (`-Category 'winapp2*'` selects them all); in the window it takes the place of the copy Settings downloads. |
| `-CatalogPath <path>` | Use a catalog JSON file instead of the embedded one (still bound by every guardrail). |
| `-LogRoot <folder>` | Where run folders go (default `%LOCALAPPDATA%\Fettle\runs`): a folder on a drive letter, not on a network path. |
| `-Force`, `-Quiet`, `-NoRelaunch` | Skip the confirmation, print less, stay in PowerShell 7. |
| `-Theme <name>` | The window only: `Auto` (follow Windows, the default), `Light`, `Graphite`, `Sand`, `Ocean`, `Midnight`, `Forest`, `Cyberpunk`, `Starship` or `Phosphor`. Without it the window uses the theme last picked in Settings. |

### Examples

```powershell
# What applies to this PC, debloat only, up to low risk
.\Fettle.ps1 -List -Category 'Debloat*' -MaxRisk low

# Dry run of the deep cleanup
.\Fettle.ps1 -Analyze -Preset deep

# Clean browser caches and temp folders, except the all-users temp item, without the prompt
.\Fettle.ps1 -Run -Include 'browser.*.cache','sys.temp.*' -Exclude 'sys.temp.allusers' -Force

# Deep cleanup; programs holding files are asked to close and reopened afterwards
.\Fettle.ps1 -Run -Preset deep -CloseLockingApps

# Clear event logs (forensic, so it needs the acknowledgement)
.\Fettle.ps1 -Run -Include 'log.eventlogs' -AcknowledgeForensic

# Undo a run
.\Fettle.ps1 -Restore "$env:LOCALAPPDATA\Fettle\runs\20261122-101500-run"
```

**Exit codes:** 0 success; 1 failed or partial items, a failed self-test, a failed `-Doctor` check or an unexpected
error; 2 usage or precondition error. PowerShell itself ends with 1 when it does not know a switch or refuses its value.
Started with `-Command` instead of `-File`, every code but 0 becomes 1.

**Files:** every run and analysis writes `fettle.log`, `report.json`, `report.html` and `report.csv` under
`%LOCALAPPDATA%\Fettle\runs\<timestamp>-<mode>`. A run also writes `journal.json` (empty when nothing was
journaled), the output of each Windows tool it starts (`proc\`) and the backups its items need: registry exports,
event log archives, the hosts file, Local Group Policy and moved shortcuts. `-Restore` writes `fettle.log` and the
output of the tools it starts in a `<timestamp>-restore` folder. Self-test logs go to `...\Fettle\selftest`, crash
logs to `...\Fettle\crash`, bug reports to `...\Fettle\bugreports`, and the reports `-RunReport` makes for older
runs to `...\Fettle\reports`. The window's Measure space, which also runs
when the window opens, writes its log and report to a `<timestamp>-measure` folder. The window keeps the theme,
whether the community rules are shown and whether to measure space when it opens in `...\Fettle\settings.json`, and
the downloaded rules in `...\Fettle\winapp2.ini`.

## How it keeps you safe

- **Dry run first.** `-Analyze`, or the window's Analyze button, changes nothing on the PC and reports counts and
  sizes; it writes only its own log and report.
- **Path guardrails.** No recursion at or above drive roots, Windows, Program Files, ProgramData, Users, profile
  roots or the user's document folders; system internals are off limits; links and junctions are never followed,
  and every delete goes through a handle that Windows has confirmed still points inside the folder being cleaned
  (if that helper cannot load, an elevated run skips folders that other accounts can write to).
- **Registry guardrails.** Every key is exported before it is deleted, and a failed export cancels the delete; a value
  deleted by name goes into the undo journal with its data. No item may
  write the values Windows uses to start programs or switch off UAC, Defender or PowerShell logging, nor touch certificates,
  scheduled tasks' own store or the journal's checksums.
- **Short lists for the rest.** The commands, services, Windows features and system folders an item may use are listed in
  `Fettle.ps1`; anything else is refused, also from a catalog you load yourself.
- **Undo journal.** Registry values and keys, service start types, scheduled tasks, the hosts file, the page file
  setting, Local Group Policy and a few more are journaled per run; `-Restore` replays them in reverse. An elevated
  run also keeps a protected copy of its journal that only administrators can change. Undoing an edit of an app's settings
  file or of the hosts file first keeps a copy of the file as it is now, so nothing you changed since is lost. **Deleted files, removed apps,
  app resets and a few repairs (the firewall, TCP/IP, Winsock and power plan resets among them) cannot be undone;** the
  question before a run names those you selected. A restore point is made first when a run changes settings or apps, unless one
  is under 24 hours old.
- **Forensic gate.** Items that destroy artifacts defenders rely on (event logs, prefetch, shellbags, the search
  index, shadow copies) are skipped unless you pass `-AcknowledgeForensic` or confirm in the window.
- **Elevation hygiene.** System tools come from System32 only, never from PATH; an elevated Fettle never runs a
  binary that non-administrators could change, keeps its run folder writable by administrators only, and does not
  follow a `%TEMP%` that points to a folder only administrators can clean.
- **Files in use.** Fettle names the programs that hold them and never closes handles inside another program.
  `-CloseLockingApps` asks those programs to close; `-DeleteAtRestart` (elevated) queues what is left for the next
  restart, only where nobody but administrators can change the file or a folder above it.

## For defenders and SOC teams

A cleanup tool does several things an intruder also does. Fettle is built so you can tell them apart.

- **Application log events.** An elevated run writes events under the source `Fettle` in the Application log:

  | Event ID | Meaning |
  |---:|---|
  | 1000 | A real run started |
  | 1001 | A real run finished, with its summary and run folder |
  | 1002 | An item flagged `forensic` or `security-control` ran (Warning), with its ATT&CK techniques |
  | 1003 | Programs were asked to close, or files were queued for deletion at restart |

- **ATT&CK mapping.** The 38 items that overlap with adversary behaviour carry their technique ids, shown in the
  window and written in event 1002: T1070 Indicator Removal (18 items), T1070.004 File Deletion (10), T1070.007
  Clear Network Connection History and Configurations (3), T1070.001 Clear Windows Event Logs (2), T1070.003 Clear Command History (1),
  T1490 Inhibit System Recovery (2), T1485 Data Destruction (2) and T1562.004 Disable or Modify System Firewall (1).
- **Archives before clearing.** Event logs are exported to `.evtx` in the run folder before they are cleared (unless
  turned off), and those archives are readable by administrators only.

## When something goes wrong

A failed, partial or skipped item that matches one of the 64 known issues gets a `fix:` line in the console, the
window, `fettle.log` and `report.json`. `-Doctor` checks the PC for those conditions before anything runs. An
unexpected error writes a crash log to `%LOCALAPPDATA%\Fettle\crash`.

`-BugReport` (or **Report a bug...** in the window) builds a folder and a zip under
`%LOCALAPPDATA%\Fettle\bugreports` with a `BUG.md` to fill in, the doctor results and redacted copies of the newest
run's files. Nothing is sent anywhere. The copy of the undo journal leaves out the data of the registry values
the run deleted. Read it all before you share it: the redaction of names, profile paths, SIDs and email addresses is best
effort.

## What is in this repository

| Path | What it is |
|---|---|
| `Fettle.ps1` | The tool (version 1.14.4): engine, window, catalog, known issues and self-test in one file |
| `REFERENCE.md` | The research behind every item, every known issue with its fix, and what changed in each version |
| `CHANGELOG.md` | A short summary of each version |
| `SHA256SUMS` | The SHA-256 of `Fettle.ps1`, to check a copy before running it |
| `dev/` | Development checks that run without PowerShell (Python 3, standard library only), and the end-to-end tests for Windows |
| `docs/images/` | The images in this README |

## Development

The checks in `dev/` need Python 3.7 or later and nothing else, and read `Fettle.ps1` from the folder above them.
Run them from the repository root (on Windows, use `python` and backslashes). GitHub runs them on every pull
request, with the self-test and the end-to-end tests on Windows Server 2022 and 2025
(`.github/workflows/checks.yml`):

```bash
python3 -I dev/lint_catalog.py
python3 -I dev/ps_static_check.py
python3 -I dev/ps_audit.py
python3 -I dev/mutation_lint.py
```

| Tool | What it does | Result for 1.14.4 |
|---|---|---|
| `lint_catalog.py` | Checks the catalog and the known-issues table against their schemas and the engine's rules, the numbers in this README against the catalog, and replays the shared test corpus through the Python reference | 0 errors, 0 warnings; 894/894 corpus cases pass |
| `ps_static_check.py` | Brackets, PowerShell 7-only syntax, undefined functions and variables, the control names of the window, Settings and About, the themes and the logo, and the embedded C# (with `FETTLE_EXTRACT_DIR` set, it writes the C# out for a compile test) | 0 errors |
| `ps_audit.py` | Whole-program audit: every call binds to its function's parameters, `-f` format strings, regex literals (`--json` writes them for `dotnet/RegexCheck.cs`), output that leaks into return values | 0 errors; 85 review notes on possible output leaks |
| `mutation_lint.py` | Plants 292 bugs, each in a copy of its own, and checks that the right check catches each (three to four minutes) | 292/292 caught |
| `e2e.ps1` | End-to-end tests: starts Fettle as a user does, plants data, runs items for real, reads the reports, undoes the run, and works the window. **It changes the machine it runs on**, so it stops without `-Disposable`; meant for the hosted runners | 192/192 checks pass on Windows Server 2022 and on 2025 |
| `winapp2_profile.py` | Shows what the winapp2 importer would accept, skip and refuse for a given `winapp2.ini` | |
| `theme_check.py` | The theme table: every colour pair that carries text or meaning against its WCAG 2.2 contrast in every theme, every colour used, no colour of its own in the window code. `ps_static_check.py` runs it | 0 findings |
| `logo.py` | Draws the logo: the outline and the icon in `Fettle.ps1` (`--write`) and `docs/images/logo.svg`. `ps_static_check.py` checks that `Fettle.ps1` holds what it draws | |
| `embed.py` | Extracts and replaces the JSON embedded in `Fettle.ps1` (catalog, test corpus, known issues) | |
| `package.py` | Builds a release from a commit into `dist/`: `Fettle-<version>.zip` with `Fettle.ps1`, `SHA256SUMS`, the licence and the docs, its SHA-256, the two files on their own, and the text of the release page from `CHANGELOG.md`. It refuses a commit whose `SHA256SUMS` does not match `Fettle.ps1`, or whose version is not the newest in `CHANGELOG.md` | |
| `fettle_ref.py`, `ps_tokens.py` | The Python reference implementation and the PowerShell tokenizer the other tools use | |
| `dotnet/` | Two optional .NET checks; the header of each file says how to build and run it | |

`-SelfTest` replays the same shared corpus against the PowerShell engine, so the Python reference and the engine are
held to the same answers. To change the catalog, extract it with `embed.py`, edit the JSON, put it back and run the
lint; `embed.py` keeps one entry per line, so a change shows up as a small diff.

`.gitattributes` stores `Fettle.ps1` byte for byte (CRLF line endings and a UTF-8 byte order mark), so Git does not
rewrite its line endings and the SHA-256 in `SHA256SUMS`, which Fettle also prints in `-Doctor` and bug reports,
stays valid. After you change `Fettle.ps1`, update `SHA256SUMS`.

**To publish a release**, merge the new version to `main`, wait for its checks to pass, then run this in an up-to-date
clone, with the version in place of `<version>` (it needs the GitHub CLI, signed in):

```bash
python3 -I dev/package.py
gh release create v<version> dist/Fettle-<version>.zip dist/Fettle-<version>.zip.sha256 dist/Fettle.ps1 dist/SHA256SUMS --target main --title "Fettle <version>" --notes-file dist/release-notes-<version>.md
```

## Limits and ideas

What is known to be missing or untested, so you can judge it, or help:

- **Tested on:** Windows 11 26H2, and Windows Server 2022 and 2025 for real runs with undo. On Windows 10 22H2 the
  self-test and a dry run of every item last ran for 1.13.1. For 1.14.2 and 1.14.4 the whole script was read for
  Windows 10 and held against Microsoft's pages and policy templates, and it ran on Windows Server 2022, which shares
  its code paths and fonts, but not on a Windows 10 PC (`REFERENCE.md` 9.29 and 9.31 list what is still to be tried
  there). Windows 7 SP1 and 8.1 were only
  read against the documentation. Reports from those are the most useful of all.
- **Not tried:** display scaling other than 100%, a second monitor, the Windows contrast themes and the speech of a
  screen reader with 1.14.1.
- **No item yet** for the history the redesigned Windows Search keeps, because the test PC does not have it, nor for
  the policy on image and text generation by apps in 26H2, because Microsoft has no page on it yet.
- **Widgets on Windows 11:** a driver of Windows lists the values behind Widgets and News and interests, so Windows
  may refuse those two items; this was not tried. Fettle would say so, with the fix.

An idea, a missing app or a wrong claim is welcome as an [issue](https://github.com/Truvis/AIP-Fettle/issues). An item
needs an official page that documents it, or a clear note on what it rests on. For a bug, attach what `-BugReport`
makes, after you have read it.

## About the screenshots

The image of a run's report is of 1.13.0, from the end-to-end test on a hosted Windows Server 2025 machine; that view
has not changed since. All others are of 1.14.1 on the Windows 11 test PC (Enterprise, build 26300), in Windows
PowerShell 5.1, elevated, at 100% display scaling, in the Light theme (`-Theme Light`) except the theme gallery, whose
nine views were started with `-Theme <name>`. Each is Fettle's own window only. Its run folders were sent outside the
user profile with `-LogRoot`, which is the path in the log; the About image was taken without it, so it shows the
default folder. The Community rules image was taken with `-Winapp2` and version 261121 of the rules, the others with
the rules hidden. The counts, sizes, paths and installed apps are that PC's; the total of items differs by a few
between images because the startup apps and tasks Fettle finds there changed in between. The `-Doctor` and
development-check images are the real console output of the same PC, drawn as images with the colours the console
prints. The catalog chart counts the embedded catalog.

## Third-party rules and licence

`winapp2.ini` is CC BY-SA 4.0 ([MoscaDotTo/Winapp2](https://github.com/MoscaDotTo/Winapp2)) and is not included in
Fettle. When you ask, Settings downloads the project's base file (`Non-CCleaner/Winapp2.ini`, which the project
offers to cleaners other than CCleaner, unchanged) from GitHub into `%LOCALAPPDATA%\Fettle\winapp2.ini`. That
download is the only network request Fettle makes. `-Winapp2` takes a copy of your own.

Fettle is released under the MIT licence; see [LICENSE](LICENSE).
