# Development and testing: bringing Palisade's rigor to Fettle

Research note for Fettle 1.5.2, written 2026-12-14 on the Windows 11 test PC. Revised the same day after an adversarial review: counts corrected, unsafe advice narrowed, test-safety rules added, and the open loader question measured inside Pester.

Fettle and Palisade are two different tools. Fettle cleans: caches, temp files, leftovers, debloat. Palisade hardens security settings. This note ports how Palisade is built, checked, tested and released. It does not port what Palisade does. Nothing here proposes security settings, hardening, posture scores or monitoring for Fettle.

## Summary

- **No PowerShell had run Fettle before.** Fettle 1.5.2's own help says so (`Fettle.ps1` line 289). This research did the first read-only runs on Windows:
  - The real PowerShell parser reads the file with 0 errors in 5.1 and in 7.7.1.
  - An AST loader defined 294 engine functions without running the host checks or the entry point. It must also set what the shipped file sets outside the loaded statements: `$ErrorActionPreference = 'Stop'` (line 375) and `Set-StrictMode -Off` (line 472). Without that, Pester runs the engine under `Continue`, and error handling differs from production [MEASURED: test PC, build 26300, Pester 5.9.2 in both hosts].
  - 79 pure corpus cases passed in both hosts, in a plain child process and inside Pester 5.9.2.
  - The four Python dev checks ran on Windows for the first time. Lint, static check and audit pass. The mutation suite kills 204 of 205 mutants. The survivor, `lm_literal_case_sensitive`, survives only because NTFS is case-insensitive: the suite had been validated only on a case-sensitive file system [MEASURED: test PC, build 26300, `dev/mutation_lint.py`, two runs]. README's "205 of 205" (line 136) holds only off Windows.
- **Five things give Palisade its rigor, and Fettle has them thinly or not at all:**
  1. A build that assembles `src/` into one shipped file and refuses to ship when any check fails.
  2. Checks against real API tables (cmdlets, .NET, WPF), not only against patterns.
  3. Labelled corpora that a Python harness and Pester both replay against the real engine, loaded through an `-EngineOnly` boundary.
  4. VM runs with checkpoints and compare tools, recorded per release in `docs/REVIEW.md`.
  5. A two-machine pull-request workflow.
- **Split Fettle.ps1 into `src/`** along its existing regions: the 20 second-level regions inside `#region Engine` and the 5 other top-level regions (41 `#region` markers in all, 6 of them top level). A stdlib-only `dev/build.py` writes one `Fettle.ps1` with the same bytes rules as today: UTF-8 BOM, ASCII, CRLF, SHA256SUMS in LF. The first split must reproduce 1.5.2 byte for byte. Fettle needs no compact build and no tree-sitter.
- **Port order:**
  1. A real-parser check in both hosts, plus a PowerShell 2.0 parse check in a VM (Fettle must stay parseable by 2.0 so `#Requires -Version 5.1` can speak to Windows 7 users).
  2. Pester corpus replay.
  3. The mutation-suite fix.
  4. A CIM timeout rule for reads only: 22 CIM calls, none with `-OperationTimeoutSec` [MEASURED: AST scan]. The 18 reads (17 `Get-CimInstance` and the `GetOwnerSid` method) get a timeout. The 4 writes (restore point, page file twice, shadow copies) get none, because a client-side timeout can report failure for a change that completed.
  5. The Palisade `psbugs` rules that `ps_audit.py` lacks.
  6. A cmdlet table generated from `Get-Command`, with parameter types. A measured 5.1 type error shows why a names-only table is not enough. Splatted calls must be resolved too.
  7. A doc check.

  The XAML, theme and binding checks wait until the themes and the About box land.
- **Pester: target 5.x** (`ModuleVersion 5.5.0`, `MaximumVersion 5.999.999`), written so it also runs on Pester 6. Do not target 3.4.0. 3.4.0 is the inbox version, has no `TestRegistry` and uses the old `Should` syntax. Pester 5.9.2 is installed for both hosts on the test PC [MEASURED].
- **Test deletion in layers of containment:**
  1. Pure corpus.
  2. Fixture trees in `TestDrive`, with canary files.
  3. A throwaway HKCU key, plus private application hives loaded with `RegLoadAppKey` [MEASURED: 88 ms; no key appears under HKU or HKLM].
  4. A VHDX test volume inside a VM.
  5. A VM snapshot.

  Windows Sandbox and Hyper-V cannot run on this PC. The blocker is the CPU, not the disabled features: the QEMU guest reports no VMX and no SLAT (`Win32_Processor`), and the hypervisor failed to launch 4 times [MEASURED: System log, event 41]. Use snapshots on the QEMU host instead.
- **Test safety rules that the first draft missed** (5.3, 5.4):
  - Fixture roots never sit in the developer's own `%TEMP%` or profile. The runner points `TMP` and `TEMP` at a test volume or a test account before Pester starts, so TestDrive moves with them.
  - Every mocked command that deletes or writes gets a default mock that throws. In Pester 5 a filtered mock that does not match runs the real command.
  - No binary copied into a user-writable folder is ever started by an elevated run.
  - The runner sweeps leftovers from killed runs first. Pester's own TestRegistry already left 5 empty keys here.
  - A snapshot revert also reverts the repository and the agent session. Copy results off, and commit or push, before every revert.
  - Restore points are not a safety net for tests. Fettle can delete them, and System Restore is off here.
- **Each new feature gets a fixture builder and a decision corpus:**
  - App caches: fake app roots under `TestDrive`.
  - Files in use: child processes that hold files in 6 measured ways.
  - Registry orphans: fixture hives.
  - Uninstall leftovers: a before-install, after-uninstall diff oracle in a VM.
  - Baseline: a diff corpus over recorded manifests.
- **First real run:** an ordered plan of 14 steps. Steps 1 to 4 were done here, read-only. `-Doctor` is not quite "changes nothing": it creates `%LOCALAPPDATA%\Fettle\runs` (or the `-LogRoot` folder) and writes, then deletes, a probe file (lines 6792 to 6797). `-SelfTest` and everything after it run only after a VM snapshot. After `-Restore`, the machine is not byte-identical to before: an elevated `-Run` creates the `Fettle` event source, and nothing in Fettle removes it.
- **Scope flag.** Fettle 1.5.2's `-Doctor` already reports security posture: Secure Boot certificates, memory integrity, LSA protection, Defender, the firewall, UAC, BitLocker, AlwaysInstallElevated, WDigest, and autostart places such as IFEO, Winlogon, AppInit_DLLs and WMI consumers (help, lines 199 to 206). That is Palisade's ground. Write no new checks or tests there. Ask the owner whether to keep it (Open questions).

## 1. Scope, method and evidence

### 1.1 What is ported and what is not

| Palisade practice | Port to Fettle? | Why |
|---|---|---|
| Build from `src/` to one shipped file, with every check as a gate | Yes | Fettle.ps1 is 11,681 lines in one file. Reviews, merges and tests get easier per region. |
| Static checks against API tables (cmdlets, .NET, WPF) | Yes | Fettle runs on Windows 7 SP1 to 11, 5.1 and 7. Pattern checks cannot prove a cmdlet or parameter exists there. |
| Labelled corpora, Python mirror, Pester replay, mutants | Yes, extended | Fettle already has the corpus and mirror (`dev/fettle_ref.py`). It lacks the Pester replay against the real engine. |
| Engine boundary (`-EngineOnly`) | Yes | Pester needs to load the engine without the entry point. |
| VM tools: checkpoints, compare, probes | Yes, adapted | A cleaner needs before and after inventories more than Palisade does. |
| `docs/REVIEW.md` per release | Yes | Fettle has CHANGELOG and REFERENCE but no per-release record of what was run where. |
| Two-machine PR workflow (CONTRIBUTING) | Yes, adapted | Today there is one Windows test machine (this PC). |
| Compact build (`compact.py`, tree-sitter) | No | Fettle ships its comments on purpose (REFERENCE 9.9). |
| Security check catalog, baselines, ATT&CK checks in the lint, live hardening scenarios | No | That is what Palisade does. Fettle's catalog has an `attack` field; only check that its ids are well formed. |

### 1.2 Test PC

| Property | Value | Evidence |
|---|---|---|
| Platform | QEMU VM, "Standard PC (i440FX + PIIX, 1996)", SeaBIOS 1.16.3, no UEFI (`Confirm-SecureBootUEFI`: "Cmdlet not supported on this platform") | [MEASURED: test PC, build 26300, `Get-CimInstance Win32_ComputerSystem`, `Win32_BIOS`] |
| CPU, memory | 8 logical CPUs ("QEMU Virtual CPU version 2.5+", the generic qemu64 model, not `-cpu host`), 4 GB. `VMMonitorModeExtensions`, `SecondLevelAddressTranslationExtensions` and `VirtualizationFirmwareEnabled` are all False. | [MEASURED: same; `Get-CimInstance Win32_Processor`] |
| OS | Windows 11 Enterprise 26H2, build 26300, UBR 10251, installed 2026-12-11. The registry `ProductName` still reads "Windows 10 Enterprise". | [MEASURED: test PC, build 26300, `HKLM\SOFTWARE\Microsoft\Windows NT\CurrentVersion`] |
| Domain, VBS | Workgroup; VBS not enabled | [MEASURED: `Win32_ComputerSystem`, `Win32_DeviceGuard`] |
| Hypervisor in the guest | `HypervisorPresent` True (QEMU). Microsoft-Windows-Hyper-V-Hypervisor event 41 four times, from 2026-12-12 00:31 to 14:33: "Hypervisor launch failed; Either VMX not present or not enabled in BIOS." `hypervisorlaunchtype Auto`. | [MEASURED: test PC, build 26300, `Get-WinEvent` System log, `bcdedit /enum` read] |
| Optional features | `Containers-DisposableClientVM` Disabled; `Microsoft-Hyper-V-All` Disabled; `VirtualMachinePlatform` Enabled; `HypervisorPlatform` and `Microsoft-Windows-Subsystem-Linux` Disabled | [MEASURED: `Get-WindowsOptionalFeature -Online` in 5.1, one name per call; `Win32_OptionalFeature`] |
| Sandbox and Hyper-V binaries | `%WINDIR%\System32\WindowsSandbox.exe` and `wsb.exe` absent; `vmms` service absent; `vmcompute` Running (Manual); `New-VHD` and `Mount-VHD` absent; `Mount-DiskImage` and `Dismount-DiskImage` present | [MEASURED: `Test-Path`, `Get-Service`, `Get-Command`] |
| System drive | NTFS. About 57.3 GB used, 10.35 GB free. 8.3 names enabled (volume state 0, registry state 2, per volume). Supports POSIX unlink and rename, case-sensitive directories, hard links, named streams. `LongPathsEnabled` = 1. | [MEASURED: `fsutil 8dot3name query C:`, `fsutil fsinfo volumeinfo C:`] |
| Restore points | 0 restore points, `RPSessionInterval` 0, no shadow storage | [MEASURED: test PC, build 26300, elevated restore-point query, `HKLM\SOFTWARE\Microsoft\Windows NT\CurrentVersion\SystemRestore` read, `vssadmin list shadowstorage`] |
| PowerShell | Windows PowerShell 5.1.26100.10248, FullLanguage, 64-bit; .NET Framework release 534296. PowerShell 7.7.1 is the **MSIX (Store) package** `Microsoft.PowerShell` 7.7.1.0: it runs from `%ProgramFiles%\WindowsApps\Microsoft.PowerShell_7.7.1.0_x64__8wekyb3d8bbwe`, `pwsh` resolves to the app alias in `%LOCALAPPDATA%\Microsoft\WindowsApps`, and its manifest turns off file system and registry write virtualization. No MSI-installed PowerShell 7. | [MEASURED: `$PSVersionTable`, `$ExecutionContext.SessionState.LanguageMode`, `Get-Command pwsh`, `Get-AppxPackage Microsoft.PowerShell` (SignatureKind Store); manifest read by the reviewer] |
| PowerShell 2.0 | Absent. No `MicrosoftWindowsPowerShellV2*` optional feature exists. `powershell.exe -Version 2` prints "PowerShell 2.0 has been deprecated. Using default PowerShell instead." and starts 5.1. Microsoft removes 2.0 from Windows 11 24H2 (from August 2025) and Windows Server 2025. | [MEASURED: test PC, build 26300, `Win32_OptionalFeature`, `powershell.exe -Version 2`] [VERIFIED: https://support.microsoft.com/help/5065506] |
| Execution policy | Process Bypass (this session), CurrentUser RemoteSigned, others Undefined | [MEASURED: `Get-ExecutionPolicy -List`] |
| Pester | 5.9.2 in both user module paths (`Documents\WindowsPowerShell\Modules` for 5.1, `Documents\PowerShell\Modules` for 7); 3.4.0 inbox in `%ProgramFiles%\WindowsPowerShell\Modules`. `HKCU\Software\Pester` already exists from earlier Palisade runs, with 5 empty per-run GUID subkeys left by runs that did not finish (the reviewer counted 6 earlier the same day). | [MEASURED: `Get-Module -ListAvailable Pester` in both hosts; `Get-ChildItem HKCU:\Software\Pester`, read only] |
| Other tools | Python 3.13.17 and the `py` launcher, git 2.56.1.2, gh, `csc.exe` in Framework64 v4.0.30319. PSScriptAnalyzer not installed. `offreg.dll` and `virtdisk.dll` present in `%WINDIR%\System32`. | [MEASURED: `Get-Command`, `Test-Path`] |
| Fettle state | Never run here: no `%LOCALAPPDATA%\Fettle`, no `HKLM\SOFTWARE\Fettle`, no `Fettle` event source. `Fettle.ps1` has no `Zone.Identifier` stream. Its SHA-256 matches `SHA256SUMS` (`1c652ed0...aff`). | [MEASURED: `Test-Path`, `Get-Item -Stream *`, `Get-FileHash`, `[Diagnostics.EventLog]::SourceExists('Fettle')` = False] |
| Repository state | Branch `main`. `docs/research/` is untracked: a snapshot revert would discard these notes unless they are committed or copied off first. | [MEASURED: `git status --short`] |

### 1.3 What was run, and what was not

Run, read-only:

- The PowerShell parser on `Fettle.ps1`, in both hosts.
- The AST loader: pure engine functions only, in a child process.
- The same loader inside Pester 5.9.2, in both hosts, with `TestDrive` and `TestRegistry` turned off and `TMP` and `TEMP` pointed at the scratch folder, so Pester wrote nothing outside it.
- The four dev checks in `dev/`.
- Byte, git and file-system queries.
- The feature, service and event-log reads listed above.

Experiments touched only files that this research created under the session scratch folder (`%TEMP%\claude\...\experiments\dev-and-test` and `...\dev-and-test-rev`), plus child processes that this research started. All of them were deleted or stopped afterwards, apart from the small probe scripts.

Not run: any Fettle mode (`-SelfTest`, `-Doctor`, `-List`, `-Analyze`, `-Run`, `-Restore`, the window). Also not run: anything that writes the registry, enables a feature or creates a VHD.

One side effect was found and undone. `dev/ps_static_check.py` writes the two embedded C# sources (`SafeFs.embedded.cs` and `Cred.cs`) to `%TEMP%\fettle-extract` unless `FETTLE_EXTRACT_DIR` is set (line 214, `tempfile.gettempdir()`). Its first run here created that folder, and it was deleted. Later runs pointed `FETTLE_EXTRACT_DIR` and `TEMP` at the scratch folder [MEASURED: test PC, build 26300, folder creation time matched the check's start]. A dev tool should not write outside the repository by default (Recommendations, R11).

### 1.4 Evidence tags

- **[VERIFIED: url]**: read at that URL.
- **[VERIFIED: file, lines]**: read in this repository or in the Palisade repository.
- **[MEASURED: test PC, build 26300, what was run]**: observed here.
- **[MEASURED by the reviewer]**, **"as read by the reviewer"**: observed or read on the same PC, the same day, by the adversarial review of this note, and not repeated in the revision.
- **[INFERENCE: why]**: reasoned from the evidence.
- **[ASSUMPTION: ...]**: not checked.
- **community**: a non-Microsoft or non-vendor source.

## 2. Palisade's development system: inventory

All rows were read in the Palisade repository: `README.md` ("How the build keeps it honest", "Build and test", "Testing in a VM", "Validation status"), `CONTRIBUTING.md`, `tools/build.py` in full, the heads of every tool and suite, and `docs/REVIEW.md`. The "Fettle 1.5.2" column was read in `dev/*.py` and `Fettle.ps1`.

### 2.1 The build (`tools/build.py`)

| # | Step | What it catches | Fettle 1.5.2 coverage |
|---|---|---|---|
| B1 | Regenerates `gen/*.json` from source data (`catalog_src`, `rules_src`, `profiles_src`, `logo_src`) | Generated data drifting from its source | Partial. `dev/embed.py put` writes the JSON into the here-strings, but by hand. Nothing proves the embedded data equals a source file. |
| B2 | Concatenates `src/00_header.ps1` to `src/90_main.ps1` in order | Nothing by itself; makes per-region review and merge possible | GAP (by design: one file) |
| B3 | Rejects a BOM and any non-ASCII byte in the sources | Encoding damage: 5.1 reads BOM-less files as ANSI | Partial. `ps_static_check.py` checks that the embedded JSON stays ASCII. A full-file byte check is missing. Measured today: BOM plus pure ASCII. |
| B4 | Replaces placeholders (`__CATALOG_JSON__`, `__RULES_JSON__`, `__PROFILES_JSON__`, `__LOGO_PATH__`, `__LOGO_ICO__`). Checks that no JSON line starts with `'@`. | A here-string closed early by data | Covered differently. `embed.py` writes one item per line with `\u` escapes, so no line can start with the terminator. |
| B5 | Rejects tabs | Mixed indentation, diff noise | Partial. `ps_static_check.py` reports tabs as a note, not an error (line 226). |
| B6 | Checks that every function the catalog names exists | A catalog item whose handler does not exist | Covered: `ps_static_check.py` cross-checks 24 handlers and 14 action types against the dispatcher [MEASURED: its output]. |
| B7 | Writes `dist/Palisade.Source.ps1` (commented) and `dist/Palisade.ps1` (compact). Both ASCII, CRLF, no BOM. `compact.py` proves equal syntax trees. | Comment removal changing code | Not needed. Fettle ships comments. REFERENCE 9.9 used token-stream equality once, for the 1.5.2 comment pass. |
| B8 | Runs `psbugs.py --selftest`, then on the build | PowerShell semantic traps (2.2) | Partial: `ps_audit.py` |
| B9 | Runs `xamlcheck`, `themecheck`, `netcheck`, `cmdletcheck`, `bindcheck` | API misuse (2.2) | Partial (2.2) |
| B10 | Every test and `tools/deploy` .ps1 must parse | Broken tests that would silently not run | GAP (no tests) |
| B11 | Staleness: a test may not name a `Verb-Pl*` function, or a check id, that does not exist | Tests that pass because they test nothing | GAP |
| B12 | Exactly one `if ($EngineOnly) { return }` line (`src/89_boundary.ps1`). Tests use only functions defined above it. | Tests that depend on entry-point code | GAP (no boundary) |
| B13 | Copies profiles. Runs the harnesses (`cli_harness --write-corpus`, `test_rules`, then seq, text, item, asep, soft and action with `--corpus`), then `doccheck` and `pslint` on both builds. | Logic errors against labelled cases; doc drift | Partial. `lint_catalog`, `fettle_ref` and `mutation_lint` cover the logic. No doc check. |

### 2.2 Static checkers

Each Palisade checker first proves its own rules on seeded defects, as Fettle's `mutation_lint.py` does.

| Checker | Rules | What it catches | Fettle 1.5.2 coverage |
|---|---|---|---|
| `pslint` | 21 rules | Parse errors; calls and parameters of its own functions; duplicate functions; PS7-only syntax; assignment to automatic variables; well-formed XAML and its `FindName` names; `$script:` keys read but never assigned; `Convert*-Json` outside wrappers; dead functions; a Stop-Service wrapper; hex literals of 0x80000000 and above (they become negative Int32 in 5.1); ATT&CK ids; XAML resources, icons and glyphs; wiring of buttons, jobs and messages; tooltips; comment help in the source build; no comments in the compact build; GUI and CLI parity; inventory feeds; CSV written in one place; WMI timeouts | Mostly covered by `ps_static_check.py` and `ps_audit.py`: balance, PS7-only syntax, undefined functions, `$script:` read but never assigned, automatic variables, XAML `FindName`, call binding (`ps_audit calls`), dead functions ("0 functions never called by name"). **GAP:** WMI timeouts, hex literals, a real parser, GUI and CLI parity, tooltips. Palisade's WMI rule (rule 21) requires a timeout on `Get-CimInstance`, `Invoke-CimMethod` and `Remove-CimInstance` alike [VERIFIED: AIP-Palisade `tools/pslint.py` lines 674 to 681]. Fettle should port it for reads only (R10). |
| `psbugs` | B1 to B25 | B1 `continue` in `ForEach-Object`; B2 `$null` on the right; B3 `.Count` on one object; B4 collection modified while enumerated; B5 event-handler closures; B6 dynamic scoping; B7 non-void method leaks; B8 `-f` placeholders; B9 duplicate hashtable keys; B10 `.Split` with a multi-character string; B11 `-split` with a metacharacter; B12 `Join-Path` with more than two paths; B13 `-contains` reversed; B14 `RegistryKey` not disposed; B15 `-Path` wildcards; B16 output leaks; B17 `$_` in `catch`; B18 assignment in a condition; B19 `-like` with a variable pattern; B20 unary comma inside `@()`; B21 culture-sensitive compares; B22 culture-sensitive keys in empty hashtable literals; B23 `@()` row flattening; B24 Turkish I in key case; B25 a variable that shadows a parameter in another case | `ps_audit.py` covers B1 (`loops`), B7 and B16 (`leaks`), B8 (`format`), B15 (`paths`) and a drive-qualified-variable rule. `ps_static_check.py` covers B20 for Fettle's own functions (line 388: `@(...)` around a function that returns with a leading comma). It also covers part of B6 (a `$script:` variable read but never assigned) and flags `-AdditionalChildPath`, which is related to B12 (line 194). The real parser catches B9: `@{a=1; A=2}` gives `DuplicateKeyInHashLiteral` in 5.1 and 7 [MEASURED by the reviewer]. **GAP:** B2 to B5, the rest of B6, B10 to B14, B17 to B19, B21 to B25. Section 5.2 ranks them by measured exposure. |
| `cmdletcheck` | C1 to C3 | C1: the cmdlet exists in Windows PowerShell 5.1 or in a table of Windows-module cmdlets. C2: every named parameter exists on that cmdlet (full name, alias or common parameter). C3: a parameter only PowerShell 7 has is used only where the code tested for it. Splatted parameters are counted, not checked. The table `cmdlets_51.json` was imported from MicrosoftDocs `reference/5.1` (CC BY 4.0, names only); the Windows-module entries were read one by one on Microsoft Learn, because "their reference is not in a repository this build can read" [VERIFIED: AIP-Palisade `tools/cmdletcheck.py` docstring]. | Partial. `GUARDED_CMDLETS` in `ps_static_check.py` is a hand-kept list of 29 version-specific calls and their wrapper functions. No table, and no parameter types. |
| `xamlcheck` | X1 to X14 | WPF types, properties and events that do not exist in .NET Framework WPF. Table `wpf_api.json` from dotnet/wpf `release/3.0` (MIT). | GAP. `ps_static_check.py` parses the XAML and checks `FindName` targets only. |
| `netcheck` | N1 to N4 | .NET types and members that do not exist on the target. Table `net_api.json`: .NET Standard 2.0 plus corefx 3.1 Windows packages. | GAP. `dotnet/RegexCheck.cs` compiles regexes, and the C# is extracted for a compile test. No member table. |
| `bindcheck` | D1, D2 | WPF binding paths that name no property | GAP |
| `themecheck` | T1 to T4 | WCAG 2.2 contrast for 54 color pairs across 9 themes | GAP; needed once themes land |
| `doccheck` | K1 to K8 | Parameter help; parameters used in example command lines; README "Command line" section; counts; one version in 4 places; README layout names every file; THIRD-PARTY-NOTICES; no `-Confirm:$false` after `powershell.exe -File` | Partial. `ps_static_check.py` checks help keywords and the help's item count. No version, layout or example-command check. |

### 2.3 Harnesses and corpora

Each harness is a Python port of one engine part. It has labelled corpora (positive, negative, variation, gap), invariants, and wrong variants that must be caught. It writes a `*_corpus.json` that a Pester suite replays against the real engine.

| Harness | Size | What it tests | Fettle analogue |
|---|---|---|---|
| cli | 4,718,592 parameter sets | Every combination of switches: accepted or rejected, and the message | `cliListCases` (18 cases) covers list splitting only. Mode exclusivity (line 11491) is checked statically, not behaviourally: `ps_static_check.py` requires every mode in `$modes` and in the "Choose one of" message (lines 371 to 382), and `mutation_lint.py` has a mutant that drops `-BugReport` from `$modes` (line 1396). No case runs the real switch combinations. |
| seq | 11,414 sequences | Ordering of apply, restore and journal steps | `journalCases` (59) |
| text | (not counted) | Text rendering of results | `resultLineCases` (14), `fixHintCases` (71) |
| item | 66,048 rows | Per-check decision tables | `applicabilityCases` (31), `catalogRelevance` (35), `hideCases` (8) |
| asep | 267 cases | Autostart entry parsing | `shortcutCases` (15); the orphan resolver will need far more (6.4) |
| soft | (not counted) | Software inventory | none yet; needed for leftovers (6.5) |
| action | 192 cases, seeds W1 to W17 | Action execution against an in-memory provider | `runFileCases` (10), `regExportCases` (16) |
| combo | 389,048 combinations | Combined selections | `selectorCases` (24) |

Fettle's corpus is real and broad. Its JSON has 34 top-level keys: a description, 4 context objects (`context`, `shortcutContext`, `relevanceContexts`, `redactionFacts`) and 29 lists. The lists hold 622 entries: **614 cases** in 28 case lists, plus 8 `selectorItems` fixtures that the selector cases use [MEASURED: test PC, `embed.load('corpus')` counted in memory; the first draft's "627 cases in 34 sections" was wrong].

`lint_catalog.py` prints "reference corpus 570/570 pass". The gap of 44 is two sections:

- `quoteCases` (9, `ConvertTo-FettleArg`) has no Python mirror. Only PowerShell replays it: `-SelfTest` part 1 (line 9362) and the loader in 3.3.
- `catalogRelevance` (35) is checked by `lint_catalog`'s catalog rules (line 661), not counted in the 570.

[VERIFIED: `dev/lint_catalog.py` lines 295 to 545 and 661; grep of `dev/*.py`]

So Pester is the only check that can prove `quoteCases` on Windows. What the corpus lacks is the replay against the real engine on Windows. `-SelfTest` parts 1 to 6 replay it in PowerShell, but they had never run.

### 2.4 Pester suites

Palisade has 12 suites and 6,785 tests. They take about 30 minutes in 5.1 and 13 in PowerShell 7, and run both elevated and unelevated (`runas /trustlevel:0x20000`, which keeps High integrity) [VERIFIED: AIP-Palisade README.md, "Validation status"]. Their conventions:

- Each suite starts with `#Requires -Modules @{ModuleName='Pester'; ModuleVersion='5.5.0'; MaximumVersion='5.999.999'}`.
- Each dot-sources `dist/Palisade.ps1 -EngineOnly`.
- Data for `-ForEach` comes from `BeforeDiscovery`.
- Stand-ins are defined for Windows-only cmdlets.
- Provider `Get-` and `Set-` functions are mocked as an in-memory provider (`Combinations.Tests.ps1`).
- One `Live` tag starts and ends a real `ping.exe`; `-ExcludeTag Live` leaves it out.

Fettle has no Pester suite. `-SelfTest` part 7 does Windows-only checks:

- a scratch tree with a junction made by `mklink /J`;
- SafeFs;
- a throwaway `HKCU\Software\FettleTest-<guid>` key;
- probes and Restart Manager.

[VERIFIED: Fettle.ps1 1.5.2, lines 9784 onward]

### 2.5 VM, package and other tools

| Tool | What it does | Fettle analogue |
|---|---|---|
| `make_package.py` | Reproducible ZIP from a git ref, plus SHA256SUMS | `SHA256SUMS` by hand |
| `make_vmkit.py`, `vm_test.ps1`, `vm_probe.ps1`, `vm_pester.ps1` | Copy a kit into a VM, run the probes and Pester there, collect results | none |
| `compare_vm.py` | Compare scans across machines and PowerShell versions | none |
| `measure_window.ps1`, `screens.ps1` | Window timing; screenshots with the PC and user names redacted as PC-01 and user | `docs/images/*.png` by hand |
| `logo_src.py` | Deterministic logo outline and `.ico` | none; needed for the logo |
| `measure_coverage.py` | Which engine functions the tests reach | none |
| A separate live-test runner (outside the repo) | Apply, scan, restore and compare, per scenario file, with a full scan before and after "shows anything else that changed" | The before-and-after scan is the idea to copy: section 5.4, canaries and the side-effect oracle |

### 2.6 Workflow

| Rule (Palisade CONTRIBUTING) | Effect |
|---|---|
| One session per machine; branches `claude/win11-<topic>`, `claude/win10-<topic>` | No two writers on one branch |
| Draft PR with a "Tested on" section; the other machine posts its results as a comment | Every merge is proven on two Windows versions |
| Merge needs a pass on both machines; only the owner merges; no auto-merge | A human gate |
| The PR that is behind resolves conflicts; generated files are never merged by hand | Regenerate, then rerun the build |
| One version in 4 places (`doccheck` K5); a version per PR that changes the script; docs- or tests-only PRs take none | Traceable releases |
| Release: tag `v<version>`; attach files taken with `git show`; SHA256SUMS; reproducible package | Byte-exact releases |
| One script for every Windows (conditions, never copies) | No forks per OS |
| `.gitattributes` `* -text` | Bytes stored as written |
| Test machines: checkpoint first; outputs that name the PC stay out of the repo | Safety and privacy |

`docs/REVIEW.md` has one section per release (`## <version>: <title>`), with three parts:

- **What changed**: R-numbered findings.
- **Decided**: the decisions taken.
- **Checked**: the machine (edition, version, build), the build result with its SHA-256, Pester counts per host and elevation, scans compared across PowerShell versions, live tests, and a "Not run" list.

## 3. Fettle's development system today, run on Windows

### 3.1 The Python checks, first run on Windows

| Check | What it does | Result | Time |
|---|---|---|---|
| `dev/lint_catalog.py` | Catalog rules, OS profiles (Windows 7 SP1 to 11) | 0 errors, 0 warnings | 1 s |
| `dev/ps_static_check.py` | Lexer-based checks (list in 2.2) | 0 errors. Counted 11,682 lines, 303 functions, 24 handlers, 14 action types, 31 XAML names, 31 documented parameters, and 29 version-specific cmdlet calls in wrappers. Wrote the two C# sources, `SafeFs.embedded.cs` and `Cred.cs`, to `%TEMP%\fettle-extract` (1.3). | 4 s |
| `dev/ps_audit.py` | Call binding, format strings, regexes, leaks, loops, paths | 0 errors, 51 `leaks-review` notes (for example `$l1.Save()` in the self-test: unknown receiver) | 1 s |
| `dev/mutation_lint.py` | 205 mutants in 5 kinds | 31/31 catalog, **103/104 logic**, 59/59 static, 9/9 issues table, 2/2 engine lists. Exit 1. | 267 s; 291 s in the reviewer's rerun |

[MEASURED: test PC, build 26300, `python -I -B dev\<tool>.py`, Python 3.13.17, `TEMP` and `FETTLE_EXTRACT_DIR` pointed at the scratch folder; the reviewer reproduced every result]

**The survivor.** Mutant `lm_literal_case_sensitive` replaces the reference's case-insensitive child lookup (`_ci_child` in `dev/fettle_ref.py`, which lists the folder and compares lower-cased names) with `os.path.exists(os.path.join(base, name))`. The corpus case `literal-case-insensitive` builds `Local\iconcache.DB` and looks for `IconCache.db`. On a case-sensitive file system the mutant misses the file, so the case kills it. On NTFS, `os.path.exists` finds the file anyway, so the mutant behaves like the real code and survives [MEASURED: same run; VERIFIED: dev/fettle_ref.py `_ci_child`; Fettle.ps1 corpus line 10897].

The suite is correct; it is platform-dependent. The fix is to give the reference a fake listing for that case instead of the real file system (R12). The lesson generalizes: **a Fettle check validated only on Linux or macOS is not validated for Windows.** Every check must run on the Windows test machine before a release. README's dev-checks screenshot says "205 of 205 planted bugs caught" (line 136). That result is platform-dependent and should say on which OS it was taken.

### 3.2 The first real parse

| Host | Errors | Time |
|---|---|---|
| Windows PowerShell 5.1.26100.10248 | 0 | 151 ms (191 ms in the reviewer's rerun) |
| PowerShell 7.7.1 | 0 | 300 ms (323 ms in the reviewer's rerun) |

`[System.Management.Automation.Language.Parser]::ParseFile` returned 84,803 tokens, 303 functions (295 top level, 8 nested), 2,587 command calls, no duplicate function names and 31 script parameters [MEASURED: test PC, build 26300, `ParseFile`] [VERIFIED: https://learn.microsoft.com/en-us/dotnet/api/system.management.automation.language.parser.parsefile].

The bytes are as REFERENCE describes them: the BOM `EF BB BF`, 11,681 CRLF line ends, no bare LF, and no other non-ASCII byte [MEASURED: byte scan]. In git, `Fettle.ps1` is `-text`, stored and checked out with CRLF, and `SHA256SUMS` is LF in both [MEASURED: `git ls-files --eol`]. `.gitattributes` has three rules [VERIFIED: `.gitattributes`]:

- `* text=auto`: every text file is normalized to LF in the index, whatever `core.autocrlf` says.
- `*.ps1 -text diff`: every `.ps1`, including any future `src/*.ps1`, is stored byte for byte.
- `SHA256SUMS text eol=lf`.

So a `.json`, `.cs` or `.xaml` source would be stored with LF, because of `* text=auto`. The system git config also sets `core.autocrlf=true` [MEASURED: `git config --show-origin`], but that is not the cause.

### 3.3 The first execution of engine code

Pester needs the engine's functions without the top-level host checks (lines 375 to 472: the `irm | iex` guard, the relaunch from PowerShell 7, the 64-bit and language-mode checks) and without the entry point (line 11470 onward), which runs a mode and calls `exit`. Fettle 1.5.2 has no `-EngineOnly` switch. An AST loader does the job with no change to the shipped file:

```powershell
# What the shipped file sets outside the statements loaded below: line 375 and line 472.
$ErrorActionPreference = 'Stop'
Set-StrictMode -Off
$ast = [System.Management.Automation.Language.Parser]::ParseFile($path, [ref]$tokens, [ref]$errors)
$engineStart = ($tokens | Where-Object { $_.Kind -eq 'Comment' -and $_.Text -like '#region Engine*' } | Select-Object -First 1).Extent.StartLineNumber
$entryStart  = ($tokens | Where-Object { $_.Kind -eq 'Comment' -and $_.Text -like '#region Entry point*' } | Select-Object -First 1).Extent.StartLineNumber
foreach ($s in $ast.EndBlock.Statements) {
    $l = $s.Extent.StartLineNumber
    if ($l -lt $engineStart -or $l -ge $entryStart) { continue }
    $isFunction = $s -is [System.Management.Automation.Language.FunctionDefinitionAst]
    $isData = $s -is [System.Management.Automation.Language.AssignmentStatementAst] -and $s.Left.Extent.Text -like '$script:*'
    if (-not ($isFunction -or $isData)) { continue }   # 1.5.2: only line 472, Set-StrictMode -Off
    if ($isData) {                                      # data may call only allowlisted commands
        foreach ($c in $s.Right.FindAll({ param($n) $n -is [System.Management.Automation.Language.CommandAst] }, $true)) {
            if (@('New-Object') -notcontains $c.GetCommandName()) { throw "line ${l}: data calls $($c.GetCommandName())" }
        }
    }
    . ([scriptblock]::Create($s.Extent.Text))
}
```

Result: 294 functions and 66 `$script:` data assignments were defined from lines 466 to 11469. Inside that range, one statement was skipped (line 472, `Set-StrictMode -Off`). `$script:FettleVersion` read 1.5.2. The data right-hand sides call only `New-Object` (lines 482 and 6215) and one static method, `[Diagnostics.Stopwatch]::StartNew()` (line 484) [MEASURED: test PC, build 26300, loader in both hosts]. Loading is therefore safe today. The allowlist keeps it safe after future edits: a data line that starts calling a command stops the loader.

**What the loader does not reproduce.** It never runs three statements that matter. Two sit above `#region Engine`; one is the skipped line 472.

| Line | Statement | Effect when the loader skips it |
|---|---|---|
| 375 | `$ErrorActionPreference = 'Stop'` | The engine relies on it. Cmdlet calls inside its `try` blocks mostly pass no `-ErrorAction`: the reviewer counted 87, this revision 95 (lines 466 to 9273, each call counted once; most are `Where-Object`, `New-Object` and `ForEach-Object`, but they include `Join-Path`, `Start-Process`, `ConvertFrom-Json` and the `Get-CimInstance` in the page-file undo at line 5821). Under `Continue`, a non-terminating error in those calls never reaches the `catch`. |
| 380 | `$script:FettleScriptPath = $PSCommandPath` | Code that hashes or relaunches "this file" sees no path. Tests that need it must set it to the real `Fettle.ps1`. |
| 472 | `Set-StrictMode -Off` | Strict mode set by a caller would stay on. |

Measured inside Pester 5.9.2. Without the two preference lines, an `It` block ran with `$ErrorActionPreference` = `Continue` (5.1 run), so Pester does not set `Stop` for the code under test. With the lines in the loader, dot-sourced from `BeforeAll`, `It` saw `Stop` and strict mode off, and an engine function that reads `$script:RiskRank` (`Resolve-FettleSelection`) worked, in both hosts [MEASURED: test PC, build 26300, Pester 5.9.2 in 5.1.26100.10248 and 7.7.1, TestDrive and TestRegistry off]. Line 375 also matters for the `-EngineOnly` boundary (5.1): dot-sourcing the whole file runs it, so the test scope gets `Stop` as production does.

**No file and line mapping.** A function built with `[scriptblock]::Create(text)` has no file: `(Get-Command New-FettleGuard).ScriptBlock.File` was empty [MEASURED: same run]. Pester code coverage and stack traces therefore cannot point at `Fettle.ps1` lines. For coverage, dot-source a generated copy with the same line count, in which the lines outside the engine region are blank, and map its lines 1:1 to `Fettle.ps1` [INFERENCE]. The `-EngineOnly` boundary removes the problem.

The loader then replayed four corpus sections:

| Section | Function | Cases |
|---|---|---|
| `cases` | `New-FettleGuard` and `Test-FettleRootAllowed` | 47 |
| `normCases` | `ConvertTo-FettleNormPath` | 11 |
| `registryCases` | `Test-FettleRegKeyAllowed` | 12 |
| `quoteCases` | `ConvertTo-FettleArg` | 9 |

**79 passed and 0 failed**, in Windows PowerShell 5.1.26100.10248 (Desktop) and in PowerShell 7.7.1 (Core) [MEASURED: test PC, build 26300, AST loader in a child process]. The same 79 passed inside a Pester 5.9.2 `It` block in both hosts [MEASURED: same, Pester run]. The reviewer also got 79 of 79 in 5.1 with `Set-StrictMode -Version Latest` in the caller, so these four sections do not depend on strict mode.

This is the first evidence that Fettle's guardrail logic behaves on real PowerShell as the Python reference says. It also shows that Pester can test 1.5.2 as shipped, provided the loader sets the two preferences above. These four sections are pure and do not depend on `$ErrorActionPreference`; sections that touch the file system or registry do.

### 3.4 Exposure counts for the missing rules

Counted with the real AST where it matters; regex counts are marked.

| Pattern | Count | Why it matters |
|---|---|---|
| CIM and WMI calls | 22, none with `-OperationTimeoutSec`: 17 `Get-CimInstance` (reads); 2 `Invoke-CimMethod` (line 2130, `GetOwnerSid`, a read; line 5283, `CreateRestorePoint`, a write); 2 `Set-CimInstance` (page file, lines 5822 and 8144); 1 `Remove-CimInstance` (shadow copies, line 8256). No `Get-WmiObject`. The first draft's 19 missed the three writes. | A stuck WMI provider hangs `-Analyze` or `-Doctor`. Palisade's pslint has a WMI-timeout rule. A timeout is safe only on reads (R10). |
| `-like` or `-notlike` with a non-literal right-hand side | 12 (lines 3719, 4253, 4274 to 4276, 4400, 4773, 5162, 5165, 5168, 5224, 8372; the first draft said 10) | B19: a `[` or `]` in the pattern becomes a wildcard range. Here every pattern is meant as a wildcard: Appx names, capability names, catalog ids and categories, `-Include` and `-Exclude` selectors, the protected-Appx list, and the registry deny list's value names. The risk is a bracket in catalog or list data, so a data lint fits better than a code rule. |
| `Join-Path` calls | 129, none with more than two path arguments | B12 holds. A rough regex had flagged 26: the AST is the right tool. |
| `OpenSubKey`, `CreateSubKey`, `OpenBaseKey` (regex) | 38, against 65 `.Dispose()` or `.Close()` | B14: a key handle left open can block hive unload; relevant to the Default-user hive Fettle loads at line 5766 |
| Empty hashtable literals assigned (regex) | 17 | B22, B24: culture-dependent key compare |
| `.ToLower()` or `.ToUpper()` without Invariant | 0 (24 use `ToLowerInvariant` or `ToUpperInvariant`; 49 use `StringComparison`) | B21 is already handled well |
| `.add_<Event>(` handlers (regex) | 19, no `GetNewClosure` | B5: closures over loop variables in the window code need review |
| `$null` on the left of `-eq` or `-ne` (regex) | 94, none on the right | B2 is already handled |

[MEASURED: test PC, build 26300, `ParseFile` and `FindAll` queries; regex counts with `Select-String`]

### 3.5 A measured parameter-type trap

In Windows PowerShell 5.1, `Get-WindowsOptionalFeature -Online -FeatureName a,b,c` failed: "Cannot convert 'System.Object[]' to the type 'System.String'". `-FeatureName` takes one string there [MEASURED: test PC, build 26300]. It is `System.String` in PowerShell 7 too, while `Disable-WindowsOptionalFeature` and `Enable-WindowsOptionalFeature` take `System.String[]` [MEASURED by the reviewer: `Get-Command` in both hosts]. Fettle's own disable call is therefore type-safe. A cmdlet table with names only, like `cmdlets_51.json`, would pass the failing call. A table with parameter types would not, but only if it also resolves splats. `Disable-FettleFeature` passes its parameters as a splat (`@p`), and Palisade's `cmdletcheck` counts splatted parameters without checking them [VERIFIED: AIP-Palisade `tools/cmdletcheck.py` docstring].

In PowerShell 7.7.1 the same cmdlet threw `COMException` "Class not registered" on this PC [MEASURED]. Fettle reads feature state through `Win32_OptionalFeature` (lines 4419 and 4426), so the read path is safe. `Disable-FettleFeature` (line 4453) checks only that `Disable-WindowsOptionalFeature` exists. It then calls the cmdlet with `ErrorAction Stop` and does not fall back to `dism.exe` on an exception [VERIFIED: Fettle.ps1 1.5.2, lines 4453 to 4466].

Under `-NoRelaunch` in PowerShell 7, feature items may therefore fail, if the disable cmdlet fails the way the get cmdlet did [INFERENCE: same DISM provider; not measured, since measuring it means disabling a feature]. The scope of that inference is narrow. The PowerShell 7 here is the MSIX package (1.2), and community reports tie the DISM "Class not registered" error to Store or MSIX installs of `pwsh` [community: https://github.com/PowerShell/PowerShell/issues/13866, https://github.com/powershell/powershell/issues/27358]. An MSI-installed PowerShell 7 may work. Test both install types in a VM and record which one each run used (step 12 in section 7).

## 4. Gap table

Priority: **P1** before any new feature lands; **P2** with the new features; **P3** with the themes and About box; **P4** later.

| Palisade practice | Fettle 1.5.2 | Gap | Priority |
|---|---|---|---|
| Real parser in the build | Python lexer only | Run `ParseFile` in both hosts in the build and in Pester | P1 |
| PowerShell 2.0 parse gate (Fettle-specific; Palisade has none) | `ps_static_check.py` bans syntax newer than 2.0 by pattern (lines 200 to 203) | Run the file under the 2.0 engine in a VM and expect only the `#Requires` message (5.2) | P2 |
| `-EngineOnly` boundary | none | AST loader now, with the preference lines (3.3); boundary when splitting (5.1) | P1 |
| Pester replay of the corpora | `-SelfTest` parts 1 to 6 (never run until now) | `Corpus.Tests.ps1` replays all 614 cases in the 28 case lists. It is the only Windows check for `quoteCases`, which has no Python mirror. | P1 |
| Test-safety rules | none (no tests) | Fixture roots off the developer's profile; throwing default mocks; no user-writable images in elevated runs; start-of-run sweep; export before revert (5.3, 5.4) | P1 |
| Mutation suite proven on the target OS | Validated off Windows; 1 survivor on Windows | Fix the case (R12); run the suite on Windows per release | P1 |
| Build from `src/` with gates | One hand-edited file | `dev/build.py`; zero-diff first split | P1 |
| WMI timeouts (pslint) | 22 calls, no timeout | Rule plus the fix, for the 18 reads only | P1 |
| `psbugs` B2 to B6, B10 to B14, B17 to B19, B21 to B25 | `ps_audit` covers B1, B7, B8, B15, B16; `ps_static_check` covers B20 and parts of B6 and B12 | Port the missing rules, starting with B14, B22 and B24, B5; B19 as a data lint | P2 |
| `cmdletcheck` with a table | Hand list of 29 guarded calls | Tables generated from `Get-Command` in 5.1 and 7, with parameter types; tables for 7 SP1 and 8.1 from a VM; splats resolved | P2 |
| `doccheck` | Help keywords and item count only | Version in one place; every parameter in help and README; layout; examples parse | P2 |
| Staleness checks (B11) | n/a | Add with the first tests | P2 |
| VM kit and compare (`make_vmkit`, `compare_vm`) | none | `dev/vm/` kit; inventory diff tool (section 5.4) | P2 |
| `docs/REVIEW.md` | none | Start with 1.5.2's first Windows run | P1 |
| CONTRIBUTING | none | Section 8 | P1 |
| `xamlcheck`, `bindcheck` | `FindName` only | Port with the theme work | P3 |
| `themecheck` (WCAG contrast) | none | Port with the themes | P3 |
| `logo_src.py` (deterministic icon) | none | A test that the embedded icon decodes at 16, 32, 48 and 256 px and stays ASCII base64 | P3 |
| `netcheck` | C# compile and regex check | A table for the .NET Framework 4.5.2 floor (Windows 7 SP1), not .NET Standard 2.0 | P4 |
| `measure_coverage.py` | none | Which engine functions the tests reach; needs the `-EngineOnly` boundary or a same-line-count copy (3.3) | P4 |
| Disposable CI VMs (not a Palisade practice) | none | Optional: GitHub-hosted Windows runners for the parser, Pure and Fs suites, and `-Run`/`-Restore` integration (5.4) | P4 |
| `compact.py`, tree-sitter | n/a | Not needed | none |
| Security scope (checks, baselines, live hardening) | (out of scope) | Do not port | none |

## 5. Design

### 5.1 Split Fettle.ps1 into `src/`, still ship one file

**Layout.** One source file per region that already exists. The file has 41 `#region` markers and 41 `#endregion` markers. 6 regions are top level: Engine (lines 466 to 8394), winapp2 importer, Window, Self-test, Embedded data and Entry point. Engine holds 20 second-level regions; Diagnostics and Handlers hold 15 third-level ones. The files below follow the second-level regions inside Engine, which concatenate cleanly, and the top-level regions after it [MEASURED: test PC, token scan of `Fettle.ps1` 1.5.2]. The first draft's "30 top-level regions" matched no count.

| Source file | Lines in 1.5.2 | Contents |
|---|---|---|
| `src/00_help.ps1` | 1 to about 374 | Comment help and `param` block |
| `src/05_host.ps1` | 375 to 465 | Host checks (`irm \| iex` guard, relaunch, 64-bit, language mode) |
| `src/10_helpers.ps1` | 466 to 640 | `#region Engine` start, version, small helpers |
| `src/12_guardrails.ps1` | 642 to 943 | Paths and guardrails |
| `src/14_safefs.ps1` plus `src/cs/SafeFs.cs` | 945 to 1855 | SafeFs; the C# here-string (952 to 1673) becomes a real `.cs` file the build embeds, so `csc.exe` can compile it as is |
| `src/16_permissions.ps1` | 1857 to 2095 | Permissions |
| `src/20_context.ps1` | 2097 to 2379 | Context |
| `src/22_catalog.ps1` | 2381 to 2547 | Catalog |
| `src/24_tokens.ps1` | 2549 to 2671 | Token expansion and wildcard folders |
| `src/30_files.ps1` | 2673 to 2952 | Files engine |
| `src/32_inuse.ps1` | 2954 to 3389 | Files in use |
| `src/34_registry.ps1` | 3391 to 3788 | Registry |
| `src/36_processes.ps1` | 3790 to 4221 | Processes, services, tasks |
| `src/38_appx.ps1` | 4223 to 4593 | Appx, Features on Demand, optional features, Win32 |
| `src/40_startup.ps1` | 4595 to 4731 | Startup provider |
| `src/42_detection.ps1` to `src/46_selection.ps1` | 4733 to 5255 | Detection, relevance, selection |
| `src/50_journal.ps1` | 5257 to 5843 | Restore point, event log, journal, report |
| `src/52_run.ps1` | 5845 to 6204 | Run orchestration |
| `src/60_diagnostics.ps1` | 6206 to 7506 | Known issues, doctor, bug reports |
| `src/70_handlers.ps1` plus `src/cs/Cred.cs` | 7508 to 8394 | Handlers, closing `#region Engine`. The second C# here-string, `$script:FettleCredSource` (lines 7690 to 7788, `Fettle.Cred`, compiled by `Add-Type` at line 7798), becomes a real `.cs` file. |
| `src/75_winapp2.ps1` | 8396 to 8558 | winapp2 importer |
| `src/80_window.ps1` plus `src/xaml/Main.xaml` | 8560 to 9272 | Window; the XAML here-string (8565 to 8695) becomes a file |
| `src/85_selftest.ps1` | 9274 to 10174 | Self-test |
| `data/catalog.json`, `data/corpus.json`, `data/issues.json`, `src/88_data.ps1` | 10176 to 11468 | Embedded data, written by the build as today's `embed.py put` writes it |
| `src/89_boundary.ps1` | new | `if ($EngineOnly) { return }` |
| `src/90_entry.ps1` | 11470 to 11681 | Entry point |

**Build rules (`dev/build.py`, stdlib only).**

1. Read sources as bytes. Reject a BOM, any byte above 0x7F, tabs and bare LF in `src/` and `data/`.
2. Concatenate in name order. Embed `cs/*.cs`, `xaml/*.xaml` and `data/*.json` into their here-strings. Fail when any embedded line starts with `'@` or `"@`.
3. Write `Fettle.ps1` at the repository root as `EF BB BF` plus ASCII with CRLF, as 1.5.2 is. Keep the BOM. Windows PowerShell reads a BOM-less script as ANSI [VERIFIED: https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_character_encoding?view=powershell-5.1]. The file is ASCII today, so the BOM is not needed for correctness. Dropping it would change every hash and break the rule that users download one known file.
4. Rewrite `SHA256SUMS` with LF and two spaces, as today.
5. Run the gates: `lint_catalog`, `ps_static_check`, `ps_audit`; the real-parser check (`pwsh` and `powershell.exe`, when present); the new rules; then `mutation_lint` (opt-out flag for quick builds).
6. Fail when `Fettle.ps1` in the working tree differs from a fresh build (`--check`). Both the sources and `Fettle.ps1` are committed: users take the file from the repository root. Nothing else proves they match.
7. Build twice and compare bytes: the build must be deterministic.

**The first split is a proof.** The commit that introduces `src/` must rebuild a `Fettle.ps1` with the 1.5.2 hash `1c652ed0b26e4fef406e669a42c918b9b555e8ffe8a127c15b9a9d60dfcc5aff`. Only then does any source change. If the region boundaries need a new line or comment, keep it in `src/` and out of the output until the next version.

**.gitattributes.** Keep the current lines. `*.ps1 -text diff` already stores every `.ps1`, `src/*.ps1` included, byte for byte. `* text=auto` normalizes every other text file to LF in the index, so the `.json`, `.cs` and `.xaml` sources need their own rule: add `data/** -text diff`, `src/**/*.cs -text diff`, `src/**/*.xaml -text diff` and `dev/vm/** -text` [VERIFIED: `.gitattributes`] [INFERENCE: with CRLF sources, the first split is a plain byte concatenation].

Palisade chose the opposite: `* -text` with LF sources, and the build writes CRLF [VERIFIED: AIP-Palisade `.gitattributes`]. Either works. Pick one, and let the build reject the other, so no checkout setting can change the bytes it reads.

**No compact build.** Fettle ships a commented file; REFERENCE 9.9 shows this is intended. Without a compact build there is no need for tree-sitter, so the dev tools stay stdlib-only Python, and every dev machine can run them.

**The engine boundary.** Add `[switch]$EngineOnly`, documented in help as "For tests: define the functions and return" (`doccheck` requires every parameter to be documented). Three details differ from Palisade:

- The host checks run before the engine. Under `-EngineOnly` the relaunch from PowerShell 7 must be skipped, as `-SelfTest` skips it. Otherwise dot-sourcing in `pwsh` would start Windows PowerShell [INFERENCE: help line 194 "in the current host, without relaunching"; lines 375 to 472].
- A host check that calls `exit` would end the Pester process when the file is dot-sourced. Under `-EngineOnly` those checks must `throw` instead [INFERENCE: `exit` in a dot-sourced script ends the host].
- The `trap` (line 11473) belongs to the entry point. It stays below the boundary.

Until the split, the AST loader (3.3) gives the same result with no change to the shipped file, provided it sets `$ErrorActionPreference = 'Stop'` and `Set-StrictMode -Off` itself. Keep it as `tests/Load-FettleEngine.ps1` and switch to `. ./Fettle.ps1 -EngineOnly` when the boundary exists. A test then checks that the loader and the boundary define the same function names. The build check B12 then applies: exactly one boundary line, and tests call only functions above it.

### 5.2 Which checks to port first

| Order | Check | What it would catch in Fettle | Evidence | Effort |
|---|---|---|---|---|
| 1 | Real-parser parse in both hosts (build gate and `Parse.Tests.ps1`) | Anything the Python lexer misreads; parse errors only one host reports | The lexer was the only parser for 1.5.2; the real parse takes 0.15 s to 0.3 s | Small |
| 2 | Pester corpus replay through the loader | Differences between `fettle_ref.py` and the engine on Windows; `quoteCases`, which nothing else checks on Windows | 79 of 614 cases already replayed, in and out of Pester (3.3) | Medium: an adapter per section |
| 3 | Mutation-suite portability (R12), and the suite run on Windows in every release | Checks that pass vacuously on one OS | 1 survivor (3.1) | Small |
| 4 | CIM timeout rule for reads, plus `-OperationTimeoutSec` on the 18 reads (17 `Get-CimInstance`, 1 `GetOwnerSid`) | Hangs in `-Analyze` and `-Doctor`, which already has a `wmi-not-answering` issue | 3.4 | Small |
| 5 | psbugs B14, B22 and B24, B5, B4, B3; B19 as a lint on catalog and list patterns | Open hive keys, culture keys, window-handler closures, enumeration faults, a `[` in a pattern from data | 3.4 counts | Medium |
| 6 | Cmdlet table with parameter types, generated by `Get-Command` in 5.1 and 7 on the test PC, and on Windows 7 SP1, 8.1 and 10 VMs; splats resolved to their keys where the hashtable is a literal | Missing cmdlets and parameters, and type errors like 3.5 | 3.5; Fettle supports Windows 7 SP1 to 11 | Medium |
| 7 | Doc check (version in one place, parameters, layout, examples) | A version that drifts between the canonical places: `Fettle.ps1:481`, `CHANGELOG.md:5` (newest heading), `README.md:5`, `README.md:351`, `README.md:370`, `REFERENCE.md:3`. REFERENCE also names 1.5.2 historically (lines 397, 653, 655, 659, 661), so the rule checks named lines, not every occurrence, as Palisade's K5 compares named places (script variable, script help, a README section, `docs/REVIEW.md`). | [MEASURED: grep for `1\.5\.2`] [VERIFIED: AIP-Palisade `tools/doccheck.py` line 20] | Small |
| 8 | XAML, binding and theme checks, GUI and CLI parity, tooltips | Broken themes; contrast failures; an About box out of step with LICENSE | Needed when the themes and About box land | Medium |
| 9 | .NET API table for the 4.5.2 floor | Members missing on Windows 7 SP1's .NET | 8 `Add-Type` calls: three compile C# from two sources (SafeFs at lines 1701 and 9428, `Fettle.Cred` at 7798), five load assemblies [MEASURED: AST]. The first draft's "14 lines" counted comments. | Large |
| 10 | PowerShell 2.0 parse gate, in a VM | Syntax newer than 2.0 that the pattern list in `ps_static_check.py` (lines 200 to 203) misses; without it, a Windows 7 user who never installed WMF 5.1 sees parse errors instead of the `#Requires -Version 5.1` message | The 2.0 engine is gone from Windows 11 24H2 and later, including this PC (1.2). Windows 10 22H2 still offers it as an optional feature, which needs .NET Framework 3.5 [INFERENCE: KB 5065506 names only Windows 11 24H2 and Server 2025]. Test: `powershell.exe -Version 2 -File .\Fettle.ps1 -List` must stop with the `#Requires` message and run nothing. | Small, once a VM exists |

Leave out: `compact.py`, Palisade's ATT&CK check beyond the id format, and every security-scope check.

PSScriptAnalyzer's `PSUseCompatibleCommands` rule can check commands against target profiles such as `win-48_x64_10.0.17763.0_5.1.17763.316_x64_4.0.30319.42000_framework`. It is disabled by default [VERIFIED: https://learn.microsoft.com/en-us/powershell/utility-modules/psscriptanalyzer/rules/usecompatiblecommands]. It is not installed here. It is an option for a second opinion on 5.1 and 7 compatibility, as a dev-only dependency, but it does not replace a table for Windows 7 SP1 [INFERENCE: its shipped profiles start at Windows Server 2012 and Windows 10 builds; ASSUMPTION: no Windows 7 profile, not checked]. It comes preinstalled (1.25.0) on GitHub's Windows Server 2025 runner image [VERIFIED: https://github.com/actions/runner-images/blob/main/images/windows/Windows2025-Readme.md].

**Where typed tables can come from.**

- **`Get-Command` on each machine.** It needs no licence and no network. On every test PC and VM, record each cmdlet's parameters with their types and parameter sets. This is the primary source.
- **The PlatyPS Markdown in MicrosoftDocs `PowerShell-Docs`.** It covers the core modules, and each parameter block has a `Type:` line, for example `Type: System.String[]` for `Remove-Item -LiteralPath` in `reference/5.1`. Its licence file is CC BY 4.0 [VERIFIED: `gh api repos/MicrosoftDocs/PowerShell-Docs`, `LICENSE.md` and `reference/5.1/Microsoft.PowerShell.Management/Remove-Item.md`].
- **The DISM, Storage and other Windows modules.** Their reference repository, `MicrosoftDocs/windows-powershell-docs`, returned HTTP 404 to both `gh api` and a web fetch on 2026-12-14, so its licence could not be checked [MEASURED]. Palisade hit the same wall and read those pages one by one on Learn. The Learn pages do show each parameter's type, for example on `Get-DiskImage`. Do not import them until the licence is known. Use `Get-Command` instead (Open questions).

### 5.3 Pester: version and suites

**Target Pester 5.x and write for Pester 6.**

- **5.x:** Every suite starts with `#Requires -Modules @{ModuleName='Pester'; ModuleVersion='5.5.0'; MaximumVersion='5.999.999'}`, as Palisade's do. 5.9.2 is installed for both hosts here [MEASURED].
- **Pester 6** supports Windows PowerShell 5.1 and PowerShell 7.4 and later [VERIFIED: https://pester.dev/docs/migrations/v5-to-v6] [VERIFIED: https://newreleases.io/project/github/pester/Pester/release/6.0.0, community] [VERIFIED: https://www.pr0mpt.com/2026-07-14-pester-v6-released/, community]. Its breaking changes, and the Pester 5 habit that avoids each one [VERIFIED: pester.dev migration guide]:

  | Pester 6 change | Write Pester 5 tests so that |
  |---|---|
  | `Assert-MockCalled` and `Assert-VerifiableMock` removed | only `Should -Invoke` and `Should -InvokeVerifiable` are used |
  | An empty or `$null` `-ForEach` throws | every `-ForEach` list is non-empty; a `BeforeDiscovery` that finds no data adds one failing case that says so |
  | Discovery and run are per file | each file is self-contained |
  | **A call that matches no filtered mock fails instead of running the real command** | every filtered mock of a command that deletes or writes has a default mock that throws (below) |
  | Duplicate `BeforeAll`, `BeforeEach`, `AfterAll` or `AfterEach` in one block throw | each block has at most one of each |
  | `<...>` in a test name is evaluated as an expression | test names use `<` only for `-ForEach` keys, never in literal text such as `<app>` |
  | Hidden folders are discovered | nothing under a dot-folder in `tests/` is a test file by accident |
  | `Set-ItResult -Pending` removed | `-Skipped` or `-Inconclusive` only |
  | Code coverage uses the Profiler tracer by default | coverage numbers are compared only within one Pester major version |
  | The v4 `Invoke-Pester` parameters and `CoverageGutters` removed; `None` tag means untagged | the runner uses `New-PesterConfiguration`; no tag is called `None` |

  Raising `MaximumVersion` then needs a run, not a rewrite.
- **Mock fall-through in Pester 5 is a hazard for a deletion tool.** Pester 5.9.2's own help says that when a call fails a mock's `-ParameterFilter`, "the original command implementation will be invoked instead" [VERIFIED: Pester 5.9.2 `Pester.psm1`, `Mock` help]. A filtered mock of `Remove-Item`, `Remove-ItemProperty`, `Stop-Process`, `Stop-Service` or a Fettle delete function therefore runs the real command when the filter does not match. Rule: every such mock has a default mock, with no filter, that throws "unexpected call". Pester 6 makes the failure the default.
- **Not 3.4.0.** It is the inbox module and is signed by Microsoft. Installing 5.x beside it needs `-SkipPublisherCheck -Force` [VERIFIED: https://pester.dev/docs/introduction/installation]. 3.4.0 has no `TestRegistry`: none of its module files mention it, and 24 mention `TestDrive` [MEASURED: `Select-String` over the 3.4.0 module folder]. It has no `BeforeDiscovery` and no `-ForEach` data, and its `Should Be` syntax is gone in 5.
- **Keep `-SelfTest`** as the smoke test that needs no Pester. Users run it; developers run Pester.

**TestDrive and TestRegistry.** `TestDrive` is a randomly named folder in the temp folder. It is cleaned up per container and per block. Use `$TestDrive` for .NET calls and `TestDrive:\` for cmdlets [VERIFIED: https://pester.dev/docs/usage/testdrive]. Pester 5.9.2 takes the folder from `[System.IO.Path]::GetTempPath()` [VERIFIED: Pester 5.9.2 `Pester.psm1`, `Get-TempDirectory`], and `GetTempPath` uses `TMP` first, then `TEMP` [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-gettemppathw]. A runner that sets both variables before Pester starts therefore moves TestDrive [INFERENCE: from the two sources; the experiment here turned TestDrive off rather than moving it].

`TestRegistry` lives under `HKCU\Software\Pester` [VERIFIED: https://pester.dev/docs/usage/testregistry]. Both are on by default in 5.9.2 [MEASURED: `[PesterConfiguration]::Default.TestRegistry.Enabled` is True]. The root key stays on purpose. Pester's source says it is "created once and then stays in place", because removing it "would cleanup remaining keys from cancelled runs, but could break parallel or nested runs" [VERIFIED: Pester 5.9.2 `Pester.psm1`, `Get-TempRegistry`; pester.dev does not say this]. The per-run keys of runs that did not finish stay too: 5 empty GUID subkeys exist here (1.2). A killed Fettle test run would leak `FettleTest-<guid>` keys and `fettle-*` temp folders the same way.

For registry tests use Fettle's own convention, `HKCU\Software\FettleTest-<guid>`, which `-SelfTest` already uses. Set `TestRegistry.Enabled = $false`, so a Fettle test run leaves no Pester key behind. Fettle's registry guard should be tested on the key its own self-test uses, not on a key whose shape Pester chooses.

**Start-of-run sweep.** Before any suite runs, the runner removes what earlier runs left. It touches only names that only Fettle's tests create:

- `HKCU\Software\FettleTest-<32 hex digits>` keys.
- `fettle-*-<32 hex digits>` folders from `-SelfTest` (prefixes such as `fettle-test-`, `fettle-probe-`, `fettle-safefs-`; lines 9712 to 10028), and leftover TestDrive folders, **only inside the redirected fixture root**.

It never sweeps GUID-named folders in a real `%TEMP%`, because other programs use such names too. It logs every removal.

**Suites.**

| Suite | Tags | What it tests | Fixture | Elevation |
|---|---|---|---|---|
| `Parse.Tests.ps1` | Pure | `ParseFile` errors in the current host; ASCII, BOM and CRLF; SHA256SUMS; one boundary line | none | either |
| `Corpus.Tests.ps1` | Pure | Every corpus section, through an adapter per section; the 17 `filesProbeCases` with trees run in `FsProbe.Tests` | none | either |
| `Guard.Tests.ps1` | Pure | Paths and registry guard, beyond the corpus: generated variants (case, `\\?\`, 8.3 names, trailing dots, `..`, mixed separators) | none | either |
| `SafeFs.Tests.ps1` | Fs | Deletes through SafeFs on real NTFS: junctions, symbolic links, hard links, streams, read-only, long paths, `[ ]` in names | TestDrive plus canaries | unelevated first |
| `FsProbe.Tests.ps1` | Fs | Builds each corpus `tree` in TestDrive and runs the real probe; the results must equal the corpus's `expect` | TestDrive | either |
| `Files.Tests.ps1` | Fs | The files engine end to end on a fixture catalog: token expansion, wildcard folders, `AgeHours`, counts and sizes | TestDrive, test `$Ctx` | unelevated |
| `Locks.Tests.ps1` | Fs, Locks; `UserImage` for the running-image cases | Restart Manager query; the holder verdicts; each files-in-use level (6.2) | TestDrive, child holders | unelevated; some cases elevated in the VM, never the `UserImage` cases (below) |
| `Registry.Tests.ps1` | Registry | Registry actions, export, import, SDDL round trip, value deletes; per-key ACL cases (an unreadable key reads as `unknown`) | `HKCU\Software\FettleTest-<guid>` | unelevated |
| `Orphans.Tests.ps1` | Registry | Resolver corpus; detection on fixture hives (6.4). No per-key ACL cases: an app hive cannot hold them. | `RegLoadAppKey` hive files in TestDrive, plus TestDrive targets | either |
| `AppCache.Tests.ps1` | Fs; `UserImage` for the owner-running cases | App-cache rules on fake app roots (6.1) | TestDrive | unelevated |
| `Leftovers.Tests.ps1` | Fs, Registry | Leftover matching (6.5) | TestDrive plus a fixture hive | unelevated |
| `Baseline.Tests.ps1` | Pure; `Live` for capture | Baseline diff (6.6); a read-only capture on this PC within a time budget | recorded manifests | unelevated |
| `Journal.Tests.ps1` | Fs, Registry | Every action writes a journal entry; `-Restore` returns the fixture to its prior state | TestDrive, test key | unelevated |
| `Cli.Tests.ps1` | Process | Usage errors exit 2 before any work: mode exclusivity (line 11491), `-All` without `-List`, `-RunFolder` without `-BugReport` | child process | unelevated, after the side-effect check in the VM (section 7) |
| `Help.Tests.ps1` | Pure | `Get-Help .\Fettle.ps1 -Full`: every parameter documented; every example parses and names only real parameters | none | either |
| `Gui.Tests.ps1` | Gui | The XAML loads in an STA runspace; every `FindName` resolves; theme contrast; the About text equals the LICENSE copyright line | none | either |
| `Policy.Tests.ps1` | Pure | Rules for the opt-in settings: off by default, absent from presets, level caps, no pre-approval of files-in-use levels 5 and 6, an orphan item needs an explicit id | catalog and settings data | either |
| `SelfTest.Tests.ps1` | VM | `-SelfTest` in a child process exits 0; the inventory diff shows only the self-test log | VM snapshot | both |

**Runner.** `tests/Invoke-FettleTests.ps1` starts Pester in a child process and:

- refuses to start unless `TMP` and `TEMP` for that child point at a fixture root outside the developer's profile (5.4, "Keep the developer's data out of reach"), and the root is empty or holds only swept leftovers;
- runs the start-of-run sweep;
- sets `Run.Path` to `tests/`;
- sets `Filter.ExcludeTag` to `VM` and `Elevated` unless asked for, and always to `UserImage` when the process is elevated;
- sets `TestRegistry.Enabled` to `$false`;
- loads the engine with `$ErrorActionPreference = 'Stop'` and `Set-StrictMode -Off` (3.3);
- writes results as NUnit XML to a folder outside the repository and outside every catalog root.

Run it once in each host, unelevated and then elevated, as Palisade does. The elevated pass runs in the VM.

**No user-writable images in elevated runs.** 6.1 and 6.2 start a copy of `PING.EXE` from TestDrive to stand in for a running app. TestDrive is user-writable, so any user process could swap the copy before an elevated run starts it. Tag those cases `UserImage` and never run them elevated. When an elevated case needs a running image, copy the binary into a folder whose ACL lets only Administrators write, compare its SHA-256 with the original in `%WINDIR%\System32`, and start it only if they match [INFERENCE: standard binary-planting defence].

Time budget: Pure and Fs suites under 5 minutes in 5.1. Palisade's 30 minutes are acceptable for a release, but not for every edit [INFERENCE].

**Test seam: roots come from `$Ctx`.** `Get-FettleContext` already computes the Windows, Program Files, ProgramData, profile and LocalAppData roots (lines 2172 to 2207 and 2561). But `[Environment]::ExpandEnvironmentVariables` is also called directly (line 2113) [VERIFIED: Fettle.ps1 1.5.2].

If every token and known folder is read from `$Ctx`, a test can build a `$Ctx` whose roots all point into `$TestDrive`. The real files engine then runs against fixtures, with no environment-variable tricks and no test switch in the shipped code. A static rule then allows `GetFolderPath` and `ExpandEnvironmentVariables` only in `Get-FettleContext` and the token expander (R5) [INFERENCE].

### 5.4 Testing a tool that deletes: layers of containment

Two independent fences:

- **The product's fence:** SafeFs `IsUnder`, the reparse checks, the root allowlist.
- **The test's own fence:** the harness refuses to run unless every root it passes resolves under the fixture root, and canaries prove that nothing outside changed.

A bug in one fence must not be able to delete real data.

| Layer | Contains | Needs | On this PC | Use it for |
|---|---|---|---|---|
| L0: pure corpus | Nothing touches the disk | PowerShell | yes | Decisions: guards, selection, verdicts, resolvers, diffs |
| L1: TestDrive fixture trees with canaries | A random folder in the temp folder, which the runner redirects to a fixture root off the developer's profile | Pester | yes, once a fixture root exists (see below) | SafeFs, files engine, app caches, holders, leftovers |
| L2: throwaway key and private hives | `HKCU\Software\FettleTest-<guid>`; hive files loaded with `RegLoadAppKey` | No privilege was needed in practice: it worked with a token that held only `SeChangeNotifyPrivilege`, at High integrity [MEASURED by the reviewer]. The API page states no privilege requirement either way, and Medium integrity is unmeasured. | yes [MEASURED] | Registry actions, export and import, orphan detection. Per-key ACL cases need the HKCU key, not an app hive (6.4). |
| L3: VHDX test volume | A separate NTFS (or FAT32 or exFAT) volume | Admin; `diskpart` to create the file, then the Storage cmdlets by disk number | Admin is available, but creating a volume changes the system: VM only | Cross-volume moves, 8.3 names, disk full, file systems without ACLs, hard links or POSIX delete; a fixture root for TestDrive |
| L4: VM snapshot | The whole machine | Host snapshots (QEMU), Hyper-V checkpoints, or Sandbox | This PC is itself a QEMU VM; snapshots are taken on the host | `-SelfTest`, `-Run`, `-Restore`, HKLM, restore points, services, level 2 and above |
| L5: Windows Sandbox | A disposable Windows that shares the host's build | AMD64 or Arm64; virtualization on; 4 GB RAM (8 recommended); 1 GB free disk; 2 cores; nested virtualization inside a VM. The current install page names no edition. [VERIFIED: Sandbox install page] | No: feature disabled; no VMX and no SLAT | A `-Run` of the non-Appx items against a fresh profile; smoke tests of new builds. Not Appx items: from 24H2, inbox Store apps are not available in Sandbox. |
| L6: Hyper-V VM with checkpoints | A full VM per Windows version | Pro or Enterprise, SLAT, VM Monitor Mode Extensions [VERIFIED: install-hyper-v] | No: feature disabled; no VMX and no SLAT [MEASURED: `Win32_Processor`] | The OS matrix: Windows 7 SP1, 8.1, 10, 11 |

**Keep the developer's data out of reach.** "Unelevated" protects `%WINDIR%` and `%ProgramFiles%`, not `%USERPROFILE%`. By default TestDrive sits in the real `%TEMP%`, inside `%LOCALAPPDATA%`. Fettle cleans both. On this PC the same `%TEMP%` also holds the agent session's scratch folder and other programs' temp files. A guard or token bug that escapes the fixture root by one level would land in a folder Fettle is built to empty. So:

- **In the VM:** fixture roots live on the VHDX test volume (L3). The runner sets `TMP` and `TEMP` for the Pester child to a folder on that volume.
- **Without a VM:** run the file-system suites as a dedicated local test account whose profile holds nothing of value, never as the developer.
- **Never** on the developer's own profile, even unelevated.

The runner checks this before it starts (5.3).

**Canaries (L1).** Before each test, the fixture builder places marker files at every boundary the guard must respect:

- a sibling of the root;
- the root's parent;
- the target of a junction inside the root that points outside;
- a file outside reached through a hard link inside (deleting the link removes one name; the canary's other name and data must survive);
- a file with a name that matches the pattern but sits outside (`Cache2` beside `Cache`);
- a file with an alternate data stream.

After each test the canary manifest (path, size, SHA-256, link count) must be unchanged. A change stops the whole run: "canary tripped" is a failure of Fettle's guard, not of the test [INFERENCE: modelled on the full scan before and after in Palisade's live-test runner].

**Hard fixture names.** Use names with spaces, `[` and `]` (wildcard traps), apostrophes, non-ASCII letters, paths beyond 260 characters, trailing dots and spaces (reachable only through `\\?\`), and case variants. 8.3 names are on for `C:` here [MEASURED], so a fixture can also reach a file by its short name. `LongPathsEnabled` is 1 here [MEASURED]. Long-path tests must also run in a VM where it is 0, because users' PCs differ.

These names, and deny ACEs, can defeat Pester's own TestDrive cleanup: `Remove-Item` on a TestDrive path cannot remove a name with a trailing dot or space, and a deny ACE blocks the delete [INFERENCE: Win32 path normalization strips trailing dots and spaces; only `\\?\` paths reach them]. Each test that creates such a fixture removes it itself in `AfterEach`: reset the ACL first, then delete through `\\?\`. The start-of-run sweep (5.3) is the backstop.

**Unelevated by default.** File-system suites run unelevated, so even a guard failure cannot reach `%WINDIR%` or `%PROGRAMFILES%`. Unelevated does not protect the profile: see "Keep the developer's data out of reach" above. Elevated runs happen in the VM.

**Side-effect oracle (L4).** For every mode that should change nothing (`-List`, `-Analyze`, `-ExportCatalog`, `-Doctor`), capture an inventory before and after, then diff. The inventory covers:

- file names, sizes and times under `%LOCALAPPDATA%`, `%TEMP%`, `%PROGRAMDATA%` and `%WINDIR%\Temp`;
- `reg export` of `HKCU\Software` and `HKLM\SOFTWARE\Fettle`;
- the event-log sources under `HKLM\SYSTEM\CurrentControlSet\Services\EventLog\Application`, and the newest records of the Application log;
- `PagingFiles` under `HKLM\SYSTEM\CurrentControlSet\Control\Session Manager\Memory Management`, and `AutomaticManagedPagefile` from `Win32_ComputerSystem`;
- shadow copies (`Win32_ShadowCopy`) and restore points;
- scheduled tasks and service start types.

Fettle's handlers change the page-file setting (lines 8136 to 8146) and delete shadow copies (lines 8249 to 8258), so an inventory without them would miss real changes [VERIFIED: Fettle.ps1 1.5.2].

Allowed differences are listed per mode. For example:

- `-Doctor` may create `%LOCALAPPDATA%\Fettle\runs`, or the `-LogRoot` folder when one is given (lines 6792 to 6797).
- Any mode may write `%LOCALAPPDATA%\Fettle\crash` if it crashes (the trap at lines 11473 to 11476). That is allowed in the diff, and is also a failure of the run.

For `-Run`, the oracle is stronger: the diff must equal the journal plus a fixed list of Fettle's own traces. Every removed file and key is in the journal, and nothing outside it changed.

After `-Restore`, the diff against the pre-run inventory must equal an **allowed-difference list**. It is not empty:

- the run folders of the run and of the restore;
- `HKLM\SOFTWARE\Fettle\Runs\<run>`;
- the `Fettle` event source under `HKLM\SYSTEM\CurrentControlSet\Services\EventLog\Application`, which an elevated run creates (lines 5297 to 5305), and the run's Application-log events. Nothing in Fettle deletes the source [VERIFIED: grep finds no `DeleteEventSource` or `Remove-EventLog`];
- a restore point, if System Restore was on;
- caches that applications recreate.

The first draft said "empty". That was wrong.

**VHDX test volume (L3, in the VM).**

The first draft gave a five-line `diskpart` script (`create vdisk`, `attach vdisk`, `create partition primary`, `format`, `assign`). That script formats whatever disk has diskpart's focus. If `attach` fails or focus is elsewhere, it formats the wrong disk. Its sources were also wrong: the current `create-vdisk` URL returns HTTP 404, and the `manage-virtual-hard-disks` page covers the Disk Management GUI, not diskpart. Use this sequence instead:

1. **Create the file only**, with a one-line `diskpart` script: `create vdisk file="<literal path>\fettle-test.vhdx" maximum=2048 type=expandable`. That line cannot touch an existing disk. The syntax is documented only on the archived Windows 7 and Server 2008 R2 page [VERIFIED: https://learn.microsoft.com/en-us/previous-versions/windows/it-pro/windows-server-2008-R2-and-2008/gg252579(v=ws.10)]. `diskpart` does not expand environment variables, so the runner writes the literal path [INFERENCE]. The Hyper-V module's `New-VHD` (absent here) or the `CreateVirtualDisk` API in `virtdisk.dll` (present) would also do.
2. **Attach** with `Mount-DiskImage -ImagePath <file> -NoDriveLetter`. It needs admin [VERIFIED: https://learn.microsoft.com/en-us/powershell/module/storage/mount-diskimage].
3. **Find the disk by its image**, not by focus: `Get-DiskImage -ImagePath <file> | Get-Disk`, Microsoft's own example [VERIFIED: https://learn.microsoft.com/en-us/powershell/module/storage/get-diskimage, example 4]. Check that its `BusType` is `File Backed Virtual`, that it has the expected size, and that its partition style is RAW. Stop on any mismatch [ASSUMPTION: the `BusType` value; check in the VM].
4. **Prepare that disk number only**: `Initialize-Disk -Number <n>`, `New-Partition -DiskNumber <n> -UseMaximumSize -AssignDriveLetter`, then `Format-Volume` on that partition [ASSUMPTION: parameter names as on the Storage module pages; check in the VM before the first use].

(The reviewer suggested "Mount-DiskImage, then Get-DiskImage | Get-Disk" without the creation step. `Mount-DiskImage` attaches an existing file and does not create one, so step 1 stays.)
- On the test volume only, `fsutil 8dot3name set <volume> 0|1` switches short names per volume, once the registry state is 2. Here it is 2 [VERIFIED: https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/fsutil-8dot3name] [MEASURED].
- Uses:
  - The fixture root for TestDrive and the canaries, off the system volume and the profile.
  - Files-in-use level 3 must refuse a move to another volume.
  - `WriteNew` rollback on a full 64 MB volume.
  - FAT32 and exFAT, which have no ACLs or reparse points, and no POSIX delete (6.2).
  - A "removable" or "not ready" drive for the orphan resolver.

**Windows Sandbox (L5, on a host with VT-x).**

- Enable it with `Enable-WindowsOptionalFeature -FeatureName "Containers-DisposableClientVM" -All -Online` [VERIFIED: Sandbox install page].
- A `.wsb` file sets `Networking` to `Disable`, `MemoryInMB` (raised automatically to a 2048 MB minimum), one `MappedFolder` for the repository with `ReadOnly` true, one writable `MappedFolder` for results, and a `LogonCommand` that runs the tests [VERIFIED: wsb configuration page]. `ReadOnly` defaults to false, and changes in a writable mapped folder persist on the host [VERIFIED: same page, as read by the reviewer].
- **The results folder must lie outside every catalog root, on both sides.** On the host, never under the profile or `%TEMP%`. In the Sandbox, never under a path Fettle cleans. Otherwise a `-Run` of every item inside the Sandbox deletes host files through the mapping, and those deletions persist.
- From 24H2, the `wsb` command line can start, exec, share, stop, list, connect and give the IP. `exec` returns only the exit code: "there is no support for process I/O" [VERIFIED: https://learn.microsoft.com/en-us/windows/security/application-security/application-isolation/windows-sandbox/windows-sandbox-cli]. Results must go to the mapped folder.
- `exec --run-as ExistingLogin` needs an active user session, which `wsb connect` creates. Otherwise only `--run-as System` works [VERIFIED: same page]. A test run as System acts on the system profile, so per-user items (most cache items) would test nothing. Connect first, or use `LogonCommand`, which runs after the sandbox user logs on [INFERENCE: from the wsb configuration page; check that it runs in that user's context].
- From 24H2, inbox Store apps (Calculator, Photos, Notepad, Terminal) are not available in Sandbox [VERIFIED: Sandbox install page]. Appx debloat items cannot be tested there.
- The Sandbox is a fresh profile on the host's build. That suits a `-Run` of every other item with nothing at stake.
- It is not a fresh install, so do not use it as the size baseline [INFERENCE: it shares the host's image; 01 says to capture the reference on a VM from the ISO].

**Hyper-V (L6).** Use standard checkpoints for tests, because they capture memory and the running state. Production checkpoints (the default) use VSS inside the guest and do not. Set `Set-VM -CheckpointType Standard`, then use `Checkpoint-VM` and `Restore-VMCheckpoint` [VERIFIED: https://learn.microsoft.com/en-us/windows-server/virtualization/hyper-v/manage/choose-between-standard-or-production-checkpoints-in-hyper-v]. Two traps from the same page, as read by the reviewer. Type `Production` silently falls back to a standard checkpoint when a production checkpoint fails; `ProductionOnly` does not. Applying a production checkpoint leaves the VM off. A test that depends on the type should set it explicitly and record it. Enable with `Enable-WindowsOptionalFeature -Online -FeatureName Microsoft-Hyper-V -All` [VERIFIED: https://learn.microsoft.com/en-us/windows-server/virtualization/hyper-v/get-started/install-hyper-v?pivots=windows].

**This PC.** L5 and L6 need VMX and SLAT inside this guest. Today the guest has neither: it runs the generic qemu64 CPU model (1.2). On a KVM host, nested virtualization is on by default from kernel 4.20 (`/sys/module/kvm_intel/parameters/nested`), and the guest needs `-cpu host` or `vmx=on` [VERIFIED: https://docs.kernel.org/virt/kvm/x86/running-nested-guests.html]. The same page warns that on AMD hosts, migrating or saving and loading an L1 guest while an L2 guest runs is undefined behaviour. If Sandbox or Hyper-V ever run inside this VM, take host snapshots only when no L2 guest is running [VERIFIED: same page, as read by the reviewer]. The host setup is unknown [ASSUMPTION]. Until it changes, L4 means snapshots on the QEMU host.

libvirt reverts internal qcow2 snapshots with `virsh snapshot-revert`. Sources disagree on whether internal snapshots of a running domain are supported, and Red Hat's RHEL 10 guide supports only external snapshots [VERIFIED: https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/10/html/configuring_and_managing_windows_virtual_machines/saving-and-restoring-virtual-machine-state-by-using-snapshots] [VERIFIED: https://wiki.libvirt.org/I_created_an_external_snapshot_but_libvirt_will_not_let_me_delete_or_revert_to_it.html, community]. Before the first destructive run, revert once to prove that the snapshot really restores this PC.

**Reverting the only Windows machine.** This PC is both the dev machine and the test machine. A host revert therefore also reverts the repository, any uncommitted work, and the agent session itself. `docs/research/` is untracked today (1.2). Before each revert:

1. Commit and push the notes and code, or copy them to the host.
2. Copy the run's results and logs off the VM, to a host folder or a results branch, after redaction (6.5).
3. Record in the run log which snapshot the revert returns to.

Better still, give destructive runs their own VM, cloned from a snapshot of this one, so the dev machine is never reverted [INFERENCE].

**Restore points are not a safety net for tests.** Palisade's CONTRIBUTING accepts "a checkpoint or restore point" before a change is tested [VERIFIED: AIP-Palisade `CONTRIBUTING.md` line 111]. For Fettle, only a VM snapshot counts:

- Fettle has items that delete restore points and shadow copies (`sto.restorepoints.old`, `sto.restorepoints.all`).
- System Restore is off here: 0 points, `RPSessionInterval` 0 (1.2).
- Restore points do not cover user files, which are most of what a cleaner touches [INFERENCE: System Restore protects system files, the registry and programs].

**Disposable CI VMs (optional, not a replacement).** GitHub-hosted runners give each job a new VM. Windows runners run as administrators with UAC disabled. Standard runners are free and unlimited on public repositories. The x64 labels are `windows-2022`, `windows-2025` and `windows-latest`; there is also `windows-11-arm` [VERIFIED: https://docs.github.com/en/actions/reference/runners/github-hosted-runners]. The Windows Server 2025 image ships Pester 5.9.0 and PSScriptAnalyzer 1.25.0 [VERIFIED: https://github.com/actions/runner-images/blob/main/images/windows/Windows2025-Readme.md]. Such a runner could run:

- the parser checks;
- the Pure and Fs suites;
- `-Run` and `-Restore` integration tests, on a machine that is thrown away afterwards.

Four limits:

- They are Windows Server images, not Windows 11 client. Client-only items (Appx, consumer features, Edge, Widgets) do not apply there.
- Elevated by default: an unelevated pass needs a separate standard user.
- `windows-11-arm` is ARM64, and Fettle's 64-bit check may not accept it [ASSUMPTION: not checked].
- Logs of a public repository are public, so print no machine details beyond what the image documents.

Treat CI as an extra layer that catches regressions early, never as the release test.

**Where the VM matrix comes from.**

| OS | Source | Notes |
|---|---|---|
| Windows 11 Enterprise (clean baseline) | The 90-day evaluation ISO from the Microsoft Evaluation Center | It offers version 26H2 (x64 and Arm64 ISOs) and LTSC 2024 (x64). It asks for registration, is aimed at IT professionals evaluating for an organization, and after expiry the PC shuts down every hour [VERIFIED: https://www.microsoft.com/en-us/evalcenter/evaluate-windows-11-enterprise]. Revert to a pre-expiry snapshot or reinstall. 26H2 matches this PC's version. |
| Windows 10 22H2 | Media from Microsoft's software-download site | Still offers the PowerShell 2.0 feature for the parse gate (5.2 row 10) [INFERENCE]. |
| Windows 7 SP1, Windows 8.1 | No longer offered as public downloads; volume licensing or a Visual Studio subscription | [community: https://learn.microsoft.com/en-us/answers/questions/1696638/why-is-the-page-to-download-windows-7-and-8-1-no-l] |

The Windows 7 SP1 and 8.1 VMs need WMF 5.1. On Windows 7 SP1 that needs .NET Framework 4.5.2 first, and WMF 3.0 must not be installed [VERIFIED: https://learn.microsoft.com/en-us/previous-versions/powershell/scripting/windows-powershell/wmf/setup/install-configure]. Take a Windows 7 snapshot before WMF 5.1 goes on. That state, with only PowerShell 2.0, is where the parse gate runs. These systems are out of support and unpatched, so keep them offline: no network adapter, or an isolated one [INFERENCE].

## 6. Testing the new features

### 6.1 App-cache rules with fake app folders

1. **Fixture spec.** A JSON tree spec, the format `filesProbeCases` already uses (`{"dirs":[...],"files":[...]}`, [VERIFIED: Fettle.ps1 1.5.2, corpus line 10897]), extended with sizes, times, attributes, links and holders. The same spec drives `fettle_ref.py`'s fake file system and the Pester builder. The two implementations must agree on every case (differential testing).
2. **Fake roots.** A test `$Ctx` maps `LocalAppData`, `RoamingAppData`, `ProgramData` and `UserProfile` to folders under `$TestDrive` (5.3). Builders create:
   - **A Chromium or Electron user-data root.** Cache folders (`Cache`, `Code Cache`, `GPUCache`, `DawnCache`, `ShaderCache`) must go. Data folders (`Local Storage`, `IndexedDB`, `Session Storage`, `Cookies`, `Preferences`) must stay. 03 sections 2.2 and 2.3 have the lists.
   - **A cache with `CACHEDIR.TAG`.**
   - **Inside a cache:** a symbolic link to a canary outside, a hard link, a read-only file, a 300-character path, and a file with an alternate data stream.
   - **A project folder** (`node_modules` in a "repository"). It is data, not a cache (04 section 3.10).
   - **A cache moved by configuration.** The location is read as data (04 section 3.1).
3. **Owner running.** Copy an inbox console program into the fixture under the app's EXE name and start it from there. This research did that with a copy of `PING.EXE` [MEASURED]. The item must report "skipped: <app> is running" and delete nothing. Stop the child afterwards. These cases carry the `UserImage` tag and run only unelevated: an elevated process must never start a binary from a user-writable folder (5.3).
4. **Assertions.** The set of deleted paths equals the expected set exactly; canaries are intact; the reported bytes equal the allocation of the deleted files, with each hard-linked file ID counted once (01 recommendation 9).

### 6.2 Files in use: child processes that hold files

A holder script (`tests/fixtures/Hold-FettleFile.ps1`) runs as a child `powershell.exe`, opens one or more files in one mode, writes a ready file with its PID, and sleeps. Tests wait for the ready file, not for a fixed time: start-up took 340 to 1015 ms here, the first start slowest; the reviewer measured 345 to 535 ms [MEASURED].

These are the raw results of a plain delete (`[IO.File]::Delete` and `Remove-Item`), the baseline every level builds on:

| Holder mode | Plain delete | Name still listed | Evidence |
|---|---|---|---|
| `FileShare.None` | `IOException` 0x80070020 (sharing violation) | yes | [MEASURED: test PC, build 26300, child holder] |
| `FileShare.Read` | `IOException` 0x80070020 | yes | [MEASURED] |
| `FileShare.ReadWrite` plus `Delete` | Deleted | no (POSIX semantics) | [MEASURED; reproduced by the reviewer] |
| Memory-mapped view kept; file and section handles closed | Deleted | no | [MEASURED; reproduced by the reviewer] |
| Folder held as the current directory | `IOException` 0x80070020 | yes | [MEASURED; reproduced by the reviewer] |
| Running image (a copy of `PING.EXE` started from the copy) | `UnauthorizedAccessException` 0x80070005 | yes | [MEASURED; not repeated by the reviewer] |

All rows are from the NTFS system volume of build 26300. POSIX delete semantics (`FILE_DISPOSITION_POSIX_SEMANTICS`) are documented in `FILE_DISPOSITION_INFORMATION_EX` [VERIFIED: https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/ntddk/ns-ntddk-_file_disposition_information_ex]. The page for `DeleteFile` does not mention them [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-deletefile, as read by the reviewer].

That `DeleteFileW` uses POSIX semantics by default on recent builds is reported only by community sources, and they disagree on the first build: Windows 10 1903, or 1909 (18363.657) in one Stack Overflow answer [community: https://github.com/python/cpython/issues/84324, https://atmarkit.itmedia.co.jp/ait/articles/2210/05/news006.html, https://mail.openjdk.org/pipermail/jdk-dev/2019-May/002816.html, https://postgresql.org/message-id/2953340.1630878900%40sss.pgh.pa.us]. They agree that it applies to local NTFS only.

So the matrix needs an expected column per file system, not one per OS:

- **NTFS on builds where POSIX delete is the default** (reportedly 1903 or 1909 and later): as the table above.
- **NTFS on older builds, including Windows 7 SP1 and 8.1:** the `ReadWrite` plus `Delete` row may show the legacy "delete pending": the name stays listed until the holder closes.
- **FAT32 and exFAT** (the VHDX test volume, L3): legacy semantics on every build [INFERENCE: POSIX delete is an NTFS feature].
- **Network shares:** whatever the server implements.

Each of these is measured before it becomes an assertion.

Expected outcome per level, for the levels proposed in 05 section 11.3:

| Holder | Level 0 Report | Level 1 Ask to close | Level 2 Delete at restart | Level 3 Move aside | Level 5 End programs |
|---|---|---|---|---|---|
| `None` or `Read` | Reported with the holder's name and PID; not deleted | Holder variant with a window (WinForms) closes and the file is deleted; the console holder is reported | VM only: queued; the HKLM value is checked; deleted after a restart | Moved into the held pending folder, if the rename is allowed; otherwise reported | Own child ended after confirmation; deleted |
| `ReadWrite` plus `Delete` | Deleted; bytes counted as "freed when the holder closes" (05) | n/a | n/a | n/a | n/a |
| Mapped view | As 05 decides for flag 0x17: refused and reported | as `None` | as `None` | Moved | as `None` |
| Current directory | Reported (Restart Manager misses it; 05 adds the FPI query) | as `None` | as `None` | Not applicable to folders: reported | as `None` |
| Running image | Reported | as `None` | as `None` | Moved by handle into the pending folder (05 E8); deleted on the next run after the child ends | as `None` |

Only the plain-delete column above was measured here. The expected outcomes per level come from 05; the first run of `Locks.Tests.ps1` confirms or corrects each cell before it becomes an assertion [INFERENCE: a test should not encode an unmeasured expectation as fact].

Test rules:

- Level 4 (stop services) and level 6 (close handles) run only in the VM, against a service and processes the test created. Never against Windows services.
- Level 5 ends only processes the test started. The never-touch decision (protected, critical, session 0, the name list) is tested in `Policy.Tests` with fake process records, never with real system processes.
- Caps (05: level 3, 200 files and 2 GB; level 5, 5 programs) are tested with **one** holder child that holds 201 files, and with 6 holder children. 201 `powershell.exe` children would exhaust this 4 GB VM [INFERENCE: each child takes tens of MB].
- Each action must leave a journal record with the fields 05 section 11.5 lists.

### 6.3 What changes in Fettle to make 6.1 and 6.2 testable

- Engine functions take roots and holders as parameters, not globals. 1.5.2 already passes `$Ctx` almost everywhere.
- A process-identity record (PID, start time, image path) is passed to the decision functions, so tests can feed fake records [INFERENCE].
- No test switch, test root or bypass goes into the shipped guard. Tests change only the inputs the guard receives (`$Ctx`, catalog items), never the guard [INFERENCE: a bypass in a cleaner is a deletion bug waiting to happen].

### 6.4 Registry orphans: fixture hives and a test key

**Detection on private hives.** `RegLoadAppKeyW` loads a hive file as a private application hive [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/api/winreg/nf-winreg-regloadappkeyw]:

- It loads under "a special root that cannot be enumerated", not under HKLM or HKU. The only way in is the returned handle.
- The file must have been written by `RegSaveKey` or `RegSaveKeyEx`, or not exist yet; a missing file is created empty.
- **All keys in the hive must have the same security descriptor**, or the load fails. `RegSetKeySecurity` cannot be used on any key inside it.
- With `REG_PROCESS_APPKEY`, no other caller can load the hive while it is loaded.
- It unloads when the last handle closes.
- On Windows 7 and earlier, a process can load only one such hive at a time; Windows 8 and later allow several.

The page does not say which privileges the call needs. The first draft's "it needs no privileges" was tagged as if the page said so; it does not. In practice the call worked for the reviewer from a `runas /trustlevel:0x20000` child whose token held only `SeChangeNotifyPrivilege`, still at High integrity [MEASURED by the reviewer]. A Medium-integrity run is still unmeasured (Open questions).

By contrast, `RegLoadKeyW` needs `SE_RESTORE_NAME` and `SE_BACKUP_NAME` and loads only under HKLM or HKU [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/api/winreg/nf-winreg-regloadkeyw].

Measured here, in PowerShell 7.7.1 in an elevated session:

- **Setup.** `Add-Type` declared `RegLoadAppKeyW` (access `0xF003F`) and wrapped the handle with `RegistryKey.FromHandle(new SafeRegistryHandle(h, true))`. The hive file was in the scratch folder.
- **Speed.** Creating, writing, reading and closing the hive took 88 ms. The hive file was 8,192 bytes, plus `.LOG1` and `.LOG2`.
- **Detection.** The fixture held two Uninstall entries, one whose `InstallLocation` was missing. The test detected the orphan `{00000000-FE77-1E00-0000-000000000001}`.
- **Isolation.** No key appeared under HKU or HKLM.
- **Persistence.** After a reload, both entries were still there.
- **Cleanup.** The hive files were deleted afterwards.

[MEASURED: test PC, build 26300]. The reviewer repeated it from a reduced token (above): it created, wrote and read an Uninstall key, and the hive was again 8,192 bytes plus `.LOG1` and `.LOG2`.

Design consequences:

- The orphan resolver and the category scanners take a `RegistryKey` root as a parameter. In production the root is `HKCU` or `HKLM` in the right view; in tests it is the private hive. A fixture hive mirrors the real paths under its root (`Software\Microsoft\Windows\CurrentVersion\Uninstall`, `Software\Classes\CLSID`, `App Paths`, `Run`). The shape rules (06 R4) are then tested on real key paths relative to the root [INFERENCE].
- **What an app hive cannot hold.** Every key in it shares one security descriptor. So the resolver's per-key ACL cases cannot be built there: a key the user cannot read, which must read as `unknown`, or a key with an explicit deny ACE. Those cases run on `HKCU\Software\FettleTest-<guid>` (`Registry.Tests`), or on HKLM in the VM.
- Fixture targets live in TestDrive, in five states:
  - **Present.**
  - **Missing.**
  - **Access denied.** A folder with a deny ACE for the current user; it must read as `unknown`, not `missing` (06 R3).
  - **Network.** A UNC path through a mocked drive-type function, never a real network timeout.
  - **Removable or not ready.** A mock, or the VHDX in the VM.
- Removal, export and restore cannot use the private hive. `reg export` cannot see it [INFERENCE: it is not in the namespace]. These tests run on `HKCU\Software\FettleTest-<guid>` with the same relative shapes. HKLM tiers, restore points and SDDL re-application run in the VM.
- `offreg.dll` can build hive files offline. It is present here, but Microsoft documents it as a WDK redistributable [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/devnotes/offline-registry-library-portal] [MEASURED: present in `%WINDIR%\System32`]. `RegLoadAppKey` is enough; do not depend on `offreg.dll`.
- Corpus: 06 R8 lists the resolver cases (quoting, `%1`, `@` resources, WOW views, Sysnative, `\??\`, darwin descriptors, AppX ProgIDs). Each must exist in `fettle_ref.py` and replay in Pester. Add mutants that treat `unknown` as `missing` and that drop the WOW check.

### 6.5 Uninstall leftovers

- **Pure matcher corpus.** The identity of an uninstalled program (DisplayName, Publisher, InstallLocation, UninstallString, MSI ProductCode, package family) is matched against candidate folders and keys. Required cases:
  - Version numbers and "(x64)" in names.
  - Vendor aliases.
  - **Two products from one vendor.** Removing product A must not flag the vendor folder that product B still uses.
  - User documents (`Documents\<App>`). These are data and are never offered.
  - Folders still referenced by a service, a task, a Run value or another product's Uninstall entry. These have a live owner (01, the "three tests").
- **Fixture.** Uninstall entries in a fixture hive, plus fake install and data folders under the TestDrive roots. "Uninstalling" removes the entry and the install folder and leaves the rest.
- **Ground-truth oracle (VM).** For each test app:
  1. Capture the inventory (5.4).
  2. Install the app.
  3. Use it once.
  4. Uninstall it with its own uninstaller.
  5. Capture again.

  The leftovers are the second inventory minus the first, after a noise list (Prefetch, logs, MUICache, `%TEMP%`, Windows Search). Fettle's detector is scored against that set for precision and recall, per app. Choose at least one app per installer type: MSI, an EXE installer (NSIS or Inno), a per-user Electron or Squirrel app, and an MSIX app.
- **What gets committed from the oracle.** Raw inventories and `reg export` files of `HKCU` can hold tokens, e-mail addresses, recent-file names and other personal data, which redacting the PC and user names does not remove. Commit only:
  - the filtered path lists for the test apps, in environment-variable form (`%LOCALAPPDATA%\<App>\...`);
  - the registry key paths, without value data;
  - the noise list.

  Raw captures stay outside the repository, on the VM or the host [INFERENCE].

### 6.6 Baseline comparison

- **Pure diff corpus.** Input: a reference manifest (the `fettle.baseline/1` format proposed in 01, recommendation 12) and an inventory. Output per entry: same, added (user or OEM), missing, or grown. Required cases:
  - **A build with no manifest.** The result is "no reference for this build", never "everything is extra".
  - **Language packs and Features on Demand.**
  - **Inbox apps the user removed.** Report them as missing, and never as junk.
  - **Normalized versions, GUIDs, SIDs and language tags** (01).
  - **Thresholds for "grown".**
- **Labels only.** A test asserts that the diff never selects an item for deletion. 01 says the reference labels and does not delete.
- **Live capture (`Live` tag).** It is read-only and must finish within a time budget on this PC. This PC was installed on 2026-12-11 and is close to fresh [MEASURED]. A snapshot taken on the host now would make it a useful reference image, before more tools land on it.

## 7. The first real run of Fettle 1.5.2 on Windows

Run in order. Stop at the first unexpected result, copy the results off, revert, and record it. Steps 1 to 4 were done in this research. Steps 5 to 14 need a host snapshot of this PC first; this PC is itself a VM, and a revert also reverts the repository and the agent session (5.4, "Reverting the only Windows machine"). Better, run them in a clone of this VM. Run each mode in Windows PowerShell 5.1 unelevated, then elevated. Then run it from PowerShell 7, which relaunches into 5.1, and from PowerShell 7 with `-NoRelaunch`. Record which PowerShell 7 package each run used: the one here is MSIX.

| Step | Command | Writes or changes | Pass when | Status |
|---|---|---|---|---|
| 1 | `Get-FileHash .\Fettle.ps1 -Algorithm SHA256`, compared with `SHA256SUMS`; `Get-Item .\Fettle.ps1 -Stream *` | nothing | Hash matches; no `Zone.Identifier` | Done: matches, no stream [MEASURED] |
| 2 | `ParseFile` in `powershell.exe` and `pwsh` | nothing | 0 errors | Done: 0 and 0 [MEASURED] |
| 3 | `python -I -B dev\lint_catalog.py`, `ps_static_check.py`, `ps_audit.py`, `mutation_lint.py`, with `FETTLE_EXTRACT_DIR` set to a scratch folder | the extract folder only | 0 errors; all mutants killed | Done: 1 survivor, explained in 3.1 [MEASURED] |
| 4 | AST loader and corpus replay (3.3) in both hosts, plain and inside Pester 5.9.2 | nothing (Pester with TestDrive and TestRegistry off) | All cases pass | Done for 79 of 614 cases [MEASURED] |
| 5 | Commit and push the notes. Take a host snapshot. Capture the inventory (5.4, including event-log sources, page-file settings and shadow copies). | the inventory file, outside the repo | Snapshot revert proven once, with results copied off first | To do |
| 6 | `.\Fettle.ps1 -List -All`, then `-List -Preset deep` | nothing expected | Exit 0; empty inventory diff; time recorded | To do |
| 7 | `.\Fettle.ps1 -ExportCatalog <scratch>\catalog.csv` | that file | Exit 0; row count equals the help's item count | To do |
| 8 | `.\Fettle.ps1 -Doctor`, then `-Doctor -LogRoot <scratch>\logs` | creates `%LOCALAPPDATA%\Fettle\runs` (or the `-LogRoot` folder); a probe file is written and deleted | Exit 0 or 1 with findings that are true for this PC: no restore points and System Restore off (measured), no Secure Boot (SeaBIOS). The inventory diff shows only the run folder. | To do |
| 9 | `.\Fettle.ps1 -SelfTest`, in each host and elevation | `%LOCALAPPDATA%\Fettle\selftest\*.log`; temporary folders, a junction and `HKCU\Software\FettleTest-<guid>`, all removed by the test | Exit 0; inventory diff shows only the log | To do |
| 10 | `.\Fettle.ps1 -Analyze -Preset safe`, then `-Preset deep`, then each category | a run folder | Exit 0; nothing deleted (inventory diff); the "would free" sizes compared with 02 and 03 | To do |
| 11 | `.\Fettle.ps1 -Run -Preset safe -Force`, elevated | the safe items; the journal; `HKLM\SOFTWARE\Fettle\Runs`; the `Fettle` event source and Application-log events | Inventory diff equals the journal plus Fettle's own traces (5.4); the restore-point step reports System Restore as off, and does not fail silently | To do |
| 12 | `.\Fettle.ps1 -Run -Include <one feature item> -NoRelaunch` from `pwsh`: the MSIX package here, and an MSI-installed PowerShell 7 in a VM | one optional feature | Shows whether 3.5's PowerShell 7 failure affects `Disable-FettleFeature`, and whether it depends on the install type | To do |
| 13 | `.\Fettle.ps1 -Restore <run folder>` | reverses step 11 | The diff against step 5 equals the allowed-difference list (5.4): run folders, `HKLM\SOFTWARE\Fettle\Runs`, the `Fettle` event source and its events, caches apps recreate. Anything else fails. | To do |
| 14 | `.\Fettle.ps1` (the window): Analyze, then close | a run folder | Window opens in both themes; no crash log in `%LOCALAPPDATA%\Fettle\crash` | To do |

After step 14, copy the results and logs off the VM, then revert to the snapshot. Write a `docs/REVIEW.md` section titled "1.5.2: first run on Windows" (machine, hash, results per step and host, "Not run"). Screenshots and logs that name the PC or user stay out of the repository, or are redacted first.

## 8. CONTRIBUTING.md outline for Fettle

Adapted from Palisade's, for a cleaner.

1. **What Fettle is and is not.** Fettle removes caches, temporary files, leftovers and optional software, with an undo journal. It does not change security settings or harden Windows; that is Palisade. A change that adds security scope belongs there.
2. **Test machines.**
   - **Windows 11 test machine (this PC).** Windows 11 Enterprise 26H2, build 26300; a QEMU VM with SeaBIOS (no UEFI, no Secure Boot); 8 vCPUs, 4 GB; workgroup; no VBS. No Windows Sandbox and no Hyper-V: the guest has no VMX and no SLAT. Snapshots are taken on the host. No PowerShell 2.0 engine.
   - **Wanted:** a Windows 10 22H2 VM as the second machine (it can also run the PowerShell 2.0 parse gate), Windows 7 SP1 and 8.1 VMs for the floor Fettle supports, and a clean Windows 11 Enterprise VM from the evaluation ISO as the baseline. Sources in 5.4.
   - **Tools on the test machine:** Windows PowerShell 5.1, PowerShell 7.7.1 (the MSIX package; add an MSI-installed PowerShell 7 in a VM), Pester 5.9.2 for both hosts, Python 3.13, git and gh.
   - **Optional:** GitHub-hosted Windows runners for early regression runs (5.4). They never replace the Windows 11 run.
3. **Sessions and branches.**
   - One session per machine.
   - Branches `claude/win11-<topic>` and `claude/win10-<topic>`.
   - Never commit to `main`.
   - Open a draft PR with a "Tested on" section; the other machine adds its results as a comment.
   - Only the owner merges. No auto-merge.
4. **Rules for the dev machine.**
   - Never run `-Run`, `-Restore`, `-SelfTest` or the window outside a snapshot.
   - Before any revert, commit and push, and copy results and logs off the VM. A revert also reverts the repository and the agent session.
   - A restore point is never the safety net; only a VM snapshot is.
   - File-system tests never use the developer's profile as their fixture root. Use the VM's test volume, or a dedicated test account.
   - Experiments go under the session scratch folder.
   - Dev tools write only inside the repository's ignored `dev/.out/` (R11).
   - Nothing committed names the PC or the user. Use environment-variable paths. Redact screenshots. From VM oracles, commit only filtered path lists (6.5).
5. **Layout and the build.**
   - `src/`, `data/` and `dev/build.py`.
   - Never edit `Fettle.ps1` by hand.
   - Byte rules: BOM, ASCII, CRLF; `SHA256SUMS` in LF.
   - `.gitattributes`.
   - After a merge, rebuild; never merge `Fettle.ps1` by hand.
6. **Checks before a PR**, with expected results and times from this machine: lint 1 s, static check 4 s, audit 1 s, mutation 267 to 291 s, parse under 1 s, Pester Pure and Fs suites. Run them in both hosts, unelevated and elevated (the elevated pass in the VM, without `UserImage` cases).
7. **Pester.** The runner, the tags (`Pure`, `Fs`, `Registry`, `Locks`, `Gui`, `Live`, `VM`, `Elevated`, `UserImage`), the version range, the Pester 6 rules, throwing default mocks for every destructive command, and the start-of-run sweep (5.3).
8. **VM tests.** Snapshot, inventory, run plan (section 7), inventory diff against the allowed-difference list, copy results off, revert. Sandbox mapped folders outside every catalog root.
9. **Versions.**
   - The version lives in one place in `src/`; the doc check verifies the copies in README, CHANGELOG and REFERENCE.
   - A PR that changes `Fettle.ps1` takes a new version. Docs-only and tests-only PRs take none.
10. **Review record.** `docs/REVIEW.md`, one section per release: What changed, Decided, Checked (machine, hash, Pester counts per host and elevation, VM runs, Not run).
11. **Releases.** Tag `v<version>`; attach `Fettle.ps1` and `SHA256SUMS` taken with `git show`; optionally a reproducible zip.
12. **Data sources and licences.**
    - winapp2.ini is CC BY-SA 4.0 and is never bundled (help, line 293).
    - Facts only from BleachBit (GPL-3.0) and CCleaner (proprietary); never their code or data.
    - Cmdlet tables from MicrosoftDocs `PowerShell-Docs` are CC BY 4.0 (names and types). Nothing from `windows-powershell-docs` until its licence is checked; generate those tables with `Get-Command` instead.
    - The WPF API table from dotnet/wpf is MIT.
13. **The About box and copyright.** The About text comes from one constant, which the doc check compares with `LICENSE`. The holder is TRUValue Information Security (settled 2026-12-14).

## Recommendations for Fettle

| # | Change | Kind | Default | Risk to users | Guardrails | Evidence |
|---|---|---|---|---|---|---|
| R1 | `dev/build.py` and the `src/` split (5.1). The first split reproduces the 1.5.2 hash. | Tooling | n/a | none (same bytes) | `--check` fails when the shipped file differs from a fresh build; build twice, compare | 3.2 byte facts |
| R2 | `-EngineOnly` and `src/89_boundary.ps1`. Under it: no relaunch; host checks throw instead of exit. | Engine | off | none | Exactly one boundary line; tests use only functions above it (build check) | 3.3; Palisade B12 |
| R3 | Until R2: `tests/Load-FettleEngine.ps1` (AST loader). It sets `$ErrorActionPreference = 'Stop'` and `Set-StrictMode -Off` before loading (lines 375 and 472), sets `$script:FettleScriptPath` to the real file, and refuses a `$script:` data line that calls any command outside an allowlist (today only `New-Object`). | Tests | n/a | none | Loads only engine-region functions and `$script:` data; reports anything skipped; a test compares its function list with the `-EngineOnly` boundary's once R2 exists | 3.3: 294 functions; 79 cases pass in both hosts, in and out of Pester; `It` runs under `Continue` without the preference lines |
| R4 | Pester suites (5.3), Pester 5.5 to 5.999, written to the Pester 6 rules (5.3 table); `TestRegistry` off; runner with tags; a start-of-run sweep of `FettleTest-<hex>` keys and `fettle-*-<hex>` folders inside the fixture root only | Tests | n/a | none | `Policy.Tests` proves opt-in settings stay opt-in; a staleness check fails tests that name missing functions; the sweep logs every removal and never touches a real `%TEMP%` | 5.3; Pester leaked 5 keys here |
| R5 | All roots and tokens come from `$Ctx`. `GetFolderPath` and `ExpandEnvironmentVariables` only in `Get-FettleContext` and the token expander. | Engine | n/a | low (refactor) | Static rule; corpus and Pester must stay green | Lines 2113, 2172 to 2207, 2561 |
| R6 | Fixture builders from the corpus `tree` spec; canary manifest; fail-fast "canary tripped". Fixture roots off the developer's profile: the runner sets `TMP` and `TEMP` for the Pester child to the VM's test volume, or runs as a test account. | Tests | n/a | none | Harness refuses roots outside the fixture root, and refuses a fixture root under the developer's profile; tests that create deny-ACE, trailing-dot or long-path fixtures remove them in `AfterEach` through `\\?\` | 5.4 |
| R7 | Holder harness for files in use; expected outcomes per level and per file system (6.2) | Tests | n/a | none | Only processes the test started; levels 4 and 6 in the VM only; one child holds the 201 files of the cap test; `UserImage` cases never run elevated | Measured holder table |
| R8 | Orphan resolver takes a `RegistryKey` root; fixture hives with `RegLoadAppKey`; export, restore and per-key ACL tests on `HKCU\Software\FettleTest-<guid>` | Engine and tests | n/a | none | No test bypass in the guard; no ACL cases in app hives (one security descriptor per hive) | 6.4, measured |
| R9 | Side-effect oracle for read-only modes, and journal-equals-diff for `-Run`, in the VM. The inventory covers event-log sources, the Application log, page-file settings and shadow copies. | Tests | n/a | none | Allowed differences listed per mode; after `-Restore` the list names the run folders, `HKLM\SOFTWARE\Fettle\Runs` and the `Fettle` event source | 5.4; lines 5297 to 5305, 8136 to 8146, 8249 to 8258 |
| R10 | `-OperationTimeoutSec` on the 18 CIM **reads**, 17 `Get-CimInstance` and the `GetOwnerSid` call at line 2130 (30 s; 15 s for the Doctor's WMI probe); a read timeout yields "unknown", never "absent". **No short timeout on the 4 writes**: `CreateRestorePoint` (line 5283) often runs longer than 30 s, and a client-side timeout on `Set-CimInstance` (page file) or `Remove-CimInstance` (shadow copies) can report failure for a change that completed on the server. Writes keep the server default or a long limit; a write that times out is reported as "unknown, check", and the run does not go on as if a restore point exists. | Engine | on | low | Static rule for reads; a second rule that flags a short timeout on a CIM write | 3.4 [VERIFIED: `-OperationTimeoutSec` "specifies the amount of time that the cmdlet waits for a response", PowerShell-Docs `reference/5.1/CimCmdlets/Invoke-CimMethod.md`] [INFERENCE: the server keeps working after the client stops waiting] |
| R11 | `ps_static_check.py` extracts to `dev/.out/` (git-ignored) unless `FETTLE_EXTRACT_DIR` is set. No dev tool writes outside the repository. | Tooling | n/a | none | | 1.3, line 214 |
| R12 | Mutation case `literal-case-insensitive`: give the reference an injected listing; report a mutant that cannot be killed on this OS as "not applicable here", never as a pass. README's "205 of 205" and "570 test cases" lines say on which OS they were measured, and give the corpus as 614 cases, of which the Python reference replays 570. | Tooling and docs | n/a | none | Run the suite on Windows for every release | 3.1, 2.3 |
| R13 | `-Doctor` help: say it creates the run folder (or the `-LogRoot` folder) and writes a probe file, or probe only an existing folder | Docs or engine | n/a | none | | Lines 199 to 206, 6792 to 6797 |
| R14 | `Disable-FettleFeature`: fall back to `dism.exe` when the cmdlet throws a COM error under PowerShell 7 (after step 12 confirms the failure, for the MSIX and the MSI install) | Engine | on | low | Only for `COMException` "Class not registered"; keep the exit-code handling | 3.5 |
| R15 | psbugs rules B14, B22 and B24, B5, B4, B3, then the rest of B2 to B25. B19 becomes a lint on catalog and list data: a `[` or `]` in a wildcard pattern must be escaped or rejected. | Tooling | n/a | none | Each rule proven on seeded defects first, as Palisade and `mutation_lint` do | 3.4 counts |
| R16 | Cmdlet tables with parameter types, generated by `Get-Command` in each host and each VM OS; splats with a literal hashtable resolved to their keys; replaces the hand list in `GUARDED_CMDLETS` | Tooling | n/a | none | Only `PowerShell-Docs` data (CC BY 4.0) may be imported; nothing from `windows-powershell-docs` until its licence is known | 3.5, 5.2 |
| R17 | Doc check: one version in named canonical lines (not every occurrence: REFERENCE names 1.5.2 historically), parameters, layout, examples, About text equal to `LICENSE` | Tooling | n/a | none | | 5.2 row 7 |
| R18 | `docs/REVIEW.md`, starting with the 1.5.2 first-run section; `CONTRIBUTING.md` (section 8) | Docs | n/a | none | | 2.6 |
| R19 | With the themes and About box: XAML, binding and contrast checks; an icon test (decodes at 16, 32, 48, 256 px) | Tooling | n/a | none | | 2.2 |
| R20 | Freeze `-Doctor`'s security-posture section: no new checks or tests there; ask the owner whether to remove it | Scope | n/a | none | Point users to Palisade for posture | Help lines 199 to 206 |
| R21 | A default mock that throws, for every mocked command that deletes or writes (`Remove-Item`, `Remove-ItemProperty`, `Stop-Process`, `Stop-Service`, Fettle's delete functions) | Tests | n/a | none (prevents real deletes) | A static check over `tests/`: a filtered `Mock` of a listed command without an unfiltered sibling fails the build | 5.3 [VERIFIED: Pester 5.9.2 `Mock` help] |
| R22 | `UserImage` tag: no binary copied into a user-writable folder is started by an elevated run. Elevated cases that need a running image copy it to an Administrators-only folder and check its SHA-256 first. | Tests | n/a | none | The runner adds `UserImage` to `ExcludeTag` whenever it is elevated | 5.3, 6.1, 6.2 |
| R23 | Snapshot discipline: commit and push, and copy results off, before every revert; destructive runs in a clone of the dev VM; restore points never count as the safety net | Process | n/a | none | CONTRIBUTING rule; the run log names the snapshot | 5.4 |
| R24 | Windows Sandbox: the repository is mapped read-only, and the writable results folder lies outside every catalog root on host and guest; tests run in the user session (`connect` or `LogonCommand`), not as System; no Appx items | Tests | n/a | none | The `.wsb` generator refuses a results path under the profile, `%TEMP%` or any catalog root | 5.4 |
| R25 | VHDX test volume created by file, then prepared by disk number from `Get-DiskImage \| Get-Disk`, never through diskpart's focus | Tests | n/a | none | Stop unless the disk is the attached image, of the expected size, and RAW | 5.4 |
| R26 | PowerShell 2.0 parse gate in a Windows 7 SP1 (before WMF 5.1) or Windows 10 VM: the file must stop at `#Requires -Version 5.1` and run nothing | Tooling | n/a | none | Per release | 5.2 row 10; `ps_static_check.py` lines 200 to 203 |
| R27 | Oracle results: commit only filtered path lists in environment-variable form, key paths without data, and the noise list; raw inventories and HKCU exports stay off the repository | Process | n/a | none (privacy) | Review of every committed oracle file | 6.5 |
| R28 | Optional CI on GitHub-hosted Windows runners: parser, Pure and Fs suites, and `-Run`/`-Restore` integration | Tooling | n/a | none | Never replaces the Windows 11 run; a separate standard user for the unelevated pass | 5.4 |

## Open questions

1. **The copyright line in the About box.** `LICENSE` in Fettle now reads "Copyright (c) 2026 TRUValue Information Security", set by commit 47238b9 ("License: copyright holder is TRUValue Information Security"). Palisade's `LICENSE` names the same holder. The task context's note about a different name is out of date. No other file in the repository, `Fettle.ps1` and README included, carries a copyright line today [MEASURED by the reviewer: grep for "Copyright"]. Settled on 2026-12-14: the owner chose TRUValue Information Security, with the year from `LICENSE`.
2. **Nested virtualization.** Can the QEMU host expose VMX and SLAT (`-cpu host` or `vmx=on`) to this guest? Without them, Windows Sandbox and Hyper-V stay unavailable here. Is the host Intel or AMD (on AMD, no host snapshot while an L2 guest runs)? Do host snapshots of this VM revert reliably while it is running? Can destructive runs use a clone of this VM, so the dev machine is never reverted?
3. **A second test machine.** A Windows 10 22H2 VM, plus Windows 7 SP1 and 8.1 VMs for the floor Fettle claims to support. Who provides them, and where do they run?
4. **Python tooling.** Keep the dev tools stdlib-only? This note says yes. Palisade's tree-sitter dependency serves only its compact build.
5. **A compact build.** This note says no. Confirm.
6. **offreg.dll.** Never as a shipped dependency (WDK redistributable). Is it acceptable in tests? This note says it is not needed.
7. **PSScriptAnalyzer on the dev PC.** As a second opinion for `PSUseCompatibleCommands`, or not at all?
8. **Elevated test runs.** Every suite elevated and unelevated, as Palisade does? Or file-system suites unelevated only, with elevated runs confined to the VM, as this note proposes?
9. **Pester 6.** When to raise `MaximumVersion`. Pester 6 needs PowerShell 7.4 or later for the 7.x host; 7.7.1 is installed here.
10. **`-Doctor` security posture.** Keep it as it is, freeze it, or remove it and point to Palisade? It overlaps Palisade's scope.
11. **POSIX delete on older builds and other file systems.** The holder results in 6.2 are from NTFS on build 26300. Community sources disagree on the first build with POSIX delete by default (1903 or 1909), and FAT32, exFAT and network shares keep the legacy semantics. The VM matrix must measure each before expected outcomes are fixed.
12. **Pester scope: answered.** Functions and `$script:` data defined by the AST loader inside `BeforeAll` work in Pester 5.9.2's `It` blocks in both hosts, and an engine function read its `$script:` data there [MEASURED: 3.3]. The question that remains is coverage: the loaded functions have no file, so coverage needs the boundary or a same-line-count copy.
13. **RegLoadAppKey at Medium integrity.** It worked from a token with only `SeChangeNotifyPrivilege`, but still at High integrity. A run from a true standard user (or a test account) is unmeasured, and the API page is silent on privileges.
14. **Licence of `MicrosoftDocs/windows-powershell-docs`.** The repository returned HTTP 404 on 2026-12-14, so the licence of the DISM and Storage module reference could not be checked. Until it is, those typed tables come from `Get-Command` only.
15. **PowerShell 7 install type.** Is the DISM "Class not registered" error specific to the MSIX package? It needs an MSI-installed PowerShell 7 in a VM (step 12).
16. **The `Fettle` event source after `-Restore`.** An elevated run creates it and nothing removes it. Is that acceptable as a lasting trace, or should `-Restore` (or an uninstall step) remove it when no journal remains? This is an engine decision for the owner; the tests only list it as an allowed difference.
17. **GitHub-hosted runners.** Is a Windows Server image good enough for early regression runs, given that client-only items do not apply there? Does Fettle's 64-bit check accept `windows-11-arm` (ARM64)? Not checked.
18. **Windows 7 SP1 and 8.1 media.** Public downloads are gone (community report). Does the owner have volume-licence or subscription media?

## Sources

Microsoft and vendor documentation:

- https://learn.microsoft.com/en-us/dotnet/api/system.management.automation.language.parser.parsefile
- https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_character_encoding?view=powershell-5.1
- https://learn.microsoft.com/powershell/module/microsoft.powershell.core/about/about_requires
- https://learn.microsoft.com/en-us/powershell/utility-modules/psscriptanalyzer/rules/usecompatiblecommands
- https://learn.microsoft.com/en-us/powershell/module/storage/mount-diskimage
- https://learn.microsoft.com/en-us/powershell/module/storage/get-diskimage
- https://learn.microsoft.com/en-us/previous-versions/windows/it-pro/windows-server-2008-R2-and-2008/gg252579(v=ws.10)
- (Removed: `.../windows-commands/create-vdisk`, which returns HTTP 404, and `.../disk-management/manage-virtual-hard-disks`, which covers the GUI, not diskpart.)
- https://support.microsoft.com/help/5065506 (PowerShell 2.0 removal from Windows)
- https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-gettemppathw
- https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-deletefile
- https://learn.microsoft.com/en-us/previous-versions/powershell/scripting/windows-powershell/wmf/setup/install-configure
- https://learn.microsoft.com/en-us/powershell/scripting/windows-powershell/wmf-overview
- https://www.microsoft.com/en-us/evalcenter/evaluate-windows-11-enterprise
- https://docs.github.com/en/actions/reference/runners/github-hosted-runners
- https://github.com/actions/runner-images/blob/main/images/windows/Windows2025-Readme.md
- MicrosoftDocs `PowerShell-Docs`: `LICENSE.md` (CC BY 4.0), `reference/5.1/CimCmdlets/Invoke-CimMethod.md`, `reference/5.1/Microsoft.PowerShell.Management/Remove-Item.md` (read with `gh api`)
- https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/fsutil-8dot3name
- https://learn.microsoft.com/en-us/windows/security/application-security/application-isolation/windows-sandbox/
- https://learn.microsoft.com/en-us/windows/security/application-security/application-isolation/windows-sandbox/windows-sandbox-install
- https://learn.microsoft.com/en-us/windows/security/application-security/application-isolation/windows-sandbox/windows-sandbox-configure-using-wsb-file
- https://learn.microsoft.com/en-us/windows/security/application-security/application-isolation/windows-sandbox/windows-sandbox-cli
- https://learn.microsoft.com/en-us/windows-server/virtualization/hyper-v/get-started/install-hyper-v?pivots=windows
- https://learn.microsoft.com/en-us/windows-server/virtualization/hyper-v/manage/choose-between-standard-or-production-checkpoints-in-hyper-v
- https://learn.microsoft.com/en-us/windows/win32/api/winreg/nf-winreg-regloadappkeyw
- https://learn.microsoft.com/en-us/windows/win32/api/winreg/nf-winreg-regloadkeyw
- https://learn.microsoft.com/en-us/windows/win32/devnotes/offline-registry-library-portal
- https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/ntddk/ns-ntddk-_file_disposition_information_ex
- https://learn.microsoft.com/en-us/windows/win32/api/restartmanager/nf-restartmanager-rmstartsession
- https://learn.microsoft.com/en-us/windows/win32/api/restartmanager/nf-restartmanager-rmshutdown
- https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-movefileexw
- https://learn.microsoft.com/en-us/sysinternals/downloads/handle
- https://docs.kernel.org/virt/kvm/x86/running-nested-guests.html
- https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/10/html/configuring_and_managing_windows_virtual_machines/saving-and-restoring-virtual-machine-state-by-using-snapshots

Pester:

- https://pester.dev/docs/introduction/installation
- https://pester.dev/docs/usage/testdrive
- https://pester.dev/docs/usage/testregistry
- https://pester.dev/docs/migrations/v5-to-v6
- Pester 5.9.2 module source, `Pester.psm1` (`Mock` help, `Get-TempDirectory`, `Get-TempRegistry`), read locally

Community:

- https://newreleases.io/project/github/pester/Pester/release/6.0.0
- https://www.pr0mpt.com/2026-07-14-pester-v6-released/
- https://github.com/python/cpython/issues/84324
- https://atmarkit.itmedia.co.jp/ait/articles/2210/05/news006.html
- https://mail.openjdk.org/pipermail/jdk-dev/2019-May/002816.html
- https://postgresql.org/message-id/2953340.1630878900%40sss.pgh.pa.us
- https://github.com/PowerShell/PowerShell/issues/13866
- https://github.com/powershell/powershell/issues/27358
- https://learn.microsoft.com/en-us/answers/questions/1696638/why-is-the-page-to-download-windows-7-and-8-1-no-l (Microsoft Q&A, a user report)
- https://wiki.libvirt.org/I_created_an_external_snapshot_but_libvirt_will_not_let_me_delete_or_revert_to_it.html

Repositories (read locally):

- Fettle: `Fettle.ps1` 1.5.2, `dev/*.py`, `README.md`, `REFERENCE.md`, `LICENSE`, `.gitattributes`, `SHA256SUMS`, `CHANGELOG.md`
- Fettle research notes 01, 02, 03, 04, 05 and 06 in `docs/research/`
- Palisade: `README.md`, `CONTRIBUTING.md`, `LICENSE`, `tools/*.py` and `tools/*.ps1`, `src/00_header.ps1`, `src/89_boundary.ps1`, `tests/*.Tests.ps1`, `docs/REVIEW.md`, `.gitattributes`, `.gitignore`
