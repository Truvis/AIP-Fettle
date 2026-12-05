#!/usr/bin/env python3
"""Reads and writes the JSON embedded in Fettle.ps1. Stdlib only.

    python3 -I dev/embed.py extract catalog  out.json   [Fettle.ps1]
    python3 -I dev/embed.py extract corpus   out.json   [Fettle.ps1]
    python3 -I dev/embed.py put     catalog  in.json    [Fettle.ps1]
    python3 -I dev/embed.py put     corpus   in.json    [Fettle.ps1]
    python3 -I dev/embed.py put     issues   in.json    [Fettle.ps1]

The data lives in three single-quoted here-strings, $script:FettleCatalogJson,
$script:FettleTestCorpusJson and $script:FettleIssuesJson (the known-issues table). It is written as
ASCII (\\u escapes), one item or case per line, so the file stays readable and diffable, and no line
can start with the here-string terminator.
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_PS1 = os.path.join(HERE, '..', 'Fettle.ps1')
VARS = {'catalog': 'FettleCatalogJson', 'corpus': 'FettleTestCorpusJson', 'issues': 'FettleIssuesJson'}


def _compact(obj):
    """One-line JSON: ASCII only (anything else as \\u escapes), no spaces after separators."""
    return json.dumps(obj, ensure_ascii=True, separators=(',', ':'))


def _dump_list_per_line(key, values, last):
    """The lines for one list member of the top-level object: its key, then one compact entry per
    line, so a change to one item is a one-line diff."""
    lines = [f' {json.dumps(key)}: [']
    for i, v in enumerate(values):
        lines.append('  ' + _compact(v) + (',' if i < len(values) - 1 else ''))
    lines.append(' ]' + ('' if last else ','))
    return lines


def dump_catalog(doc):
    """The catalog as text: items and presets one per line, every other member on one line."""
    keys = list(doc)
    lines = ['{']
    for n, k in enumerate(keys):
        last = n == len(keys) - 1
        if k in ('items', 'presets') and isinstance(doc[k], list):
            lines += _dump_list_per_line(k, doc[k], last)
        else:
            lines.append(f' {json.dumps(k)}: {_compact(doc[k])}' + ('' if last else ','))
    lines.append('}')
    return '\n'.join(lines)


def dump_corpus(doc):
    """The corpus or the known-issues table as text: every list one entry per line, and objects of
    objects (relevanceContexts, redactionFacts) one member per line."""
    keys = list(doc)
    lines = ['{']
    for n, k in enumerate(keys):
        last = n == len(keys) - 1
        if isinstance(doc[k], list):
            lines += _dump_list_per_line(k, doc[k], last)
        elif isinstance(doc[k], dict) and all(isinstance(v, dict) for v in doc[k].values()):
            lines.append(f' {json.dumps(k)}: {{')
            items = list(doc[k].items())
            for i, (kk, vv) in enumerate(items):
                lines.append(f'  {json.dumps(kk)}: {_compact(vv)}' + (',' if i < len(items) - 1 else ''))
            lines.append(' }' + ('' if last else ','))
        else:
            lines.append(f' {json.dumps(k)}: {_compact(doc[k])}' + ('' if last else ','))
    lines.append('}')
    return '\n'.join(lines)


def _pattern(var):
    """The regex for one here-string: group 1 is the opening line, group 2 the JSON, group 3 the closing
    '@ line."""
    return re.compile(r"(\$script:" + var + r" = @'\r?\n)(.*?)(\r?\n'@)", re.S)


def read_text(ps1=DEFAULT_PS1):
    """The whole .ps1 as text, line endings kept (the shipped file uses CRLF)."""
    with open(ps1, encoding='utf-8-sig', newline='') as fh:
        return fh.read()


def load(which, ps1=DEFAULT_PS1, text=None):
    """Returns the parsed JSON embedded in Fettle.ps1 ('catalog', 'corpus' or 'issues')."""
    text = read_text(ps1) if text is None else text
    m = _pattern(VARS[which]).search(text)
    if not m:
        raise ValueError(f'$script:{VARS[which]} here-string not found in {ps1}')
    return json.loads(m.group(2))


def put(which, doc, ps1=DEFAULT_PS1):
    """Replaces one embedded block with doc, in the layout above, and checks that it reads back equal.

    Refuses a body with a line that starts with '@ or "@ (it would end the here-string) and a file without
    exactly one such block. Keeps the file's line endings. Returns the length of the body written."""
    text = read_text(ps1)
    crlf = '\r\n' in text
    body = dump_catalog(doc) if which == 'catalog' else dump_corpus(doc)
    for line in body.split('\n'):
        if line.startswith("'@") or line.startswith('"@'):
            raise ValueError('a data line would end the here-string')
    if crlf:
        body = body.replace('\n', '\r\n')
    pat = _pattern(VARS[which])
    if len(pat.findall(text)) != 1:
        raise ValueError(f'expected exactly one $script:{VARS[which]} block')
    new = pat.sub(lambda m: m.group(1) + body + m.group(3), text)
    with open(ps1, 'w', encoding='utf-8-sig', newline='') as fh:
        fh.write(new)
    assert load(which, ps1) == doc, 'round trip mismatch'
    return len(body)


def main(argv):
    """Command line: extract writes a block as indented JSON; put reads a JSON file and embeds it. Prints the
    usage and returns 2 when the arguments do not fit."""
    if len(argv) < 4 or argv[1] not in ('extract', 'put') or argv[2] not in VARS:
        print(__doc__)
        return 2
    ps1 = argv[4] if len(argv) > 4 else DEFAULT_PS1
    if argv[1] == 'extract':
        with open(argv[3], 'w', encoding='utf-8') as fh:
            json.dump(load(argv[2], ps1), fh, indent=1, ensure_ascii=False)
            fh.write('\n')
        print(f'extracted {argv[2]} to {argv[3]}')
    else:
        with open(argv[3], encoding='utf-8') as fh:
            doc = json.load(fh)
        n = put(argv[2], doc, ps1)
        print(f'embedded {argv[2]} ({n:,} chars) into {ps1}')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
