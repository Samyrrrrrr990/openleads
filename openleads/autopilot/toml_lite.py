"""
A small TOML reader for ``constitution.toml``, the same on every Python from 3.8 up.

It reads the part of TOML a rules file needs: ``[tables]`` (dotted names too),
``key = value`` with bare or quoted keys, basic and literal strings, integers, floats,
booleans, arrays (across lines, with comments and a trailing comma) and inline tables.
Anything else (dates, multi-line strings, arrays of tables) is an error naming its
line, never a guess: a rules file that reads differently than it looks is worse than
one that doesn't read at all.
"""
from __future__ import annotations

import re

_BARE = re.compile(r"[A-Za-z0-9_-]+")
_ATOM = re.compile(r"[^\s,\]}#]+")
_DIGITS = r"(?:0|[1-9](?:_?[0-9])*)"
_INT = re.compile(rf"[+-]?{_DIGITS}")
_FLOAT = re.compile(rf"[+-]?{_DIGITS}(?:\.[0-9](?:_?[0-9])*)?(?:[eE][+-]?[0-9](?:_?[0-9])*)?")
_HEX = re.compile(r"[0-9A-Fa-f]+")
_ESCAPES = {"b": "\b", "t": "\t", "n": "\n", "f": "\f", "r": "\r", '"': '"', "\\": "\\"}


class TOMLError(ValueError):
    """The text isn't TOML this reader understands; the message names the line."""


def parse(text: str) -> dict:
    """``text`` as nested dicts and lists. Raises :class:`TOMLError`."""
    return _Parser(text).parse()


class _Parser:
    def __init__(self, text: str):
        self.s = (text or "").replace("\r\n", "\n")
        self.i = 0
        self.root: dict = {}
        self.tables: set = set()

    # --- position and errors ---------------------------------------------------------- #
    def err(self, message: str):
        line = self.s.count("\n", 0, min(self.i, len(self.s))) + 1
        raise TOMLError(f"line {line}: {message}")

    def peek(self) -> str:
        return self.s[self.i] if self.i < len(self.s) else ""

    def spaces(self) -> None:
        while self.peek() in (" ", "\t") and self.peek():
            self.i += 1

    def comment(self) -> None:
        if self.peek() == "#":
            while self.peek() not in ("\n", ""):
                self.i += 1

    def end_of_line(self) -> None:
        self.spaces()
        self.comment()
        if self.peek() == "\n":
            self.i += 1
        elif self.peek():
            self.err(f"unexpected {self.peek()!r} after the value")

    def blank(self) -> None:
        """Spaces, comments and newlines (between lines, and inside arrays)."""
        while True:
            self.spaces()
            self.comment()
            if self.peek() != "\n":
                return
            self.i += 1

    # --- structure -------------------------------------------------------------------- #
    def parse(self) -> dict:
        table = self.root
        while True:
            self.blank()
            if not self.peek():
                return self.root
            if self.peek() == "[":
                table = self.header()
            else:
                path = self.key()
                self.spaces()
                if self.peek() != "=":
                    self.err("expected = after the key")
                self.i += 1
                self.spaces()
                self.assign(table, path, self.value())
            self.end_of_line()

    def header(self) -> dict:
        if self.s.startswith("[[", self.i):
            self.err("arrays of tables ([[...]]) aren't supported here")
        self.i += 1
        path = self.key()
        self.spaces()
        if self.peek() != "]":
            self.err("expected ] at the end of the table name")
        self.i += 1
        name = tuple(path)
        if name in self.tables:
            self.err(f"[{'.'.join(path)}] appears twice")
        self.tables.add(name)
        return self.descend(self.root, path)

    def descend(self, table: dict, path) -> dict:
        for k in path:
            table = table.setdefault(k, {})
            if not isinstance(table, dict):
                self.err(f"{k} already holds a value, not a table")
        return table

    def assign(self, table: dict, path, value) -> None:
        t = self.descend(table, path[:-1])
        if path[-1] in t:
            self.err(f"{path[-1]} is set twice")
        t[path[-1]] = value

    def key(self) -> list:
        parts = []
        while True:
            self.spaces()
            c = self.peek()
            if c == '"':
                parts.append(self.basic())
            elif c == "'":
                parts.append(self.literal())
            else:
                m = _BARE.match(self.s, self.i)
                if not m:
                    self.err("expected a key")
                parts.append(m.group())
                self.i = m.end()
            self.spaces()
            if self.peek() != ".":
                return parts
            self.i += 1

    # --- values ----------------------------------------------------------------------- #
    def value(self):
        c = self.peek()
        if c == '"':
            if self.s.startswith('"""', self.i):
                self.err("multi-line strings aren't supported here")
            return self.basic()
        if c == "'":
            if self.s.startswith("'''", self.i):
                self.err("multi-line strings aren't supported here")
            return self.literal()
        if c == "[":
            return self.array()
        if c == "{":
            return self.inline()
        return self.atom()

    def basic(self) -> str:
        self.i += 1
        out = []
        while True:
            c = self.peek()
            if c in ("", "\n"):
                self.err("a string isn't closed (a \" is missing)")
            self.i += 1
            if c == '"':
                return "".join(out)
            if c != "\\":
                out.append(c)
                continue
            e = self.peek()
            self.i += 1
            if e in _ESCAPES:
                out.append(_ESCAPES[e])
            elif e in ("u", "U"):
                n = 4 if e == "u" else 8
                digits = self.s[self.i:self.i + n]
                if len(digits) != n or not _HEX.fullmatch(digits):
                    self.err(f"\\{e} needs {n} hex digits")
                out.append(chr(int(digits, 16)))
                self.i += n
            else:
                self.err(f"unknown escape \\{e}")

    def literal(self) -> str:
        self.i += 1
        start = self.i
        while self.peek() not in ("'", "\n", ""):
            self.i += 1
        if self.peek() != "'":
            self.err("a string isn't closed (a ' is missing)")
        self.i += 1
        return self.s[start:self.i - 1]

    def array(self) -> list:
        self.i += 1
        out = []
        while True:
            self.blank()
            if self.peek() == "]":
                self.i += 1
                return out
            out.append(self.value())
            self.blank()
            if self.peek() == ",":
                self.i += 1
            elif self.peek() == "]":
                self.i += 1
                return out
            else:
                self.err("expected , or ] in the list")

    def inline(self) -> dict:
        self.i += 1
        table: dict = {}
        self.spaces()
        if self.peek() == "}":
            self.i += 1
            return table
        while True:
            path = self.key()
            if self.peek() != "=":
                self.err("expected = after the key")
            self.i += 1
            self.spaces()
            self.assign(table, path, self.value())
            self.spaces()
            if self.peek() == ",":
                self.i += 1
            elif self.peek() == "}":
                self.i += 1
                return table
            else:
                self.err("expected , or } in the inline table")

    def atom(self):
        m = _ATOM.match(self.s, self.i)
        if not m:
            self.err("expected a value")
        tok = m.group()
        if tok in ("true", "false"):
            value = tok == "true"
        elif _INT.fullmatch(tok):
            value = int(tok.replace("_", ""))
        elif _FLOAT.fullmatch(tok):
            value = float(tok.replace("_", ""))
        else:
            self.err(f"{tok} isn't a value this file can hold (text needs quotes)")
        self.i = m.end()
        return value
