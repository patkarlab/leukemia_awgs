#!/usr/bin/env python3
"""
check_code_symbols.py

Gate: the code of the pipeline names no gene, no sample and no case.

Nothing biological is hard-coded: genes, coordinates and thresholds live
in tables under assets/. This check reads the gene symbols from the
panel's own tables and looks for them in the code. It also looks, in code
and in comments, for sample labels and for wording that describes a case,
using the patterns of a table under assets/.

What is scanned
---------------
  --code DIR ...     code directories. Gene symbols are looked for in code,
                     not in comments or docstrings; a comment may explain
                     a rule in general terms. Sample labels and case
                     wording are looked for everywhere.
  --labels-only DIR  directories scanned for sample labels and case
                     wording only (the tests, which exercise the real
                     asset tables and so name genes).

Markdown files and files under a "fixtures" directory are treated as
labels-only. Backup files (*.bak), caches and files that are not text are
skipped.

Where the symbols come from
---------------------------
  --gene-bed FILE ...          column 4 of a BED, labels split at commas
  --gene-table FILE:COLUMN ... a named column of a tab-separated table

A pattern row may carry two more columns: where ("code": looked for in
lines of code only, as written; anything else: code and comments) and
except_files (files the pattern does not apply to, comma separated).
This is how the rule "a panel label is split only by the shared reader"
is checked.

Exceptions
----------
  --exceptions FILE   tab-separated: file, symbol, class, phase, reason.
                      One entry accepts every hit of that symbol (or of
                      that pattern kind) in that file. A header line
                      "# ceiling: N" gives the largest number of entries
                      allowed; it may only be lowered.

Exit status 1 when a hit has no exception, when an exception matches no
hit (it must be removed), or when the entries outnumber the ceiling.
The number of open exceptions is printed on every run.
"""

import argparse
import csv
import io
import os
import re
import sys
import tokenize
from collections import defaultdict
from pathlib import Path

__version__ = "0.2.0"

SKIP_SUFFIXES = (".bak", ".pyc", ".png", ".jpg", ".gif", ".ico", ".woff",
                 ".woff2", ".ttf", ".gz", ".zip", ".pdf")
LINE_COMMENT = ("#", "//", "*", "/*", "{#", "<!--")
EXCEPTION_COLUMNS = ("file", "symbol", "class", "phase", "reason")


def read_symbols(beds, tables):
    symbols = set()

    def take(cell):
        for tok in re.split(r"[,/;|\s]+", cell or ""):
            if re.fullmatch(r"[A-Za-z][A-Za-z0-9.-]+", tok):
                symbols.add(tok)

    for bed in beds:
        with open(bed) as fh:
            for line in fh:
                if line.startswith(("#", "track", "browser")):
                    continue
                f = line.rstrip("\n").split("\t")
                if len(f) > 3:
                    take(f[3])
    for spec in tables:
        path, _, column = spec.rpartition(":")
        if not path:
            sys.exit(f"ERROR: --gene-table {spec!r} is not FILE:COLUMN")
        with open(path) as fh:
            rows = csv.DictReader((l for l in fh if not l.startswith("#")),
                                  delimiter="\t")
            if column not in (rows.fieldnames or []):
                sys.exit(f"ERROR: {path} has no column {column!r}")
            for row in rows:
                take(row.get(column))
    return symbols


def read_patterns(path):
    """[(kind, compiled regex)] and the set of words that are not symbols."""
    patterns, words = [], set()
    if not path:
        return patterns, words
    with open(path) as fh:
        for row in csv.DictReader((l for l in fh if not l.startswith("#")),
                                  delimiter="\t"):
            kind = (row.get("kind") or "").strip()
            text = (row.get("pattern") or "").strip()
            if not kind or not text:
                continue
            if kind == "not_a_symbol":
                words.add(text)
            else:
                where = (row.get("where") or "").strip().lower()
                skip = frozenset(x.strip() for x in
                                 (row.get("except_files") or "").split(",")
                                 if x.strip())
                patterns.append((kind, re.compile(text), where, skip))
    return patterns, words


def read_exceptions(path):
    entries, ceiling = {}, None
    if not path:
        return entries, ceiling
    with open(path) as fh:
        lines = fh.read().split("\n")
    for line in lines:
        m = re.match(r"#\s*ceiling:\s*(\d+)\s*$", line)
        if m:
            ceiling = int(m.group(1))
    rows = csv.DictReader((l for l in lines if l and not l.startswith("#")),
                          delimiter="\t")
    missing = [c for c in EXCEPTION_COLUMNS if c not in (rows.fieldnames or [])]
    if missing:
        sys.exit(f"ERROR: {path} lacks column(s) {', '.join(missing)}")
    for row in rows:
        key = (row["file"].strip(), row["symbol"].strip())
        for c in ("class", "phase", "reason"):
            if not (row.get(c) or "").strip():
                sys.exit(f"ERROR: {path}: entry {key} has no {c}")
        if key in entries:
            sys.exit(f"ERROR: {path}: entry {key} is given twice")
        entries[key] = row
    return entries, ceiling


def split_python(text):
    """({line: code text}, {line: comment text}); docstrings are comments."""
    code, comment = defaultdict(str), defaultdict(str)
    prev = None
    try:
        for tok in tokenize.generate_tokens(io.StringIO(text).readline):
            line = tok.start[0]
            if tok.type == tokenize.COMMENT:
                comment[line] += tok.string + " "
            elif tok.type == tokenize.STRING and prev in (
                    None, tokenize.NEWLINE, tokenize.INDENT, tokenize.DEDENT):
                for i, part in enumerate(tok.string.split("\n")):
                    comment[line + i] += part + " "
            elif tok.type in (tokenize.STRING, tokenize.NAME):
                for i, part in enumerate(tok.string.split("\n")):
                    code[line + i] += part + " "
            if tok.type not in (tokenize.COMMENT, tokenize.NL):
                prev = tok.type
    except (tokenize.TokenError, IndentationError, SyntaxError):
        return split_plain(text)
    return code, comment


def split_plain(text):
    code, comment = {}, {}
    for n, line in enumerate(text.split("\n"), 1):
        if line.strip().startswith(LINE_COMMENT):
            comment[n] = line
        else:
            code[n] = line
    return code, comment


def files_under(root):
    root = Path(root)
    for path in sorted(root.rglob("*")):
        if not path.is_file() or "__pycache__" in path.parts:
            continue
        if path.name.endswith(SKIP_SUFFIXES) or ".bak" in path.suffixes:
            continue
        yield path


def scan(roots, labels_only_roots, symbols, patterns, base):
    """[(file, line, kind, what, text)] for every hit; list of skipped."""
    hits, skipped = [], []
    rx = None
    if symbols:
        alt = "|".join(sorted(map(re.escape, symbols), key=len, reverse=True))
        rx = re.compile(r"(?<![A-Za-z0-9_])(" + alt + r")(?![A-Za-z0-9_])")
    jobs = [(r, False) for r in roots] + [(r, True) for r in labels_only_roots]
    for root, labels_only in jobs:
        for path in files_under(root):
            try:
                text = path.read_text()
            except (UnicodeDecodeError, OSError):
                skipped.append(str(path))
                continue
            # Lexical, so that a directory staged as a link keeps the
            # path it has in the repository.
            rel = os.path.relpath(str(path), str(base))
            only_labels = (labels_only or path.suffix == ".md"
                           or "fixtures" in path.parts)
            if path.suffix == ".py":
                code, comment = split_python(text)
            else:
                code, comment = split_plain(text)
            if rx is not None and not only_labels:
                for n in sorted(code):
                    for m in rx.finditer(code[n]):
                        hits.append((rel, n, "gene_symbol", m.group(1),
                                     code[n].strip()))
            lines = text.split("\n")
            for kind, prx, where, skip in patterns:
                if rel in skip:
                    continue
                if where == "code":
                    if only_labels:
                        continue
                    for n in sorted(code):
                        line = lines[n - 1] if n <= len(lines) else ""
                        if prx.search(line):
                            hits.append((rel, n, kind, kind, line.strip()))
                    continue
                for part in (code, comment):
                    for n in sorted(part):
                        if prx.search(part[n]):
                            hits.append((rel, n, kind, kind, part[n].strip()))
    return hits, skipped


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[1],
                                 formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--code", nargs="+", default=[], type=Path)
    ap.add_argument("--labels-only", nargs="*", default=[], type=Path)
    ap.add_argument("--gene-bed", nargs="*", default=[])
    ap.add_argument("--gene-table", nargs="*", default=[])
    ap.add_argument("--patterns", default=None)
    ap.add_argument("--exceptions", default=None)
    ap.add_argument("--base", type=Path, default=Path.cwd(),
                    help="Paths are reported and matched relative to this.")
    ap.add_argument("--out", type=Path, default=None,
                    help="Every hit, open or accepted, as a table.")
    ap.add_argument("--version", action="version", version=__version__)
    args = ap.parse_args()

    patterns, words = read_patterns(args.patterns)
    symbols = read_symbols(args.gene_bed, args.gene_table) - words
    entries, ceiling = read_exceptions(args.exceptions)
    hits, skipped = scan(args.code, args.labels_only, symbols, patterns,
                         args.base)

    used, open_hits, rows = set(), [], []
    for rel, n, kind, what, text in hits:
        entry = entries.get((rel, what))
        status = "accepted" if entry else "open"
        if entry:
            used.add((rel, what))
        else:
            open_hits.append((rel, n, kind, what, text))
        rows.append((rel, str(n), kind, what, status,
                     entry["class"] if entry else "",
                     entry["phase"] if entry else "", text[:160]))
    if args.out:
        with open(args.out, "w") as fh:
            fh.write("file\tline\tkind\tsymbol\tstatus\tclass\tphase\ttext\n")
            for r in rows:
                fh.write("\t".join(r) + "\n")

    unused = sorted(set(entries) - used)
    for rel, n, kind, what, text in open_hits:
        print(f"OPEN\t{rel}:{n}\t{kind}\t{what}\t{text[:120]}")
    for rel, what in unused:
        print(f"UNUSED EXCEPTION\t{rel}\t{what}\t(no such hit; remove the entry)")
    over = ceiling is not None and len(entries) > ceiling
    if over:
        print(f"TOO MANY EXCEPTIONS\t{len(entries)} entries, ceiling {ceiling}")
    elif ceiling is not None and len(entries) < ceiling:
        print(f"note: {len(entries)} entries, ceiling {ceiling}: lower the "
              f"ceiling to {len(entries)}")
    said_ceiling = f" (ceiling {ceiling})" if ceiling is not None else ""
    print(f"{len(symbols)} symbols; {len(hits)} hit(s) in code; "
          f"{len(open_hits)} open; {len(entries)} open exception(s)"
          f"{said_ceiling}; {len(skipped)} file(s) not text")
    return 1 if (open_hits or unused or over) else 0


if __name__ == "__main__":
    sys.exit(main())
