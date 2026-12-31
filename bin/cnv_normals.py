#!/usr/bin/env python3
"""
cnv_normals.py

What the scripts of the copy number read against normals share: the rules (assets/cnv_normal_rules.tsv), the tables with a
head, and the check that two files rest on the same bins.

A table begins with lines "#key=value". The key cnv_bins_sha256 is the checksum of the content of the bin file.
Every script stops where two files name different ones: numbers from different bins are never set against each other.
"""
from __future__ import annotations

import gzip
import hashlib
from pathlib import Path

BIN_COLUMNS = ["chrom", "start", "end", "region", "kind", "note", "gc", "masked", "repeats"]
EXON_COLUMNS = ["gene", "exon", "chrom", "start", "end", "region"]
KEY = "cnv_bins_sha256"


class CnvError(ValueError):
    pass


def opened(path):
    return gzip.open(path, "rt", encoding="utf-8") if str(path).endswith(".gz") else open(path, encoding="utf-8")


def read_rules(path, wanted):
    """{rule: number or text} of the rules table; stops where a wanted rule is not there."""
    out, columns = {}, None
    with opened(path) as fh:
        for line in fh:
            if line.startswith("#") or not line.strip():
                continue
            f = line.rstrip("\n").split("\t")
            if columns is None:
                columns = f
                continue
            if len(f) != len(columns):
                raise CnvError(f"{Path(path).name}: a row of {len(f)} cells, {len(columns)} expected: {f[0]}")
            if f[0] in out:
                raise CnvError(f"{Path(path).name}: the rule {f[0]} stands there twice")
            try:
                out[f[0]] = int(f[1])
            except ValueError:
                try:
                    out[f[0]] = float(f[1])
                except ValueError:
                    out[f[0]] = f[1]
    gone = [w for w in wanted if w not in out]
    if gone:
        raise CnvError(f"{Path(path).name}: no rule {', '.join(gone)}")
    return out


def content_sha256(path):
    """Of the text, so that a compressed copy has the same checksum."""
    h = hashlib.sha256()
    with (gzip.open(path, "rb") if str(path).endswith(".gz") else open(path, "rb")) as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def write_table(path, head, columns, rows):
    text = ("".join(f"#{k}={v}\n" for k, v in head.items()) + "\t".join(columns) + "\n"
            + "".join("\t".join(str(c) for c in r) + "\n" for r in rows)).encode()
    if str(path).endswith(".gz"):                       # no time and no name in the gzip: same numbers, same file
        with open(path, "wb") as raw, gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0) as fh:
            fh.write(text)
    else:
        Path(path).write_bytes(text)


def read_table(path, wanted=()):
    """(head, columns, rows) of a table write_table wrote."""
    head, columns, rows = {}, None, []
    with opened(path) as fh:
        for line in fh:
            line = line.rstrip("\n")
            if columns is None and line.startswith("#"):
                key, _, value = line[1:].partition("=")
                head[key] = value
            elif columns is None:
                columns = line.split("\t")
            else:
                rows.append(line.split("\t"))
    gone = [w for w in wanted if w not in (columns or [])]
    if gone:
        raise CnvError(f"{Path(path).name}: no column {', '.join(gone)}")
    return head, columns, rows


def same_bins(files):
    """The one checksum of the bins that all these heads name: {name: head}."""
    keys = {name: head.get(KEY, "not stated") for name, head in files.items()}
    if len(set(keys.values())) != 1 or "not stated" in keys.values():
        raise CnvError("the files rest on different bins: " + ", ".join(f"{n} {k[:12]}" for n, k in keys.items()))
    return next(iter(keys.values()))
