#!/usr/bin/env python3
"""
compare_runs.py

Two output folders of the same samples, file by file: what is the same, what differs for a reason that is written down, and what differs without one.

  compare_runs.py FIRST SECOND [--known assets/compare_known.tsv] [--rename FILE] [--reads] [--threads N] [--table FILE]

A table is compared by its rows, whatever their order, and where rows differ by its columns; an entry of a VCF's INFO counts as a column. Tables in a
report's pages are read from the page's own files; a JSON file is one row, with a column for each value. A page is unpacked, and dates are left out. An alignment is compared by its size alone, with
--reads by a checksum over all its records that does not depend on their order. Heads of files (lines with ##) hold dates and places and are named apart.

--known is a table of what is known to differ between two runs, and why: files (a pattern of the path, SAMPLE standing for the name of a sample),
columns (a pattern, * for every one), how, cause. how says what is done before the comparison:
  words       the words of a cell in the order of the alphabet
  events      the numbers in the names of events left out
  number:X    two numbers are the same when they differ by no more than the part X of their size
  left_out    the column is not compared; with the column * the file is not

--rename is a file with two columns, separated by a tab: a text in the names and contents of FIRST, and what stands for it in SECOND (the name of
a sample, a folder). It is a file, so that no name of a sample stands on the command line.

Ends with 1 where something differs without a cause, or a file is on one side alone.
"""
from __future__ import annotations

import argparse
import base64
import fnmatch
import gzip
import hashlib
import json
import re
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(REPO / "bin"), str(REPO / "bin" / "report_builder")]
import column_store  # noqa: E402
import software_record  # noqa: E402

__version__ = "0.1.0"
COLUMNS = ("files", "columns", "how", "cause")
TABLES = (".tsv", ".csv", ".vcf", ".gvcf", ".txt", ".bed", ".seg", ".bedgraph", ".log", ".yml", ".out")
PAGES = (".html", ".js", ".json", ".svg", ".css")
DATE = re.compile(r"20\d\d-\d\d-\d\d(?:[T _]?\d\d[:-]?\d\d[:-]?\d\d(?:\.\d+)?)?(?: ?(?:UTC|IST|Z|[+-]\d\d:?\d\d))?")
EVENT = re.compile(r"ID_\d+(?:_[12AB])?")
PACKED = re.compile(r"data:[a-z/+.-]+;base64,([A-Za-z0-9+/=]+)")


def text_of(path):
    data = Path(path).read_bytes()
    return (gzip.decompress(data) if data[:2] == b"\x1f\x8b" else data).decode("latin-1")


def renamed(text, names):
    for old, new in names:
        text = text.replace(old, new)
    return text


def words(cell):
    for sign in ("; ", ";", "|", ",", " "):
        if sign in cell:
            cell = sign.join(sorted(cell.split(sign)))
    return cell


def unpacked(page):
    """The text of a page with what it holds packed, dates left out."""
    def inner(m):
        raw = base64.b64decode(m[1])
        raw = gzip.decompress(raw) if raw[:2] == b"\x1f\x8b" else raw
        return "[" + unpacked(raw.decode("latin-1")) + "]"
    return DATE.sub("DATE", PACKED.sub(inner, page))


def rows_of(text, name):
    """[{column: cell}] of a table in a file; a file without a head has the numbers of its columns as names."""
    lines = [ln for ln in text.splitlines() if ln and not ln.startswith("##")]
    if not lines:
        return []
    sign = "," if name.removesuffix(".gz").endswith(".csv") else "\t"
    cells = [ln.split(sign) for ln in lines]
    first = next((i for i, ln in enumerate(lines) if not ln.startswith("#")), 0)
    under = first and len(cells[first - 1]) == len(cells[first]) > 1          # the head is the last line that begins with #
    cells = cells[first - 1 if under else first:]
    head = [cells[0][0].lstrip("# "), *cells[0][1:]] if under else cells[0]
    if under or len(set(head)) == len(head) > 1 and not any(re.fullmatch(r"-?\d+(\.\d+)?", c) for c in head):
        cells = cells[1:]
    else:
        head = [str(i + 1) for i in range(max(map(len, cells)))]
    out = []
    for row in cells:
        d = dict(zip(head, row))
        for i, extra in enumerate(row[len(head):]):
            d[f"+{i + 1}"] = extra
        if "INFO" in d and "FILTER" in d:
            for part in d.pop("INFO").split(";"):
                key, _, value = part.partition("=")
                d["INFO:" + key] = value
        out.append(d)
    return out


def report_rows(path, names):
    """The rows of a table as a page of the report holds it; None where the file holds none."""
    try:
        found = [x for x in column_store.read_file(Path(path)) if isinstance(x, dict)]
    except column_store.StoreError:
        return None
    if not found:
        return None
    columns = found[0]
    n = max([len(base64.b64decode(c["b"])) // c["w"] for c in columns.values() if c.get("w")] or [1])
    cells = {renamed(k, names): [renamed(x, names) for x in column_store.cells_of(c, n)] for k, c in columns.items() if c["v"]}
    return [dict(zip(cells, r)) for r in zip(*cells.values())]


def entries(value, name=""):
    """The values of a JSON file, each under the names that lead to it."""
    if isinstance(value, (dict, list)):
        for key, v in value.items() if isinstance(value, dict) else enumerate(value):
            yield from entries(v, f"{name}/{key}")
    else:
        yield name, str(value)


def piece_rows(path, names):
    """The rows of a table as the report holds them by row, in pieces."""
    rows = next(x for x in column_store.read_piece(Path(path)) if isinstance(x, list))
    return [{str(i): renamed(str(c), names) for i, c in enumerate(r)} for r in rows]


def rules_for(name, known, samples):
    plain = name
    for s in samples:
        plain = plain.replace(s, "SAMPLE")
    return [r for r in known if fnmatch.fnmatchcase(plain, r["files"])]


def close(a, b, part):
    """Are two columns the same but for their last decimals? Cells that are no number have to be the same."""
    def split(cells):
        numbers, rest = [], []
        for c in cells:
            try:
                numbers.append(float(c))
            except ValueError:
                rest.append(c)
        return sorted(numbers), Counter(rest)
    (x, p), (y, q) = split(a), split(b)
    return p == q and len(x) == len(y) and all(u == v or abs(u - v) <= part * max(abs(u), abs(v)) or u != u and v != v for u, v in zip(x, y))


def compare_rows(a, b, rules):
    """(state, what): the same / known / DIFFERENT, with the columns and their causes."""
    if len(a) != len(b):
        return "DIFFERENT", f"{len(a)} and {len(b)} rows"
    names = list(dict.fromkeys(c for d in (a, b) for r in d for c in r))
    key = lambda rows, cols: Counter(tuple(r.get(c) for c in cols) for r in rows)  # noqa: E731
    if key(a, names) == key(b, names):
        return "the same", "the order of the rows"
    causes, left = [], []
    for c in names:
        x, y = [r.get(c, "") for r in a], [r.get(c, "") for r in b]
        if Counter(x) == Counter(y):
            continue
        cause = None
        for r in (r for r in rules if fnmatch.fnmatchcase(c, r["columns"])):
            if r["how"] == "left_out":
                same = True
            elif r["how"] == "words":
                x, y = [words(v) for v in x], [words(v) for v in y]
                same = Counter(x) == Counter(y)
            elif r["how"] == "events":
                x, y = [EVENT.sub("ID", v) for v in x], [EVENT.sub("ID", v) for v in y]
                same = Counter(x) == Counter(y)
            else:
                same = close(x, y, float(r["how"].split(":")[1]))
            cause = r["cause"]
            if same:
                if r["how"] in ("words", "events"):
                    for rows, column in ((a, x), (b, y)):
                        for row, v in zip(rows, column):
                            row[c] = v
                else:
                    left.append(c)
                break
        if cause:
            causes.append((c, cause))
    rest = [c for c in names if c not in left]
    if key(a, rest) == key(b, rest):
        return "known", "; ".join(dict.fromkeys(why for _c, why in causes)) + " (" + ", ".join(c for c, _w in causes) + ")"
    alone = [c for c in rest if Counter(r.get(c) for r in a) != Counter(r.get(c) for r in b)]
    p, q = key(a, rest), key(b, rest)
    return "DIFFERENT", f"{sum((p - q).values())} of {len(a)} rows; columns: {', '.join(alone) or 'the same values in other rows'}"


def reads_sum(path):
    """Number of records of an alignment and the sum of their checksums, which does not depend on their order. The read group is left out."""
    import pysam
    n = total = 0
    with pysam.AlignmentFile(str(path), check_sq=False, threads=2) as bam:
        for r in bam.fetch(until_eof=True):
            r.set_tag("RG", None)
            n += 1
            total += int.from_bytes(hashlib.blake2b(r.to_string().encode(), digest_size=8).digest(), "big")
    return n, total % 2 ** 64


def compare_file(job):
    name, first, second, known, names, samples, reads = job
    rules = rules_for(name, known, samples)
    whole = [r for r in rules if r["columns"] == "*" and r["how"] == "left_out"]
    low = name.removesuffix(".gz").removesuffix(".bgz")
    try:
        x, y = Path(first).read_bytes() if not low.endswith((".bam", ".cram")) else b"", b""
        if low.endswith((".bam", ".cram")):
            if reads:
                p, q = reads_sum(first), reads_sum(second)
                return name, "the same" if p == q else "DIFFERENT", f"{p[0]} and {q[0]} records"
            p, q = Path(first).stat().st_size, Path(second).stat().st_size
            return name, "not compared", f"an alignment; {p} and {q} bytes"
        y = Path(second).read_bytes()
        if x == y:
            return name, "the same", ""
        if whole:
            return name, "known", whole[0]["cause"]
        if low.endswith((".bai", ".tbi", ".csi", ".idx")):
            return name, "not compared", "an index"
        if low.endswith(TABLES):
            s, t = renamed(text_of(first), names), text_of(second)
            if s == t:
                return name, "the same", ""
            bare = lambda v: [ln for ln in DATE.sub("DATE", v).splitlines() if not ln.startswith("##")]  # noqa: E731
            if bare(s) == bare(t):
                return name, "the same", "but for dates and the head"
            return (name, *compare_rows(rows_of(s, low), rows_of(t, low), rules))
        if low.endswith(".json"):
            a, b = json.loads(renamed(text_of(first), names)), json.loads(text_of(second))
            return (name, *compare_rows([dict(entries(a))], [dict(entries(b))], rules))
        if "/data/" in name and "/rows/" in name:
            return (name, *compare_rows(piece_rows(first, names), piece_rows(second, ()), rules))
        if "/data/" in name and low.endswith(".js"):
            p, q = report_rows(first, names), report_rows(second, ())
            if p is not None and q is not None:
                return (name, *compare_rows(p, q, rules))
        if low.endswith(PAGES):
            s, t = renamed(unpacked(text_of(first)), names), unpacked(text_of(second))
            if any(r["how"] == "events" for r in rules):
                s, t = EVENT.sub("ID", s), EVENT.sub("ID", t)
            return (name, "the same", "after unpacking, but for dates") if s == t else (name, "DIFFERENT", "a page")
        if low.endswith(".pdf"):
            bare = lambda v: re.sub(rb"\(D:\d{14}[^)]*\)|/ID ?\[[^]]*\]", b"", v)  # noqa: E731
            return (name, "the same", "but for dates") if bare(x) == bare(y) else (name, "DIFFERENT", "a picture")
        return name, "DIFFERENT", f"{len(x)} and {len(y)} bytes"
    except (OSError, ValueError, UnicodeError, EOFError) as exc:
        return name, "DIFFERENT", f"could not be compared: {type(exc).__name__}"


def files_of(folder):
    return {p.relative_to(folder).as_posix(): p for p in Path(folder).rglob("*") if p.is_file()}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    ap.add_argument("first", type=Path)
    ap.add_argument("second", type=Path)
    ap.add_argument("--known", type=Path, default=REPO / "assets" / "compare_known.tsv")
    ap.add_argument("--rename", type=Path)
    ap.add_argument("--sample", action="append", default=[], help="name of a sample in SECOND; without it the folders of its report")
    ap.add_argument("--reads", action="store_true")
    ap.add_argument("--threads", type=int, default=12)
    ap.add_argument("--table", type=Path)
    a = ap.parse_args(argv)
    for folder in (a.first, a.second):
        if not folder.is_dir():
            sys.exit(f"ERROR: {folder} is no folder")
    known = software_record.read_tsv(a.known)
    if any(set(COLUMNS) - set(r) for r in known) or any(not re.fullmatch(r"words|events|left_out|number:[\d.e-]+", r["how"]) for r in known):
        sys.exit(f"ERROR: {a.known}: each row has files, columns, how and cause, and how is one of four")
    names = []
    if a.rename:
        names = [tuple(ln.rstrip("\n").split("\t")) for ln in open(a.rename, encoding="utf-8") if ln.strip()]
        if any(len(n) != 2 for n in names):
            sys.exit("ERROR: --rename: each line has two columns")
        names.sort(key=lambda n: -len(n[0]))
    first = {renamed(n, names): p for n, p in files_of(a.first).items()}
    second = files_of(a.second)
    samples = a.sample or sorted((p.name for p in (a.second / "report").glob("*") if p.is_dir()), key=len, reverse=True)
    # pages named after an event whose number is another in each run
    apart = [Counter(EVENT.sub("ID", n) for n in mine if EVENT.search(n) and any(r["how"] == "events" for r in rules_for(n, known, samples))) for mine in (set(first) - set(second), set(second) - set(first))]
    paired = {n for n in apart[0] if apart[0][n] == apart[1][n]}
    out = [(n, "known", "a page named after an event, which has another number; as many on the other side") if EVENT.sub("ID", n) in paired and EVENT.search(n) else (n, "ONE SIDE ALONE", "in the first" if n in first else "in the second") for n in sorted(set(first) ^ set(second))]
    jobs = [(n, str(first[n]), str(second[n]), known, names, samples, a.reads) for n in sorted(set(first) & set(second))]
    with ProcessPoolExecutor(a.threads) as pool:
        out += pool.map(compare_file, jobs, chunksize=8)
    if a.table:
        software_record.write_tsv(a.table, ("file", "state", "what"), out)
    count = Counter(s for _n, s, _w in out)
    print("; ".join(f"{n} {s}" for s, n in count.most_common()) + f"; {len(out)} files")
    for state in ("known", "not compared"):
        for why, n in Counter(w if state == "known" else w.split(";")[0] for _n, s, w in out if s == state).most_common():
            print(f"{state}\t{n}\t{why[:300]}")
    wrong = [r for r in out if r[1] in ("DIFFERENT", "ONE SIDE ALONE")]
    for n, s, w in wrong:
        print(f"{s}\t{n}\t{w[:400]}")
    return 1 if wrong else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except software_record.SoftwareError as exc:
        sys.exit(f"ERROR: {exc}")
