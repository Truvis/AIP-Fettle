#!/usr/bin/env python3
"""
The named colours of Fettle's themes, checked without PowerShell. ps_static_check.py imports this file and reports
its findings as its own errors, so the mutation test can plant a theme defect like any other static bug.

The colours live in one table in Fettle.ps1, $script:FettleThemeTable: a name, its colour in each theme of
$script:FettleThemeNames (Light, Graphite and the others, in that order) and, last, the Windows system colour that
the Contrast theme uses under a Windows contrast theme. The windows refer to a colour by its key, Fe.<name>, in
XAML ({DynamicResource Fe.Text}) and in code ('Fe.Muted'). The themes are Palisade's, and so are rules T1 to T4.

Rules:
  T1  the table is well formed: every row has a name and a value per theme, names are unique, a colour is #RRGGBB
      (#AARRGGBB only for the tints in TINTS)
  T2  every value of the Contrast column is a WPF system colour (SystemColors.<Name>Brush) or Transparent
  T3  contrast, by the WCAG 2.2 formula and without rounding: every pair in PAIRS reaches its ratio in every theme
      but Contrast, whose colours are Windows' own. 4.5 to 1 for text, 3 to 1 for large text, icons and the outline
      of a control
  T4  every key the script uses is in the table, and every name in the table is used
  T5  the window code names no colour of its own (#RRGGBB, or a colour name other than Transparent in XAML): every
      colour comes from the table, so every theme can change it
  T6  the -Theme parameter offers Auto and every theme but Contrast, and $script:FettleDarkThemes names themes

    python -I dev/theme_check.py [Fettle.ps1]      # exit 1 on any finding; prints the lowest ratio of each pair
"""
import re
import sys

TINTS = {'Hover', 'Pressed'}
# The brushes of System.Windows.SystemColors (each is <Name>Brush), as WPF 4.x has them.
SYSTEM_COLORS = {
    'ActiveBorder', 'ActiveCaption', 'ActiveCaptionText', 'AppWorkspace', 'Control', 'ControlDark', 'ControlDarkDark',
    'ControlLight', 'ControlLightLight', 'ControlText', 'Desktop', 'GradientActiveCaption', 'GradientInactiveCaption',
    'GrayText', 'Highlight', 'HighlightText', 'HotTrack', 'InactiveBorder', 'InactiveCaption', 'InactiveCaptionText',
    'InactiveSelectionHighlight', 'InactiveSelectionHighlightText', 'Info', 'InfoText', 'Menu', 'MenuBar',
    'MenuHighlight', 'MenuText', 'ScrollBar', 'Window', 'WindowFrame', 'WindowText',
}
# The focus ring is drawn in two colours, one inside the other, so that one of them stands out on any background.
RING = ('Focus', 'FocusEdge')
# (what it is, foreground name or names (the best one counts), background name, the ratio it has to reach)
PAIRS = [
    ('text on the window', 'Text', 'Win', 4.5), ('text on the tree, the details and the log', 'Text', 'Surface', 4.5),
    ('text on the status and relevance bars', 'Text', 'Bar', 4.5), ('text on the banner', 'Text', 'Banner', 4.5),
    ('muted text on the window (the selection count, Settings)', 'Muted', 'Win', 4.5),
    ('muted text on the tree and the details (status, kind badges, notes)', 'Muted', 'Surface', 4.5),
    ('muted text on the relevance bar', 'Muted', 'Bar', 4.5),
    ('header text', 'HeaderFg', 'Header', 4.5), ('the wordmark on the header (20 px bold)', 'Brand', 'Header', 3.0),
    ('the wordmark and logo in About (22 px bold)', 'Mark', 'Win', 3.0),
    ('a button label', 'BtnFg', 'BtnBg', 4.5), ('the Run selected label', 'PrimaryFg', 'PrimaryBg', 4.5),
    ('a button or box outline on the window', 'BtnBorder', 'Win', 3.0), ('a box outline on the bars', 'BtnBorder', 'Bar', 3.0),
    ('a check box outline in the tree', 'BtnBorder', 'Surface', 3.0), ('a focused text box outline', 'Accent', 'Win', 3.0),
    ('a check box outline under the pointer, in the tree', 'Accent', 'Surface', 3.0),
    ('a selected tree row', 'SelFg', 'Sel', 4.5), ('status text on a selected tree row', 'Muted', 'Sel', 4.5),
    ('an item that does not apply', 'NA', 'Surface', 4.5), ('an item that does not apply, selected', 'NA', 'Sel', 3.0),
    ('risk safe, done', 'Pass', 'Surface', 4.5), ('risk low, running, links', 'Info', 'Surface', 4.5),
    ('risk moderate, partial, notes', 'Warn', 'Surface', 4.5), ('risk high, failed, flags that lose data', 'Fail', 'Surface', 4.5),
    ('risk safe on a selected row', 'Pass', 'Sel', 4.5), ('risk low on a selected row', 'Info', 'Sel', 4.5),
    ('risk moderate on a selected row', 'Warn', 'Sel', 4.5), ('risk high on a selected row', 'Fail', 'Sel', 4.5),
    ('an error in Settings', 'Fail', 'Win', 4.5),
    ('the focus ring on the tree', RING, 'Surface', 3.0), ('the focus ring on the window', RING, 'Win', 3.0),
    ('the focus ring on the header', RING, 'Header', 3.0), ('the focus ring on the bars', RING, 'Bar', 3.0),
    ('the focus border of a selected tree row', 'Focus', 'Sel', 3.0), ('the two colours of the focus ring', 'Focus', 'FocusEdge', 3.0),
    ('the scroll thumb', 'Thumb', 'Surface', 3.0), ('the grip of a splitter', 'Split', 'Surface', 3.0),
    ('the fill of the progress bar', 'PrimaryBg', 'Surface', 3.0), ('the tick of a check box', 'BtnFg', 'BtnBg', 3.0),
    ('the Close button of the title bar under the pointer', 'CloseFg', 'CloseBg', 3.0), ('the title bar buttons', 'HeaderFg', 'Header', 3.0),
]
# A key as the script writes it: Fe.Text in XAML or in a string.
USED_RE = re.compile(r'(?<![\w$.])Fe\.([A-Z][A-Za-z0-9]*)')
HEX_RE = re.compile(r'''["']#[0-9A-Fa-f]{6}(?:[0-9A-Fa-f]{2})?["']''')
NAMED_RE = re.compile(r'\b(Foreground|Background|BorderBrush|Fill|Stroke|CaretBrush|SelectionBrush)="(?!\{|Transparent")([^"]+)"')


def lum(color):
    """WCAG 2.2 relative luminance of #RRGGBB (or #AARRGGBB; the alpha is ignored)."""
    h = color[-6:]
    out = []
    for i in (0, 2, 4):
        c = int(h[i:i + 2], 16) / 255.0
        out.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return 0.2126 * out[0] + 0.7152 * out[1] + 0.0722 * out[2]


def ratio(a, b):
    la, lb = lum(a), lum(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


def read_themes(text):
    m = re.search(r"^\$script:FettleThemeNames = @\(([^)]*)\)", text, re.M)
    return re.findall(r"'(\w+)'", m.group(1)) if m else []


def read_table(text):
    """The rows of $script:FettleThemeTable as lists of fields, in order."""
    m = re.search(r"^\$script:FettleThemeTable = @\(\r?\n(.*?)^\)", text, re.M | re.S)
    if not m:
        return None
    return [line.strip().strip("'").split('|') for line in m.group(1).splitlines() if line.strip().startswith("'")]


def window_code(text):
    """The parts of Fettle.ps1 that draw the window: from the styles to the self-test, without the theme table."""
    start = text.find("$script:FettleStyles = @'")
    end = text.find('function Invoke-FettleSelfTest')
    return text[start:end] if 0 <= start < end else ''


def check(text):
    """(findings, measurements): each finding is 'Tn message'; each measurement is (pair, lowest ratio, theme)."""
    found, measured = [], []
    themes = read_themes(text)
    rows = read_table(text)
    if not themes or rows is None:
        return ['T1 $script:FettleThemeNames or $script:FettleThemeTable not found'], measured
    if themes[-1] != 'Contrast':
        found.append('T1 the last theme of $script:FettleThemeNames must be Contrast (the system colours)')
    table, seen = {}, set()
    for p in rows:
        if len(p) != len(themes) + 1:
            found.append(f"T1 theme table row '{p[0]}' has {len(p) - 1} values, not {len(themes)}")
            continue
        name = p[0]
        if not re.fullmatch(r'[A-Z][A-Za-z0-9]*', name):
            found.append(f"T1 theme table name '{name}' is not a name")
        if name in seen:
            found.append(f"T1 theme table name '{name}' is there twice")
        seen.add(name)
        pattern = r'#[0-9A-F]{8}' if name in TINTS else r'#[0-9A-F]{6}'
        for t, v in zip(themes[:-1], p[1:-1]):
            if not re.fullmatch(pattern, v):
                found.append(f"T1 theme table: {name} in {t} is '{v}', not {'#AARRGGBB' if name in TINTS else '#RRGGBB'}")
        sysc = p[-1]
        if sysc != 'Transparent' and sysc not in SYSTEM_COLORS:
            found.append(f"T2 theme table: {name} in Contrast is '{sysc}', not a WPF system colour")
        table[name] = dict(zip(themes, p[1:]))
    for what, fg, bg, need in PAIRS:
        fgs = fg if isinstance(fg, tuple) else (fg,)
        missing = [n for n in fgs + (bg,) if n not in table]
        if missing:
            found.append(f"T3 the pair '{what}' names {', '.join(missing)}, which the theme table lacks")
            continue
        worst = None
        for t in themes[:-1]:
            try:
                r = max(ratio(table[f][t], table[bg][t]) for f in fgs)
            except ValueError:
                continue
            if worst is None or r < worst[0]:
                worst = (r, t)
            if r < need:
                found.append(f"T3 {t}: {what} ({'/'.join(fgs)} on {bg}) is {r:.2f} to 1, below {need}")
        if worst:
            measured.append((what, worst[0], worst[1], need))
    used = set(USED_RE.findall(text))
    for n in sorted(used - set(table)):
        found.append(f'T4 the script uses Fe.{n}, which the theme table lacks')
    for n in sorted(set(table) - used):
        found.append(f'T4 the theme table has {n}, which the script never uses')
    vs = re.search(r"\[ValidateSet\(([^)]*)\)\]\[string\]\$Theme\b", text)
    offered = re.findall(r"'(\w+)'", vs.group(1)) if vs else None
    if offered != ['Auto'] + themes[:-1]:
        found.append('T6 the -Theme parameter must offer Auto and every theme but Contrast, in the order of the table')
    dm = re.search(r"\$script:FettleDarkThemes = @\(([^)]*)\)", text)
    dark = re.findall(r"'(\w+)'", dm.group(1)) if dm else []
    if not dark or any(d not in themes[:-1] for d in dark):
        found.append('T6 $script:FettleDarkThemes must name themes of the table, not Contrast')
    code = window_code(text)
    if not code:
        found.append('T5 the window code ($script:FettleStyles to Invoke-FettleSelfTest) was not found')
    for m in HEX_RE.finditer(code):
        line = code.count('\n', 0, m.start()) + 1
        found.append(f'T5 the window code names the colour {m.group(0)} (line {line} of that part): use a key of the theme table')
    for m in NAMED_RE.finditer(code):
        found.append(f'T5 the window code sets {m.group(1)}="{m.group(2)}": use a key of the theme table')
    return found, measured


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else 'Fettle.ps1'
    with open(path, encoding='utf-8-sig', newline='') as fh:
        text = fh.read()
    found, measured = check(text)
    for what, r, t, need in measured:
        print(f'{r:6.2f} (need {need})  {what}  [lowest in {t}]')
    for f in found:
        print('ERROR', f)
    print(f'{len(found)} finding(s)')
    return 1 if found else 0


if __name__ == '__main__':
    sys.exit(main())
