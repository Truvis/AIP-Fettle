# Changelog

A short summary of each version. REFERENCE.md section 9 has the full account of each, with sources.

## 1.14.4

A second round for Windows 10: the points 1.14.2 left open, and a search for everything that is Windows 10's own.
Five researchers held the catalog against Microsoft's pages and against the Group Policy templates of all fourteen
Windows 10 releases. Nothing was found that fails, on 22H2, on 32-bit Windows 10 or on the long-term editions. On
Windows 11 every item, reason and text is as in 1.14.3; the catalog has two more items there, which it lists as not
for that Windows. (REFERENCE.md 9.31)

**Two items for Windows 10 alone**, neither pre-checked. "Turn off live tiles in the Windows 10 Start menu" (Pro,
Enterprise and Education, from 1803) and "Remove the Meet Now icon from the Windows 10 taskbar" (from 1903): Meet Now
started Skype calls, and Skype was retired in May 2025.

**No longer offered on Windows 10.** "Hide Copilot button and set legacy TurnOffWindowsCopilot": Microsoft replaced
Copilot in Windows with the Copilot app on Windows 10 in November 2024 and says the policy is not for that app. The
Copilot items under Debloat: Microsoft apps remove the app.

**Older Windows 10 releases are offered what they have.** Eleven Features on Demand start at the release Microsoft
gives for each (Steps Recorder, WordPad, PowerShell ISE, Windows Fax and Scan and Paint at 2004, for one), tailored
experiences at 1703, settings backup at 22H2. The CEIP policy and the web search policy, which the long-term releases
of 2016 and 2019 have in their own templates, are no longer hidden there.

**What Windows 10 is told.** Windows 10 Pro can be in the Extended Security Updates program for individuals, which
ends on October 12, 2027, or in the one for organizations, which ends on October 10, 2028; the Doctor and the notice
name both days, where they named only the later one. The settings backup policy says that on a Windows 10 PC nobody
manages it changes nothing, the suggestions item no longer names the Phone Link pane of Windows 11, and the fix for
an Explorer that did not restart says where Task Manager has "Run new task" there.

**Looked at and not added:** the Windows 10 Update Assistant, a block of the new Outlook, a pin against the Windows
11 upgrade, and switches for the end-of-support reminders. REFERENCE.md 9.31 says why for each.

**Also.** The README says that Windows in S mode cannot start Fettle, and its chart of the catalog is drawn again.
No Windows 10 PC was within reach: the changes ran in the self-test and on Windows Server 2022.

## 1.14.3

One fix, for a line that the review of 1.14.2 saw in passing and left alone because it is the same on Windows 11.
(REFERENCE.md 9.30)

**Analytic event logs are left alone by the handler itself.** "Clear event logs" leaves analytic and debug logs out.
Its own check compared a log's type with `Analytic`, and the name of that type in .NET is `Analytical`, so the check
only ever matched debug logs. The two event log items of the catalog cleared no analytic log all the same: asked for
every log, `Get-WinEvent` leaves both types out before the check is reached. The check is the only one for a log
that a catalog of your own (`-CatalogPath`) names in full under `only`; an analytic log named there was archived and
cleared, and is now left alone, as the handler's comment says. Nothing else changes, on any Windows.

**Checks.** The self-test runs the handler as a dry run over stand-ins for seven logs, with their types as text and
as .NET gives them, and fails with the old name put back. The lint holds the list of types against the four names
.NET has; three planted bugs, the old name among them, prove that it notices.

**Run on the runners only.** The self-test passed in Windows PowerShell 5.1 and PowerShell 7 on Windows Server 2022
and 2025, and in PowerShell 7 on Linux. No Windows 10 or 11 PC was within reach, and no test clears a real analytic
log.

## 1.14.2

A review for Windows 10 22H2. Six reviewers read the whole script and the catalog for what fails, is wrongly shown or
is wrongly worded there, and each point was held against a page of Microsoft's or traced in the code before anything
changed. Nothing was found that fails on Windows 10. Nothing changes on Windows 11: for every Windows 11 release and
edition, what applies, why not, and every text are the same as in 1.14.1. No item was added or removed.
(REFERENCE.md 9.29)

**What Windows 10 is offered.** "VBScript" and "WMIC command-line tool" are Features on Demand of Windows 11 only; on
Windows 10 they were listed until an Analyze found them missing, and are hidden there now. "Turn off cloud optimized
content" was hidden on Windows 10, whose policy templates have it since 20H2; Enterprise and Education are offered it
now. "News and interests" starts at Windows 10 1909, the first version with that feature, and "Reset Start menu layout"
at 1703, where Windows 10 began to keep the layout in the place the item clears.

**What Windows 10 is told.** The package Microsoft.ScreenSketch is Snip & Sketch on Windows 10, where Snipping Tool is
a program of its own that stays, and Microsoft.WindowsSoundRecorder is Voice Recorder. The two restore point items no
longer speak of point-in-time restore, which needs Windows 11 24H2. Task Manager's tab is called Startup there, and the
contrast theme a high contrast theme. An item can now carry other texts for a Windows below a build (`textBelow`).

**Fixed for Windows 10.** After a reset of the notification area icons, the Start layout or another setting that
Explorer keeps in the registry, Explorer is stopped once more below Windows 11, so that the copy Windows had started
again in the meantime cannot write the old state back. Once Extended Security Updates have ended, the notice names
their last day too, and no longer says a PC that was enrolled had no updates since October 14, 2025. On Windows 10
1507 and 1511 a system app is recognised by its folder.

**Not done on a Windows 10 PC.** None was within reach: the changes ran in the self-test and on Windows Server 2022.

## 1.14.1

A second review of the whole script, made as if everything in it were wrong: every function was read again, tried or
traced, and every claim held against a source. Of the new tests, at least 49 fail against 1.14.0. Two more reviewers
then tried to break the changes themselves. (REFERENCE.md 9.28)

**Data that was lost or could be.** "Upgrade Discarded Files" can hold your own files; it is high risk now and no longer in
the Deep cleanup preset. The internet cache items keep attachments opened from classic Outlook, and the item for the new
Teams keeps your meeting backgrounds. Community rules that delete saved passwords, history or cookies came in as low
risk; now they are high risk and say what is lost. A community rule that names no file no longer means every file, and a
rule with an exclusion Fettle cannot read is left out.

**Changes that went nowhere.** Started from a terminal inside another packaged app, Fettle reported settings as changed
that Windows never saw. It checks this first now and refuses to run or to undo.

**Safer undo.** Undoing an edit of an app's settings file keeps a copy of what you changed since, and so does
undoing an edit of the hosts file. Ctrl+C in the middle of an item no longer loses the undo of what was done. The items
an undo cannot bring back are named before the run.

**Security.** More registry values that start programs or switch off a protection are refused. A folder made by another
account is not trusted, whatever its permissions say. A bug report no longer holds the data of deleted registry values,
and finds account names in more places. Windows Installer is only given a product code or a package that only
administrators can change.

**PowerShell 7.** Features, capabilities and apps for new accounts are read through Windows PowerShell, which takes
seconds; the packaged PowerShell 7 needed over two minutes and then failed. Clipboard history is cleared, and short
paths work in `-LogRoot`.

**New items.** Twelve policies, none pre-checked: search in cloud content, Windows tips, more of Spotlight, Microsoft
account content, Get Started, app usage tracing, inking and typing data, feedback, the advertising ID for all accounts,
diagnostic logs and dumps, settings backup for work accounts, and Microsoft's own way to keep News, Weather and Solitaire
off a PC.

**Windows releases.** Fettle says so when the Windows it runs on gets no more security updates, by release and edition,
for Windows 10 and 11 too. Extended Security Updates end a year earlier for Windows 10 Home than for other editions. On
Windows 7 and 8.1 the window's buttons have signs those versions can draw.

**Command line.** A switch given an empty value, a switch the mode does not use and a `-LogRoot` that cannot be used end
with exit code 2 and a reason. A dry run says which items a run would skip. `-CloseLockingApps` and `-DeleteAtRestart` are
accepted with `-Analyze`.

**Faster.** Importing the community rules takes about a third less time in 5.1, checking them 40% less, and the window
redraws the list with them in an eighth of a second, where it took almost a whole one.

## 1.14.0

A review of the whole script on Windows 11 26H2, with the catalog held against what Microsoft, Google and Mozilla
document today. Nine items are new, none of them pre-checked. (REFERENCE.md 9.27)

**Items that did harm or were wrong.** "Microsoft 365 Copilot (Office hub)" was pre-checked; from version 150 on that
package belongs to the Copilot desktop app, and removing it hid Copilot and left it installed. Fettle removes older
versions only, and no longer by default. "OneNote for Windows 10" was pre-checked too, although notes that never synced go
with it. Print 3D and Mobile Plans, both retired, are no longer pre-checked. The Recall item is not offered on Home,
where Windows ignores it.

**New items.** Uninstall the Copilot desktop app, and stop Edge Update installing it. Gemini, AI Mode and Help me write in
Chrome. Chrome's promotions and running in the background. Firefox's sponsored content, and its telemetry and studies.
Microsoft account notifications, third-party suggestions in Spotlight, and web results in Search by policy. Three Edge items
set more values, and startup apps installed from the Store are listed with the others.

**Safer.** Every drive root is protected, also of drives Fettle does not know. A file changed since the check is not
deleted. More registry values that start programs or switch off logging are refused. Elevated, backups and logs are written
so that no other program can change them, and nothing is made through a link or on a network path before it is refused.
`-Include` with an empty list stops, where it used to clean the Safe preset.

**Fixed.** Paths over 260 characters are cleaned in Windows PowerShell 5.1. A service that does not stop no longer hangs a
run. The BitLocker wipe is done when Windows is, not when it starts. A program whose uninstaller returns a code of its own
counts as removed when it is gone. When Windows cannot list the apps it gives new accounts, Fettle says so. "Reset Windows
Update components" also clears the download queue where Windows 10 and 11 keep it. Clipboard history is
cleared from PowerShell 7 too. Encrypted sessions, shared dictionaries and GPU caches of Edge and Chrome were missed, and
so were Firefox profiles that profiles.ini no longer names.

**The window.** Re-check this PC finds new startup apps, tasks and apps. Text on a selected row is readable in the contrast
theme, reports open at the top, errors in Settings stay in view, and an unexpected error is shown and does not close the
window. After Cancel the status says how far the run came. Closing the window while Settings or About was open left Fettle
running without one, and closing it at the second question of a run started that run; now both close, and nothing runs.

## 1.13.4

"Rebuild font cache" failed now and then, with "stop failed", when Windows started the font cache service again right
after Fettle stopped it. Nothing was damaged, and running it again worked. Fettle now stops such a service again, up to
five times, before it gives up, and then says why. The same goes for the other items that stop a service, and for "Reset
Windows Update components" and its undo. (REFERENCE.md 9.26)

## 1.13.3

Run as administrator, Fettle can be another account than yours: where Windows 11's Administrator protection is on, Windows
elevates programs as a hidden one with a folder of its own. A bug report made that way could not be found afterwards.

Fettle now says when a file it wrote is out of your reach, beside its path, with the command that copies it to where you
can open it: for bug reports, run reports, self-test and crash logs, on the command line and in the window. `-Doctor`,
the bug report and About say which account Fettle runs as, where its files are, and whether Administrator protection is
on. Save as CSV starts in your own Documents folder. A new end-to-end test runs Fettle as a second administrator, with a
folder of its own and with one that leads to the signed-in user's. (REFERENCE.md 9.25)

## 1.13.2

A full second review, with two fresh pairs of eyes and end-to-end tests that now run every switch, nearly every handler
and every button of the window for real, on Windows Server 2022 and 2025. No item was added or removed.

**Two items that did harm.** "Debloat: Microsoft apps" offered the shared runtime packages of the Windows App SDK as
apps to remove; other apps need them, so they are protected now. "Dev Home" was selected by the Debloat preset, but the
Store delivers Windows Advanced Settings under that package name today; the item has its new name and is no longer
selected by itself.

**Fixed.** Undo of "Reset Windows Update components" failed every time, because Windows makes the folders again at once.
Items that set diagnostic data to Required turned it back on where it was off. A desktop program counted as uninstalled
when its uninstaller had only started or was cancelled, and a Disk Cleanup item as done when Windows does not let it be
used. Clearing the clipboard, Wi-Fi profiles and System File Checker could fail and say done. Re-check this PC did not
see an app that was put back after Fettle removed it. The BitLocker wipe left no USB stick out. After an upgrade on a PC
with Thai settings, old runs stayed the newest.

**Reports.** The page, the file and the window say why an item failed or finished partly. Totals take a file once
whatever counted it: items, community rules, or two lines of one rule. The window's report follows a new Analyze.

**Security.** Under Turkish or Thai settings, some values the registry rules protect could be written by a catalog you
load yourself. The enterprise certificate store is protected too. Run as administrator, Fettle no longer cleans in the
profile of another account when `%TEMP%` or Firefox's list of profiles points there.

**The Edge items** now say what Edge ignores when you are signed in with a personal Microsoft account: most of the
policies on ads and AI. (REFERENCE.md 9.24)

## 1.13.1

The first fixes from runs on real desktops, Windows 10 22H2 and Windows 11 26H2, where the self-test passes and a dry run
of every item fails on none. No item was added or removed.

**Fixed.** Dry runs, Measure space and the window's totals counted some files twice: your own Recycle Bin and temp folder
again as part of those of all users, and Quick Access as part of the jump lists. On one PC a dry run of everything said
26 GB for 15. Each item still shows its own size, a report says which item is also counted in another, and every total
takes the files once. What a real run freed was always right.

**Reports that say more.** An item that was denied access names the first three places, not only how many. The table in a
bug report starts with what failed or finished partly, and sums up in one row the items skipped for want of administrator
rights, which filled it before. A crash log from another version of Fettle says so. (REFERENCE.md 9.23)

## 1.13.0

A second review of the whole script, and the first version tested on real Windows machines as administrator: every
pull request now runs the self-test and end-to-end tests on Windows Server 2022 and 2025. No item was added or removed.

**New: a report on every run.** Each run and dry run saves `report.html`, one page to keep, print or send, and
`report.csv`, in its run folder. After a run the window says what it did: the space freed, and each item with its
result, what it changed and the fix for a known problem. The new Run report button brings the newest one back, also
after Fettle was closed, and `-RunReport` prints it on the command line.

**Fixed.** Emptying the Recycle Bin and the certificate cache was reported as failed after both were emptied. A file
unpacked into a temp folder a minute ago was deleted when it carried an old date; Fettle now keeps files made in the
last day too. A folder whose name ends in a space or dots could make a cleanup go round for ever. Dates in
log and folder names followed the PC's calendar and time format, such as the year 2569 under Thai settings. Undo lost
a registry value of a type Windows has no name for. An item stopped by Cancel could say "failed". Bug reports left a SID
in the names of Edge's and Google's updater tasks, and email addresses with letters such as ü. Restart as administrator
now keeps what the command line had selected.

**Security.** The services, Windows features and system folders an item may touch are short lists in the script, also
for a catalog you load yourself. No item may write uninstall commands, certificates, the scheduled tasks' own store,
service groups or the checksums of Fettle's journal. Elevated, Fettle no longer follows a `%TEMP%` that points to a
folder only administrators can clean, opens web links through Explorer instead of starting the browser as administrator,
and replaces its settings file instead of writing through whatever has its name. (REFERENCE.md 9.22)

## 1.12.0

A review of the whole script, for speed, bugs and security. No item was added or removed. On the test PC a dry run
of all 109 items Fettle can measure takes 5.7 seconds instead of 27, and loading the lists and checking the PC
takes about 3.5 instead of 12; the results are the same, item by item.

**Fixed.** Disabling a startup app failed every time. Undo restored binary and multi-string registry values wrongly
or not at all. Working shortcuts to files with, for example, Japanese or Greek names were judged broken and moved
away. Fettle stopped when it ran a Windows tool under some regional formats, such as English (Sweden). A tool that
finished very quickly could be reported as failed. A service stopped for an item stayed stopped when a second one
would not stop, and services of other signed-in users were stopped too. Clearing Firefox site storage also deleted
the settings of extensions. The profile folders of newer Opera versions were passed over. An item stopped by Cancel
now says so instead of "done". Where Windows 11's Administrator protection is on, Fettle could not run as
administrator with its default folder; now it can, and you can read the reports of such runs.

**Security.** The rules on registry keys no item may change could be passed with a doubled backslash, or through
other names of the same key. Run as administrator, Fettle now loads PowerShell modules only from Windows' own
folders, refuses uninstall commands that have a Windows tool run a file other accounts can change, leaves linked
files out of bug reports, and does not write its settings or winapp2.ini through a link. An undo by another
administrator leaves the first user's settings alone. A link in a loaded catalog opens only when it is a web
address.

**The window.** Cancel during "Checking what is installed" now stops the run, and an undo is no longer cut short.
The run confirmation names what loses data first and counts selected items the list does not show. Restart as
administrator keeps the options from Settings. The windows fit small screens. Space ticks a row, and rows have
names for screen readers. -Preset, -Category, -Include, -Exclude and -MaxRisk choose what is selected when the
window opens. Measure space keeps its newest five run folders. (REFERENCE.md 9.21)

## 1.11.0

Every item in the window's list shows beside its name how much disk space it would free, as the sections,
categories and groups already did. The window measures this by itself once it opens, a dry run that changes
nothing; on the test PC it measured 53 items in about 20 seconds, and the list, the selection, the filter and the
reports stay usable meanwhile. A new Settings box, Measure space when Fettle opens, turns that off and is
remembered. A measure's run folder ends in `-measure`, so `-BugReport` still picks the last real run, and the rows it
measured keep their usual status instead of "done". The right panel now reports on whatever is clicked: a section,
category or group lists its items with their space, risk and whether each is selected, largest first, under a
summary of how many apply and what they would free; a new Selection report button does the same for the
selection, and the panel starts with it. Copy puts a report on the clipboard as tab-separated text, and Save as CSV
writes it to a file, with cells that start like a formula quoted. An item's details give its space and a new
Locations on this PC list: the folders and files it works on, each a link that opens it in File Explorer. Closing
the window during a run now closes it once the current step ends, as the status line said it would. During a
measure, Analyze or run, the window now also reacts between the folders a wildcard leads to: Store app temporary
data, 88 mostly empty folders on the test PC, held it still for 14 seconds. (REFERENCE.md 9.20)

## 1.10.1

Items and known issues link only official pages: Microsoft's documentation, the maker's own pages for the app or
device an item is about, and MITRE ATT&CK. Links to other cleaners (BleachBit, Win11Debloat), code repositories,
forums, Microsoft Q&A answers, blogs and news sites are gone: 382 of the catalog's 840 links. The 168 items left
without a link were researched in their makers' documentation, and 139 of them now link an official page that was
fetched and checked against the item. The catalog has 646 links, on 426 of its 455 items. The 29 items that no
official page documents work as before; the details pane says so under Sources, and what the item rests on instead.
Evidence ratings are unchanged. Three known issues swapped a forum or blog link for a Microsoft page, and the notes
on the Store reset and Norton items were corrected. The lint refuses a link that is not official, and accepts an
item with none. (REFERENCE.md 9.19)

## 1.10.0

The window shows how much disk space each part of the list would free, and what the selection would free. A new
**Measure space** button, beside Re-check this PC, dry-runs every item the list shows that Fettle can measure,
without changing the selection; each section, category and group then shows its size. On the test PC it measured
53 items in about 22 seconds. The bottom bar shows the selection's total beside Analyze, as "At least" while a
selected item is not measured or cannot be measured beforehand: Disk Cleanup, and removing apps, Windows features
and shadow copies, free space that is counted only when they run. Analyze updates the sizes of what it measured, a
run forgets the sizes of what it freed, and a new file age in Settings clears them all. The run confirmation gives
the total. `-Analyze` and `-Run` log the space by category, and `report.json` gains `categories`, the items and bytes
of each. (REFERENCE.md 9.18)

## 1.9.0

The window's tree has two sections at the top: File cleanup (temp files, caches, logs, and the history Windows,
browsers and apps keep) and OS cleanup (network and system repair, storage, and removing apps, features, services
and startup entries). A section's box selects everything under it that applies here, and a new Select all button
selects every item shown, within Max risk and the filter. The catalog's new `sections` list says which categories
each section holds, and the lint checks that every category sits in exactly one. The README starts with a one-line
command that downloads Fettle, checks it against `SHA256SUMS` and starts it. (REFERENCE.md 9.17)

The window has a logo, nine themes and an About box, and its bottom bar holds only the status, progress, Analyze,
Run selected and Cancel. The run options moved to a Settings dialog, which also picks the theme; the theme is
remembered, in `%LOCALAPPDATA%\Fettle\settings.json`. The themes are Palisade's: Light, Sand and Ocean, and the dark
Graphite, Midnight, Forest, Cyberpunk, Starship and Phosphor with a title bar Fettle draws itself; by default Fettle
follows the Windows app mode and contrast theme. New switches: `-Theme` for the window, and `-About`, which prints
the About text. A new check, `dev/theme_check.py`, holds every colour pair to its WCAG 2.2 contrast in every theme,
and `dev/logo.py` draws the logo. `Get-Help .\Fettle.ps1` shows the help again: the `#Requires` line straight above it
made PowerShell ignore the whole block. (REFERENCE.md 9.17)

Settings can download the community `winapp2.ini` (the winapp2 project's base file, CC BY-SA 4.0) into
`%LOCALAPPDATA%\Fettle` and show its 4,068 rules in a third section, Community rules, by kind (Web browsers,
Applications, Internet, Multimedia, Utilities, Games, Windows) and then by app, with a long list split by first
letter. Only the rules for apps found on this PC are listed; Show items that do not apply here lists them all. The
download is checked whole before it replaces the copy Fettle has; it is the only network request Fettle makes, and a
new static rule (N1) keeps it that way. Whether the rules are shown is remembered with the theme. The tree builds a
branch when it opens. The winapp2 categories are now `winapp2: <kind>`, so `-Category 'winapp2*'` selects them all.
With today's `winapp2.ini`, `-Winapp2` took three minutes to import and then crashed on a rule with `|` in a path,
in 1.8.3 too; the import now takes about 8 seconds, and checking which rules apply about 5. A winapp2 rule that
deletes Office's unsaved files and AutoRecover copies is now marked high risk and loses data. `dev/package.py` builds
the release zip from a commit. (REFERENCE.md 9.17)

## 1.8.3

App history checked against real apps: 15 were installed on the test PC and used until they wrote their history,
and Fettle cleared it. Fixes from that: `app.audacity.history` covers Audacity 4 (its `recent_files.json` and the
folder it last saved a project to); WinRAR's last folder, IrfanView's Open dialog folder and the playlist MPC-HC and
MPC-BE reopen at start are removed too. A history section that Total Commander moves to another file gets its own
fix note (`app-file-history-elsewhere`) instead of a suggestion to file a bug report. Item notes name the version
each app was checked on. (REFERENCE.md 9.16)

## 1.8.2

The window's checkboxes work with a screen reader. "Show items that do not apply here" and the tree's boxes acted
on `Click`, which a UI Automation toggle does not raise, so toggled that way they changed and nothing else did. They
now act on `Checked` and `Unchecked`, and the tree's own updates to its boxes are ignored. A new static rule (P4)
refuses a `Click` handler on a checkbox, and `-SelfTest` toggles tree boxes through UI Automation. (REFERENCE.md
9.15)

## 1.8.1

The window opens. From 1.5.2 to 1.8.0 it stopped with a cast error before it showed, because it stored its state
in `$script:Gui`, which is the script's `-Gui` switch. Its state now has a name of its own, and a new static rule
(P3) refuses any assignment to a script parameter through `$script:`. The README's window images are now captures
on Windows, joined by the app history view, a dry run and the `-Doctor` output, and its warning is gone.
(REFERENCE.md 9.14)

## 1.8.0

App history, phase 2. Nine new items, all off by default, clear the history that VLC, Notepad++, LibreOffice,
Audacity, IrfanView, XnView MP, Total Commander, HandBrake and the Windows 11 Notepad app keep inside their own
settings files; GIMP's item now also clears its Document History, and WinSCP's covers its INI mode. Four new action
types (`inisection`, `xmlnode`, `jsonkey`, `apphive`) edit such a file in place: only while its app is closed, only
when the file reads exactly as expected, holding the file alone from read to write, with a backup and an undo
journal entry first and a read-back check after. `-Analyze` reports counts, never the entries. Two new known issues,
`app-file-in-use` and `app-file-left`, explain a file held open or refused. The catalog has 455 items in 14
categories and the table 62 known issues. The self-test runs every in-place edit against fixtures, in each encoding
Fettle accepts and in a real app hive, and undoes it. Paint's recent list stays out of reach. (REFERENCE.md 9.13)

## 1.7.0

App history, phase 1. Eleven new items, all off by default, clear the history lists that 7-Zip, WinRAR, PuTTY,
WinSCP, FileZilla, Everything, MPC-HC, MPC-BE, GIMP, the JetBrains IDEs and Adobe Acrobat keep, and leave their
settings, favorites and saved sessions alone; each app has its own group. A new item field, `closePolicy`, makes
Fettle wait until the user closes such an app instead of closing it, even with `-CloseApps`. A rule imported with
`-Winapp2` that would also delete unsaved work, bookmarks or an app's library (Notepad tabs, Snipping Tool captures,
Notepad++ and Sublime Text sessions and backups, Visual Studio AutoRecover, mRemoteNG connection backups,
Everything bookmarks, VS Code backups and state, the Media Player and Photos databases, XnView MP's catalog, OBS
sign-ins, foobar2000's profile, LibreOffice backups) is marked high risk and "loses data", so the run confirmation
names it; a rule not marked is refused them, and the new known issue `winapp2-app-data` explains that. The
console's run prompt now also names items that lose data or cannot be undone. The catalog has 446 items in 14 categories and the
table 60 known issues. The self-test runs every new item against fixtures. Two research notes in `docs/research`
say where 39 apps keep their history; apps that need in-place file edits, such as VLC and Notepad++, come in phase
2. (REFERENCE.md 9.12)

## 1.6.0

Fettle cleans, resets and debloats; it no longer hardens Windows. The `Security: hardening` category and its 12
items, the `hardening` preset, and `-Doctor`'s security posture and persistence checks with their 13 known issues
are gone; `-Preset hardening` now stops with exit code 2. The catalog has 435 items in 14 categories and the table
59 known issues. The registry deny list still refuses any value that weakens security, `-Doctor` still names the
antivirus, and `-Restore` still undoes a 1.4 to 1.5.3 run that applied a hardening item. 1.5.3's `-Doctor` and
`-BugReport` have now run on Windows: the bug report's redaction held, and under PowerShell 7.7 with `-NoRelaunch`
the restore point query is refused (W8). (REFERENCE.md 9.10 and 9.11)

## 1.5.3

The first version that works on Windows. On a Windows 11 PC, 1.5.2's `-SelfTest` and `-Analyze` stopped with
"Argument types do not match": `@()` over a `List[object]` made with `New-Object` throws in Windows PowerShell
5.1.26100 and PowerShell 7.7, and the catalog's item list is one. The 58 lists of objects are now made with
`[System.Collections.Generic.List[object]]::new()`, the same type without the PSObject wrapper that triggers it.
Static rule P1 refuses `New-Object` for such a list and the other ways found to wrap one again; rule P2 refuses a
handler that starts a program before it checks `-Analyze`. `-Analyze` on the WMI repository item no longer runs
`winmgmt /verifyrepository`, and in a run a verify that timed out or was cancelled no longer leads to a salvage.
Under PowerShell 7.7 with `-NoRelaunch`, `Get-WindowsCapability` fails there with "Class not registered"; the
Features on Demand items now fail with that reason and the fix from a new known issue, `dism-module` (run in
Windows PowerShell 5.1), where 1.5.2 said they needed elevation. The help and README now say what `-Analyze` and
`-SelfTest` leave on disk. On that PC, `-SelfTest` passes under Windows PowerShell 5.1 and PowerShell 7.7, and
`-Analyze` of every item runs cleanly under 5.1. `-Run`, `-Restore` and the window have not run on Windows yet.
(REFERENCE.md 9.10)

## 1.5.2

Comments only; the version string is the one code literal that changed. A file map at the top of `Fettle.ps1`,
a comment on every function (what it does, why, its inputs and outputs, what it changes, and the Python mirror
and test cases that hold it to account), step comments in long functions, and comments in the embedded C#, the
window layout and above each embedded JSON block. The dev tools gained docstrings. With comments removed, the
code is identical to 1.5.1 token for token. Writing the comments turned up five gaps, N1 to N5, which are listed
in REFERENCE.md section 9.9 and not yet fixed. (REFERENCE.md 9.9)

## 1.5.1

Every feature and function checked without running PowerShell: a tokenizer and whole-program audit that check
every call against its function's parameters, every `-f` format string and every regex, plus a review against
what Windows changed since mid-2026. Fixed the five findings: category names that contain a comma, selectors
that match nothing (an unmatched `-Exclude` now stops the run before anything happens), the Windows version
`sto.reserved` starts at, the Secure Boot certificate wording in `-Doctor`, and one unused function.
(REFERENCE.md 9.8)

## 1.5

Files in use: Fettle names the programs holding a file (Restart Manager), can ask them to close
(`-CloseLockingApps`) and reopen them afterwards, and can queue what is left for deletion at the next restart
(`-DeleteAtRestart`) where only administrators can change the file. (REFERENCE.md 9.7)

## 1.4

A security review of every code path that runs with administrator rights, of catalogs loaded with
`-CatalogPath` and of the undo journal. Its six fixes: deletes checked through handles (SafeFs) instead of by path
in folders other accounts can write to, a protected copy of an elevated run's journal, event log archives for
administrators only, limits on what an outside catalog can run and write, a real check for folders other
accounts can write to, and a run folder that cannot be renamed under Fettle. Also faster file handling, new
off-by-default items (developer caches, Storage Sense by policy) and `-Doctor` performance checks.
(REFERENCE.md 9.6)

## 1.3

What you see when something fails: a table of 71 known issues with causes, fixes and sources, matched against
every failed, partial or skipped item; `-Doctor`; crash logs; and `-BugReport`. (REFERENCE.md 9.5)

## 1.2

Windows 7 SP1 and 8.1 support, item by item, once each item's mechanism was checked there. (REFERENCE.md 9.4)

## Earlier

Two catalog reviews against other cleaners and Microsoft's own guidance, relevance (showing only what applies
to the PC), and the rename from Scour to Fettle with everything in one file. (REFERENCE.md 9.1 to 9.3)
