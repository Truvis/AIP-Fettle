#!/usr/bin/env python3
"""Whole-program audit of Fettle.ps1 without PowerShell. Stdlib only (plus ps_tokens.py beside it).

    python3 -I dev/ps_audit.py [Fettle.ps1] [--json out.json]

Builds an inventory (functions, their parameters and callers, switches, GUI names, action types) and runs
checks that a lexer can do soundly:
  calls      every call to a function defined in the file binds: named parameters exist, switch parameters
             are not followed by a value (which would bind positionally), positional arguments fit, and no
             argument falls into $args of a simple function
  format     literal -f format strings are well formed and have no placeholder beyond their arguments
  regex      literal patterns given to -match, -replace, -split, [regex] and Select-String, and the patterns in
             the embedded known issues and catalog, are collected for a .NET compile check (--json, then
             dev/dotnet/RegexCheck.cs)
  leaks      statements that write to the output stream inside functions whose output is used
  loops      return, break and continue inside ForEach-Object and Where-Object script blocks
  paths      file system cmdlets given a computed path through -Path (wildcards) instead of -LiteralPath
  strings    "$name:" in expandable strings, which PowerShell reads as a drive-qualified variable
Findings are printed as 'CHECK line: message'. Exit 1 when any check reports an error.
"""
import json
import os
import re
import sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import embed  # noqa: E402
from ps_tokens import tokenize  # noqa: E402

KEYWORDS = {'if', 'elseif', 'else', 'foreach', 'for', 'while', 'do', 'until', 'switch', 'try', 'catch', 'finally', 'return',
            'throw', 'break', 'continue', 'function', 'param', 'begin', 'process', 'end', 'trap', 'exit', 'in', 'filter',
            'data', 'dynamicparam', 'class', 'enum', 'using'}
OPEN = {'(': ')', '@(': ')', '$(': ')', '{': '}', '@{': '}', '[': ']'}
CLOSE = {')', '}', ']'}
ASSIGN = {'=', '+=', '-=', '*=', '/=', '%='}


def sig(toks, i):
    """Index of the next token that is not a comment, from i."""
    while i < len(toks) and toks[i].kind == 'comment':
        i += 1
    return i


def match_close(toks, i):
    """toks[i] opens a bracket: index of its closer."""
    depth = 0
    for j in range(i, len(toks)):
        t = toks[j]
        if t.kind == 'punct' and t.text in OPEN:
            depth += 1
        elif t.kind == 'punct' and t.text in CLOSE:
            depth -= 1
            if depth == 0:
                return j
    return len(toks) - 1


class Param:
    """One declared parameter: name, type, default, whether it is a switch, mandatory, and its position."""
    def __init__(self, name, ptype, default, switch, mandatory, position):
        """Stores the fields as given."""
        self.name, self.type, self.default, self.switch, self.mandatory, self.position = name, ptype, default, switch, mandatory, position


class Func:
    """One function: name, line, parameters, body token range, whether it is advanced, its token span, and
    the names of the functions that call it."""
    def __init__(self, name, line, params, body, advanced, start, end):
        """Stores the fields as given; callers starts empty."""
        self.name, self.line, self.params, self.body, self.advanced, self.start, self.end = name, line, params, body, advanced, start, end
        self.callers = set()


def parse_params(toks, a, b):
    """Parameters between toks[a] '(' and toks[b] ')'."""
    params, advanced = [], False
    groups, cur, depth = [], [], 0
    for t in toks[a + 1:b]:
        if t.kind in ('comment', 'newline'):
            continue
        if t.kind == 'punct' and t.text in OPEN:
            depth += 1
        elif t.kind == 'punct' and t.text in CLOSE:
            depth -= 1
        if depth == 0 and t.kind == 'punct' and t.text == ',':
            groups.append(cur)
            cur = []
            continue
        cur.append(t)
    if cur:
        groups.append(cur)
    for pos, g in enumerate(groups):
        var = next((t for t in g if t.kind == 'variable'), None)
        if not var:
            continue
        before = ''.join(t.text for t in g[:g.index(var)]).lower()
        if 'parameter(' in before or 'cmdletbinding' in before:
            advanced = True
        types = re.findall(r'\[([a-z0-9_.\[\]]+?)\](?!\()', before)
        ptype = types[-1] if types else ''
        rest = g[g.index(var) + 1:]
        default = None
        if rest and rest[0].text == '=':
            default = ''.join(t.text for t in rest[1:])
        params.append(Param(var.text[1:], ptype, default, ptype == 'switch', 'mandatory' in before and '$false' not in before, pos))
    return params, advanced


def find_functions(toks):
    """Every function definition, by lower-case name: its parameters (from a parenthesized list
    or a param( ) block) and whether it is advanced (an attribute such as [CmdletBinding()]
    before param, or [Parameter()] on a parameter)."""
    funcs = {}
    i = 0
    while i < len(toks):
        t = toks[i]
        if t.kind == 'word' and t.text.lower() == 'function':
            j = sig(toks, i + 1)
            name_tok = toks[j]
            k = sig(toks, j + 1)
            params, advanced = [], False
            if toks[k].text == '(':
                close = match_close(toks, k)
                params, advanced = parse_params(toks, k, close)
                k = sig(toks, close + 1)
                while toks[k].kind == 'newline':
                    k += 1
            if toks[k].text != '{':
                i += 1
                continue
            body_end = match_close(toks, k)
            # param( ) block as the first statement, after attributes such as [CmdletBinding()]
            m = k + 1
            while m < body_end and (toks[m].kind in ('newline', 'comment') or toks[m].text == '['):
                if toks[m].text == '[':
                    advanced = True
                    m = match_close(toks, m) + 1
                else:
                    m += 1
            if m < body_end and toks[m].kind == 'word' and toks[m].text.lower() == 'param':
                p = sig(toks, m + 1)
                if toks[p].text == '(':
                    close = match_close(toks, p)
                    params, adv2 = parse_params(toks, p, close)
                    advanced = advanced or adv2
            funcs[name_tok.text.lower()] = Func(name_tok.text, name_tok.line, params, (k, body_end), advanced, i, body_end)
            i = k + 1
            continue
        i += 1
    return funcs


def owner_of(funcs_sorted, idx):
    """The innermost function whose body holds token index idx."""
    best = None
    for f in funcs_sorted:
        if f.body[0] < idx < f.body[1]:
            if best is None or f.body[0] > best.body[0]:
                best = f
    return best


_PARENT = {}


def compute_parents(toks):
    """For each token index, the index of the innermost open bracket around it (or -1)."""
    stack = []
    _PARENT.clear()
    _PARENT['toks'] = toks
    par = [-1] * len(toks)
    for i, t in enumerate(toks):
        par[i] = stack[-1] if stack else -1
        if t.kind == 'punct' and t.text in OPEN:
            stack.append(i)
        elif t.kind == 'punct' and t.text in CLOSE and stack:
            stack.pop()
    _PARENT['par'] = par
    return par


def in_hashtable_key(toks, i):
    """True when token i sits directly inside an @{ } literal (a key, not a command)."""
    par = _PARENT.get('par') if _PARENT.get('toks') is toks else None
    if par is None:
        return False
    o = par[i]
    return o >= 0 and toks[o].text == '@{'


def command_position(toks, i):
    """True when toks[i] stands where PowerShell reads a command name."""
    j = i - 1
    while j >= 0 and toks[j].kind == 'comment':
        j -= 1
    if j < 0:
        return True
    p = toks[j]
    if p.kind == 'newline' or (p.kind == 'punct' and p.text in (';', '@{')):
        return not in_hashtable_key(toks, i)
    if p.kind == 'punct' and p.text == ')':
        # first statement after a script block's param( ) list
        par = _PARENT.get('par') if _PARENT.get('toks') is toks else None
        if par is not None:
            k = j - 1
            depth = 0
            while k >= 0:
                if toks[k].kind == 'punct' and toks[k].text in CLOSE:
                    depth += 1
                elif toks[k].kind == 'punct' and toks[k].text in OPEN:
                    if depth == 0:
                        break
                    depth -= 1
                k -= 1
            if k >= 1 and toks[k].text == '(' and toks[k - 1].kind == 'word' and toks[k - 1].text.lower() == 'param':
                return True
    if p.kind == 'punct':
        if p.text in ('|', '{', '(', '@(', '$(', '&&', '||') or p.text in ASSIGN:
            return True
        if p.text in ('&', '.') and toks[i].ws:
            return True
        return False
    if p.kind == 'word' and p.text.lower() in ('return', 'throw', 'else', 'try', 'finally', 'do', 'exit'):
        return True
    return False


def collect_args(toks, i):
    """Argument units of the command whose name is toks[i]: lists of tokens, joined by commas and brackets."""
    units, cur = [], []
    j = i + 1
    n = len(toks)
    while j < n:
        t = toks[j]
        if t.kind == 'comment':
            j += 1
            continue
        if t.kind == 'newline' or (t.kind == 'punct' and t.text in (';', '|', '&&', '||')):
            break
        if t.kind == 'punct' and t.text in CLOSE:
            break
        if t.kind == 'punct' and t.text in ('2>', '>>', '>'):
            break
        joined = cur and (not t.ws or cur[-1].text == ',' or t.text == ',')
        if cur and not joined:
            units.append(cur)
            cur = []
        if t.kind == 'punct' and t.text in OPEN:
            close = match_close(toks, j)
            cur.extend(toks[j:close + 1])
            j = close + 1
            continue
        cur.append(t)
        j += 1
    if cur:
        units.append(cur)
    return units, j


def unit_text(u):
    """The text of one argument unit, with the spaces between its tokens kept."""
    return ''.join(((' ' if (k and t.ws) else '') + t.text) for k, t in enumerate(u))


def check_call(f, units, line, report):
    """Checks one call of a Fettle function against its parameters: unknown or ambiguous names, a
    switch followed by $true or $false (which binds positionally), a parameter without a value,
    too many positional arguments and a missing mandatory parameter. Splatted calls are skipped."""
    if any(u[0].text == '@' and len(u) > 1 and u[1].kind == 'word' and not u[1].ws for u in units):
        return  # splatting: the binding is only known at run time
    params = f.params
    by_name = {p.name.lower(): p for p in params}
    bound = set()
    positional = []
    k = 0
    while k < len(units):
        u = units[k]
        if len(u) >= 1 and u[0].kind == 'dash' and (len(u) == 1 or u[0].text.endswith(':')):
            raw = u[0].text[1:]
            attached = raw.endswith(':')
            name = raw.rstrip(':').lower()
            cands = [p for p in params if p.name.lower() == name] or [p for p in params if p.name.lower().startswith(name)]
            if len(cands) != 1:
                common = {'erroraction', 'warningaction', 'verbose', 'debug', 'errorvariable', 'outvariable', 'whatif', 'confirm',
                          'informationaction', 'warningvariable', 'outbuffer', 'pipelinevariable', 'informationvariable'}
                if f.advanced and name in common:
                    k += 1 if attached or name in ('verbose', 'debug', 'whatif', 'confirm') else 2
                    continue
                what = 'ambiguous' if cands else 'unknown'
                report('calls', line, f'{f.name}: {what} parameter -{raw.rstrip(":")} (simple functions put unknown ones in $args)')
                k += 1
                continue
            p = cands[0]
            bound.add(p.name.lower())
            if p.switch:
                if not attached and k + 1 < len(units) and units[k + 1][0].text.lower() in ('$true', '$false'):
                    report('calls', line, f'{f.name}: switch -{p.name} followed by {units[k + 1][0].text}, which binds as a positional argument (use -{p.name}:{units[k + 1][0].text})')
                k += 1
                continue
            if attached:
                k += 1
                continue
            if k + 1 >= len(units):
                report('calls', line, f'{f.name}: -{p.name} has no value')
                k += 1
                continue
            k += 2
            continue
        positional.append(u)
        k += 1
    free = [p for p in params if not p.switch and p.name.lower() not in bound]
    if len(positional) > len(free):
        extra = ', '.join(unit_text(u) for u in positional[len(free):])
        report('calls', line, f'{f.name}: {len(positional)} positional argument(s) for {len(free)} open parameter(s); extra: {extra[:120]}')
    for p in params:
        if p.mandatory and p.name.lower() not in bound and p not in free[:len(positional)]:
            report('calls', line, f'{f.name}: mandatory -{p.name} not given')


FORMAT_ITEM = re.compile(r'\{\{|\}\}|\{(\d+)(,\s*-?\d+)?(:[^{}]*)?\}|\{|\}')


def format_check(fmt):
    """(max index or -1, problem or None) for a .NET composite format string."""
    mx, problem = -1, None
    for m in FORMAT_ITEM.finditer(fmt):
        g = m.group(0)
        if g in ('{{', '}}'):
            continue
        if m.group(1) is None:
            problem = f'lone {g!r}'
            continue
        mx = max(mx, int(m.group(1)))
    return mx, problem


def sq_value(t):
    """The value of a quoted string with no variables or escapes, else None."""
    if t.kind == 'sq':
        return t.text[1:-1].replace("''", "'")
    if t.kind == 'dq' and '$' not in t.text and '`' not in t.text:
        return t.text[1:-1].replace('""', '"')
    return None


BINARY_STOP = {'+', '*', '/', '%', '..'}
DASH_OPS = {'-eq', '-ne', '-gt', '-ge', '-lt', '-le', '-like', '-notlike', '-match', '-notmatch', '-and', '-or', '-xor', '-replace',
            '-contains', '-notcontains', '-in', '-notin', '-is', '-isnot', '-as', '-band', '-bor', '-join', '-split', '-ceq', '-cne',
            '-cmatch', '-imatch', '-creplace', '-ireplace', '-clike', '-ilike', '-cnotmatch', '-inotmatch', '-shl', '-shr'}


def format_args(toks, j):
    """Arguments after the -f at toks[j]: (count or None when unknown, end index)."""
    count, depth, k, seen = 1, 0, j + 1, False
    single = None
    while k < len(toks):
        t = toks[k]
        if t.kind == 'comment':
            k += 1
            continue
        if t.kind == 'punct' and t.text in OPEN:
            k = match_close(toks, k) + 1
            seen = True
            continue
        if t.kind == 'punct' and t.text in CLOSE:
            break
        if t.kind == 'newline' or (t.kind == 'punct' and t.text in (';', '|')):
            if toks[k - 1].text == ',':
                k += 1
                continue
            break
        if t.kind == 'punct' and t.text == ',':
            count += 1
            k += 1
            continue
        if (t.kind == 'punct' and t.text in BINARY_STOP) or (t.kind == 'dash' and t.text.lower() in DASH_OPS) or \
                (t.kind == 'other' and t.text == '-' and t.ws):
            break
        if count == 1 and not seen:
            single = t
        seen = True
        k += 1
    if count == 1 and single is not None and single.kind == 'variable' and k == j + 2 + (1 if toks[j + 1].kind == 'comment' else 0):
        return None, k
    return count, k


def main():
    """Tokenizes the file, inventories its functions, checks every call, -f format string and regex
    literal, runs the output passes, prints the inventory and the findings, and with --json writes
    them (the .NET regex check reads that file)."""
    out_json = sys.argv[sys.argv.index('--json') + 1] if '--json' in sys.argv else None
    args = [a for i, a in enumerate(sys.argv[1:], 1) if not a.startswith('--') and sys.argv[i - 1] != '--json']
    ps1 = os.path.abspath(args[0] if args else embed.DEFAULT_PS1)
    with open(ps1, encoding='utf-8-sig', newline='') as fh:
        src = fh.read().replace('\r\n', '\n')
    toks, problems = tokenize(src)
    compute_parents(toks)
    findings = []

    def report(check, line, msg):
        """Records one finding: (check, line, message)."""
        findings.append((check, line, msg))

    for p in problems:
        report('tokens', int(p.split(':')[0]), p)
    funcs = find_functions(toks)
    fsorted = sorted(funcs.values(), key=lambda f: f.body[0])
    calls = defaultdict(int)

    # calls to functions defined in the file
    for i, t in enumerate(toks):
        if t.kind != 'word':
            continue
        f = funcs.get(t.text.lower())
        if not f or not command_position(toks, i):
            continue
        prev = toks[i - 1] if i else None
        if prev is not None and prev.kind == 'word' and prev.text.lower() == 'function':
            continue
        units, _ = collect_args(toks, i)
        check_call(f, units, t.line, report)
        calls[f.name.lower()] += 1
        o = owner_of(fsorted, i)
        f.callers.add(o.name if o else '(top level)')
        # calls inside $( ) of strings are not seen here; they are checked below

    # strings: "$name:" and calls inside $( )
    scopes = {'script', 'global', 'local', 'private', 'using', 'env', 'variable', 'function', 'alias', 'workflow'}
    for t in toks:
        if t.kind in ('dq', 'here-dq'):
            body = t.text
            for m in re.finditer(r'(?<!`)\$([A-Za-z_][A-Za-z0-9_]*):(?=[^A-Za-z0-9_{]|$)', body):
                if m.group(1).lower() not in scopes:
                    report('strings', t.line, f'"${m.group(1)}:" reads as a drive-qualified variable; write "${{{m.group(1)}}}:" or "$($' + m.group(1) + '):"')
            for a, b in (t.sub or []):
                sub_toks, _ = tokenize(src[a:b])
                for i2, st in enumerate(sub_toks):
                    f = funcs.get(st.text.lower()) if st.kind == 'word' else None
                    if f and command_position(sub_toks, i2):
                        units, _ = collect_args(sub_toks, i2)
                        check_call(f, units, t.line, report)
                        calls[f.name.lower()] += 1

    # -f format strings
    fmt_count = 0
    for i, t in enumerate(toks):
        if t.kind == 'dash' and t.text.lower() == '-f':
            j = i - 1
            while j >= 0 and toks[j].kind == 'comment':
                j -= 1
            lhs = toks[j]
            if lhs.kind not in ('sq', 'dq', 'here-sq', 'here-dq'):
                continue
            fmt = sq_value(lhs) if lhs.kind in ('sq', 'dq') else lhs.text[3:-3]
            if fmt is None:
                fmt = re.sub(r'\$\([^)]*\)|\$\{[^}]*\}|\$[A-Za-z_][A-Za-z0-9_:]*', 'X', lhs.text[1:-1])
            fmt_count += 1
            mx, problem = format_check(fmt)
            if problem:
                report('format', t.line, f'format string has a {problem}: {fmt[:80]!r}')
            n, _ = format_args(toks, i)
            if n is None and mx >= 1:
                report('format-review', t.line, f'format string uses {{{mx}}} and gets one variable, fine only if it holds an array: {fmt[:80]!r}')
            if n is not None and mx >= n:
                report('format', t.line, f'format string uses {{{mx}}} but gets {n} argument(s): {fmt[:80]!r}')

    # regex literals, for the .NET compile check
    regexes = []
    regex_ops = {'-match', '-notmatch', '-cmatch', '-imatch', '-cnotmatch', '-inotmatch', '-replace', '-creplace', '-ireplace', '-split', '-csplit', '-isplit'}
    for i, t in enumerate(toks):
        cand = None
        if t.kind == 'dash' and t.text.lower() in regex_ops:
            k = sig(toks, i + 1)
            if toks[k].text in ('(', '@('):
                k = sig(toks, k + 1)
            cand = toks[k]
        elif t.kind == 'word' and t.text.lower() in ('[regex]', 'regex') and i + 1 < len(toks):
            pass
        elif t.kind == 'dash' and t.text.lower() == '-pattern':
            cand = toks[sig(toks, i + 1)]
        if cand is not None:
            v = sq_value(cand)
            if v is not None:
                regexes.append({'line': t.line, 'op': t.text.lower(), 'pattern': v})
    for i, t in enumerate(toks):
        if t.kind == 'word' and t.text.lower() in ('regex', 'text.regularexpressions.regex', 'system.text.regularexpressions.regex') \
                and i and toks[i - 1].text == '[' and i + 2 < len(toks) and toks[i + 1].text == ']':
            k = i + 2
            if toks[k].text == '::':
                meth = toks[k + 1].text.lower()
                if meth in ('match', 'matches', 'ismatch', 'replace', 'split'):
                    close = match_close(toks, k + 2)
                    args_, depth, cur = [], 0, []
                    for x in toks[k + 3:close]:
                        if x.kind == 'punct' and x.text in OPEN:
                            depth += 1
                        elif x.kind == 'punct' and x.text in CLOSE:
                            depth -= 1
                        if depth == 0 and x.text == ',':
                            args_.append(cur)
                            cur = []
                            continue
                        if x.kind not in ('comment', 'newline'):
                            cur.append(x)
                    args_.append(cur)
                    if len(args_) >= 2 and len(args_[1]) == 1:
                        v = sq_value(args_[1][0])
                        if v is not None:
                            regexes.append({'line': t.line, 'op': '[regex]::' + meth, 'pattern': v})
            elif toks[k].kind in ('sq', 'dq') and not toks[k].ws:
                v = sq_value(toks[k])
                if v is not None:
                    regexes.append({'line': t.line, 'op': '[regex] cast', 'pattern': v})

    # return/break/continue directly inside ForEach-Object / Where-Object script blocks
    for i, t in enumerate(toks):
        if t.kind == 'word' and t.text.lower() in ('foreach-object', 'where-object', '%', '?', 'foreach', 'where') and command_position(toks, i):
            k = sig(toks, i + 1)
            if toks[k].text != '{':
                continue
            close = match_close(toks, k)
            depth_loops = []
            m = k + 1
            while m < close:
                x = toks[m]
                if x.kind == 'word' and x.text.lower() in ('foreach', 'for', 'while', 'do', 'switch') and not command_position(toks, m) is False:
                    # a nested loop: break/continue inside its body belong to it
                    n2 = sig(toks, m + 1)
                    if toks[n2].text == '(':
                        n2 = sig(toks, match_close(toks, n2) + 1)
                    while n2 < close and toks[n2].kind == 'newline':
                        n2 += 1
                    if toks[n2].text == '{':
                        m = match_close(toks, n2) + 1
                        continue
                if x.kind == 'punct' and x.text == '{' and toks[m - 1].kind != 'word':
                    pass
                if x.kind == 'word' and x.text.lower() in ('break', 'continue') and command_position(toks, m):
                    report('loops', x.line, f'{x.text} inside a {t.text} script block leaves the enclosing loop or script, not the block')
                if x.kind == 'word' and x.text.lower() == 'return' and command_position(toks, m):
                    report('loops-info', x.line, f'return inside a {t.text} script block only ends this item (like continue)')
                if x.kind == 'punct' and x.text in ('{',) and m > k + 1:
                    # a nested script block (e.g. another ForEach-Object) is examined on its own
                    pass
                m += 1

    # -Path given a computed path on file system cmdlets
    path_cmdlets = {'get-childitem', 'gci', 'dir', 'ls', 'get-item', 'gi', 'test-path', 'remove-item', 'rm', 'del', 'ri', 'copy-item',
                    'copy', 'cp', 'move-item', 'move', 'mv', 'rename-item', 'get-content', 'gc', 'cat', 'set-content', 'add-content',
                    'get-acl', 'set-acl', 'resolve-path', 'get-itemproperty', 'set-itemproperty', 'remove-itemproperty', 'clear-item',
                    'get-filehash', 'expand-archive', 'compress-archive', 'import-csv', 'export-csv', 'out-file', 'get-authenticodesignature',
                    'unblock-file', 'import-clixml', 'export-clixml', 'invoke-item', 'clear-content', 'new-itemproperty', 'get-itempropertyvalue'}
    for i, t in enumerate(toks):
        if t.kind == 'word' and t.text.lower() in path_cmdlets and command_position(toks, i):
            units, _ = collect_args(toks, i)
            names = [u[0].text.lower().rstrip(':') for u in units if u[0].kind == 'dash']
            if '-literalpath' in names or '-lp' in names or '-pspath' in names:
                continue
            target = None
            for k2, u in enumerate(units):
                if u[0].kind == 'dash' and u[0].text.lower().rstrip(':') in ('-path', '-filepath'):
                    target = units[k2 + 1] if k2 + 1 < len(units) and not u[0].text.endswith(':') else u[1:]
                    break
            if target is None:
                pos = [u for idx, u in enumerate(units) if u[0].kind != 'dash' and not (idx and units[idx - 1][0].kind == 'dash'
                                                                                       and not units[idx - 1][0].text.endswith(':')
                                                                                       and units[idx - 1][0].text.lower() not in ('-force', '-recurse', '-file', '-directory', '-hidden', '-system', '-readonly', '-name'))]
                target = pos[0] if pos else None
            if not target:
                continue
            literal = len(target) == 1 and target[0].kind == 'sq' and not re.search(r'[\[\]*?]', target[0].text)
            if literal:
                continue
            report('paths', t.line, f'{t.text} {unit_text(target)[:80]}: a computed path through -Path is read as a wildcard pattern ([ ] in names); use -LiteralPath')

    leak_pass(toks, funcs, fsorted, report)
    # functions whose output must be empty: the item actions (Invoke-FettleItem runs them as statements and returns
    # its result object) and every handler
    item_body = funcs['invoke-fettleitem'].body if 'invoke-fettleitem' in funcs else (0, 0)
    silent = set()
    for i in range(item_body[0], item_body[1]):
        t = toks[i]
        if t.kind == 'word' and t.text.lower() in funcs and command_position(toks, i):
            j = i - 1
            while toks[j].kind == 'comment':
                j -= 1
            if toks[j].kind == 'newline' or toks[j].text in (';', '{'):
                silent.add(t.text.lower())
    silent |= {n for n in funcs if n.startswith('invoke-fettlehandler_')}
    silent.discard('get-fettleresultfix')
    output_pass(toks, funcs, fsorted, report, silent)

    # inventory
    defined = {f.name.lower() for f in funcs.values()}
    never = sorted(f.name for f in funcs.values() if not calls[f.name.lower()] and not f.name.lower().startswith('invoke-fettlehandler_'))
    # The patterns in the embedded data are matched with -match as well: the known issues' text rules and the
    # catalog's 'match' fields. They join the code's literals for the .NET compile check, marked as data.
    data_rx = []
    try:
        for iss in embed.load('issues', ps1, text=src)['issues']:
            for pat in (iss.get('match') or {}).get('text') or []:
                data_rx.append({'line': 0, 'op': 'issue ' + iss['id'], 'pattern': pat})
        for it in embed.load('catalog', ps1, text=src)['items']:
            for where in ('detect', 'actions'):
                for a in it.get(where) or []:
                    if isinstance(a, dict) and isinstance(a.get('match'), str):
                        data_rx.append({'line': 0, 'op': f'catalog {it["id"]} {where}', 'pattern': a['match']})
    except (KeyError, ValueError) as e:
        findings.append(('data', 0, f'embedded data could not be read for the regex list: {e}'))
    inv = {
        'functions': len(funcs),
        'advanced': sum(1 for f in funcs.values() if f.advanced),
        'neverCalledDirectly': never,
        'formatStrings': fmt_count,
        'regexLiterals': len(regexes),
        'dataRegexes': len(data_rx),
    }
    errors = [x for x in findings if x[0] not in ('loops-info', 'format-review', 'leaks-review')]
    by = defaultdict(int)
    for c, _, _ in findings:
        by[c] += 1
    for c, line, msg in sorted(findings, key=lambda x: (x[0], x[1])):
        print(f'{c.upper():10s} {line:5d}: {msg}')
    print(f'inventory: {inv["functions"]} functions ({inv["advanced"]} advanced), {inv["formatStrings"]} literal -f strings, '
          f'{inv["regexLiterals"]} regex literals (and {inv["dataRegexes"]} patterns in the embedded data); {len(never)} functions never called by name')
    print('findings: ' + (', '.join(f'{k} {v}' for k, v in sorted(by.items())) or 'none'))
    if out_json:
        with open(out_json, 'w', encoding='utf-8') as fh:
            json.dump({'inventory': inv, 'regexes': regexes + data_rx,
                       'functions': {f.name: {'line': f.line, 'params': [[p.name, p.type, p.switch, p.default] for p in f.params],
                                              'callers': sorted(f.callers), 'calls': calls[f.name.lower()]} for f in funcs.values()},
                       'findings': findings}, fh, indent=1)
    return 1 if errors else 0



# --- output leaks ------------------------------------------------------------------------------------------------
# Methods whose return value lands in the output stream when called as a statement, by receiver type.
RETURNS = {
    'list': {'remove', 'contains', 'toarray', 'indexof', 'find', 'exists', 'trueforall', 'getrange'},
    'hashset': {'add', 'remove', 'contains', 'toarray'},
    'dictionary': {'remove', 'containskey', 'trygetvalue'},
    'hashtable': {'containskey', 'contains', 'clone'},
    'arraylist': {'add', 'contains', 'toarray', 'indexof'},
    'stringbuilder': {'append', 'appendline', 'appendformat', 'insert', 'replace', 'remove', 'clear', 'tostring'},
    'queue': {'dequeue', 'peek', 'toarray'},
    'stack': {'pop', 'peek', 'toarray'},
}
VOID_OK = {
    'list': {'add', 'addrange', 'insert', 'insertrange', 'clear', 'removeat', 'removerange', 'sort', 'reverse', 'foreach', 'copyto'},
    'hashset': {'clear', 'unionwith', 'exceptwith', 'intersectwith'},
    'dictionary': {'add', 'clear'},
    'hashtable': {'add', 'remove', 'clear'},
    'arraylist': {'remove', 'removeat', 'insert', 'clear', 'addrange', 'sort', 'reverse'},
    'queue': {'enqueue', 'clear'},
    'stack': {'push', 'clear'},
}
TYPE_PATTERNS = (
    (re.compile(r'generic\.list\[|list\[', re.I), 'list'),
    (re.compile(r'hashset\[', re.I), 'hashset'),
    (re.compile(r'generic\.dictionary\[|dictionary\[', re.I), 'dictionary'),
    (re.compile(r'collections\.arraylist|\barraylist\b', re.I), 'arraylist'),
    (re.compile(r'stringbuilder', re.I), 'stringbuilder'),
    (re.compile(r'generic\.queue\[|queue\[', re.I), 'queue'),
    (re.compile(r'generic\.stack\[|stack\[', re.I), 'stack'),
)
OUTPUT_CMDLETS = {'new-item', 'new-itemproperty', 'mkdir', 'md', 'ni', 'test-path', 'join-path', 'split-path', 'resolve-path', 'convertto-json',
                  'convertfrom-json', 'select-object', 'sort-object', 'measure-object', 'new-object', 'start-job', 'register-objectevent',
                  'register-engineevent', 'out-string', 'write-output', 'echo', 'read-host', 'get-date', 'get-item', 'get-childitem',
                  'get-itemproperty', 'get-content', 'get-process', 'get-service', 'get-ciminstance', 'get-wmiobject', 'invoke-cimmethod',
                  'invoke-wmimethod', 'get-acl', 'get-command', 'get-variable', 'add-member', 'copy-item', 'move-item', 'rename-item',
                  'invoke-expression', 'iex', 'start-process', 'import-module', 'add-type', 'new-psdrive', 'set-variable', 'select-string',
                  'compare-object', 'group-object', 'get-filehash', 'get-authenticodesignature', 'format-table', 'format-list', 'tee-object'}
PASSTHRU_ONLY = {'add-member', 'copy-item', 'move-item', 'rename-item', 'start-process', 'import-module', 'add-type', 'set-variable'}


def leak_pass(toks, funcs, fsorted, report):
    """Finds statements whose output would leak into a function's result: method calls and & calls
    that are not assigned, cast to [void], piped to Out-Null or redirected (findings
    'leaks-review', each to be read by a person)."""
    # receiver types by variable name and by property name (last member), from the constructors assigned to them
    types = defaultdict(set)
    for i, t in enumerate(toks):
        if t.kind == 'punct' and t.text == '=' and i >= 1:
            lhs = toks[i - 1]
            k = sig(toks, i + 1)
            if toks[k].text == '(':
                k = sig(toks, k + 1)
            seg = ''.join(x.text for x in toks[k:k + 12])
            if toks[k].text == '@{':
                kind = 'hashtable'
            else:
                kind = next((name for rx, name in TYPE_PATTERNS if (seg.lower().startswith(('new-object', '[system.collections', '[collections', '[text.stringbuilder', '[system.text.stringbuilder')) and rx.search(seg))), None)
            if kind:
                name = lhs.text.lower().lstrip('$')
                types[name.split(':')[-1]].add(kind)
    func_outputs = {}
    for f in funcs.values():
        a, b = f.body
        out = False
        for m in range(a + 1, b):
            x = toks[m]
            if x.kind == 'word' and x.text.lower() == 'return' and command_position(toks, m):
                nx = toks[m + 1] if m + 1 < len(toks) else None
                if nx is not None and nx.kind not in ('newline', 'comment') and nx.text not in ('}', ';'):
                    out = True
                    break
        func_outputs[f.name.lower()] = out
    par = _PARENT['par']
    block_kind = {}

    def is_statement_block(bi):
        """toks[bi] is '{': True for the body of a function, if/else, loop, try/catch/finally, switch or param list
        script; False for a script block literal (an argument, an assigned value or an event handler)."""
        if bi in block_kind:
            return block_kind[bi]
        k = bi - 1
        while k >= 0 and toks[k].kind in ('comment', 'newline'):
            k -= 1
        p = toks[k] if k >= 0 else None
        res = False
        if p is not None:
            if p.kind == 'word' and p.text.lower() in ('else', 'try', 'finally', 'do', 'begin', 'process', 'end', 'catch'):
                res = True
            elif p.kind == 'punct' and p.text == ']':
                res = True   # catch [Type] {
            elif p.kind == 'punct' and p.text == ')':
                # ) of if/elseif/while/for/foreach/switch/catch/function params
                d, m = 0, k
                while m >= 0:
                    if toks[m].kind == 'punct' and toks[m].text in CLOSE:
                        d += 1
                    elif toks[m].kind == 'punct' and toks[m].text in OPEN:
                        d -= 1
                        if d == 0:
                            break
                    m -= 1
                q = m - 1
                while q >= 0 and toks[q].kind == 'comment':
                    q -= 1
                if q >= 0 and toks[q].kind == 'word' and toks[q].text.lower() in ('if', 'elseif', 'while', 'for', 'foreach', 'switch', 'until'):
                    res = True
                elif q >= 1 and toks[q].kind == 'word' and toks[q - 1].kind == 'word' and toks[q - 1].text.lower() == 'function':
                    res = True
                elif q >= 0 and toks[q].kind == 'dash':
                    res = True   # switch -regex (...) {
            elif p.kind == 'word' and k >= 1 and toks[k - 1].kind == 'word' and toks[k - 1].text.lower() == 'function':
                res = True
        block_kind[bi] = res
        return res

    value_blocks = set()
    for qi, qt in enumerate(toks):
        if qt.kind == 'word' and qt.text.lower() in ('if', 'switch', 'foreach', 'for', 'while', 'try') :
            pj = qi - 1
            while pj >= 0 and toks[pj].kind == 'comment':
                pj -= 1
            if pj < 0 or not (toks[pj].kind == 'punct' and (toks[pj].text in ASSIGN or toks[pj].text in ('(', '@(', '$(', ','))
                              or (toks[pj].kind == 'word' and toks[pj].text.lower() == 'return')):
                continue
            m = qi + 1
            while True:
                m = sig(toks, m)
                if toks[m].text == '(':
                    m = sig(toks, match_close(toks, m) + 1)
                while toks[m].kind == 'newline':
                    m += 1
                if toks[m].text != '{':
                    break
                close = match_close(toks, m)
                value_blocks.add(m)
                nx = close + 1
                while nx < len(toks) and toks[nx].kind in ('newline', 'comment'):
                    nx += 1
                if nx < len(toks) and toks[nx].kind == 'word' and toks[nx].text.lower() in ('elseif', 'else', 'catch', 'finally'):
                    m = nx + 1
                    if toks[nx].text.lower() == 'catch':
                        m = sig(toks, m)
                        while toks[m].text == '[':
                            m = sig(toks, match_close(toks, m) + 1)
                    continue
                break

    def in_literal_block(i, fbody):
        """True when token i is inside a script block used as a value or inside
        parentheses, below the function body: output there is not a statement's."""
        b = par[i]
        while b >= 0 and b > fbody:
            if toks[b].text == '{' and (b in value_blocks or not is_statement_block(b)):
                return True
            if toks[b].text in ('(', '@(', '$('):
                return True
            b = par[b]
        return False

    for i, t in enumerate(toks):
        if t.kind in ('newline', 'comment'):
            continue
        j = i - 1
        while j >= 0 and toks[j].kind == 'comment':
            j -= 1
        pv = toks[j] if j >= 0 else None
        starts = pv is None or pv.kind == 'newline' or (pv.kind == 'punct' and pv.text in (';', '{')) or \
            (pv.kind == 'word' and pv.text.lower() in ('else', 'try', 'finally', 'do'))
        if not starts or not command_position(toks, i):
            continue
        o = owner_of(fsorted, i)
        if not o or in_literal_block(i, o.body[0]):
            continue
        if pv is not None and pv.kind == 'punct' and pv.text == '{' and j != o.body[0] and not is_statement_block(j):
            continue
        # statement extent
        end = i
        depth = 0
        while end < len(toks):
            x = toks[end]
            if x.kind == 'punct' and x.text in OPEN:
                end = match_close(toks, end) + 1
                continue
            if x.kind == 'punct' and x.text in CLOSE:
                break
            if x.kind == 'newline' or (x.kind == 'punct' and x.text in (';',)):
                break
            end += 1
        stmt = [x for x in toks[i:end] if x.kind != 'comment']
        if not stmt:
            continue
        texts = [x.text.lower() for x in stmt]
        joined = ''.join(x.text for x in stmt).lower().replace(' ', '')
        if any(x.kind == 'punct' and x.text in ASSIGN for x in stmt[:]) and not stmt[0].text.lower() in OUTPUT_CMDLETS:
            # assignment at top level of the statement
            depth = 0
            assigned = False
            for x in stmt:
                if x.kind == 'punct' and x.text in OPEN:
                    depth += 1
                elif x.kind == 'punct' and x.text in CLOSE:
                    depth -= 1
                elif depth == 0 and x.kind == 'punct' and x.text in ASSIGN:
                    assigned = True
                    break
            if assigned:
                continue
        if joined.startswith(('[void]', '$null=')) or '|out-null' in joined or '>$null' in joined or joined.endswith('>$null'):
            continue
        first = stmt[0]
        if first.kind == 'word' and first.text.lower() in KEYWORDS:
            continue
        if first.kind == 'variable' and len(stmt) >= 4 and stmt[-1].text == ')' :
            # $x.y.Method( ... )
            k = 1
            chain = [first.text.lstrip('$').lower()]
            while k + 1 < len(stmt) and stmt[k].text == '.' and stmt[k + 1].kind == 'word':
                chain.extend(stmt[k + 1].text.lower().split('.'))
                k += 2
            if k < len(stmt) and stmt[k].text == '(' and match_close(toks, toks.index(stmt[k])) == toks.index(stmt[-1]):
                meth = chain[-1]
                recv = chain[-2] if len(chain) >= 2 else None
                kinds = types.get(recv.split(':')[-1], set()) if recv else set()
                if kinds and all(meth in VOID_OK.get(kd, set()) for kd in kinds):
                    continue
                if kinds and any(meth in RETURNS.get(kd, set()) for kd in kinds):
                    report('leaks', first.line, f'{o.name}: {"".join(x.text for x in stmt)[:90]} returns a value into the output ({"/".join(sorted(kinds))}.{meth})')
                    continue
                if meth in ('dispose', 'close', 'clear', 'stop', 'reset', 'restart', 'kill', 'flush', 'scrolltoend', 'appendtext', 'setvalue',
                            'deletevalue', 'deletesubkeytree', 'deletesubkey', 'refresh', 'show', 'hide', 'removeat', 'enqueue', 'push', 'writeline',
                            'write', 'add_click', 'add_loaded', 'add_closing', 'add_closed', 'add_checked', 'add_unchecked', 'add_selectionchanged',
                            'add_textchanged', 'add_selecteditemchanged', 'add_keydown', 'add_previewkeydown', 'add_tick', 'add_contentrendered',
                            'add_mouseleftbuttonup', 'add_sourceinitialized', 'add_expanded', 'add_collapsed', 'add_activated', 'add_mousedoubleclick',
                            'setaccessruleprotection', 'addaccessrule', 'setowner', 'setaccessrule', 'setsecuritydescriptorbinaryform', 'remove_click',
                            'start', 'invoke', 'clearvalue', 'focus', 'selectall', 'copyto', 'sort', 'reverse', 'insert', 'addrange', 'savefile',
                            'freeze', 'setresourcereference', 'add_statechanged'):
                    if meth not in ('start', 'invoke', 'focus'):
                        continue
                report('leaks-review', first.line, f'{o.name}: {"".join(x.text for x in stmt)[:90]} (unknown receiver; check {meth} returns void)')
            continue
        if first.kind == 'word':
            name = first.text.lower()
            if name in funcs:
                if func_outputs.get(name) and name != o.name.lower():
                    level = 'leaks' if func_outputs.get(o.name.lower()) else 'leaks-review'
                    report(level, first.line, f'{o.name}: calls {first.text} as a statement, and it returns a value that goes into the output')
                continue
            if name in OUTPUT_CMDLETS:
                if name in PASSTHRU_ONLY and '-passthru' not in texts:
                    continue
                report('leaks-review', first.line, f'{o.name}: {"".join((" " if x.ws else "") + x.text for x in stmt)[:100].strip()} writes to the output')
                continue
            if name.endswith('.exe') or name in ('&',):
                report('leaks-review', first.line, f'{o.name}: native command output not captured: {"".join((" " if x.ws else "") + x.text for x in stmt)[:90].strip()}')
        if first.kind == 'punct' and first.text == '&':
            report('leaks-review', first.line, f'{o.name}: & call output not captured: {"".join((" " if x.ws else "") + x.text for x in stmt)[:90].strip()}')



def output_pass(toks, funcs, fsorted, report, silent_names):
    """Which functions may write to the output stream, and why; report the ones that must stay silent."""
    par = _PARENT['par']
    reasons = defaultdict(list)
    calls_as_stmt = defaultdict(set)

    def stmt_ranges(f):
        """The (start, end) token ranges of the statements of function f itself, not of
        nested script block literals or nested functions."""
        a, b = f.body
        i = a + 1
        while i < b:
            t = toks[i]
            if t.kind in ('newline', 'comment') or (t.kind == 'punct' and t.text == ';'):
                i += 1
                continue
            j = i - 1
            while j >= 0 and toks[j].kind == 'comment':
                j -= 1
            pv = toks[j]
            ok = pv.kind == 'newline' or (pv.kind == 'punct' and pv.text in (';', '{')) or (pv.kind == 'word' and pv.text.lower() in ('else', 'try', 'finally', 'do'))
            # only statements of this function, not of nested script block literals or nested functions
            inner = owner_of(fsorted, i)
            if ok and inner is f and not _in_literal(i, a):
                end = i
                while end < b:
                    x = toks[end]
                    if x.kind == 'punct' and x.text in OPEN:
                        end = match_close(toks, end) + 1
                        continue
                    if x.kind == 'punct' and x.text in CLOSE:
                        break
                    if x.kind == 'newline' or (x.kind == 'punct' and x.text == ';'):
                        break
                    end += 1
                yield i, end
                i = end if end > i else i + 1
                continue
            i += 1

    def _in_literal(i, fbody):
        """True when token i is inside a script block literal or parentheses, below the
        function body."""
        b = par[i]
        while b >= 0 and b > fbody:
            t = toks[b]
            if t.text == '{':
                k = b - 1
                while k >= 0 and toks[k].kind in ('comment', 'newline'):
                    k -= 1
                p = toks[k]
                stmt_block = (p.kind == 'word' and p.text.lower() in ('else', 'try', 'finally', 'do', 'catch')) or (p.kind == 'punct' and p.text == ']')
                if p.kind == 'punct' and p.text == ')':
                    d, m = 0, k
                    while m >= 0:
                        if toks[m].kind == 'punct' and toks[m].text in CLOSE:
                            d += 1
                        elif toks[m].kind == 'punct' and toks[m].text in OPEN:
                            d -= 1
                            if d == 0:
                                break
                        m -= 1
                    q = m - 1
                    stmt_block = q >= 0 and ((toks[q].kind == 'word' and toks[q].text.lower() in ('if', 'elseif', 'while', 'for', 'foreach', 'switch'))
                                             or toks[q].kind == 'dash')
                if not stmt_block:
                    # switch case blocks: { after a literal or bareword label inside a switch body
                    gp = par[b]
                    if gp >= 0 and toks[gp].text == '{':
                        k2 = gp - 1
                        while k2 >= 0 and toks[k2].kind in ('comment', 'newline'):
                            k2 -= 1
                        if toks[k2].text == ')':
                            d, m = 0, k2
                            while m >= 0:
                                if toks[m].kind == 'punct' and toks[m].text in CLOSE:
                                    d += 1
                                elif toks[m].kind == 'punct' and toks[m].text in OPEN:
                                    d -= 1
                                    if d == 0:
                                        break
                                m -= 1
                            q = m - 1
                            while q >= 0 and toks[q].kind == 'dash':
                                q -= 1
                            if q >= 0 and toks[q].kind == 'word' and toks[q].text.lower() == 'switch':
                                stmt_block = True
                if not stmt_block:
                    return True
            elif t.text in ('(', '@(', '$('):
                return True
            b = par[b]
        return False

    for f in funcs.values():
        for a, b in stmt_ranges(f):
            stmt = [x for x in toks[a:b] if x.kind != 'comment']
            if not stmt:
                continue
            first = stmt[0]
            low = first.text.lower()
            joined = ''.join(x.text for x in stmt).lower().replace(' ', '')
            if joined.startswith(('[void]', '$null=')) or '|out-null' in joined or joined.endswith('>$null') or '>$null' in joined:
                continue
            # top-level assignment or increment
            depth, assigned = 0, False
            for x in stmt:
                if x.kind == 'punct' and x.text in OPEN:
                    depth += 1
                elif x.kind == 'punct' and x.text in CLOSE:
                    depth -= 1
                elif depth == 0 and x.kind == 'punct' and (x.text in ASSIGN or x.text in ('++', '--')):
                    assigned = True
                    break
            if assigned:
                continue
            if first.kind == 'word' and low in KEYWORDS:
                if low == 'return' and len(stmt) > 1:
                    reasons[f.name.lower()].append((first.line, 'return value'))
                continue
            if first.kind == 'word' and low in funcs:
                calls_as_stmt[f.name.lower()].add(low)
                continue
            if first.kind == 'word':
                if low in ('write-fettlelog', 'write-host', 'write-warning', 'write-verbose', 'write-debug', 'write-error', 'write-progress',
                           'set-content', 'add-content', 'out-file', 'remove-item', 'set-itemproperty', 'remove-itemproperty', 'start-sleep',
                           'stop-process', 'stop-service', 'start-service', 'set-service', 'restart-service', 'clear-recyclebin', 'set-acl',
                           'export-clixml', 'export-csv', 'set-location', 'push-location', 'pop-location', 'remove-variable', 'clear-variable',
                           'unregister-event', 'remove-job', 'wait-process', 'set-strictmode', 'exit-fettle', 'set-executionpolicy',
                           'clear-dnsclientcache', 'disable-scheduledtask', 'enable-scheduledtask', 'remove-appxpackage', 'remove-appxprovisionedpackage',
                           'checkpoint-computer', 'unblock-file', 'clear-eventlog', 'limit-eventlog', 'set-mppreference', 'set-netconnectionprofile',
                           'set-dnsclientserveraddress', 'optimize-volume', 'repair-volume', 'write-eventlog', 'reset-appxpackage',
                           'delete-deliveryoptimizationcache', 'set-date', 'new-eventlog', 'show-fettlemessage', 'disable-windowsoptionalfeature',
                           'remove-windowscapability', 'add-type', 'import-module', 'copy-item', 'move-item', 'rename-item', 'add-member',
                           'start-process', 'set-variable', 'out-null', 'throw', 'register-scheduledtask', 'unregister-scheduledtask',
                           'set-ciminstance', 'remove-ciminstance'):
                    if low in ('add-type', 'import-module', 'copy-item', 'move-item', 'rename-item', 'add-member', 'start-process', 'set-variable') and '-passthru' in joined:
                        reasons[f.name.lower()].append((first.line, f'{first.text} -PassThru'))
                    continue
                if low.endswith('.exe'):
                    reasons[f.name.lower()].append((first.line, f'native {first.text}'))
                    continue
                reasons[f.name.lower()].append((first.line, f'command {first.text}'))
                continue
            if first.kind == 'punct' and first.text == '&':
                reasons[f.name.lower()].append((first.line, '& ' + (stmt[1].text if len(stmt) > 1 else '')))
                continue
            if first.kind in ('variable', 'sq', 'dq', 'number', 'here-sq', 'here-dq') or (first.kind == 'punct' and first.text in ('(', '@(', '$(', '@{', '[')):
                # a method call on a known-void receiver is fine; anything else writes its value
                txt = ''.join(x.text for x in stmt)
                # static methods and chained calls that return nothing
                if re.match(r'^\[(?:System\.)?IO\.(?:File|Directory)\]::(?:Copy|Delete|Move|WriteAllText|WriteAllBytes|WriteAllLines|AppendAllText|SetAttributes|SetLastWriteTime|SetCreationTime|Replace|Encrypt|Decrypt)\(', txt, re.I) \
                        or re.search(r'\)\.CopyTo\([^()]*\)$', txt) or re.match(r'^\[(?:System\.)?Array\]::(?:Copy|Clear|Reverse|Sort|Resize)\(', txt, re.I) \
                        or re.match(r'^\[(?:System\.)?GC\]::(?:Collect|WaitForPendingFinalizers)\(', txt, re.I) \
                        or re.match(r'^\[(?:System\.)?Runtime\.InteropServices\.Marshal\]::(?:ReleaseComObject|FinalReleaseComObject)\(', txt, re.I) and '[void]' in joined:
                    continue
                m = re.match(r'^\$[\w:]+(?:\.[\w]+)*\.(\w+)\(.*\)$', txt, re.S)
                if m and m.group(1).lower() in ('add', 'addrange', 'clear', 'dispose', 'close', 'start', 'stop', 'reset', 'restart', 'kill', 'flush',
                                                 'insert', 'removeat', 'enqueue', 'push', 'scrolltoend', 'appendtext', 'setvalue', 'deletevalue',
                                                 'deletesubkeytree', 'deletesubkey', 'refresh', 'show', 'hide', 'writeline', 'write', 'sort',
                                                 'reverse', 'copyto', 'connect', 'save', 'setaccesscontrol', 'setaccessruleprotection', 'addaccessrule',
                                                 'setowner', 'delete', 'waitforexit', 'savefile', 'unionwith', 'remove', 'setattribute', 'createsubkey') \
                        or (m and m.group(1).lower().startswith(('add_', 'remove_'))):
                    meth = m.group(1).lower()
                    if meth == 'remove' and re.match(r'^\$Ctx\.Cache\.Remove\(', txt):
                        continue   # $Ctx.Cache is a hashtable (@{}): Remove returns nothing
                    if meth in ('remove', 'createsubkey'):
                        reasons[f.name.lower()].append((first.line, f'{txt[:60]} (check the return type)'))
                    continue
                reasons[f.name.lower()].append((first.line, 'expression ' + txt[:60]))
    # transitive
    may = {name: bool(r) for name, r in reasons.items()}
    changed = True
    while changed:
        changed = False
        for name, callees in calls_as_stmt.items():
            if not may.get(name) and any(may.get(c) for c in callees):
                may[name] = True
                changed = True
    for name in sorted(silent_names):
        if name == 'invoke-fettlehandler':
            continue   # dispatches to Invoke-FettleHandler_<name>, each of which is checked on its own
        if may.get(name):
            direct = reasons.get(name, [])
            via = sorted(c for c in calls_as_stmt.get(name, ()) if may.get(c))
            what = '; '.join(f'line {ln}: {why}' for ln, why in direct[:4]) + (f'; calls {", ".join(via[:4])}' if via else '')
            report('output', direct[0][0] if direct else funcs[name].line, f'{funcs[name].name} must write nothing but may: {what}')
    return may, reasons, calls_as_stmt


if __name__ == '__main__':
    sys.exit(main())
