# Themes, about box and logo: concepts from Palisade

Research note for Fettle 1.5.2. Written 2026-12-14, revised the same day after an adversarial review. Palisade and Fettle are two different tools. Palisade checks and hardens security settings. Fettle cleans. This note borrows only mechanisms from Palisade: how a table of named colours drives a WPF window, how contrast is checked, how one outline becomes a path and an icon, and what an About box shows. It does not borrow Palisade's name, colours, palette names, logo, wording or security scope. Everything done on the test PC was read-only. Experiments ran only on scratch files and on processes and windows created for this note.

## Summary

- **Fettle 1.5.2 has no theme, no About box, no logo and no window icon.** The window uses stock Windows controls and 51 literal hex colours (18 in the XAML, 33 in code), plus the named colour White and the stock hyperlink colour (`HotTrack`, `#0066CC`) on every source link. It also shows two Windows-drawn dialogs (a message box and a file dialog), which no Fettle theme can restyle. Its orange `#E87024` is Palisade's Classic brand colour, the fill of Palisade's icon, and Palisade's primary-button colour in its Light and Graphite themes. The two tools already share an identity they should not share.
- **Nine text pairs in today's window fail WCAG 2.2 AA, and the splitter is a tenth, judgement-call failure.** The worst: the "Run selected" label is white on `#E87024` (3.10:1), and white on pale blue (1.32:1) when the mouse is over it, because the stock button template replaces the background on hover. The moderate-risk badge fails on white (4.24:1) and on the selected row (3.44:1). The banner's orange rule is decorative and is no longer counted.
- **Borrow Palisade's theme mechanism, not its themes.** One table of named colours ("tokens"), one column per theme. XAML uses `{DynamicResource Fe.<token>}`. Code-built elements use `SetResourceReference`. A switch then means replacing brushes in the window's resources. This was measured on Windows PowerShell 5.1: a reference follows the swap, a direct assignment does not.
- **Give Fettle functional theme names, not a palette collection.** Recommended: Auto ("Follow Windows"), Light, Dark, plus a Contrast theme that is never picked by hand and maps every token to a Windows system colour. Palisade's nine named palettes are part of Palisade's identity, and each extra theme multiplies the test matrix.
- **Auto resolves in this order:** a Windows contrast theme, then `AppsUseLightTheme`, then `SystemUsesLightTheme`, then Light. Steps 1 to 3 match WPF's own `ThemeManager` in modern .NET. Step 4 does not: WPF falls back to Dark when both values are missing, and Fettle deliberately falls back to Light. **A Windows contrast theme also beats `-Theme` and a stored choice.** WPF's `ThemeManager` does the same. Palisade does not: there, a named theme beats a contrast theme, and its tests assert it.
- **Storing the choice is optional, and needs guardrails if done.** Only a non-elevated window may write `%LOCALAPPDATA%\Fettle\settings.json`. The file holds the theme and nothing else: never a risky opt-in, never a path. Fettle must also exclude its own data root and `-LogRoot` from its own cleaning at run time. Today the default item `sys.temp.user` can delete `%TEMP%\Fettle`, which is both the data-root fallback and the `-LogRoot` that Fettle's own fix text suggests.
- **The taskbar does not show `Window.Icon` for a window hosted in powershell.exe.** On the test PC, a WPF window with its own icon got a taskbar button with the Windows PowerShell icon. Microsoft says a hosted application should set an explicit AppUserModelID.
- **The new risky options need their own look.** Closing handles in other programs, deleting files in use and removing abandoned registry entries are the settings the user just asked for (notes 05 and 06). Give them Danger tokens, a strip that stays visible while any of them is on, and a Fettle-drawn confirmation dialog whose default button is Cancel. They are chosen per run and never stored.
- **Port Palisade's contrast check to `dev/`** with rules for table shape, system-colour names, WCAG contrast without rounding, and "every token used, every use defined". Extend `ps_static_check.py` so no literal colour can return to the XAML or to code. The measured example palette in section 4.2 passes 152 pairs, including hover, pressed, focus and danger states. It is an example, not a decision on Fettle's brand colour.
- **The About box reuses what Fettle has** (version, the SHA-256 of the running file, the corrected Windows name, the redaction used by bug reports, the catalog) **and needs several new constants:** release date, copyright year, copyright holder, licence name, repository URL and issues URL. It must show the licence and third-party notices. 89 of 447 catalog items cite BleachBit's repository (GPL-3.0) as a source of facts. winapp2.ini is CC BY-SA 4.0 and not bundled. 38 items carry MITRE ATT&CK IDs. An elevated window must not open links or `LICENSE` with `Start-Process`.
- **The copyright holder is settled: TRUValue Information Security.** The owner chose it on 2026-12-14, and `LICENSE` line 3 already names it (commit 47238b9, merged through PR #2). The header comment that says the code is "yours to use" does not match the MIT licence and should be reworded.
- **Logo: one vector outline, filled with one token, at least 3:1 against both light and dark backgrounds.** It is emitted as WPF path markup, SVG and a PNG-frame ICO by a stdlib-only `dev/logo_src.py`, then embedded with `dev/embed.py`. Palisade's orange fails 3:1 on a light grey taskbar (2.79:1). Section 6 gives three concepts in words: "Trimmed F", "Fine fettle" and "Clean sweep".

## 1. Scope, method and evidence

### 1.1 What was read

| Source | Version | What was used |
|---|---|---|
| Palisade working copy | commit 3da9b70, 2026-12-14 | `src/05_data.ps1`, `src/78_theme.ps1`, `src/80_gui.ps1`, `src/70_report.ps1`, `src/00_header.ps1`, `src/20_registry.ps1`, `src/90_main.ps1`, `tools/themecheck.py`, `tools/xamlcheck.py`, `tools/logo_src.py`, `tools/build.py`, `tools/make_package.py`, `tests/Palisade.Tests.ps1`, `README.md` (including "Look and feel", lines 513-523), screenshots `docs/screens/Palisade-10-about.png` and `Palisade-6-review-dialog.png` (section 3.4) |
| Fettle working copy | 1.5.2; `Fettle.ps1` SHA-256 `1c652ed0...5aff`, the value in `SHA256SUMS` | `Fettle.ps1`, `REFERENCE.md`, `dev/ps_static_check.py`, `dev/embed.py`, `README.md`, `LICENSE`, `CHANGELOG.md`, git history of `LICENSE`, the embedded catalog |
| Sibling research notes | this run, `docs/research/05` to `08` | Only their self-exclusion lists and the names of the new risky settings (sections 4.4 and 4.11) |
| WPF source | dotnet/wpf `main` | `ThemeManager.cs`, `UxThemeWrapper.cs`, `Themes/XAML/Button.xaml`, `Themes/XAML/FocusVisual.xaml` |

Palisade line references in this note are written as `Palisade src/<file>:<lines>`. Fettle references are written as `Fettle.ps1:<lines>`.

### 1.2 Test PC

| Property | Value |
|---|---|
| Windows | 11 Enterprise, build 26300 |
| PowerShell | Windows PowerShell 5.1.26100.10248, STA |
| .NET Framework | 4.8.1 by release key (Release 534296, which is 533320 or higher); registry `Version` and PresentationFramework file version 4.8.10008 |
| WPF theme dictionary | Aero2, NormalColor |
| App mode | `AppsUseLightTheme` = 1, `SystemUsesLightTheme` = 1 (both Light) |
| Contrast theme | off (`HighContrast\Flags` = 126, bit 0x1 clear; `SystemParameters.HighContrast` = False) |
| Accent colour | `#0078D4`; `ColorPrevalence` = 0; `EnableTransparency` = 1 |
| Taskbar | default (no `TaskbarAl` or `TaskbarGlomLevel` value: centred, buttons always combined) |
| Text size | no `TextScaleFactor` value (100 %); display at 100 % (96 DPI) |
| Session | remote desktop (`SystemParameters.IsRemoteSession` = True), render tier 0, `ClientAreaAnimation` = False |
| Icon fonts installed | Segoe Fluent Icons, Segoe MDL2 Assets, Segoe UI Symbol, Segoe UI Emoji, Segoe UI, Segoe UI Variable, Consolas |

[MEASURED: test PC, build 26300, `Get-ItemProperty` on `HKCU\Software\Microsoft\Windows\CurrentVersion\Themes\Personalize`, `HKCU\Control Panel\Accessibility\HighContrast`, `HKCU\Software\Microsoft\Windows\DWM`, `HKCU\Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced`, `HKCU\Software\Microsoft\Accessibility` and `HKCU\Control Panel\Desktop`; `[Windows.SystemParameters]`, `[Windows.Media.RenderCapability]` and reflection on `MS.Win32.UxThemeWrapper` in powershell.exe -STA; the `Fonts` key under `HKLM\SOFTWARE\Microsoft\Windows NT\CurrentVersion`] The release key is .NET Framework 4.8.1 by Microsoft's version table. [VERIFIED: https://learn.microsoft.com/en-us/dotnet/framework/install/how-to-determine-which-versions-are-installed]

### 1.3 Experiments

All experiments ran as scratch scripts. They created files only in the scratch folder. One experiment showed a small window of its own for about three seconds; the others showed no window.

| Experiment | Result |
|---|---|
| WCAG 2.2 contrast of every literal colour pair in Fettle's window (Python, the formula below, no rounding) | Section 2.3 |
| The same for the example palette in section 4.2, including hover, pressed, focus and danger states | All 152 checked pairs pass (112 text, 24 non-text, 16 focus) |
| Stock `Button` template triggers in Windows PowerShell 5.1 | Mouse-over sets the inner border to `#BEE6FD`, pressed sets it to `#C4E5F6`, disabled sets it to `#F4F4F4` and `Foreground` to `#838383` (no target name, so a local `Foreground` outranks it) |
| Which WPF theme 5.1 loads, and why (reflection on `MS.Win32.UxThemeWrapper`, IL of its static constructor) | `Aero2`. The static constructor calls `SystemParameters.HighContrast` and `IsUxThemeActive`: under a contrast theme WPF uses Classic (section 3.2). |
| Stock `Hyperlink` foreground and `SystemColors` in 5.1 | `Hyperlink.Foreground` = `HotTrackColor` = `#FF0066CC`; `ControlColor` `#FFF0F0F0`; `ControlTextColor` `#FF000000` |
| `SetResourceReference` versus direct assignment, then swap the window resource | The reference follows the swap (`#FF000000` to `#FFFFFFFF`). The direct assignment keeps the old brush. |
| An own WPF window in powershell.exe 5.1, app mode Light: set `DWMWA_USE_IMMERSIVE_DARK_MODE` (20) to TRUE, then FALSE, and sample the caption pixels | Default caption mean grey 243 (light). TRUE: 32 (dark), HRESULT 0. FALSE: 243 again. Section 4.7. |
| The same window with its own `Window.Icon` (a magenta square), then a capture of the taskbar | The new taskbar button showed the Windows PowerShell icon, not the window's icon. A baseline capture without the window had no PowerShell button. Section 4.10. |
| In-memory P/Invoke in 5.1 through `Reflection.Emit` (`DefinePInvokeMethod`), no `Add-Type` | Works: `GetSystemMetrics(0)` returned the screen width; `DwmSetWindowAttribute` on a null handle returned `0x80070006` (invalid handle) as expected. No compiler runs. |
| Decode Palisade's ICO with `IconBitmapDecoder` | All 8 PNG frames (16 to 96 px) decode |
| Parse Palisade's path with `Geometry.Parse`; render with `RenderTargetBitmap` | Bounds 17 x 21; one figure; nonzero fill. Rendering worked in this connected RDP session (133 of 256 pixels at 16 px). |
| Look for `System.Windows.ThemeMode`, `WindowChrome` and `SystemParameters.StaticPropertyChanged` in 5.1 | ThemeMode absent; the other two present |

The contrast formula is the one in WCAG 2.2: relative luminance with the sRGB threshold 0.04045, and ratio (L1 + 0.05) / (L2 + 0.05). Tints with alpha are composed over their base in sRGB before the ratio is taken. [VERIFIED: https://www.w3.org/TR/WCAG22/]

## 2. What Fettle has today

### 2.1 The window

| Aspect | Fettle 1.5.2 | Evidence |
|---|---|---|
| Windows | One main window (`$script:FettleXaml`). No About window and no dialog of its own. | `Fettle.ps1:8565-8695` |
| Windows-drawn dialogs | `Show-FettleMessage` uses `[Windows.MessageBox]::Show`; "Undo a previous run..." uses `Microsoft.Win32.OpenFileDialog`. Windows draws both, so a Fettle theme cannot restyle them (section 4.11). | `Fettle.ps1:9012`, `:9087` |
| Controls | Stock Windows controls, Segoe UI 12 | `Fettle.ps1:8568-8569` |
| Theme | None. No `-Theme` parameter. | `Fettle.ps1:299-332` |
| Logo and icon | None. The title is plain text "Fettle". The window sets no `Icon`. The taskbar button shows the Windows PowerShell icon (section 4.10). | `Fettle.ps1:8568`, `:8588` |
| Wordmark | TextBlock "Fettle", 18 px SemiBold, `#E87024` | `Fettle.ps1:8588` |
| Primary button | "Run selected": background `#E87024`, white, SemiBold | `Fettle.ps1:8625` |
| Tree selection | Overrides four `SystemColors` keys with `#FCE3CF`, `#222222`, `#EFEFEF`, `#222222` "so badges stay readable" | `Fettle.ps1:8677-8682` |
| Risk colours | `$script:RiskColors`: safe `#2E7D32`, low `#1565C0`, moderate `#B26A00`, high `#C62828` | `Fettle.ps1:8701` |
| Code-built text | `New-FettleText` (default `#222222`, 12 px) and `New-FettleBadge` (outline and text in one colour, 10 px) take colour strings. The item title in the details pane is 16 px SemiBold. | `Fettle.ps1:8709`, `:8717-8725`, `:8938` |
| Links | `Add-FettleLink` adds a stock `Hyperlink` for every source and ATT&CK id. Its colour is the stock `HotTrack` (`#0066CC`). A click runs `Start-Process` on the URL, with no scheme check at run time; only `dev/lint_catalog.py` checks for https. | `Fettle.ps1:8913-8924`, `:8972`, `:8980` |
| Icon fonts | None used | search of `Fettle.ps1` |
| Access keys and shortcuts | None in the XAML (no underscores in labels) | `Fettle.ps1:8565-8695` |
| XAML check | Only "every `x:Name` is in `$script:FettleUiNames`" | `dev/ps_static_check.py:577-597` |
| Self-test | Loads the XAML, checks names, and asserts the tree overrides the selection brush | `Fettle.ps1:9944-9948` |
| File encoding | UTF-8 with BOM, CRLF, no non-ASCII byte after the BOM | [MEASURED: test PC, build 26300, byte scan of `Fettle.ps1`] |

### 2.2 Literal colours

| Colour | Uses | What it paints |
|---|---|---|
| `#555555` | 7 | counts, relevance line, details labels |
| `#222222` | 7 | body text, selected text |
| `#333333` | 5 | details text |
| `#DDDDDD` | 4 | bar separators |
| `#C62828` | 4 | high risk, errors |
| `#8A4B00` | 4 | notes and warnings in details |
| `#E87024` | 3 | wordmark, Run button, banner rule |
| `#FAFAFA`, `#EEEEEE`, `#B26A00`, `#666666`, `#2E7D32`, `#1565C0` | 2 each | bars, splitters, risk, status |
| `#FFF4E5`, `#FCE3CF`, `#EFEFEF`, `#999999`, `#777777` | 1 each | banner, selection, inactive selection, disabled name, breadcrumb |

Total: 51 hex literals, 18 of them in the XAML (`Fettle.ps1:8565-8695`) and 33 in code (`:8696-9300`). The Run button also uses the named colour White. [MEASURED: test PC, build 26300, `grep -oE '#[0-9A-Fa-f]{6}'` over `Fettle.ps1:8565-9300`, counted per value; none after line 9300]

Not in the count, because it is not a literal: every link in the details pane uses the stock `Hyperlink` colour, `SystemColors.HotTrack` (`#0066CC`). It is 5.57:1 on white and 4.51:1 on today's selection `#FCE3CF`, but 2.93:1 on the example Dark background `#1F2023`, which fails. [MEASURED: test PC, build 26300, `Hyperlink.Foreground` in powershell.exe 5.1; scratch Python WCAG script] So the `Link` token in section 4.2 replaces an existing colour.

`#E87024` in Palisade: it is the `Brand` and `PrimaryBg` of Palisade's Classic column, the `PrimaryBg` of its Light and Graphite themes, and the fill of its ICO and SVG. In Palisade's other own-control themes `Brand` is `#F08236`. [VERIFIED: `Palisade src/05_data.ps1:82`, `:90`; `Palisade tools/logo_src.py:29`]

### 2.3 Measured contrast of today's window

Text in Fettle is 10 px (badges), 11 and 12 px (details and log), 16 px SemiBold (the item title in the details pane) and 18 px SemiBold (the wordmark). WCAG counts text as "large" only at 18 pt (24 px), or 14 pt (about 18.66 px) bold. So every text pair below needs 4.5:1. Boundaries that identify a control need 3:1 (success criterion 1.4.11). Decorative lines need nothing. [VERIFIED: https://www.w3.org/TR/WCAG22/]

| Pair | Ratio | Needs | Result |
|---|---|---|---|
| Wordmark `#E87024` on white | 3.10 | 4.5 | **fail** |
| "Run selected" white on `#E87024` | 3.10 | 4.5 | **fail** |
| "Run selected" white on stock hover `#BEE6FD` (and pressed `#C4E5F6`) | 1.32 | 4.5 | **fail** |
| Breadcrumb `#777777` on white | 4.48 | 4.5 | **fail** |
| Moderate badge `#B26A00` on white | 4.24 | 4.5 | **fail** |
| Safe badge `#2E7D32` on selection `#FCE3CF` | 4.16 | 4.5 | **fail** |
| Moderate badge on selection `#FCE3CF` | 3.44 | 4.5 | **fail** |
| Moderate badge on inactive selection `#EFEFEF` | 3.69 | 4.5 | **fail** |
| Safe badge on inactive selection `#EFEFEF` | 4.46 | 4.5 | **fail** |
| Splitter `#EEEEEE` on white | 1.16 | 3.0 | **fail** (judgement call; see note) |
| `#555555` on white / on `#FAFAFA` | 7.46 / 7.14 | 4.5 | pass |
| `#666666` on white / on selection | 5.74 / 4.66 | 4.5 | pass |
| `#8A4B00` on white | 6.80 | 4.5 | pass |
| Low `#1565C0` and high `#C62828` badges on white / on selection | 5.75, 5.62 / 4.66, 4.56 | 4.5 | pass |
| Links `#0066CC` on white / on selection | 5.57 / 4.51 | 4.5 | pass |
| Banner text (black) on `#FFF4E5` | 19.32 | 4.5 | pass |
| Disabled name `#999999` on white | 2.85 | none | exempt (inactive) |
| Banner rule `#E87024` on `#FFF4E5` | 2.85 | none | decorative |
| Separators `#DDDDDD` on white | 1.36 | none | decorative |

[MEASURED: test PC, build 26300, scratch Python script with the WCAG 2.2 formula over the pairs above]

Notes:

- **The hover failure is caused by the stock template.** The stock Button template sets the background of its inner border on mouse-over and on press. In WPF, those template triggers take precedence over the `Background` the window sets, so the white label sits on pale blue. [MEASURED: test PC, build 26300, template triggers read from a `Button` in powershell.exe 5.1] [INFERENCE: WPF value precedence puts template triggers above template property values. That is why the local `Background` stops showing on hover.] The same applies while Fettle is busy: `Fettle.ps1:8988` disables "Run selected". The disabled trigger sets `Foreground` to `#838383` without a target name, so the local `Foreground="White"` outranks it, and the white label sits on `#F4F4F4` (1.10:1). Disabled controls are exempt, but the button simply looks empty.
- **That measurement covers Windows 8 to 11 only.** WPF maps the "aero" visual style to its Aero2 theme on Windows 8 and later. [VERIFIED: https://github.com/dotnet/wpf/blob/main/src/Microsoft.DotNet.Wpf/src/PresentationFramework/MS/Win32/UxThemeWrapper.cs, the `aero` to `Aero2` mapping] On Windows 7, WPF uses its Aero theme, whose Button template is a `ButtonChrome` bound to `IsMouseOver` and `IsPressed`, so it also draws its own hover and pressed fill. [VERIFIED: https://github.com/dotnet/wpf/blob/main/src/Microsoft.DotNet.Wpf/src/Themes/XAML/Button.xaml, `[[Aero.NormalColor]]` section] Its colours were not measured. Under a contrast theme WPF uses Classic on every Windows version (section 3.2).
- **The splitter is a judgement call.** It can be dragged, so WCAG 1.4.11 asks for 3:1 for the part that identifies it, if its colour is the only cue that it is there. [INFERENCE: the cursor changes on hover, but nothing shows the splitter before that.]
- **The banner rule is decorative.** It is a 1 px line under a banner whose text and button carry the meaning, the same role as the `#DDDDDD` separators. 1.4.11 covers only graphics needed to understand content. [INFERENCE from the 1.4.11 wording] An earlier version of this note counted it as a failure.
- **The colour-only check (1.4.1) passes.** Every risk badge also shows the risk as a word. [MEASURED: test PC, build 26300, `New-FettleBadge` callers pass the risk name as text]

### 2.4 Facts the About box and the theme can reuse

| Fact | Where |
|---|---|
| Version `$script:FettleVersion = '1.5.2'`. It is printed in logs, crash logs, `-Doctor`, `-SelfTest` and bug reports, and stored with each run's journal anchor. | `Fettle.ps1:474-481` |
| SHA-256 of the running file, lower case, cached per process, empty when hashing is refused | `Fettle.ps1:6226-6237` (`Get-FettleScriptHash`) |
| `-Doctor` already shows "Fettle <version>" with the SHA-256 | `Fettle.ps1:6719` |
| Windows name corrected to "Windows 11" from build 22000; `DisplayVersion`, `BuildText` with UBR, `EditionID`, 64-bit | `Fettle.ps1:2212-2224`, `Get-FettleOsText` at `:6243` |
| `InteractiveSid` and `ElevatedOther` (elevated as an account other than the desktop user) | `Fettle.ps1:2220` |
| Data root `%LOCALAPPDATA%\Fettle`, falling back to `%TEMP%\Fettle` when the local application data folder is unknown | `Fettle.ps1:6219-6224` |
| `HKLM\SOFTWARE\Fettle\Runs` is administrators-only and holds journal anchors | `Fettle.ps1:5406-5416` |
| The elevated relaunch passes `-LogRoot`, `-CatalogPath` and `-Winapp2` only. The string is built once at startup; the "Restart as administrator" click handler appends it. | `Fettle.ps1:11494-11499`, `:9246-9251` |
| `ConvertTo-FettleArg` quotes each relaunch value the way `CommandLineToArgvW` parses it | `Fettle.ps1:602` |
| "Open run folder" hands the folder to `explorer.exe` instead of opening it in-process | `Fettle.ps1:9241-9245` |
| Bug reports redact this PC's facts before writing anything | `Fettle.ps1:7370` onward |
| Header help: "Fettle's code and catalog are yours to use", while `README.md:5`, `README.md:405` and `LICENSE` say MIT | `Fettle.ps1:293`, `README.md:5`, `:405`, `LICENSE:1-3` |
| Window images in the README are previews rendered on Linux, not captures | `README.md:389-398` |

Not present: no copyright holder, copyright year, licence-name constant, repository URL or issues URL in `Fettle.ps1`. [MEASURED: test PC, build 26300, `Select-String` on `Fettle.ps1` for `Copyright|AIP-Fettle`, 0 matches]

## 3. Palisade's mechanisms

### 3.1 Inventory

"Borrow" means the same mechanism, written fresh for Fettle with Fettle's own names. "Adapt" means the same idea with a deliberate change. "Skip" means it does not fit Fettle.

| Mechanism | Palisade | What it does | For Fettle |
|---|---|---|---|
| Theme names and kinds | `src/05_data.ps1:58-76` | 11 columns: Classic, Light, Graphite, Sand, Ocean, Midnight, Forest, Cyberpunk, Starship, Phosphor, Contrast. Each is light or dark, "Own" (custom templates) or "Stock" (Windows controls), and pickable or not. | **Adapt**: three pickable names plus Contrast (section 4.1) |
| Theme table | `src/05_data.ps1:79-116` | 38 tokens (Win through Pressed), one pipe-delimited row each: the name, one colour per theme, and a `SystemColors` name for the Contrast column. `#AARRGGBB` only for the two tints (Hover, Pressed). Palisade's own check reports "38 named colours in 10 themes". | **Borrow** |
| XAML assembly | `src/78_theme.ps1:766-784` | Inserts shared styles and the title-bar frame at three marker comments. Throws if a marker is missing. | **Borrow** if Fettle gets a second window (About, confirmation) |
| Brushes | `src/78_theme.ps1:786-814`, `:988-1004` | Converts each colour once (`BrushConverter`, `Freeze`). Contrast uses `SystemColors.<Name>Brush` through reflection, or `Brushes.Transparent` for the two tints. Puts each brush into `Window.Resources['Pl.<token>']`, so switching is live. | **Borrow** |
| Stock and own styles | `src/78_theme.ps1:21-67` (stock), `:71-589` (own) | Own templates for Button, CheckBox, ComboBox and ComboBoxItem, ContextMenu, DataGrid (cell, column header), GridSplitter, GroupBox, MenuItem, ProgressBar, RepeatButton, ScrollBar, ScrollViewer, Separator, TabControl, TabItem, TextBox, Thumb, ToggleButton and ToolTip, plus a two-ring focus visual. No TreeView. | **Adapt** in phase 2, for Dark only (section 4.6) |
| Theme resolution | `src/78_theme.ps1:636-657`, `:702-736` | A named theme is taken as asked, even under a contrast theme. Otherwise high contrast leads to Contrast, then `AppsUseLightTheme` (fallback `SystemUsesLightTheme`): 0 leads to Graphite, anything else to Light. | **Adapt**: Fettle puts the contrast theme first, before any requested theme (section 4.3) |
| User hive when elevated | `src/20_registry.ps1:1-32` | Maps HKCU to `HKU\<target SID>` when elevated as another account | **Borrow**, keyed on `Ctx.InteractiveSid` |
| `-Theme` | `src/00_header.ps1:299-300` | `ValidateSet` of fixed names, default Auto; ignored by non-window modes | **Borrow** |
| Carry across elevation | `src/78_theme.ps1:749-764`, `src/90_main.ps1:223-254` | Only a fixed name reaches the elevated command line. Nothing is passed for Auto. | **Borrow** |
| Stored preference | none; "lasts until Palisade closes" | `src/80_gui.ps1:146` tooltip | **Adapt**: store it with guardrails (section 4.4), or keep Palisade's answer |
| Own title bar | `src/78_theme.ps1:594-611`, `:816-901` | `WindowChrome` with a 32 px bar, logo, title and Segoe Fluent Icons caption glyphs, only in dark themes. On failure it keeps the Windows title bar. | **Adapt**: prefer the DWM dark title bar (section 4.7) |
| Motion | `src/78_theme.ps1:1024-1123` | Entrance and progress glide of 0.2 s or less. Off in remote sessions, with animation off, or on render tier 0. | **Skip** for now: Fettle has no motion |
| Contrast check | `tools/themecheck.py` | T1 table shape; T2 system colour names exist; T3 54 WCAG pairs, no rounding, best of the two focus rings; T4 every token used and defined. Has a self-test with 14 seeded faults. | **Borrow** (section 4.8) |
| XAML rules | `tools/xamlcheck.py` X10, X12, X14 | Colours only from the table; markers present; one look (one implicit Button style, spacing scale, one primary button per view) | **Borrow** X10 and the "one primary" rule |
| Tests | `tests/Palisade.Tests.ps1:1382-1792` | Resolution matrix, injection cases for `-Theme`, every window built in every theme, live Light to Graphite switch, logo and icon checks | **Borrow** as `-SelfTest` cases and dev checks; invert the contrast expectations (section 4.3) |
| Logo source | `tools/logo_src.py` | One outline in a 24 x 24 box. Its own stdlib rasterizer and PNG writer. ICO with one PNG frame per size (16 to 96). SVG with `role="img"`, an `aria-label` and a `<title>`. Deterministic output. | **Borrow**; add 256 px |
| Logo embedding | `src/78_theme.ps1:903-957`, `tools/build.py:77`, `:105-109` | Placeholders replaced at build time after a pattern check. `Geometry.Parse` for the path; `IconBitmapDecoder` for the window icon. | **Adapt**: Fettle has no build step; use `dev/embed.py` |
| About window | `src/80_gui.ps1:581-626`, `:2628-2673` | Logo, wordmark, version, copyright, licence, feedback line, read-only facts box, Copy and Close | **Borrow** the layout idea |
| About facts | `src/70_report.ps1:1016-1191` | Build kind, SHA-256 at start and now (with a note if the file changed), Windows, data paths, notices, command line; no computer or user names | **Borrow** |
| Icons in the window | `README.md:517` | Every tab and button carries a glyph from Segoe Fluent Icons or Segoe MDL2 Assets | **Skip**: Fettle supports Windows 7 and 8.1 (section 4.9) |

### 3.2 Things Palisade learned that Fettle should keep

- **`RenderTargetBitmap` drew nothing on a Windows 10 VM while its remote desktop session was disconnected.** So Palisade builds the window icon from the embedded ICO with `IconBitmapDecoder` instead of rendering it. [VERIFIED: `Palisade src/78_theme.ps1:915-927`, `tools/logo_src.py:8-11`] On the test PC, in a connected session, both methods worked. [MEASURED: test PC, build 26300, scratch script decoding Palisade's ICO and rendering its path at 16 and 32 px] Fettle should use the decoder too.
- **Only fixed names cross the elevation boundary.** Palisade's argument builder returns nothing for Auto or for any text that is not a choice, and its tests feed `'Light -Apply'`, `'Light;calc'` and `'Contrast'` and expect nothing to pass. [VERIFIED: `Palisade src/78_theme.ps1:749-764`, `tests/Palisade.Tests.ps1:1449-1454`] Fettle's relaunch joins arguments into one string (`Fettle.ps1:11499`). Its values are already quoted by `ConvertTo-FettleArg` (`:602`), so a fixed list is defence in depth.
- **Contrast is enforced on every build, not reviewed once.** The check fails the build when a pair drops below its target, and it checks itself against seeded faults. [VERIFIED: `Palisade tools/themecheck.py`, `tools/build.py:156`]
- **A contrast theme gets stock controls, and that works because of WPF itself.** Palisade's Contrast column is all `SystemColors`, and the Theme box is hidden, because Windows owns those colours. [VERIFIED: `Palisade src/05_data.ps1:64-76`, `src/80_gui.ps1:3453-3461`] The stock controls then look right because WPF switches to its Classic theme under high contrast: "the only WPF theme that has full fidelity support for the high contrast color scheme". [VERIFIED: https://github.com/dotnet/wpf/blob/main/src/Microsoft.DotNet.Wpf/src/PresentationFramework/MS/Win32/UxThemeWrapper.cs, static constructor comment] The .NET Framework 4.8 copy behaves the same: its static constructor calls `SystemParameters.HighContrast` and `IsUxThemeActive`. [MEASURED: test PC, build 26300, IL of `MS.Win32.UxThemeWrapper..cctor` in powershell.exe 5.1]

### 3.3 What not to borrow

| Palisade item | Why not |
|---|---|
| The name, the stake-and-rail shield logo, the orange `#E87024` and `#F08236`, the "PALISADE" wordmark | Palisade's identity. Fettle already shares the orange by accident (`Fettle.ps1:8588`, `:8625`). |
| Palette names (Graphite, Sand, Ocean, Midnight, Forest, Cyberpunk, Starship, Phosphor) and their colour values | Palisade's identity, and a large test matrix that a cleaner does not need |
| Hardening, security-settings wording and the HardeningKitty notice | Not Fettle's purpose. Note that Fettle 1.5.2 itself ships a "Security: hardening" category with 12 items (for example `sec.llmnr.off`, `sec.smbguest.off`, `sec.psscriptblocklogging.on`). [MEASURED: test PC, build 26300, extracted catalog grouped by category] The About text and notices must describe Fettle as it is. Whether those items stay in Fettle is the owner's scope decision (open question 11). |
| Segoe Fluent Icons and Segoe MDL2 Assets glyphs for buttons, tabs and caption buttons | Fettle supports Windows 7 and 8.1, which lack those fonts (section 4.9) |
| Motion | Fettle has none. Adding it is not needed for themes. |

### 3.4 What Palisade's screenshots and README show

| Observation | Source | For Fettle |
|---|---|---|
| The About window puts the logo and the wordmark top left, then version and build kind, a bold copyright line, "Released under the MIT License" and a feedback line. Below sits a selectable monospace facts box (licence, website, contact, GitHub, file, SHA-256, PowerShell, Windows, session, theme, contents, data folders, log), then a command-line section. The footer says the text can be selected and to compare the SHA-256 with the release. Copy and Close sit bottom right. | `Palisade docs/screens/Palisade-10-about.png` (viewed) | Same structure (section 5.1). Its "File" line shows the full path; Fettle should show it in environment-variable form, because a path can contain the user name. |
| A review dialog lists every proposed change with Before, After, Impact, "Needs restart" and "Can undo", a details pane for the selected row, "Create a System Restore point first", and one primary button in the brand colour. | `Palisade docs/screens/Palisade-6-review-dialog.png` (viewed) | A precedent for a Fettle-drawn confirmation dialog for the risky options (section 4.11). Only the dialog mechanism is borrowed, not its content. |
| Spacing scale: every margin and padding is 0, 2, 4, 6, 8, 12 or 16 px; every button has the same padding and minimum width; content sits 12 px in; at most one primary button per tab and dialog. `tools/xamlcheck.py` enforces it. | `Palisade README.md:520` | Borrow the rule and the check. Fettle's XAML today uses 0, 2, 3, 4, 5, 6, 8, 10, 12, 14, 16 and 18 px. [MEASURED: test PC, build 26300, every `Margin` and `Padding` component in `Fettle.ps1:8565-8695`] |
| Message boxes, file dialogs and the elevation prompt keep the Windows look, and Palisade says so. | `Palisade README.md:523` | Fettle should say the same in its README (section 4.11). |
| Under a contrast theme with no theme chosen, Palisade uses the Windows controls and hides the Theme box. | `Palisade README.md:515` | Fettle goes further: the contrast theme wins even when a theme was chosen (section 4.3). |

## 4. Themes for Fettle

### 4.1 Which themes

| Theme | Who picks it | Controls | Title bar | Notes |
|---|---|---|---|---|
| Auto ("Follow Windows") | default | per resolved theme | per resolved theme | Resolves at start (section 4.3) |
| Light | user | stock in phase 1, plus an own template for "Run selected" | Windows | Today's layout with fixed colours |
| Dark | user | own templates (phase 2) | dark (section 4.7) | Stock WPF controls on .NET Framework have no dark look, so a dark window needs own templates |
| Contrast | Windows only | stock (WPF's Classic theme) | Windows | Chosen whenever a Windows contrast theme is on. All tokens map to system colours. Not in the Theme box. |

Recommendation: **functional names only.** "Light" and "Dark" say what they do, translate easily, and match the light and dark app modes that Auto follows. Own palette names make sense for Palisade, where they are part of the product's character. For Fettle they would add a column, a contrast run and a screenshot per name, with no gain in cleaning. [INFERENCE: each theme multiplies the pairs the contrast check runs, and the windows the self-test builds]

Do not keep a "Classic" theme equal to today's colours. Today's colours fail nine text pairs (section 2.3). Palisade keeps its Classic only as a reported, not enforced, legacy. [VERIFIED: `Palisade tools/themecheck.py`, Classic is reported not enforced]

No theme reaches the Windows-drawn message box and file dialog (section 4.11).

### 4.2 Token set

Each token names a job, not a colour. The Light and Dark values below are **a measured example that passes every pair, not a decision.** The teal hue exists only to show that a non-orange brand can meet all targets. Choosing Fettle's brand colour is open question 2.

| Token | Replaces today | Light example | Dark example | Contrast theme (`SystemColors`) |
|---|---|---|---|---|
| `Win` | window background (default white) | `#FFFFFF` | `#1F2023` | `Window` |
| `Alt` | bars `#FAFAFA` | `#F6F6F6` | `#26282C` | `Window` |
| `Line` | separators `#DDDDDD` and the banner rule (decorative) | `#DDDDDD` | `#3A3D42` | `WindowText` |
| `Edge` | splitter `#EEEEEE`; other control outlines | `#7E7E7E` | `#80848B` | `WindowText` |
| `Text` | `#222222`, `#333333`, default black | `#1F1F1F` | `#E8E9EB` | `WindowText` |
| `Muted` | `#555555`, `#666666`, `#777777` | `#595959` | `#B4B8BE` | `WindowText` (not `GrayText`) |
| `Disabled` | `#999999` (item does not apply) | `#8C8C8C` | `#80848B` | `GrayText` |
| `Brand` | (new) logo fill only | owner's choice; example `#138A8F` | same | `WindowText` |
| `Mark` | wordmark `#E87024` | `#0B6E72` | `#5CC8CC` | `WindowText` |
| `PrimaryBg` / `PrimaryFg` | Run button `#E87024` / white | `#0B6E72` / `#FFFFFF` | `#5CC8CC` / `#0B1F20` | not set: the stock button's `ButtonFace` / `ButtonText` (WPF `Control` / `ControlText`) at rest; Windows draws hover and press |
| `BtnBg` / `BtnFg` / `BtnEdge` | stock button colours (own templates only) | `#F5F5F5` / `#1F1F1F` / `#7E7E7E` | `#2D2F33` / `#E8E9EB` / `#8A8E95` | `Control` / `ControlText` / `ControlText` |
| `Sel` / `SelFg` | `#FCE3CF` / `#222222` | `#E3F2F2` / `#1F1F1F` | `#173A3C` / `#E8E9EB` | not overridden: the stock `Highlight` / `HighlightText` |
| `SelInactive` | `#EFEFEF` | `#ECECEC` | `#33363B` | not overridden (stock) |
| `Banner` | `#FFF4E5` | `#EAF5F5` | `#203234` | `Window` |
| `BannerEdge` | (new) a banner outline that must be seen | `#0B6E72` | `#5CC8CC` | `WindowText` |
| `RiskSafe` | `#2E7D32` | `#276C2B` | `#6FCF73` | `WindowText` |
| `RiskLow` | `#1565C0` | `#1565C0` | `#8BBCFF` | `WindowText` |
| `RiskModerate` | `#B26A00` | `#8F5600` | `#F0B54A` | `WindowText` |
| `RiskHigh` / `Fail` | `#C62828` | `#C62828` | `#FF9C93` | `WindowText` |
| `Warn` | `#8A4B00` | `#8A4B00` | `#F0B54A` | `WindowText` |
| `Link` | stock `Hyperlink` colour `HotTrack` `#0066CC` (every source and ATT&CK link) | `#1565C0` | `#8BBCFF` | `HotTrack` |
| `DangerBg` / `DangerText` / `DangerEdge` | (new) the risky-options strip and confirmation (section 4.11) | `#FDECEC` / `#8C1D18` / `#B3261E` | `#3A1F1F` / `#FFB4AB` / `#FF8A80` | `Window` / `WindowText` / `WindowText` (2 px) |
| `Hover` / `Pressed` | stock `#BEE6FD` / `#C4E5F6` (own templates only) | `#0F000000` / `#1F000000` (6 % and 12 % black over the base) | `#1AFFFFFF` / `#2EFFFFFF` (10 % and 18 % white over the base) | not used (stock) |
| `Focus` / `FocusEdge` | stock dotted `ControlText` rectangle (own templates only) | `#1F1F1F` / `#FFFFFF` | `#FFFFFF` / `#1F2023` | not used (stock) |

Measured results for this example, 152 pairs, 0 failures [MEASURED: test PC, build 26300, scratch Python script with the WCAG 2.2 formula; tints composed over their base]:

- **Text, 4.5:1.** Every text token (`Text`, `Muted`, `Mark`, the four `Risk*`, `Warn`, `Link`) on `Win`, `Alt`, `Sel`, `SelInactive` and `Banner`; `SelFg` on both selections; `Text`, `DangerText` and `Link` on `DangerBg`. Lowest in Light: `RiskHigh` on `SelInactive` 4.76, `RiskLow` and `Link` on `SelInactive` 4.86, `RiskHigh` on `Sel` 4.89. Lowest in Dark: `RiskHigh` on `SelInactive` 6.02.
- **Buttons in every state, 4.5:1.** `PrimaryFg` on `PrimaryBg` at rest, hover and pressed: 6.02, 6.55, 7.22 (Light) and 8.60, 9.26, 9.74 (Dark). `BtnFg` on `BtnBg` at hover and pressed: 13.33, 11.45 (Light) and 8.03, 6.16 (Dark). This is the state that fails worst today (1.32:1). The tints darken in Light and lighten in Dark, so on the primary button they raise contrast.
- **Non-text, 3:1.** `Edge` on all five backgrounds: lowest 3.44 (Light, `SelInactive`) and 3.23 (Dark, `SelInactive`). `BannerEdge` on `Banner` 5.41 and 6.76. `BtnEdge` on `Win` 4.06 and 4.95. `DangerEdge` on `DangerBg` 5.72 and 6.59, on `Win` 6.54 and 7.14. `PrimaryBg` on `Win` passes in both.
- **Focus, 3:1.** The better of the two rings against `Win`, `Alt`, `Sel`, `SelInactive`, `Banner`, `BtnBg`, `PrimaryBg` and `DangerBg`: lowest 6.02 (Light) and 8.21 (Dark), both against `PrimaryBg`.
- **Brand.** The example `#138A8F` is 4.15:1 on white and 3.92:1 on `#1F2023`.

An earlier version of this note reported 82 pairs and gave `Edge` a lowest value of 3.28 (Dark, `Sel`). That was right for the four backgrounds it named; `SelInactive` (3.23) is now included, as are the hover, pressed, focus and danger states that the earlier check left out.

Rules for the Contrast column. Microsoft's contrast-theme page is written for WinUI and the Windows App SDK (`ListView`, `ThemeDictionaries`, `HighContrastAdjustment`), not WPF; applying it to Fettle is an inference, but the system colours and pairs are the same Windows colours. The page says: do not hard-code colours in a contrast theme; do not use `GrayText` for secondary text, which is reserved for disabled content; use `Hotlight` (WPF `HotTrack`) only for hyperlinks; pair `ButtonText` with `ButtonFace` for "buttons and any UI that can be interacted with"; and keep `Highlight` with `HighlightText` for UI that is "selected, interacted with (hover, pressed), or in progress". It recommends 2 px borders for transitory surfaces such as flyouts and dialogs, and testing all four built-in contrast themes: Aquatic, Desert, Dusk and Night sky. [VERIFIED: https://learn.microsoft.com/en-us/windows/apps/design/accessibility/high-contrast-themes] So "Run selected" must not look selected at rest: in Contrast, Fettle sets neither its `Background` nor its `Foreground`, and the Classic stock button shows `ButtonFace` and `ButtonText`. SemiBold text keeps it recognisable as the main action. An earlier version of this note mapped it to `Highlight` and `HighlightText`, which is against that pairing.

One trap from the same page applies to Fettle's tree. When a list sets an explicit foreground on text inside a selected row, the text does not invert in a contrast theme, because the item sets `Foreground` for its states and an explicit child `Foreground` breaks inheritance. [VERIFIED: https://learn.microsoft.com/en-us/windows/apps/design/accessibility/high-contrast-themes, "List items with colored text", about `ListView`] A WPF `TreeViewItem` also sets `Foreground` when selected, so the same applies. [INFERENCE: the same inheritance rule; not tested in a contrast theme] Fettle's badges set their own foreground. So in the Contrast theme, badges and `New-FettleText` must not set `Foreground` at all, and should inherit `HighlightText` in a selected row. Fettle also removes its four `TreeView.Resources` selection overrides in Contrast. [INFERENCE: mapping `Risk*` to `WindowText` would put WindowText on Highlight in a selected row, which is not one of Microsoft's pairs]

### 4.3 Auto and high contrast

Resolution order:

1. **A Windows contrast theme is on** (`SystemParameters.HighContrast`, which maps to `SPI_GETHIGHCONTRAST` and `HCF_HIGHCONTRASTON`): use Contrast. This beats `-Theme` and the stored choice. [VERIFIED: https://learn.microsoft.com/en-us/dotnet/api/system.windows.systemparameters.highcontrast?view=netframework-4.8] [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/api/winuser/ns-winuser-highcontrastw]
2. **Otherwise a requested theme** (`-Theme`, then the stored choice) is taken as asked.
3. **For Auto, `AppsUseLightTheme`** under `Software\Microsoft\Windows\CurrentVersion\Themes\Personalize`: 0 means Dark, any other value means Light.
4. **If that value is absent, `SystemUsesLightTheme`**, read the same way.
5. **Otherwise Light.**

**Step 1 is a deliberate departure from Palisade.** In Palisade, `Resolve-PlTheme` returns any named choice before it checks the contrast flag, and its test asserts that a named theme wins under a contrast theme. [VERIFIED: `Palisade src/78_theme.ps1:651-656`, `tests/Palisade.Tests.ps1:1382-1396`] A port of Palisade's resolution matrix must invert those expectations, or it will assert the opposite behaviour. Fettle's rule follows WPF's own `ThemeManager`, whose `GetThemeDictionary` returns the high-contrast dictionary whenever `SystemParameters.HighContrast` is true, even for an explicit Light or Dark `ThemeMode`. [VERIFIED: https://github.com/dotnet/wpf/blob/main/src/Microsoft.DotNet.Wpf/src/PresentationFramework/System/Windows/ThemeManager.cs, lines 171-179] [INFERENCE: a contrast theme is an accessibility need, a Fettle theme is cosmetic, and Fettle's Light and Dark colours would override the user's contrast colours, which Microsoft's page says not to do.]

**Steps 3 and 4 match WPF's `ThemeManager.IsSystemThemeLight`. Step 5 does not.** When both values are missing, WPF returns `useLightTheme != null && useLightTheme != 0`, which is false, so WPF picks Dark. [VERIFIED: https://github.com/dotnet/wpf/blob/main/src/Microsoft.DotNet.Wpf/src/PresentationFramework/System/Windows/ThemeManager.cs, lines 454-466; last commit 2025-03-31] Fettle picks Light, because Windows 7, 8.1 and early Windows 10 have neither value and look light, and Microsoft's setup documentation says light is the default: true is the light mode (the default) and false is dark. [VERIFIED: https://learn.microsoft.com/en-us/windows-hardware/customize/desktop/unattend/microsoft-windows-shell-setup-themes-uwpappsuselighttheme] `ThemeManager` does not exist in .NET Framework 4.8, which Windows PowerShell 5.1 uses, so Fettle must do this itself. [MEASURED: test PC, build 26300, `'System.Windows.ThemeMode' -as [type]` is null in powershell.exe 5.1]

Details for Fettle:

- **Which hive.** When `Ctx.ElevatedOther` is true, HKCU is the administrator's hive, not the desktop user's. Read `HKU\<Ctx.InteractiveSid>\Software\Microsoft\Windows\CurrentVersion\Themes\Personalize` instead, as Palisade does with its target SID (`Palisade src/20_registry.ps1:27-30`, `src/78_theme.ps1:710-716`). If the hive is not loaded, use Light. `SystemParameters.HighContrast` needs no such care. [INFERENCE: the contrast flag comes from `SystemParametersInfo` in the window's own session, and the elevated window runs on the same desktop.]
- **Windows 7 and 8.1.** The app-mode values do not exist, so Auto means Light. [ASSUMPTION: the values appeared with the Windows 10 dark app mode. Not tested on Windows 7 or 8.1.] Contrast still works there, because `SystemParameters.HighContrast` exists since .NET Framework 3.0.
- **Following changes while open.** Palisade resolves once, at start, and does not follow later changes. [VERIFIED: no `StaticPropertyChanged`, `UserPreferenceChanged`, `WM_SETTINGCHANGE` or `ColorValuesChanged` handler in `Palisade src/`] Three signals exist:
  - `SystemParameters.StaticPropertyChanged` (from .NET Framework 4.5) reports `HighContrast`. [VERIFIED: https://learn.microsoft.com/en-us/dotnet/api/system.windows.systemparameters.staticpropertychanged?view=netframework-4.8] It says nothing about app mode.
  - `WM_SETTINGCHANGE` with `lParam` "ImmersiveColorSet", read through `HwndSource.AddHook`, is the usual signal for a light or dark switch. It is not documented by Microsoft. Windows Terminal's own source uses it, calls it the notification that "seems to be" the theme change, and notes that it is also sent when the PC is locked or the UAC prompt opens. So on that message Fettle must re-read the values and act only if the result changed. [VERIFIED (Microsoft source code, not documentation): https://github.com/microsoft/terminal/blob/main/src/cascadia/WindowsTerminal/WindowEmperor.cpp, `WM_SETTINGCHANGE` handler] [INFERENCE: a PowerShell script block cast to `HwndSourceHook` runs on the window's thread; not tested.]
  - Microsoft's Win32 guidance uses `UISettings.ColorValuesChanged`, a WinRT event. [VERIFIED: https://learn.microsoft.com/en-us/windows/apps/desktop/modernize/ui/apply-windows-themes] Windows 7 and 8.1 lack it.

  The cheapest safe option is to re-resolve Auto when the window is activated, plus `StaticPropertyChanged` for `HighContrast`, plus the `ImmersiveColorSet` hook if live app-mode changes matter. Detach handlers when the window closes: `StaticPropertyChanged` is a static event, and Microsoft's page for the static `SystemEvents.UserPreferenceChanged` event says such handlers must be detached or they leak memory. [VERIFIED: https://learn.microsoft.com/en-us/dotnet/api/microsoft.win32.systemevents.userpreferencechanged?view=netframework-4.8] [INFERENCE: the same holds for `StaticPropertyChanged`, whose page has no such remark.] This is optional: do it after the basics.

### 4.4 Where the choice is stored

| Option | Effect | Assessment |
|---|---|---|
| Not stored (Palisade) | The choice lasts until the window closes. `-Theme` sets it per launch. | Simplest. Nothing is written, so nothing can be planted. |
| `%LOCALAPPDATA%\Fettle\settings.json` | Per user, in Fettle's existing data root (`Fettle.ps1:6219-6224`) | **Recommended** if stored, with the guardrails below. Deleting the data folder removes it. |
| `HKCU\Software\Fettle` | Per user, in the registry | Works. Note 06 already plans `HKCU\Software\Fettle\SelfTest` for self-test keys, so Fettle's own key will exist and must be excluded from orphan scans either way. |
| `HKLM\SOFTWARE\Fettle` | Per machine, administrators only (`Fettle.ps1:5406-5416`) | No: a look is per user, and this key holds journal anchors |

Guardrails if the choice is stored:

- **Precedence:** a Windows contrast theme, then `-Theme`, then the stored choice, then Auto.
- **Only a non-elevated window writes it**, and only when the user changes the Theme box. Never from a non-window mode. An elevated window, same user or another account, does not write it, and its Theme box says the choice lasts until the window closes. The reason: `%LOCALAPPDATA%\Fettle` is a folder that medium-integrity code of the same user controls. A junction or object-manager link planted there can redirect an elevated create or overwrite. Fettle already refuses to write its run folder through links (`REFERENCE.md:871`). [INFERENCE: the same redirection risk REFERENCE.md describes for run folders] If the owner wants elevated writes, they must go through SafeFs with the final-path and owner checks used for run folders.
- **Read strictly.** Cap the size (4 KB). Parse it as JSON. Accept exactly one key, `theme`, whose value is an exact member of the `ValidateSet` list (case-insensitive). Ignore everything else. A missing, locked, oversized or malformed file means Auto, with one line in the log. It never stops Fettle.
- **The file holds the theme and nothing else.** Never the risky opt-ins the user has now asked for: note 05's "Files in use" levels 3 to 6 (move aside, stop services, end programs, close handles), note 06's abandoned-registry tiers, or any future "force" option. Never paths (`-LogRoot`, `-CatalogPath`, `-Winapp2`), presets or item selections. Otherwise a user-writable file could silently arm an elevated destructive run. Risky opt-ins are chosen per run in the window, shown while on (section 4.11), and journaled. A dev check asserts that the writer writes only `theme`.
- **Fettle must never clean its own data.** Today no catalog action mentions Fettle's folder [MEASURED: test PC, build 26300, extracted catalog, actions searched for "fettle"], but that is not enough:
  - `Get-FettleDataRoot` falls back to `%TEMP%\Fettle` (`Fettle.ps1:6219-6224`), and the `log-folder` fix tells users to pass `-LogRoot "$env:TEMP\Fettle"` (`REFERENCE.md:830`, `Fettle.ps1:11418`).
  - `sys.temp.user` (safe, **on by default**) cleans `%TEMP%` recursively with `removeDirs`, filtered by the age option (24 hours by default). `sys.temp.allusers` does the same for `%LOCALAPPDATA%\Temp` of every profile. [MEASURED: test PC, build 26300, extracted catalog fields of both items]
  - So a later run can delete older run folders and undo journals, and the theme file, when the data root or `-LogRoot` sits in a temp folder. Losing a journal breaks `-Restore`. [INFERENCE from the item fields; not run]
  - A catalog string lint cannot catch an ancestor or wildcard rule, from the catalog or from a winapp2 file. Fettle needs a **runtime** exclusion: before any files, winapp2, orphan or leftover action, compute the data root, `-LogRoot` and the current run folder, and skip any target equal to or inside them, including when an action's root is an ancestor of them. Keep the catalog lint as a second line.
- **Coordinate with the sibling notes.** Note 05 lists "Fettle's own folder, log, journal and pending folder" as never touched (`05-files-in-use.md:482`), and note 07 lists "Fettle's own folders, the run folder, the quarantine" (`07-uninstall-leftovers.md:592`). Neither names `settings.json`, the `%TEMP%\Fettle` fallback, a `-LogRoot`, `HKLM\SOFTWARE\Fettle` or `HKCU\Software\Fettle`. Note 06 has no self-exclusion row. Fettle has no uninstall entry, so the planned leftover and orphan scanners would otherwise flag `%LOCALAPPDATA%\Fettle` and `HKLM\SOFTWARE\Fettle` as leftovers of an unknown program. One shared exclusion list should cover all of them.

### 4.5 The `-Theme` switch

- `[ValidateSet('Auto', 'Light', 'Dark')][string]$Theme`, with no default. Absent means "the stored choice, else Auto".
- Only the window uses it. `-List`, `-Analyze`, `-Run`, `-Restore`, `-SelfTest`, `-Doctor` and `-BugReport` ignore it, as Palisade's tests require of its own modes.
- **Elevation.** `$script:FettleGuiRelaunchArgs` is built once at startup (`Fettle.ps1:11494-11499`), before the window exists. The relaunch itself happens in the "Restart as administrator" click handler (`:9246-9251`). A theme chosen in the Theme box would be lost if it were added at startup. So append `-Theme <name>` in the click handler, from the validated current choice, only when it is a fixed name, never for Auto. Build it from the `ValidateSet` list, not from user text. It also goes through `ConvertTo-FettleArg` (`:602`) like the other values. Port Palisade's injection cases to `-SelfTest`.
- **Risky options do not cross the relaunch.** The elevated window starts with every risky option off. [INFERENCE: carrying them across would arm an elevated run with a choice made at medium integrity; the user should make it where it takes effect.]
- **Help and docs:** one line in the header help and a row in `REFERENCE.md`.

### 4.6 Light first, Dark second

**Phase 1 (Light and Contrast):** keep stock controls. Replace every literal colour with a token, and fix the nine failing text pairs and the splitter. Give "Run selected" an own minimal button template whose hover and pressed states use `Hover` and `Pressed` over `PrimaryBg`. Without that, the hover failure in section 2.3 stays on Windows 8 to 11, and Windows 7's `ButtonChrome` draws its own hover fill too. [INFERENCE: setting `Background` cannot beat a template's hover trigger or `ButtonChrome`'s own drawing. Only a template change can.] In Contrast the button uses no own template (section 4.2).

**Phase 2 (Dark):** stock WPF controls on .NET Framework take `Background` and `Foreground` at rest, but their hover and pressed states, glyphs (check marks, combo arrows, tree expanders), pop-ups (combo drop-downs, context menus, tooltips), scroll bars and focus rectangle stay light or invisible. [INFERENCE from the stock templates; the stock focus visual is a 1 px dotted rectangle in `ControlText`, black on a dark window: https://github.com/dotnet/wpf/blob/main/src/Microsoft.DotNet.Wpf/src/Themes/XAML/FocusVisual.xaml] A dark window therefore needs own templates for: Button (with the primary), CheckBox, ComboBox and ComboBoxItem, TextBox and its ContextMenu and MenuItem (the read-only log shows the stock Copy and Select All menu), TreeView, TreeViewItem and its expander ToggleButton, ScrollBar with RepeatButton and Thumb, ScrollViewer, ProgressBar, GridSplitter, ToolTip, and a `FocusVisualStyle`. Palisade's own-style block is 519 lines (`Palisade src/78_theme.ps1:71-589`) and covers most of these, but has no TreeView anywhere in `src/`. [MEASURED: test PC, build 26300, TargetType list of that block; `Select-String 'TreeView'` over Palisade `src/*.ps1`, 0 matches] With TreeView and its expander added, expect more than 500 lines, perhaps 600 to 700. [ASSUMPTION: an estimate, not counted] Both projects are MIT. Reusing the template structure is a licensing non-issue, but rename every key to `Fe.` and do not carry Palisade's colours over. Once Dark has own templates, consider moving Light to the same templates, so both themes have one look (Palisade's X14 rule).

### 4.7 Title bar in Dark

| Option | Windows | Cost | Effect |
|---|---|---|---|
| A. Windows title bar always | all | none | In Dark, a light title bar over a dark window. Windows gives Win32 apps a light title bar by default. [VERIFIED: https://learn.microsoft.com/en-us/windows/apps/desktop/modernize/ui/apply-windows-themes] |
| B. `DWMWA_USE_IMMERSIVE_DARK_MODE` (20) | documented from Windows 11 build 22000; Windows 10 only by undocumented values (below) | two P/Invoke declarations, called after the window has a handle | Native dark caption, native buttons and native snap behaviour. Caption, text and border colours (`DWMWA_CAPTION_COLOR` and its siblings) are also documented from 22000. [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/api/dwmapi/ne-dwmapi-dwmwindowattribute] |
| C. `WindowChrome` own bar (Palisade) | Windows 7 to 11 (.NET Framework 4.5 or later) | about 130 lines in Palisade: bar, caption buttons, maximized inset, resize border; icon glyphs need a font fallback | Full control. You rebuild what Windows provides. [VERIFIED: https://learn.microsoft.com/en-us/dotnet/api/system.windows.shell.windowchrome?view=netframework-4.8] [VERIFIED: `Palisade src/78_theme.ps1:816-901`] |

**Does option B work when Windows itself is Light?** Microsoft words the attribute as letting the frame be drawn dark "when the Dark mode system setting is enabled". [VERIFIED: https://learn.microsoft.com/en-us/windows/apps/desktop/modernize/ui/apply-windows-themes] Fettle's Dark is a user choice that can differ from Windows. On the test PC, with the app mode Light, setting attribute 20 to TRUE on an own window gave a dark caption (mean grey 32), and FALSE gave the light one back (243). [MEASURED: test PC, build 26300, own WPF window in powershell.exe 5.1, `DwmSetWindowAttribute` HRESULT 0, caption pixels sampled with `CopyFromScreen`] WPF's own `ThemeManager` relies on the same behaviour: it calls `SetImmersiveDarkMode(!useLightColors)` for an explicit Dark. [VERIFIED: https://github.com/dotnet/wpf/blob/main/src/Microsoft.DotNet.Wpf/src/PresentationFramework/System/Windows/ThemeManager.cs, line 301] Builds 22000 to 26200 were not tested.

**Windows 10.** Community sources report that value 20 works from Windows 10 version 2004 and that builds up to 18985 (1809 to 1909) used an undocumented value 19. AutoIt picks `19` when the build is 18985 or lower and `20` otherwise. [community: https://autoitscript.com/trac/autoit/ticket/3992] A WinSCP forum post calls 19 the value "for Windows 10 versions before 2004" and 20 the value for 2004 and later, both "undocumented, but still commonly used". [community: https://www.winscp.net/forum/viewtopic.php?p=102682] Neither value is documented for Windows 10. Treat it as best effort: try it, check the HRESULT, and keep the light bar on failure. Not tested here.

**How to call it.** Fettle already compiles C# at run time with `Add-Type`, for SafeFs (`Fettle.ps1:1701`) and for its credential helper (`:7798`). In Windows PowerShell 5.1 each `Add-Type` starts `csc.exe` with files in `%TEMP%`, which EDR rules match as T1027.004 (`REFERENCE.md:322`). For an elevated process that temp folder is writable at medium integrity. A third compile just for the window would add that telemetry every time the window opens. Use an in-memory P/Invoke instead: `Reflection.Emit` `DefinePInvokeMethod` on a dynamic assembly needs no compiler and no temp file, and works in 5.1. [MEASURED: test PC, build 26300, powershell.exe 5.1, `DwmSetWindowAttribute` and `GetSystemMetrics` bound and called this way] The same dynamic type can hold the AppUserModelID call (section 4.10). Under Constrained Language Mode both `Add-Type` and `Reflection.Emit` fail; then the window keeps the light title bar and logs one line.

Recommendation: **B on build 22000 and later, B as best effort on Windows 10, A elsewhere and on any failure.** Option C is the fallback if the owner wants a guaranteed dark bar on Windows 10. [INFERENCE: a custom caption bar loses the Windows 11 snap-layout flyout on the maximize button unless it re-implements it. Not tested.]

### 4.8 Checks to add

| Check | Where | Rule |
|---|---|---|
| Theme table shape | `dev/themecheck.py` (new, stdlib only) | Every row has a name, one colour per theme and one system-colour name (or "stock"). `#RRGGBB`, or `#AARRGGBB` for tints only. Contrast is last. |
| System colour names | same | Each Contrast value is a real `SystemColors.<Name>Brush`, `Transparent` or "stock". Keep a short list in the check, or read it once from .NET on a Windows dev box. |
| WCAG pairs | same | The 152 pairs of section 4.2: text 4.5, non-text 3.0, the better focus ring 3.0, every button state (rest, `Hover`, `Pressed`) with tints composed over the base, the danger surface. Threshold 0.04045, no rounding. Self-test with seeded faults, as Palisade does, including the known values `#767676` (passes 4.5 on white) and `#777777` (fails). |
| Tokens used and defined | same | Every `Fe.<token>` in `Fettle.ps1` exists in the table. Every table token is used. |
| No literal colours | `dev/ps_static_check.py` | No `#RGB`, `#RRGGBB`, named colours or `Brushes.<Name>` in `$script:FettleXaml`, in other window XAML, or in GUI code. No stock `Hyperlink` without `SetResourceReference` on `Fe.Link`. Allow-list only the theme table. |
| One primary button per view | `dev/ps_static_check.py` | Exactly one element uses `PrimaryBg` per window; the risky-options confirmation has none (section 4.11) |
| Spacing scale | `dev/ps_static_check.py` | Margins and paddings from one fixed list (Palisade's X14 idea) |
| No launching from the window | `dev/ps_static_check.py` | No `Start-Process` with a URL or document outside the link helper of section 5.1 |
| Settings file content | `dev/ps_static_check.py` or `-SelfTest` | The settings writer writes only `theme`; the reader rejects other keys, other values and oversized files |
| Self-exclusion | `-SelfTest` | A files action whose root is an ancestor of the data root and of a `-LogRoot` under `%TEMP%` skips both (section 4.4) |
| Self-test | `Fettle.ps1 -SelfTest` | Resolution matrix (contrast flag x app mode x requested; contrast wins), the injection cases for the relaunch, every window built in every theme, a live Light to Dark switch, and "every brush key exists after a switch" |
| Screenshots | `docs/images` | Real captures per theme from a Windows machine. The README already says today's images are Linux previews. |

### 4.9 Icon fonts and Windows 7 to 11

Fettle uses no icon font today. Keep it that way unless a fallback is built in. Palisade does use one for every tab and button (`Palisade README.md:517`); it supports only Windows 10 and 11.

- Segoe Fluent Icons is not included by default on Windows 10. [VERIFIED: https://learn.microsoft.com/en-us/windows/apps/design/style/segoe-fluent-icons-font]
- Segoe MDL2 Assets replaced the Windows 8 and 8.1 icon font, Segoe UI Symbol, with Windows 10. Most Segoe MDL2 Assets glyphs are mapped to the Unicode Private Use Area, so they show nothing useful when that font is missing. [VERIFIED: https://learn.microsoft.com/en-us/windows/apps/design/iconography/segoe-ui-symbol-font] Segoe UI Symbol was designed for in-line use and maps much of its set to standard Unicode symbol blocks. [ASSUMPTION: from the font's design purpose; the page does not state this.] An earlier version of this note said "both fonts" used the Private Use Area; the page says it only of MDL2.
- Segoe UI Symbol was added in Windows 7. [INFERENCE: from Microsoft's script and font support page as summarised by a search result; the page itself was not opened: https://learn.microsoft.com/en-us/globalization/fonts-layout/font-support]

Recommendation: draw the few icons Fettle needs (logo, the warning mark of section 4.11, and caption buttons if option C is chosen) as `Path` geometry. Geometry renders the same on Windows 7 to 11 and takes its colour from a token.

### 4.10 Taskbar and console identity

Fettle runs inside powershell.exe, a host process. Microsoft says AppUserModelIDs are what the taskbar uses "to associate processes, files, and windows with a particular application", and that an application "running in a host process might need to explicitly identify itself". [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/shell/appids]

What happens today, measured: an own WPF window in powershell.exe 5.1, with `Window.Icon` set to a distinctive image, got a taskbar button with the Windows PowerShell icon. A capture without the window showed no PowerShell button. [MEASURED: test PC, build 26300, default taskbar (buttons always combined), own window, taskbar strip captured with `CopyFromScreen`] So `Window.Icon` alone will draw Fettle's logo in the title bar but not on the taskbar, and pinning the button pins PowerShell. [INFERENCE: the pin follows the button's application identity, which is PowerShell's.]

What Microsoft documents:

| Way | How | Conditions |
|---|---|---|
| Per process | `SetCurrentProcessExplicitAppUserModelID` | Must be called "before the application presents any UI". Applies to every window the process creates. |
| Per window | `SHGetPropertyStoreForWindow`, then `PKEY_AppUserModel_ID` on the window | Overrides the process value. Can carry relaunch properties (`RelaunchCommand`, `RelaunchDisplayNameResource`, `RelaunchIconResource`) or `PreventPinning`, which must be set before the ID. |
| ID format | `CompanyName.ProductName[.SubProduct][.VersionInformation]` | At most 128 characters, no spaces. Omit the version so an upgrade keeps the same ID. |
| Consequences | "any use of an explicit AppUserModelID" makes the window pinnable and eligible for the Start menu's frequent list | The same ID must also go on any shortcut that starts the application. |

[VERIFIED: https://learn.microsoft.com/en-us/windows/win32/shell/appids]

For Fettle:

- **Recommended:** a per-process ID set just before the window is created. Fettle builds the window only after it has read the PC, and shows no other window of its own before it, so "before any UI" should hold when Fettle was started with `-File`. [INFERENCE: the console window belongs to the console host, not to powershell.exe; not tested.] Use the in-memory P/Invoke of section 4.7, no `Add-Type`. A per-window `PreventPinning` needs COM property-store code; the simpler first step is the process ID plus a documented limitation that a pinned Fettle button cannot relaunch Fettle.
- **When Fettle runs from an interactive PowerShell console**, the process ID would also apply to any later window in that console session. [INFERENCE] Set it only in the window mode, and only when Fettle was started with `-File`.
- **Not tested here:** whether the taskbar then shows `Window.Icon` for a window with an explicit ID and no shortcut. Testing it was avoided on the test PC because the shell may record a new application identity in the user's profile. [ASSUMPTION: Explorer keeps per-AppUserModelID usage records.] Test it on a VM (open question 12).
- **Base the ID on the copyright holder** (settled, section 5.3), for example `TRUValue.Fettle`, without a version.
- **The console window stays.** When Fettle is started from a shortcut or Explorer, a console window opens first, hosted by the console host or Windows Terminal according to the default-terminal setting, and keeps that host's icon. Fettle cannot brand it. [INFERENCE: the console window belongs to the console host, not to powershell.exe.]

### 4.11 Dialogs, and the look of risky options

**Windows-drawn dialogs keep the Windows look.** `[Windows.MessageBox]` (`Fettle.ps1:9012`) and `Microsoft.Win32.OpenFileDialog` (`:9087`) are drawn by Windows, so in Dark they stay light. Palisade accepts the same for message boxes, file dialogs and the elevation prompt, and says so in its README (`Palisade README.md:523`). Fettle's README should say it too. Keep them for simple information, errors and choosing a journal file.

**The new risky options are different, and need a Fettle-drawn dialog.** The user has asked for opt-in settings to delete files held by other programs and to remove abandoned registry entries. The sibling notes design them: note 05's "Files in use" levels 0 to 6, where levels 3 to 6 are off by default and outside every preset, and levels 5 (end programs) and 6 (close handles inside other programs) need a fresh interactive confirmation every run, level 6 a typed one (`05-files-in-use.md:24-33`, `:371`); and note 06's opt-in "Abandoned registry entries" category in tiers, with a restore point required for Tier 3 (`06-registry-orphans.md:9`, `:600-623`). A stock message box cannot show a list of programs and files, a typed confirmation, or Danger colours. Palisade's review dialog (section 3.4) shows the mechanism: an own window that lists every change before anything happens.

Design for those options:

| Element | Rule | Evidence |
|---|---|---|
| Tokens | `DangerBg`, `DangerText`, `DangerEdge` (section 4.2); measured 4.5:1 for text and 3:1 for the edge in Light and Dark | [MEASURED: section 4.2 script] |
| Never colour alone | A warning mark drawn as geometry, plus words ("Risky options are on for this run: ..."). In Contrast: `Window`, `WindowText` and a 2 px `WindowText` border. | WCAG 1.4.1 [VERIFIED: https://www.w3.org/TR/WCAG22/]; 2 px borders for transitory surfaces [VERIFIED: https://learn.microsoft.com/en-us/windows/apps/design/accessibility/high-contrast-themes] |
| Persistent strip | While any risky option is on, a strip sits directly above the Analyze and Run bar, names each option in words, and offers "Turn off" for each. It cannot be dismissed while the option is on. | [INFERENCE: the user must see an armed option at the moment of running, not only where it was set] |
| Per run | Risky options start off in every window, are never stored (section 4.4), never set by a preset, and do not cross the elevated relaunch (section 4.5) | |
| Confirmation | A Fettle window, themed, owned by the main window. It lists exactly what will be forced (programs, files, keys), what can and cannot be undone, and the restore-point state. Default and initial focus on Cancel; the destructive button names the action ("End 3 programs and delete") and is not the default. No primary colour in this dialog. A typed confirmation where note 05 requires it. | Microsoft: "Select the safest (to prevent loss of data or system access) and most secure command button ... to be the default." [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/uxguide/inter-keyboard] |
| Record | The confirmation text and the answer go into the run journal, as notes 05 and 06 require for each action | `05-files-in-use.md:580`; note 06 R2 |
| Analyze | `-Analyze` and the window's dry run show the same strip and list, without the confirmation | [INFERENCE: a dry run changes nothing] |

### 4.12 Keyboard, focus, text size and where the controls go

- **Focus ring.** Own templates draw a two-ring focus visual: outer 2 px in `Focus`, inner 1 px in `FocusEdge`. These are the default thicknesses of Microsoft's high-visibility focus visual. [VERIFIED: https://learn.microsoft.com/en-us/uwp/api/windows.ui.xaml.frameworkelement.FocusVisualSecondaryThickness ("The default value is 1"; the page names the outer (primary) and inner (secondary) borders)] [ASSUMPTION: outer default 2 px, from the `FocusVisualPrimaryThickness` page as quoted by a search result; not opened.] The example passes 3:1 against every surface (section 4.2). WCAG 2.2 asks for a visible focus indicator (2.4.7, AA) that is not hidden by other content (2.4.11, AA); 2.4.13 (AAA) sets size and contrast targets. [VERIFIED: https://www.w3.org/TR/WCAG22/] The tree needs its own `FocusVisualStyle` in Dark, because the stock one is a 1 px dotted `ControlText` rectangle (section 4.6).
- **Theme box and About button.** Put both at the right end of the top bar, apart from the options bar. The options bar holds only choices for the next run (`Fettle.ps1:8634-8660`); a cosmetic choice there would blur that. [INFERENCE] Palisade puts its Theme box at the right end of its status bar (`Palisade README.md:515`). Hide the Theme box in Contrast, as Palisade does.
- **No F1 for About.** In Windows, "F1 displays Help". [VERIFIED: https://learn.microsoft.com/en-us/windows/win32/uxguide/inter-keyboard] Fettle has no help window. Leave F1 unbound until there is one (open question 13). Microsoft's standard access key for About is A. [VERIFIED: same page, standard access key table] Fettle assigns no access keys today, so add About's as part of a keyboard pass over the whole window, not alone.
- **Text size.** Windows' "Text size" setting scales text from 100 % to 225 %. WinUI apps support it by default; "Win32 support is limited to menus, icons, and toolbars". [VERIFIED: https://learn.microsoft.com/en-us/windows/apps/design/input/text-scaling] WPF on .NET Framework is not listed as supporting it. [INFERENCE: not tested.] Display scaling (DPI) works, because WPF is DPI-aware. Record this limitation next to the WCAG targets. A later option could read the factor (`UISettings.TextScaleFactor` on Windows 10 and later) and scale Fettle's font sizes (open question 14).

## 5. About box

### 5.1 Content

| Line | Source | Note |
|---|---|---|
| Logo | the embedded path, filled with `Brand` | section 6 |
| Name | "Fettle" in `Mark` | |
| Version | `$script:FettleVersion` | |
| Release date | **new** `$script:FettleReleased = 'YYYY-MM-DD'`, set in the same commit as the version | Fettle has no build step, so there is no build date to stamp. Do not use the file's modified time: copying or downloading changes it. Add a dev check that the date is a valid ISO date and matches the `CHANGELOG.md` heading, once the changelog has dates. The reproducible-builds convention `SOURCE_DATE_EPOCH` (the last commit time) is the same idea for projects with a build. [INFERENCE: the convention as summarised by a search result; the page could not be opened: https://reproducible-builds.org/docs/source-date-epoch/] |
| SHA-256 | `Get-FettleScriptHash` at start; hash again when About opens | If they differ, say "the file changed on disk after Fettle started", as Palisade does (`Palisade src/70_report.ps1:1036-1128`). Add "compare with SHA256SUMS of the release". |
| File | `$script:FettleScriptPath` in environment-variable form (`%USERPROFILE%\...`) | Palisade shows the full path; a path can contain the user name |
| Windows | `Ctx.ProductName`, `DisplayVersion`, `BuildText` (build.UBR), `EditionID`, 64-bit | Already corrected to "Windows 11" from build 22000 (`Fettle.ps1:2216-2217`) |
| PowerShell | `$PSVersionTable.PSVersion` and edition; .NET Framework release | |
| Session | administrator or not; "elevated as another account" when `ElevatedOther` | |
| Theme | requested and resolved, for example "Auto (Dark)" or "Dark (a Windows contrast theme is on, so Contrast)" | Palisade's `Get-PlThemeLabel` idea |
| Catalog | item count; embedded or `-CatalogPath`; winapp2 rules loaded, if any | |
| Risky options | which are on for this session, or "none" | section 4.11 |
| Data folders | `%LOCALAPPDATA%\Fettle` and the runs folder, in environment-variable form | |
| Copyright | `'Copyright {0} {1} {2}' -f [char]0xA9, $script:FettleCopyrightYear, $script:FettleCopyrightHolder` (**new** constants) | `Fettle.ps1` is pure ASCII after the BOM, so write the sign as `[char]0xA9` or `&#xA9;`. The holder is TRUValue Information Security (section 5.3). |
| Licence | **new** `$script:FettleLicense = 'MIT License'`; "Released under the MIT License" | The `LICENSE` file is shown as a link (below), not opened from an elevated process |
| Links | **new** `$script:FettleRepoUrl` and `$script:FettleIssuesUrl`; the repository URL is already in `README.md:148`; `REFERENCE.md` and `docs/THIRD-PARTY-NOTICES.md` as repository URLs | Contact details are the owner's choice. This note does not add any. |
| Notices | section 5.2 | |
| Buttons | Copy, Close | Copy uses the bug report's redaction rules, so no computer or user name leaves the PC |

New constants, then: release date, copyright year, copyright holder, licence name, repository URL and issues URL. None exists in `Fettle.ps1` today (section 2.4).

**Links from the window.** `Add-FettleLink` runs `Start-Process <url>` (`Fettle.ps1:8921`), and the About box would add more links. From an elevated process that starts the browser elevated. For a same-user UAC elevation, the handler is looked up in `HKCU\Software\Classes`, which medium-integrity code of the same user can rewrite, so an elevated launch can run code chosen at medium integrity. [INFERENCE: per-user class registrations override machine ones and the elevated token reads the same HKCU] Also, a catalog loaded with `-CatalogPath` can carry any URI, including `file:` or UNC paths, and nothing checks the scheme at run time; only `dev/lint_catalog.py` does. Rules:

- **Https only, from an allow-list.** The embedded catalog's 815 source links use 23 hosts, all https (424 on learn.microsoft.com, 330 on github.com). [MEASURED: test PC, build 26300, extracted catalog, sources parsed] Keep that host list, plus `attack.mitre.org` and the repository host, as a constant; `lint_catalog.py` enforces it for the catalog, and the link helper enforces it at run time. Anything else shows as plain text.
- **Not elevated:** open with `Start-Process` on the checked https URL.
- **Elevated (same user or another account):** do not launch. Show the URL with a Copy button. A hand-off to `explorer.exe`, as "Open run folder" does (`Fettle.ps1:9244`), is an option for the same user. [ASSUMPTION: a new `explorer.exe` hands the request to the user's running, non-elevated Explorer; community knowledge, not tested for URLs.]
- **`LICENSE` and notices:** link to their repository URLs; never open a local file from an elevated window.

Placement: an "About" button at the right end of the top bar (section 4.12). No new command-line mode is needed. `-Doctor` and `-BugReport` should print the same facts from the same function. [INFERENCE: Fettle already has nine modes (`Fettle.ps1:11491`). One shared text function avoids a tenth.]

### 5.2 Third-party notices

| Notice | Fact | Wording to show |
|---|---|---|
| BleachBit | 89 of 447 catalog items list BleachBit's repository root, `https://github.com/bleachbit/bleachbit`, as a source; none cites a specific cleaner file. BleachBit is GPL-3.0. [MEASURED: test PC, build 26300, `dev/embed.py extract catalog`, then count items whose `sources` contain "bleachbit"] [VERIFIED: https://github.com/bleachbit/bleachbit, licence from the GitHub API] | "Some catalog items were checked against BleachBit's published behaviour. No BleachBit code or cleaner definitions are included. BleachBit is GPL-3.0 and is not affiliated with Fettle." |
| CCleaner | 2 items cite threads on CCleaner's community forum (community.ccleaner.com), not Piriform documentation [MEASURED: test PC, build 26300, same extract]; header help says Fettle "covers the same ground as CCleaner and BleachBit" (`Fettle.ps1:7`). CCleaner is proprietary. | "CCleaner is a trademark of its owner. Fettle is not affiliated with it and contains none of its code or rules." |
| winapp2.ini | CC BY-SA 4.0; not bundled; loaded only from the user's own copy with `-Winapp2` (`Fettle.ps1:293-294`). [VERIFIED: https://github.com/MoscaDotTo/Winapp2, licence from the GitHub API] | Show only when a file was loaded: "winapp2.ini from MoscaDotTo/Winapp2, CC BY-SA 4.0. Loaded from your copy; not modified or redistributed by Fettle." |
| MITRE ATT&CK | 38 items carry technique IDs. [MEASURED: test PC, build 26300, same extract, items with a non-empty `attack` list] | Palisade shows an ATT&CK terms notice (`Palisade src/70_report.ps1:1016-1021`). Fettle should carry the same attribution. [INFERENCE: ATT&CK's terms were not re-read for this note; copy the wording from MITRE's terms page when implementing.] |
| Microsoft | Fettle uses Windows' own fonts and does not bundle them. It names Microsoft products. | "Microsoft and Windows are trademarks of the Microsoft group of companies. Fettle is not affiliated with or endorsed by Microsoft." Microsoft's suggested footnote is "... are trademarks of the Microsoft group of companies", and its guidelines say not to imply affiliation, endorsement, sponsorship or approval, and not to use its logos, icons or designs. [VERIFIED: https://www.microsoft.com/en-us/legal/intellectualproperty/trademarks] |

Keep the full licence texts out of the About window. Put them in a new `docs/THIRD-PARTY-NOTICES.md`, as Palisade does, and link to it.

### 5.3 Copyright holder

- `LICENSE` line 3 reads "Copyright (c) 2026 TRUValue Information Security". [VERIFIED: `LICENSE:3`]
- The initial commit (a975565, 2026-12-05) named an individual. Commit 47238b9 (2026-12-14) changed it and was merged to `main` the same day through PR #2 (merge commit 5ff0e92). Its message says the about box will show the same holder. [VERIFIED: `git log -- LICENSE`; `git log -3` on `main`] That is evidence of the owner's intent. It should still be confirmed, not assumed.
- Palisade's constant `$script:PlCompany` names the same organisation, and Palisade's About window shows a copyright line with the sign, 2026 and that name, then "Released under the MIT License". [VERIFIED: `Palisade src/00_header.ps1:406-418`; `Palisade docs/screens/Palisade-10-about.png`]

This note records the current state. It does not choose. The owner should confirm the holder, and then the About box, `LICENSE` and the header help should all read it from one constant. A dev check should fail if they differ, as Palisade's version check does for its four copies of the version.

The header help line "Fettle's code and catalog are yours to use" (`Fettle.ps1:293`) is not the MIT licence that `LICENSE`, `README.md:5` and `README.md:405` state. Replace it with "Licence: MIT (see LICENSE)" and keep the winapp2 sentence.

## 6. Logo

### 6.1 Requirements

| Requirement | Why | How to check |
|---|---|---|
| One closed outline in a 24 x 24 box, one fill colour | One source for every output, recoloured by the theme | `Geometry.Parse` gives one figure (or a known count). Nonzero fill. |
| Readable at 16 x 16 | Context menus, the title bar and the notification area use 16 px at 100 % scaling. [VERIFIED: https://learn.microsoft.com/en-us/windows/apps/design/style/iconography/app-icon-construction] | No stroke or gap thinner than 1.5 units (1 px at 16 px). Render at 16 and compare the ink share with the vector area share, within 0.01, as Palisade's test does. |
| Works on light, dark and contrast | The icon has no backplate | In the window, the fill is `Brand`, and `WindowText` in Contrast. In the ICO (fixed colours), the fill needs at least 3:1 on both a light and a dark taskbar. This is a design target, not a WCAG requirement. |
| A fill with relative luminance of about 0.14 to 0.30 | Gives at least 3:1 against both white and `#202020`. Against `#F3F3F3` and `#1C1C1C`, about 0.135 to 0.265. | [MEASURED: test PC, build 26300, scratch Python script] [ASSUMPTION: Windows 11 light and dark taskbars are near `#F3F3F3` and `#1C1C1C` to `#202020`; not sampled. With transparency on (as on the test PC) the wallpaper can tint them.] Palisade's orange (luminance 0.289) gives 2.79:1 on `#F3F3F3`. The teal example `#138A8F` (0.203) gives at least 3.7:1 on all four. |
| Its own silhouette | Two different tools | Not a shield, stake or rail (Palisade). Not four panes or any Microsoft logo. [VERIFIED: https://www.microsoft.com/en-us/legal/intellectualproperty/trademarks] Not a broom-and-sparkle stock icon. Avoid a lone four-point sparkle. [ASSUMPTION: users read four-point sparkles as an AI feature in current Windows and Office.] |
| Outputs | One source | WPF path markup (`F1 M... Z`); SVG with `role="img"`, an `aria-label` and a `<title>`; ICO with PNG frames 16, 20, 24, 32, 40, 48, 64, 96 and 256. Microsoft's minimum is 16, 24, 32, 48 and 256, so that Windows only scales down. [VERIFIED: https://learn.microsoft.com/en-us/windows/apps/design/style/iconography/app-icon-construction] Palisade stops at 96 (`Palisade tools/logo_src.py:36`). |
| Deterministic | The About box shows the file's SHA-256 | Two runs of the generator give identical bytes |

### 6.2 Pipeline for a single-file tool

Palisade generates the logo at build time and replaces placeholders (`Palisade tools/build.py:77`, `:105-109`). Fettle has no build. Its embedded catalog, test corpus and known-issues table go in with `dev/embed.py put`, as single-quoted here-strings of ASCII JSON written one item or case per line (`dev/embed.py:1-14`). So:

1. **`dev/logo_src.py`** (stdlib only, like Fettle's other dev tools): holds the outline as points in the 24 x 24 box. It writes `dev/out/logo.json` with `{path, sizes, ico}`, plus `docs/images/fettle-logo.svg` and `docs/images/fettle.ico`. Reuse Palisade's approach: scanline coverage with 16 x 16 subsamples, a PNG writer with `zlib`, and an ICO directory with one PNG frame per size. Byte 0 of a 256 px directory entry is 0, which Palisade's `s % 256` already handles.
2. **`dev/embed.py put logo`**: adds a fourth variable, `$script:FettleLogoJson`. ASCII only. One line is fine here, because it is a single record. Check the patterns `^F1 M[0-9., LCZ-]+Z$` and base64 before writing, as Palisade's build checks.
3. **In `Fettle.ps1`**: a `Get-FettleLogo` function parses the JSON once. `Geometry.Parse(path)` plus `Freeze` gives the `Path.Data` for the header and the About box. `IconBitmapDecoder` over the ICO bytes gives `Window.Icon` (title bar; the taskbar needs section 4.10). On any failure: no logo, no icon, one log line, and the window still opens.
4. **Size:** Palisade's 8-frame ICO is 4,323 bytes (5,764 base64 characters). A 256 px frame of a flat one-colour shape should add a few kilobytes. [INFERENCE: PNG compresses flat fills well; not measured for a Fettle outline] That is under 1 % of today's 1.29 MB file.
5. **Shortcut icon:** Fettle creates no shortcut today, and the repository ships no release archive: users download `Fettle.ps1` and `SHA256SUMS` (`README.md:145`). Keep `docs/images/fettle.ico` in the repository for users who make their own shortcut. If it is ever offered as a download beside `Fettle.ps1`, add it to `SHA256SUMS`.
6. **Same source check:** a dev check regenerates the outputs and fails if `docs/images/fettle.ico`, the SVG or the embedded `$script:FettleLogoJson` differ from what `dev/logo_src.py` produces from the one outline.

Windows 7: PNG frames inside an ICO need Windows Vista or later. [ASSUMPTION: Windows 7's imaging component decodes them, as Vista's does. Not tested here.] If decoding fails, the window keeps the default icon (step 3).

### 6.3 Three concepts, in words

Fettle's name has two meanings that fit a cleaner. "In fine fettle" is good condition. "To fettle" is to fix or mend, and in ceramics and engineering it is to take off the seam lines left by a mould, or to make small adjustments so a part fits. [VERIFIED (community dictionary): https://en.wiktionary.org/wiki/fettle] None of these concepts is final art.

| Concept | Shape in words | Ties to | At 16 px | Risks |
|---|---|---|---|---|
| **A. Trimmed F** | A heavy capital F. Its two arms end in clean 45-degree bevels, and a thin sliver sits just off the top bevel, like a seam that has just been trimmed away. | "To fettle": removing the rough seam. It also names the tool. | The F and bevels read clearly. The sliver must be at least 2 px wide at 16 px, or be dropped at 16 and 20 (one figure fewer at small sizes is acceptable if tested). | A letter mark is less distinctive. The sliver adds a second figure, so the "one figure" test becomes "two figures". |
| **B. Fine fettle** | A rounded square, like a glazed tile, with a bold, slightly slanted check mark cut out of it as negative space. One corner of the tile is bevelled, as if trimmed. | "In fine fettle": the PC is in good condition after a run. | A tile with a hole reads well. The check needs a stroke of at least 3 units in the 24 grid. | Check marks are common in security and to-do apps. The bevel is what makes it Fettle's. |
| **C. Clean sweep** | A rounded tile crossed by one curved band of negative space, as if a squeegee wiped a clean arc across a misted window. The band stops short of one edge, so the tile stays one figure. | Cleaning as one confident motion, and the "Analyze, then Run" flow | One curved gap is visible at 16 px if it is at least 2 px wide. | A wiper arc can read as a gauge or a "loading" mark. Test it beside the Windows 11 Settings icons. |

Recommendation: prototype B and C first. Both are single figures and fill evenly, and both read as "tile", which survives 16 px. A works best as the wordmark's first letter, not as the icon. All three avoid Palisade's shield silhouette, and all can be filled by one token.

### 6.4 Wordmark

Keep the wordmark as live text ("Fettle", Segoe UI SemiBold) in `Mark`, not as a drawn path. It then scales, works in Contrast (`WindowText`) and needs no asset. Today it is 18 px and needs 4.5:1. At 24 px, or at 18.66 px bold, it would count as large text and need only 3:1. [VERIFIED: https://www.w3.org/TR/WCAG22/] Choose the colour for 4.5 anyway, so the size can change freely.

## 7. Recommendations for Fettle

Risk here means risk to the user's PC and data (Fettle's catalog sense), then regression risk to Fettle itself. None of R1 to R18 touches cleaning actions. R19 and R22 do, by narrowing them.

| # | Recommendation | Priority | Risk to PC | Regression risk | Guardrail |
|---|---|---|---|---|---|
| R1 | Theme table and `Fe.` tokens. Replace every literal colour in XAML and code: `New-FettleText` and `New-FettleBadge` take a token name and use `SetResourceReference`. `$script:RiskColors` becomes token names. `Add-FettleLink` sets `Fe.Link` with `SetResourceReference` instead of the stock `HotTrack`. The tree's four `SystemColors` overrides become `{DynamicResource}`, and are removed in Contrast. | 1 | none | low | `ps_static_check.py` "no literal colours"; `-SelfTest` builds the window in every theme |
| R2 | Fix the nine failing text pairs and the splitter (section 2.3), including an own template for "Run selected" whose hover and pressed states keep 4.5:1 | 1 | none | low | `dev/themecheck.py` with the section 4.2 pairs, tints included |
| R3 | Contrast theme: whenever `SystemParameters.HighContrast` is true, also over `-Theme`, map every token to `SystemColors`, use stock controls, set no `Background` or `Foreground` on "Run selected", hide the Theme box, and do not set `Foreground` on badges | 1 | none | low | Self-test with the contrast flag mocked (contrast wins over every request); manual test in Aquatic, Desert, Dusk and Night sky |
| R4 | Give Fettle its own brand hue, not `#E87024`. Split `Brand` (logo fill, luminance 0.14 to 0.27) from `Mark` and `PrimaryBg` (text-safe). | 1 | none | none | Decision by the owner (open question 2); check enforces the targets |
| R5 | `dev/themecheck.py`: shape, system names, WCAG pairs without rounding (rest, hover, pressed, focus, danger), tokens used and defined, seeded-fault self-test | 1 | none | none | Runs with the other dev checks in `README.md:358-387` |
| R6 | Auto: contrast flag, then `AppsUseLightTheme`, then `SystemUsesLightTheme`, then Light (not WPF's Dark). Use the interactive user's hive when `ElevatedOther`. | 1 | none | low | Resolution matrix in `-SelfTest` with a mocked registry reader; Palisade's matrix ported with the contrast expectations inverted |
| R7 | `-Theme` with Auto, Light or Dark; window only; appended to the relaunch in the "Restart as administrator" click handler (`Fettle.ps1:9246-9251`) from the validated current choice, as a fixed name only | 2 | none | low | Port Palisade's injection cases (`'Light -Apply'`, `'Light;calc'`, `'Contrast'`) |
| R8 | Store the choice in `%LOCALAPPDATA%\Fettle\settings.json`, or not at all | 2 | low (one small file) | low | Written only by a non-elevated window; read with a size cap and an exact-member check; holds `theme` only, never risky options or paths |
| R9 | Dark theme with own templates for the controls Fettle uses, TreeView, its expander, the log's context menu and a focus visual included | 2 | none | moderate (likely 600 to 700 lines of templates) | Every window in every theme in `-SelfTest`; real screenshots; keyboard focus visible (WCAG 2.4.7) |
| R10 | Dark title bar via `DWMWA_USE_IMMERSIVE_DARK_MODE`: documented on build 22000 and later, best effort on Windows 10, Windows title bar elsewhere | 3 | none | low | In-memory P/Invoke through `Reflection.Emit`, no third `Add-Type`; failure logs one line and keeps the default bar |
| R11 | About window and shared About text, also printed by `-Doctor` and `-BugReport` | 2 | none | low | Copy uses bug-report redaction; dev check that version, holder and year agree with `LICENSE` and `CHANGELOG.md` |
| R12 | New constants: `$script:FettleReleased`, `FettleCopyrightYear`, `FettleCopyrightHolder`, `FettleLicense`, `FettleRepoUrl`, `FettleIssuesUrl` | 2 | none | none | Dev check: ISO date, not in the future, matches the changelog heading once it has dates; holder equals `LICENSE` line 3 |
| R13 | `docs/THIRD-PARTY-NOTICES.md` for BleachBit, CCleaner, winapp2, MITRE ATT&CK and Microsoft, with the section 5.2 wording. The About box links to it. | 2 | none | none | Dev check: every source domain in the catalog that is a project (not documentation) has a notice row |
| R14 | Logo pipeline: `dev/logo_src.py`, `embed.py put logo`, `Get-FettleLogo`, ICO with nine sizes including 256 | 2 | none | low | Self-test: one parse, known figure count, frame sizes equal the list, decoder used (not `RenderTargetBitmap`); dev check that the ICO, SVG and embedded JSON come from the same outline |
| R15 | Follow theme changes while open (activation re-check, `StaticPropertyChanged`, optionally the `ImmersiveColorSet` hook) | 3 | none | low | Re-read the values and act only on a real change; detach on close |
| R16 | Use no Private Use Area icon glyphs; draw icons as geometry | 1 (rule) | none | none | `ps_static_check.py`: no `Segoe MDL2 Assets` or `Segoe Fluent Icons` without a geometry fallback |
| R17 | Replace "yours to use" in the header help with "MIT (see LICENSE)" | 1 | none | none | Dev check: header help, README and `LICENSE` name the same licence |
| R18 | Real window captures per theme in `docs/images` | 3 | none | none | Replace the Linux previews and say so in `README.md:389-398` |
| R19 | Runtime self-exclusion: skip the data root, `-LogRoot`, the current run folder, `HKLM\SOFTWARE\Fettle` and `HKCU\Software\Fettle` in every files, winapp2, orphan and leftover action, including ancestor roots such as `%TEMP%` | 1 | **lowers** risk (protects undo journals) | low | `-SelfTest` case with a `-LogRoot` under `%TEMP%`; one shared exclusion list used by notes 05, 06 and 07 |
| R20 | Link helper: https only, hosts from a constant allow-list, plain text otherwise; no `Start-Process` from an elevated window (copy the URL instead) | 1 | **lowers** risk | low | `lint_catalog.py` enforces the host list; `ps_static_check.py` finds no other `Start-Process` on a URL |
| R21 | Explicit AppUserModelID for the window, set before it is created, only in window mode started with `-File` | 3 | none | low | Same in-memory P/Invoke as R10; failure logs one line; VM test of the taskbar icon first (open question 12) |
| R22 | Danger tokens, a persistent risky-options strip, and a Fettle-drawn confirmation dialog (Cancel is the default) for note 05's levels 5 and 6 and note 06's Tier 3; risky options per run, never stored, not carried across elevation | 1 when those options land | **lowers** risk | low | Contrast check covers the Danger pairs; `-SelfTest` builds the dialog in every theme; the answer is journaled |
| R23 | Two-ring focus visual in own templates; a keyboard pass (access keys, no F1 until there is help); record the text-size limitation | 2 | none | low | Focus pairs in `themecheck.py`; manual keyboard-only walk-through |
| R24 | README: say that message boxes, file dialogs and the elevation prompt keep the Windows look, and that a pinned taskbar button cannot relaunch Fettle | 3 | none | none | Review |

Defaults: Theme Auto. Contrast always wins. Light on Windows 7 and 8.1 and whenever Windows does not say. Nothing stored until the user changes the Theme box in a non-elevated window. Every risky option off at every window start.

## 8. Open questions

1. **Copyright holder.** Settled on 2026-12-14: the About box shows TRUValue Information Security with the year from `LICENSE` (2026). The AppUserModelID follows from it (section 4.10).
2. **Brand colour.** Fettle needs its own hue, not Palisade's orange. Teal is only the measured example in section 4.2. Which hue does the owner want?
3. **Store the theme choice or not?** Palisade does not store it. If stored, `%LOCALAPPDATA%\Fettle\settings.json` with the section 4.4 guardrails.
4. **Dark title bar on Windows 10.** Attribute 20 (2004 and later) and 19 (1809 to 1909) are undocumented there. Is best effort with a light-bar fallback acceptable, or should Fettle build its own bar (option C) on Windows 10? Neither value was tested on Windows 10, and builds 22000 to 26200 were not tested either.
5. **Phase 2 scope.** Is a Dark theme worth 600 to 700 lines of own templates in a single-file tool? Should Light move to the same templates afterwards, for one look?
6. **Follow live changes?** Re-resolving Auto while the window is open is optional. Palisade does not do it. The `ImmersiveColorSet` hook from PowerShell was not tested.
7. **Logo concept.** A, B or C (section 6.3), or another direction? Who draws the final outline?
8. **Windows 7.** Not tested: `IconBitmapDecoder` with PNG ICO frames, the absence of the app-mode values, and the colours of the Aero theme's `ButtonChrome` hover. Fettle supports Windows 7 SP1, so all three need a run on a Windows 7 machine.
9. **ATT&CK attribution wording.** Copy MITRE's current terms when implementing R13. They were not re-read for this note.
10. **Release date source.** A constant edited with the version, or the commit time of the release tag written by a release script?
11. **The "Security: hardening" category.** Fettle 1.5.2 ships 12 hardening items. The user has said Fettle and Palisade are different tools. Do those items stay in Fettle, move to Palisade, or stay with a note? The About text must describe whatever Fettle ships.
12. **Taskbar icon with an explicit AppUserModelID.** Does the taskbar then show `Window.Icon` for a powershell.exe-hosted window with no shortcut, on Windows 7, 10 and 11? Is `PreventPinning` (per-window, COM) worth its code? Test on a VM.
13. **F1.** Leave it unbound, or let it open help links (as copyable text when elevated) once Fettle has something to call help?
14. **Text size.** Should Fettle read the Windows text-scale factor and scale its fonts, given that .NET Framework WPF does not? On which Windows versions, and how does that interact with the fixed column widths of the window?
15. **Risky-option confirmation wording.** The exact text of the strip and of the confirmation dialog for note 05's levels 5 and 6 and note 06's Tier 3 needs agreement with those notes' owners.

## Sources

Standards and Microsoft documentation:

- https://www.w3.org/TR/WCAG22/
- https://learn.microsoft.com/en-us/windows/win32/api/dwmapi/ne-dwmapi-dwmwindowattribute
- https://learn.microsoft.com/en-us/windows/apps/desktop/modernize/ui/apply-windows-themes
- https://learn.microsoft.com/en-us/windows/apps/design/accessibility/high-contrast-themes
- https://learn.microsoft.com/en-us/windows/win32/api/winuser/ns-winuser-highcontrastw
- https://learn.microsoft.com/en-us/windows-hardware/customize/desktop/unattend/microsoft-windows-shell-setup-themes-uwpappsuselighttheme
- https://learn.microsoft.com/en-us/dotnet/api/system.windows.systemparameters.highcontrast?view=netframework-4.8
- https://learn.microsoft.com/en-us/dotnet/api/system.windows.systemparameters.staticpropertychanged?view=netframework-4.8
- https://learn.microsoft.com/en-us/dotnet/api/microsoft.win32.systemevents.userpreferencechanged?view=netframework-4.8
- https://learn.microsoft.com/en-us/dotnet/api/system.windows.shell.windowchrome?view=netframework-4.8
- https://learn.microsoft.com/en-us/dotnet/framework/install/how-to-determine-which-versions-are-installed
- https://learn.microsoft.com/en-us/windows/win32/shell/appids
- https://learn.microsoft.com/en-us/windows/win32/uxguide/inter-keyboard
- https://learn.microsoft.com/en-us/windows/apps/design/input/text-scaling
- https://learn.microsoft.com/en-us/uwp/api/windows.ui.xaml.frameworkelement.FocusVisualSecondaryThickness
- https://learn.microsoft.com/en-us/windows/apps/design/style/segoe-fluent-icons-font
- https://learn.microsoft.com/en-us/windows/apps/design/iconography/segoe-ui-symbol-font
- https://learn.microsoft.com/en-us/globalization/fonts-layout/font-support (search summary only; not opened)
- https://learn.microsoft.com/en-us/windows/apps/design/style/iconography/app-icon-construction
- https://www.microsoft.com/en-us/legal/intellectualproperty/trademarks

Source code and licences:

- https://github.com/dotnet/wpf/blob/main/src/Microsoft.DotNet.Wpf/src/PresentationFramework/System/Windows/ThemeManager.cs
- https://github.com/dotnet/wpf/blob/main/src/Microsoft.DotNet.Wpf/src/PresentationFramework/MS/Win32/UxThemeWrapper.cs
- https://github.com/dotnet/wpf/blob/main/src/Microsoft.DotNet.Wpf/src/Themes/XAML/Button.xaml
- https://github.com/dotnet/wpf/blob/main/src/Microsoft.DotNet.Wpf/src/Themes/XAML/FocusVisual.xaml
- https://github.com/microsoft/terminal/blob/main/src/cascadia/WindowsTerminal/WindowEmperor.cpp (Microsoft source code, not documentation)
- https://github.com/bleachbit/bleachbit (GPL-3.0; licence read from the GitHub API, no code read)
- https://github.com/MoscaDotTo/Winapp2 (CC BY-SA 4.0; licence read from the GitHub API, no rules read)

Community:

- https://autoitscript.com/trac/autoit/ticket/3992 (Windows 10 values 19 and 20)
- https://www.winscp.net/forum/viewtopic.php?p=102682 (Windows 10 values 19 and 20)
- https://en.wiktionary.org/wiki/fettle (community dictionary)
- https://reproducible-builds.org/docs/source-date-epoch/ (could not be opened from the test PC; cited from a search summary)

Local sources: the Palisade working copy (commit 3da9b70) and the Fettle working copy (1.5.2), with the file and line references given in each section; sibling notes `docs/research/05-files-in-use.md`, `06-registry-orphans.md` and `07-uninstall-leftovers.md`.
