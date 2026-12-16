# Changelog

A short summary of each version. REFERENCE.md section 9 has the full account of each, with sources.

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
