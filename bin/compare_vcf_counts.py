#!/usr/bin/env python3
"""
compare_vcf_counts.py

Counts what two VCFs hold, side by side, for compare_t2t_outputs.sh and
compare_hg38_outputs.sh. Prints one tab-separated line per figure:

    label <TAB> old value <TAB> new value

Figures
-------
  total records, PASS records
  one line per SVTYPE                           (--mode sv)
  one line per SUPP_VEC pattern                 (--supp-vec, the merged VCF)
  breakends at each anchor                      (--anchors with --panel-bed)
  a digest of the record set                    (always)

The digest catches what a count cannot: the same number of records at
different places. It is independent of record order. What goes into it:

  --mode sv      chromosome, position, SVTYPE, the far end (CHR2 and END, or
                 the mate named in a breakend ALT) and FILTER. Inserted and
                 deleted sequence is left out, so a change in the consensus
                 of an insertion alone is not a difference here.
  --mode small   chromosome, position, REF, ALT, FILTER and the genotype of
                 the first sample.

Breakends at an anchor
----------------------
The anchors are read from the anchor table (assets/al_fusion_anchors.tsv),
not listed here. An anchor's region is every interval of the panel BED whose
label shares a gene token with the anchor's name, by the same tokeniser the
annotator uses (bin/panel_labels.py). A record of SVTYPE BND or TRA is
counted at an anchor when either of its ends lies in that region, so a
junction written as two mate records counts twice and one written as a
single TRA record counts once. Anchors
with no interval on the panel are named in one line and not counted. Only
anchors with a breakend on at least one side get a line; the rest are
summed in one.

A file that is absent or empty gives NA for every figure; a file that cannot
be read gives ERR. Neither stops the script: the caller decides.

Reads plain and gzip or bgzip compressed VCF with the standard library, so
it needs no bcftools.
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import os
import re
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from panel_labels import norm_tokens  # noqa: E402

__version__ = "0.1.0"

MATE_RE = re.compile(r"[\[\]]([^\[\]:]+):(\d+)[\[\]]")
BREAKEND_TYPES = frozenset({"BND", "TRA"})
SUPP_VEC_NAMES = {
    "100": "Sniffles only", "010": "CuteSV only", "001": "Severus only",
    "110": "Sniffles + CuteSV", "101": "Sniffles + Severus",
    "011": "CuteSV + Severus", "111": "all three callers",
}


def load_anchor_regions(anchors_path, bed_path):
    """({anchor: [(chrom, start, end), ...]}, [anchors with no interval])."""
    intervals = []
    with open(bed_path) as fh:
        for line in fh:
            if not line.strip() or line.startswith(("#", "track", "browser")):
                continue
            f = line.rstrip("\n").split("\t")
            if len(f) < 4:
                continue
            intervals.append((f[0], int(f[1]), int(f[2]), norm_tokens(f[3])))
    regions, off_panel, order = {}, [], []
    with open(anchors_path) as fh:
        header = fh.readline().rstrip("\n").split("\t")
        col = header.index("anchor")
        for line in fh:
            f = line.rstrip("\n").split("\t")
            if len(f) <= col or not f[col].strip():
                continue
            name = f[col].strip()
            if name in regions or name in off_panel:
                continue            # an anchor listed twice is one region
            toks = norm_tokens(name)
            hit = [(c, s, e) for c, s, e, t in intervals if t & toks]
            if hit:
                regions[name] = hit
                order.append(name)
            else:
                off_panel.append(name)
    return {a: regions[a] for a in order}, off_panel


def info_field(info, key):
    for item in info.split(";"):
        if item.startswith(key + "="):
            return item[len(key) + 1:]
    return ""


def summarise(path, mode, regions, want_supp_vec):
    """Dict of figures for one VCF, or 'NA' / 'ERR'."""
    if not path or not os.path.isfile(path) or os.path.getsize(path) == 0:
        return "NA"
    out = {"total": 0, "pass": 0, "svtype": Counter(), "supp": Counter(),
           "anchor": Counter(), "digest": 0}
    opener = gzip.open if path.endswith(".gz") else open
    try:
        with opener(path, "rt") as fh:
            for line in fh:
                if line.startswith("#") or not line.strip():
                    continue
                f = line.rstrip("\n").split("\t")
                if len(f) < 8:
                    raise ValueError("record with fewer than 8 columns")
                chrom, pos, ref, alt, flt, info = (f[0], f[1], f[3], f[4],
                                                   f[6], f[7])
                out["total"] += 1
                if flt == "PASS":
                    out["pass"] += 1
                if mode == "sv":
                    svtype = info_field(info, "SVTYPE") or "none"
                    out["svtype"][svtype] += 1
                    m = MATE_RE.search(alt)
                    if m:
                        chr2, end = m.group(1), m.group(2)
                    else:
                        chr2 = info_field(info, "CHR2") or chrom
                        end = info_field(info, "END") or pos
                    key = (chrom, pos, svtype, chr2, end, flt)
                    if want_supp_vec:
                        out["supp"][info_field(info, "SUPP_VEC") or "none"] += 1
                    if regions and svtype in BREAKEND_TYPES:
                        ends = ((chrom, int(pos)),
                                (chr2, int(end) if end.isdigit() else -1))
                        for anchor, ivs in regions.items():
                            if any(c == ec and s <= ep <= e
                                   for ec, ep in ends for c, s, e in ivs):
                                out["anchor"][anchor] += 1
                else:
                    gt = f[9].split(":")[0] if len(f) > 9 else ""
                    key = (chrom, pos, ref, alt, flt, gt)
                h = hashlib.md5("\t".join(key).encode()).digest()
                out["digest"] = (out["digest"]
                                 + int.from_bytes(h[:8], "big")) % (1 << 64)
    except (OSError, EOFError, ValueError, UnicodeDecodeError) as exc:
        print(f"WARNING: cannot read {path}: {exc}", file=sys.stderr)
        return "ERR"
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--old", required=True)
    ap.add_argument("--new", required=True)
    ap.add_argument("--mode", choices=("sv", "small"), required=True)
    ap.add_argument("--supp-vec", action="store_true")
    ap.add_argument("--anchors")
    ap.add_argument("--panel-bed")
    ap.add_argument("--version", action="version",
                    version=f"%(prog)s {__version__}")
    args = ap.parse_args(argv)

    regions, off_panel = {}, []
    if args.anchors or args.panel_bed:
        if not (args.anchors and args.panel_bed):
            ap.error("--anchors and --panel-bed go together")
        regions, off_panel = load_anchor_regions(args.anchors, args.panel_bed)

    old = summarise(args.old, args.mode, regions, args.supp_vec)
    new = summarise(args.new, args.mode, regions, args.supp_vec)

    def val(side, getter):
        return side if isinstance(side, str) else getter(side)

    def row(label, getter):
        print(f"{label}\t{val(old, getter)}\t{val(new, getter)}")

    row("total records", lambda d: d["total"])
    row("PASS records", lambda d: d["pass"])

    def keys(name):
        ks = set()
        for side in (old, new):
            if not isinstance(side, str):
                ks |= set(side[name])
        return sorted(ks)

    if args.mode == "sv":
        for k in keys("svtype"):
            row(f"  SVTYPE={k}", lambda d, k=k: d["svtype"][k])
        if args.supp_vec:
            for k in keys("supp"):
                name = SUPP_VEC_NAMES.get(k, "")
                row(f"  SUPP_VEC={k} {name}".rstrip(),
                    lambda d, k=k: d["supp"][k])
        if regions:
            shown = keys("anchor")
            for a in regions:
                if a in shown:
                    row(f"  breakends at {a}", lambda d, a=a: d["anchor"][a])
            quiet = len(regions) - len(shown)
            print(f"#note\t{quiet} anchor(s) on the panel with no breakend "
                  f"on either side")
            if off_panel:
                print("#note\tanchor(s) with no interval on this panel, not "
                      "counted: " + ", ".join(off_panel))
    row("record digest", lambda d: format(d["digest"], "016x"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
