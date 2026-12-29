#!/usr/bin/env python3
"""
derive_enrichment_assets.py

Derives, from the panel bundle, the files the pipeline needs in order to tell
a sample enriched with the rev 5.2 MinKNOW BED from one enriched with the
rev 5.1 BED, and writes them to assets/.

Why these files are generated and not typed
-------------------------------------------
The MinKNOW target file has the same name at rev 5.1 and rev 5.2
(aWGS_AL_v2_t2t_NC_forMaskedY.bed), so only its checksum tells the two apart.
A rev 5.1 run looks normal and silently lacks the 26 pharmacogenomic targets
added at rev 5.2; the SOP requires those to be reported as not assessed, and
the panel-of-normals specification requires focal copy number to stay off the
intervals that were not enriched. The pipeline therefore needs to know
exactly which intervals and which entries rev 5.2 added. Those are a
difference between two released BEDs, so they are computed from the BEDs and
checked against the figures the bundle states, never written by hand.

Outputs (all under assets/)
---------------------------
  aWGS_AL_v2_rev51_t2t_chr.bed
  aWGS_AL_v2_rev51_t2t_NC_forMaskedY.bed
      Copies of the bundle's legacy_rev51/ files, renamed so they cannot be
      mistaken for the current release. Checked against the released MD5s.
  aWGS_AL_v2_rev52_added_intervals_chr.bed
      The rev 5.2 merged intervals that overlap no rev 5.1 interval,
      chr-named. (The same derivation from the NC-named BEDs is made and
      must agree, but is not written: readers translate contig names with
      chm13v2.0_chr2nc.tsv.)
  chm13v2.0_censat.bed
  chm13v2.0_chr2nc.tsv
      Copies of the bundle's scripts/censat.bed (centromeric satellite
      annotation of T2T-CHM13v2.0) and reference/chr2nc.tsv (chr name to
      NC accession). Read by bin/check_enrichment_depth.py. Checked against
      the MD5s in the bundle's MANIFEST.md.
  aWGS_AL_v2_rev52_added_pgx.tsv
      The entries of PGX_ADD in the bundle's pgx_definitions_rev52.py, each
      with its gene coordinates, the rev 5.2 interval that carries it, and
      whether that interval already existed at rev 5.1. Two of the 26
      entries merged into an interval that rev 5.1 already enriched; the
      SOP nevertheless reports all 26 as not assessed on a rev 5.1 run, and
      the column records the fact without changing that rule.

Assertions (any failure exits non-zero and writes nothing)
----------------------------------------------------------
  * the bundle BEDs carry the released checksums;
  * rev 5.2 adds exactly 22 intervals and 2,857,927 bp, the figures in the
    bundle's audit document;
  * the NC-named derivation (from the two NC_forMaskedY BEDs) gives the same
    22 intervals as the chr-named one;
  * PGX_ADD holds 26 entries; each is a feature of the rev 5.2 gene BED and
    lies inside exactly one rev 5.2 interval; 24 lie in added intervals and
    2 in an interval rev 5.1 already had (the audit document's figures);
    every added interval carries at least one entry.

Usage
-----
  derive_enrichment_assets.py --bundle /path/to/AL_aWGS_panel_rev5.3
  derive_enrichment_assets.py --bundle ... --check     # compare, write nothing
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent

# Released checksums (first eight characters of the MD5), from the bundle's
# MANIFEST.md and audit document.
RELEASED = {
    "bed/aWGS_AL_v2_t2t_chr.bed": "ba9a12d2",
    "bed/aWGS_AL_v2_t2t_NC_forMaskedY.bed": "07636853",
    "bed/aWGS_AL_v2_t2t_genes_chr.bed": "58ef19d4",
    "legacy_rev51/aWGS_AL_v2_t2t_chr.bed": "cb0e5ff6",
    "legacy_rev51/aWGS_AL_v2_t2t_NC_forMaskedY.bed": "4297f09f",
    "scripts/censat.bed": "23b2084d",
    "reference/chr2nc.tsv": "f5bfa36c",
}
EXPECT_ADDED_INTERVALS = 22
EXPECT_ADDED_BP = 2_857_927
EXPECT_ADDED_PGX = 26
# "2 additions fall inside [an] existing window and add no bp" (bundle audit).
EXPECT_PGX_IN_EXISTING_INTERVAL = 2


class DeriveError(Exception):
    pass


def md5_prefix(data: bytes) -> str:
    return hashlib.md5(data).hexdigest()[:8]


def read_released(bundle: Path, rel: str) -> bytes:
    path = bundle / rel
    if not path.is_file():
        raise DeriveError(f"bundle file not found: {path}")
    data = path.read_bytes()
    got = md5_prefix(data)
    if got != RELEASED[rel]:
        raise DeriveError(
            f"{path}: MD5 {got} is not the released {RELEASED[rel]}")
    return data


def parse_bed(data: bytes):
    rows = []
    for line in data.decode().splitlines():
        if not line.strip() or line.startswith(("#", "track", "browser")):
            continue
        f = line.split("\t")
        rows.append((f[0], int(f[1]), int(f[2]), f[3] if len(f) > 3 else ""))
    return rows


def without_overlap(new_rows, old_rows):
    """Rows of new_rows that overlap no row of old_rows (bedtools -v)."""
    by_chrom = {}
    for c, s, e, _ in old_rows:
        by_chrom.setdefault(c, []).append((s, e))
    out = []
    for c, s, e, name in new_rows:
        if not any(s < oe and os_ < e for os_, oe in by_chrom.get(c, [])):
            out.append((c, s, e, name))
    return out


def bed_text(rows) -> str:
    return "".join(f"{c}\t{s}\t{e}\t{n}\n" for c, s, e, n in rows)


def load_pgx_add(bundle: Path):
    path = bundle / "scripts" / "pgx_definitions_rev52.py"
    if not path.is_file():
        raise DeriveError(f"bundle file not found: {path}")
    spec = importlib.util.spec_from_file_location("pgx_definitions_rev52", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return list(mod.PGX_ADD)


def derive(bundle: Path) -> dict:
    """Returns {asset file name: bytes}."""
    r52_chr = read_released(bundle, "bed/aWGS_AL_v2_t2t_chr.bed")
    r52_nc = read_released(bundle, "bed/aWGS_AL_v2_t2t_NC_forMaskedY.bed")
    r52_genes = read_released(bundle, "bed/aWGS_AL_v2_t2t_genes_chr.bed")
    r51_chr = read_released(bundle, "legacy_rev51/aWGS_AL_v2_t2t_chr.bed")
    r51_nc = read_released(
        bundle, "legacy_rev51/aWGS_AL_v2_t2t_NC_forMaskedY.bed")

    added_chr = without_overlap(parse_bed(r52_chr), parse_bed(r51_chr))
    added_nc = without_overlap(parse_bed(r52_nc), parse_bed(r51_nc))

    n = len(added_chr)
    bp = sum(e - s for _, s, e, _ in added_chr)
    if n != EXPECT_ADDED_INTERVALS or bp != EXPECT_ADDED_BP:
        raise DeriveError(
            f"rev 5.2 adds {n} intervals / {bp} bp; the bundle states "
            f"{EXPECT_ADDED_INTERVALS} / {EXPECT_ADDED_BP}")

    # The NC derivation must describe the same intervals.
    chr2nc = {}
    chr2nc_bytes = read_released(bundle, "reference/chr2nc.tsv")
    censat_bytes = read_released(bundle, "scripts/censat.bed")
    for line in chr2nc_bytes.decode().splitlines():
        if line.strip():
            c, nc = line.split()[:2]
            chr2nc[c] = nc
    via_map = [(chr2nc[c], s, e, name) for c, s, e, name in added_chr]
    if sorted(via_map) != sorted(added_nc):
        raise DeriveError(
            "the added intervals derived from the chr BEDs and from the "
            "NC_forMaskedY BEDs differ")

    # Pharmacogenomic entries added at rev 5.2.
    pgx = load_pgx_add(bundle)
    if len(pgx) != EXPECT_ADDED_PGX:
        raise DeriveError(
            f"PGX_ADD holds {len(pgx)} entries; expected {EXPECT_ADDED_PGX}")
    genes = {name: (c, s, e) for c, s, e, name in parse_bed(r52_genes)}
    lines = ["#gene\ttier\tchrom\tgene_start\tgene_end\tinterval\t"
             "interval_start\tinterval_end\tinterval_existed_at_rev51\n"]
    all_52 = parse_bed(r52_chr)
    added_keys = {(c, s, e) for c, s, e, _ in added_chr}
    carried = set()
    in_existing = 0
    for entry in pgx:
        sym = entry["sym"]
        if sym not in genes:
            raise DeriveError(f"{sym}: not a feature of the rev 5.2 gene BED")
        c, s, e = genes[sym]
        home = [(ic, is_, ie, iname) for ic, is_, ie, iname in all_52
                if ic == c and is_ <= s and e <= ie]
        if len(home) != 1:
            raise DeriveError(
                f"{sym}: lies inside {len(home)} rev 5.2 intervals, expected 1")
        ic, is_, ie, iname = home[0]
        existed = (ic, is_, ie) not in added_keys
        if existed:
            in_existing += 1
        else:
            carried.add((ic, is_, ie))
        lines.append(f"{sym}\t{entry['tier']}\t{c}\t{s}\t{e}\t{iname}\t"
                     f"{is_}\t{ie}\t{'yes' if existed else 'no'}\n")
    if in_existing != EXPECT_PGX_IN_EXISTING_INTERVAL:
        raise DeriveError(
            f"{in_existing} PGX_ADD entries lie in an interval rev 5.1 "
            f"already had; the bundle states "
            f"{EXPECT_PGX_IN_EXISTING_INTERVAL}")
    empty = [r for r in added_chr if (r[0], r[1], r[2]) not in carried]
    if empty:
        raise DeriveError(
            f"{len(empty)} added interval(s) carry no PGX_ADD entry: "
            + ", ".join(r[3] for r in empty))

    return {
        "aWGS_AL_v2_rev51_t2t_chr.bed": r51_chr,
        "aWGS_AL_v2_rev51_t2t_NC_forMaskedY.bed": r51_nc,
        "aWGS_AL_v2_rev52_added_intervals_chr.bed": bed_text(added_chr).encode(),
        "aWGS_AL_v2_rev52_added_pgx.tsv": "".join(lines).encode(),
        "chm13v2.0_censat.bed": censat_bytes,
        "chm13v2.0_chr2nc.tsv": chr2nc_bytes,
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--bundle", required=True, type=Path,
                    help="root of the panel bundle (holds bed/, legacy_rev51/, "
                         "reference/, scripts/)")
    ap.add_argument("--assets", type=Path, default=REPO / "assets")
    ap.add_argument("--check", action="store_true",
                    help="compare with the files already in assets/; write "
                         "nothing; exit 1 on any difference")
    args = ap.parse_args(argv)

    try:
        out = derive(args.bundle)
    except DeriveError as exc:
        print(f"derive_enrichment_assets: FAILED: {exc}", file=sys.stderr)
        return 1

    status = 0
    for name, data in out.items():
        path = args.assets / name
        if args.check:
            same = path.is_file() and path.read_bytes() == data
            print(f"{'same' if same else 'DIFFERENT'}\t{md5_prefix(data)}\t{name}")
            if not same:
                status = 1
        else:
            path.write_bytes(data)
            print(f"wrote\t{md5_prefix(data)}\t{name}")
    return status


if __name__ == "__main__":
    sys.exit(main())
