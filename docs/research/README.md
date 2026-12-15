# Research notes

Research for Fettle after 1.5.2, written in December 2026. Fettle cleans; AIP-Palisade checks and hardens security settings. They are two different tools. These notes borrow only mechanisms from Palisade (themes, the About box, the logo pipeline, the development and test rigour), never its security scope. Fettle reports owners and costs, never trust verdicts, and it changes no security setting.

Measurements were taken read-only on one Windows 11 test PC (build 26300). Experiments touched only files and processes created for them. Each fact carries a tag: VERIFIED (with a source), MEASURED, INFERENCE, ASSUMPTION or COMMUNITY. Paths use environment variables.

## Index

| Note | What it answers |
|---|---|
| [00-PLAN.md](00-PLAN.md) | The plan: which note wins where notes disagree (C1 to C30), the cleaning model, new settings, "As new" with the two-part run, UI, dev and test with the aged reference VM, the roadmap, risks and the owner's decisions (D1 to D19). Revised after a critic review: nothing new is pre-ticked, and unsafe items are removed or gated. |
| [01-windows11-baseline.md](01-windows11-baseline.md) | What a fresh Windows 11 install holds on disk, in the registry and in startup lists, and how to capture a per-build reference to compare a used PC against. §6.7 reads app names from install media without mounting; §10.8 covers stock media, Home and Pro, supported hardware and OEM images. |
| [02-windows-junk.md](02-windows-junk.md) | Where Windows itself puts temp files, logs, dumps, update and upgrade remnants; which are safe to remove, which need a gate, and which to keep refusing. |
| [03-app-caches-everyday.md](03-app-caches-everyday.md) | Caches of everyday apps, the generic Chromium, Electron and WebView2 pattern, how to tell cache from user data, how to detect installed apps and whether their owner is running. §4.8 to §4.12 cover security suites, peripheral utilities, remote-support tools, management agents and managed PCs. |
| [04-app-caches-dev-games.md](04-app-caches-dev-games.md) | Caches of developer tools, IDEs, game launchers, games and GPU drivers; moved caches, linked stores, and why Fettle should not run the tools' own clean commands. |
| [05-files-in-use.md](05-files-in-use.md) | Why Windows refuses to delete a file in use, every technique to remove one ranked by harm, and the opt-in "Files in use" options with their guards and tests. |
| [06-registry-orphans.md](06-registry-orphans.md) | How to find registry entries that point at nothing, tell "missing" from "cannot tell", and remove them in tiers with backups, without the faults of classic registry cleaners. §7.35 covers dead PATH folders. |
| [07-uninstall-leftovers.md](07-uninstall-leftovers.md) | How to find what uninstalled programs leave behind by references, not names, and remove it through a quarantine that can be restored and purged later. §8 covers programs removed before Fettle ran, Windows' removal records, the named search and "Uninstall with Fettle". |
| [08-as-new.md](08-as-new.md) | What makes a used PC feel slower than a new one, how to measure freshness read-only, and the order of an "As new" preset and guide. §6.8 covers the two-part run for standard accounts and Administrator protection; §8 defines the aged reference VM and the yield rules. |
| [09-ui-themes-about-logo.md](09-ui-themes-about-logo.md) | Theme tokens and the contrast check, an About box with the copyright line and notices, and a logo pipeline for Fettle. |
| [10-dev-and-test.md](10-dev-and-test.md) | The state of Fettle's checks on Windows, the build and test system to adopt, containment for testing a tool that deletes, and the first real run of 1.5.2. |
| [11-app-history-editors-tools.md](11-app-history-editors-tools.md) | Where editors, archivers, file transfer and remote access tools and the inbox Store apps keep their history, what next to it is user data, and the edit actions Fettle needs to clear it. Phase 1 shipped in 1.7.0, phase 2 in 1.8.0. |
| [12-app-history-media-docs.md](12-app-history-media-docs.md) | The same for media players, image, audio and video tools and document viewers, including resume positions and pins. |

## Reading order

1. **00-PLAN** for the decisions and the roadmap. Its section 1 says which note wins where notes disagree; its section 9 lists what the owner must decide.
2. **01, 02** for what Windows holds when fresh and what it accumulates. 01 §10.8 says what is still unmeasured on stock Home and Pro PCs.
3. **03, 04** for application caches, including suites, agents and managed PCs (03 §4.8 to §4.12).
4. **05, 06, 07** for the opt-in risky areas: files in use, registry orphans and dead PATH folders, uninstall leftovers and "Uninstall with Fettle". Read 05 before 07, which builds on its options.
5. **08** for how the pieces combine into "As new", the two-part run (§6.8) and the aged-VM gate (§8).
6. **09, 10** for the look of the tool and how it is built and tested.
7. **11, 12** for the history lists apps keep, and what Fettle may clear of them.

Where a note and the plan disagree, the plan's section 1 says which one wins and why. Some notes still carry text the plan overrides: for example 08 §6.2 step 3 still lists `upgradediscarded` and `wu.cleanmgr.update` (plan C22), 07 R2 still rates `sys.fettle.quarantine` on by default (plan C18), and 09 §4.3 still reads the user's theme from `HKU` (plan C26).
