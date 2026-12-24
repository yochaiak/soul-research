#!/usr/bin/env python3
"""Separate decoder of the SRT1 container. It shares no code with the encoder.

    unpack.py PAYLOAD OUTPUT          restore a file
    unpack.py --check LIST            compare restored payloads with originals
                                      (LIST: payload<TAB>original per line)
"""
import hashlib
import json
import re
import sys
from concurrent.futures import ProcessPoolExecutor
from datetime import date
from pathlib import Path

ROW, TIME = 65535, 64
NUMBER = re.compile(rb"(\()?(-)?(?:\$(-)?)?(\d*|\d{1,3}(?:,\d{3})+)(?:\.(\d+))?(%)?(\))?")
CLOCK = re.compile(
    rb"(\d{4})-(\d\d)-(\d\d)(?:([T ])(\d\d):(\d\d):(\d\d)(?:\.(\d\d\d))?)?"
    rb"|(\d\d)/(\d\d)/(\d{4})(?: (\d\d):(\d\d):(\d\d) ([AP])M)?"
)
EPOCH = date(1970, 1, 1).toordinal()


class Reader:
    def __init__(self, data):
        self.data, self.at = data, 0

    def take(self, count):
        self.at += count
        piece = self.data[self.at - count : self.at]
        if len(piece) != count:
            raise ValueError("payload ends early")
        return piece

    def byte(self):
        return self.take(1)[0]

    def varint(self):
        value = shift = 0
        while True:
            byte = self.byte()
            value |= (byte & 127) << shift
            shift += 7
            if byte < 128:
                return value

    def signed(self):
        value = self.varint()
        return value >> 1 if value % 2 == 0 else -(value >> 1) - 1

    def line(self, quoting, stops=b"\n"):
        """One cell. A quoted cell may contain the characters that end others."""
        start = self.at
        if quoting and self.data[start : start + 1] == b'"':
            at = start + 1
            while True:
                at = self.data.index(b'"', at) + 1
                if self.data[at : at + 1] != b'"':
                    break
                at += 1
        else:
            ends = [e for e in (self.data.find(bytes([s]), start) for s in stops) if e >= 0]
            at = min(ends)
        self.at = at + 1
        return self.data[start:at], self.data[at]


def inner(raw, quoting):
    return raw[1:-1] if quoting and len(raw) >= 2 and raw[:1] == b'"' else raw


def value(text, kind):
    """Exact integer in units of the last decimal place, or None."""
    if kind == TIME:
        match = CLOCK.fullmatch(text)
        if not match:
            return None
        g = match.groups()
        if g[0]:
            if g[3] == b" " and g[7]:
                return None
            y, m, d = int(g[0]), int(g[1]), int(g[2])
            hour, minute, second, part = (int(x or 0) for x in g[4:8])
        else:
            m, d, y = int(g[8]), int(g[9]), int(g[10])
            hour, minute, second, part = int(g[11] or 0), int(g[12] or 0), int(g[13] or 0), 0
            if g[14]:
                if not 1 <= hour <= 12:
                    return None
                hour = hour % 12 + 12 * (g[14] == b"P")
        if hour > 23 or minute > 59 or second > 59:
            return None
        try:
            day = date(y, m, d).toordinal() - EPOCH
        except ValueError:
            return None
        return (((day * 24 + hour) * 60 + minute) * 60 + second) * 1000 + part
    match = NUMBER.fullmatch(text)
    if not match:
        return None
    left, before, after, whole, places, _, right = match.groups()
    if bool(left) != bool(right) or bool(left) + bool(before) + bool(after) > 1 or not (whole or places):
        return None
    if len(text.strip(b"-$%()")) > 40:
        return None
    digits, places = whole.replace(b",", b"") + (places or b""), places or b""
    if len(digits) > 30:
        return None
    if len(places) > kind:
        if places[kind:].strip(b"0"):
            return None
        digits = digits[: len(digits) - len(places) + kind]
    number = int(digits or b"0") * 10 ** max(0, kind - len(places))
    if number >= 2**127:
        return None
    return -number if left or before or after else number


def written(number, kind, places, pad, flags):
    if kind == TIME:
        day, rest = divmod(number, 86_400_000)
        moment = date.fromordinal(day + EPOCH)
        y, m, d = b"%04d" % moment.year, b"%02d" % moment.month, b"%02d" % moment.day
        hour, minute, second, part = rest // 3_600_000, rest // 60_000 % 60, rest // 1000 % 60, rest % 1000
        clock = b"%02d:%02d:%02d" % (hour, minute, second)
        iso = b"-".join((y, m, d))
        if places == 5:
            half = b"PM" if hour >= 12 else b"AM"
            clock = b"%02d:%02d:%02d " % ((hour + 11) % 12 + 1, minute, second) + half
        return [
            iso, iso + b"T" + clock, iso + b"T" + clock + b".%03d" % part, iso + b" " + clock,
            b"/".join((m, d, y)), b"/".join((m, d, y)) + b" " + clock,
        ][places]
    whole, fraction = divmod(abs(number), 10**kind)
    fraction = (b"%0*d" % (kind, fraction) if kind else b"").rstrip(b"0").ljust(places, b"0")
    digits = b"" if whole == 0 and pad == 0 and fraction else b"%d" % whole
    digits = digits.rjust(pad, b"0")
    if flags & 2:
        head = len(digits) % 3
        digits = b",".join(([digits[:head]] if head else []) + [digits[k : k + 3] for k in range(head, len(digits), 3)])
    dollar = b"$" if flags & 1 else b""
    text = digits + (b"." + fraction if fraction else b"") + (b"%" if flags & 8 else b"")
    if number >= 0:
        return dollar + text
    if flags & 4:
        return b"(" + dollar + text + b")"
    return dollar + b"-" + text if flags & 16 else b"-" + dollar + text


def divide(top, bottom, rounding):
    if bottom < 0:
        top, bottom = -top, -bottom
    size, rest = divmod(abs(top), bottom)
    if rounding == 0:
        size += 2 * rest >= bottom
    elif rounding == 1:
        size += 2 * rest > bottom or 2 * rest == bottom and size % 2
    return -size if top < 0 else size


class Rule:
    def __init__(self, reader, bare):
        self.bare = bare  # Exceptions are written without their quotes.
        first = reader.byte()
        self.form, self.zeros, self.rounding, self.quotes = first & 7, first >> 3 & 1, first >> 4 & 3, first >> 6
        if self.form:
            self.kind, self.places, self.pad, self.flags = reader.take(4)
        self.inputs, self.kinds = [], []
        for _ in range(reader.varint()):
            self.inputs.append(reader.varint())
            self.kinds.append(reader.byte() if self.form and self.inputs[-1] != ROW else None)
        count = [0, len(self.inputs) + 2, 4, 2, 4, 4][self.form]
        self.numbers = [reader.signed() for _ in range(count)]

    def number(self, x):
        n = self.numbers
        if self.form == 1:
            return n[0] + sum(a * b for a, b in zip(n[1:-1], x)), n[-1]
        if self.form == 2:
            return n[0] + n[1] * x[0] + n[2] * x[0] ** 2, n[3]
        if self.form == 3:
            return x[0] * x[1] * n[0], n[1]
        top, bottom = n[0] * x[0] + n[1] * x[1], n[2] * x[0] + n[3] * x[1]
        return (0, 1) if self.form == 5 and bottom == 0 else (top, bottom)

    def restore(self, residual, columns, quoting, delimiter):
        out, memory = [], [{} for _ in self.inputs]
        for i, rest in enumerate(residual):
            if rest == b"\x01":
                out.append(b"")
                continue
            if rest and rest[0] != 2:
                out.append(b'"' + rest + b'"' if self.bare else rest)
                continue
            if self.form == 0:
                out.append(columns[self.inputs[0]][i])
                continue
            x, text, empty = [], None, 0
            for j, kind, known in zip(self.inputs, self.kinds, memory):
                if j == ROW:
                    x.append(i)
                    continue
                raw = columns[j][i]
                if raw not in known:
                    known[raw] = value(inner(raw, quoting), kind)
                number = known[raw]
                if number is None:
                    if self.zeros and raw == b"":
                        number, empty = 0, empty + 1
                    else:
                        text = inner(raw, quoting)
                        break
                x.append(number)
            if text is None:
                top, bottom = self.number(x) if empty < len(self.inputs) or not empty else (0, 0)
                if bottom == 0:
                    text = b""
                else:
                    number = divide(top, bottom, self.rounding)
                    if rest:
                        number += int(rest[1:])
                    text = written(number, self.kind, self.places, self.pad, self.flags)
            if self.quotes == 1 and text or self.quotes == 2 and delimiter in text:
                text = b'"' + text + b'"'
            out.append(text)
        return out


def restore(payload):
    reader = Reader(payload)
    if reader.take(4) != b"SRT1":
        raise ValueError("not an SRT1 payload")
    flags = reader.byte()
    tab, crlf, final, by_column = (flags >> k & 1 for k in range(4))
    rows, width = reader.varint(), reader.varint()
    header = reader.take(reader.varint())
    entries = []
    for _ in range(width):
        kind = reader.byte()
        entries.append(Rule(reader, kind == 3) if kind > 1 else kind)
    quoting, delimiter = not tab, b"\t" if tab else b","
    if by_column:
        stored = []
        for entry in entries:
            bare = entry == 1 or isinstance(entry, Rule) and entry.bare
            stored.append([reader.line(quoting and not bare)[0] for _ in range(rows)])
    else:
        stored = [[] for _ in range(width)]
        for _ in range(rows):
            for j in range(width):
                cell, stop = reader.line(quoting, delimiter + b"\n")
                stored[j].append(cell)
                if (stop == 10) != (j == width - 1):
                    raise ValueError("row length")
    if reader.at != len(payload):
        raise ValueError("bytes after the table")
    columns = [None] * width
    for j, entry in enumerate(entries):
        if entry == 1:
            columns[j] = [b'"' + cell + b'"' if cell else b"" for cell in stored[j]]
        elif entry == 0:
            columns[j] = stored[j]
    left = [j for j in range(width) if columns[j] is None]
    while left:
        ready = [j for j in left if all(k == ROW or columns[k] is not None for k in entries[j].inputs)]
        if not ready:
            raise ValueError("rules depend on each other")
        for j in ready:
            columns[j] = entries[j].restore(stored[j], columns, quoting, delimiter)
        left = [j for j in left if columns[j] is None]
    end = b"\r\n" if crlf else b"\n"
    lines = [header, *map(delimiter.join, zip(*columns))]
    return end.join(lines) + (end if final else b"")


def check(pair):
    payload, original = pair
    try:
        same = restore(Path(payload).read_bytes()) == Path(original).read_bytes()
    except Exception as error:  # A failed restoration is a result, not a crash.
        return payload, f"{type(error).__name__}: {error}"
    return payload, "exact" if same else "DIFFERENT"


def main():
    if sys.argv[1] == "--check":
        pairs = [line.split("\t") for line in Path(sys.argv[2]).read_text().splitlines()]
        with ProcessPoolExecutor(int(sys.argv[3]) if len(sys.argv) > 3 else 2) as pool:
            results = list(pool.map(check, pairs, chunksize=1))
        bad = [r for r in results if r[1] != "exact"]
        print(json.dumps({"payloads": len(results), "exact": len(results) - len(bad), "failed": bad}, indent=1))
        sys.exit(bool(bad))
    data = restore(Path(sys.argv[1]).read_bytes())
    Path(sys.argv[2]).write_bytes(data)
    print(hashlib.sha256(data).hexdigest())


if __name__ == "__main__":
    main()
