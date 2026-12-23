#!/usr/bin/env python3
"""vacuity_ci: if this check failed, would your CI notice?

Reads GitHub Actions workflow files. For every step that runs a check it knows (pytest, ruff, npm test, make check, ...) it works out whether the
step would still go green if that check failed. It never runs what it reads, and it needs nothing but Python 3.10.

    python3 vacuity_ci.py [PATH ...]      a repository, a workflows folder or workflow files (default: .)
    python3 vacuity_ci.py --selftest

Exit code: 0 looked and found nothing; 1 found a check whose failure would go unnoticed; 2 could not look.
What it was measured against, and what it misses: CI001/.
"""
from __future__ import annotations

import argparse
import bisect
import json
import os
import re
import shlex
import sys

MARK = "\ue000"  # stands for a ${{ ... }} expression, whose value nobody can know from the file
MAX_PATHS = 4000


class Unreadable(Exception):
    """Something this reader does not know. It is reported, never guessed at."""


# ---------------------------------------------------------------------------------------------------------------- YAML, the part workflows use

class Text(str):
    """A YAML value that remembers where it was written."""
    line = 0
    literal = False  # True for | blocks, whose lines are the file's lines


def text(value, line, literal=False):
    value = Text(value)
    value.line, value.literal = line, literal
    return value


ESCAPES = {"0": "\0", "a": "\a", "b": "\b", "t": "\t", "\t": "\t", "n": "\n", "v": "\v", "f": "\f", "r": "\r", "e": "\x1b", " ": " ", '"': '"',
           "/": "/", "\\": "\\", "N": "\x85", "_": "\xa0", "L": "\u2028", "P": "\u2029"}


class Yaml:
    def __init__(self, source):
        source = source.removeprefix("\ufeff").replace("\r\n", "\n")
        if re.search("[\r\x85\u2028\u2029]", source):
            raise Unreadable("unusual line breaks")
        self.s, self.i, self.names = source, 0, {}
        self.starts = [0] + [m.end() for m in re.finditer("\n", source)]

    def line(self, at=None):
        return bisect.bisect_right(self.starts, self.i if at is None else at)

    def column(self):
        return self.i - self.starts[self.line() - 1]

    def fail(self, why):
        raise Unreadable(f"line {self.line()}: {why}")

    def peek(self, ahead=0):
        return self.s[self.i + ahead:self.i + ahead + 1]

    def marker(self, mark):
        return self.s.startswith(mark, self.i) and self.column() == 0 and self.peek(3) in ("", " ", "\n")

    def done(self):
        return self.i >= len(self.s) or self.marker("---") or self.marker("...")

    def dash(self):
        return self.peek() == "-" and self.peek(1) in ("", " ", "\n")

    def gap(self):
        """Skip spaces, comments and empty lines. True if this crossed into another line."""
        crossed = False
        while True:
            while self.peek() == " ":
                self.i += 1
            if self.peek() == "#" and (self.i == 0 or self.s[self.i - 1] in " \n"):
                end = self.s.find("\n", self.i)
                self.i = len(self.s) if end < 0 else end
            if self.peek() != "\n":
                return crossed
            self.i += 1
            crossed = True

    def document(self):
        self.gap()
        if self.peek() == "%":
            self.fail("directive")
        if self.marker("---"):
            self.i += 3
            self.gap()
        if self.done():
            return text("", 1)
        node = self.block(-1)
        self.gap()
        if self.marker("..."):
            self.i += 3
            self.gap()
        if self.i < len(self.s):
            self.fail("unexpected text")
        return node

    def block(self, parent, inline=False):
        """The value that starts here. `parent` is the column of the collection it belongs to."""
        ch, column = self.peek(), self.column()
        if ch == "&":
            name = re.compile(r"&([^\s,\[\]{}]+)").match(self.s, self.i)
            if not name:
                self.fail("anchor")
            self.i = name.end()
            node = self.value(parent)
            self.names[name.group(1)] = node
            return node
        if ch == "*":
            return self.alias()
        if ch == "!":
            self.fail("tag")
        if self.dash():
            if inline:
                self.fail("list on the same line as its key")
            return self.sequence(column)
        if ch in "|>":
            return self.block_text(parent)
        if ch in "[{":
            node = self.flow()
            return self.ends(node)
        key = self.key()
        if key is not None:
            if inline:
                self.fail("a second `key:` on one line")
            return self.mapping(column, key)
        if ch in "'\"":
            return self.ends(self.quoted())
        return self.ends(self.plain(parent))

    def ends(self, node):
        """After a value only a comment or the end of the line may follow."""
        at = self.i
        while self.peek() == " ":
            self.i += 1
        if self.peek() not in ("", "\n") and not (self.peek() == "#" and self.i > at):
            self.fail("unexpected text after a value")
        return node

    def alias(self):
        name = re.compile(r"\*([^\s,\[\]{}]+)").match(self.s, self.i)
        if not name or name.group(1) not in self.names:
            self.fail("alias")
        self.i = name.end()
        rest = re.compile(r" *:").match(self.s, self.i)
        if rest:
            self.fail("alias as a key")
        return self.names[name.group(1)]

    def key(self):
        """If `something:` starts here, read it and stop after the colon. Otherwise stay put."""
        start, first = self.i, self.peek()
        if first in "'\"":
            value, line = self.quoted(), self.line(start)
            after = re.compile(r" *:(?=[ \n]|$)").match(self.s, self.i)
            if after and self.line() == line:
                self.i = after.end()
                return value
            self.i = start
            return None
        j = start
        while j < len(self.s) and self.s[j] != "\n":
            if self.s[j] == ":" and self.s[j + 1:j + 2] in ("", " ", "\n"):
                if first in ",[]{}#&*!|>%@`?" or not self.s[start:j].strip():
                    self.fail("unusual key")
                self.i = j + 1
                return text(self.s[start:j].rstrip(" "), self.line(start))
            if self.s[j] == "#" and j > start and self.s[j - 1] == " ":
                return None
            if self.s[j] == "\t":
                self.fail("tab")
            j += 1
        return None

    def mapping(self, column, key):
        result = {}
        while True:
            result[key] = self.value(column)
            self.gap()
            if self.done() or self.column() < column:
                return result
            if self.column() > column or self.dash():
                self.fail("unexpected indentation")
            key = self.key()
            if key is None:
                self.fail("expected `key:`")

    def value(self, column):
        crossed = self.gap()
        if self.done():
            return text("", self.line())
        if not crossed:
            return self.block(column, inline=True)
        if self.column() > column or (self.column() == column and self.dash()):
            return self.block(column)
        return text("", self.line())

    def sequence(self, column):
        result = []
        while True:
            self.i += 1
            crossed = self.gap()
            if self.done() or (crossed and self.column() <= column):
                result.append(text("", self.line()))
            else:
                result.append(self.block(column))
            self.gap()
            if self.done() or self.column() < column:
                return result
            if self.column() > column:
                self.fail("unexpected indentation")
            if not self.dash():
                return result

    def block_text(self, parent):
        folded = self.peek() == ">"
        head = re.compile(r"[|>]([+-]?)([1-9]?)([+-]?)(?: +#[^\n]*| *)(\n|$)").match(self.s, self.i)
        if not head or (head.group(1) and head.group(3)):
            self.fail("block header")
        chomp, least = head.group(1) or head.group(3), max(parent + 1, 1)
        self.i = head.end()
        first = self.line()
        indent = least + int(head.group(2)) - 1 if head.group(2) else 0
        lines, at = [], self.i
        while at < len(self.s):
            end = self.s.find("\n", at)
            raw, broken = (self.s[at:], False) if end < 0 else (self.s[at:end], True)
            spaces = len(raw) - len(raw.lstrip(" "))
            if not indent and spaces < len(raw):
                if spaces < least:
                    break
                if any(len(blank) > spaces for blank, _ in lines):
                    self.fail("block starts with a deeper blank line")
                indent = spaces
            if spaces < len(raw) and spaces < indent:
                break
            if spaces == len(raw) and not broken:
                at = len(self.s)
                break
            lines.append((raw, broken))
            at = len(self.s) if end < 0 else end + 1
        self.i = at
        out, blank, before, ended = [], 0, None, ""
        for raw, broken in lines:
            body = raw[indent:] if indent and len(raw) > indent else ""
            if not body:
                blank += 1
                continue
            if before is None:
                out.append("\n" * blank)
            elif folded and before[0] not in " \t" and body[0] not in " \t":
                out.append("\n" * blank if blank else " ")
            else:
                out.append("\n" * (blank + 1))
            out.append(body)
            before, blank, ended = body, 0, "\n" if broken else ""
        if chomp != "-":
            out.append(ended)
        if chomp == "+":
            out.append("\n" * blank)
        return text("".join(out), first, literal=not folded)

    def folds(self):
        out = ""
        while True:
            while self.peek() and self.peek() in " \t":
                self.i += 1
            if self.peek() != "\n":
                return out
            out += "\n"
            self.i += 1

    def quoted(self):
        quote, line, out = self.peek(), self.line(), []
        self.i += 1
        while True:
            ch = self.peek()
            if not ch:
                self.fail("unfinished quote")
            if ch == quote:
                if quote == "'" and self.peek(1) == "'":
                    out.append("'")
                    self.i += 2
                    continue
                self.i += 1
                return text("".join(out), line)
            if quote == '"' and ch == "\\":
                code = self.peek(1)
                if code == "\n":
                    self.i += 2
                    out.append(self.folds())
                elif code and code in "xuU":
                    size = {"x": 2, "u": 4, "U": 8}[code]
                    digits = self.s[self.i + 2:self.i + 2 + size]
                    if not re.fullmatch(r"[0-9a-fA-F]{%d}" % size, digits):
                        self.fail("escape")
                    out.append(chr(int(digits, 16)))
                    self.i += 2 + size
                elif code in ESCAPES:
                    out.append(ESCAPES[code])
                    self.i += 2
                else:
                    self.fail("escape")
                continue
            if ch in " \t\n":
                space = re.compile(r"[ \t]*").match(self.s, self.i).group()
                self.i += len(space)
                if self.peek() == "\n":
                    self.i += 1
                    out.append(self.folds() or " ")
                else:
                    out.append(space)
                continue
            out.append(ch)
            self.i += 1

    def plain_line(self, flow):
        start = j = self.i
        while j < len(self.s) and self.s[j] != "\n":
            ch, after = self.s[j], self.s[j + 1:j + 2]
            if ch == "\t" or (flow and ch == "?"):
                self.fail("unusual character")
            if ch == "#" and j > start and self.s[j - 1] == " ":
                break
            if ch == ":" and (after in ("", " ", "\n") or (flow and after in ",[]{}")):
                break
            if flow and ch in ",[]{}":
                break
            j += 1
        found = self.s[start:j].rstrip(" ")
        self.i = start + len(found)
        return found

    def plain(self, parent, flow=False):
        ch, after = self.peek(), self.peek(1)
        if ch in ",[]{}#&*!|>'\"%@`" or (ch in "-?:" and (after in ("", " ", "\n") or (flow and after in ",[]{}"))):
            self.fail("unexpected character")
        line, out = self.line(), self.plain_line(flow)
        while True:
            save, breaks = self.i, 0
            while self.peek() and self.peek() in " \n":
                breaks += self.peek() == "\n"
                self.i += 1
            if not breaks or self.done() or self.peek() == "#" or (not flow and self.column() <= parent) or (flow and self.peek() in ",[]{}:"):
                self.i = save
                return text(out, line)
            more = self.plain_line(flow)
            if not more:
                self.fail("unexpected character")
            out += (" " if breaks == 1 else "\n" * (breaks - 1)) + more

    def flow(self):
        opener = self.peek()
        closer, items = ("]", []) if opener == "[" else ("}", {})
        self.i += 1
        while True:
            self.gap()
            if self.peek() == closer:
                self.i += 1
                return items
            item = self.flow_value()
            self.gap()
            if opener == "{":
                if not isinstance(item, str):
                    self.fail("complex key")
                items[item] = text("", self.line())
                if self.peek() == ":":
                    self.i += 1
                    self.gap()
                    if self.peek() not in (",", "}"):
                        items[item] = self.flow_value()
                        self.gap()
            else:
                if self.peek() == ":":
                    self.fail("pair inside a list")
                items.append(item)
            if self.peek() == ",":
                self.i += 1
            elif self.peek() != closer:
                self.fail("expected `,`")

    def flow_value(self):
        ch = self.peek()
        if ch and ch in "[{":
            return self.flow()
        if ch and ch in "'\"":
            return self.quoted()
        if ch == "*":
            return self.alias()
        return self.plain(-1, flow=True)


def read_yaml(source):
    try:
        return Yaml(source).document()
    except RecursionError:
        raise Unreadable("nested too deeply") from None


# --------------------------------------------------------------------------------------------------------------------- shell, the part scripts use

class Node:
    """A piece of a script. `at` and `end` are positions in its text."""

    def __init__(self, kind, at, **fields):
        self.kind, self.at, self.end = kind, at, at
        self.__dict__.update(fields)


class Word:
    def __init__(self, parts, at, end, raw):
        self.parts, self.at, self.end, self.raw = parts, at, end, raw

    def literal(self):
        """Its text if nothing in it has to be worked out at run time, else None."""
        if any(kind != "lit" or MARK in value for kind, value, _ in self.parts):
            return None
        return "".join(value for _, value, _ in self.parts)


META = " \t\n;|&()<>"
KEYWORD = re.compile(r"(?:if|then|elif|else|fi|for|while|until|do|done|case|esac|select|function|time|\[\[|\{|\}|!)(?=[\s;|&()<>]|$)")
CLOSERS = {"then", "elif", "else", "fi", "do", "done", "esac", "}"}
REDIRECT = re.compile(r"(?:\d+|\{\w+\})?(&>>|&>|<<<|<<-|<<|<&|>&|<>|>>|>\||>(?!\()|<(?!\())")
ASSIGN = re.compile(r"([A-Za-z_]\w*)(\[[^\]]*\])?(\+?)=")


class Shell:
    def __init__(self, source, start=0, end=None):
        self.s, self.i, self.end = source, start, len(source) if end is None else end
        self.waiting = []   # here-documents whose text starts on the next line
        self.comments = []

    def fail(self, why):
        raise Unreadable(f"script line {self.s.count(chr(10), 0, self.i) + 1}: {why}")

    def script(self):
        node = self.list(())
        if self.i < self.end:
            self.fail("unexpected text")
        return node

    def blank(self):
        while self.i < self.end:
            if self.s[self.i] in " \t":
                self.i += 1
            elif self.s.startswith("\\\n", self.i):
                self.i += 2
            elif self.s[self.i] == "#" and (self.i == 0 or self.s[self.i - 1] in META):
                stop = self.s.find("\n", self.i, self.end)
                stop = self.end if stop < 0 else stop
                self.comments.append(self.s[self.i:stop])
                self.i = stop
            else:
                return

    def newline(self):
        self.i += 1
        for word, tabs, body in self.waiting:
            start = self.i
            while True:
                if self.i >= self.end:
                    self.fail("unfinished here-document")
                stop = self.s.find("\n", self.i, self.end)
                stop = self.end if stop < 0 else stop
                line = self.s[self.i:stop]
                self.i = min(stop + 1, self.end)
                if (line.lstrip("\t") if tabs else line) == word:
                    if body:
                        body.raw = self.s[start:self.i]  # its variables count as read by the command
                    break
        self.waiting = []

    def newlines(self):
        while self.op() == "\n":
            self.newline()

    def op(self):
        """The operator that comes next, None before a word, "" at the end."""
        self.blank()
        if self.i >= self.end:
            return ""
        if self.s.startswith("&>", self.i):
            return None
        for sign in (";;&", ";&", ";;", "&&", "||", "|&", ";", "|", "&", "(", ")", "\n"):
            if self.s.startswith(sign, self.i, self.end):
                return sign
        return None

    def keyword(self):
        self.blank()
        found = KEYWORD.match(self.s, self.i, self.end)
        return found.group() if found else None

    def expect(self, sign):
        self.blank()
        if not self.s.startswith(sign, self.i, self.end):
            self.fail(f"expected {sign}")
        self.i += len(sign)

    def list(self, stop):
        node = Node("list", self.i, items=[])
        while True:
            self.newlines()
            sign = self.op()
            if sign == "":
                if stop:
                    self.fail("unfinished command")
                break
            word = self.keyword()
            if sign in stop or word in stop:
                break
            if word in CLOSERS or sign not in (None, "("):
                self.fail(f"unexpected {word or sign}")
            item = self.and_or()
            sign = self.op()
            node.items.append((item, sign == "&"))
            if sign in (";", "&"):
                self.i += 1
            elif sign not in ("\n", "") and sign not in stop:
                self.fail("unexpected text")
        node.end = self.i
        return node

    def and_or(self):
        node = Node("and_or", self.i, parts=[(None, self.pipeline())])
        while self.op() in ("&&", "||"):
            sign = self.op()
            self.i += 2
            self.newlines()
            node.parts.append((sign, self.pipeline()))
        node.end = node.parts[-1][1].end
        return node

    def pipeline(self):
        self.blank()
        node = Node("pipeline", self.i, negated=False, commands=[])
        while self.keyword() in ("!", "time"):
            word = self.keyword()
            self.i += len(word)
            node.negated ^= word == "!"
            self.blank()
            if word == "time" and self.s.startswith("-p ", self.i):
                self.i += 3
        node.commands.append(self.command())
        while self.op() in ("|", "|&"):
            self.i += len(self.op())
            self.newlines()
            node.commands.append(self.command())
        node.end = node.commands[-1].end
        return node

    def command(self):
        self.blank()
        at, word = self.i, self.keyword()
        if self.op() == "(":
            inner = self.arithmetic()
            if inner is not None:
                node = Node("arith", at, raw=inner)
            else:
                self.i += 1
                node = Node("subshell", at, body=self.list((")",)))
                self.expect(")")
        elif word == "{":
            self.i += 1
            node = Node("group", at, body=self.list(("}",)))
            self.expect("}")
        elif word == "[[":
            node = Node("cond", at, raw=self.condition())
        elif word == "if":
            node = Node("if", at, branches=[], other=None)
            while True:
                self.i += len(self.keyword())
                test = self.list(("then",))
                self.expect("then")
                node.branches.append((test, self.list(("elif", "else", "fi"))))
                if self.keyword() != "elif":
                    break
            if self.keyword() == "else":
                self.expect("else")
                node.other = self.list(("fi",))
            self.expect("fi")
        elif word in ("while", "until"):
            self.i += 5
            node = Node(word, at, test=self.list(("do",)))
            self.expect("do")
            node.body = self.list(("done",))
            self.expect("done")
        elif word in ("for", "select"):
            node = self.each(at, word)
        elif word == "case":
            node = self.case(at)
        elif word == "function":
            self.i += 8
            self.blank()
            name = self.word()
            if self.op() == "(":
                self.expect("(")
                self.expect(")")
            self.newlines()
            node = Node("function", at, name=name.raw if name else "", body=self.command())
        else:
            return self.simple()
        node.end = self.i
        node.redirects = self.redirects()
        node.end = max([node.end] + [w.end for _, w in node.redirects])
        return node

    def each(self, at, word):
        self.i += len(word)
        node = Node("for", at, name=None, words=[])
        if self.op() == "(":
            if self.arithmetic() is None:
                self.fail("for")
        else:
            name = self.word()
            node.name = name.literal() if name else self.fail("for")
            self.newlines()
            if re.compile(r"in(?=[\s;]|$)").match(self.s, self.i, self.end):
                self.i += 2
                self.blank()
                while self.op() is None:
                    node.words.append(self.word())
        if self.op() == ";":
            self.i += 1
        self.newlines()
        self.expect("do")
        node.body = self.list(("done",))
        self.expect("done")
        return node

    def case(self, at):
        self.i += 4
        self.blank()
        node = Node("case", at, word=self.word(), clauses=[])
        self.newlines()
        self.expect("in")
        while True:
            self.newlines()
            if self.keyword() == "esac":
                self.i += 4
                return node
            if self.op() == "(":
                self.i += 1
            patterns = []
            while True:
                self.blank()
                pattern = self.word()
                if pattern is None:
                    self.fail("case pattern")
                patterns.append(pattern)
                if self.op() != "|":
                    break
                self.i += 1
            self.expect(")")
            body = self.list((";;", ";&", ";;&", "esac"))
            sign = self.op()
            if sign in (";&", ";;&"):
                self.fail("case that falls through")
            if sign == ";;":
                self.i += 2
            node.clauses.append((patterns, body))

    def arithmetic(self):
        """The text inside (( )), or None if this is not an arithmetic command."""
        if not self.s.startswith("((", self.i, self.end):
            return None
        depth, j = 0, self.i
        while j < self.end:
            depth += {"(": 1, ")": -1}.get(self.s[j], 0)
            j += 1
            if depth == 0:
                if self.s[j - 2:j] != "))":
                    return None
                inner, self.i = self.s[self.i + 2:j - 2], j
                return inner
        return None

    def condition(self):
        start = j = self.i + 2
        while j < self.end:
            ch = self.s[j]
            if ch == "\\":
                j += 2
            elif ch in "'\"":
                close = self.s.find(ch, j + 1, self.end)
                if close < 0:
                    self.fail("unfinished quote")
                j = close + 1
            elif self.s.startswith("]]", j) and self.s[j - 1] in " \t\n" and (j + 2 >= self.end or self.s[j + 2] in META):
                self.i = j + 2
                return self.s[start:j]
            else:
                j += 1
        self.fail("unfinished [[")

    def redirects(self):
        found = []
        while True:
            self.blank()
            sign = REDIRECT.match(self.s, self.i, self.end)
            if not sign:
                return found
            if sign.group().startswith("{"):
                self.fail("a file number kept in a variable")
            self.i = sign.end()
            self.blank()
            word = self.word()
            if word is None:
                self.fail("redirection")
            if sign.group(1) in ("<<", "<<-"):
                body = Word([], word.at, word.end, "")
                self.waiting.append((word.literal() or word.raw, sign.group(1) == "<<-", None if re.search(r"['\"\\]", word.raw) else body))
                found.append(("<<", body))
            else:
                found.append((sign.group(1), word))

    def simple(self):
        node = Node("simple", self.i, assigns=[], words=[], redirects=[])
        while True:
            node.redirects += self.redirects()
            if self.i >= self.end or (self.s[self.i] in META and not re.compile(r"[<>]\(").match(self.s, self.i)):
                break
            word = self.word()
            named = ASSIGN.match(word.raw)
            if not node.words and named and word.parts and word.parts[0][0] == "lit" and not word.parts[0][2]:
                if self.s.startswith("(", self.i, self.end) and word.raw.endswith("="):
                    self.i += 1
                    self.newlines()
                    while self.op() is None:
                        self.word()
                        self.newlines()
                    self.expect(")")
                    node.assigns.append((named.group(1), None, True))
                else:
                    first = (("lit", word.parts[0][1][named.end():], False),)
                    value = Word(list(first) + word.parts[1:], word.at + named.end(), word.end, word.raw[named.end():])
                    node.assigns.append((named.group(1), value, bool(named.group(2) or named.group(3))))
                continue
            node.words.append(word)
            if len(node.words) == 1 and not node.assigns and self.op() == "(":
                self.expect("(")
                self.expect(")")
                self.newlines()
                body = Node("function", node.at, name=word.raw, body=self.command())
                body.end = self.i
                return body
        if not (node.words or node.assigns or node.redirects):
            self.fail("expected a command")
        node.end = max([w.end for w in node.words] + [w.end for _, w in node.redirects] + [w.end for _, w, _ in node.assigns if w] + [node.at])
        return node

    def word(self):
        at, parts = self.i, []
        while self.i < self.end:
            ch = self.s[self.i]
            if ch in "<>" and self.s.startswith("(", self.i + 1, self.end):
                self.i += 2
                parts.append(("sub", self.list((")",)), False))
                self.expect(")")
            elif ch in META:
                break
            elif ch == "\\":
                if self.s.startswith("\\\n", self.i):
                    self.i += 2
                    continue
                parts.append(("lit", self.s[self.i + 1:self.i + 2], True))
                self.i += 2
            elif ch == "'":
                close = self.s.find("'", self.i + 1, self.end)
                if close < 0:
                    self.fail("unfinished quote")
                parts.append(("lit", self.s[self.i + 1:close], True))
                self.i = close + 1
            elif ch == '"':
                self.double(parts)
            elif ch == "$":
                self.dollar(parts, False)
            elif ch == "`":
                self.backtick(parts, False)
            else:
                run = re.compile(r"[^\s;|&()<>\\'\"$`]+").match(self.s, self.i, self.end)
                parts.append(("lit", run.group(), False))
                self.i = run.end()
        return Word(parts, at, self.i, self.s[at:self.i]) if self.i > at else None

    def double(self, parts):
        self.i += 1
        run = []
        while True:
            if self.i >= self.end:
                self.fail("unfinished quote")
            ch = self.s[self.i]
            if ch in "\"$`":
                parts.append(("lit", "".join(run), True))
                run = []
                if ch == '"':
                    self.i += 1
                    return
                (self.dollar if ch == "$" else self.backtick)(parts, True)
            elif ch == "\\":
                after = self.s[self.i + 1:self.i + 2]
                run.append("" if after == "\n" else after if after in "$`\"\\" else ch + after)
                self.i += 2
            else:
                run.append(ch)
                self.i += 1

    def dollar(self, parts, quoted):
        s, i = self.s, self.i
        if s.startswith("$((", i):
            self.i += 1
            inner = self.arithmetic()
            if inner is not None:
                if "\n" in inner:
                    self.fail("$(( )) over several lines")
                parts.append(("arith", inner, quoted))
                return
            self.i = i
        if s.startswith("$(", i):
            self.i += 2
            parts.append(("sub", self.list((")",)), quoted))
            self.expect(")")
        elif s.startswith("${", i):
            depth, j = 0, i + 1
            while j < self.end:
                if s[j] == "\\":
                    j += 1
                elif s[j] in "{}":
                    depth += 1 if s[j] == "{" else -1
                    if not depth:
                        break
                j += 1
            else:
                self.fail("unfinished ${")
            inner = re.fullmatch(r"([A-Za-z_]\w*|[0-9?@*#!$-])(.*)", s[i + 2:j], re.S)
            parts.append(("var", (inner.group(1), inner.group(2)) if inner else ("", s[i + 2:j]), quoted))
            self.i = j + 1
        elif s.startswith("$'", i) and not quoted:
            j = i + 2
            while j < self.end and s[j] != "'":
                j += 2 if s[j] == "\\" else 1
            parts.append(("lit", s[i + 2:j], True))
            self.i = j + 1
        elif s.startswith('$"', i) and not quoted:
            self.i += 1
        else:
            name = re.compile(r"\$([A-Za-z_]\w*|[0-9?@*#!$-])").match(s, i, self.end)
            if name:
                parts.append(("var", (name.group(1), ""), quoted))
                self.i = name.end()
            else:
                parts.append(("lit", "$", quoted))
                self.i += 1

    def backtick(self, parts, quoted):
        j = self.i + 1
        while j < self.end and self.s[j] != "`":
            j += 2 if self.s[j] == "\\" else 1
        if j >= self.end:
            self.fail("unfinished `")
        inner = Shell(self.s, self.i + 1, j)
        parts.append(("sub", inner.script(), quoted))
        self.i = j + 1


def inside(node):
    """Every (node, parent) from here down, the commands inside $( ) included."""
    stack = [(node, None)]
    while stack:
        item, above = stack.pop()
        yield item, above
        flat, words = list(item.__dict__.values()), []
        while flat:
            value = flat.pop()
            if isinstance(value, (list, tuple)):
                flat += value
            elif isinstance(value, Node):
                stack.append((value, item))
            elif isinstance(value, Word):
                words.append(value)
        for word in words:
            stack += [(value, item) for kind, value, _ in word.parts if kind == "sub"]


# ------------------------------------------------------------------------------------------------------------------------ which commands are checks

NAMED = re.compile(r"(?:.*[-_:./])?(?:tests?|unittests?|pytest|checks?|lint|lints|linters?|verify|validate|typecheck|mypy|pyright|flake8|ruff|pylint|"
                   r"eslint|tsc|clippy|coverage|cov|doctests?|e2e|integration|spellcheck)(?:[-_:.].*)?", re.I)
SCRIPT = re.compile(r"(?:.*/)?(?:run[-_]?)?(?:all[-_]?|unit[-_]?|integration[-_]?)?(?:tests?|checks?|lint|verify|validate|typecheck)(?:[-_]\w[\w-]*)?"
                    r"\.(?:py|sh|bash|js|mjs|ts|rb|pl)", re.I)
PLAIN = set("""pytest py.test tox nox mypy pyright basedpyright pyre flake8 pylint pycodestyle pydocstyle pyflakes bandit vulture pip-audit codespell
check-manifest deptry jest mocha vitest eslint stylelint tsc ava golangci-lint staticcheck gotestsum govulncheck ctest cpplint rspec rubocop phpunit
phpstan psalm bats shellcheck hadolint yamllint markdownlint markdownlint-cli2 actionlint zizmor ansible-lint tflint checkov kubeconform gitleaks
typos trivy cppcheck semgrep""".split())
FIRST = {"cargo": {"test", "clippy", "check", "nextest", "audit", "deny"}, "go": {"test", "vet"}, "npm": {"test", "t", "audit"}, "yarn": {"test"},
         "pnpm": {"test", "audit"}, "bun": {"test"}, "deno": {"test", "lint", "check"}, "dotnet": {"test"}, "swift": {"test"}, "bazel": {"test"},
         "mix": {"test", "credo"}, "meson": {"test"}, "pre-commit": {"run"}, "prek": {"run"}, "twine": {"check"}, "pip": {"check"}, "safety": {"check", "scan"},
         "helm": {"lint"}, "terraform": {"validate"}, "buf": {"lint", "breaking"}, "composer": {"test", "validate"}, "playwright": {"test"},
         "cypress": {"run"}, "biome": {"check", "ci", "lint"}, "mvn": {"test", "verify"}, "gradle": {"test", "check"}, "gradlew": {"test", "check"}}
RUNNERS = {"npm": {"run", "run-script"}, "yarn": {"run", None}, "pnpm": {"run", None}, "bun": {"run"}, "make": {None}, "gmake": {None}, "just": {None},
           "task": {None}, "rake": {None}, "poe": {None}, "invoke": {None}, "inv": {None}, "hatch": {"run", None}, "pdm": {"run", None}, "ninja": {None}}
WRAPPERS = {"sudo": 0, "env": 0, "command": 0, "exec": 0, "nohup": 0, "nice": 0, "stdbuf": 0, "timeout": 1, "xvfb-run": 0, "time": 0, "npx": 0,
            "bunx": 0, "uvx": 0, "xargs": 0, "catchsegv": 0, "unbuffer": 0}
RUN = {"poetry": {"run"}, "uv": {"run"}, "pipenv": {"run"}, "pdm": {"run"}, "hatch": {"run"}, "rye": {"run"}, "pixi": {"run"}, "conda": {"run"},
       "mamba": {"run"}, "micromamba": {"run"}, "pipx": {"run"}, "pnpm": {"exec", "dlx"}, "yarn": {"exec", "dlx", "run"}, "bundle": {"exec"},
       "coverage": {"run"}}
LOOKING = {"--version", "-V", "--help", "-h", "--collect-only", "--co", "--install-types", "--listenvs", "--listenvs-all", "-l", "--notest", "--list",
           "--showconfig", "--dry-run", "install", "init", "--print-config", "--show-settings", "--generate-config", "--fixtures", "autoupdate"}
CODES = {"--exit-zero": None, "--soft-fail": None, "--no-exit-codes": None, "--exit-code": "0", "--issues-exit-code": "0", "--error-exitcode": "0"}


def option(args, *names):
    """The value of the first of these options that is given: "" when it has none, None when it is absent."""
    for n, arg in enumerate(args):
        for name in names:
            if arg == name:
                return (args[n + 1] or "") if n + 1 < len(args) else ""
            if arg and name.startswith("--") and arg.startswith(name + "="):
                return arg[len(name) + 1:]
    return None


# Tools that exit 0 even when they find a problem, and the option that changes it. Every row was run for real: CI001/judge_tools.py
QUIET = {
    "cppcheck": lambda a: option(a, "--error-exitcode") is None and "--error-exitcode=1",
    "clang-format": lambda a: option(a, "--dry-run", "-n") is not None and option(a, "--Werror", "-Werror") is None and "--Werror",
    "black": lambda a: option(a, "--diff") is not None and option(a, "--check") is None and "--check",
    "isort": lambda a: option(a, "--diff", "--df") is not None and option(a, "--check", "--check-only", "-c") is None and "--check-only",
    "autopep8": lambda a: option(a, "--diff", "-d") is not None and option(a, "--exit-code") is None and "--exit-code",
    "semgrep": lambda a: "ci" not in a and option(a, "--error") is None and "--error",
    "zizmor": lambda a: option(a, "--format") == "sarif" and "a second run without `--format sarif`",
    "trivy": lambda a: option(a, "--exit-code") is None and "--exit-code 1",
}


def base(word):
    return re.sub(r"\.(exe|cmd|bat)$", "", os.path.basename(word.replace("\\", "/")))


def check_name(words):
    """What this command checks with, or None. `words` are its literal words, None for a word that is worked out at run time."""
    if not words or words[0] is None:
        return None
    first, args = base(words[0]), words[1:]
    if first == "command" and args[:1] in (["-v"], ["-V"]):
        return None
    after = None
    if first in WRAPPERS:
        after = args[:]
        skip = WRAPPERS[first]
        while after and skip and after[0] is not None:
            skip -= not after[0].startswith("-")
            after = after[1:]
    elif first in RUN and args and args[0] in RUN[first]:
        after = args[1:]
        if first == "coverage" and "-m" in after:
            after = ["python"] + after[after.index("-m"):]
    elif re.fullmatch(r"python[\d.]*|py|pypy[\d.]*", first):
        while args and args[0] and args[0].startswith("-") and args[0] != "-m":
            args = args[2:] if args[0] in ("-X", "-W") else args[1:]
        if args[:1] == ["-m"]:
            module = args[1] if len(args) > 1 else None
            if module in ("unittest", "doctest", "test"):
                return None if LOOKING & set(args[2:]) else module
            return check_name(args[1:])
        if args and args[0] and (SCRIPT.fullmatch(args[0]) or args[0].endswith("manage.py") and args[1:2] == ["test"]):
            return None if {"--help", "--version"} & set(args) else base(args[0])
        return None
    elif first in ("bash", "sh") and args and args[0] and SCRIPT.fullmatch(args[0]):
        return base(args[0])
    if after is not None:
        value = False
        while after:
            if after[0] is not None and not after[0].startswith("-") and not re.match(r"\w+=", after[0]):
                found = check_name(after)
                if found or not value:
                    return found
                value = False
            else:
                value = after[0] is not None and after[0].startswith("-") and "=" not in after[0]
            after = after[1:]
        return None
    if (LOOKING & set(args) or any(a and a.startswith("--list") for a in args)) and not (first == "clang-format" or first in RUNNERS):
        return None
    known = [a for a in args if a is not None and not a.startswith("-")]
    if first in PLAIN:
        return first
    if first == "ruff":
        if args[:1] == ["format"]:
            return "ruff format" if "--check" in args or "--diff" in args else None
        return None if args[:1] in (["clean"], ["rule"], ["server"]) else "ruff"
    if first in ("black", "isort", "clang-format", "autopep8", "prettier", "yapf", "gofmt", "rustfmt", "docformatter"):
        flags = {"black": ("--check", "--diff"), "isort": ("--check", "--check-only", "-c", "--diff", "--df"), "clang-format": ("--dry-run", "-n"),
                 "autopep8": ("--diff", "-d"), "prettier": ("--check", "-c", "--list-different", "-l"), "yapf": ("--diff", "-d")}
        return first if option(args, *flags.get(first, ("--check",))) is not None else None
    if first == "cargo" and args[:1] == ["fmt"]:
        return "cargo fmt" if "--check" in args else None
    if first in ("mvn", "mvnw", "gradle", "gradlew"):
        found = [a for a in known if a.split(":")[-1] in FIRST["gradle"] | FIRST["mvn"]]
        return f"{first} {found[0]}" if found and "-DskipTests" not in args else None
    if first in FIRST and known and known[0] in FIRST[first]:
        return f"{first} {known[0]}"
    if first in RUNNERS:
        for word in RUNNERS[first]:
            names = known[1:2] if word and known[:1] == [word] else known if word is None else []
            for name in names:
                if NAMED.fullmatch(name) and "=" not in name and not re.search(r"install|setup|deps|build|report|badge|upload|clean|fix", name):
                    return f"{first} {name}"
        return None
    if SCRIPT.fullmatch(words[0]) and "/" in words[0]:
        return base(words[0])
    return None


# ---------------------------------------------------------------------------------------- following a script, once with the check passing, once failing

FAILED = "\0failed"  # the exit code of something that failed: some number, but not 0
SAFE = set("echo printf cat tee touch mkdir sleep pwd date ls cp mv rm head tail sort uniq tr cut sed wc column ts nl fold".split())
SETTERS = {"export", "local", "declare", "typeset", "readonly"}
SURE = {"echo", "printf", "date", "pwd", "sleep"}  # of these, the ones that succeed whatever was changed before
WRITES = {"tee", "touch", "mkdir", "cp", "mv", "rm"}  # and the ones that change files; sed and sort do with an option
LOOKS = set("""grep egrep fgrep zgrep diff cmp comm which type jq stat du df file basename dirname seq expr uname whoami id hostname printenv tree nproc free ps pgrep
less more od xxd strings paste join rev tac md5sum sha1sum sha256sum readlink realpath getconf locale tty groups command""".split())  # change nothing by themselves
SEEN_BY_ALL = {"PATH", "HOME", "IFS", "CDPATH", "TMPDIR", "LANG", "LC_ALL", "BASH_ENV", "ENV", "SHELLOPTS", "BASHOPTS", "POSIXLY_CORRECT", "GLOBIGNORE", "TZ"}
MOVING = {"RANDOM", "SRANDOM", "SECONDS", "EPOCHSECONDS", "EPOCHREALTIME", "_"}  # never the same twice
SETS = re.compile(r"\+\+|--|<<=|>>=|(?<![=!<>])=(?!=)")  # arithmetic that changes a variable
PRINTS = set("echo printf cat date pwd ls head tail sleep true :".split())  # all that a handler on ERR, DEBUG or RETURN may do to be passed over
TIDIES = PRINTS | set("rm rmdir mv cp mkdir touch cd pushd popd kill pkill killall docker docker-compose podman".split())  # and one on EXIT


class Leave(Exception):
    """The shell ends here with this status."""


class Return(Exception):
    pass


class Loop(Exception):
    pass


class Maybe:
    """The status of something nobody can work out from the file. `linked`: it may depend on what the check found."""

    def __init__(self, key, linked):
        self.key, self.linked = key, linked


class Every(list):
    """Succeeds only if all of these do: a pipe with pipefail."""


class Opposite:
    def __init__(self, of):
        self.of = of


class Env:
    def __init__(self, e, pipefail):
        self.e, self.pipefail, self.vars, self.functions, self.last, self.pipes = e, pipefail, {}, {}, 0, [0]

    def copy(self):
        new = Env(self.e, self.pipefail)
        new.vars, new.functions, new.last, new.pipes = dict(self.vars), dict(self.functions), self.last, self.pipes
        return new


class Walk:
    """One way through a script. `choices` says how each unknown came out; the ones after that succeed and are noted in `made`."""

    def __init__(self, script, target, traces, flags, choices=(), always=()):
        self.script, self.target, self.traces, self.flags, self.choices, self.always = script, target, traces, flags, choices, always
        self.made, self.known, self.reached = [], {}, False

    def green(self, failing):
        self.failing, self.count, self.background, self.captured, self.depth, self.reading, self.sheltered = failing, {}, False, None, 0, False, 0
        self.world, self.fed, self.exported, self.files = 0, 0, set(SEEN_BY_ALL), set()
        if not failing:
            self.then = {}  # what the world was like at each command while the check passed
        env = Env(self.flags[0] or "e" in self.always, self.flags[1] or "pipefail" in self.always)
        try:
            status = self.do_list(self.script, env, False)
        except (Leave, Return) as end:
            status = end.args[0]
        except Loop:
            status = 0
        return self.ok(status, sure=True)

    def ok(self, status, sure=False):
        """Did it succeed? With `sure`, failing would turn the step red: while the check passes, that way is of no interest."""
        if isinstance(status, int):
            return status == 0
        if isinstance(status, Opposite):
            return not self.ok(status.of)
        if isinstance(status, Every):
            return all([self.ok(s, sure) for s in status])
        key = (self.failing, status.key) if status.linked else status.key
        if key not in self.known:
            if sure and not self.failing and not self.sheltered:
                self.known[key] = True
            else:
                at = len(self.made)
                self.made.append(self.choices[at] if at < len(self.choices) else True)
                self.known[key] = self.made[at]
        return self.known[key]

    def holds(self, node):
        return node.at <= self.target.at < node.end

    def unknown(self, node, linked=False, raw="", env=None):
        """The same unknown in both runs only if everything it is made from is the same in both, and nothing else was changed before it in only one of them."""
        self.count[node.at] = self.count.get(node.at, 0) + 1
        return Maybe((node.at, self.count[node.at], self.stamps(raw, env), self.world, self.fed), linked or self.reading)

    def stamps(self, raw, env):
        """What the variables named in here hold."""
        if env is None or not raw:
            return ()
        codes = [(code, self.variable(code, "", env, 0)[0]) for code in ("?", "PIPESTATUS") if re.search(r"\$\{?" + re.escape(code), raw)]
        return tuple(codes + [(name, env.vars[name]) for name in sorted(set(re.findall(r"[A-Za-z_]\w*", raw)) & set(env.vars))])

    def change(self, at, *what):
        """A file, the directory, an option: something is different from here on, and whatever is unknown after it may come out otherwise."""
        self.world = hash((self.world, at, what))

    def only_now(self, at, what):
        """Is this done only because the check failed?"""
        if not self.failing:
            self.then[at, what] = True
        return self.failing and (at, what) not in self.then

    def write(self, node, values, linked, env):
        """The files a command writes through its redirections."""
        for sign, word in getattr(node, "redirects", None) or ():
            name = word.literal()
            if ">" not in sign or name in ("/dev/null", "/dev/stderr", "/dev/stdout", "/dev/tty") or "GITHUB_STEP_SUMMARY" in word.raw or (sign == ">&" and re.fullmatch(r"\d*-?", name or "")):
                continue
            self.files.add(word.raw)
            self.change(node.at, word.raw, values, self.stamps(self.whole_text(node), env), linked and not self.reading and self.failing)

    def whole_text(self, node):
        return self.source[node.at:node.end] + "".join("\n" + word.raw for sign, word in getattr(node, "redirects", None) or () if sign == "<<")

    def taken(self, node, first, values, linked, env):
        """A command that is taken to succeed. Not any more if something was changed before it in only one of the two runs."""
        turn = self.count[node.at, "taken"] = self.count.get((node.at, "taken"), 0) + 1
        before, text = self.world, self.whole_text(node)
        flags = [w.raw for w in node.words[1:] if w.raw.startswith("-")]
        if first in WRITES or first == "sed" and any(re.match(r"-\w*i|--in-place", f) for f in flags) or first == "sort" and any(re.match(r"-\w*o|--output", f) for f in flags) or \
                first == "awk" and re.search(r">\s*\"", text):
            self.files |= {w.raw for w in node.words[1:] if not w.raw.startswith("-")}
            self.change(node.at, turn, tuple(values), self.stamps(text, env), linked and not self.reading and self.failing)
        if first in SURE:
            return 0
        if not self.failing:
            self.then[node.at, turn, "world"] = before
        return 0 if self.then.get((node.at, turn, "world"), before) == before else self.unknown(node, linked, text, env)

    def touches(self, raw, env):
        return any(trace in raw for trace in self.traces) or any(
            linked and re.search(r"\b%s\b" % re.escape(name), raw) for name, (_, linked, _) in env.vars.items())

    # -- values

    def variable(self, name, rest, env, at):
        if name == "?":
            return ("0" if self.ok(env.last) else FAILED), False
        if name == "PIPESTATUS":
            which = re.fullmatch(r"\[(\d+)\]", rest or "[0]")
            if which and int(which.group(1)) < len(env.pipes):
                return ("0" if self.ok(env.pipes[int(which.group(1))]) else FAILED), False
            return None, True
        if name == "!":
            return None, self.background
        if name in MOVING:
            return None, True
        given = re.fullmatch(r":?=(.*)", rest, re.S)
        if given:  # ${x:=1} sets x when it is empty
            value, linked, _ = env.vars.get(name, (None, False, None))
            if value in (None, ""):
                self.put(env, name, given.group(1) if value == "" and re.fullmatch(r"[\w.-]*", given.group(1)) else None, linked, at, rest)
            return env.vars[name][0], linked
        if name in env.vars:
            value, linked, _ = env.vars[name]
            default = re.fullmatch(r":?-(\w*)", rest)
            if default and value == "":
                return default.group(1), linked
            return (value if not rest or default else None), linked
        return None, False

    def expand(self, word, env):
        """(its text or None, does it depend on the check). Runs what is inside $( )."""
        out, linked = [], False
        for kind, value, quoted in word.parts:
            if kind == "lit":
                out.append(None if MARK in value or (not quoted and re.search(r"[*?\[]", value)) else value)
            elif kind == "var":
                piece, dep = self.variable(*value, env, word.at)
                out.append(piece)
                linked |= dep
            elif kind == "sub":
                self.captured = self.capture(value, env)
                out.append(None)
                linked |= self.holds(value) or self.touches(self.target_text(value), env)
            else:
                if SETS.search(value):
                    self.do_arith(Node("arith", word.at, raw=value), env, True)
                    linked |= self.touches(value, env)
                    out.append(None)
                    continue
                known = self.number(value, env)
                linked |= known is None and self.touches(value, env)
                out.append(None if known is None else str(known))
        linked |= any(trace in word.raw for trace in self.traces)
        return (None if None in out else "".join(out)), linked

    def target_text(self, node):
        return self.source[node.at:node.end]

    def capture(self, node, env):
        sub = env.copy()
        sub.e = "e" in self.always
        return self.shell(node, sub, False)

    def shell(self, node, env, ignore):
        """Run in a shell of its own: leaving it does not leave the step."""
        try:
            return self.do_list(node, env, ignore)
        except (Leave, Return) as end:
            return end.args[0]
        except Loop:
            return 0

    def put(self, env, name, value, linked, at, raw=""):
        """Give a variable a value. An unknown one is stamped with its origin, so that two unknowns are only equal when they come from the same place."""
        self.count[at, name] = self.count.get((at, name), 0) + 1
        env.vars[name] = (value, linked, None if value is not None else (at, self.count[at, name], self.stamps(f"{raw} {name}", env), self.world, self.fed))
        if name in self.exported or "*" in self.exported:
            self.change(at, name, env.vars[name])

    def assign(self, env, name, value, odd, at, raw=""):
        before = env.vars.get(name, ("", False, None))[1]
        found, linked = (None, False) if value is None else self.expand(value, env)
        self.put(env, name, None if odd else found, linked or (odd and before), at, value.raw if value else raw)

    # -- structure

    def do_list(self, node, env, ignore):
        status = 0
        for item, background in node.items:
            if background:
                self.shell(Node("list", item.at, items=[(item, False)]), env.copy(), True)
                self.background |= self.holds(item)
                self.change(item.at, "in the background")
                status = 0
            else:
                status = self.do_and_or(item, env, ignore)
            env.last = status
        return status

    def do_and_or(self, node, env, ignore):
        parts = node.parts
        status = self.do_pipeline(parts[0][1], env, ignore or len(parts) > 1)
        for n, (sign, pipe) in enumerate(parts[1:], 1):
            env.last = status
            if sign == "||" and not isinstance(status, int) and self.harmless(pipe):
                status = 0
            elif self.ok(status) == (sign == "&&"):
                status = self.do_pipeline(pipe, env, ignore or n < len(parts) - 1)
        env.last = status
        return status

    def harmless(self, pipe):
        only = pipe.commands[0]
        return len(pipe.commands) == 1 and not pipe.negated and only.kind == "simple" and only.words and \
            only.words[0].literal() in ("true", ":", "echo", "printf") and not self.holds(pipe) and self.leaves_alone(pipe, PRINTS, Env(False, False))

    def do_pipeline(self, node, env, ignore):
        quiet = ignore or node.negated
        if len(node.commands) == 1:
            only = node.commands[0]
            if only.kind != "simple":
                self.write(only, (), self.holds(only), env)
            status = getattr(self, "do_" + only.kind)(only, env, quiet)
            stops = only.kind in ("simple", "subshell", "cond", "arith")  # bash: other compound commands do not trigger -e by themselves,
            env.pipes = [status] if stops else env.pipes                    # and leave PIPESTATUS as their last inner command set it
        else:
            ends, before, fed = [], self.reading, self.fed
            for command in node.commands:
                one = Node("list", command.at, items=[(Node("and_or", command.at, parts=[(None, Node(
                    "pipeline", command.at, negated=False, commands=[command]))]), False)])
                lost = not env.pipefail and command is not node.commands[-1]
                self.sheltered += lost  # -e ends only this part of the pipe here, and nobody hears of it
                ends.append(self.shell(one, env.copy(), quiet))
                self.sheltered -= lost
                self.reading |= self.holds(command)  # what comes next in the pipe reads what the check wrote, and may fail because of it
                self.fed = hash((self.fed, command.at, self.stamps(self.whole_text(command), env)))
            env.pipes, self.reading, self.fed = ends, before, fed
            status, stops = Every(env.pipes) if env.pipefail else env.pipes[-1], True
        if node.negated:
            return Opposite(status) if not isinstance(status, int) else int(status == 0)
        if env.e and not quiet and stops and not self.ok(status, sure=True):
            raise Leave(1)
        return status

    def do_group(self, node, env, ignore):
        return self.do_list(node.body, env, ignore)

    def do_subshell(self, node, env, ignore):
        return self.shell(node.body, env.copy(), ignore)

    def do_function(self, node, env, ignore):
        env.functions[node.name] = node.body
        return 0

    def do_if(self, node, env, ignore):
        for test, body in node.branches:
            if self.ok(self.do_list(test, env, True)):
                return self.do_list(body, env, ignore)
        return self.do_list(node.other, env, ignore) if node.other else 0

    def do_while(self, node, env, ignore):
        if self.ok(self.do_list(node.test, env, True)) == (node.kind == "until"):
            return 0
        try:
            status, left = self.do_list(node.body, env, ignore), False
        except Loop as end:
            status, left = 0, end.args[0] == "break"
        if not left and (self.holds(node.test) or self.target_text(node.test).strip(" \n;") in ("true", ":", "false", "1", "[ 1 ]")):
            raise Unreadable("a loop that may never end")
        return status

    do_until = do_while

    def do_for(self, node, env, ignore):
        if node.name:
            self.put(env, node.name, None, False, node.at)
        for word in node.words:
            self.expand(word, env)
        try:
            return self.do_list(node.body, env, ignore)
        except Loop:
            return 0

    def do_case(self, node, env, ignore):
        value, linked = self.expand(node.word, env)
        for patterns, body in node.clauses:
            texts = [p.literal() for p in patterns]
            if "*" in texts:
                match = True
            elif value not in (None, FAILED) and not any(t is None or re.search(r"[*?\[]", t) for t in texts):
                match = value in texts
            else:
                match = self.ok(self.unknown(node, linked or value == FAILED, node.word.raw, env))
            if match:
                return self.do_list(body, env, ignore)
        return 0

    # -- tests

    def compare(self, left, sign, right):
        """True, False, or None when nobody can say."""
        if left is None or right is None:
            return None
        if FAILED in (left, right):
            other = right if left == FAILED else left
            if other == FAILED or other not in ("0", ""):
                return None
            flipped = {"-lt": "-gt", "-gt": "-lt", "-le": "-ge", "-ge": "-le"}
            sign = sign if left == FAILED else flipped.get(sign, sign)
            return {"-eq": False, "=": False, "==": False, "-ne": True, "!=": True, "-gt": True, "-ge": True, "-lt": False, "-le": False}.get(sign)
        if sign in ("=", "=="):
            return left == right
        if sign == "!=":
            return left != right
        if re.fullmatch(r"-?\d+", left) and re.fullmatch(r"-?\d+", right):
            a, b = int(left), int(right)
            return {"-eq": a == b, "-ne": a != b, "-gt": a > b, "-ge": a >= b, "-lt": a < b, "-le": a <= b}.get(sign)
        return None

    def test(self, node, words, raw, env):
        found = [self.expand(word, env) for word in words]
        values, flip = [value for value, _ in found], False
        while values and words[0].raw == "!":
            values, words, flip = values[1:], words[1:], not flip
        result = None
        if len(values) == 1 and values[0] is not None:
            result = values[0] != ""
        elif len(values) == 2 and words[0].raw in ("-n", "-z") and values[1] is not None:
            result = (values[1] == "") == (words[0].raw == "-z")
        elif len(values) == 3:
            result = self.compare(values[0], words[1].raw, values[2])
        if result is None:
            known = FAILED in values
            return self.unknown(node, known or any(linked for _, linked in found) or self.touches(raw, env), raw, env)
        return int(result == flip)

    def do_cond(self, node, env, ignore):
        words = split(node.raw)
        if "=~" in node.raw:
            self.put(env, "BASH_REMATCH", None, self.touches(node.raw, env), node.at, node.raw)
        if words is None:
            return self.unknown(node, self.touches(node.raw, env) or "$?" in node.raw or "PIPESTATUS" in node.raw, node.raw, env)
        return self.test(node, words, node.raw, env)

    def number(self, raw, env):
        """The value of `5`, `n`, `n + 1` or `n - 1` when it is known."""
        parts = re.fullmatch(r"\s*\$?\{?(\w+)\}?\s*(?:([+-])\s*(\d+))?\s*", raw)
        value = parts and (parts.group(1) if parts.group(1).isdigit() else env.vars.get(parts.group(1), (None,))[0])
        if value is None or not re.fullmatch(r"-?\d*", value) or value == "-":
            return None
        return int(value or 0) + int(f"{parts.group(2) or ''}{parts.group(3) or 0}")

    def do_arith(self, node, env, ignore):
        raw = node.raw.strip()
        step = re.fullmatch(r"(\w+)\s*(\+\+|--)|(\+\+|--)\s*(\w+)|(\w+)\s*([+-])=\s*(\d+)", raw)
        if step:
            name, sign, by = step.group(1) or step.group(4) or step.group(5), (step.group(2) or step.group(3) or step.group(6))[0], step.group(7) or "1"
            old, new = self.number(name, env), self.number(f"{name} {sign} {by}", env)
            if new is not None:
                self.put(env, name, str(new), False, node.at)
                return int((old if step.group(1) else new) == 0)
        given = re.fullmatch(r"(\w+)\s*=\s*(\d+)", raw)
        if given:
            self.put(env, given.group(1), given.group(2), False, node.at)
            return int(int(given.group(2)) == 0)
        simple = re.fullmatch(r"\$?\{?(\w+|\?)\}?\s*(?:(==|!=|>=|<=|>|<)\s*(\d+))?", raw)
        if simple:
            name, sign, right = simple.groups()
            value, linked = (name, False) if name.isdigit() else self.variable(name, "", env, node.at)
            words = {"==": "-eq", "!=": "-ne", ">": "-gt", ">=": "-ge", "<": "-lt", "<=": "-le", None: "-ne"}
            result = self.compare(value, words[sign], right or "0")
            if result is not None:
                return int(not result)
        for name in re.findall(r"(\w+)\s*(?:\+\+|--|[-+*/%]?=(?!=))", raw) + re.findall(r"(?:\+\+|--)\s*(\w+)", raw):
            self.put(env, name, None, env.vars.get(name, ("", False, None))[1], node.at, raw)
        return self.unknown(node, self.touches(raw, env) or "$?" in raw or "PIPESTATUS" in raw, raw, env)

    # -- one command

    def code(self, words, env):
        if not words:
            return env.last
        value, linked = self.expand(words[0], env)
        if value == FAILED:
            return 1
        if value is not None and re.fullmatch(r"-?\d+", value):
            return int(int(value) % 256 != 0)
        return Maybe((words[0].at, "code", self.stamps(words[0].raw, env), self.world, self.fed), linked)

    def do_simple(self, node, env, ignore):
        self.captured = None
        scope = env if not node.words else env.copy()
        for name, value, odd in node.assigns:
            self.assign(scope, name, value, odd, node.at, self.target_text(node))
        for _, word in node.redirects:
            self.expand(word, env)
        if not node.words:
            self.write(node, (), False, env)
            return 0 if self.captured is None else self.captured
        first = node.words[0].literal()
        if first in ("command", "builtin") and node is not self.target and len(node.words) > 1 and not node.words[1].raw.startswith("-"):
            node = Node("simple", node.at, assigns=node.assigns, words=node.words[1:], redirects=node.redirects, end=node.end)
            first = node.words[0].literal()
        if first in ("exit", "return"):
            status = self.code(node.words[1:], env)
            raise Leave(status) if first == "exit" else Return(status)
        if first in ("break", "continue"):
            raise Loop(first)
        if first in ("[", "test"):
            return self.test(node, node.words[1:-1] if first == "[" else node.words[1:], self.target_text(node), env)
        found = [self.expand(word, env) for word in node.words]
        values, linked = [value for value, _ in found], any(dep for _, dep in found)
        text = self.whole_text(node)
        self.write(node, tuple(values), linked or self.touches(text, env), env)
        if node is self.target:
            self.reached = True
            if first == "exec":
                raise Leave(int(self.failing))
            return int(self.failing)
        if first in ("true", ":"):
            return 0
        if first in ("alias", "unalias", "umask", "ulimit", "hash", "shift", "shopt", "enable", "disown"):
            if first == "shopt" and any(re.match(r"-\w*[qp]", w.raw) for w in node.words[1:]):
                return self.unknown(node, linked, text, env)
            if first in ("shopt", "enable") and self.only_now(node.at, text):
                raise Unreadable(f"`{first}` only after a failure")
            if first == "shift" or len(values) > 1:
                self.change(node.at, text, tuple(values))
            return 0
        if first == "false":
            return 1
        if first == "set":
            return self.options(node, values, env)
        if first == "kill" and any("$$" in w.raw or "BASHPID" in w.raw or w.raw == "0" for w in node.words[1:]):
            raise Unreadable("a script that ends its own shell")
        if first == "coproc":
            raise Unreadable("coproc")
        if first in SETTERS:
            flags = "".join(w.raw[1:] for w in node.words[1:] if w.raw.startswith("-"))
            if "n" in flags and first != "export":
                raise Unreadable("a name that stands for another variable")
            if first == "export" and "n" not in flags or "x" in flags:
                names = [m.group() for m in (re.match(r"[A-Za-z_]\w*", w.raw) for w in node.words[1:]) if m]
                self.exported |= set(names)
                self.change(node.at, tuple((name, env.vars.get(name)) for name in names))
            for word in node.words[1:]:
                named = ASSIGN.match(word.raw)
                if named and word.parts[0][0] == "lit":
                    head = (("lit", word.parts[0][1][named.end():], False),)
                    self.assign(env, named.group(1), Word(list(head) + word.parts[1:], word.at, word.end, word.raw[named.end():]), bool(named.group(3)), node.at)
            return 0
        if first == "unset":
            for value in values[1:]:
                if "-f" in values:
                    env.functions.pop(value, None)
                else:
                    self.put(env, value or "", "", False, node.at)
            self.change(node.at, tuple(values))
            return 0
        if first in ("read", "mapfile", "readarray", "getopts"):
            for value in values[1:] + {"read": ["REPLY"], "getopts": ["OPTARG", "OPTIND"]}.get(first, ["MAPFILE"]):
                self.put(env, value or "", None, linked or self.touches(text, env), node.at, text)
            return self.unknown(node, linked, text, env)
        if first == "printf" and values[1:2] == ["-v"] or first == "wait" and "-p" in values:
            at = values.index("-v" if first == "printf" else "-p")
            known, rest = None, values[at + 2:]
            if first == "printf" and rest and None not in rest and FAILED not in rest:  # `printf -v x 1` and `printf -v x %d 1`
                known = rest[0] if len(rest) == 1 and re.fullmatch(r"[\w .-]*", rest[0]) else rest[1] if len(rest) == 2 and rest[0] in ("%s", "%d", "%i") else None
            self.put(env, values[at + 1] if len(values) > at + 1 and values[at + 1] else "", known, linked, node.at, text)
            return 0 if first == "printf" else self.unknown(node, self.background, text, env)
        if first == "let":
            return self.do_arith(Node("arith", node.at, raw=" ".join(w.raw for w in node.words[1:])), env, ignore)
        if first == "trap":
            self.trap([w for w in node.words[1:] if w.raw != "--"], env)
            return 0
        if first == "wait":
            return self.unknown(node, self.background, text, env) if len(values) > 1 else 0
        if first in ("eval", "source", "."):  # it may set anything
            for name in list(env.vars):
                self.put(env, name, None, env.vars[name][1] or linked, node.at, text)
            status = self.unknown(node, linked or self.touches(text, env), text, env)
            self.change(node.at, status.key, linked and self.failing)
            return status
        if first == "exec":
            if len(values) == 1:
                self.change(node.at, text)
                return 0
            raise Leave(self.unknown(node, linked, self.target_text(node), env))
        if first in env.functions:
            self.depth += 1
            if self.depth > 20:
                raise Unreadable("a function that calls itself")
            try:
                return self.do_pipeline(Node("pipeline", node.at, negated=False, commands=[env.functions[first]]), env, ignore)
            except Return as end:
                return end.args[0]
            finally:
                self.depth -= 1
        linked |= self.touches(text, env)
        if first in SAFE or (first == "awk" and "exit" not in text):
            return self.taken(node, first, values, linked, env)
        status = self.unknown(node, linked, text, env)
        if first not in LOOKS:
            self.change(node.at, status.key, tuple(values), linked and not self.reading and self.failing)
        return status

    def trap(self, words, env):
        """A handler can make a failure show (trap 'bad=1' ERR) or hide it (trap 'exit 0' ERR). It is passed over only if it plainly does neither."""
        when = {(w.literal() or "?").upper().removeprefix("SIG") for w in words[1:]} & {"EXIT", "0", "ERR", "DEBUG", "RETURN", "?"}
        if not when or words[0].literal() in ("-", ""):
            return  # it shows or takes back handlers, or waits for a signal
        text = "".join(value if kind == "lit" else "x" for kind, value, _ in words[0].parts)
        if not self.leaves_alone(Shell(text).script(), TIDIES if when <= {"EXIT", "0"} else PRINTS, env):
            raise Unreadable("a trap whose handler could change the outcome")

    def leaves_alone(self, node, names, env, depth=0):
        """Is every command in here one of `names`, with nothing set and no file written? Functions are read too."""
        for item, _ in inside(node):
            if any(word.literal() != "/dev/null" and not (sign == ">&" and word.literal() in ("1", "2")) for sign, word in getattr(item, "redirects", None) or ()):
                return False
            if item.kind in ("list", "and_or", "pipeline", "group"):
                continue
            if item.kind != "simple" or item.assigns or not item.words:
                return False
            if any(kind == "arith" and SETS.search(value) or kind == "var" and re.match(r":?=", value[1]) for word in item.words for kind, value, _ in word.parts):
                return False
            first = item.words[0].literal()
            if first == "printf" and item.words[1:] and item.words[1].raw.startswith("-v"):
                return False
            if first in env.functions:
                if depth > 5 or not self.leaves_alone(env.functions[first], names, env, depth + 1):
                    return False
            elif first not in names or first in ("docker", "docker-compose", "podman") and not {"down", "stop", "kill", "rm", "logs"} & {w.literal() for w in item.words}:
                return False
        return True

    def options(self, node, values, env):
        at, words, other = 1, node.words, []
        while at < len(words):
            raw = words[at].raw
            if raw in ("--", "-") or raw[:1] not in "+-":
                self.change(node.at, "$1", tuple(values[at:]), self.stamps(self.whole_text(node), env))
                break
            on = raw[0] == "-"
            for letter in raw[1:]:
                name = {"e": "errexit", "x": "xtrace", "v": "verbose", "a": "allexport"}.get(letter, letter)
                if letter == "o":
                    at += 1
                    name = words[at].raw if at < len(words) else None
                if name == "errexit":
                    env.e = on or "e" in self.always
                elif name == "pipefail":
                    env.pipefail = on or "pipefail" in self.always
                elif name not in ("xtrace", "verbose"):
                    other.append((on, name))
                    self.exported |= {"*"} if on and name == "allexport" else set()
            at += 1
        if other and self.only_now(node.at, str(other)):
            raise Unreadable("an option set only after a failure")
        return 0


def split(raw):
    """The words of a test, or None if it holds more than one comparison."""
    try:
        shell, found = Shell(raw), []
        while True:
            sign = shell.op()
            if sign == "":
                return found
            word = shell.word() if sign is None else None
            if word is None:
                return None
            found.append(word)
    except Unreadable:
        return None


def follow(source, script, target, traces, flags, always=()):
    """What a failure of `target` does to the step.

    "noticed": it can turn the step red. "depends": only if another command fails too, or reacts to what the check left behind.
    "unnoticed": it cannot. "never": the check is never reached, or the step is never green.
    """
    todo, green, reached, soft = [()], False, False, False
    for turn in range(MAX_PATHS):
        if not todo:
            return "unnoticed" if green and reached else "never"
        walk = Walk(script, target, traces, flags, todo.pop(), always)
        walk.source = source
        if walk.green(False):
            red = not walk.green(True)
            green, reached = True, reached or walk.reached
            if red:
                return "depends" if soft else "noticed"
            soft |= turn == 0
        todo += [tuple(walk.made[:n]) + (False,) for n in range(len(walk.choices), len(walk.made))]
    raise Unreadable("too many ways through this script")


# ----------------------------------------------------------------------------------------------------------------------------------- the workflow file

DECLARED = re.compile(
    r"allow(?:ed|s)?[ -]*(?:to[ -]*)?fail|allow[ -]*errors?|non[ -]?(?:blocking|fatal|gating|voting)|not (?:block|fatal|gat)|advisory|informational|info[ -]only|"
    r"optional|best[ -]effort|ignor\w* (?:\w+ ){0,3}(?:fail|error|exit|result|return)|(?:do not|don'?t|does not|doesn'?t|never|not|won'?t|without) (?:\w+ )?"
    r"(?:fail|block|break|abort|error)|soft[ -]?fail|experimental|continu\w* (?:on|even|anyway|despite)|expected (?:to )?fail|(?:may|might|can|could|will) fail|"
    r"warn\w* only|only warn|report[ -]only|for now|known (?:fail|issue|error|bug)|tolerat|flaky|suppress|\bfixme\b|\btodo\b", re.I)
REPORTER = re.compile(r"junit|test-report|test-result|test-summary|unit-test|reviewdog|sarif", re.I)
SAVED = re.compile(r"\.(?:xml|json|txt|log|html|sarif|out|csv|md|tap|lcov)$", re.I)
LOOSE = re.compile(r"(?<![\w.-])(?:pytest|tox|nox|mypy|ruff|flake8|pylint|eslint|unittest|cargo test|go test|npm test|make test|make check)(?![\w-])")
WHY = {
    "pipe": ("a pipe reports only its last command, unless pipefail is on", "add `shell: bash` to the step, or `set -o pipefail` above the command"),
    "no -e": ("this step's shell runs without -e, so only the last command counts", "give the shell its e, as in `bash -el {0}`"),
    "set +e": ("after `set +e` only the last command counts", "keep the exit code and use it, or drop the `set +e`"),
    "message": ("what follows `||` only reacts, and then the step passes", "end that part with `exit 1`"),
    "if": ("the `if` reacts to it but never fails the step", "end that branch with `exit 1`"),
    "background": ("it runs in the background and nobody asks how it ended", "wait for it by number: `wait $!`"),
    "capture": ("its exit code is lost inside $( )", "save the output on a line of its own first: `out=$(...)`"),
    "loop": ("when every try fails, the loop still ends well", "fail the step after the last try"),
    "tool": ("this command exits 0 even when it finds a problem", "add {}"),
    "other": ("the script goes on as if it had passed", "make the script exit with the check's exit code"),
}


def flat(node):
    if isinstance(node, dict):
        return "\n".join(f"{k}\n{flat(v)}" for k, v in node.items())
    return "\n".join(map(flat, node)) if isinstance(node, list) else str(node)


def blot(script):
    """Replace every ${{ ... }} by a mark of the same length, so that positions stay true."""
    return re.sub(r"\$\{\{.*?\}\}", lambda m: MARK * len(m.group()), script, flags=re.S)


def shell_flags(shell, windows):
    """(-e, pipefail) as GitHub starts the script, or None for a shell this reader does not know."""
    if not shell:
        return None if windows else (True, False)
    if shell in ("bash", "sh"):
        return True, shell == "bash"
    try:
        words = shlex.split(shell)
    except ValueError:
        return None
    if "{0}" not in words:
        return None
    before = words[:words.index("{0}")]
    starts = [n for n, word in enumerate(before) if base(word) in ("bash", "sh", "dash")]
    if not starts:
        return None
    flags, options = {"e": False, "pipefail": False}, before[starts[-1] + 1:]
    while options:
        word = options.pop(0)
        if word.startswith("--"):
            continue
        if word[:1] not in ("-", "+") or "c" in word[1:]:
            return None
        for letter in word[1:]:
            name = {"errexit": "e"}.get(options[0], options[0]) if letter == "o" and options else letter
            if letter == "o" and options:
                options.pop(0)
            if name in flags:
                flags[name] = word[0] == "-"
    return flags["e"], flags["pipefail"]


def windows_only(job):
    runs = job.get("runs-on", "")
    runs = runs.get("labels", "") if isinstance(runs, dict) else runs
    for label in runs if isinstance(runs, list) else [runs]:
        named = re.fullmatch(r"\s*\$\{\{\s*matrix\.([\w-]+)[\w.-]*\s*\}\}\s*", str(label))
        strategy = job.get("strategy")
        matrix = strategy.get("matrix") if isinstance(strategy, dict) else None
        if named and isinstance(matrix, dict):
            listed, extra = matrix.get(named.group(1), []), matrix.get("include", [])
            values = [flat(v) for v in listed] if isinstance(listed, list) else []
            values += [flat(row[named.group(1)]) for row in extra if isinstance(row, dict) and named.group(1) in row] if isinstance(extra, list) else []
            if values and all("windows" in value.lower() for value in values):
                return True
        elif "windows" in str(label).lower():
            return True
    return False


def left_behind(target, parents):
    """The files a check writes, by name: a later command may read them."""
    names = [w.raw for w in target.words[1:] if SAVED.search(w.raw.strip("\"'"))]
    words, node = [w for _, w in target.redirects], target
    while parents.get(node):
        node = parents[node]
        if node.kind in ("pipeline", "and_or"):
            for item, _ in inside(node):
                if item.kind == "simple" and item is not target:
                    words += [w for _, w in item.redirects]
                    if item.words and item.words[0].literal() in ("tee", "touch"):
                        words += [w for w in item.words[1:] if not w.raw.startswith("-")]
    names += [w.raw for w in words]
    found = set()
    for name in names:
        name = re.split(r"[=:/]", name.strip("\"'"))[-1].strip("\"'{}$")
        if len(name) > 2 and name not in ("null", "stdout", "stderr", "GITHUB_STEP_SUMMARY", "GITHUB_OUTPUT", "GITHUB_ENV") and MARK not in name:
            found.add(name)
    return tuple(sorted(found))


def reason(source, tree, target, traces, flags, parents):
    for always, why in ((("pipefail",), "pipe"), (("e",), "set +e" if flags[0] else "no -e"), (("e", "pipefail"), "pipe")):
        if follow(source, tree, target, traces, flags, always) in ("noticed", "depends"):
            return why
    node, loop = target, False
    while parents.get(node):
        below, node = node, parents[node]
        if node.kind == "and_or":
            at = [n for n, (_, pipe) in enumerate(node.parts) if pipe is below]
            if at and at[0] + 1 < len(node.parts) and node.parts[at[0] + 1][0] == "||":
                return "message"
        elif node.kind == "if" and any(test is below for test, _ in node.branches):
            return "if"
        elif node.kind == "list" and any(item is below and background for item, background in node.items):
            return "background"
        elif node.kind == "simple":
            return "capture"
        loop |= node.kind in ("for", "while", "until")
    return "loop" if loop else "other"


def reaction(target, parents):
    """What stands after the first `||` that catches this check, or None."""
    node = target
    while parents.get(node):
        below, node = node, parents[node]
        if node.kind == "and_or":
            at = [n for n, (_, pipe) in enumerate(node.parts) if pipe is below]
            if at and at[0] + 1 < len(node.parts) and node.parts[at[0] + 1][0] == "||":
                return node.parts[at[0] + 1][1]
    return None


def judge(job_id, job, number, steps, flags, lines, whole):
    """Every known check in one `run:` step, with a verdict."""
    step = steps[number]
    run = step["run"]
    source, first = blot(run), run.line
    end = first + (source.count("\n") if run.literal else 0)
    top = min([k.line for k in step if isinstance(k, Text)] or [first])
    while top > 1 and lines[top - 2].lstrip().startswith("#"):
        top -= 1
    notes = " | ".join(m.group(1) for m in (re.search(r"(?:^|\s)#(.*)$", line) for line in lines[top - 1:end]) if m)
    said = f"{step.get('name', '')} | {job.get('name', '')} | {job_id} | {notes}"
    shell = Shell(source)
    try:
        tree = shell.script()
    except (Unreadable, RecursionError) as problem:
        if LOOSE.search(source):
            yield dict(line=first, command=source.strip().split("\n")[0][:100], check="", verdict="unsure", why=f"cannot follow this script ({problem})")
        return
    pairs = list(inside(tree))
    parents, later = dict(pairs), "\n".join(flat(s) for s in steps[number + 1:])
    alone = str(step.get("continue-on-error", "")).lower() == "true" or str(job.get("continue-on-error", "")).lower() == "true"
    for target in sorted((n for n, _ in pairs if n.kind == "simple" and n.words), key=lambda n: n.at):
        words = [w.literal() for w in target.words]
        found = "-exec" in words and base(words[0] or "") == "find"
        name = check_name(words[words.index("-exec") + 1:] if found else words)
        if not name:
            continue
        line = first + source.count("\n", 0, target.at) if run.literal else first
        stop = run.find("\n", target.end)
        whole_line = run[run.rfind("\n", 0, target.at) + 1:stop if stop >= 0 else len(run)]
        row = dict(line=line, command=" ".join(whole_line.split())[:160], check=name, at=target.at)
        traces, args = left_behind(target, parents), words[1:]
        tool, hint = base(name.split()[0]), None
        try:
            verdict = follow(source, tree, target, traces, flags)
            why = reason(source, tree, target, traces, flags, parents) if verdict == "unnoticed" else None
            row["script"] = verdict  # what the script alone does with a failure; the workflow around it is looked at below
        except (Unreadable, RecursionError) as problem:
            yield dict(row, verdict="unsure", why=f"cannot follow this script ({problem})")
            continue
        quiet = "`{} +` in place of `{} \\;`" if found and words[-1] == ";" else QUIET.get(tool, lambda a: None)(args)
        if quiet and (found or not re.search(re.escape(str(quiet).split()[0].split("=")[0]), flat(job))):
            why, hint, verdict = "tool", quiet if found else f"`{quiet}`", "unnoticed"
            if "sarif" in flat(job).lower():
                yield dict(row, verdict="unsure", why="its findings are sent on as SARIF; GitHub may block on them")
                continue
        zero = [flag for flag, value in CODES.items() if (option(args, flag) == value if value else flag in args)]
        if verdict in ("noticed", "depends", "never") and not alone and not zero:
            told = {"noticed": None, "depends": "only another command could still fail the step", "never": "never reached, or this step can never pass"}
            yield dict(row, verdict="noticed" if verdict == "noticed" else "unsure", why=told[verdict])
            continue
        caught = reaction(target, parents)
        shown = source[caught.at:caught.end] if caught else ""
        ident = step.get("id")
        if alone and ident and re.search(r"steps\.%s\.outcome|steps\[.%s.\]\.outcome" % (re.escape(ident), re.escape(ident)), whole):
            yield dict(row, verdict="unsure", why="a later step reads this step's outcome")
            continue
        passed = re.search(r"GITHUB_ENV|::set-env", source[target.at:]) or (
            re.search(r"GITHUB_OUTPUT|::set-output", source[target.at:]) and ident and f"steps.{ident}.outputs" in whole)
        read = [t for t in traces if t in later] or (REPORTER.search(later) and [t for t in traces if re.search(r"\.(xml|json|sarif)$", t)])
        if why != "tool" and not alone and not zero and (passed or read):
            yield dict(row, verdict="unsure", why="the step passes the result on to later steps" if passed else f"a later step reads {read[0]}")
            continue
        marker = "continue-on-error: true" if alone else zero[0] if zero else None
        if not marker and re.fullmatch(r"\s*(?:true|:|exit 0|\(exit 0\)|\{ (?:true|:|exit 0);? \})\s*", shown):
            marker = "|| " + shown.strip()
        if not marker and re.search(r"::(?:warning|notice)", source[target.at:]):
            marker = "a warning in place of a failure"
        if not marker:
            said_so = DECLARED.search(said) or DECLARED.search(shown)
            marker = said_so and f'"{said_so.group().strip()}"'
        if marker:
            yield dict(row, verdict="declared", why=marker)
        else:
            yield dict(row, verdict="unnoticed", cause=why, why=WHY[why][0], fix=WHY[why][1].format(hint))


def every_step(flow):
    for job_id, job in flow["jobs"].items():
        steps = job.get("steps") if isinstance(job, dict) else None
        for number in range(len(steps) if isinstance(steps, list) else 0):
            yield job_id, job, number, steps


def flags_of(flow, job, step):
    """The shell flags of a step: its own shell, else the job's default, else the workflow's, else GitHub's."""
    shells = [step.get("shell")]
    for node in (job, flow):
        for key in ("defaults", "run", "shell"):
            node = node.get(key) if isinstance(node, dict) else None
        shells.append(node)
    return shell_flags(next((s for s in shells if s), None), windows_only(job))


def scan_file(path, report):
    with open(path, "rb") as handle:
        data = handle.read()
    try:
        source = data.decode("utf-8")
        flow = read_yaml(source)
        if not isinstance(flow, dict) or not isinstance(flow.get("jobs"), dict):
            raise Unreadable("no `jobs:` here")
    except (UnicodeDecodeError, Unreadable) as problem:
        report["unread"].append(dict(file=path, why=str(problem)))
        return
    report["files"] += 1
    lines = source.replace("\r\n", "\n").split("\n")

    for job_id, job, number, steps in every_step(flow):
        if not isinstance(steps[number], dict) or not isinstance(steps[number].get("run"), Text):
            report["uses"] += 1
            continue
        flags = flags_of(flow, job, steps[number])
        if flags is None:
            report["other_shell"] += 1
            continue
        report["scripts"] += 1
        for row in judge(job_id, job, number, steps, flags, lines, source):
            report["checks"].append(dict(file=path, job=str(job_id), step=number, **row))


def find_files(paths):
    for path in paths:
        if os.path.isdir(path):
            folder = os.path.join(path, ".github", "workflows")
            folder = folder if os.path.isdir(folder) else path
            for name in sorted(os.listdir(folder)):
                if name.endswith((".yml", ".yaml")) and os.path.isfile(os.path.join(folder, name)):
                    yield os.path.join(folder, name)
        elif os.path.isfile(path):
            yield path
        else:
            raise OSError(f"no such file or folder: {path}")


def scan(paths):
    report = dict(files=0, scripts=0, uses=0, other_shell=0, unread=[], checks=[])
    for path in find_files(paths):
        scan_file(path, report)
    return report


def show(report, out=print):
    of = {kind: [r for r in report["checks"] if r["verdict"] == kind] for kind in ("noticed", "unnoticed", "declared", "unsure")}
    out(f"workflow files read      : {report['files']}" + (f"   could not read: {len(report['unread'])}" if report["unread"] else ""))
    out(f"checks found             : {len(report['checks'])}")
    out(f"a failure would show     : {len(of['noticed'])}")
    out(f"a failure would NOT show : {len(of['unnoticed'])}")
    out(f"said not to count        : {len(of['declared'])}")
    out(f"cannot tell              : {len(of['unsure'])}")
    out(f"not judged               : {report['uses']} steps without a script, {report['other_shell']} in another shell")
    for row in of["unnoticed"]:
        out(f"\n{row['file']}:{row['line']}\n    {row['command']}\n    If {row['check']} fails here, the step still passes: {row['why']}.\n    Fix: {row['fix']}.")
    if of["declared"]:
        out("\nSaid not to count:")
        for row in of["declared"]:
            out(f"  {row['file']}:{row['line']}  {row['command'][:70]}   ({row['why']})")
    if of["unsure"] or report["unread"]:
        out("\nCannot tell:")
        for row in of["unsure"]:
            out(f"  {row['file']}:{row['line']}  {row['command'][:70]}   ({row['why']})")
        for row in report["unread"]:
            out(f"  {row['file']}  could not be read: {row['why']}")


# ------------------------------------------------------------------------------------------------------------------------------------------ self-test

CASES = [  # (script, more keys for the step, verdict, cause)
    ("pytest", "", "noticed", None), ("pytest -q | tee log.txt", "", "unnoticed", "pipe"), ("pytest | tee log.txt", "shell: bash", "noticed", None),
    ("set -o pipefail\npytest | tee log.txt", "", "noticed", None), ("set -euo pipefail\npytest | tee x", "", "noticed", None),
    ("pytest | tee x\nexit ${PIPESTATUS[0]}", "", "noticed", None), ("pytest\necho done", "", "noticed", None),
    ("pytest\necho done", "shell: bash -l {0}", "unnoticed", "no -e"), ("pytest\necho done", "shell: bash -el {0}", "noticed", None),
    ("set +e\npytest\necho done", "", "unnoticed", "set +e"), ("set +e\npytest\nrc=$?\necho $rc\nexit $rc", "", "noticed", None),
    ("set +e\npytest\nif [ $? -ne 0 ]; then echo bad; fi", "", "unnoticed", "set +e"), ("pytest || echo 'tests failed'", "", "unnoticed", "message"),
    ("pytest || { echo bad; exit 1; }", "", "noticed", None), ("pytest || true", "", "declared", None), ("pytest || :", "", "declared", None),
    ("pytest", "continue-on-error: true", "declared", None), ("ruff check --exit-zero .", "", "declared", None),
    ("mypy src || echo '::warning::types'", "", "declared", None), ("mypy src || echo 'mypy (non-blocking)'", "", "declared", None),
    ("if ! pytest; then echo bad; fi", "", "unnoticed", "if"), ("if ! pytest; then echo bad; exit 1; fi", "", "noticed", None),
    ("for i in 1 2 3; do pytest && break; sleep 5; done\necho end", "", "unnoticed", "loop"), ("pytest a & pytest b & wait", "", "unnoticed", "background"),
    ('echo "result: $(pytest)"', "", "unnoticed", "capture"), ("OUT=$(pytest)", "", "noticed", None),
    ("for d in a b; do pytest $d || BAD=1; done\nexit ${BAD:-0}", "", "noticed", None), ("pytest || ./notify.sh", "", "unsure", None),
    ("pytest | tee out.txt\ngrep -q failed out.txt && exit 1 || true", "", "noticed", None), ("black --diff .", "", "unnoticed", "tool"),
    ("black --check .", "", "noticed", None), ("find . -name '*.sh' -exec shellcheck {} \\;", "", "unnoticed", "tool"),
    ("uv run --with x pytest | tee a", "", "unnoticed", "pipe"), ("cat <<'EOF' > x\npytest || true\nEOF\npytest", "", "noticed", None),
    ("run() { pytest || return 1; }\nrun || BAD=1\n[ -z \"$BAD\" ]", "", "noticed", None), ("echo 'pytest || true'", "", "", None),
    ("bad=()\nfor f in *.py; do if ! mypy $f; then bad+=($f); fi; done\nif [ ${#bad[@]} -gt 0 ]; then exit 1; fi", "", "noticed", None),
    ("n=0\nmypy a || n=$((n+1))\n[ $n -eq 0 ]", "", "noticed", None), ("mypy a || true  # we look at these by hand", "", "declared", None),
    ("mypy . | mypy-baseline filter", "", "unsure", None), ("mypy . | sort", "", "unnoticed", "pipe"), ("black --check . || echo FIXME", "", "declared", None),
    ("X=$(nox --list-sessions --json | cat)\necho $X", "", "", None),
    ("if make lint_tests > /dev/null 2>&1; then make lint_tests; else echo 'not found, skipping'; fi", "", "both", "if"),
    ('bad=0\ntrap "bad=1" ERR\nset +e\npytest\nexit "$bad"', "shell: bash", "unsure", None), ('bad=0\nset +e\npytest\nexit "$bad"', "shell: bash", "unnoticed", "set +e"),
    ("note() { bad=1; }\nbad=0\ntrap note ERR\nset +e\npytest\nexit $bad", "", "unsure", None), ("trap 'touch failed' ERR\nset +e\npytest\ntest ! -e failed", "", "unsure", None),
    ("end() { exit $bad; }\nbad=0\ntrap end EXIT\npytest || bad=1", "", "unsure", None), ("trap '[ $bad = 0 ]' EXIT\npytest || bad=1", "", "unsure", None),
    ("trap 'exit 0' ERR\npytest", "", "unsure", None), ("trap '[ $? = 0 ] || bad=1' DEBUG\nset +e\npytest\ntrue\nexit $bad", "", "unsure", None),
    ("trap 'echo failed at $LINENO >&2' ERR\npytest | cat", "", "unnoticed", "pipe"), ("trap 'rm -rf \"$tmp\" 2>/dev/null || true' EXIT\npytest | cat", "", "unnoticed", "pipe"),
    ("tidy() { kill $PID; docker compose down; }\ntrap tidy EXIT INT\npytest | cat", "", "unnoticed", "pipe"), ("trap 'kill $PID' EXIT\npytest", "", "noticed", None),
    ("trap 'bad=1' INT TERM\npytest | cat", "", "unnoticed", "pipe"), ("trap - ERR EXIT\npytest | cat", "", "unnoticed", "pipe"),
    ("trap 'docker run app' EXIT\npytest | cat", "", "unsure", None), ("trap 'echo code=$? >> $GITHUB_OUTPUT' EXIT\npytest | cat", "", "unsure", None),
    ("if ! pytest; then set -o pipefail; fi\n./other | cat", "", "unsure", None), ("pytest --version || true", "", "", None), ("make test | tee x", "", "unnoticed", "pipe"), ("time pytest | cat", "", "unnoticed", "pipe"),
]
PIPE = "    - {id: t, run: 'pytest | tee log.txt'}\n"
FLOWS = [  # (what, the job, the verdicts it must give, how many steps are in another shell)
    ("a Windows step has another shell", "    runs-on: windows-latest\n    steps:\n" + PIPE, [], 1),
    ("so has a matrix of nothing but Windows", "    strategy: {matrix: {os: [windows-2022, windows-2025]}}\n    runs-on: ${{ matrix.os }}\n    steps:\n" + PIPE, [], 1),
    ("a matrix with Linux in it is judged", "    strategy: {matrix: {os: [windows-2025, ubuntu-24.04]}}\n    runs-on: ${{ matrix.os }}\n    steps:\n" + PIPE, ["unnoticed"], 0),
    ("the job's default shell counts", "    runs-on: x\n    defaults: {run: {shell: bash}}\n    steps:\n" + PIPE, ["noticed"], 0),
    ("continue-on-error on the job counts", "    runs-on: x\n    continue-on-error: true\n    steps:\n    - run: pytest\n", ["declared"], 0),
    ("a later step reads the log", "    runs-on: x\n    steps:\n" + PIPE + "    - run: python look.py log.txt\n", ["unsure"], 0),
    ("a later step that reads something else", "    runs-on: x\n    steps:\n" + PIPE + "    - run: python look.py other.txt\n", ["unnoticed"], 0),
    ("a later step reads the outcome", "    runs-on: x\n    steps:\n    - {id: t, run: pytest, continue-on-error: true}\n"
     "    - {if: steps.t.outcome == 'failure', run: exit 1}\n", ["unsure"], 0),
    ("the script passes its result on", "    runs-on: x\n    steps:\n    - {id: t, run: 'pytest || echo bad=1 >> $GITHUB_OUTPUT'}\n"
     "    - {if: steps.t.outputs.bad, run: exit 1}\n", ["unsure"], 0),
    ("a comment above the step says it may fail", "    runs-on: x\n    steps:\n    # allowed to fail\n" + PIPE, ["declared"], 0),
    ("SARIF is sent on", "    runs-on: x\n    steps:\n    - run: semgrep --config a --sarif -o a.sarif\n    - uses: github/codeql-action/upload-sarif@v4\n", ["unsure"], 0),
]
CLEAN = "on: push\njobs:\n  a:\n    runs-on: ubuntu-latest\n    steps:\n    - uses: actions/checkout@v4\n    - run: |\n        pip install .\n        pytest\n"


def selftest():
    import contextlib
    import io
    import tempfile
    bad = 0

    def tell(name, good, detail=""):
        nonlocal bad
        bad += not good
        print(f"[{'PASS' if good else 'FAIL'}] {name}{'' if good else '   got: ' + str(detail)}")

    with tempfile.TemporaryDirectory() as folder:
        def code(content, name="ci.yml"):
            path = os.path.join(folder, name)
            with open(path, "w", encoding="utf-8") as handle:
                handle.write(content)
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                return main([path]), scan([path])

        for script, extra, verdict, cause in CASES:
            block = "".join(f"        {line}\n" for line in script.split("\n"))
            step = f"    - run: |\n{block}" + (f"      {extra}\n" if extra else "")
            exits, report = code(f"on: push\njobs:\n  a:\n    runs-on: ubuntu-latest\n    steps:\n{step}")
            got = {(r["verdict"], r.get("cause")) for r in report["checks"]}
            if verdict == "both":  # the same check stands there twice: the first one only asks, and its failure is what goes unnoticed
                got, verdict = got - {("noticed", None)}, "unnoticed"
            tell(f"{verdict or 'no check':9} {cause or '':10} {script!r} {extra}", got == ({(verdict, cause)} if verdict else set()) and
                 exits == int(verdict == "unnoticed"), (got, exits))
        for what, job, verdicts, other in FLOWS:
            report = code("on: push\njobs:\n  a:\n" + job)[1]
            got = [r["verdict"] for r in report["checks"]], report["other_shell"], report["unread"]
            tell(what, got == (verdicts, other, []), got)
        tell("a clean workflow gives nothing and exit 0", code(CLEAN)[0] == 0)
        tell("a file it cannot read gives exit 2, never a clean bill", code("jobs: {a: !x b}\n")[0] == 2)
        tell("the line number points at the command", code(CLEAN.replace("pytest", "pytest | tee x"))[1]["checks"][0]["line"] == 9)
        empty = os.path.join(folder, "empty")
        os.mkdir(empty)
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            tell("a folder without workflows gives exit 2", main([empty]) == 2)
    print(f"\n{'all passed' if not bad else str(bad) + ' FAILED'}")
    return int(bool(bad))


def main(argv=None):
    ap = argparse.ArgumentParser(prog="vacuity-ci", description="Would your CI notice if a check failed?", epilog="Exit code: 0 nothing found, 1 a hidden "
                                 "failure found, 2 could not look.")
    ap.add_argument("paths", nargs="*", default=["."], help="a repository, a workflows folder, or workflow files (default: .)")
    ap.add_argument("--format", choices=("text", "json"), default="text")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args(argv)
    if a.selftest:
        return selftest()
    try:
        report = scan(a.paths)
    except OSError as problem:
        print(f"could not look: {problem}", file=sys.stderr)
        return 2
    if a.format == "json":
        print(json.dumps(report, indent=1))
    else:
        show(report)
    if any(row["verdict"] == "unnoticed" for row in report["checks"]):
        return 1
    if report["unread"] or not report["files"]:
        print("could not look: " + ("some files could not be read" if report["unread"] else "no workflow files here"), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
