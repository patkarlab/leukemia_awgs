#!/usr/bin/env python3
"""
cnv_pool.py

The pooled reference of the normals of a panel, from their counts (bin/cnv_count.py), and one sample read against it with CNVkit.

  pool    writes the reference of CNVkit from the counts of the normals
  read    corrects one sample against it, cuts it into segments, and writes both with a line on the quality

The table of normals (--normals) lies beside the counts: number, sex (female or male), counts, sha256 of the counts. No name stands
in it. Counts that are those of the sample itself are left out, so that a normal is read against the others.

X and Y are read against normals of the sex of the sample only. With fewer than same_sex_min_normals of them the bins of X and Y are
taken out, and the head of the table says "not assessed": the depth of one normal is no reference.

CNVkit is used as it is, with two settings of its own: no correction for the edges of capture probes (--no-edge; there are no
probes), and no guess at the sex of a sample. Depth comes from the counts and not from CNVkit, whose own counting gives depth to a
deletion inside a read. Corrected are the share of G and C and, in the background, repeats.

Dependencies: numpy; the program cnvkit.py with Rscript and DNAcopy on the search path.
"""
from __future__ import annotations

import argparse
import math
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import cnv_normals

__version__ = "0.1.0"
RULES = ("same_sex_min_normals", "segment_threshold")
NORMAL_COLUMNS = ["number", "sex", "counts", "sha256"]
CNN = "chromosome\tstart\tend\tgene\tlog2\tdepth\n"
SEX_CHROMOSOMES = ("chrX", "chrY")
EMPTY_LOG2 = -20.0                      # what CNVkit writes for a bin without depth


def normals_of(path, sample_counts, rules, sex):
    """[(number, sex, path)] of the normals the sample is read against, the sample itself left out."""
    folder = Path(path).resolve().parent
    _h, _c, rows = cnv_normals.read_table(path, NORMAL_COLUMNS)
    own = cnv_normals.content_sha256(sample_counts) if sample_counts else ""
    out = []
    for number, nsex, name, sha in rows:
        if nsex not in ("female", "male"):
            raise cnv_normals.CnvError(f"{Path(path).name}: normal {number}: the sex is female or male, not {nsex}")
        there = cnv_normals.content_sha256(folder / name)
        if there != sha:
            raise cnv_normals.CnvError(f"{Path(path).name}: the counts of normal {number} are not the ones the table names")
        if there != own:
            out.append((number, nsex, folder / name))
    if not out:
        raise cnv_normals.CnvError(f"{Path(path).name}: no normal but the sample itself")
    return out


def one_copy_of(path):
    """The chromosomes the sample of a pool table (<prefix>.pool.tsv) has no two copies of: X and Y, but in a woman, where Y is not there at all."""
    _h, columns, facts = cnv_normals.read_table(path)
    return () if dict(zip(columns, facts[0]))["sex"] == "female" else SEX_CHROMOSOMES


def coverage(bins, counts, folder, name, keep=lambda chrom: True):
    """The counts in the two files CNVkit reads: (target, antitarget)."""
    out = []
    for word, background in (("targetcoverage", False), ("antitargetcoverage", True)):
        path = Path(folder) / f"{name}.{word}.cnn"
        with open(path, "w") as fh:
            fh.write(CNN)
            for b, c in zip(bins, counts):
                if (b[4] == "background") != background or not keep(b[0]) or c[3] == ".":
                    continue
                depth = int(c[3]) / (int(b[2]) - int(b[1]))
                fh.write(f"{b[0]}\t{b[1]}\t{b[2]}\t{'Antitarget' if background else b[3]}\t{math.log2(depth) if depth else EMPTY_LOG2:.6g}\t{depth:.6g}\n")
        out.append(path)
    return out


def run(command, log, work):
    done = subprocess.run([str(c) for c in command], capture_output=True, text=True, env={**os.environ, "TMPDIR": str(work)})
    with open(log, "a") as fh:
        fh.write("$ " + " ".join(Path(str(c)).name for c in command) + "\n" + done.stderr[-4000:] + "\n")
    if done.returncode:
        raise cnv_normals.CnvError(f"{Path(str(command[0])).name} {command[1]} stopped with {done.returncode}: {done.stderr.strip().splitlines()[-1] if done.stderr.strip() else ''}")


def same(bins, counts, name):
    if [tuple(b[:3]) for b in bins] != [tuple(c[:3]) for c in counts]:
        raise cnv_normals.CnvError(f"{name}: the counts do not follow the bins")


def make_pool(bins_path, normals, sex, reference, rules, out, log, work):
    head, _c, bins = cnv_normals.read_table(bins_path, cnv_normals.BIN_COLUMNS)
    key = cnv_normals.content_sha256(bins_path)
    files = {}
    for number, nsex, path in normals:
        chead, _cc, counts = cnv_normals.read_table(path)
        if chead.get(cnv_normals.KEY) != key:
            raise cnv_normals.CnvError(f"the counts of normal {number} rest on other bins")
        same(bins, counts, f"normal {number}")
        files[number] = (nsex, coverage(bins, counts, work, f"normal_{number}"))
    parts = []
    own_sex = [n for n, (s, _f) in files.items() if s == sex]
    sexes = len(own_sex) >= rules["same_sex_min_normals"]
    for word, members in (("all", list(files)), ("sex", own_sex if sexes else [])):
        if not members:
            continue
        path = Path(work) / f"reference.{word}.cnn"
        # one sex for all and a reference of that sex: CNVkit then shifts neither X nor Y
        flag = ["-x", "male", "-y"] if word == "sex" and sex == "male" else ["-x", "female"]
        run(["cnvkit.py", "reference", *[f for m in members for f in files[m][1]], "-f", reference, "--no-edge", *flag, "-o", path], log, work)
        with open(path) as fh:
            first = fh.readline()
            parts.append((word, first, [x for x in fh if (x.split("\t", 1)[0] in SEX_CHROMOSOMES) == (word == "sex")]))
    order = {(b[0], b[1]): i for i, b in enumerate(bins)}
    lines = sorted((x for _w, _f, p in parts for x in p), key=lambda x: order[tuple(x.split("\t", 2)[:2])])
    Path(out).write_text(parts[0][1] + "".join(lines))
    return {"key": key, "normals": len(files), "of_the_sex": len(own_sex), "x_y": "read" if sexes else "not assessed", "left_out": head.get("left_out", "")}


def read_sample(sample, bins_path, counts_path, pool, facts, rules, threads, prefix, log, work):
    """PREFIX.cnr and PREFIX.cns: the bins of the sample against the pool, and its segments."""
    _h, _c, bins = cnv_normals.read_table(bins_path)
    head, _c, counts = cnv_normals.read_table(counts_path)
    if head.get(cnv_normals.KEY) != facts["key"]:
        raise cnv_normals.CnvError("the counts of the sample rest on other bins")
    same(bins, counts, "the sample")
    keep = (lambda c: True) if facts["x_y"] == "read" else (lambda c: c not in SEX_CHROMOSOMES)
    target, anti = coverage(bins, counts, work, "sample", keep)
    cnr, cns = Path(f"{prefix}.cnr"), Path(f"{prefix}.cns")
    run(["cnvkit.py", "fix", target, anti, pool, "--no-edge", "-i", sample, "-o", cnr], log, work)
    # the R that stands beside CNVkit, with DNAcopy, and not the first one on the search path
    beside = Path(shutil.which("cnvkit.py")).parent / "Rscript"
    run(["cnvkit.py", "segment", cnr, "-m", "cbs", "-t", rules["segment_threshold"], "-p", threads,
         "--rscript-path", beside if beside.exists() else "Rscript", "-o", cns], log, work)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sample", required=True)
    ap.add_argument("--counts", required=True, type=Path)
    ap.add_argument("--sex", required=True, choices=("female", "male", "not stated"))
    ap.add_argument("--bins", required=True, type=Path)
    ap.add_argument("--normals", required=True, type=Path)
    ap.add_argument("--reference", required=True, type=Path)
    ap.add_argument("--rules", required=True, type=Path)
    ap.add_argument("--threads", type=int, default=8)
    ap.add_argument("--out-prefix", required=True, type=Path)
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    a = ap.parse_args(argv)
    rules = cnv_normals.read_rules(a.rules, RULES)
    log = Path(f"{a.out_prefix}.cnvkit.log")
    log.write_text("")
    if not shutil.which("cnvkit.py"):
        raise cnv_normals.CnvError("cnvkit.py is not on the search path")
    normals = normals_of(a.normals, a.counts, rules, a.sex)
    with tempfile.TemporaryDirectory(dir=a.out_prefix.resolve().parent) as work:
        pool = Path(f"{a.out_prefix}.pool.cnn")
        facts = make_pool(a.bins, normals, a.sex, a.reference, rules, pool, log, work)
        read_sample(a.sample, a.bins, a.counts, pool, facts, rules, a.threads, a.out_prefix, log, work)
    cnv_normals.write_table(f"{a.out_prefix}.pool.tsv", {cnv_normals.KEY: facts["key"]}, ["normals", "of_the_sex", "x_y", "sex"],
                            [(facts["normals"], facts["of_the_sex"], facts["x_y"], a.sex)])
    print(f"{facts['normals']} normals, {facts['of_the_sex']} of the sex; X and Y {facts['x_y']}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (cnv_normals.CnvError, OSError) as exc:
        sys.exit(f"ERROR: {exc}")
