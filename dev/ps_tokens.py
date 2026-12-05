#!/usr/bin/env python3
"""A PowerShell tokenizer for audits when no PowerShell is available. Stdlib only.

Not a parser. It splits source into tokens that keep their text and offsets:
  comment, newline, string (sq, dq, here-sq, here-dq; with the $( ) code ranges inside expandable ones),
  variable, number, dash (-Name: a parameter in argument mode, an operator in expression mode),
  word (command names, keywords, member names, type names), and punctuation.
Backtick line continuations are whitespace. The audit decides what a token means from its context.
"""
import re

PUNCT2 = ('@(', '@{', '$(', '::', '..', '+=', '-=', '*=', '/=', '%=', '++', '--', '2>', '>>', '&&', '||')
PUNCT1 = set('(){}[],;|=.+*/%!<>&:@?')
WORD_RE = re.compile(r'[A-Za-z0-9_][A-Za-z0-9_\-\.\\:]*')
DASH_RE = re.compile(r'-[A-Za-z_][A-Za-z0-9_]*:?')
NUM_RE = re.compile(r'(0x[0-9A-Fa-f]+|\d+(\.\d+)?([eE][+-]?\d+)?)([lLdD]|[kKmMgGtTpP][bB])?')
VAR_RE = re.compile(r'\$(\{[^}]*\}|[A-Za-z_][A-Za-z0-9_]*:[A-Za-z_][A-Za-z0-9_]*|[A-Za-z_][A-Za-z0-9_]*|[_?$^])')


class Tok:
    """One token: kind, text, start and end offsets, line, ws (whitespace came before it) and, for an
    expandable string, sub (the code ranges of its $( ) parts)."""
    __slots__ = ('kind', 'text', 'start', 'end', 'line', 'ws', 'sub')

    def __init__(self, kind, text, start, end, line, ws, sub=None):
        """Stores the fields as given."""
        self.kind, self.text, self.start, self.end, self.line, self.ws, self.sub = kind, text, start, end, line, ws, sub

    def __repr__(self):
        """kind:'text'@line, for debugging."""
        return f'{self.kind}:{self.text!r}@{self.line}'


class Tokenizer:
    """Splits PowerShell source into Tok objects in one pass. problems collects what it could not lex,
    such as an unterminated string."""
    def __init__(self, src):
        """src is the whole source; tokens and problems start empty."""
        self.s = src
        self.n = len(src)
        self.toks = []
        self.problems = []
        self._lines = None

    def line_of(self, i):
        """The 1-based line of an offset (binary search over the newline offsets, found on first use)."""
        if self._lines is None:
            self._lines = [m.start() for m in re.finditer('\n', self.s)]
        import bisect
        return bisect.bisect_right(self._lines, i - 1) + 1

    def add(self, kind, a, b, ws, sub=None):
        """Appends the token for s[a:b]."""
        self.toks.append(Tok(kind, self.s[a:b], a, b, self.line_of(a), ws, sub))

    def run(self):
        """Lexes the whole source and returns the tokens."""
        self.lex(0, None)
        return self.toks

    def skip_dq(self, i, quote_end):
        """i is just after the opening quote of "..." (quote_end='"') or after @"\\n (quote_end='"@').
        Returns (end index after the closing quote, list of (start, end) code ranges of $( ) parts)."""
        s, n = self.s, self.n
        subs = []
        while i < n:
            c = s[i]
            if quote_end == '"':
                if c == '`':
                    i += 2
                    continue
                if c in '"\u201c\u201d\u201e':
                    if i + 1 < n and s[i + 1] == '"':
                        i += 2
                        continue
                    return i + 1, subs
            else:
                if c == '\n' and s.startswith('"@', i + 1):
                    return i + 3, subs
                if c == '`':
                    i += 2
                    continue
            if c == '$' and i + 1 < n and s[i + 1] == '(':
                start = i + 2
                j = self.skip_code_group(start)
                subs.append((start, j - 1))
                i = j
                continue
            i += 1
        self.problems.append(f'{self.line_of(i)}: unterminated double-quoted string')
        return n, subs

    def skip_code_group(self, i):
        """i is just after '(' of a $( ) inside a string: returns the index after the matching ')'."""
        s, n = self.s, self.n
        depth = 1
        while i < n:
            c = s[i]
            if c == "'":
                i = self.skip_sq(i + 1)
                continue
            if c == '"':
                i, _ = self.skip_dq(i + 1, '"')
                continue
            if s.startswith('@"', i) and s[i + 2:i + 3] in ('\n', '\r'):
                i, _ = self.skip_dq(s.index('\n', i) + 1, '"@')
                continue
            if s.startswith("@'", i) and s[i + 2:i + 3] in ('\n', '\r'):
                j = s.find("\n'@", i)
                i = n if j < 0 else j + 3
                continue
            if c == '#':
                j = s.find('\n', i)
                i = n if j < 0 else j
                continue
            if c == '`':
                i += 2
                continue
            if c in '({[':
                depth += 1
            elif c in ')}]':
                depth -= 1
                if depth == 0:
                    return i + 1
            i += 1
        return n

    def skip_sq(self, i):
        """The offset just past a single-quoted string that starts at i ('' inside is an escaped
        quote; typographic single quotes count as quotes, as in PowerShell)."""
        s, n = self.s, self.n
        while i < n:
            c = s[i]
            if c in "'\u2018\u2019\u201a\u201b":
                if i + 1 < n and s[i + 1] == "'":
                    i += 2
                    continue
                return i + 1
            i += 1
        self.problems.append(f'{self.line_of(i)}: unterminated single-quoted string')
        return n

    def lex(self, i, stop):
        """Lexes from offset i, adding tokens, until stop (the closing bracket of a $( ) part) or the end."""
        s, n = self.s, self.n
        ws = True
        while i < n:
            c = s[i]
            if c in ' \t\r\f\v\xa0':
                i += 1
                ws = True
                continue
            if c == '`':
                if i + 1 < n and s[i + 1] in '\r\n':
                    i += 2 if s[i + 1] == '\n' else 3
                    ws = True
                    continue
                i += 2
                continue
            if c == '\n':
                self.add('newline', i, i + 1, ws)
                i += 1
                ws = True
                continue
            if s.startswith('<#', i):
                j = s.find('#>', i + 2)
                j = n if j < 0 else j + 2
                self.add('comment', i, j, ws)
                i, ws = j, True
                continue
            if c == '#':
                j = s.find('\n', i)
                j = n if j < 0 else j
                self.add('comment', i, j, ws)
                i, ws = j, True
                continue
            if s.startswith("@'", i) and s[i + 2:i + 3] in ('\n', '\r'):
                j = s.find("\n'@", i)
                j = n if j < 0 else j + 3
                self.add('here-sq', i, j, ws)
                i, ws = j, False
                continue
            if s.startswith('@"', i) and s[i + 2:i + 3] in ('\n', '\r'):
                j, subs = self.skip_dq(s.index('\n', i) + 1, '"@')
                self.add('here-dq', i, j, ws, subs)
                i, ws = j, False
                continue
            if c in "'\u2018\u2019":
                j = self.skip_sq(i + 1)
                self.add('sq', i, j, ws)
                i, ws = j, False
                continue
            if c in '"\u201c\u201d':
                j, subs = self.skip_dq(i + 1, '"')
                self.add('dq', i, j, ws, subs)
                i, ws = j, False
                continue
            if c == '$' and i + 1 < n and s[i + 1] != '(':
                m = VAR_RE.match(s, i)
                if m:
                    self.add('variable', i, m.end(), ws)
                    i, ws = m.end(), False
                    continue
            if c == '-' and i + 1 < n and (s[i + 1].isalpha() or s[i + 1] == '_'):
                m = DASH_RE.match(s, i)
                self.add('dash', i, m.end(), ws)
                i, ws = m.end(), False
                continue
            if c.isdigit() or (c == '.' and i + 1 < n and s[i + 1].isdigit() and ws):
                m = NUM_RE.match(s, i)
                if m and m.end() > i:
                    end = m.end()
                    # a number glued to letters is a word (e.g. 7z.exe, 32bit)
                    if end < n and (s[end].isalpha() or s[end] == '_'):
                        m2 = WORD_RE.match(s, i)
                        self.add('word', i, m2.end(), ws)
                        i, ws = m2.end(), False
                        continue
                    self.add('number', i, end, ws)
                    i, ws = end, False
                    continue
            two = s[i:i + 2]
            if two in PUNCT2:
                self.add('punct', i, i + 2, ws)
                i, ws = i + 2, False
                continue
            if c.isalpha() or c == '_':
                m = WORD_RE.match(s, i)
                end = m.end()
                # a word does not swallow a trailing '.' or '::' member access
                txt = s[i:end]
                while txt.endswith(('.', ':')) and len(txt) > 1:
                    txt = txt[:-1]
                end = i + len(txt)
                self.add('word', i, end, ws)
                i, ws = end, False
                continue
            if c in PUNCT1:
                self.add('punct', i, i + 1, ws)
                i, ws = i + 1, False
                continue
            self.add('other', i, i + 1, ws)
            i, ws = i + 1, False
        return i


def tokenize(src):
    """Tokenizes src; returns (tokens, problems)."""
    t = Tokenizer(src)
    return t.run(), t.problems
