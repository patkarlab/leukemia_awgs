#!/usr/bin/env python3
"""
derive_anchor_windows.py

Derives, from the panel bundle, the window around each enhancer-class anchor
of aWGS_AL_v2 and writes assets/aWGS_AL_v2_anchor_windows.tsv.

Why a window, and why it is derived
-----------------------------------
An anchor fires when a breakend lies inside the gene body. That is right for
a gene that fuses, and wrong for a gene that is switched on from outside:
TLX3, TLX1, LMO2, TAL1, MEF2C and MYC are activated by an enhancer brought
next to them, the immunoglobulin and T-cell receptor loci lend theirs, and
MECOM breaks upstream of EVI1, whose T2T gene model is the short EVI1 span.
For those anchors the rule becomes "inside the entry's own design flank".

The flank is a property of the panel design, so it is read from the bundle
and never typed. The bundle states it in three places, which do not always
agree:

  scripts/panel_definitions.py   the flank of the entry, or none, in which
                                 case scripts/resolve_coords.py takes the
                                 role default (500 kb)
  scripts/genes_t2t.tsv          column "Flank_bp (ADOPTED lean rule)"
  scripts/build_rev52_beds.py    FLANK_OVERRIDE, applied over that column
                                 when the BED was built

The released BED is what was enriched, so it decides (laboratory,
21 Dec 2026). The window of an entry is its built flank, that is the
FLANK_OVERRIDE value where there is one and the adopted column otherwise,
and it is asserted against the BED: the gene with its window must lie inside
one merged interval. Where the interval ends before the flank does (a
chromosome end, or the edge the design gave the interval), the window stops
at the interval edge and the note says so. Where panel_definitions.py would
give another value, the note says that too.

Which anchors get a window
--------------------------
Every anchor of the classes given with --classes (enhancer_target and
enhancer_hijack), and every anchor named with --also (an anchor of another
class that the design gives a window). The command used is written into the
header of the output, so the list is on record and not in code; give --also
as that header has it.

Output columns
--------------
  anchor            as in al_fusion_anchors.tsv
  anchor_class      as in al_fusion_anchors.tsv
  chrom             T2T-CHM13v2.0, chr-named
  gene_start        0-based start of the entry, as in the gene BED
  gene_end          end of the entry
  window_left_bp    bases before gene_start that belong to the window
  window_right_bp   bases after gene_end that belong to the window
  design_flank_bp   the built flank
  source            where the built flank was read
  note              interval-edge cuts and disagreements between sources

Assertions (any failure exits non-zero and writes nothing)
----------------------------------------------------------
  * the three bundle scripts and the BED carry the checksums of the
    bundle's MANIFEST.md;
  * every anchor asked for is an entry of genes_t2t.tsv and a feature of
    the gene BED, with the same coordinates in both;
  * the entry lies inside exactly one merged interval of the panel BED;
  * on each side the interval leaves room for the built flank, or the
    window is cut to the room there is and the note records it; a window
    of zero on both sides is an error.

Usage
-----
  derive_anchor_windows.py --bundle /path/to/AL_aWGS_panel_rev5.3
  derive_anchor_windows.py --bundle ... --check     # compare with assets/
"""

from __future__ import annotations

import argparse
import ast
import csv
import hashlib
import importlib.util
import re
import sys
from pathlib import Path

__version__ = "0.1.0"

REPO = Path(__file__).resolve().parent.parent
OUT_NAME = "aWGS_AL_v2_anchor_windows.tsv"
PANEL_BED = "aWGS_AL_v2_t2t_chr.bed"
GENE_BED = "aWGS_AL_v2_t2t_genes_chr.bed"
ADOPTED = "Flank_bp (ADOPTED lean rule)"
COLUMNS = ["anchor", "anchor_class", "chrom", "gene_start", "gene_end",
           "window_left_bp", "window_right_bp", "design_flank_bp", "source",
           "note"]


class DeriveError(Exception):
    pass


def md5(path: Path) -> str:
    return hashlib.md5(path.read_bytes()).hexdigest()


def manifest_md5(bundle: Path) -> dict:
    """Relative path -> MD5, from the bundle's MANIFEST.md."""
    out = {}
    for line in (bundle / "MANIFEST.md").read_text().splitlines():
        m = re.match(r"^([0-9a-f]{32})\s+[\d,]+\s+(\S+)\s*$", line.strip())
        if m:
            out[m.group(2)] = m.group(1)
    return out


def check_released(bundle: Path, rel: str, manifest: dict) -> Path:
    path = bundle / rel
    if not path.is_file():
        raise DeriveError(f"bundle file not found: {path}")
    want = manifest.get(rel)
    if want is None:
        raise DeriveError(f"{rel} is not listed in the bundle's MANIFEST.md")
    got = md5(path)
    if got != want:
        raise DeriveError(f"{rel}: MD5 {got} is not the manifest's {want}")
    return path


def flank_override(path: Path) -> dict:
    """FLANK_OVERRIDE of build_rev52_beds.py, read without running it."""
    tree = ast.parse(path.read_text())
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
                isinstance(t, ast.Name) and t.id == "FLANK_OVERRIDE"
                for t in node.targets):
            return ast.literal_eval(node.value)
    raise DeriveError(f"{path.name}: no FLANK_OVERRIDE assignment found")


def definitions_flank(path: Path) -> dict:
    """Entry -> flank as resolve_coords.py resolves panel_definitions.py."""
    spec = importlib.util.spec_from_file_location("panel_definitions", path)
    mod = importlib.util.module_from_spec(spec)
    # panel_definitions.py imports its sibling modules by bare name; the
    # bundle is read only, so no bytecode is written beside them
    sys.path.insert(0, str(path.parent))
    keep, sys.dont_write_bytecode = sys.dont_write_bytecode, True
    try:
        spec.loader.exec_module(mod)
    finally:
        sys.dont_write_bytecode = keep
        sys.path.remove(str(path.parent))
    out = {}
    for sym, e in mod.G.items():
        roles = set(e["roles"])
        fl = e["flank"]
        default = 0
        if roles & {"SNV", "GERM", "PGX"}:
            default = max(default, mod.FLANK_MUT)
        if roles & {"ANCHOR", "PARTNER", "REGION"}:
            default = max(default, mod.FLANK_SV)
        flank = max(fl or 0, default)
        if sym == "HLA_REGION" or fl == 0:
            flank = fl
        out[sym.upper()] = flank
    return out


def read_bed(path: Path):
    rows = []
    for line in path.read_text().splitlines():
        if not line.strip() or line.startswith(("#", "track", "browser")):
            continue
        f = line.split("\t")
        rows.append((f[0], int(f[1]), int(f[2]), f[3] if len(f) > 3 else ""))
    return rows


def load_anchors(path: Path):
    """[(anchor, class)] in file order."""
    out = []
    with open(path) as fh:
        for row in csv.DictReader(
                (l for l in fh if not l.startswith("#")), delimiter="\t"):
            out.append(((row.get("anchor") or "").strip(),
                        (row.get("anchor_class") or "").strip()))
    return out


def derive(bundle: Path, assets: Path, classes, also) -> list:
    manifest = manifest_md5(bundle)
    genes_tsv = check_released(bundle, "scripts/genes_t2t.tsv", manifest)
    defs_py = check_released(bundle, "scripts/panel_definitions.py", manifest)
    build_py = check_released(bundle, "scripts/build_rev52_beds.py", manifest)
    bed_rel = f"bed/{PANEL_BED}"
    check_released(bundle, bed_rel, manifest)
    if md5(assets / PANEL_BED) != manifest[bed_rel]:
        raise DeriveError(f"assets/{PANEL_BED} is not the bundle's {bed_rel}")

    entries = {}
    with open(genes_tsv) as fh:
        for r in csv.DictReader(fh, delimiter="\t"):
            entries[r["Symbol / region"].upper()] = r
    override = {k.upper(): v for k, v in flank_override(build_py).items()}
    by_def = definitions_flank(defs_py)
    merged = read_bed(assets / PANEL_BED)
    features = {name.upper(): (c, s, e)
                for c, s, e, name in read_bed(assets / GENE_BED)}

    anchors = load_anchors(assets / "al_fusion_anchors.tsv")
    wanted = [(a, c) for a, c in anchors if c in classes or a in also]
    missing = [a for a in also if a not in {x for x, _ in anchors}]
    if missing:
        raise DeriveError(f"--also names no anchor: {', '.join(missing)}")
    if len({a for a, _ in wanted}) != len(wanted):
        raise DeriveError("an anchor is listed twice in the anchor table")

    rows = []
    for anchor, klass in wanted:
        key = anchor.upper()
        e = entries.get(key)
        if e is None:
            raise DeriveError(f"{anchor}: no entry in genes_t2t.tsv")
        chrom = e["T2T chrom"]
        start, end = int(e["Gene start (0-based)"]), int(e["Gene end"])
        if features.get(key) != (chrom, start, end):
            raise DeriveError(
                f"{anchor}: genes_t2t.tsv gives {chrom}:{start}-{end}, the "
                f"gene BED gives {features.get(key)}")
        adopted = int(e[ADOPTED])
        if key in override:
            built = int(override[key])
            source = (f"build_rev52_beds.py FLANK_OVERRIDE {built} "
                      f"(adopted column {adopted})")
        else:
            built = adopted
            source = f"genes_t2t.tsv adopted flank {built}"
        holding = [(s, en) for c, s, en, _ in merged
                   if c == chrom and s <= start and en >= end]
        if len(holding) != 1:
            raise DeriveError(
                f"{anchor}: the entry lies in {len(holding)} merged "
                f"intervals of {PANEL_BED}, expected one")
        room_left, room_right = start - holding[0][0], holding[0][1] - end
        left, right = min(built, room_left), min(built, room_right)
        if left <= 0 and right <= 0:
            raise DeriveError(f"{anchor}: no window on either side")
        notes = []
        if room_left < built:
            notes.append(f"left side cut to {room_left} bp by the interval edge")
        if room_right < built:
            notes.append(f"right side cut to {room_right} bp by the interval edge")
        if by_def.get(key) is None:
            notes.append("panel_definitions.py has no such entry")
        elif by_def[key] != built:
            notes.append(f"panel_definitions.py resolves to {by_def[key]} bp; "
                         f"the BED was built with {built} bp")
        rows.append({
            "anchor": anchor, "anchor_class": klass, "chrom": chrom,
            "gene_start": str(start), "gene_end": str(end),
            "window_left_bp": str(left), "window_right_bp": str(right),
            "design_flank_bp": str(built), "source": source,
            "note": "; ".join(notes)})
    if not rows:
        raise DeriveError("no anchor selected")
    return rows, {"scripts/genes_t2t.tsv": manifest["scripts/genes_t2t.tsv"],
                  "scripts/panel_definitions.py": manifest["scripts/panel_definitions.py"],
                  "scripts/build_rev52_beds.py": manifest["scripts/build_rev52_beds.py"],
                  bed_rel: manifest[bed_rel]}


def render(rows, sums, bundle: Path, classes, also) -> str:
    head = [
        f"# {OUT_NAME}",
        "#",
        "# The window around each enhancer-class anchor of aWGS_AL_v2: a",
        "# breakend inside the window fires the anchor, where every other",
        "# anchor needs the breakend inside the gene body. GENERATED, do not",
        "# edit by hand:",
        "#",
        f"#   bin/derive_anchor_windows.py --bundle <{bundle.name}>"
        f" --classes {','.join(classes)} --also {','.join(also)}",
        "#",
        "# Each window is the flank the released BED was built with for that",
        "# entry, cut where the merged interval ends first. Read from:",
    ]
    for rel, digest in sums.items():
        head.append(f"#   {digest}  {rel}")
    head += [
        "#",
        "# gene_start is 0-based, as in the gene BED. The window runs from",
        "# gene_start - window_left_bp to gene_end + window_right_bp.",
    ]
    body = ["\t".join(COLUMNS)]
    body += ["\t".join(r[c] for c in COLUMNS) for r in rows]
    return "\n".join(head + body) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--bundle", required=True, type=Path,
                    help="The panel bundle (AL_aWGS_panel_rev5.3).")
    ap.add_argument("--assets", type=Path, default=REPO / "assets")
    ap.add_argument("--classes", default="enhancer_target,enhancer_hijack",
                    help="Anchor classes that get a window, comma separated.")
    ap.add_argument("--also", default="",
                    help="Anchors of another class that get one, comma separated.")
    ap.add_argument("--check", action="store_true",
                    help="Derive and compare with the file in assets/; write nothing.")
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = ap.parse_args(argv)

    classes = [c for c in args.classes.split(",") if c]
    also = [a for a in args.also.split(",") if a]
    try:
        rows, sums = derive(args.bundle, args.assets, classes, also)
    except DeriveError as exc:
        sys.stderr.write(f"derive_anchor_windows: {exc}\n")
        return 1
    text = render(rows, sums, args.bundle, classes, also)
    out = args.assets / OUT_NAME
    if args.check:
        if not out.is_file() or out.read_text() != text:
            sys.stderr.write(f"derive_anchor_windows: {out} differs from the "
                             f"derivation; run without --check\n")
            return 1
        print(f"{out.name}: {len(rows)} windows, identical to the derivation")
        return 0
    out.write_text(text)
    print(f"wrote {out} ({len(rows)} windows)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
