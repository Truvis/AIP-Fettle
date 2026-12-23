#!/usr/bin/env python3
"""Builds the release package of Fettle from a commit. Stdlib only, plus git.

    python3 -I dev/package.py [--rev REV] [--out DIR]

Reads the files from the commit REV (default HEAD), not from the working tree, so the package holds exactly what
was committed: Fettle.ps1 byte for byte (CRLF and a UTF-8 byte order mark, as .gitattributes stores it) and the
text files with the LF line endings Git stores. Before it writes anything it checks that:

  - SHA256SUMS holds the SHA-256 of that Fettle.ps1, and nothing else;
  - Fettle.ps1 starts with a UTF-8 byte order mark and uses CRLF line endings only;
  - the version in Fettle.ps1 ($script:FettleVersion) is the newest version in CHANGELOG.md.

It writes to DIR (default dist/, which .gitignore leaves out):

  Fettle-<version>.zip         Fettle.ps1, SHA256SUMS, LICENSE, README.md, CHANGELOG.md and REFERENCE.md in a
                               folder Fettle-<version>; every entry dated with the commit's time, in a fixed order,
                               so the same commit gives the same zip with the same Python
  Fettle-<version>.zip.sha256  its SHA-256, in the format sha256sum -c reads
  Fettle.ps1, SHA256SUMS       the two files on their own, for the release page
  release-notes-<version>.md   the text for the release page: the changelog of this version and of every one since the
                               last released version (the newest v* tag before it), and how to check the files

The zip is a convenience: Fettle is still the one file, and SHA256SUMS is still how to check it.

.github/workflows/release.yml runs this and publishes the result.
"""
import argparse
import hashlib
import os
import re
import subprocess
import sys
import time
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, '..'))
FILES = ('Fettle.ps1', 'SHA256SUMS', 'LICENSE', 'README.md', 'CHANGELOG.md', 'REFERENCE.md')


def git(*args):
    r = subprocess.run(('git', '-C', REPO) + args, capture_output=True)
    if r.returncode != 0:
        sys.exit('git %s failed: %s' % (' '.join(args), r.stderr.decode('utf-8', 'replace').strip()))
    return r.stdout


def check(files):
    """The checks the module docstring lists. Returns the version."""
    ps1 = files['Fettle.ps1']
    digest = hashlib.sha256(ps1).hexdigest()
    sums = files['SHA256SUMS'].decode('ascii')
    if sums != '%s  Fettle.ps1\n' % digest:
        sys.exit('SHA256SUMS is not the SHA-256 of Fettle.ps1 (%s); update it and commit' % digest)
    if not ps1.startswith(b'\xef\xbb\xbf'):
        sys.exit('Fettle.ps1 does not start with a UTF-8 byte order mark')
    if ps1.count(b'\n') != ps1.count(b'\r\n'):
        sys.exit('Fettle.ps1 has line endings other than CRLF')
    m = re.search(rb"^\$script:FettleVersion = '(\d+\.\d+\.\d+)'\r$", ps1, re.M)
    if not m:
        sys.exit('Fettle.ps1 does not set $script:FettleVersion')
    version = m.group(1).decode('ascii')
    c = re.search(r'^## (\d+\.\d+\.\d+)\s*$', files['CHANGELOG.md'].decode('utf-8'), re.M)
    if not c or c.group(1) != version:
        sys.exit('CHANGELOG.md starts with %s, Fettle.ps1 is %s' % (c.group(1) if c else 'no version', version))
    return version


def number(version):
    """1.10.0 as (1, 10, 0), to compare versions."""
    return tuple(int(x) for x in version.split('.'))


def unwrap(text):
    """A release page shows every line end, so the lines of a paragraph become one; list items, tables and headings stay."""
    return re.sub(r'(?<!\n)\n(?![ \t]*(?:\n|[-*>#|] |\d+\. ))[ \t]*', ' ', text)


def notes(version, changelog, tags, digest):
    """The text for the release page. tags: the versions released before, in any order."""
    parts = re.split(r'^## (\d+\.\d+\.\d+)[ \t]*\n', changelog, flags=re.M)
    sections = list(zip(parts[1::2], (unwrap(p.strip()) for p in parts[2::2])))
    before = [number(t) for t in tags if number(t) < number(version)]
    out = [sections[0][1]]
    if before:
        for v, text in sections[1:]:
            if number(v) > max(before):
                out += ['## Also new since the last release: ' + v, text]
    base = 'Fettle-' + version
    out += ['## Files',
            '- `%s.zip`: %s and `%s`, built from the commit of this release with `dev/package.py`.\n'
            '- `%s.zip.sha256`: the zip\'s SHA-256, for `sha256sum -c`.\n'
            '- `Fettle.ps1` and `SHA256SUMS`: the tool on its own and its SHA-256.'
            % (base, ', '.join('`%s`' % f for f in FILES[:-1]), FILES[-1], base),
            'Check the file before running it: `(Get-FileHash .\\Fettle.ps1).Hash` should be `%s`, the line in `SHA256SUMS`. Then '
            'start with `.\\Fettle.ps1 -Doctor`; the README\'s Quick start has the safe order.' % digest]
    return '\n\n'.join(out) + '\n'


def main():
    ap = argparse.ArgumentParser(description='Build the release package of Fettle from a commit.')
    ap.add_argument('--rev', default='HEAD', help='the commit to package (default HEAD)')
    ap.add_argument('--out', default=os.path.join(REPO, 'dist'), help='output folder (default dist/)')
    a = ap.parse_args()

    commit = git('rev-parse', '--verify', a.rev + '^{commit}').decode('ascii').strip()
    stamp = int(git('log', '-1', '--format=%ct', commit).decode('ascii').strip())
    files = {name: git('show', '%s:%s' % (commit, name)) for name in FILES}
    version = check(files)

    # Zip dates are local time with two-second steps and start in 1980; the commit's UTC time is used as it is.
    t = time.gmtime(stamp)
    date_time = (max(t.tm_year, 1980), t.tm_mon, t.tm_mday, t.tm_hour, t.tm_min, t.tm_sec - t.tm_sec % 2)
    os.makedirs(a.out, exist_ok=True)
    base = 'Fettle-%s' % version
    zpath = os.path.join(a.out, base + '.zip')
    with zipfile.ZipFile(zpath, 'w') as z:
        for name in FILES:
            info = zipfile.ZipInfo('%s/%s' % (base, name), date_time)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.create_system = 0
            info.external_attr = 0
            z.writestr(info, files[name], compresslevel=9)
    zdigest = hashlib.sha256(open(zpath, 'rb').read()).hexdigest()
    with open(zpath + '.sha256', 'w', encoding='ascii', newline='\n') as f:
        f.write('%s  %s\n' % (zdigest, base + '.zip'))
    for name in ('Fettle.ps1', 'SHA256SUMS'):
        with open(os.path.join(a.out, name), 'wb') as f:
            f.write(files[name])
    tags = re.findall(r'^v(\d+\.\d+\.\d+)$', git('tag', '--list', 'v*', '--merged', commit).decode('ascii'), re.M)
    text = notes(version, files['CHANGELOG.md'].decode('utf-8'), tags, hashlib.sha256(files['Fettle.ps1']).hexdigest())
    with open(os.path.join(a.out, 'release-notes-%s.md' % version), 'w', encoding='utf-8', newline='\n') as f:
        f.write(text)

    # Read the zip back: every file as committed, and Fettle.ps1 still matching SHA256SUMS.
    with zipfile.ZipFile(zpath) as z:
        for name in FILES:
            if z.read('%s/%s' % (base, name)) != files[name]:
                sys.exit('%s in the zip is not what was committed' % name)
    print('Fettle %s from %s' % (version, commit[:12]))
    for name in (base + '.zip', base + '.zip.sha256', 'Fettle.ps1', 'SHA256SUMS'):
        p = os.path.join(a.out, name)
        print('  %-26s %9d bytes' % (name, os.path.getsize(p)))
    print('  zip SHA-256 %s' % zdigest)
    print('  Fettle.ps1 SHA-256 %s' % hashlib.sha256(files['Fettle.ps1']).hexdigest())


if __name__ == '__main__':
    main()
