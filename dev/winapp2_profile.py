#!/usr/bin/env python3
"""Mirror of the winapp2 importer in Fettle.ps1 (#region winapp2 importer): parse winapp2.ini, map entries to
Fettle actions, and replay every file action through the reference guardrails.

    python3 -I dev/winapp2_profile.py path/to/Winapp2.ini [--json out.json]

Reads the ini as data only. Reports what the PowerShell importer will accept,
skip and refuse, so guardrail changes can be judged against real community content.
"""
import json
import os
import re
import sys
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fettle_ref as ref  # noqa: E402

HIVE_LONG = {'HKEY_CURRENT_USER': 'HKCU', 'HKEY_LOCAL_MACHINE': 'HKLM', 'HKEY_USERS': 'HKU',
             'HKEY_CLASSES_ROOT': 'HKCR'}
KNOWN_KEYS = re.compile(r'^(LangSecRef|Section|Detect\d*|DetectFile\d*|DetectOS|SpecialDetect|Default|Warning|'
                        r'FileKey\d+|RegKey\d+|ExcludeKey\d*)$', re.I)


def norm_hive(p):
    """A registry path with its hive spelled the short way (HKEY_CURRENT_USER becomes HKCU)."""
    head, _, rest = p.partition('\\')
    head = HIVE_LONG.get(head.upper(), head.upper())
    return head + ('\\' + rest if rest else '')


def parse(text):
    """Mirror of Read-FettleWinapp2: [{'name', 'keys': [(key, value)]}] in file order."""
    entries, cur = [], None
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith(';'):
            continue
        if line.startswith('[') and line.endswith(']'):
            cur = {'name': line[1:-1], 'keys': []}
            entries.append(cur)
            continue
        if cur is None or '=' not in line:
            continue
        k, _, v = line.partition('=')
        cur['keys'].append((k.strip(), v.strip()))
    return entries


def map_entry(e, ctx, stats):
    """Mirror of ConvertTo-FettleWinapp2Item: maps one entry to file and registry actions and its
    exclusions, and counts unknown keys, unknown flags and bad exclusions in stats."""
    files, regs, excl_file, excl_reg = [], [], [], []
    unread = False
    for k, v in e['keys']:
        kl = k.lower()
        if not KNOWN_KEYS.match(k):
            stats['unknown_key'][k] += 1
        if kl.startswith('excludekey'):
            parts = [x.strip() for x in v.split('|')]
            kind = parts[0].upper()
            if kind == 'REG' and len(parts) >= 2 and parts[1]:
                excl_reg.append(norm_hive(parts[1]))
            elif kind in ('FILE', 'PATH') and len(parts) >= 2 and parts[1]:
                d = parts[1]
                pats = [p.strip() for p in parts[2].split(';') if p.strip()] if len(parts) > 2 else []
                if not pats and kind == 'FILE' and 0 < d.rfind('\\') < len(d) - 1:
                    # One file or a whole folder: nobody can tell, so both are protected.
                    excl_file.append((kind, d[:d.rfind('\\')], d[d.rfind('\\') + 1:]))
                excl_file += [(kind, d.rstrip('\\'), '*' if p == '*.*' else p) for p in pats or ['*']]
            else:
                # Nobody can tell what it protects: the engine drops the entry.
                stats['bad_exclude'] += 1
                unread = True
    if unread:
        return [], [], [], []
    for k, v in e['keys']:
        kl = k.lower()
        if kl.startswith('filekey'):
            parts = v.split('|')
            path = parts[0]
            pats = [p.strip() for p in (parts[1] if len(parts) > 1 else '').split(';') if p.strip()]
            pats = ['*' if p == '*.*' else p for p in pats]
            if not pats:
                stats['no_pattern'] += 1
                continue
            flags = {f.strip().upper() for f in parts[2:]}
            unknown = flags - {'RECURSE', 'REMOVESELF', ''}
            if unknown:
                stats['unknown_flag'].update(unknown)
            files.append({'path': path, 'patterns': pats, 'recurse': bool(flags & {'RECURSE', 'REMOVESELF'}),
                          'removeSelf': 'REMOVESELF' in flags})
        elif kl.startswith('regkey'):
            path, bar, value = v.partition('|')
            regs.append({'path': norm_hive(path), 'value': value if bar else None})
    return files, regs, excl_file, excl_reg


def main():
    """Profiles a winapp2.ini: maps every entry, replays each file root through the reference guardrails
    (check_root with origin 'winapp2'), and prints the totals as JSON; --json also writes them to a file,
    which -SelfTest compares with the engine when FETTLE_WINAPP2_PROFILE points to it."""
    ini = sys.argv[1]
    out_json = sys.argv[sys.argv.index('--json') + 1] if '--json' in sys.argv else None
    with open(ini, encoding='utf-8-sig', errors='replace') as fh:
        entries = parse(fh.read())
    ctx = ref.Context(profiles=('C:\\Users\\bob',))
    stats = {'unknown_key': Counter(), 'unknown_flag': Counter(), 'bad_exclude': 0, 'no_pattern': 0}
    refused = Counter()
    refused_examples = defaultdict(list)
    unknown_tokens = Counter()
    n_file = n_file_roots = n_reg = n_reg_excluded = 0
    entries_all_refused = 0
    entries_no_rules = 0
    entries_hklm_or_system = 0
    hives = Counter()
    for e in entries:
        files, regs, excl_file, excl_reg = map_entry(e, ctx, stats)
        ok_actions = 0
        kept_regs = 0
        needs_admin = False
        for f in files:
            n_file += 1
            sample = re.sub(r'\\\*(?=\\|$)', r'\\X', f['path'])  # mid-path wildcard segments
            sample = re.sub(r'\*', 'X', sample) if '*' in sample else sample
            roots = ref.expand(ctx, sample, ctx.profiles[0], dual_programfiles=True)
            if roots is None:
                for t in ref.TOKEN_RE.findall(f['path']):
                    if t.upper() not in ref.token_map(ctx, ctx.profiles[0]):
                        unknown_tokens[t] += 1
                refused['unknown-token'] += 1
                continue
            for r in roots:
                n_file_roots += 1
                if r is not None and not ref.is_under(r, ctx.profiles[0]):
                    needs_admin = True
                why = ref.check_root(ctx, r, f['recurse'], f['patterns'], 'winapp2')
                if why:
                    refused[why] += 1
                    if len(refused_examples[why]) < 6:
                        refused_examples[why].append(f"[{e['name']}] {f['path']}|{';'.join(f['patterns'])}"
                                                     f"{'|RECURSE' if f['recurse'] else ''}")
                else:
                    ok_actions += 1
        for g in regs:
            n_reg += 1
            hives[g['path'].split('\\')[0]] += 1
            if g['path'].startswith(('HKLM', 'HKU')):
                needs_admin = True
            key = g['path'].lower()
            if any(key == x.lower() or x.lower().startswith(key + '\\') or key.startswith(x.lower() + '\\')
                   for x in excl_reg):
                n_reg_excluded += 1
                continue
            ok_actions += 1
            kept_regs += 1
        if (files or regs) and ok_actions == 0:
            entries_all_refused += 1
        if not files and kept_regs == 0:
            entries_no_rules += 1
        if needs_admin:
            entries_hklm_or_system += 1
    total_refused = sum(refused.values())
    report = {
        'entries': len(entries),
        'fileKeys': n_file,
        'fileRootsAfterProgramFilesExpansion': n_file_roots,
        'fileRootsRefused': dict(refused),
        'fileRootsRefusedTotal': total_refused,
        'regKeys': n_reg,
        'regKeysSkippedByRegExclude': n_reg_excluded,
        'regHives': dict(hives),
        'entriesWithNoUsableAction': entries_all_refused,
        'entriesWithNoRules': entries_no_rules,
        'entriesNeedingAdmin': entries_hklm_or_system,
        'unknownTokens': dict(unknown_tokens),
        'unknownKeys': dict(stats['unknown_key']),
        'unknownFlags': dict(stats['unknown_flag']),
        'badExcludeKeys': stats['bad_exclude'],
        'fileKeysWithoutPattern': stats['no_pattern'],
        'refusedExamples': refused_examples,
    }
    print(json.dumps(report, indent=1))
    if out_json:
        with open(out_json, 'w', encoding='utf-8') as fh:
            json.dump(report, fh, indent=1)


if __name__ == '__main__':
    main()
