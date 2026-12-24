#!/usr/bin/env python3
"""Static checks for Fettle.ps1 when no PowerShell is available. Stdlib only.

    python3 -I dev/ps_static_check.py [Fettle.ps1]

Not a parser. A lexer that understands comments, '...', "..." with $( ) subexpressions,
${...}, and here-strings well enough to:
  * check (), {}, [] balance per file, outside strings and comments
  * flag PowerShell 7-only syntax and parameters that break Windows PowerShell 5.1
  * find calls to *-Fettle* functions that are defined nowhere
  * find $script: variables that are read but never assigned
  * flag automatic variables used as parameters, assignment targets or foreach variables
  * flag "Test-Foo ... -or ..." where -or would be swallowed as a command argument
  * cross-check catalog handlers / action types against the engine dispatcher
  * parse the GUI XAML and check every FindName target exists
  * extract the C# P/Invoke source for a compile test
  * single file: help keywords Get-Help accepts, embedded JSON that parses and stays ASCII, every
    function defined above the top-level code that calls it, and no $PSScriptRoot sibling lookups
  * Windows 7 and 8.1: cmdlets that only exist on newer Windows are called only from the wrapper functions
  * 1.9: the main window, Settings and About parse as Get-FettleWindowXaml composes them and name every
    element their code looks up; the theme table passes dev/theme_check.py (WCAG contrast, every key used,
    no colour of its own in the window code); the logo lines are what dev/logo.py draws
    that probe for them, the host floor check sits above the engine, and the help's item count matches
    the embedded catalog
  * 1.3: bug-report code writes only through the redacting writers, self-test output goes through its
    log, known-issue ids named in the code exist (and doctor-only issues are named), and every mode
    switch takes part in the one-mode-at-a-time check
  * 1.4: the security fixes stay wired in: file deletes go through SafeFs, an elevated run without SafeFs
    skips roots others can write to, undo checks every entry and backup and never copies trees, commands
    and registry values pass their allowlist and deny list, backups in the journal carry a SHA-256, Add-Type
    compiles C# only where expected, and the SafeFs source is extracted for a compile test
"""
import bisect
import json
import os
import tempfile
import re
import sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import embed  # noqa: E402
import logo  # noqa: E402
import theme_check  # noqa: E402

PS1 = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else embed.DEFAULT_PS1)
ROOT = os.path.dirname(PS1)
FILES = [os.path.basename(PS1)]
# Keywords Get-Help accepts in comment-based help. A line starting with '.' and any other word makes
# PowerShell drop the whole help block.
HELP_KEYWORDS = {'SYNOPSIS', 'DESCRIPTION', 'PARAMETER', 'EXAMPLE', 'INPUTS', 'OUTPUTS', 'NOTES', 'LINK', 'COMPONENT',
                 'ROLE', 'FUNCTIONALITY', 'FORWARDHELPTARGETNAME', 'FORWARDHELPCATEGORY', 'REMOTEHELPRUNSPACE',
                 'EXTERNALHELP'}
errors, notes = [], []
# Cmdlets that do not exist on every supported Windows version, and the only functions allowed to call them.
# Each of these functions probes for the cmdlet (or the build) first and has a fallback or a skip.
GUARDED_CMDLETS = {
    'get-scheduledtask': {'get-fettletaskstate', 'get-fettletasklist', 'test-fettletaskmodule'},
    'enable-scheduledtask': {'set-fettletaskenabled'},
    'disable-scheduledtask': {'set-fettletaskenabled'},
    'clear-dnsclientcache': {'clear-fettlednscache'},
    'disable-windowsoptionalfeature': {'disable-fettlefeature'},
    'get-windowscapability': {'get-fettlecapabilitysnapshot', 'invoke-fettlecapability'},
    'remove-windowscapability': {'invoke-fettlecapability'},
    'repair-volume': {'invoke-fettlehandler_diskscan', 'invoke-fettleselftest'},
    'get-windowsdriver': {'invoke-fettlehandler_driverstoreold'},
    'get-pnpdevice': {'invoke-fettlehandler_ghostdevices'},
    'get-deliveryoptimizationperfsnap': {'invoke-fettlehandler_deliveryoptimizationcache'},
    'delete-deliveryoptimizationcache': {'invoke-fettlehandler_deliveryoptimizationcache'},
    'reset-appxpackage': {'invoke-fettleappxreset', 'test-fettleappxresetavailable'},
    'get-appxpackage': {'get-fettleappxsnapshot', 'invoke-fettleappx', 'invoke-fettleappxreset', 'invoke-fettlehandler_reregisterapps',
                        'test-fettleappxavailable'},
    'remove-appxpackage': {'invoke-fettleappx'},
    'get-appxprovisionedpackage': {'get-fettleappxsnapshot'},
    'remove-appxprovisionedpackage': {'invoke-fettleappx'},
    'add-appxpackage': {'invoke-fettlehandler_reregisterapps'},
}


class Lexer:
    """Splits PowerShell source into code text (strings and comments blanked) and records bracket problems."""

    PAIRS = {')': '(', '}': '{', ']': '['}

    def __init__(self, src, name):
        """src is one file, name its name in messages. code collects the source with strings and
        comments blanked; stack holds the open brackets with their lines; problems the messages."""
        self.s = src
        self.n = len(src)
        self.name = name
        self.breaks = [m.start() for m in re.finditer('\n', src)]  # offsets of the line ends
        self.code = []          # chars of code with strings/comments replaced by spaces (newlines kept)
        self.stack = []         # (char, line)
        self.problems = []
        self.heredocs = []      # (kind, text, line)

    def line_of(self, i):
        """The 1-based line of an offset."""
        return bisect.bisect_left(self.breaks, i) + 1

    def emit(self, ch):
        """Appends one character of code."""
        self.code.append(ch)

    def blank(self, a, b):
        """Appends s[a:b] as spaces, newlines kept, so line numbers stay right."""
        self.code.append(re.sub(r'[^\n]', ' ', self.s[a:b]))

    def run(self):
        """Lexes the whole file, reports brackets left open, and returns the code text."""
        i = self.lex_code(0, None)
        for ch, ln in self.stack:
            self.problems.append(f'{self.name}:{ln}: unclosed {ch!r}')
        return ''.join(self.code)

    def lex_code(self, i, stop_depth):
        """Lex code from i. If stop_depth is set, return when the paren depth drops below it (end of $( ))."""
        s, n = self.s, self.n
        while i < n:
            c = s[i]
            two = s[i:i + 2]
            if two == '<#':
                j = s.find('#>', i + 2)
                j = n if j < 0 else j + 2
                self.blank(i, j); i = j; continue
            if c == '#':
                j = s.find('\n', i)
                j = n if j < 0 else j
                self.blank(i, j); i = j; continue
            if c == '`':  # escape / line continuation in code
                self.blank(i, min(i + 2, n)); i += 2; continue
            if two in ('@"', "@'") and re.match(r'[ \t]*\r?\n', s[i + 2:i + 4] + s[i + 4:i + 6]):
                q = two[1]
                m = re.compile(r'\r?\n' + re.escape(q) + '@').search(s, i + 2)
                j = n if not m else m.end()
                self.heredocs.append((q, s[i:j], self.line_of(i)))
                self.blank(i, j); i = j; continue
            if c == "'":
                j = i + 1
                while j < n:
                    if s[j] == "'" and j + 1 < n and s[j + 1] == "'":
                        j += 2; continue
                    if s[j] == "'":
                        break
                    j += 1
                self.blank(i, j + 1); i = j + 1; continue
            if c == '"':
                i = self.lex_dq(i); continue
            if two == '${':
                j = s.find('}', i)
                j = n if j < 0 else j + 1
                self.blank(i, j); i = j; continue
            if c in '({[':
                self.stack.append((c, self.line_of(i)))
                self.emit(c); i += 1; continue
            if c in ')}]':
                if not self.stack or self.stack[-1][0] != self.PAIRS[c]:
                    self.problems.append(f'{self.name}:{self.line_of(i)}: unexpected {c!r}')
                else:
                    self.stack.pop()
                self.emit(c); i += 1
                if stop_depth is not None and c == ')' and len(self.stack) < stop_depth:
                    return i
                continue
            self.emit(c); i += 1
        return i

    def lex_dq(self, i):
        """Lexes a double-quoted string that starts at i, lexing its $( ) parts as code; returns the
        offset after it."""
        s, n = self.s, self.n
        start = i
        j = i + 1
        while j < n:
            c = s[j]
            if c == '`':
                j += 2; continue
            if c == '"' and j + 1 < n and s[j + 1] == '"':
                j += 2; continue
            if c == '"':
                break
            if s[j:j + 2] == '$(':
                self.blank(start, j + 1)  # the string so far, plus '$'
                self.stack.append(('(', self.line_of(j + 1)))
                self.emit('(')
                depth = len(self.stack)
                j = self.lex_code(j + 2, depth)
                start = j
                continue
            j += 1
        self.blank(start, min(j + 1, n))
        return j + 1


PS7_ONLY = [
    (r'-AsHashtable\b', 'ConvertFrom-Json -AsHashtable is PowerShell 6+'),
    (r'-AsByteStream\b', '-AsByteStream is PowerShell 6+ (5.1 uses -Encoding Byte)'),
    (r'-Parallel\b', 'ForEach-Object -Parallel is PowerShell 7+'),
    (r'-AdditionalChildPath\b', 'Join-Path -AdditionalChildPath is PowerShell 6+'),
    (r'-LeafBase\b', 'Split-Path -LeafBase is PowerShell 6+'),
    (r'\$PSStyle\b', '$PSStyle is PowerShell 7.2+'),
    (r'\?\?', 'null-coalescing ?? is PowerShell 7+'),
    (r'(?<=[\w\)\]\}])\?\.', 'null-conditional ?. is PowerShell 7+'),
    (r'&&|\|\|', 'pipeline chain operators && and || are PowerShell 7+'),
    (r'\bclean\s*\{', 'clean block is PowerShell 7.3+'),
    # Parse-level syntax newer than Windows PowerShell 2.0. Windows 7 starts with 2.0; if the whole file parses
    # there, its "#Requires -Version 5.1" line can tell the user to install WMF 5.1 instead of a wall of parse errors.
    (r'\s-(not)?in\s', '-in/-notin need PowerShell 3.0; use -contains/-notcontains so 2.0 can parse the file and report #Requires'),
    (r'\s-sh[lr]\s', '-shl/-shr need PowerShell 3.0'),
    (r'(?i)^\s*(class|enum|using)\s', 'class, enum and using need PowerShell 5.0 to parse'),
    (r'(?i)\[Parameter\([^)]*\b(Mandatory|ValueFromPipeline)\s*[,)]', 'attribute arguments without =$true need PowerShell 3.0'),
]
AUTO_VARS = r'(args|input|profile|host|error|event|sender|pid|this|matches|true|false|null)'
ASSIGN_VARS = r'(args|input|profile|host|error|event|sender|pid|this|true|false)'  # $null = x is the discard idiom


# Where the embedded C# sources are written for a compile check: FETTLE_EXTRACT_DIR, or a folder in the temp
# directory.
EXTRACT_DIR = os.environ.get('FETTLE_EXTRACT_DIR') or os.path.join(tempfile.gettempdir(), 'fettle-extract')

def main():
    """Runs every check on Fettle.ps1, prints each problem and then "N error(s)", and returns 1 when there
    are any. The embedded C# sources are written to EXTRACT_DIR for the compile checks."""
    sources = {}
    code = {}
    for rel in FILES:
        p = os.path.join(ROOT, rel)
        with open(p, encoding='utf-8-sig') as fh:
            src = fh.read()
        if '\t' in src:
            notes.append(f'{rel}: contains tab characters')
        lx = Lexer(src, rel)
        code[rel] = lx.run()
        sources[rel] = (src, lx)
        errors.extend(lx.problems)

    defined, called, script_set, script_used = set(), {}, set(), {}
    for rel, c in code.items():
        for m in re.finditer(r'(?im)^[ \t]*function\s+([\w-]+)', c):
            defined.add(m.group(1).lower())
        for ln, line in enumerate(c.split('\n'), 1):
            for pat, why in PS7_ONLY:
                if re.search(pat, line):
                    errors.append(f'{rel}:{ln}: {why}: {line.strip()[:100]}')
            for m in re.finditer(r'\b([A-Z][a-z]+-Fettle\w*)\b', line):
                called.setdefault(m.group(1).lower(), f'{rel}:{ln}')
            for m in re.finditer(r'\$script:(\w+)\s*(=(?!=)|\+\+|\+=|-=)', line):
                script_set.add(m.group(1).lower())
            for m in re.finditer(r'\$script:(\w+)', line):
                script_used.setdefault(m.group(1).lower(), f'{rel}:{ln}')
            m = re.search(r'param\s*\(([^)]*)\)', line, re.I)
            if m and re.search(r'\$' + AUTO_VARS + r'\b', m.group(1), re.I):
                errors.append(f'{rel}:{ln}: automatic variable used as a parameter: {m.group(0)[:90]}')
            if re.search(r'(?<![\w.])\$' + ASSIGN_VARS + r'\s*=(?!=)', line, re.I):
                errors.append(f'{rel}:{ln}: assignment to an automatic variable: {line.strip()[:90]}')
            if re.search(r'\bforeach\s*\(\s*\$' + ASSIGN_VARS + r'\s+in\b', line, re.I):
                errors.append(f'{rel}:{ln}: automatic variable used as a foreach variable: {line.strip()[:90]}')
            # Command call followed by a bare -or/-and on the same expression: the operator becomes an argument.
            for m in re.finditer(r'(^|[^\w$.-])((Test|Get|Find)-Fettle\w+)\s+[^()\r\n|;{}]*?\s-(or|and)\s', line):
                errors.append(f'{rel}:{ln}: "{m.group(2)} ... -{m.group(4)}" passes -{m.group(4)} as an argument; wrap the call in ( )')
    for fn, where in sorted(called.items()):
        if fn not in defined and not fn.startswith('invoke-fettlehandler_'):
            errors.append(f'{where}: call to undefined function {fn}')
    for v, where in sorted(script_used.items()):
        if v not in script_set:
            errors.append(f'{where}: $script:{v} is read but never assigned')

    rel = FILES[0]
    raw = sources[rel][0]
    flat = code[rel]

    # single file: help block, embedded data, definition order, no sibling files
    hm = re.match(r'\ufeff?(?:#Requires[^\n]*\n\s*)?<#(.*?)#>', raw, re.S)
    if not hm:
        errors.append('comment-based help block not found at the top of the file')
    else:
        # A comment line straight above <# (#Requires, say) joins the help comment, and Get-Help then drops it all.
        if re.search(r'(?m)^#[^<\n][^\n]*\n[ \t]*<#\Z', raw[:hm.start(1)]):
            errors.append('a comment line sits directly above the help block: Get-Help reads it as part of the help and '
                          'ignores the whole block; leave a blank line between them')
        for ln, line in enumerate(hm.group(1).split('\n'), 1):
            m = re.match(r'^\s*\.(\w+)', line)
            if m and m.group(1).upper() not in HELP_KEYWORDS:
                errors.append(f'help line {ln}: ".{m.group(1)}" is not a help keyword; Get-Help would ignore the whole block')
        for need in ('SYNOPSIS', 'DESCRIPTION', 'EXAMPLE', 'NOTES'):
            if not re.search(r'(?m)^\s*\.' + need + r'\b', hm.group(1)):
                errors.append(f'help block has no .{need}')
        params = re.search(r'\[CmdletBinding\(\)\]\s*param\((.*?)\n\)', raw, re.S)
        declared = set(re.findall(r'\$(\w+)', params.group(1))) if params else set()
        documented = set(re.findall(r'(?m)^\s*\.PARAMETER\s+(\w+)', hm.group(1)))
        for p_ in sorted(declared - documented):
            errors.append(f'parameter -{p_} has no .PARAMETER help')
        for p_ in sorted(documented - declared):
            errors.append(f'.PARAMETER {p_} documents a parameter that does not exist')
    data_vars = {}
    for which, var in embed.VARS.items():
        found = re.findall(r"\$script:" + var + r" = @'", raw)
        if len(found) != 1:
            errors.append(f'expected one $script:{var} here-string, found {len(found)}')
            continue
        try:
            data_vars[which] = embed.load(which, text=raw)
        except Exception as e:  # noqa: BLE001
            errors.append(f'embedded {which} JSON does not parse: {e}')
    if any(ord(ch) > 127 for ch in raw):
        notes.append('file contains non-ASCII characters (fine with the UTF-8 BOM, but the data blocks should stay ASCII)')
    for which, var in embed.VARS.items():
        m = re.search(r"\$script:" + var + r" = @'\r?\n(.*?)\r?\n'@", raw, re.S)
        if m and any(ord(ch) > 127 for ch in m.group(1)):
            errors.append(f'embedded {which} JSON is not ASCII')
    if '$psscriptroot' in flat.lower():
        errors.append('$PSScriptRoot is used; a single-file tool has no sibling files to find')
    # Top-level code runs in file order, so it may only call functions defined above it. Function bodies run
    # later, when everything is defined, so they are exempt.
    fn_spans, def_pos, named_spans = [], {}, []
    brace = re.compile('[{}]')
    for m in re.finditer(r'(?im)^[ \t]*function\s+([\w-]+)[^{]*\{', flat):
        depth, i = 1, len(flat)
        for b in brace.finditer(flat, m.end()):
            depth += 1 if b.group() == '{' else -1
            if not depth:
                i = b.end()
                break
        fn_spans.append((m.start(), i))
        named_spans.append((m.start(), i, m.group(1).lower()))
        def_pos.setdefault(m.group(1).lower(), m.start())
    def in_function(pos):
        """True when an offset lies inside a function body."""
        return any(a <= pos < b for a, b in fn_spans)
    order_problems = 0
    for m in re.finditer(r'\b([A-Z][a-z]+-Fettle\w*)\b', flat):
        name, pos = m.group(1).lower(), m.start()
        if in_function(pos) or name not in def_pos:
            continue
        if def_pos[name] > pos:
            order_problems += 1
            errors.append(f'line {flat.count(chr(10), 0, pos) + 1}: top-level call to {m.group(1)} comes before its definition')
    entry = raw.find('#region Entry point')   # a comment, so look in the raw text (positions line up with flat)
    if entry < 0:
        errors.append('no "#region Entry point" marker; the definition-order check needs it')
    for name, pos in def_pos.items():
        if entry >= 0 and pos > entry:
            errors.append(f'function {name} is defined after the entry point starts')

    # Windows 7 and 8.1: version-specific cmdlets only inside their probing wrappers (innermost function wins)
    def owner(pos):
        inner = [s for s in named_spans if s[0] <= pos < s[1]]
        return min(inner, key=lambda s: s[1] - s[0])[2] if inner else None
    guarded_calls = 0
    for m in re.finditer(r'(?i)(?<![\w-])(' + '|'.join(re.escape(c) for c in GUARDED_CMDLETS) + r')(?![\w-])', flat):
        cmd, pos = m.group(1).lower(), m.start()
        fn = owner(pos)
        guarded_calls += 1
        if fn not in GUARDED_CMDLETS[cmd]:
            errors.append(f'line {flat.count(chr(10), 0, pos) + 1}: {m.group(1)} called from {fn or "top-level code"}; '
                          f'it does not exist on every supported Windows version, so call it only from {sorted(GUARDED_CMDLETS[cmd])}')
    # Bug reports: every byte written goes through the two redacting writers.
    bug_fns = {'new-fettlebugreport', 'format-fettlebugmarkdown', 'get-fettlebugenvironment'}
    for m in re.finditer(r'(?i)(\[IO\.File\]::(WriteAll\w+|AppendAll\w+|Copy|Move)\b|(?<![\w-])(Set-Content|Add-Content|Out-File|Copy-Item|Move-Item)(?![\w-]))', flat):
        fn = owner(m.start())
        if fn in bug_fns:
            errors.append(f'line {flat.count(chr(10), 0, m.start()) + 1}: {m.group(0)} in {fn} writes bug report data without '
                          f'redaction; use Write-FettleBugText or Write-FettleRedactedFile')
    # Self-test output reaches the log file only through Write-TestLine.
    for m in re.finditer(r'(?i)(?<![\w-])Write-Host(?![\w-])', flat):
        if owner(m.start()) in ('invoke-fettleselftest', 'assert-that'):
            errors.append(f'line {flat.count(chr(10), 0, m.start()) + 1}: Write-Host in the self-test bypasses its log file; use Write-TestLine')
    # Known issues: ids named in the code exist, and doctor-only or fallback issues are named somewhere.
    issues_doc = data_vars.get('issues') or {'issues': []}
    issue_ids = {i.get('id') for i in issues_doc.get('issues', [])}
    referenced = set(re.findall(r"(?:Get-FettleIssue|-Issue)\s+'([a-z0-9-]+)'", raw))
    for iid in sorted(referenced - issue_ids):
        errors.append(f"code names known issue '{iid}', which is not in the embedded issues table")
    for i in issues_doc.get('issues', []):
        m_ = i.get('match') or {}
        if i.get('phase') in ('doctor', 'fallback') and i.get('id') not in referenced:
            errors.append(f"known issue '{i.get('id')}' (phase {i.get('phase')}) is never named in the code, so nothing can report it")
        if not (m_.get('codes') or m_.get('text') or m_.get('counters')) and i.get('id') not in referenced:
            errors.append(f"known issue '{i.get('id')}' has no match rules and is never named in the code")
    # Modes: every mode switch is counted for exclusivity and named in the message.
    MODES = ['Gui', 'List', 'Analyze', 'Run', 'Restore', 'ExportCatalog', 'SelfTest', 'Doctor', 'BugReport', 'RunReport', 'About']
    mm = re.search(r'(?m)^\$modes = @\((.*)\)', raw)
    cm = re.search(r"Choose one of ([^']*)\.'", raw)
    if not mm or not cm:
        errors.append('mode exclusivity check ($modes and its "Choose one of" message) not found')
    else:
        for mode in MODES:
            if not re.search(r'\$' + mode + r'\b', mm.group(1)):
                errors.append(f'-{mode} is missing from $modes, so it can be combined with another mode')
            if '-' + mode not in cm.group(1).replace(',', ' ').split():
                errors.append(f'-{mode} is missing from the "Choose one of" message')

    # A function that returns its collection with a leading comma (return ,$x) writes one object, the whole
    # collection. @() around a call to it wraps that object in another array, so .Count is always 1 and an
    # empty answer looks like one entry (the 1.4 review caught this in the permission check). Assign instead.
    comma_fns = set()
    for m in re.finditer(r'(?im)(\breturn\s*,\s*\$|^[ \t]*,\s*\$|Write-Output\s+-NoEnumerate\b)', flat):
        fn = owner(m.start())
        if fn:
            comma_fns.add(fn)
    for m in re.finditer(r'@\(\s*([A-Z][a-z]+-Fettle\w*)\b', flat):
        if m.group(1).lower() in comma_fns:
            errors.append(f'line {flat.count(chr(10), 0, m.start()) + 1}: @({m.group(1)} ...) puts the array that {m.group(1)} returns '
                          f'with a leading comma inside another array, so .Count is always 1; assign the result instead')

    # 1.4: the security fixes stay in place (each rule names the review finding it protects).
    def fn_body(name):
        m_ = re.search(r'(?m)^function ' + re.escape(name) + r'\b.*?^}', raw, re.S)
        return m_.group(0) if m_ else ''
    fir = fn_body('Invoke-FettleFilesInRoot')
    if '[Fettle.SafeFs]::Delete($full, $rootFinal' not in fir or 'Initialize-FettleSafeFs' not in fir:
        errors.append('F1: Invoke-FettleFilesInRoot must delete files through [Fettle.SafeFs]::Delete($full, $rootFinal, ...) when SafeFs is available')
    if 'Test-FettleUserWritablePath $Ctx $Root' not in fir:
        errors.append('F1: without SafeFs, an elevated Invoke-FettleFilesInRoot must skip roots that others can write to')
    rj = fn_body('Restore-FettleJournal')
    for need, why in (('Test-FettleJournalEntry', 'check every entry'), ('Read-FettleVerifiedBytes', 'check backups against their SHA-256'),
                      ('Get-FettleRestoreJournal', 'find the journal in one place'),
                      ('Test-FettleRegExportHeaders', 'check what a .reg backup writes'), ('Resolve-FettleRunFile', 'keep backups inside the run folder')):
        if need not in rj:
            errors.append(f'F2: Restore-FettleJournal must call {need} ({why})')
    if 'Get-FettleAnchoredJournal' not in fn_body('Get-FettleRestoreJournal'):
        errors.append('F2: Get-FettleRestoreJournal must call Get-FettleAnchoredJournal (replay only the protected journal when elevated)')
    if re.search(r'(?i)(?<![\w-])Copy-Item(?![\w-])', rj):
        errors.append('F2: Restore-FettleJournal must not copy backups with Copy-Item; write checked bytes instead')
    ic = fn_body('Invoke-FettleCommand')
    if ic.find('Test-FettleCommandAllowed') < 0 or ic.find('Test-FettleCommandAllowed') > ic.find('Resolve-FettleSystemTool'):
        errors.append('F4: Invoke-FettleCommand must check Test-FettleCommandAllowed before it resolves the tool')
    if 'Test-FettleRegValueDenied' not in fn_body('Invoke-FettleRegValue'):
        errors.append('F4: Invoke-FettleRegValue must check Test-FettleRegValueDenied')
    for m_ in re.finditer(r"\$Ctx\.Journal\.Add\(\[pscustomobject\]@\{ type = '(regimport|file|copyback|appfile)'[^\r\n]*", raw):
        if 'sha256 =' not in m_.group(0) and 'files =' not in m_.group(0):
            errors.append(f"line {raw.count(chr(10), 0, m_.start()) + 1}: F2: a '{m_.group(1)}' journal entry without a SHA-256 cannot be replayed by an elevated undo")
    if 'Save-FettleJournal $Ctx' not in fn_body('Invoke-FettleRun'):
        errors.append('R1: Invoke-FettleRun must save the journal after items, not only at the end')
    for m_ in re.finditer(r'(?i)(?<![\w-])Add-Type\s+-TypeDefinition', flat):
        fn = owner(m_.start())
        if fn not in ('initialize-fettlesafefs', 'invoke-fettleselftest', 'invoke-fettlehandler_credentials',
                      'initialize-fettleapphive'):
            errors.append(f'line {flat.count(chr(10), 0, m_.start()) + 1}: Add-Type -TypeDefinition in {fn or "top-level code"}; '
                          'only SafeFs, the credential helper, the app hive helper and the self-test compile C#')
    # 1.8.0: the app hive helper only loads a private hive (RegLoadAppKey with REG_PROCESS_APPKEY); nothing else
    # native. In-place edits write through the handle they read with, after a final-path check.
    ah = re.search(r"\$script:FettleAppHiveSource = @'\r?\n(.*?)\r?\n'@", raw, re.S)
    if not ah:
        errors.append('the app hive C# source ($script:FettleAppHiveSource) is missing')
    else:
        ah_code = ah.group(1)
        if re.findall(r'EntryPoint\s*=\s*"(\w+)"|extern\s+\w+\s+(\w+)\(', ah_code) != [('RegLoadAppKeyW', ''), ('', 'RegLoadAppKey')]:
            errors.append('the app hive helper may import RegLoadAppKeyW and nothing else')
        if 'ProcessAppKey = 1' not in ah_code or 'ProcessAppKey, 0)' not in ah_code:
            errors.append('the app hive helper must load hives with REG_PROCESS_APPKEY, so no other process can load them meanwhile')
        out = os.path.join(EXTRACT_DIR, 'AppHive.cs')
        os.makedirs(os.path.dirname(out), exist_ok=True)
        with open(out, 'w', encoding='utf-8') as fh:
            fh.write(ah_code.replace('\r\n', '\n') + '\n')
        notes.append(f'app hive C# source extracted to {os.path.normpath(out)}')
    af = fn_body('Invoke-FettleAppFile')
    if 'FileShare]::None' not in af or af.find('Test-FettleAppFileHandle') < 0 or not (
            0 <= af.find('Test-FettleAppFileHandle') < af.find('New-FettleAppFileBackup') < af.find('Write-FettleStreamBytes $fs $r.Bytes')):
        errors.append('F7: Invoke-FettleAppFile must hold the file alone, check its final path, back it up and journal it before it writes')
    # F6: elevated writes into folders whose names sit in your profile go to folders created protected and
    # held open, or are checked through a handle after they are written.
    if 'New-FettleProtectedDir $Ctx $base' not in fn_body('Initialize-FettleRunDir'):
        errors.append('F6: Initialize-FettleRunDir must create an elevated run folder with New-FettleProtectedDir')
    if 'New-FettleProtectedDir' not in fn_body('New-FettleBugReport'):
        errors.append('F6: New-FettleBugReport must create an elevated report folder with New-FettleProtectedDir')
    for fn_name in ('Save-FettleCrashLog', 'Save-FettleSelfTestLog'):
        body = fn_body(fn_name)
        if 'Write-FettleOwnText' not in body or re.search(r'\[IO\.File\]::(WriteAll|AppendAll)', body):
            errors.append(f'F6: {fn_name} must write through Write-FettleOwnText, not by path')
    # L1-L4 (1.5, files in use): who may be closed, after asking, never from the wrong place; queued deletes only
    # elevated and only where nobody but administrators can change the path; nothing reopened from an elevated run.
    for call, allowed in (('[Fettle.Locks]::Prepare(', {'close-fettlelockholders'}),
                          ('[Fettle.Locks]::BeginShutdown(', {'close-fettlelockholders'}),
                          ('[Fettle.SafeFs]::QueueDeleteAtRestart(', {'add-fettlerestartdeletes', 'invoke-fettleselftest'})):
        for m_ in re.finditer(re.escape(call), flat):
            fn = owner(m_.start())
            if fn not in allowed:
                errors.append(f'line {flat.count(chr(10), 0, m_.start()) + 1}: L1: {call[:-1]} is called from {fn or "top-level code"}')
    ch = fn_body('Close-FettleLockHolders')
    at_prep = ch.find('[Fettle.Locks]::Prepare(')
    if not (0 <= ch.find('Get-FettleHolderVerdict') < at_prep) or '[Fettle.Locks]::Prepare([int[]]@($closable' not in ch:
        errors.append('L1: Close-FettleLockHolders must pass only the holders Get-FettleHolderVerdict cleared ($closable) to Prepare')
    if not (0 <= ch.find('$Ctx.OnConfirmClose') < at_prep):
        errors.append('L1: Close-FettleLockHolders must ask the window ($Ctx.OnConfirmClose) before it closes anything')
    if '$lineage -notcontains [Diagnostics.Process]::GetCurrentProcess().Id' not in ch:
        errors.append("L1: Close-FettleLockHolders must stop when it cannot list Fettle's own processes")
    hv = fn_body('Get-FettleHolderVerdict')
    if "if ($type -ne 1 -and $type -ne 2) { return 'unknown-type' }" not in hv:
        errors.append('L1: Get-FettleHolderVerdict may clear only Restart Manager types 1 and 2 (programs with windows)')
    rd = fn_body('Add-FettleRestartDeletes')
    at_q = rd.find('[Fettle.SafeFs]::QueueDeleteAtRestart(')
    gate = re.search(r'if \(Test-FettleUserWritablePath \$Ctx [^\n]*\{[^\n]*continue \}', rd)
    if not (0 <= rd.find('if (-not $Ctx.IsAdmin)') < at_q) or not gate or gate.start() > at_q:
        errors.append('L2: Add-FettleRestartDeletes must refuse without elevation, and skip every file Test-FettleUserWritablePath finds writable, before it queues anything')
    cs1 = fn_body('Complete-FettleLockSession')
    if '$restart = -not $Ctx.IsAdmin' not in cs1 or '[Fettle.Locks]::Finish([int]$Entry.Session, $restart)' not in cs1:
        errors.append('L3: Complete-FettleLockSession must not reopen programs from an elevated Fettle')
    for m_ in re.finditer(r'\[Fettle\.Locks\]::Finish\(([^)]*)\)', flat):
        if not m_.group(1).rstrip().endswith(('$false', '$restart')):
            errors.append(f'line {flat.count(chr(10), 0, m_.start()) + 1}: L3: [Fettle.Locks]::Finish may reopen programs only through $restart')
    if not re.search(r'if \(-not \$Analyze -and [^\n]*\) \{ (\$null = )?Invoke-FettleLockedFiles \$Ctx \$Item \$stats \}', fn_body('Invoke-FettleItem')):
        errors.append('L4: Invoke-FettleItem must deal with files in use only when it is not analyzing')
    # The block may do more, such as saving the journal (1.14.1), but this call must be its own statement in it: a
    # finally at the function's own level, up to the brace that closes it.
    if not re.search(r'\n    \} finally \{(?:(?!\n    \}).)*\n        (\$null = )?Complete-FettleLockSessions \$Ctx\r?\n    \}', fn_body('Invoke-FettleRun'), re.S):
        errors.append('L3: Invoke-FettleRun must reopen closed programs in a finally block')
    # S1-S2 (1.5.1, command-line selectors): -Category splits only on a comma with no space after it, so names such as
    # 'Logs, dumps & diagnostics' stay whole; an -Exclude pattern that matches nothing stops -Analyze and -Run before
    # anything runs, because the item it was meant to protect would otherwise run.
    raw_n = raw.replace('\r\n', '\n')
    entry_at = raw_n.find('#region Entry point')
    entry = raw_n[entry_at:] if entry_at >= 0 else ''
    for line_ in ('$Include = @(Split-FettleCliList $Include)', '$Exclude = @(Split-FettleCliList $Exclude)',
                  '$Category = @(Split-FettleCliList $Category -Category)'):
        if line_ not in entry:
            errors.append(f'S1: the entry point must split the selectors with Split-FettleCliList ({line_})')
    if re.search(r"\$(Include|Exclude|Category) = @\(\$\1 \| ForEach-Object \{ \$_ -split", entry):
        errors.append('S1: the entry point splits a selector on every comma; use Split-FettleCliList')
    if r"$rx = if ($Category) { ',(?!\s)' } else { ',' }" not in fn_body('Split-FettleCliList'):
        errors.append("S1: Split-FettleCliList must split a category value only on a comma with no whitespace after it (',(?!\\s)')")
    ar_at = entry.find('# --- Analyze / Run')
    run_at = entry.find('Invoke-FettleRun -Ctx', ar_at)
    ar = entry[ar_at:run_at] if 0 <= ar_at < run_at else ''
    if ('$unmatched = Get-FettleUnmatchedSelectors $catalog $Category $Include $Exclude' not in ar
            or '$blocked = @($unmatched | Where-Object { $_.Blocking })' not in ar
            or not re.search(r'if \(\$blocked\.Count\) \{ Exit-Fettle 2 ', ar)):
        errors.append('S2: -Analyze and -Run must stop (Exit-Fettle 2) before anything runs when an -Exclude pattern matches no item')
    us = fn_body('Get-FettleUnmatchedSelectors')
    if ("$dyn = ($set[0] -ne 'Category') -and (Test-FettleDynamicPattern $pat)" not in us
            or "Blocking = ($set[0] -eq 'Exclude' -and -not $dyn)" not in us
            or re.search(r'if \((\$dyn|[^\n]*Test-FettleDynamicPattern[^\n]*)\) \{ continue \}', us)):
        errors.append('S2: Get-FettleUnmatchedSelectors must report every unmatched pattern, block on each -Exclude, and let only start-up item patterns outside -Category warn instead')
    # P1 (1.5.3, found on the first run on Windows): @() over a List[object] wrapped in a PSObject throws "Argument
    # types do not match" in Windows PowerShell 5.1.26100 and PowerShell 7.7; it stopped 1.5.2's -SelfTest and -Analyze,
    # and nothing that reads the file without running it could have seen it. New-Object always wraps. These forms are
    # refused (REFERENCE.md 9.10):
    #   - New-Object for a List[object], in any spelling of -TypeName or the type, and New-Object of a type held in a
    #     variable or splatted, which cannot be checked;
    #   - a [psobject] cast or [psobject]-typed parameter, and [psobject]::AsPSObject;
    #   - Write-Output (or echo) with any abbreviation of -NoEnumerate;
    #   - a variable piped as one object with the unary comma (,$list | ...).
    # Not refused, so left to review: $hash.Values | ... over a dictionary of lists, ValueFromPipeline parameters,
    # Add-Member -InputObject $list -PassThru. Only code is read: comments, strings, here-strings and the help block
    # are blanked in flat, which lines up with raw character for character.
    p1_list = re.compile(r"(?i)^New-Object\b[^;|]*?Collections\.Generic\.List(`1)?\[\[?(System\.)?Object\](?!\]::)")

    def logical_line(pos):
        # The text from pos to the end of its line in raw, with backtick line continuations joined.
        parts = []
        while True:
            nl = raw.find('\n', pos)
            part = raw[pos:nl if nl >= 0 else len(raw)].rstrip('\r')
            if part.endswith('`') and nl >= 0:
                parts.append(part[:-1] + ' ')
                pos = nl + 1
                continue
            parts.append(part)
            return ''.join(parts)

    def p1(pos, what):
        errors.append(f'line {flat.count(chr(10), 0, pos) + 1}: P1: {what}; @() over a wrapped List[object] throws in PowerShell 5.1.26100 and 7.7')
    for m in re.finditer(r'(?i)(?<![\w-])New-Object\b', flat):
        seg = logical_line(m.start())
        if re.match(r'(?i)New-Object\s+[@$]', seg):
            p1(m.start(), 'New-Object of a type in a variable or splatted cannot be checked; name the type')
        elif p1_list.search(seg):
            p1(m.start(), 'make a List[object] with [System.Collections.Generic.List[object]]::new(), not New-Object, which wraps it in a PSObject')
    for m in re.finditer(r'(?i)\[psobject\](\s*[$(]|::AsPSObject\b)', flat):
        p1(m.start(), 'a [psobject] cast or parameter wraps a list in a PSObject')
    for m in re.finditer(r'(?i)(?<![\w-])(Write-Output|echo)\b[^\n|;]*?\s-N\w*', flat):
        p1(m.start(), 'Write-Output -NoEnumerate wraps a list in a PSObject')
    for m in re.finditer(r'(?im)(^|[=({;|]|\breturn)\s*,\s*\$[\w:]+(\.\w+)*\s*\|', flat):
        p1(m.start(), 'a list piped as one object (,$list | ...) reaches the next command wrapped in a PSObject; pipe $list.ToArray() or loop with foreach')
    # P6 (1.13.2): searching text for a string, without saying how, follows the PC's culture. Under Thai settings PowerShell
    # 7 ignores punctuation then: 'HKLM\\SOFTWARE'.IndexOf('\\') is 0. A [char], or a StringComparison, does not.
    for m in re.finditer(r'\.(IndexOf|LastIndexOf|StartsWith|EndsWith)\(', flat[:raw.find('#region Self-test --')]):
        if raw[m.end()] == "'" and not re.match(r"'[^'\n]*'\s*,[^\n]*?(StringComparison|\$oic\b)", raw[m.end():m.end() + 200]):
            errors.append(f'line {flat.count(chr(10), 0, m.start()) + 1}: P6: {m.group(1)} of a string follows the PC\'s culture; '
                          'give it a [char] or a [StringComparison]')
    # P5 (1.12.0): two or more typed catches on one try. In Windows PowerShell 5.1.26100, once a function has run 100 times,
    # an exception that fits none of them goes into the last one instead of the plain catch or the caller. One catch that
    # names several types works, and so does a plain catch that looks at the type (REFERENCE.md 9.21).
    for m in re.finditer(r'(?i)(?<![\w-])catch\s*\[[^{]*\{', flat):
        depth, i = 1, m.end()
        while i < len(flat) and depth:
            depth += {'{': 1, '}': -1}.get(flat[i], 0)
            i += 1
        if re.match(r'(?i)\s*catch\s*\[', flat[i:i + 400]):
            errors.append(f'line {flat.count(chr(10), 0, m.start()) + 1}: P5: a second typed catch follows this one; '
                          'Windows PowerShell 5.1 can send any other exception into the last of them')
    # P2 (1.5.3): -Analyze starts no program. In 1.5.2 the WMI repository handler ran winmgmt /verifyrepository, for up
    # to 15 minutes, before it looked at $Analyze. Every catalog handler must use $Analyze, after its param() block,
    # before its first Invoke-FettleProcess, Invoke-FettleCommand, Start-Process, [Diagnostics.Process]::Start or call
    # through a variable (& $tool).
    p2_proc = re.compile(r'(?i)(?<![\w-])(Invoke-FettleProcess|Invoke-FettleCommand|Start-Process)\b|Process\]::Start\b|(?<![\w-])&\s*\$')
    for m in re.finditer(r'(?im)^function (Invoke-FettleHandler_\w+)', flat):
        ob = flat.find('{', m.end())
        depth, end = 0, len(flat)
        for j in range(ob, len(flat)):
            if flat[j] == '{':
                depth += 1
            elif flat[j] == '}':
                depth -= 1
                if depth == 0:
                    end = j
                    break
        start = ob + 1
        pm = re.match(r'(?i)\s*param\s*\(', flat[start:end])
        if pm:
            depth = 0
            for j in range(start + pm.end() - 1, end):
                if flat[j] == '(':
                    depth += 1
                elif flat[j] == ')':
                    depth -= 1
                    if depth == 0:
                        start = j + 1
                        break
        body = flat[start:end]
        a, p = re.search(r'(?i)\$Analyze\b', body), p2_proc.search(body)
        if p and (not a or p.start() < a.start()):
            errors.append(f'line {flat.count(chr(10), 0, start + p.start()) + 1}: P2: {m.group(1)} starts a program before it checks $Analyze; -Analyze must start no program')
    # P3 (1.8.1): a script parameter is never reassigned through $script:. The parameter's variable lives in script
    # scope and keeps its type: from 1.5.2 to 1.8.0 the window stored its state in $script:Gui, which is the [switch]
    # -Gui, so the window failed with a cast error before it ever opened. PowerShell names ignore case.
    pm = re.search(r'\[CmdletBinding\(\)\]\s*param\((.*?)\n\)', raw, re.S)
    script_params = sorted(set(re.findall(r'\$(\w+)', pm.group(1)))) if pm else []
    if script_params:
        for m in re.finditer(r'(?i)\$script:(' + '|'.join(script_params) + r')\b\s*(?:[-+*/%]?=)(?!=)', flat):
            errors.append(f'line {flat.count(chr(10), 0, m.start()) + 1}: P3: $script:{m.group(1)} is the script parameter -{m.group(1)}; '
                          'assigning it something else fails its type, so use another name')
    # P4 (1.8.2): a checkbox acts on Checked and Unchecked, not Click. A UI Automation Toggle, a screen reader's
    # default action, raises Checked and Unchecked only, so a box that listens to Click changes and does nothing.
    # Checkboxes: the XAML's CheckBox names, variables given a new Windows.Controls.CheckBox, and variables named cb...
    # or chk...
    chk_names = {n.lower() for n in re.findall(r'<CheckBox\s+x:Name="(\w+)"', raw)}
    chk_vars = {n.lower() for n in re.findall(r'(?i)\$(\w+)\s*=\s*New-Object\s+(?:System\.)?Windows\.Controls\.CheckBox\b', flat)}
    for m in re.finditer(r'(?i)\$([\w:.]+?)\.Add_Click\s*\(', flat):
        recv = m.group(1)
        last = recv.split('.')[-1].lower()
        var = recv.split('.')[0].split(':')[-1].lower()
        if ('.' in recv and last in chk_names) or ('.' not in recv and (var in chk_vars or re.match(r'(cb|chk)', var))):
            errors.append(f'line {flat.count(chr(10), 0, m.start()) + 1}: P4: ${recv} is a CheckBox; handle Checked and Unchecked, '
                          'not Click, or a UI Automation toggle changes the box and nothing else')
    # N1 (1.9.0): the only network request Fettle makes is the winapp2.ini download Settings asks for: over HTTPS,
    # from the winapp2 project, in Save-FettleWinapp2Download and nowhere else.
    um = re.search(r"\$script:FettleWinapp2Url = '([^']*)'", raw)
    if not um or not um.group(1).startswith('https://raw.githubusercontent.com/MoscaDotTo/Winapp2/'):
        errors.append('N1: $script:FettleWinapp2Url must be an https:// address of the winapp2 project on GitHub')
    net_api = re.compile(r'(?i)(?:\bNet\.WebClient|\bInvoke-WebRequest|\bInvoke-RestMethod|\bHttpClient|\bWebRequest|\bStart-BitsTransfer'
                         r'|\bDownload(?:File|String|Data)\w*|\bNet\.Sockets|\bTcpClient|\bUdpClient|\biwr\b|\birm\b)')
    dl = re.search(r'(?ms)^function Save-FettleWinapp2Download\b.*?^\}', flat)
    dl_span = (dl.start(), dl.end()) if dl else (-1, -1)
    if not dl:
        errors.append('N1: Save-FettleWinapp2Download not found')
    for m in net_api.finditer(flat):
        if not dl_span[0] <= m.start() < dl_span[1]:
            errors.append(f'line {flat.count(chr(10), 0, m.start()) + 1}: N1: {m.group(0)} outside Save-FettleWinapp2Download; '
                          'Fettle makes no network request but the winapp2.ini download Settings asks for')
    sm = re.search(r"\$script:FettleSafeFsSource = @'\r?\n(.*?)\r?\n'@", raw, re.S)
    if not sm:
        errors.append('SafeFs C# source here-string not found')
    else:
        hm_ = re.search(r'public static SafeFileHandle Hold\(string path\)\s*\{(.*?)\n        \}', sm.group(1), re.S)
        hold = hm_.group(1) if hm_ else ''
        # An open with only attribute rights takes no part in sharing checks, so it would not stop a rename.
        if 'FILE_LIST_DIRECTORY' not in hold or 'FILE_SHARE_ALL' in hold or 'FILE_SHARE_READ_WRITE' not in hold:
            errors.append('F6: SafeFs.Hold must open with FILE_LIST_DIRECTORY and share read and write only, or the hold does not stop renames')
        if 'FILE_FLAG_OPEN_REPARSE_POINT' in hold:
            errors.append('F6: SafeFs.Hold must follow links, so the final path shows where the folder really is')
        # L1-L3 (1.5, files in use): Restart Manager is asked to close only processes Fettle registered itself, never
        # forced, and a delete is queued for the next restart only after the path is checked through a handle.
        cs_src = sm.group(1).replace('\r\n', '\n')

        def cs_method(sig):
            """The source of one method of the embedded SafeFs C#, found by its signature (empty when
            missing)."""
            m_ = re.search(re.escape(sig) + r'.*?\n        \}\n', cs_src, re.S)
            return m_.group(0) if m_ else ''
        calls = re.findall(r'(?<!extern int )\bRmShutdown\(([^)]*)\)', re.sub(r'//[^\n]*', '', cs_src))
        if calls != ['s, 0, IntPtr.Zero']:
            errors.append(f'L1: RmShutdown must be called once, as RmShutdown(s, 0, IntPtr.Zero): flags 0, never RmForceShutdown (found {calls})')
        cs_code = re.sub(r'//[^\n]*', '', cs_src)
        if re.search(r'RmForceShutdown|RmShutdownOnlyRegistered|TerminateProcess|DuplicateHandle|NtClose|DUPLICATE_CLOSE_SOURCE', cs_code):
            errors.append('L1: the C# source must not force programs closed or close handles in other processes')
        regs = re.findall(r'(?<!extern int )\bRmRegisterResources\(([^;]*)\);', cs_code)
        want_regs = ['session, (uint)files.Length, files, 0, null, 0, null', 'session, 0, null, (uint)apps.Length, apps, 0, null']
        if sorted(regs) != sorted(want_regs):
            errors.append(f'L1: RmRegisterResources must register files only in Query and processes only in Prepare, never services (found {regs})')
        prep = cs_method('public static LockResult Prepare(')
        if 'RmRegisterResources(session, 0, null, (uint)apps.Length, apps, 0, null)' not in prep:
            errors.append('L1: Locks.Prepare must register the processes it was given and nothing else')
        qd = cs_method('public static int QueueDeleteAtRestart(')
        mv = qd.find('MoveFileEx(')
        if mv < 0 or not (0 <= qd.find('return Redirected;') < mv) or not (0 <= qd.find('return ReparsePoint;') < mv):
            errors.append('L2: SafeFs.QueueDeleteAtRestart must check the final path and refuse links before it calls MoveFileEx')
        if len(re.findall(r'(?<!extern bool )\bMoveFileEx\(', cs_code)) != 1 or 'MoveFileEx(ToNative(want), null, MOVEFILE_DELAY_UNTIL_REBOOT)' not in qd:
            errors.append('L2: MoveFileEx may only be called from QueueDeleteAtRestart, to delete (no new name) at the next restart')
        out = os.path.join(EXTRACT_DIR, 'SafeFs.embedded.cs')
        os.makedirs(os.path.dirname(out), exist_ok=True)
        with open(out, 'w', encoding='utf-8') as fh:
            fh.write(sm.group(1).replace('\r\n', '\n') + '\n')
        notes.append(f'SafeFs C# source extracted to {os.path.normpath(out)}')

    engine_at = raw.find('#region Engine')
    head = raw[:engine_at] if engine_at > 0 else ''
    if not re.search(r'\$hostBuild -lt 7601', head) or not re.search(r'\$hostBuild -eq 9200', head):
        errors.append('host floor check (build 7601 or later, not 9200) is missing above the engine region')
    if hm:
        hc = re.search(r'(\d+) items in (\d+) categories', hm.group(1))
        cat_doc = data_vars.get('catalog')
        if not hc:
            errors.append('help DESCRIPTION does not state "<n> items in <m> categories"')
        elif cat_doc and (int(hc.group(1)), int(hc.group(2))) != (len(cat_doc['items']), len(cat_doc['categories'])):
            errors.append(f'help says {hc.group(1)} items in {hc.group(2)} categories; the catalog has {len(cat_doc["items"])} in {len(cat_doc["categories"])}')

    # catalog cross-checks
    cat = data_vars.get('catalog') or {'items': []}
    handlers = sorted({a['name'] for it in cat['items'] for a in it['actions'] if a['type'] == 'handler'})
    for h in handlers:
        if f'invoke-fettlehandler_{h.lower()}' not in defined:
            errors.append(f'catalog handler {h} has no Invoke-FettleHandler_{h}')
    hl = re.search(r"\$script:FettleHandlerNames\s*=\s*@\((.*?)\)", raw, re.S)
    allow = set(re.findall(r"'(\w+)'", hl.group(1))) if hl else set()
    for h in handlers:
        if h not in allow:
            errors.append(f'catalog handler {h} missing from $script:FettleHandlerNames')
    # the dispatcher is the action-type switch inside Invoke-FettleItem, not the first switch in the file
    fi = re.search(r'(?m)^function Invoke-FettleItem\b(.*?)^}', raw, re.S)
    sw = re.search(r"switch \(\$a\.type\) \{(.*?)default \{ throw \"unknown action type", fi.group(1) if fi else '', re.S)
    handled = set(re.findall(r"'(\w+)' \{", sw.group(1))) if sw else set()
    types = {a['type'] for it in cat['items'] for a in it['actions']}
    for t in sorted(types | {'startup'}):
        if t not in handled:
            errors.append(f'action type {t} not handled in Invoke-FettleItem')

    # GUI XAML: the main window, Settings and About, each as Get-FettleWindowXaml composes it (the styles and the frame
    # of Fettle's own title bar put in at three markers). Names inside styles and templates, and those of the title
    # bar, which Connect-FettleChrome looks up, are not the window's own.
    def here(name):
        m = re.search(r"\$script:" + name + r" = @'\r?\n(.*?)\r?\n'@", raw, re.S)
        return m.group(1) if m else None

    def name_list(name):
        m = re.search(r"\$script:" + name + r" = @\((.*?)\)", raw, re.S)
        return set(re.findall(r"'(\w+)'", m.group(1))) if m else None

    def own_names(el, out):
        tag = el.tag.rsplit('}', 1)[-1]
        if tag in ('Style', 'ControlTemplate', 'DataTemplate') or tag.endswith('.Resources'):
            return
        for k, v in el.attrib.items():
            if k.endswith('}Name') or k == 'Name':
                out.add(v)
        for child in el:
            own_names(child, out)

    frame = {k: here(k) for k in ('FettleStyles', 'FettleChromeHead', 'FettleChromeTail')}
    for k, v in frame.items():
        if v is None:
            errors.append(f'GUI here-string ${k} not found')
    chrome_names = set(re.findall(r'x:Name="(\w+)"', frame['FettleChromeHead'] or ''))
    names = set()
    windows = (('main window', 'FettleXaml', 'FettleUiNames', 'GUI element {w} is looked up but not named in the XAML',
                'XAML names {w} but the script never looks it up'),
               ('Settings', 'FettleSettingsXaml', 'FettleSettingsNames', 'Settings element {w} is looked up but not named in its XAML',
                'Settings XAML names {w} but the script never looks it up'),
               ('About', 'FettleAboutXaml', 'FettleAboutNames', 'About element {w} is looked up but not named in its XAML',
                'About XAML names {w} but the script never looks it up'))
    for label, xaml_var, names_var, missing_msg, unused_msg in windows:
        xaml = here(xaml_var)
        wanted = name_list(names_var)
        if xaml is None or wanted is None:
            errors.append(f'GUI {label}: ${xaml_var} or ${names_var} not found')
            continue
        marks = ('<!--FE-STYLES-->', '<!--FE-FRAME-HEAD-->', '<!--FE-FRAME-TAIL-->')
        lacking = [m for m in marks if m not in xaml]
        if lacking:
            errors.append(f'GUI {label}: the window definition lacks {", ".join(lacking)}')
            continue
        composed = xaml.replace(marks[0], frame['FettleStyles'] or '').replace(marks[1], frame['FettleChromeHead'] or '') \
            .replace(marks[2], frame['FettleChromeTail'] or '')
        found = set()
        try:
            own_names(ET.fromstring(composed), found)
        except ET.ParseError as e:
            errors.append(f'GUI {label} XAML does not parse: {e}')
        found -= chrome_names
        names |= found
        for w in sorted(wanted - found):
            errors.append(missing_msg.format(w=w))
        for w in sorted(found - wanted):
            notes.append(unused_msg.format(w=w))

    # Themes (dev/theme_check.py) and the logo (dev/logo.py)
    for f in theme_check.check(raw)[0]:
        errors.append('theme: ' + f)
    lp, li = logo.PATH_RE.search(raw), logo.ICO_RE.search(raw)
    if not lp or not li:
        errors.append('logo: the $script:FettleLogoPath or $script:FettleLogoIco line is missing')
    elif (lp.group(1), li.group(1)) != logo.outputs():
        errors.append('logo: $script:FettleLogoPath or $script:FettleLogoIco is not what dev/logo.py draws: run python -I dev/logo.py --write')

    # C# source for the compile test
    cs = re.search(r"\$script:FettleCredSource = @'\r?\n(.*?)\r?\n'@", raw, re.S)
    if cs:
        out = os.path.join(EXTRACT_DIR, 'Cred.cs')
        os.makedirs(os.path.dirname(out), exist_ok=True)
        with open(out, 'w', encoding='utf-8') as fh:
            fh.write(cs.group(1))
        notes.append(f'C# source extracted to {os.path.normpath(out)}')

    lines = sum(src.count('\n') + 1 for src, _ in sources.values())
    print(f'checked {FILES[0]}: {lines} lines, {len(defined)} functions, {len(handlers)} catalog handlers, '
          f'{len(types)} action types, {len(names)} XAML names, {len(documented) if hm else 0} documented parameters, '
          f'{guarded_calls} version-specific cmdlet calls in wrappers, embedded data {", ".join(sorted(data_vars))}')
    for n_ in notes:
        print('NOTE ', n_)
    for e in errors:
        print('ERROR', e)
    print(f'{len(errors)} error(s)')
    return 1 if errors else 0


if __name__ == '__main__':
    sys.exit(main())
