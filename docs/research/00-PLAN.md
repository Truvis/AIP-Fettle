# Fettle plan: from 1.5.2 to "as new as possible"

Plan for Fettle after 1.5.2. Written 2026-12-14, revised the same day after a critic review and the follow-up studies: [07 §8](07-uninstall-leftovers.md#8-programs-removed-before-fettle-ran-and-uninstall-with-fettle), [08 §6.8](08-as-new.md#68-standard-accounts-administrator-protection-and-other-profiles-the-two-part-run), [08 §8](08-as-new.md#8-measured-yield-on-an-aged-pc), [03 §4.8 to §4.12](03-app-caches-everyday.md#48-third-party-security-suites), [06 §7.35](06-registry-orphans.md#735-dead-path-folders-machine-and-user-path), [01 §6.7](01-windows11-baseline.md#67-apps-on-the-install-media-read-without-mounting) and [01 §10.8](01-windows11-baseline.md#108-closing-the-baseline-gap-stock-media-home-and-pro-supported-hardware-oem-images). It draws together the ten research notes in this folder (01 to 10), `REFERENCE.md` and `LICENSE`. It makes no new measurements: every fact comes from those notes, and each section links to its source. Where this plan proposes something no note proposed, it says so with an [INFERENCE] tag.

**What changed in this revision.**

- Nothing new is pre-ticked. `sys.fettle.quarantine` is now off. The pending-folder sweep is an engine step limited to journal records, not a catalog item (C18).
- No item deletes from `$PatchCache$` (C19). Root vendor and OEM folders are report-only (C20).
- A whole abandoned app root needs removal evidence; without it, it is report-only (C8).
- App, browser, game and GPU items take no files-in-use option (C21).
- "As new" step 3 drops `upgradediscarded`. `wu.cleanmgr.update` moves to step 5 under the 30-day condition (C22).
- Stop services checks who can change the service binary, refuses services with running dependents, and refuses security, backup and VPN agents (C25).
- Reports name owners and costs, never trust verdicts by signer (C24).
- New sources: "Uninstall with Fettle", the two-part run, dead PATH folders, suites and agents as apps, and the stock-media baseline.
- New gate: the aged reference VM, with yield records and rules (6.5).
- D3 (Dark) and D4 (Close handles) now say plainly where the plan departs from the request.

**Fettle and AIP-Palisade are two different tools.** Fettle cleans: caches, temporary files, logs, leftovers of removed programs, abandoned registry entries and optional software, with an undo journal. Palisade checks and hardens security settings. This plan borrows four things from Palisade, and only these:

1. the theme mechanism (named colour tokens, a contrast check), not its themes, colours or names;
2. an About box with a copyright line, built the way Palisade builds its own;
3. a logo pipeline (one outline, several outputs), not its logo;
4. the same level of development and testing: a build with gates, real-parser checks, labelled corpora, Pester, mutation tests and VM runs.

What the boundary means in practice [INFERENCE: drawn from 06 §1, 07 guard 19, 09 §3.3 and 10 §1.1]:

| Fettle does | Fettle does not |
|---|---|
| Remove, quarantine, disable or uninstall what the user ticks | Judge whether software is trustworthy, malicious or "unsigned" |
| Report sizes, owners, launch times and memory use | Score security posture, or report "problems found" |
| Tell Windows-owned entries from those of installed programs, so it never offers Windows' own | Check or change Defender, firewall, UAC, BitLocker, Secure Boot, LSA or any other security setting |
| Remove a dead entry that points at nothing | Audit live registrations, permissions or PATH folders |
| Name a security suite's own removal tool | Remove security suites or management agents itself |
| Read logs it needs for a cleaning decision | Monitor the PC in the background |

Where Fettle 1.5.2 already overlaps Palisade's ground (the hardening items and the security rows of `-Doctor`), this plan froze the overlap and asked the owner (section 9, D10). The owner decided on 2026-12-15 to remove it, and Fettle 1.6.0 did.

The owner has decided that Fettle offers opt-in settings to remove files that are in use and to remove abandoned registry entries. REFERENCE section 6 refuses both today. This plan does not argue that decision again. It designs the guardrails, the tiers and the defaults so that the risky parts are opt-in, journaled and reversible where possible, and it states the real risks plainly.

## Summary

- **Approach in plain words.** Fettle finds removable things from evidence, never from names alone. Every source answers three questions before anything is offered: what is it (cache, temp, log, user data, leftover), who owns it, and is the owner running. Caches and temp files are deleted. Leftovers are moved into a quarantine first, and deleted later. Registry entries are exported first. Anything Fettle cannot judge is "cannot tell", and "cannot tell" is never removed.
- **Defaults stay boring.** Nothing new is ticked by default, and REFERENCE §3's Defaults row is unchanged (C18). No preset carries a files-in-use option, a leftover tier or a registry tier. Risky options are chosen per run, shown on a strip while they are on, never stored, and never carried across the elevation relaunch.
- **Order of work, smallest risk first.**
  1. Run 1.5.2 on Windows for the first time, in a VM, and fix what narrows risk. This includes the uninstaller runner of the existing `bloat.win32.*` items.
  2. Build the test system. Start the aged reference VM, because it needs about 85 real days.
  3. Ship read-only reports, including the leftover, registry and PATH reports.
  4. Ship the look (themes, About box, logo).
  5. Add new cleaning items, all off by default: Windows junk, then app caches.
  6. Change the default delete to the holder-aware one.
  7. Ship the quarantine, "Uninstall with Fettle" with certain leftovers (tier A), and registry tiers 1 and 2.
  8. Ship the "As new" guide, including the two-part run for standard accounts. The gate is the Age 2 snapshot of the aged VM.
  9. Ship the moderate and high files-in-use options.
  10. Ship likely leftovers and registry tier 3 after the clean-install baselines and the aged-VM rules, then data-root leftovers.
  11. Ship "Close handles" last, in the form the owner chooses (D4).
- **"As new" means fewer things running, not fewer bytes.** The "As new" guide measures first, removes leftovers and caches, reviews startup, cleans Windows, repairs only when a check says so, optimizes, restarts and measures again. It reports numbers with their sources, never a score ([08 §2](08-as-new.md#2-why-a-used-pc-feels-slower-ranked-by-real-impact)).
- **Decisions are needed** on the brand colour and logo, Dark, how far the files-in-use options go and where Close handles lives, quarantine retention, the restore-point gate, the name clearance, the aged-VM route, Windows 7 and 8.1, and the existing hardening items (section 9).

## 1. Where the notes disagree, and which one wins

The notes were written in parallel and revised after review. Where two disagree, the winner below is what this plan uses. C18 to C30 were added in this revision.

| # | Topic | Disagreement | Winner and why |
|---|---|---|---|
| C1 | `sys.temp.systemtemp` default | [01 Rec 3](01-windows11-baseline.md#recommendations-for-fettle): on in the deep preset. [02 §18.2](02-windows-junk.md#182-new-catalog-items): off, unshipped until a VM test through a full servicing cycle. | **02.** SystemTemp holds servicing binaries (GUID folders with `ssshim.dll`), and 02 measured that. Deep would pre-tick the item. |
| C2 | SystemTemp path | 02 §18.2 and §18.1 item 7: use the `SYSTEMTEMP` variable if set. 01 Rec 3: use only the literal `%WINDIR%\SystemTemp`. | **01.** The variable can point anywhere, and the ACL checks 02 measured apply only to the literal folder. A redirected `SYSTEMTEMP` is reported, not cleaned. |
| C3 | Files-in-use model | [05 §11.3](05-files-in-use.md#113-the-setting-files-in-use): independent options. 07 §7.4a, 08 §6.3 and 09 §4.11 speak of "levels 0 to 6". | **05.** It is the topic's own note, and its revision explains why cumulative levels would change what today's `-CloseLockingApps` and `-DeleteAtRestart` mean. Mapping: level 0 = the base delete (report); 1 = Ask programs to close; 2 = Delete at restart; 3 = Move aside; 4 = Stop services; 5 = End programs; 6 = Close handles. |
| C4 | Presets and files in use | [08 §6.3](08-as-new.md#63-defaults-and-confirmations): an earlier draft capped "As new" at a saved level 2 (withdrawn there). 05 §11.3: presets carry no options. [09 §4.4](09-ui-themes-about-logo.md#44-where-the-choice-is-stored): risky options are never stored. | **05 and 09.** No preset carries an option, and there is no saved level. The "As new" guide, which runs in the window, may ask once per run whether to turn on "Ask programs to close" and "Delete at restart". That is the user's choice in the window, not a preset. |
| C5 | Registry backup | [01 §8.8](01-windows11-baseline.md#88-backing-up-registry-keys-with-full-fidelity): `RegSaveKeyEx` hive file plus `.reg`, restore with `RegRestoreKey`. [06 R5](06-registry-orphans.md#r5-backup-journal-and-undo): `reg export` plus owner and SDDL in the journal, re-apply the DACL, never set the owner. | **06** for shipping. 06 §9.2 item 6 forbids enabling `SeBackupPrivilege` and `SeRestorePrivilege`, which both APIs need. Microsoft calls copying subtrees with them "not recommended". 01's fidelity claim is itself an [ASSUMPTION] (01 open question 11). `RegSaveKeyEx` stays a VM research question. |
| C6 | Registry scope | 01 Rec 11: never the COM, ProgID or file-association namespaces. [06 R2](06-registry-orphans.md#r2-tiers-defaults-and-risk): HKCU ProgIDs in tier 2, CLSID groups in tier 3. | **06 on scope, 01 on order.** 06 measured each category with a careful resolver and an ownership model. Tier 3 ships last, only after clean-install VM baselines show zero Windows-owned offers. 01's hard exclusions (TrustedInstaller owner, protected DACL, not deletable by Administrators) join 06's ownership rules. |
| C7 | Packaged startup tasks | 01 Rec 4: write `State` 2 to 1. [08 R2](08-as-new.md#7-recommendations-for-fettle): report first; write only after a VM test. | **08.** The location and the effect of a write are undocumented; 01 marks the write as an [ASSUMPTION]. |
| C8 | Abandoned app data roots (revised) | [03 §7.5](03-app-caches-everyday.md#75-how-this-fits-the-new-opt-in-settings): tier 1 deletes only the cache list of a root whose owner is gone (low, off); tier 2 removes the whole root (high), "to the recycle bin where possible". [07 §7.1](07-uninstall-leftovers.md#71-why-a-fettle-quarantine-not-the-recycle-bin): never the Recycle Bin. [07 R4](07-uninstall-leftovers.md#r4-tiers-and-defaults): a data root needs an exact removed-owner match. | **03 for tier 1, 07 for whole roots.** Tier 1 stays inside `app.chromium.caches` and the named items: the cache list only, and the owner tests still apply. A whole root goes only through 07 tier C. It needs removal evidence: Fettle's journal, MsiInstaller 1034 or 11724, an AppX Remove event, or a dead reference into the folder ([07 §8.2](07-uninstall-leftovers.md#82-removal-records-that-windows-keeps)). Without that evidence it is Possible, and Possible is report only. A root that qualifies goes to the quarantine and stays until the user purges; it never goes to the Recycle Bin. |
| C9 | Generic Electron scan | 03 §7.2: `app.chromium.caches`, a generic item. [04 open question 10](04-app-caches-dev-games.md#12-open-questions): named items only. | **03, with 04's caution as phasing.** Named items ship first. The generic item is off by default, deletes only the cache list behind R5 signatures, and never touches `Local Storage` or other data folders, which answers 04's concern. |
| C10 | VS Code item | 03: `app.vscode.cache`. 04: `app.ide.vscode.cache` and `app.ide.vscode.logs`. | **04** for the ids and paths ([04 §5.1](04-app-caches-dev-games.md#51-visual-studio-code)); 03's owner rule applies. One item, not two. |
| C11 | Running-owner fields | 03: `owner` and `closePolicy`. 04: `skipIfRunning` and `skipIfImageUnder`. | **Merged.** One `owner` object (image folders, user-data roots, process names as a fallback) and one `closePolicy` (`skip` by default). 04's `skipIfRunning` names become `owner.names` with policy `skip`. |
| C12 | Fettle's own folders | 01, 08 and 09: `%LOCALAPPDATA%\Fettle`, never a pre-existing `%PROGRAMDATA%\Fettle`. 05 and 07: `%PROGRAMDATA%\Fettle\Pending` and `\Quarantine` for machine roots. | **Both, with one rule.** Per-user data (reports, snapshots, settings, the per-user pending folder and quarantine) lives under `%LOCALAPPDATA%\Fettle`. A machine store exists only because renames cannot cross volumes. Fettle creates it protected, parent included, checks owner, DACL and reparse state on every use, and refuses one it did not create ([07 §7.2](07-uninstall-leftovers.md#72-store-layout-and-permissions)). |
| C13 | Copilot uninstall match | 02 §18.3: key name or uninstaller path. 01 Rec 5: key name and publisher and uninstaller path, HKLM only. | **01.** It is stricter, and a wrong match runs a third-party uninstaller elevated. |
| C14 | Edge update downloads | 02: `app.edgeupdate.download` (low, age rule). 03: `app.update.edge` (moderate, version check). | **03**, with 02's age rule as an extra condition. One item. |
| C15 | GPU vendor folders at the drive root | 02: `sto.vendor.leftovers` covers `%SYSTEMDRIVE%\NVIDIA` and `\AMD`. 04: `sys.gpu.nvidia.installers` and `sys.gpu.amd.installers`. | **04 for GPU folders**, SafeFs only, never the restart queue. On a PC the OEM detector marks as an OEM image, they are report-only too [INFERENCE: factory images may ship them]. The other root folders follow C20. |
| C16 | Copyright holder | The task brief for this research said Fettle's `LICENSE` named an individual. | **The file.** `LICENSE` line 3 reads "Copyright (c) 2026 TRUValue Information Security" [VERIFIED: `LICENSE`, read 2026-12-14], changed by commit 47238b9 ([09 §5.3](09-ui-themes-about-logo.md#53-copyright-holder)). The holder for the About box is TRUValue Information Security, settled by the owner on 2026-12-14 (D1). |
| C17 | Dev-check counts | README: 205 of 205 mutants, 570 corpus cases. [10 §3.1](10-dev-and-test.md#31-the-python-checks-first-run-on-windows): 204 of 205 on Windows; 614 cases, 570 replayed by Python. | **10.** Measured on the target OS. README must say where each count was taken. |
| C18 | Housekeeping on by default | [07 R2](07-uninstall-leftovers.md#r2-static-catalog-items): `sys.fettle.quarantine` low and on; it purges expired program-root entries. [05 §11.3](05-files-in-use.md#113-the-setting-files-in-use): `sys.fettle.pending` safe and on. [REFERENCE §3](../../REFERENCE.md#3-safety-model), Defaults: nothing pre-checked is irreversible or data-losing, enforced by the catalog lint. | **REFERENCE §3.** A purge is irreversible, so a default-on purge would be the one exception to the Defaults row. `sys.fettle.quarantine` becomes off and is never pre-checked. `-Analyze`, `-Doctor` and the window list expired entries with size and age. A purge happens only when the user ticks the item, presses "Purge now", or names the item in `-Include`, and the list is always shown first. The pending sweep stops being a catalog item: it finishes a Move aside the user already chose, matched by journal record and file ID (2.9). The Defaults row is unchanged. |
| C19 | `$PatchCache$` | [02 §18.2](02-windows-junk.md#182-new-catalog-items): `sto.installer.patchcache` (high, off) deletes per product. 07 R4 puts `$PatchCache$` on its "Never" row. REFERENCE §3 denies `%WINDIR%\Installer`; §6 refuses manual Installer deletion. | **07 and REFERENCE.** No item deletes from `$PatchCache$`. `sto.installer.patchcache` becomes a `report` item: size per product and Microsoft's warning, with no action. `sto.installer.patchcache.policy` stays moderate and off, and is never in a preset. It is a journaled, reversible policy value (`MaxPatchCacheSize` = 0). Its text says that it frees nothing now and that later patches may ask for the source media. |
| C20 | Root vendor and OEM folders | 02 §18.2: `sto.vendor.leftovers` (moderate) deletes `\Intel`, `\Drivers`, `\SWSetup` and `\Dell` per folder when picked. [01 §10.8.5](01-windows11-baseline.md#1085-oem-images): `\SWSetup` holds factory installers that HP's recovery app reinstalls from; report only until an OEM capture confirms the name and its owner. | **01.** `sto.vendor.leftovers` becomes a report ("OEM or driver installers", with size) and deletes nothing. A VM test or the OEM capture (01 Rec 21, 23) must settle each folder first. |
| C21 | Files-in-use options on app items | The plan's first pass (2.9): items without `inUse` keep 1.5's Ask programs to close and Delete at restart. [03 §7.5](03-app-caches-everyday.md#75-how-this-fits-the-new-opt-in-settings): for app caches, in use means skip, and nothing is queued at restart. 04 E13 agrees for developer and game items. | **03 and 04.** `app.*`, `browser.*`, `game.*`, `sys.gpu.*` and every `ChromiumApp` item allow no files-in-use option. They skip while the owner runs and never queue a delete at restart. The 1.5 behaviour (Ask programs to close; Delete at restart behind its admin-only gate, which refuses user-writable paths) stays only for system items without `inUse`. The catalog lint enforces this. |
| C22 | "As new" step 3 list | [08 §6.2](08-as-new.md#62-steps) step 3 includes `upgradediscarded` and `wu.cleanmgr.update`. [02 §18.3](02-windows-junk.md#183-changes-to-existing-items) raises `sto.cleanmgr.upgradediscarded` to high (unmigrated files may be personal) and notes that `wu.cleanmgr.update` misreports its size on 24H2. The plan keeps every high item out of "As new". | **02.** Step 3 drops `sto.cleanmgr.upgradediscarded`. `wu.cleanmgr.update` moves to step 5, under `wu.componentcleanup`'s condition: the analysis recommends cleanup and the newest update is more than 30 days old. It stays there until a VM test shows whether Disk Cleanup's "Windows Update Cleanup" keeps the 30-day rollback window. Note 08 needs the same edit. |
| C23 | First-run status | The plan's first pass said "79 of 614 corpus cases pass", which reads as 535 failures. [10 §7](10-dev-and-test.md#7-the-first-real-run-of-fettle-152-on-windows) step 4: 79 cases were replayed, and all 79 passed in both hosts, in and out of Pester. The other 535 have not been replayed on Windows yet; Python replays 570. | **10.** Replaying all 614 cases on Windows is step 4's remaining work, in 1.5.3. |
| C24 | Signer labels in reports | 08 R7 to R9, R17 and §6.2 step 4 label services, tasks, shell extensions and filters "not signed by Microsoft". The boundary above: Fettle does not judge trust. | **The boundary.** Signer and owner checks only sort Windows-owned entries (never offered, shown as a count) from entries that belong to an installed program. The latter are shown with that program, their cost and an action Fettle already has: disable, uninstall or clean. There is no "unsigned" or "not Microsoft" label, no trust colour and no verdict. The filter, service, shell-extension and browser-extension reports stay as cost-and-owner reports with an uninstall link. They never unload, detach or block anything. |
| C25 | Stop services and the binary chain | [05 §5.6](05-files-in-use.md#56-stop-and-restart-services-stop-services) checks protected processes, critical hosts and the install and servicing guard. It does not check who can change the service's binary. REFERENCE §3, Elevation: Fettle never runs a binary that non-administrators can change. Restarting a service runs its binary as the service account. | **REFERENCE §3.** Before Stop services stops or restarts a service, four checks run. (1) `Test-FettleWritableChain` passes on `ImagePath`, `ServiceDll` and their folders. (2) The service has no running dependents. (3) It is not a security, backup or VPN agent (guard 19's vendor list plus backup and VPN agents). (4) It is not a protected service, and not in a critical `svchost` group. Catalog items that list their own services keep 1.5's behaviour until 2.1 applies the same checks to them [INFERENCE: answers 05's open question on those items]. |
| C26 | Reading the user's hive from an elevated window | [09 §3.1](09-ui-themes-about-logo.md#31-inventory): borrow Palisade's mapping of HKCU to `HKU\<SID>`. [09 §4.3](09-ui-themes-about-logo.md#43-auto-and-high-contrast): read the user's theme from `HKU\<InteractiveSid>` when `ElevatedOther`. [08 §6.8.9](08-as-new.md#689-other-profiles-what-fettle-never-does): part 2 never reads or writes `HKU\<SID>`, also for the signed-in user. | **08.** The theme travels on the relaunch as `-Theme <name>` from a fixed list ([08 §6.8.6](08-as-new.md#686-the-hand-off)). An elevated window started without it uses Light, or Contrast when a Windows contrast theme is on. No HKU read is borrowed. |
| C27 | `cacheRoot` in elevated runs | The plan's first pass (2.3): the resolver reads HKCU environment values "when elevated". 08 §6.8.9: per-user caches are measured and cleaned only in the user's own unelevated context. | **08.** `cacheRoot` reads HKCU only in a run as the same account. An elevated run still skips paths taken from HKCU, `.vdf` or config files, and reports them with "run without elevation". |
| C28 | Searching by name | 06 summary: no machine-wide hunt for vendor keys (all 22 name hits were false). [07 §8.4](07-uninstall-leftovers.md#84-find-what-a-program-left-behind-a-program-the-user-names): search for one program the user names; 07 measured 5 exact and 33 fuzzy false hits. | **Both hold.** The named search is report only. Its hits reach 07 tier C, and its keys 06 tier 2, only after 07 R9's aged-VM gate. There is no machine-wide name hunt. |
| C29 | Close handles as a setting | The request: removing files "attached to memory" should be "a setting option". [05 §5.8](05-files-in-use.md#58-close-handles-inside-other-programs-close-handles-expert): Close handles only in a separate expert build, partly because AMSI or Defender might flag the main script, which is an unmeasured [INFERENCE]. | **Not settled here.** The owner decides (D4), after a measurement: a test build with the code present but dormant, scanned in the VM matrix. A separate build would depart from the request, and the plan says so. |
| C30 | Dark theme | The request asks for themes. [09 §4.6](09-ui-themes-about-logo.md#46-light-first-dark-second) makes Dark a later, optional step (600 to 700 lines of templates). | **Not settled here.** Shipping without Dark cuts the request, and only the owner can make that cut (D3). This plan schedules Dark in 1.8.x. |

## 2. The cleaning model

### 2.1 One pipeline for every source

Every source below feeds the same pipeline [INFERENCE: the notes describe the same steps under different names]:

1. **Detect** that the thing applies (relevance, [REFERENCE §10](../../REFERENCE.md#10-relevance-what-fettle-shows-on-a-given-pc)). Detection decides what is shown, never what runs.
2. **Classify**: cache, temp, log, user data, leftover, Windows-owned, or "cannot tell" ([03 §1](03-app-caches-everyday.md#1-classes-tags-and-columns), [07 §1](07-uninstall-leftovers.md#1-terms-and-scope)).
3. **Guard**: deny zones, protected roots, self-exclusion, owner running, servicing busy, ownership, phantom paths, managed PC, security suites and agents.
4. **Act**: delete through SafeFs; move into the quarantine; export then delete a registry entry; or report only.
5. **Journal** before the action is reported done.
6. **Report honestly**: allocated bytes, each file ID counted once; "freed when <program> closes" for held files; "pending purge" for the quarantine; the change in free space, with reserves noted.

**Shared engine work** that several sources need:

| Piece | What | Source |
|---|---|---|
| Age and activity test | Newest of `LastWriteTime` and `ChangeTime` per file; skip a top-level temp folder when anything inside changed within the window, or a running image or module is inside | [02 §18.1](02-windows-junk.md#181-engine-changes) item 1 |
| Honest sizes | Allocated size (`GetCompressedFileSizeW`); each file ID counted once (128-bit `FileIdInfo` from Windows 8, 64-bit on 7); exclusive size per folder; free space before and after, with page file size and reserves. 1.5.2 adds `FileInfo.Length`, so it reports `log.cbs` as 101.6 MB when deleting it frees 36.7 MB | 02 §18.1 items 2 and 3; [01 §1.3](01-windows11-baseline.md#13-how-sizes-were-measured-and-why-naive-sizes-mislead); [04 §3.3](04-app-caches-dev-games.md#33-hard-links-clones-and-linked-stores); [08 R26](08-as-new.md#7-recommendations-for-fettle), [08 §8.9](08-as-new.md#89-age-0-baseline-on-the-test-pc) |
| Self-exclusion | Skip the data root, `-LogRoot`, the run folder, the pending folders, the quarantine, `HKLM\SOFTWARE\Fettle` and `HKCU\Software\Fettle` in every files, winapp2, orphan and leftover action, also when an action's root is an ancestor (today `sys.temp.user` can delete `%TEMP%\Fettle`) | [09 §4.4](09-ui-themes-about-logo.md#44-where-the-choice-is-stored), R19 |
| Servicing-busy gate | Hard signals refuse; soft signals wait, then inform; ignores servicing processes that Fettle itself started | 02 §18.1 item 4 |
| Owner tests | Lockfile probe (read, share read and write, never share delete); `--user-data-dir` on a command line; image path under the install folder. All three must say idle; any error fails closed | [03 §2.6](03-app-caches-everyday.md#26-is-the-owner-running) |
| Never-touch processes | By property first (PID 0 and 4, PP or PPL, critical, other session or user, elevated for "End programs", Fettle's own lineage), then by name | [05 §8](05-files-in-use.md#8-processes-fettle-must-never-touch) |
| MSI API helper | Read-only; `InvokeMember` in Windows PowerShell 5.1; stops on any null, empty or disagreeing answer; never `Win32_Product` | 02 §18.1 item 6; [07 R3](07-uninstall-leftovers.md#r3-engine-features) |
| SafeFs additions | Holder-aware POSIX delete; FPI holder query; NT rename relative to a held folder; write-open probe; quarantine move, restore and purge; protected parent creation; no read-only change on multi-link files | [05 §11.1](05-files-in-use.md#111-engine-change-no-setting-a-holder-aware-posix-delete), [07 R3](07-uninstall-leftovers.md#r3-engine-features), [04 §11.2](04-app-caches-dev-games.md#112-engine-features) E12 |
| Deny zones on every volume | `\Recovery` and `\System Volume Information` on every fixed volume; skip a volume that holds the active WinRE image | 01 Rec 16 |
| Managed-PC guard | Signals: `IsDeviceRegisteredWithManagement`, domain or Entra join, the Intune Management Extension and Configuration Manager client services. Unknown counts as managed. `HKLM\SOFTWARE\Microsoft\Enrollments` alone is not a signal: the unmanaged test PC had about 34 subkeys | [03 §4.12](03-app-caches-everyday.md#412-detecting-mdm-and-configuration-manager-and-what-it-changes), [07 §6.4](07-uninstall-leftovers.md#64-guards) guard 18 |
| Suites and agents guard | Security-suite folders, services, drivers and filters, and management-agent folders, are refused as caches (reason codes `security-state`, `agent-managed`). As leftovers they are report-only, with the vendor's removal tool named, or excluded (agent folders) | [03 §4.8](03-app-caches-everyday.md#48-third-party-security-suites), [03 §4.11](03-app-caches-everyday.md#411-management-agents), 07 guard 19 |
| Uninstaller runner | For `bloat.win32.*` and `uninstall.<hash>`. An elevated run composes the arguments per installer type and never runs the entry's own argument text, because every HKLM Uninstall key on the test PC grants write access to S-1-5-13. The uninstaller sits where its type puts it and passes `Test-FettleWritableChain`. TMP and TEMP point to a protected folder. A job object holds the process tree, and Fettle waits for all of it. No kill on timeout without the user's word | [07 §8.3](07-uninstall-leftovers.md#83-uninstall-with-fettle), [07 R7](07-uninstall-leftovers.md#r7-changes-to-referencemd) |
| Split decision | A pure function over the token type, `EnableLUA`, `ConsentPromptBehaviorUser`, `TypeOfAdminApprovalMode` and `ElevatedOther` decides a single or two-part run. Elevated with no Explorer in the session: fail closed, "cannot tell whose profile" | [08 §6.8.3](08-as-new.md#683-when-fettle-splits-the-run), 08 R23 |

**Catalog schema changes.** The catalog stays one embedded JSON block. Proposed: bump the schema to `fettle.catalog/2` when the first new action type ships, keep reading `/1`, and let the lint reject unknown fields [INFERENCE: a loader of `/1` cannot know the new types; ASSUMPTION: it rejects unknown action types today, to check before choosing].

| Field or type | Applies to | Purpose | Source |
|---|---|---|---|
| `owner` {`images`, `userDataDirs`, `names`} | item | Match the running owner by image path and user-data root; names are a fallback for generic names only | 03 §7.1 item 8, 04 E4 |
| `closePolicy` (`skip` or `close`) | item | `skip` by default. `close` only for apps with no unsaved work, and only with "Close running apps" on. The lint keeps Office, messaging, `app.dev`, `app.ide`, `game` and GPU-installer items on `skip` | 03 §7.1 item 8, 04 §3.6 |
| `skipIfImageUnder` | files action | Skip while a process image is under the item's paths | 04 E4 |
| `inUse` (list of option names) | item | Which files-in-use options the item allows (2.9). The lint refuses every option on `app.*`, `browser.*`, `game.*`, `sys.gpu.*` and `ChromiumApp` items (C21) | this plan [INFERENCE] |
| `cacheRoot` {`env`, `config`, `default`} | files action | Find moved caches. HKLM values are admin-chosen; HKCU and config files are user-chosen and read only in a run as the same account (C27) | [04 §3.1](04-app-caches-dev-games.md#31-moved-caches-read-the-location-as-data) |
| `marker`, `reportIfMarker` | files action | Prove the folder is the cache; turn a linked store into a report | 04 E2, E8 |
| `atomic` | files action | In-use gate, then rename by handle, then delete the renamed tree | 04 E3, E11 |
| `firstPatterns` | files action | Delete order (NuGet `*.nupkg.metadata` first) | 04 E7 |
| `exclude` | files action | Recovery files in `%TEMP%` (Blender autosaves) | 03 §7.1 item 10 |
| flag `redownload` | item | The cost is network traffic, not lost work | 04 E10 |
| action `report` | new type | Size and a hint (a native command, a menu path); never deletes. Also carries `$PatchCache$` (C19) and the root vendor folders (C20) | 04 E5; 02 report items |
| handler `ChromiumApp` | new handler | `root`, `layout`, `parts`, `partitions`; runs R1 to R7 | 03 §7.1 item 1 |
| handlers `SquirrelLeftovers`, `ElectronUpdater` | new handlers | Never run an updater; keep unknown versions | 03 §7.1 items 5 and 6 |
| handler `MsiOrphans` | new handler | Through the MSI API helper only; quarantines (07 tier D) | 02 §18.2, C19 |
| handler `QuarantineFolder` | new handler | Leftover moves | 07 R1 |
| win32 action `key`, `publisher` | existing action | Exact uninstall-entry match | 01 Rec 5 |
| action `pathsegment`, journal type `pathvalue` | new type | Remove judged-missing segments from the machine or user `Path` value, and nothing else | [06 §7.35](06-registry-orphans.md#735-dead-path-folders-machine-and-user-path), 06 §9.2 item 9 |
| Dynamic families `orphan.`, `leftover.`, `uninstall.`, `startup.pkg.`, `task.orphan.` | engine | Generated during `-Analyze`; ids hash the evidence, so an old `-Include` cannot hit a different entry | 06 R1, 07 R1, 07 §8.3, 08 R2 |
| Journal fields `user`, `part`, `splitId`, `elevatedAs`, `interactive` | journal | The two-part run; `-Restore` refuses a part 1 journal under another SID and a part 2 journal that holds an HKCU entry | [08 §6.8.7](08-as-new.md#687-journals-and--restore-per-part), 08 R22 |
| `os.min` by Windows feature | item | 9200 for app containers and `FileIdInfo`; 22621 for Dev Drive | 04 E14 |

### 2.2 (a) Windows locations (catalog items)

| Aspect | Plan |
|---|---|
| Sources | [02](02-windows-junk.md) (temp, logs, dumps, update and upgrade remnants, Disk Cleanup handlers), [01 §4 and §5](01-windows11-baseline.md#4-disk-footprint-measured) (what a fresh install holds). |
| Data format | Ordinary catalog items. New: `sys.temp.serviceprofiles`, `sys.configmsi`, `sys.aspnet.temp`, `sys.cleanmgr.wer`, `log.uso`, `log.servicing.misc`, `log.deliveryopt`, `log.system32.logfiles`, `rep.psmodulecache`, `sto.installer.patchcache.policy`. Report items: `rep.engine.oldversions`, `sto.restore.report`, `rep.setup.remnants`, `sto.installer.patchcache` (C19), `sto.vendor.leftovers` (C20). Link: `ads.aicomponents`. Later: `sys.temp.systemtemp` (C1, C2). Blocked: `sys.cleanmgr.tempfiles`. `sto.installer.orphans` belongs to the leftovers source (2.7). |
| Engine | The shared pieces of 2.1: age and activity test, honest sizes, servicing gate, handler preflight with a fixed deny list (`DownloadsFolder` first), MSI helper, run-time redirects (dump folders, `PSModuleAnalysisCachePath`, Burn `PackageCache`), installer-source guard ([02 §18.1](02-windows-junk.md#181-engine-changes)). |
| Changes to existing items | [02 §18.3](02-windows-junk.md#183-changes-to-existing-items): `log.cbs` spares the live `CBS.log` and `dism.log` and sits behind the gate; `sto.cleanmgr.upgradediscarded` becomes high; `wu.cleanmgr.update` notes the 24H2 size-reporting issue in `-Analyze` instead of promising the size; `sto.restorepoints.*` never in a preset, and their text names point-in-time restore; `sto.hibernate.reduced` reads the custom size first; `bloat.ms.copilot` uses C13; `sys.temp.user` stays on only with the new age and activity tests. |
| Guardrails | Servicing gate before any servicing, upgrade or installer item; SafeFs only; never restart-queue root vendor folders or `%TEMP%`; skip locked ETW logs and never stop an ETW session ([02 §18.4](02-windows-junk.md#184-files-in-use-the-planned-opt-in-tier-for-these-locations)). Nothing under `$PatchCache$` or the root OEM folders is deleted (C19, C20). |
| REFERENCE §3 | Deny zones row: add "on every fixed volume" and the WinRE volume rule. New rows "Age" (newest of write and change time, activity test) and "Servicing gate". |
| REFERENCE §6 | No row removed. "MeasuredBoot logs, broad `%WINDIR%\Logs` sweeps" gains: "the Disk Cleanup Temporary Files handler stays blocked, because it sweeps `Logs\MeasuredBoot`, `Logs\PITR`, `System32\LogFiles\Firewall` and `\SAM`". "Manual WinSxS, `Installer` or `servicing` deletion" gains "including `$PatchCache$`; Fettle reports its size only". Keep every row of [02 §18.5](02-windows-junk.md#185-keep-refusing). |
| Default | Every new item off. Report items show in `-Analyze` only. |

### 2.3 (b) Installed-app detection mapped to app rules

| Aspect | Plan |
|---|---|
| Sources | [03 §3](03-app-caches-everyday.md#3-detecting-installed-apps), [03 §4](03-app-caches-everyday.md#4-app-inventories) including §4.8 to §4.12, [04 §4 to §9](04-app-caches-dev-games.md#4-inventory-package-managers-and-language-toolchains). |
| Data format | Each app item has `detect` (Uninstall key in both views and HKCU, AppX family, App Paths, known exe paths, package-manager roots), `owner`, `closePolicy`, and its paths. Developer items add `cacheRoot` and `marker`. New items are listed in [03 §7.2](03-app-caches-everyday.md#72-new-catalog-items) and [04 §11.4](04-app-caches-dev-games.md#114-new-items). |
| Suites, peripherals, remote tools, agents | They are apps too. Third-party security suites ([03 §4.8](03-app-caches-everyday.md#48-third-party-security-suites)), hardware and peripheral utilities ([§4.9](03-app-caches-everyday.md#49-hardware-and-peripheral-utilities)), remote-support tools ([§4.10](03-app-caches-everyday.md#410-remote-support-tools)) and management agents ([§4.11](03-app-caches-everyday.md#411-management-agents)) get cache and log items only where 03 lists them, under the same owner rules. Their security state (quarantine, detection history, Security Center registration) and agent folders are refused with the reason codes `security-state` and `agent-managed`. On a managed PC ([§4.12](03-app-caches-everyday.md#412-detecting-mdm-and-configuration-manager-and-what-it-changes)), data roots are report-only and agent logs are never touched. |
| Engine | One detection index per run (Uninstall entries, AppX packages including staged and provisioned, running images and command lines). The `cacheRoot` resolver reads HKLM values; it reads HKCU values and the one config key only in a run as the same account (C27); otherwise it uses the default ([04 E1](04-app-caches-dev-games.md#112-engine-features)). The E11 in-use gate (images under the root, command lines naming it, Restart Manager on code files) runs before any `atomic` item. The managed-PC and suites-and-agents guards (2.1) run before any app item. |
| Guardrails | Absence of an Uninstall key is not absence of the app. An elevated run never executes a per-user binary. Fettle never runs a developer tool, launcher or vendor utility to clean; where only the tool can clean safely, the item is a report with the command in its fix text ([04 §2.1](04-app-caches-dev-games.md#21-why-fettle-should-not-run-these-commands)). Linked stores (pnpm, Bun, Hugging Face, conda packages, Docker) are report-only. The lint enforces the never-touch list of [04 §11.5](04-app-caches-dev-games.md#115-never-touch-list-for-the-lint). Elevated runs clean only catalog-default paths; paths read from HKCU, `.vdf` or config files are skipped with "run without elevation". App items take no files-in-use option (C21). |
| Existing items | `app.dev.npm` stops deleting `_npx` (new gated `app.dev.npx`). `sys.gpu.nvidia` and `sys.gpu.amd` gain NV_Cache, LocalLow and app-container paths (they join Deep: D11). `bloat.ms.office.onenote` becomes moderate and off. `app.teams.*` get the close policy. |
| `-Doctor` | One leftover line, report only: "Security Center still lists <name>, but its program is gone. The vendor's removal tool can remove the entry." Defender is skipped. Fettle never deletes the WMI instance. This reports a leftover of a removed program; it is not a protection check ([03 §4.8](03-app-caches-everyday.md#48-third-party-security-suites)). The management state line uses the signals of 2.1. |
| REFERENCE §3 | New row "Running owners": app items match owners by image path and user-data root, never by name, and skip while the owner runs. Tools row: add "never runs a developer tool, launcher or vendor utility to clean". |
| REFERENCE §6 | New rows: running native clean commands (npm, pip, uv, docker and similar); the data stores of [03 §7.3](03-app-caches-everyday.md#73-refusals-to-add-to-referencemd-section-6) as cache items (Office Document Cache, OneNote caches, Templates, Drive `content_cache`, Signal `sql`, LevelDB control files, hive logs, package `AC` folders other than `Temp` and `INetCache`); a security suite's quarantine, detection history and registration; management-agent folders. |
| REFERENCE §10 | Managed PCs: add `IsDeviceRegisteredWithManagement`, the Intune Management Extension and the Configuration Manager client as signals; note that `Enrollments` subkeys exist on unmanaged PCs; add guard 18's effect on leftover verdicts ([07 R7](07-uninstall-leftovers.md#r7-changes-to-referencemd)). |
| Default | All new items off. New presets "Developer caches" and "Game launcher caches" select low-risk items without `rule: default`. Nothing new joins Deep except the GPU paths above. |

### 2.4 (c) Generic Electron, Chromium and WebView2 cache rules

| Aspect | Plan |
|---|---|
| Source | [03 §2](03-app-caches-everyday.md#2-the-generic-chromium-pattern-electron-cef-webview2), §7.1 items 1 to 4 and 9, §7.5 tier 1. |
| Data format | Handler `ChromiumApp` with `root`, `layout` (`electron`, `webview2`, `browser`, `auto`), `parts` and `partitions`. Item `app.chromium.caches` (generic). Named items (`app.discord.cache` and others) use the same handler with a fixed root. New part `components` (`component_crx_cache`, `extensions_crx_cache`) for browsers, low, off. |
| Engine | Root recognition R1 to R7 ([03 §2.5](03-app-caches-everyday.md#25-recognising-a-root-and-its-kind)): `Local State` present; a profile folder; a disk-cache signature; the layout decides the kind; each cache folder passes its own signature; browsers, new Teams and roots of dedicated items excluded; Windows shell WebView2 roots excluded. Fixed-depth search only. Look in both the real AppData and the package `LocalCache`. |
| Abandoned roots | A root whose owner is gone gets the same cache-list delete (03 tier 1, low, off), with the owner tests still applied. The rest of the root is never touched here; it belongs to 07 tier C (C8). |
| Guardrails | Only names on the cache list ([03 §2.2](03-app-caches-everyday.md#22-cache-folders-safe-when-the-owner-is-closed)). Never the data folders of [03 §2.3](03-app-caches-everyday.md#23-data-folders-never-delete-in-a-cache-item) (`Local State`, `Network`, `Cookies`, `Local Storage`, `IndexedDB`, LevelDB control files). `Service Worker` and `blob_storage` only in a site-data tier. SQLite whole-store rule: never a sidecar alone; a closed database with all its sidecars may go. All three owner tests say idle, or skip. No files-in-use option and never a restart-queue delete (C21). |
| REFERENCE §3 | Covered by the "Running owners" row (2.3). |
| REFERENCE §6 | Covered by the 03 §7.3 rows (2.3). |
| Default | Off. Named items ship before the generic item (C9). |

### 2.5 (d) winapp2 import

| Aspect | Plan |
|---|---|
| Source | [03 §6 and §7.4](03-app-caches-everyday.md#74-changes-to-the-winapp2-importer), [04 §10](04-app-caches-dev-games.md#10-winapp2-coverage-for-this-area). |
| Data format | Unchanged: the user's own copy, loaded with `-Winapp2`, never bundled. New reason codes in the import summary: `app-data-folder`, `app-data-pattern`, `security-state`, `agent-managed`. |
| Engine | Check expanded paths, not rule text: expand wildcard folders first, then test each real folder and each file. Deny list of data folders and patterns (03 §7.4 items 2 and 3, 04 §10). Grey folders at moderate. Wide `*Cache` matches at moderate unless the folder passes its signature. Run the three owner tests on rules under a Chromium root. Self-exclusion applies. |
| Guardrails | winapp2 keeps "no exceptions at all" (REFERENCE §3). Rules that delete data are refused: VS Code `Local Storage`, Xbox `PlayReady`, Visual Studio Backup Files, IntelliJ `LocalHistory`, a direct delete of the Visual Studio package cache, the data and security-state rules of the suite, remote-tool and peripheral entries. Logs-only rules of the same entries still import. |
| Licence | winapp2.ini is CC BY-SA 4.0. Fettle cites paths as facts and writes its own items. Importing rules into the embedded catalog would bring share-alike terms; that is not done. |
| REFERENCE §3 | winapp2 row: add "checked on expanded paths against the data-folder deny list". |
| REFERENCE §6 | None beyond 2.3. |
| Default | Off, as today. |

### 2.6 (e) Comparison with a fresh-install baseline

| Aspect | Plan |
|---|---|
| Source | [01 §10](01-windows11-baseline.md#10-a-per-build-fresh-install-reference-for-cleaning) including [§10.8](01-windows11-baseline.md#108-closing-the-baseline-gap-stock-media-home-and-pro-supported-hardware-oem-images), [01 §6.7](01-windows11-baseline.md#67-apps-on-the-install-media-read-without-mounting), 01 Rec 10, 12, 19 and 21 to 23; [08 §6.2](08-as-new.md#62-steps) step 1. |
| Data format | `fettle.baseline/1` ([01 §10.4](01-windows11-baseline.md#104-storage-format)): names only (folders, keys to depth 3, Uninstall entries, services, tasks, startup entries, AppX, drivers), per release family and architecture. 01 §10.8.7 adds an `editions` mask (16 bits: the 11 consumer editions plus Enterprise), `cond` tags for entries seen only under some conditions (`uefi`, `vbs`, `bitlocker`, `pitr`, `msa`, `eea`), and one identity block per capture. No OEM layer. How it ships is D8. |
| Capture | Maintainer host only, never a user's PC, and never the test PC, whose bypassed, custom-image install must not seed the reference ([01 §1.2](01-windows11-baseline.md#12-caveats)). Offline pass per edition: `Get-WindowsImage`, then `dism /List-Image` for every path, which works on ESD in seconds; export and read-only mount only for features, capabilities and the four hives. Online captures H1, H2 (Home, test Microsoft account, United States and one EEA country), P1, P2 (Pro, local and Microsoft account) and E1 (Enterprise evaluation) on a UEFI VM with Secure Boot, a virtual TPM, 8 GB and a 256 GB disk reported as an SSD, so memory integrity, device encryption and point-in-time restore can take their defaults ([01 §10.8.6](01-windows11-baseline.md#1086-online-vm-captures-settings-accounts-and-snapshots)). Media hashes are checked against Microsoft's published table. |
| Engine | An "Added since Windows" report: each extra folder, key, service, task, startup entry, AppX package and driver, with its owner ([01 §10.5](01-windows11-baseline.md#105-comparing-a-used-pc-against-it)). The baseline also feeds 06's ownership rule 4 and 07's Windows-created folder names. A static list of hardware-state keys counts as Windows-owned whatever the baseline says (`Control\DeviceGuard\Scenarios\*`, `Control\CI\State`, `Control\SecureBoot\State`, `Control\BitLocker*`; 01 Rec 22). A report-only OEM detector reads `Recovery\Customizations\*.ppkg`, WIM-backed files, `Get-ProvisioningPackage`, the Default profile's `LayoutModification.json` and `OEMInformation`, and labels what they own "OEM", never "abandoned"; size estimates do not credit WIM-backed files (01 Rec 23). A local first-run snapshot under `%LOCALAPPDATA%\Fettle` complements the baseline ([01 §10.7](01-windows11-baseline.md#107-a-local-first-run-snapshot-complements-the-reference)). |
| Guardrails | The baseline labels; it never deletes. "Not in the baseline" is never enough to offer anything: the leftover and orphan sources still need their own evidence. Only the running user's per-user data is read. Item names are personal data: the report stays local and is never uploaded. No OEM name list ships, and serial numbers are never printed. Hardware state is recorded as facts in the identity block, never as checks: Fettle does not judge whether memory integrity or encryption is on. |
| REFERENCE §3 | None. |
| REFERENCE §6 | None. |
| Default | Report only, inside `-Freshness` and the "As new" guide's inventory step. |

### 2.7 (f) Uninstall leftovers and "Uninstall with Fettle"

| Aspect | Plan |
|---|---|
| Source | [07](07-uninstall-leftovers.md) including [§8](07-uninstall-leftovers.md#8-programs-removed-before-fettle-ran-and-uninstall-with-fettle), with 02 §18.2 for `sto.installer.orphans` and 03 §4.8 to §4.12 for suites and agents. |
| Data format | Dynamic family `leftover.<hash>`, category "Leftovers of removed programs", handler `QuarantineFolder`. Dynamic family `uninstall.<hash>`, one per eligible Uninstall entry. Static items `sys.fettle.quarantine` (off, C18), `sto.installer.orphans`, the extended `exp.shortcuts.broken`, later `task.orphan.<hash>` ([07 R2](07-uninstall-leftovers.md#r2-static-catalog-items)). Journal record type `quarantine` and a manifest per store run folder ([07 §7.5](07-uninstall-leftovers.md#75-manifest-and-journal)). |
| Engine | A reference index (Uninstall entries, MSI component key paths, services, tasks, shortcuts, Run values, AppX names and publishers, running images) with "unknown" on failure ([07 §6.3](07-uninstall-leftovers.md#63-the-reference-index)). A pre-uninstall record, written by Fettle's own `win32`, `appx` and `uninstall.<hash>` actions before the uninstaller starts: no record, no uninstall ([07 §6.6](07-uninstall-leftovers.md#66-the-pre-uninstall-record)). The write-open probe per file, because a folder rename succeeds with a running EXE inside. Quarantine move, restore and purge by handle. `Get-FettleRemovalEvidence` reads Windows' removal records: MsiInstaller 1034 and 11724, and AppX deployment events 603, 607, 400 and 472. On the test PC these logs keep about 2 to 8 weeks and 10 to 13 days ([07 §8.2](07-uninstall-leftovers.md#82-removal-records-that-windows-keeps)). Usage-history stores are never read. |
| Programs removed before Fettle ran | A "Removed programs" list from those records: "Windows recorded these removals. Its records last about <n> days here." A named search for one program the user names: folders and keys named like it, report only (C28). |
| Uninstall with Fettle | `uninstall.<hash>`: one action per program, chosen from the installed list; not a bulk uninstaller ([07 §8.3](07-uninstall-leftovers.md#83-uninstall-with-fettle)). Eligibility by scope and elevation, with the scope taken from the MSI API, not the hive. Never: Windows tools and hosts as uninstallers, `SystemComponent`, `NoRemove`, updates, Edge and WebView2, ClickOnce, unknown types elevated, security suites and management agents (the report names the vendor's tool). MSI, Inno Setup and Burn first; NSIS, InstallShield and Squirrel after their VM scenarios. The uninstaller runner of 2.1. Confirmation shows the exact command and says "Fettle cannot undo an uninstall". A restore point, a journal record, then tier A for what the uninstaller leaves. |
| Tiers | A: certain (pre-uninstall record). B: likely, program roots. C: likely, data roots, with removal evidence (C8). D: Windows Installer cache orphans. Report-only: Possible folders, profiles, services, security-suite leftovers, firewall rules, unbound drivers, leftovers of deleted accounts, `Packages` folders without a package, data roots on a managed PC, Downloads installers, Package Cache, runtimes. Never: runtimes' folders, WindowsApps, the ClickOnce store, package-manager roots, management-agent folders, `{ProductCode}` folders, `$PatchCache$`, Package Cache, other users' profiles ([07 R4](07-uninstall-leftovers.md#r4-tiers-and-defaults)). |
| Guardrails | References, not names. Guard 15: never leave a path a standard user can recreate while a machine-level reference points into it. Guard 18 (managed PC): data roots drop to Possible; tier A notes "your organization may install it again". Guard 19 (suites and agents): suite folders Possible at most, agent folders excluded. Store reuse check on every move, restore and purge. Restore integrity: manifest hash, structure walk, recorded parent permissions, no extra files, streams, links or reparse points. Caps: 25 entries and 100,000 files per entry per run. Servicing gate. Restore point for tiers B to D (D16). In use is a hard stop for tiers B to D; tier A follows 2.9 ([07 R5](07-uninstall-leftovers.md#r5-guardrails-at-run-time)). |
| Retention | `program-root` 30 days by default; `data-root` and `installer` until the user purges ([07 §7.7](07-uninstall-leftovers.md#77-retention-and-purge)). Expired entries are listed; nothing is purged unless the user asks (C18). D6. |
| REFERENCE §3 | Journal and undo row: add quarantine moves. New row "Quarantine": a reversible action type, admin-only machine store created and checked by Fettle, per-user store handled through SafeFs. Add the write-open probe as the in-use test for folder moves. Elevation row: elevated Fettle never runs an Uninstall entry's argument text; it composes arguments per installer type, sets TMP and TEMP to a protected folder, and waits for the uninstaller's whole process tree. This applies to the existing `bloat.win32.*` items too ([07 R7](07-uninstall-leftovers.md#r7-changes-to-referencemd)). |
| REFERENCE §6 | Keep "Manual WinSxS, `Installer` or `servicing` deletion", noting that `sto.installer.orphans` quarantines unreferenced files after an API check and that `$PatchCache$` is never touched. Add "Leftover detection by folder names alone", "Deleting user profiles, services and firewall rules" (report only), "Removing a security suite's services, drivers, filters, WFP objects or Security Center entry, or running its removal tool" and "Deleting, moving or quarantining management-agent folders". |
| Default | Every tier off; never in a preset; `-Force` selects none; `-Run` takes leftover items only by explicit id from an analysis of the same machine. `uninstall.<hash>` items are high, irreversible and off; they run one at a time after a confirmation, and presets and `-Force` never select them. `sys.fettle.quarantine` is off (C18). |

### 2.8 (g) Registry orphans and dead PATH folders

| Aspect | Plan |
|---|---|
| Source | [06](06-registry-orphans.md) including [§7.35](06-registry-orphans.md#735-dead-path-folders-machine-and-user-path), [01 §8.5 to §8.8](01-windows11-baseline.md#86-microsofts-position-and-what-the-opt-in-registry-cleaner-must-exclude). |
| Data format | Dynamic family `orphan.<hash>`, category "Abandoned registry entries", one item per orphan group, `attack` T1112; items that remove execution evidence carry `forensic` and T1070 ([06 R1](06-registry-orphans.md#r1-feature-shape)). Values are deleted with `regvalue` Delete actions, keys with `regkey` delete after an export. Never `regkey` `values` mode. Dead PATH segments use the `pathsegment` action, one item per segment. |
| Engine | One resolver returning `present`, `missing` or `unknown:<reason>` ([06 §5.1](06-registry-orphans.md#51-resolution-steps)). UNC, WebDAV, device and URL paths are never probed. The ownership model of [06 §5.3](06-registry-orphans.md#53-ownership-who-wrote-the-entry), plus 01's hard exclusions (C6). Scope: HKCU of the signed-in user only, in a run as that user (08 §6.8.9); roaming, FSLogix and UE-V profiles are "cannot tell"; report-only on ARM64. |
| Tiers | 1 caches (MUICache, Compatibility Assistant store, `Layers` values), low. 2 broken launch points (Run values, App Paths, non-MSI Uninstall entries, HKCU ProgIDs and handlers, Active Setup stubs, and the categories of 06 R2), low. 3 registrations (CLSID groups, shell extensions, overlays, HKLM ProgIDs), moderate. PATH folders: low for the user value, moderate for the machine value. A "plantable" flag lists first the entries whose missing target a standard user could create; it only orders the list. Report-only and forbidden lists as in [06 R2](06-registry-orphans.md#r2-tiers-defaults-and-risk) and [06 §7.25](06-registry-orphans.md#725-forbidden-even-when-dangling). |
| PATH folders | Only segments that name a missing folder on a judged local volume ([06 §7.35](06-registry-orphans.md#735-dead-path-folders-machine-and-user-path)). Expansion follows how Windows builds the environment, not Fettle's own process. Per-user variables in the machine value, undefined variables, and quoted, relative, network and removable segments are "cannot tell". Every other character and the value kind are kept; the write is compare-and-swap with read-back; the whole old value is journaled as `pathvalue`; one `WM_SETTINGCHANGE` broadcast. Never `setx` or `Environment.SetEnvironmentVariable`. Fettle does not audit live PATH folders or their permissions. The test PC had 16 segments and none dead; an aged PC was not measured. |
| Guardrails | Phase 0 fixes ship first, because they protect today's items too ([06 §9.1](06-registry-orphans.md#91-what-the-current-guards-say-about-each-removal)): `values` mode checks the value deny list; `all` rules apply to keys; a re-created key is skipped on restore. Then for orphan items ([06 §9.2](06-registry-orphans.md#92-additions-the-orphan-engine-needs)): a shape allowlist (HKLM or HKCU only, view spelled out, nothing shallower than the pattern); the hard deny list (Installer, AppV, AMSI, credential providers, Cryptography, WINEVT, IFEO, Winlogon, Drivers32, shim databases and others); registry links refused; no forced access and no privileges enabled; backup required (refuse under `-NoRegistryBackup`); target re-resolved just before each delete; restore point for tier 3, HKLM groups and the machine `Path` value (D16); owner and SDDL journaled, DACL re-applied on restore, owner never set. |
| Wording | No "errors", "problems" or "repair". No speed claim. A neutral list, never a score ([06 R6](06-registry-orphans.md#r6-wording)). |
| REFERENCE §3 | Registry row: add the shape allowlist, `all` rules for keys, the value deny list in `values` mode, no HKCR or HKU paths in orphan actions, links refused, backup required; and a third `HKLM\SYSTEM` exception, `Session Manager\Environment`, value `Path`, writable only by `pathsegment` and only to remove judged-missing segments ([06 §7.35.7](06-registry-orphans.md#7357-exceptions-referencemd-needs)). Environment variables row: the catalog allowlist keeps its two telemetry opt-outs; `pathsegment` may remove judged-missing segments from `HKCU\Environment\Path` and nothing else there. Journal row: the `pathvalue` entry and its merge-style undo. Registry deny list row: the orphan hard deny list. Restore point row: tier 3, HKLM groups and the machine `Path` need one. |
| REFERENCE §6 | Replace "Registry cleaning" with "Whole-registry 'error' scans and automatic fixes", keeping the reasons and citing the archived KB 2563254 copy and Microsoft's unwanted-software criteria ([06 R7](06-registry-orphans.md#r7-changes-to-referencemd)). Add "Security and logon registrations, dead or alive (AMSI, credential providers, crypto providers, shims, Winlogon, IFEO)". Narrow "PATH cleanup, context-menu and service managers" to "PATH editing beyond removing missing folders (adding, reordering or de-duplicating segments, removing live or unjudged ones, other variables such as `PSModulePath`), context-menu and service managers". |
| Default | Every tier off; never in a preset; `-Run` only by explicit id. Report-only first (phase 1, with dead PATH folders), tiers 1 and 2 next, PATH removal after 06 R8 items 9 to 11 pass, tier 3 after the VM baselines show zero Windows-owned offers ([06 R9](06-registry-orphans.md#r9-phasing)). |

### 2.9 (h) Files in use

| Aspect | Plan |
|---|---|
| Source | [05](05-files-in-use.md), [REFERENCE §9.7](../../REFERENCE.md#97-fettle-15-files-in-use), 07 §7.4a, 01 Rec 20, 03 §7.5, 04 E13. |
| What it is | Three different things: a handle without share delete, a mapped data view, and a running image. Each needs a different answer ([05 §2](05-files-in-use.md#2-how-windows-keeps-a-file-from-being-deleted)). |
| Data format | The `inUse` item field (2.1). Journal records per action: option, holders with PID and start time, pending path or service, result ([05 §11.5](05-files-in-use.md#115-journal-records)). No `sys.fettle.pending` item (C18). |
| Engine, base | `SafeFs.Delete` uses `FileDispositionInfoEx` 0x17 from build 17763, legacy below and on errors 87, 50 or 1, never a fallback on 5. Before each delete, FPI through the held handle: a file another process holds is deleted (its holder allowed it), every folder above it is kept for the run, and its bytes are reported as "freed when <program> closes". One retry after 500 ms for error 32 ([05 §11.1](05-files-in-use.md#111-engine-change-no-setting-a-holder-aware-posix-delete)). The 0x17 gate turns on only after the VM matrix shows 1809 to 22H2 refuse mapped data files with it. |
| Options | Ask programs to close; Delete at restart; Move aside; Stop services; End programs; Close handles (D4). Independent, never cumulative (C3). Tried per file in a fixed order, least harmful first; Delete at restart takes what is left (section 3). |
| Which items allow which option | System items without `inUse` keep 1.5's behaviour: Ask programs to close and Delete at restart (the restart gate already refuses user-writable paths). Move aside, Stop services, End programs and Close handles need the item to list them. `app.*`, `browser.*`, `game.*`, `sys.gpu.*` and `ChromiumApp` items allow none (C21), nor do leftover tiers B to D. Leftover tier A allows Ask programs to close, End programs (only images the pre-uninstall record lists) and Delete at restart as "quarantine at restart" after its VM test. Options never widen what an item selects: they act only on files the item already chose after its age and activity tests, so the age gate still protects `%TEMP%`. [INFERENCE: reconciles 01 Rec 20, 03 §7.5, 04 E13 and 07 §7.4a] |
| Pending folders | Move aside journals each file as "moved aside for deletion" with its file ID. At the start of a later run, an engine step finishes those deletes, matched by journal record and file ID, never by name, after the store reuse check ([05 §5.5](05-files-in-use.md#55-move-aside-into-a-held-pending-folder-move-aside)). Anything else found in a pending folder is reported, not deleted. It is the second half of an action the user already chose, so it needs no catalog item and no tick. |
| Stop services | The checks of C25, plus 05 §5.6: the service accepts stop, is not in a protected process, is not RPC, DCOM, EventLog, Plug and Play, Power, BFE or the firewall, nothing else in its `svchost` is critical, and the install and servicing guard is clear. |
| Guardrails | Never-touch processes by property. Install and servicing guard for Stop services, End programs and Close handles. Every option acts only on files inside the item's root, through the SafeFs handle. No option acts on other users' profiles or programs. Caps: Move aside 200 files and 2 GB; Stop services the listed services plus 4; End programs 5; Close handles 1 program and 16 handles. Pending folders: same volume, held by handle, databases and their companions never moved, nothing from the per-user folder ever queued at restart. Refused outright: remote `FreeLibrary`, cross-process unmapping, kernel unlock drivers, `BootExecute`, automated WinRE deletion ([05 §5.9](05-files-in-use.md#59-what-the-remaining-rows-mean)). |
| REFERENCE §3 | Files in use row: describe the holder-aware POSIX delete, FPI, the kept folders, "freed when closed", and the options with their gates; "handles inside other programs are closed only by the Close handles option, after a typed confirmation". Defaults row: add "presets carry no files-in-use option". |
| REFERENCE §6 | "Closing handles inside other programs": becomes "only with the Close handles option, in the form D4 chooses, after a typed confirmation; never automated, never in a preset", keeping its evidence plus 05's E15 and E25; unchanged if D4 says no. "Forcing programs closed (`RmForceShutdown`)": stays refused; add that ending a program happens only through End programs, after a confirmation in the window, for programs of the same user and session that are not elevated. "Asking services or console programs to close": stays; Stop services uses the service control manager and restarts the service, not Restart Manager. "Queuing deletes at the next restart in temp folders...": stays, plus "never from the per-user pending folder, and never for app caches". New rows: remote `FreeLibrary` and cross-process unmapping (T1055); kernel unlock drivers; `BootExecute`; automated offline deletion from WinRE ([05 §11.8](05-files-in-use.md#118-documentation-changes-that-go-with-this)). |
| Other docs | README: correct "Never forces files open" now (1.5 already ends `closeApps` programs, Explorer and OneDrive). Re-map ATT&CK IDs in one pass: T1562.001 now redirects to T1685, T1562.004 to T1686. Static rule L1 in REFERENCE §8 becomes "only inside the End programs and Close handles functions, after their checks". |
| Default | The base delete is on (an engine change rated low). Every option is off. The pending sweep acts only on journal records of an earlier Move aside. |

## 3. Settings

Rules for every risky setting (the files-in-use options, leftover tiers, registry tiers, PATH folders, "Uninstall with Fettle"):

- Chosen per run. Never stored in `settings.json` or anywhere else ([09 §4.4](09-ui-themes-about-logo.md#44-where-the-choice-is-stored)).
- Never set by a preset. `-Force` never selects them.
- Off at every window start, and never carried across "Restart as administrator" or the two-part hand-off.
- While any is on, a strip above the Analyze and Run bar names each one, with "Turn off" ([09 §4.11](09-ui-themes-about-logo.md#411-dialogs-and-the-look-of-risky-options)).
- `-Analyze` shows what each would do, holder by holder, and changes nothing.
- Unattended runs (`-Force`, scheduled) may use Ask programs to close and Delete at restart as 1.5 does, and Move aside for program images only. End programs and Close handles need the window and a fresh confirmation in every run ([05 §11.3](05-files-in-use.md#113-the-setting-files-in-use)). A run that asks for an option it may not use stops with exit code 2 before anything runs [INFERENCE: the same pattern as 1.5.1's exit 2 for an `-Exclude` that matches nothing, REFERENCE §9.8].

| # | Setting (window label) | Window control | CLI | Values | Default | Elevation | Unattended | Risk | Source |
|---|---|---|---|---|---|---|---|---|---|
| S1 | Delete only what programs allow | Text in Settings, "Files in use" | none | always on | on | no | yes | low | 05 §11.1 |
| S2 | Ask programs to close | Checkbox; then the 1.5 list dialog | `-InUse AskToClose` (alias `-CloseLockingApps`) | on, off | off | no | yes: the command line is consent, as in 1.5 | low | 05 §11.3. Not for app items (C21) |
| S3 | Delete at restart | Checkbox | `-InUse RestartDelete` (alias `-DeleteAtRestart`) | on, off | off | yes | yes | low | 05 §5.4, REFERENCE §9.7. Not for app items (C21) |
| S4 | Move aside | Checkbox; confirmation listing files and holders | `-InUse MoveAside` | on, off | off | no for the user's roots; yes for machine roots | program images only | moderate | 05 §5.5. The pending sweep that finishes it is an engine step (2.9) |
| S5 | Stop services | Checkbox; confirmation per service | `-InUse StopServices` | on, off | off | yes | no | moderate | 05 §5.6 with C25 |
| S6 | End programs | Checkbox; confirmation listing programs, every run | `-InUse EndPrograms` (window runs only) | on, off | off | no; elevated targets refused | no | high | 05 §5.7 |
| S7 | Close handles | Per D4: an expert setting in the main window, or a separate expert build; typed CLOSE either way | `-InUse CloseHandles` | on, off | off | yes | no | high | 05 §5.8; C29; D4 |
| S8 | Close running apps (existing) | Checkbox | `-CloseApps` | on, off | off | no | yes | low | Narrowed: acts only on items with `closePolicy: close` (03 §7.1 item 8) |
| S9 | Leftovers of removed programs | Category in the tree, nothing ticked; Leftovers report with the "Removed programs" list and the named search | `-Run -Include leftover.<hash>` only | tiers A to D | off | machine roots: yes | explicit ids only | low to high | 07 R1, R4, §8.2, §8.4 |
| S10 | Keep moved program files for | Combo | `-QuarantineDays 7, 30, 90, 0` (0 = until I purge) [INFERENCE: name] | 7, 30, 90, until I purge | 30 | n/a | yes | n/a | 07 §7.7; D6 |
| S11 | Settings, data and installer files in quarantine | Text | none | until I purge | until I purge | n/a | n/a | n/a | 07 §7.7 |
| S12 | Purge quarantine now | Button with a per-entry list | `-PurgeQuarantine [-Id <entry>]`; data and installer entries need `-Force` and ids | | | per store | ids required | irreversible | 07 §7.7 |
| S13 | Purge expired program files (`sys.fettle.quarantine`) | Catalog item, unticked; the expired list is shown first | `-Include sys.fettle.quarantine` | | **off** | per store | only when named | low | 07 R2, C18 |
| S14 | Abandoned registry entries | Category; tiers as groups; plantable entries first | `-Run -Include orphan.<hash>` only | tiers 1 to 3 | off | HKLM groups and tier 3: yes | explicit ids only | low, moderate | 06 R1, R2 |
| S15 | Dead PATH folders | Group inside "Abandoned registry entries"; report only until 06 R8 items 9 to 11 pass | `-Run -Include orphan.<hash>` (`pathsegment` items) only | one item per segment | off | machine value: yes, with a restore point | explicit ids only | low (user), moderate (machine) | 06 §7.35 |
| S16 | Uninstall with Fettle | "Uninstall..." on a program in the installed-apps list; confirmation with the exact command | `-Run -Include uninstall.<hash>`, one id per run, never with `-Force` [INFERENCE: CLI shape] | | off | per scope (07 §8.3.1) | no | high, irreversible | 07 §8.3, R4 |
| S17 | Theme | Theme box, top bar right; hidden in Contrast | `-Theme Auto, Light, Dark` (window only) | Auto, Light, Dark; Contrast follows Windows | Auto | no | n/a | none | 09 §4.1, §4.5; C26; D3 |
| S18 | As new | Preset box entry and "As new" guide button | `-Preset asnew` | | | | | | 08 R11, R12 |
| S19 | Run part | The guide picks it from the split decision (2.1); the header names both parts | `-Part User`, `-Part Machine` | narrows a run; never widens it | absent: today's behaviour | Machine: yes | yes | none | 08 R21; a part the token cannot do stops with exit 2 |
| S20 | Split id | none (internal) | `-SplitId <GUID>` | a checked GUID | absent | | | none | 08 §6.8.6; checked in both processes |
| S21 | Freshness report | Button | `-Freshness`, `-Freshness -Compare` | | report only | some rows need it | yes | none | 08 R1 |
| S22 | Developer caches, Game launcher caches | Preset box | `-Preset devcaches`, `-Preset gamecaches` [INFERENCE: ids] | | | | | | 04 §11.4 |
| S23 | Age (existing) | Existing box | `-AgeHours` | hours | 24 | | | | Meaning changes: newest of write and change time, plus the activity test (02 §18.1) |
| S24 | Backups (existing) | Existing | `-NoRegistryBackup`, `-NoRestorePoint` | | | | | | Orphan items refuse under `-NoRegistryBackup`; registry tier 3, the machine `Path`, leftover tiers B to D and `uninstall.<hash>` refuse under `-NoRestorePoint` (06 R4, 07 R5; D16) |

`-InUse` takes a list (`-InUse AskToClose,MoveAside`). Each old switch maps to exactly one option, so existing scripts keep their meaning.

## 4. "As new"

### 4.1 What it is

A preset (`asnew`) and a guide in the window. The target is the fresh baseline of note 01: Windows as it behaved when new, with the user's apps, files and settings kept. Inbox apps belong to "new"; removing them is the debloat categories' job. Fettle never starts "Reset this PC". It explains when only a reset will do and links to Settings > System > Recovery ([08 §6.6](08-as-new.md#66-when-to-say-use-reset-this-pc-instead)).

### 4.2 Order of operations

From [08 §6.2](08-as-new.md#62-steps), with C4, C22 and C24 applied.

| Step | What happens | Default | Undo |
|---|---|---|---|
| 0. Safety | Restore point when System Protection is on (say so when it is off; never turn it on); journal opened; "before" freshness report saved. In a two-part run, part 2 makes the restore point | on | - |
| 1. Inventory | "Added since Windows": apps, startup entries, services, tasks, filters, drivers, shell and browser extensions, each with its owner, size and cost. Windows-owned entries appear as a count. No trust labels (C24) | read only | - |
| 2. Leftovers | Leftover tiers (2.7) and registry tiers (2.8) as separate groups; the "Removed programs" list | nothing ticked | quarantine; registry export |
| 3. Caches and temp | Safe preset plus space-only items: `sys.temp.*`, `sys.inetcache*`, the safe `sys.cleanmgr.*` items, `sys.deliveryopt`, `browser.*.cache`, `wu.download`, `log.cbs`, `log.windowsupdate`, `sto.cleanmgr.upgradelogs`, `sto.cleanmgr.resetlogs`. Not `upgradediscarded` (high) and not `wu.cleanmgr.update` (step 5) (C22). The guide asks once whether to use "Ask programs to close" and "Delete at restart" for this run; they act on system items only (C21) | on | caches regenerate |
| 4. Startup review | Run keys, Startup folders, packaged startup tasks, and tasks with logon or boot triggers that Windows does not own, each with its owning program and launch time. Windows and security components named by event 101 are labelled, with no action | nothing ticked | journal |
| 5. Windows cleanup | `wu.analyze`. `wu.componentcleanup` and `wu.cleanmgr.update` offered only when the analysis recommends cleanup and the newest update is over 30 days old; otherwise Fettle says when Windows' own task last ran | analysis on, cleanup off | none |
| 6. Repair if a check says so | `rep.dism`, `rep.sfc` on damage; `rep.search` only when the index is broken; a large index gets a link to exclusions | off unless indicated | - |
| 7. Optimize and restart | `sto.optimize` ticked only when Windows' weekly run is overdue; restart prompt (Restart, not Shut down) | conditional | - |
| 8. After | "After" report once three normal boots are recorded | automatic | - |

Leftovers come before caches so caches of removed programs go with them. Startup review comes before the restart so the next boot shows its effect.

**Left out** ([08 §6.4](08-as-new.md#64-what-the-preset-leaves-out-and-why)): `slower-short` items (thumbnail, shader, font and icon caches, Prefetch, search rebuild), `log.eventlogs` (it erases the history the report compares), privacy items, debloat removals, hardening, every high-risk item, and every files-in-use option beyond the two the guide asks about.

### 4.3 The two-part run

From [08 §6.8](08-as-new.md#68-standard-accounts-administrator-protection-and-other-profiles-the-two-part-run). When the daily account is a standard user, or Administrator protection is on, elevation runs as another account. Today's "Wrong profile" rule then skips every per-user item, so a single elevated run does only the machine part. On the test PC the per-user part was about a third of the bytes and all of the startup entries that can be offered.

- **The split.** The decision function of 2.1 picks a single run, a two-part run, or part 1 only (elevation denied or UAC off). Elevated with no Explorer in the session: per-user items are skipped as "cannot tell whose profile" (fail closed).
- **Part 1** runs as the signed-in user, not elevated: per-user items, app caches, HKCU registry tiers, per-user leftovers, the user's startup entries. **Part 2** runs elevated after one prompt: machine items, the restore point, Windows cleanup, repair, optimize. Part 1 shows both results and offers the restart.
- **Hand-off.** One direction: part 1 starts part 2, never the reverse. The command line carries fixed names only (`-Gui -Preset asnew -Part Machine -SplitId <GUID> -Theme <name>`), each checked in both processes. Risky options, selections, `-Include`, `-Exclude`, `-AgeHours`, `-CatalogPath`, `-Winapp2` and `-LogRoot` are never carried. Part 2 reads nothing part 1 wrote; it returns numbers only, through the protected run key.
- **Script location.** Before offering part 2, and again at its start, Fettle reports when an account other than SYSTEM, Administrators and TrustedInstaller can change `Fettle.ps1` or a folder above it, and advises an administrators-only folder such as `%ProgramFiles%\Fettle`. It informs; it never edits permissions ([08 §6.8.6](08-as-new.md#686-the-hand-off)).
- **Journals.** New fields `user`, `part`, `splitId` (part 2 also `elevatedAs`, `interactive`). `-Restore` refuses a part 1 journal under another SID and a part 2 journal that holds an HKCU entry. The Restore list groups the two runs of a split.
- **Other profiles.** Fettle never loads another user's hive and never reads one already loaded under `HKU\<SID>`, including the signed-in user's own from an elevated process (D7, C26). Other accounts are listed with "To clean this account, sign in as it and run Fettle". Only `sys.temp.allusers` and `sys.recyclebin.all` keep acting on every profile, both off and in no preset ([08 §6.8.9](08-as-new.md#689-other-profiles-what-fettle-never-does)).
- **Restore point.** It exists only from part 2 on, so part 1 offers nothing whose rule requires one (registry tier 3 in HKCU, leftover tiers B to D in per-user roots).

### 4.4 The freshness report

`-Freshness` reads and changes nothing ([08 §5.1](08-as-new.md#51-the-freshness-report)):

- boot phases from Diagnostics-Performance event 100, each boot classified as setup, update, unclean or normal from the System and Setup logs;
- who slowed the boot (events 101 to 110); firmware time;
- the sign-in launch timeline from Shell-Core events, captured on every run because the log keeps only days;
- startup entries, packaged startup tasks, services, tasks and file-system filters beyond the baseline, each with its owning program, its cost and the action Fettle has for it (disable, uninstall, clean, or none);
- memory (commit against RAM and limit, available memory, hard faults), free space, search index, pending restart and pending updates (offline search only), uptime, component store, drivers, browser and shell extensions.

Rules ([08 §5.4](08-as-new.md#54-comparing-before-and-after)):

- Rows stay inside Fettle's scope: what Fettle can clean, disable or uninstall, and the boot, sign-in, memory and space numbers that show the effect. No row judges security state or trust (C24).
- Save reports under `%LOCALAPPDATA%\Fettle\freshness\`, never `%PROGRAMDATA%`, never uploaded.
- Compare medians of at least three normal boots on each side. Show deltas only beyond the before-side spread.
- Say which rows are missing without elevation, when `DPS` is off, and when logs were cleared.
- Never a score, never "problems found", no speed promise ([08 R15](08-as-new.md#7-recommendations-for-fettle)). A speed claim needs a freshness delta outside the G0 control's range on the aged VM (6.5).

New engine work it needs: packaged startup tasks in the startup provider (report first, C7), the `-Doctor` startup count fix, a boot check, a memory check, service, filter, shell-extension and browser-extension reports as owner-and-cost lists, and pending-update indicators (08 R2 to R10, R17, R18).

### 4.5 When "As new" may ship

The 2.0 gate is the Age 2 snapshot of the aged reference VM, or Age 1 until Age 2 exists ([08 §8.12](08-as-new.md#812-what-used-vm-means-for-the-20-gate)). "Report deltas reproducible" means: two clones of the same snapshot give the same offers, freed space within 5% [ASSUMPTION: tolerance], and freshness deltas on the same side of the G0 range. A source joins the "As new" defaults only with 0 false positives at A0, Age 1 and Age 2, and a passed app health check after G1 and G4 ([08 §8.11](08-as-new.md#811-how-the-results-order-the-plans-work), rule 1).

## 5. UI

### 5.1 Themes

From [09 §4](09-ui-themes-about-logo.md#4-themes-for-fettle):

- One token table, one column per theme. XAML uses `{DynamicResource Fe.<token>}`; code uses `SetResourceReference`. No literal colour remains; `ps_static_check.py` enforces it.
- Themes: Auto (default), Light, Dark, and Contrast. Contrast is never picked by hand. It applies whenever a Windows contrast theme is on, even over `-Theme`, and maps every token to a system colour.
- Light and Contrast first. They fix the nine failing text pairs and the splitter, and give "Run selected" its own template. Dark follows in 1.8.x with its own control templates (likely 600 to 700 lines). The request asks for themes; leaving Dark out would cut that request, and only the owner can make that cut (C30, D3).
- An elevated window started as another account never reads the user's hive for the theme. The theme arrives as `-Theme <name>` on the relaunch; without it the window uses Light, or Contrast (C26).
- Fettle gets its own brand hue, not Palisade's `#E87024` (D2). `dev/themecheck.py` checks every pair, rest, hover, pressed, focus and danger states included, without rounding.
- Dark title bar through `DWMWA_USE_IMMERSIVE_DARK_MODE` on build 22000 and later, best effort elsewhere, through in-memory P/Invoke rather than a new `Add-Type`. An explicit AppUserModelID gives the taskbar Fettle's icon (VM test first).
- Message boxes, file dialogs and the elevation prompt keep the Windows look; README says so.

### 5.2 About box

From [09 §5](09-ui-themes-about-logo.md#5-about-box):

- **Shows**: logo, name, version, release date, the SHA-256 of the running file (and whether it changed since start), the file path in environment-variable form, Windows (corrected name, build and UBR), PowerShell and .NET, session, theme, catalog, risky options on for this session, data folders, the copyright line, "Released under the MIT License", links, and notices.
- **New constants**: `FettleReleased`, `FettleCopyrightYear`, `FettleCopyrightHolder`, `FettleLicense`, `FettleRepoUrl`, `FettleIssuesUrl`. A doc check fails when the holder differs from `LICENSE` line 3. The holder is TRUValue Information Security (D1, settled).
- **Copy** uses the bug report's redaction rules, so no computer or user name leaves the PC. `-Doctor` and `-BugReport` print the same facts from the same function.
- **Notices** go to a new `docs/THIRD-PARTY-NOTICES.md` ([09 §5.2](09-ui-themes-about-logo.md#52-third-party-notices)):
  - BleachBit: facts checked against it, no code or definitions included, GPL-3.0, not affiliated;
  - CCleaner: a trademark of its owner, no code or rules;
  - winapp2.ini: CC BY-SA 4.0, shown only when loaded, never redistributed;
  - MITRE ATT&CK attribution;
  - Microsoft trademarks.
- **Links**: https only, from an allow-list of hosts. An elevated window never launches a link or opens a local file; it shows the URL with Copy.
- The header help line "yours to use" becomes "Licence: MIT (see LICENSE)".

### 5.3 Logo

From [09 §6](09-ui-themes-about-logo.md#6-logo):

- **Status.** No mark is drawn yet. 09 describes three concepts in words only.
- One closed outline in a 24 by 24 box, one fill, readable at 16 px, at least 3:1 on light and dark taskbars.
- Its own silhouette: not a shield, stake or rail (Palisade), not Microsoft's panes, not a lone sparkle.
- Concepts in words: A "Trimmed F", B "Fine fettle" (tile with a check cut out), C "Clean sweep" (tile with a curved wiped band). 09 recommends prototyping B and C (D2).
- **Pipeline**:
  1. A stdlib-only `dev/logo_src.py` writes WPF path markup, an SVG and an ICO with PNG frames 16 to 256.
  2. `dev/embed.py put logo` embeds the result as `$script:FettleLogoJson`.
  3. `Get-FettleLogo` uses `Geometry.Parse` for the header and `IconBitmapDecoder` for the window icon.
  4. A dev check regenerates the outputs and fails on any difference. The output is deterministic.
  5. Any failure means no logo and one log line; the window still opens.
- **Outputs "a logo that can be used" needs** [INFERENCE: beyond 09's list]: from the same script and the same outline, a README SVG for light and dark backgrounds, a 1280 by 640 PNG for the repository's social preview, a one-colour (monochrome) version, and a short usage page (clear space, minimum size, colours, what not to do). The dev check covers them too.
- **Name clearance.** Nobody has checked whether "Fettle" is registered or in use for software. That needs a search of the USPTO, EUIPO and WIPO databases in classes 9 and 42 before the logo is used publicly [ASSUMPTION: not searched in this research; not legal advice]. D17.
- The wordmark stays live text.

### 5.4 Settings page

[INFERENCE: built on 09 §4.11 and §4.12; no note designs the whole page]

- **Top bar, right end**: the Theme box and an About button. They stay apart from the options bar, which holds only choices for the next run.
- **A "Settings" panel** beside the options bar, in four groups:
  - **Selection**: age, risk limit, show hidden items.
  - **Files in use**: S1 to S6, and S7 where D4 puts it, each with one line saying what it does and what can be lost.
  - **Leftovers**: retention (S10), the expired list and Purge now (S12, S13).
  - **Safety**: restore point and registry backup state, read only, with the reason when System Protection is off.
- **Uninstall with Fettle** sits on each row of the installed-apps list, never in the Settings panel. It opens the confirmation dialog with the exact command.
- **Two-part header** in the "As new" guide: "Part 1: your account, no administrator needed" and "Part 2: this PC, an administrator signs in", with each step row showing its part.
- **Risky-options strip**: present while any risky option is on, and it cannot be dismissed. It uses Danger tokens and a warning mark drawn as geometry plus words, never colour alone.
- **Confirmation dialog**: a Fettle window, themed, owned by the main window. It lists what will be forced or removed (programs, files, keys, the uninstall command), what can and cannot be undone, and the restore-point state. Initial focus and the default button are Cancel. The destructive button names the action. Close handles needs a typed confirmation. The text and the answer go into the journal.
- **Keyboard**: a two-ring focus visual in own templates; a keyboard pass over the whole window; F1 unbound until there is help.

## 6. Development and testing

### 6.1 The build and test system to adopt

From [10 §4](10-dev-and-test.md#4-gap-table) and its recommendations. Stdlib-only Python stays; no compact build, no tree-sitter.

| Priority | Adopt | Recommendation |
|---|---|---|
| P1 | Real-parser check (`ParseFile`) in Windows PowerShell 5.1 and PowerShell 7 | 10 §3.2 |
| P1 | AST loader `tests/Load-FettleEngine.ps1`, setting `$ErrorActionPreference = 'Stop'` and `Set-StrictMode -Off`, until an `-EngineOnly` boundary exists | 10 R3 |
| P1 | Pester 5.5 to 5.999 (written to the Pester 6 rules); replay all 614 corpus cases | 10 R4 |
| P1 | Fix the platform-dependent mutant; run the mutation suite on Windows for every release; README says where counts were taken | 10 R12 |
| P1 | `dev/build.py` and a `src/` split along existing regions; the first split reproduces 1.5.2 byte for byte | 10 R1, [10 §5.1](10-dev-and-test.md#51-split-fettleps1-into-src-still-ship-one-file) |
| P1 | `-OperationTimeoutSec` on the 18 CIM reads only; none on the 4 writes | 10 R10 |
| P1 | Test-safety rules (6.2); `docs/REVIEW.md`; `CONTRIBUTING.md` | 10 R18, R21 to R23 |
| P2 | `-EngineOnly` boundary; psbugs rules; cmdlet tables with parameter types from `Get-Command`; doc check; PowerShell 2.0 parse gate; VM kit and inventory diff | 10 R2, R15 to R17, R26, R9 |
| P2 | Aged reference VM and `fettle.yield/1` records (6.5); baseline capture tool and captures (6.6) | 08 R25, 01 Rec 12 and 21 |
| P3 | XAML, binding and contrast checks; icon decode test (with the themes) | 10 R19 |
| P4 | Coverage; optional GitHub-hosted Windows runners (never instead of the Windows 11 run) | 10 R28 |

### 6.2 Test containment

From [10 §5.3 and §5.4](10-dev-and-test.md#54-testing-a-tool-that-deletes-layers-of-containment):

- **Layers**: pure corpus; fixture trees with canary files; a throwaway HKCU key and private hives (`RegLoadAppKey`); a VHDX test volume in a VM; a VM snapshot.
- **Fixture roots** never sit in the developer's `%TEMP%` or profile.
- **Mocks**: every mocked command that deletes or writes gets a default mock that throws.
- **Elevation**: no binary in a user-writable folder is started by an elevated run (`UserImage` tag).
- **Sweep**: the runner sweeps leftovers of killed runs first.
- **Before a revert**: commit, push and copy results off. A revert also reverts the repository and the agent session.
- **Restore points** are never the safety net.
- **Hardware limit**: the test PC cannot run Windows Sandbox or Hyper-V (no VMX or SLAT in the guest). Use host snapshots or a clone of the VM.
- **Credentials**: test accounts are made for the VMs only; no script types or stores a credential, and none enters the repository.

### 6.3 Harnesses per feature

From [10 §6](10-dev-and-test.md#6-testing-the-new-features):

- **App caches**: fake app roots, decoys and child processes for each owner test (03 §7.6); suite, remote-tool and peripheral rules refused with `security-state` or `app-data-pattern`; managed-PC signals with fake inputs.
- **Files in use**:
  - child processes that hold files in the six measured ways;
  - the shipped `-SelfTest` uses only `powershell.exe` children, never EXEs compiled at test time;
  - image cases, Restart Manager by process and the handle-close corruption demo (E15) run only in VMs;
  - E15 never runs in `-SelfTest` ([05 §11.9](05-files-in-use.md#119-test-plan));
  - Stop services: a service whose binary folder a standard user can change, one with a running dependent, a VPN-like test service; each must be refused (C25).
- **Registry orphans**:
  - fixture hives;
  - self-test keys under `HKCU\Software\Fettle\SelfTest`;
  - clean-install VM baselines with zero offers as the gate for tiers ([06 R8](06-registry-orphans.md#r8-tests));
  - PATH: `resolve_path_segment()` and `split_path_value()` corpora, a self-test of the writer on a throwaway `REG_EXPAND_SZ` value, and VM tests of expansion and service behaviour (06 R8 items 9 to 11).
- **Leftovers**: a before-install, after-uninstall diff on VMs with Inno, NSIS, MSI, Burn, Electron, Squirrel, Store and MSIX test programs ([07 R9](07-uninstall-leftovers.md#r9-tests)); per-type uninstaller runs with the composed command, job wait and protected TEMP; retention of removal records; the named-search gate.
- **Two-part run**: the decision table as labelled cases; injection cases for `-Part`, `-SplitId` and the run name; VM cases for a standard user, `ConsentPromptBehaviorUser` = 0, UAC off, Administrator protection, fast user switching, no Explorer, and `Fettle.ps1` in a user-writable folder ([08 §6.8.10](08-as-new.md#6810-tests)).
- **Baseline**: a diff corpus over recorded manifests.
- **VM matrix for files in use**:
  - builds: Windows 7 SP1, 8.1, 10 1607 to 22H2, and 11 23H2 to 26H2;
  - file systems: NTFS, ReFS, FAT32, exFAT;
  - accounts: a standard user and an administrator;
  - security: Defender, memory integrity, Smart App Control enforcement, an App Control script policy, Sysmon;
  - a Defender scan of each built script, and of the dormant Close handles test build (D4).

### 6.4 The first real run of 1.5.2

No PowerShell had executed 1.5.2 until this research. Steps 1 to 4 of [10 §7](10-dev-and-test.md#7-the-first-real-run-of-fettle-152-on-windows) ran read-only:

1. The hash matches.
2. The parser reports 0 errors in both hosts.
3. The Python checks pass, with one platform-dependent mutant (204 of 205 on Windows).
4. 79 corpus cases were replayed in both hosts, in and out of Pester 5.9.2, and all 79 passed. The other 535 of the 614 cases have not been replayed on Windows yet. Replaying them is step 4's remaining work (C23).

Steps 5 to 14 run in a clone of the test VM, after a snapshot and an inventory capture:

- `-List` and `-ExportCatalog`;
- `-Doctor`, which creates the run folder and a probe file;
- `-SelfTest` in each host and elevation;
- `-Analyze` per preset and category;
- `-Run -Preset safe -Force`, elevated;
- one feature item from PowerShell 7 with `-NoRelaunch`;
- `-Restore`;
- the window.

Each step passes only if the inventory diff equals the journal plus Fettle's own allowed traces. Those are the run folders, `HKLM\SOFTWARE\Fettle\Runs` and the `Fettle` event source, which `-Restore` does not remove (D13). Results go into a `docs/REVIEW.md` section "1.5.2: first run on Windows". Screenshots and logs that name the PC or user stay out of the repository.

### 6.5 The aged reference VM

From [08 §8](08-as-new.md#8-measured-yield-on-an-aged-pc). Every figure in the notes comes from a three-day-old test PC. The aged VM gives the plan's later gates a used PC to measure.

- **The VM.** UEFI, Secure Boot and a virtual TPM 2.0; 4 vCPUs, 8 GB, a 128 GB disk; Enterprise from stock Microsoft media only; one local administrator by `autounattend.xml`; Windows Update automatic; real clock, never moved forward; at least 2 idle hours a day on AC power, so Windows' own maintenance runs. It never runs on the test PC (no VMX or SLAT) and never on the dev machine.
- **Route.** A: 23H2 with a monthly-update backlog, then a real feature update to 26H2 and a real `Windows.old` (preferred, needs licensed media). B: 24H2 plus the 26H2 enablement package. C: the 90-day 26H2 evaluation, with no real feature update. The owner chooses (D18).
- **Timeline and snapshots.** A0 (clean, day 0), U5 (5 days after the feature update), Age 1 (about day 45), Age 2 (about day 85, inside the evaluation limit). A scripted daily use with a fixed app set (MSI, Inno, NSIS, Burn, Squirrel, MSIX, Store, Office, three browsers, two OEM-style suites), two uninstall waves, a second standard account and a deleted third account.
- **Runs.** At each snapshot, in a throwaway linked clone: every read-only report, an independent byte count, and group runs G0 (control), G1 (space), G2 (every leftover and registry offer ticked), G3 (startup), G4 (the whole guide). App health check after each run; regrowth after 1 and 7 days.
- **Records.** One `fettle.yield/1` record per source per run: allocated and logical bytes, items, true and false positives against hand-checked lists, unknowns, recall, freed space, run time, regrowth, freshness delta. Only aggregates and env-form paths are committed.
- **Rules** ([08 §8.11](08-as-new.md#811-how-the-results-order-the-plans-work)):
  1. A source is on by default, or joins "As new", only with 0 false positives at A0, Age 1 and Age 2, and a passed app health check after G1 and G4.
  2. A proposed source that holds under 1 MB and offers nothing at both ages moves later.
  3. Leftover tiers B, C and D and registry tier 3 ship only with at least 1 true positive on the aged snapshots and 0 Windows-owned or kept-app offers at A0, Age 1 and Age 2. One false positive blocks the item until it is fixed and measured again.
  4. No speed claim without a freshness delta outside the G0 range.
  5. Bounded sources are shown with their bound; regrowth is reported.
- **Age-0 facts** ([08 §8.9](08-as-new.md#89-age-0-baseline-on-the-test-pc)): the default-on items held about 2,570 MB on the test PC, and about 95% of it was the Delivery Optimization cache and `%TEMP%`, both setup-time downloads. `log.cbs` is 101.6 MB logical but 36.7 MB allocated, which is why allocated sizes (2.1, 08 R26) ship in 1.7.
- **Timing.** The VM needs about 85 real days. It is built during 1.6 so that Age 2 exists when 2.0 is ready [INFERENCE].

### 6.6 Baseline captures

From [01 §10.8](01-windows11-baseline.md#108-closing-the-baseline-gap-stock-media-home-and-pro-supported-hardware-oem-images): the offline pass on stock 26H2 consumer media (11 editions) and Enterprise evaluation media, then captures H1, H2, P1, P2 and E1 (2.6), then one OEM capture to test the OEM detector, not to seed a list. All on a maintainer host with nested virtualization and room for 256 GB virtual disks, which the test PC lacks. Privacy rules: test accounts only; account names and e-mails never in output; the profile folder written as `%USERPROFILE%`, SIDs as `{SID}`; recovery keys never read; names containing the device serial removed before anything leaves the PC.

## 7. Roadmap

Each version ships on its own. Risk grows down the table. "VM" means a run in a clone of the test VM or a VM from the matrix, with an inventory diff. The owner's decisions D10 and D20 shipped as 1.6.0 to 1.8.0 (Palisade overlap removed, app history in two phases), so the rows from 1.6 down keep their order and move to later version numbers.

| Version | Theme | Includes | Tested by | Ships when |
|---|---|---|---|---|
| 1.5.3 | Verify and narrow | First real run (6.4), including the replay of all 614 corpus cases. Fixes N1 and N3 ([REFERENCE §9.9](../../REFERENCE.md#99-fettle-152-comments-throughout)). Registry guard phase 0 (2.8). Self-exclusion of Fettle's own folders and keys. Uninstaller runner for the existing `bloat.win32.*` items: composed arguments when elevated, `Test-FettleWritableChain` on the uninstaller, protected TMP and TEMP, job wait (07 R7). Fail closed when elevated with no Explorer (08 R23). Other accounts' per-user scheduled tasks no longer offered by `task.<hash>` in elevated runs (08 §6.8.9). Link helper (https allow-list; no launch from an elevated window). CIM read timeouts. Narrowing catalog changes: `bloat.ms.office.onenote` moderate and off; `bloat.ms.microsoftofficehub` not pre-selected when it is the Copilot identity; `upgradediscarded` high; `log.cbs` spares live logs; `app.dev.npm` without `_npx`; `protectedAppx` additions; `\Recovery` and `\System Volume Information` denied on every volume; restore-point items out of presets. `-Doctor` security rows frozen (D10). Docs: README "never forces files open", ATT&CK re-map, licence line in the help, `-Doctor` help, dev-check counts. | AST loader and Pester replay of all 614 cases in both hosts; new corpus cases and mutants per fix; mutation suite on Windows; VM steps 5 to 14; an uninstall of a test Inno and MSI program through the new runner | Every VM step passes; the review record is written |
| 1.6 | Build and test system | `src/` split with `dev/build.py`; `-EngineOnly`; Pester suites and tags; test-safety rules; VM kit and inventory diff; cmdlet tables; psbugs rules; doc check; PowerShell 2.0 parse gate; CONTRIBUTING. Maintainer work: baseline capture tool, offline pass and captures H1 to E1 (6.6); the aged reference VM built and its snapshots started (6.5). No user-visible change. | The build reproduces 1.5.3's hash; every suite green in both hosts, elevated in the VM; capture manifests committed without personal data | Zero-diff build; A0 snapshot frozen |
| 1.7 | Read-only reports | `-Freshness` and `-Compare`; boot classification; Shell-Core capture; packaged startup tasks as a report; memory report; service, filter, shell-extension and browser-extension reports as owner-and-cost lists (C24); `-Doctor` startup count; pending updates; leftovers report with the "Removed programs" list and the named search (07 phase 1); registry orphan report with dead PATH folders and the plantable flag (06 phase 1); allocated sizes with each file ID once (08 R26); "Added since Windows" with the 26100 amd64 baseline, the hardware-state list and the OEM detector, if captured (D8, D12); managed-PC signals and the Security Center leftover line in `-Doctor` | Side-effect oracle: the inventory diff of every read-only mode is empty; resolver, ownership, reference-index and PATH corpora; no-probe cases for UNC and WebDAV; clean-install VMs show zero leftover and orphan candidates; reports run on A0 and Age 1 | Empty diffs; zero candidates on clean VMs |
| 1.8 | Look and identity | Tokens; Light and Contrast; the nine contrast fixes; `themecheck.py`; About box and constants; `THIRD-PARTY-NOTICES.md`; logo pipeline with every output of 5.3; window icon; `-Theme`; AppUserModelID; settings panel layout (no risky options yet). Dark in 1.8.x unless the owner cuts it (D3). | Contrast check with seeded faults; `-SelfTest` builds every window in every theme; icon decode at 16, 32, 48 and 256 px; doc check that holder, year and licence agree with `LICENSE` | D2 and D17 decided (D1 is settled) |
| 1.9 | Engine accuracy and Windows junk | Age and activity test; reserve-aware results; servicing gate; handler preflight; MSI API helper (read only); run-time redirects; installer-source guard; the new 02 items, all off, with `$PatchCache$` and the root vendor folders as reports only (C19, C20); Windows family and UBR detection; the Win32 Copilot item with `key` and `publisher`. `sys.temp.systemtemp` and `sys.configmsi` only after a VM servicing-cycle test. | Corpus for the age, activity and gate rules; MSI helper stop conditions against fixtures; VM runs during and after a cumulative update; yield records on A0 and Age 1 | Gate proven on a VM with servicing in progress |
| 1.10 | App caches | `owner` and `closePolicy`; R1 to R7; `ChromiumApp`; named everyday, developer and game items; suites, peripherals, remote tools and agents with their refusals; `cacheRoot` (same account only) and markers; E11 gate and `atomic`; `report` action; Squirrel and electron-updater handlers; the two new presets; winapp2 importer hardening; never-touch lint; the lint rule that app items take no files-in-use option (C21); then the generic `app.chromium.caches` | Fake roots and decoys; child processes for each owner test; a same-name process with another image is never treated as the owner; winapp2 replay with the new reason counts; Dev Drive VHD for ReFS; G1 on Age 1 with the app health check | No data folder removed in any fixture or VM app |
| 1.11 | Files in use, base | Holder-aware POSIX delete (0x17 from 17763, after the VM matrix); FPI holders; retry; never-touch by property; "freed when closed"; `-InUse` with the two aliases; Ask programs to close extended to FPI holders, for system items only | E1 to E6, E9, E11 to E13, E20, E21 in `-SelfTest`; mutants for each rule; VM matrix of builds and file systems | The matrix confirms 0x17 refuses mapped data files on 1809 to 22H2, or the fallback is used |
| 1.12 | Quarantine, Uninstall with Fettle, tier A, registry tiers 1 and 2 | Quarantine store with reuse check, restore integrity and purge; `sys.fettle.quarantine` (off); `-PurgeQuarantine`; pre-uninstall record; "Uninstall with Fettle" (`uninstall.<hash>`) for MSI, Inno Setup and Burn, then NSIS, InstallShield and Squirrel after their VM scenarios; tier A, with Ask programs to close and Delete at restart as its only in-use options; `exp.shortcuts.broken` extensions; registry tiers 1 and 2 with shape allowlist, hard deny list, link check, required backups and DACL restore; dead PATH segment removal once 06 R8 items 9 to 11 pass (else 1.12.x); the REFERENCE §3 and §6 registry, PATH, quarantine and Elevation changes. All off. | `-SelfTest` quarantine fixtures (tampered byte, extra file, stream, junction, squatting, phantom path); registry self-test keys with a link; PATH writer self-test; install-and-uninstall VM scenarios against a hand-checked list; G2 on Age 1 | Zero offers on clean VMs; every restore check refuses its hostile case |
| 2.0 | "As new" | `asnew` preset and guide (steps 0 to 8) over every source shipped so far, with C22 applied; the two-part run (`-Part`, `-SplitId`, journal fields, script location check, grouped Restore list); conditional repair; Reset advice; packaged startup task disable only after its VM test | Guide walk-through (G4) on the Age 2 snapshot of the aged VM (Age 1 until Age 2 exists); before and after reports over three normal boots; preset lint (no `slower-short`, no option, no tier, no high item); the two-part VM cases | Rules 1 and 4 of 6.5 hold; report deltas reproducible on two clones |
| 2.1 | Files in use, options | Move aside with the journal-bound pending sweep; Stop services with the checks of C25; End programs (window only); tier A End programs for images the pre-uninstall record lists; the same service checks for catalog items that list services; risky-options strip; confirmation dialog; install and servicing guard; caps | Holder harness in the VM (images, mapped views, services); hostile cases (junction swap, squatted `%PROGRAMDATA%\Fettle`, two same-name files, MSI install in progress, user-writable service folder, running dependent); Sysmon and Defender events recorded per option | No unexpected events; every mutant killed |
| 2.2 | Leftover tiers B and D, registry tier 3 | Tier B; `sto.installer.orphans` (quarantine, kept until purge); registry tier 3 (COM groups) with restore point (D16); tier A "quarantine at restart" only if a VM shows a delayed rename moves a non-empty folder | Clean-install baselines on Windows 7 SP1, 10 22H2, 11 24H2, 25H2, ARM64 and Insider show zero Windows-owned offers; aged-VM rule 3 (6.5) | Zero Windows-owned offers; rule 3 holds |
| 2.3 | Leftover tier C | Tier C (data roots, with removal evidence, kept until purge), including abandoned app roots (C8); named-search hits only after 07 R9's aged-VM gate; `task.orphan.<hash>` if 06 agrees; `Packages` folders only if VMs show Windows leaves them | Same VM scenarios plus deleted-account and archived-app cases; aged-VM rule 3 | Hand-checked list matches; rule 3 holds |
| Close handles | Per D4 | `-InUse CloseHandles`, typed confirmation, strict-handle check, 1 program and 16 handles per run; in the main build behind an expert setting, or in a separate expert script, as D4 decides after the dormant-code scan | E14 and E15 in the VM only; Defender and AMSI scans of the build that carries it | Only if D4 says yes |

## 8. Risks and how each is contained

| Risk | What could happen | Containment |
|---|---|---|
| Data taken for a cache | Chromium `Local Storage`, Office caches, OneNote caches or Drive uploads deleted | Cache list plus signatures (R5); data-folder deny lists in the catalog lint and the winapp2 importer; owner tests; off by default (2.4, 2.5) |
| Redirected privileged operation | A junction sends an elevated delete, move or write elsewhere | SafeFs handles and final-path checks; machine stores created and checked by Fettle; nothing queued from user-writable places; `settings.json` written only unelevated; RedirectionGuard stays on |
| Elevated run of a planted binary or argument | A writable Uninstall key or service binary makes elevated Fettle run someone else's code, or a planted `/LOG=` switch overwrites a file | Composed uninstall arguments; `Test-FettleWritableChain` on uninstallers and service binaries (C25); protected TEMP; script location check before part 2; no Windows tools as uninstallers |
| Breaking a running program | The holder's folder is removed; a moved DLL is missed; a program is ended with unsaved work | Holder rule keeps folders; the main-EXE folder is skipped; databases are never moved; app items take no option (C21); End programs needs a confirmation every run; caps; journal |
| Silent corruption from closed handles | A write lands in the wrong file after handle reuse (measured, E15) | Off and typed confirmation in any form D4 picks; strict-handle check; never protected or critical processes; 1 program and 16 handles |
| Stopping the wrong service | A VPN, backup or security agent stops; dependents stop; a service restarts from a changed binary | Checks of C25; install and servicing guard; caps; journal |
| Registry false positives | A Windows-owned or "cannot tell" entry removed; a network path probed | Careful resolver ("unknown" is never "missing"); ownership rules and baselines; hard deny list; shape allowlist; backup required; tier 3 last |
| Broken PATH | A live or unjudged segment removed; the value kind changed; concurrent edits lost | Judged local volumes only; "cannot tell" rules; compare-and-swap with read-back; kind kept; whole value journaled; merge-style undo; report-only first |
| Leftover false positives | A portable app's, MSIX app's or other user's folder moved | Reference index, not names; removal evidence for data roots (C8); tiers; quarantine with retention by class; restore integrity; guards 15, 18 and 19; aged-VM rule 3 |
| Irreversible uninstall | The wrong program removed, or an uninstaller misbehaves | One at a time; exact command shown; restore point; no Windows tools, suites or agents; pre-uninstall record; tier A for what is left |
| Interfering with servicing or installs | Cleaning or stopping services mid-update | Servicing-busy gate; install guard for Stop services and End programs |
| Wrong profile | Per-user items act on the elevating account, or HKCU entries are replayed into another hive | Split decision; fail closed with no Explorer; no HKU reads (C26); journal `user` check on `-Restore` |
| Restore point unavailable | System Protection is off, so tiers that need a restore point never run, or run without one | Fail closed until D16 decides; Fettle never turns System Protection on; the reason is shown |
| Scope drift into Palisade | Fettle gains security checks, trust verdicts or hardening | The boundary table; no signer-based trust labels (C24); reports limited to what Fettle can clean, disable or uninstall; security registrations never offered; suites and agents only named, never removed; `-Doctor` security rows, including the persistence review (IFEO, Winlogon, AppInit, WMI consumers), frozen (D10) |
| Flagged as malware | Termination, handle duplication or mass renames trip EDR | No injection techniques; original names kept on moves; caps; Defender and AMSI scans of each build; Sysmon runs in the VM matrix |
| Misleading claims | Scores or "errors found" that Microsoft's unwanted-software criteria describe | Values with sources only; no scores; no speed promise without an aged-VM delta ([06 R6](06-registry-orphans.md#r6-wording), [08 R15](08-as-new.md#7-recommendations-for-fettle)) |
| Wrong space figures | POSIX deletes, reserves, hard links, compression and the quarantine hide or inflate freed space | Allocated size, file-ID counting, "freed when closed", reserve-aware results, "pending purge", free-space change measured |
| Losing the undo | Fettle cleans its own journal; a purge removes settings | Self-exclusion; no automatic purge at all (C18); settings and installer files purged only with a listed confirmation |
| Untested code on Windows | 1.5.2 never ran; new code may fail on old builds | First run (6.4); VM matrix per feature; aged VM; unknown results never mean "missing" |
| Harm to the dev machine | Tests delete real files | Containment layers; throwing default mocks; fixture roots off the profile; snapshot discipline; aged VM and captures on a separate host |
| Licences | GPL, CC BY-SA or proprietary content copied | Facts only from BleachBit and CCleaner; winapp2 never bundled; BCU facts only; notices file |
| Name or logo conflict | "Fettle" or the mark clashes with a registered trademark | Clearance search before public use (D17) |
| Locked-down PCs | App Control or Smart App Control puts Fettle in Constrained Language Mode, where `Add-Type` fails | Report it cleanly at start; VM test with script enforcement |
| Privacy | Reports, screenshots or captures name the PC, user or device | Local reports under `%LOCALAPPDATA%`; environment-variable paths; Copy and bug reports redacted; capture privacy rules (6.6); no usage-history stores read |
| Old Windows | Windows 7 and 8.1 behave differently and cannot be tested yet | Gate features by Windows capability; a gated-off part returns "unknown"; D9 |

## 9. Decisions for the user

| # | Decision | Options | This plan suggests |
|---|---|---|---|
| D1 | Copyright line in the About box | **Settled on 2026-12-14.** The owner chose TRUValue Information Security, and `LICENSE` line 3 already reads "Copyright (c) 2026 TRUValue Information Security" (commit 47238b9, C16). | Show "Copyright © 2026 TRUValue Information Security" from one constant, and let the doc check compare it with `LICENSE` |
| D2 | Brand colour and logo | A hue other than Palisade's orange; concept A, B or C; who draws the final outline; the extra outputs of 5.3 | Prototype B and C (09); produce every output from the one script |
| D3 | Dark theme and theme storage | Build Dark now, in 1.8.x, or never; store the theme in `settings.json` or not. Leaving Dark out is a cut of the request for themes (C30) | Dark in 1.8.x; theme not stored at first. Only the owner can cut Dark |
| D4 | How far files in use goes, and where Close handles lives | Ship Move aside, Stop services and End programs? Close handles: (a) main build behind an expert setting, which matches the request for "a setting option"; (b) a separate expert build; (c) not at all. 05's reason for (b) is an unmeasured AMSI and Defender [INFERENCE] | Ship the first three behind confirmations. Measure first: scan a test build with the Close handles code present but dormant in the VM matrix. If nothing flags it, (a); if it is flagged, (b). (b) or (c) departs from the request (C29) |
| D5 | Remember low-risk options | May "Ask programs to close" and "Delete at restart" be remembered across windows? | No (09 §4.4) |
| D6 | Quarantine retention | Program files: 7, 30, 90 days or until purge; data and installer files: until purge; a `-Doctor` reminder after some months? | 30 days; until purge; a reminder after 6 months [INFERENCE]. Nothing is purged without the user's action (C18) |
| D7 | Registry tier 3 and other users | Read other users' hives? Report the Default user hive? Extended by 08: never read a hive already loaded under `HKU\<SID>`, the signed-in user's included, from an elevated process | Never read other users' hives, loaded or not; report the Default hive only |
| D8 | Shipping the baseline | Inside `Fettle.ps1`, as a signed side file, or not at all | Decide by measured size after the first capture |
| D9 | Windows 7 SP1 and 8.1 | Keep full support (needs VMs and media), gate new features to Windows 10 1809 and later, or drop | Gate new features; keep 1.5 behaviour there |
| D10 | Overlap with Palisade | The 12 "Security: hardening" items and `-Doctor`'s security rows (Secure Boot to persistence review, new in 1.4): keep, freeze, move to Palisade, or remove | Decided 2026-12-15: remove. Fettle 1.6.0 removed the items, the preset and the security rows (REFERENCE.md 9.11) |
| D11 | Deep preset scope | Let the new NVIDIA and AMD shader paths join Deep through the existing items, or split them out | Join (shader caches only; CUDA stays out) |
| D12 | Test machines | A Windows 10 22H2 VM; Windows 7 SP1 and 8.1 media; a host with nested virtualization; a clone of the dev VM for destructive runs; optional CI runners | Clone first, then the nested-virtualization host (needed for 6.5 and 6.6), then Windows 10 |
| D13 | Lasting traces | Should `-Restore` remove the `Fettle` event source when no journal remains? | Owner's call; tests list it as allowed until then |
| D14 | Native tool commands | Confirm the new rule that Fettle never runs developer tools or launchers to clean | Confirm |
| D15 | Release date source | A constant edited with the version, or the release tag's commit time | A constant checked against CHANGELOG |
| D16 | Restore-point gate | 06 R4 and 07 R5 require a restore point for registry tier 3, HKLM groups, the machine `Path`, leftover tiers B to D and uninstalls. System Protection was off on the test PC; point-in-time restore is off on Enterprise and Education and needs a 200 GB OS volume on Home and Pro. Options: (a) keep the requirement, so these tiers do nothing on many PCs; (b) accept Fettle's own export or quarantine per tier as enough; (c) allow a run without one after a typed acknowledgement | (a) until the captures H1, P1 and E1 show how often System Protection is on by edition; then decide per tier. Fettle never turns System Protection on |
| D17 | Name and logo clearance | Search "Fettle" in the USPTO, EUIPO and WIPO databases (classes 9 and 42) before public logo use; who does it | Do it before 1.8 ships the logo [ASSUMPTION: not searched; not legal advice] |
| D18 | Aged VM route and licences | Route A (licensed 23H2 media, real feature update), B (24H2), or C (90-day evaluation); a Microsoft 365 licence for document editing in the use script | A if licensed media is available, else B |
| D19 | `sto.installer.patchcache.policy` | Keep the reversible `MaxPatchCacheSize` policy item (moderate, off, frees nothing now), or drop it as a setting rather than cleaning | Keep, off, never in a preset (C19) |
| D20 | App history (notes 11 and 12) | Which apps' history lists Fettle clears, and how: only what today's actions can do, or also in-place edits of settings files; fixtures or real apps on the test PC; whether to fix the unsaved-work findings | Decided 2026-12-15: two phases. Phase 1, in 1.7.0: eleven items with today's actions, each app in its own group, never closing the app (`closePolicy`). Phase 2 later: in-place edits (`inisection`, `xmlnode`, `apphive`, `jsonkey`). Fixtures now; real apps on the test PC later, each install with the owner's OK. a winapp2 rule that can delete unsaved work or bookmarks is marked high risk and "loses data", so the run confirmation warns first (the owner first chose to refuse such rules, then to allow them with a warning); `sys.temp.appx` and `bloat.ms.windowsnotepad` stay as they are (REFERENCE.md 9.12). Phase 2 shipped in 1.8.0: nine more items and in-place edits that write through the handle they read with (REFERENCE.md 9.13) |

**Open questions that feed these decisions:**

- How often System Protection is on, by edition and disk size, on clean installs (D16). Captures H1, P1 and E1 record it.
- Whether Disk Cleanup's "Windows Update Cleanup" keeps the 30-day rollback window (C22). A VM test.
- Whether AMSI or Defender flags the main script when the Close handles code is present but dormant (D4).
- Whether "Fettle" is clear to use as a software name and mark (D17).
- Whether a Remote Desktop session on a Windows client receives S-1-5-13 (07 open question 26). The composed-argument rule makes the answer unnecessary for safety.
- How many dead PATH segments, and how many plantable ones, an aged PC has (6.5).

## 10. Cross-references

| Topic | Where |
|---|---|
| Windows 11 detection and release map | [01 §2.3](01-windows11-baseline.md#23-rules-for-fettle) |
| Fresh-install footprint and reference format | [01 §4](01-windows11-baseline.md#4-disk-footprint-measured), [01 §10](01-windows11-baseline.md#10-a-per-build-fresh-install-reference-for-cleaning) |
| Stock media, Home and Pro, supported hardware, OEM images | [01 §6.7](01-windows11-baseline.md#67-apps-on-the-install-media-read-without-mounting), [01 §10.8](01-windows11-baseline.md#108-closing-the-baseline-gap-stock-media-home-and-pro-supported-hardware-oem-images), [01 §10.8.5](01-windows11-baseline.md#1085-oem-images) |
| Sparse identity packages, Copilot | [01 §6.2](01-windows11-baseline.md#62-installed-packages-that-are-not-provisioned), [02 §13](02-windows-junk.md#13-edge-engine-copies-and-the-copilot-app) |
| Startup tasks on a fresh install | [01 §7.1](01-windows11-baseline.md#71-startup-entries), [08 §5.3](08-as-new.md#53-reference-values-from-the-test-pc) |
| Registry traps on a clean PC | [01 §8.5](01-windows11-baseline.md#85-traps-for-an-abandoned-entry-cleaner-seen-on-a-clean-pc), [01 §8.7](01-windows11-baseline.md#87-traps-for-the-referenced-file-is-missing-test) |
| Disk Cleanup handlers | [02 §2](02-windows-junk.md#2-disk-cleanup-handlers-on-build-26300) |
| Temp folders, reserves, restore points | [02 §3](02-windows-junk.md#3-temporary-folders), [02 §5.1](02-windows-junk.md#51-reserved-storage-and-bytes-freed), [02 §11](02-windows-junk.md#11-search-backup-file-history-and-restore-points) |
| Windows junk engine changes and items | [02 §18](02-windows-junk.md#18-recommendations-for-fettle) |
| Chromium, Electron, WebView2 pattern | [03 §2](03-app-caches-everyday.md#2-the-generic-chromium-pattern-electron-cef-webview2) |
| App detection and inventories | [03 §3](03-app-caches-everyday.md#3-detecting-installed-apps), [03 §4](03-app-caches-everyday.md#4-app-inventories) |
| Security suites, peripherals, remote tools, agents, managed PCs | [03 §4.8](03-app-caches-everyday.md#48-third-party-security-suites), [03 §4.9](03-app-caches-everyday.md#49-hardware-and-peripheral-utilities), [03 §4.10](03-app-caches-everyday.md#410-remote-support-tools), [03 §4.11](03-app-caches-everyday.md#411-management-agents), [03 §4.12](03-app-caches-everyday.md#412-detecting-mdm-and-configuration-manager-and-what-it-changes) |
| winapp2 risky rules and importer | [03 §6](03-app-caches-everyday.md#6-winapp2ini-licence-coverage-and-risky-rules), [03 §7.4](03-app-caches-everyday.md#74-changes-to-the-winapp2-importer), [04 §10](04-app-caches-dev-games.md#10-winapp2-coverage-for-this-area) |
| Developer caches, moved caches, in-use gate | [04 §3](04-app-caches-dev-games.md#3-engine-concerns-shared-by-many-caches), [04 §11](04-app-caches-dev-games.md#11-recommendations-for-fettle) |
| Game launchers and GPU caches | [04 §8](04-app-caches-dev-games.md#8-inventory-game-launchers-and-games), [04 §9](04-app-caches-dev-games.md#9-inventory-gpu-drivers-and-shader-caches) |
| Why files are in use; techniques ranked | [05 §2](05-files-in-use.md#2-how-windows-keeps-a-file-from-being-deleted), [05 §5](05-files-in-use.md#5-removal-techniques-safest-first) |
| Stop services and Close handles | [05 §5.6](05-files-in-use.md#56-stop-and-restart-services-stop-services), [05 §5.8](05-files-in-use.md#58-close-handles-inside-other-programs-close-handles-expert) |
| Never-touch processes and files | [05 §8](05-files-in-use.md#8-processes-fettle-must-never-touch), [05 §9](05-files-in-use.md#9-files-fettle-must-never-force) |
| Files-in-use options, wording, journal, tests | [05 §11](05-files-in-use.md#11-recommendations-for-fettle) |
| Registry resolver, ownership, categories | [06 §5](06-registry-orphans.md#5-telling-missing-from-cannot-tell-the-resolver), [06 §7](06-registry-orphans.md#7-orphan-categories) |
| Dead PATH folders | [06 §7.35](06-registry-orphans.md#735-dead-path-folders-machine-and-user-path), [06 §7.35.7](06-registry-orphans.md#7357-exceptions-referencemd-needs) |
| Registry guard gaps and tiers | [06 §9](06-registry-orphans.md#9-fit-with-fettles-safety-model), [06 recommendations](06-registry-orphans.md#recommendations-for-fettle) |
| Leftover detection, guards, confidence | [07 §6](07-uninstall-leftovers.md#6-detection-references-not-names), [07 §6.4](07-uninstall-leftovers.md#64-guards) |
| Quarantine, restore, retention | [07 §7](07-uninstall-leftovers.md#7-quarantine-and-purge-later) |
| Removal records, Uninstall with Fettle, named search | [07 §8.2](07-uninstall-leftovers.md#82-removal-records-that-windows-keeps), [07 §8.3](07-uninstall-leftovers.md#83-uninstall-with-fettle), [07 §8.4](07-uninstall-leftovers.md#84-find-what-a-program-left-behind-a-program-the-user-names) |
| Leftover tiers and phasing | [07 recommendations](07-uninstall-leftovers.md#recommendations-for-fettle), [07 R10](07-uninstall-leftovers.md#r10-phasing) |
| Why a used PC feels slow; myths | [08 §2](08-as-new.md#2-why-a-used-pc-feels-slower-ranked-by-real-impact), [08 §3](08-as-new.md#3-myths-what-does-not-make-a-pc-feel-new) |
| Microsoft's own "as new" tools | [08 §4](08-as-new.md#4-microsofts-own-as-new-tools) |
| Freshness report and "As new" guide | [08 §5](08-as-new.md#5-measuring-freshness-read-only), [08 §6](08-as-new.md#6-the-as-new-preset-and-guide) |
| Two-part run and other profiles | [08 §6.8](08-as-new.md#68-standard-accounts-administrator-protection-and-other-profiles-the-two-part-run), [08 §6.8.9](08-as-new.md#689-other-profiles-what-fettle-never-does) |
| Aged reference VM, yield records and rules | [08 §8](08-as-new.md#8-measured-yield-on-an-aged-pc), [08 §8.11](08-as-new.md#811-how-the-results-order-the-plans-work), [08 §8.12](08-as-new.md#812-what-used-vm-means-for-the-20-gate) |
| Themes, About box, logo | [09 §4](09-ui-themes-about-logo.md#4-themes-for-fettle), [09 §5](09-ui-themes-about-logo.md#5-about-box), [09 §6](09-ui-themes-about-logo.md#6-logo) |
| What not to borrow from Palisade | [09 §3.3](09-ui-themes-about-logo.md#33-what-not-to-borrow), [10 §1.1](10-dev-and-test.md#11-what-is-ported-and-what-is-not) |
| Dev system gaps, design, first run | [10 §4](10-dev-and-test.md#4-gap-table), [10 §5](10-dev-and-test.md#5-design), [10 §7](10-dev-and-test.md#7-the-first-real-run-of-fettle-152-on-windows) |
| Contributing outline | [10 §8](10-dev-and-test.md#8-contributingmd-outline-for-fettle) |
| Current safety model and refusals | [REFERENCE §3](../../REFERENCE.md#3-safety-model), [REFERENCE §6](../../REFERENCE.md#6-what-fettle-deliberately-does-not-do), [REFERENCE §9.7](../../REFERENCE.md#97-fettle-15-files-in-use), [REFERENCE §11.3](../../REFERENCE.md#113--doctor) |
