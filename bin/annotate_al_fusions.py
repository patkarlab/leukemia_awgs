#!/usr/bin/env python3
"""
annotate_al_fusions.py
======================

Annotates a SURVIVOR-merged SV VCF against an acute-leukaemia panel.

Ported from annotate_mm_translocations.py (mm-awgs-nextflow) with three
changes that acute leukaemia requires and myeloma did not:

  1. PROMISCUOUS ANCHORS. KMT2A has >100 described partners, NUP98 >30, and
     any RARA junction is APL until proven otherwise. A dictionary of named
     pairs cannot cover these. Anchors listed in the anchor table are
     reported whenever they appear on either side of a junction, whatever
     the partner is, including when the partner is off-panel.

  2. SINGLE-SIDED DICTIONARY MATCHING. Some defining partners are not on the
     panel by design: PBX1 (TCF3::PBX1) and DUX4 (IGH::DUX4) are the two
     that matter most. When one side is on-panel and the other resolves only
     to a cytoband, a dictionary row carrying a partner_b_band that equals
     that cytoband still names the event, flagged as a partial match: the
     column match_flag, beside the name, then reads "partner matched by
     band, not by gene".

  3. DISEASE SCOPE. The dictionary, anchor and lesion tables are shared
     between diseases; each row is marked AML, ALL or BOTH. Rows are
     filtered to --disease-scope, which the pipeline reads from the panel's
     block in conf/panels.config: a single-disease panel does not report the
     other disease's entities, and a panel serving both (scope ANY) keeps
     every row. Rows marked BOTH always apply.

  4. CALL TYPE AGAINST THE NAME. A dictionary row is matched on its two
     genes. Many names state a type of rearrangement (inv, del, dup, t),
     and a call of another type between the same two genes is not that
     rearrangement. The type of a call is read from the orientation of
     its breakends, not from a caller's label. Such a junction keeps the
     name, takes the tier 'review' and says so (match_quality
     type_mismatch). A name in words, or der(...), states no type; for
     such a row the dictionary can give it in the column
     expected_junction (DEL, DUP, INV or INTER, several joined by a
     comma), which is read only where the name states none.
     (expected_junction_v1, laboratory, 24 Dec 2026.) The column
     expected_junction_panels beside it names the panels on which that
     cell is read, joined by a comma; an empty cell means every panel.
     (expected_junction_panels_v1, laboratory, 24 Dec 2026.)

  5. A NAMED JUNCTION AT ITS GENES (--evidence-rules, named_near_v2). For
     a panel with evidence rules two columns say whether each breakend of
     a junction the dictionary names lies at what the name rests on:
       named_near_gene   yes, no, "not assessed" (a partner matched at the
                         chromosome arm only, or a side that could not be
                         measured) or "not applicable" (no dictionary name)
       named_near_basis  what was measured at each breakend, end A first
     A gene or locus with a row in --anchor-windows is measured with that
     row: the breakend is at the gene inside the window, the gene
     included. Any other gene is measured in the gene model: inside the
     gene or within the rule named_gene_fallback_bp of it. A partner the
     dictionary gives as a band is matched by the band: the gene side is
     measured as above, and the band side is at the name by the band match
     of the lookup (match_quality partial_band). The columns
     describe; JUNCTION_EVIDENCE reads them for the default view, where
     the name waives the caller condition and not the molecule condition.
     Without the option the table has neither column. (Laboratory,
     24 Dec 2026.)

The script holds no biological priors of its own. Everything reportable
comes from --dictionary and --anchors.

Usage:
  annotate_al_fusions.py \
      --vcf merged.vcf.gz \
      --panel-bed AML_panel_t2t_chr.bed \
      --cytoband-bed chm13v2.0_cytobands_allchrs.bed \
      --dictionary al_fusion_dictionary.tsv \
      --anchors al_fusion_anchors.tsv \
      --panel AML \
      --disease-scope AML \
      --sample SAMPLE_ID \
      --output SAMPLE_ID.al_annotated.tsv
"""

from __future__ import annotations

import argparse
import csv
import gzip
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple

# Shared reading of panel labels. Lives beside this script in bin/, which is
# on sys.path whenever the script is run.
import panel_labels
# The panel's evidence rules, read in one place for every script.
import evidence_rules
import known_places

__version__ = "0.19.0"


# -----------------------------------------------------------------------------
# Panel and cytoband tables
# -----------------------------------------------------------------------------
@dataclass
class PanelRegion:
    chrom: str
    start: int
    end: int
    name: str

    def contains(self, chrom: str, pos: int) -> bool:
        return chrom == self.chrom and self.start <= pos < self.end


def load_panel(bed_path: Path) -> List[PanelRegion]:
    out: List[PanelRegion] = []
    with open(bed_path) as fh:
        for line in fh:
            line = line.rstrip("\n")
            if not line or line.startswith(("#", "track")):
                continue
            parts = line.split("\t")
            if len(parts) < 3:
                continue
            chrom, start, end = parts[0], int(parts[1]), int(parts[2])
            name = parts[3] if len(parts) >= 4 else f"{chrom}:{start}-{end}"
            out.append(PanelRegion(chrom, start, end, name))
    if not out:
        sys.stderr.write(f"ERROR: no panel regions parsed from {bed_path}\n")
        sys.exit(1)
    return out


@dataclass
class CytobandTable:
    bands: Dict[str, List[Tuple[int, int, str]]]

    def band_for(self, chrom: Optional[str], pos: Optional[int]) -> Optional[str]:
        if chrom is None or pos is None:
            return None
        for start, end, name in self.bands.get(chrom, []):
            if start <= pos < end:
                return name
        return None


def load_cytobands(bed_path: Path) -> CytobandTable:
    bands: Dict[str, List[Tuple[int, int, str]]] = {}
    with open(bed_path) as fh:
        for line in fh:
            line = line.rstrip("\n")
            if not line or line.startswith(("#", "track")):
                continue
            parts = line.split("\t")
            if len(parts) < 4:
                continue
            bands.setdefault(parts[0], []).append(
                (int(parts[1]), int(parts[2]), parts[3]))
    for chrom in bands:
        bands[chrom].sort(key=lambda t: t[0])
    if not bands:
        sys.stderr.write(f"ERROR: no cytobands parsed from {bed_path}\n")
        sys.exit(1)
    return CytobandTable(bands)


# -----------------------------------------------------------------------------
# Token normalisation
# -----------------------------------------------------------------------------
# Words that appear in region or partner labels but are not gene symbols.
# Dropped so that IGH_locus matches IGH, and HOXA_cluster matches HOXA.
_SUFFIX_TOKENS = panel_labels.SUFFIX_TOKENS


def norm_tokens(name: str) -> frozenset:
    """Reduce a partner or region label to a set of gene tokens.

    Splits on '/', '_', '+' and ',', uppercases, and drops region-suffix
    words.
    'IGH_locus'      -> {IGH}
    'TAL1/STIL'      -> {TAL1, STIL}
    'PAR1_CRLF2_P2RY8' -> {PAR1, CRLF2, P2RY8}
    'CRLF2,P2RY8,CSF2RA' -> {CRLF2, P2RY8, CSF2RA}
    Two labels refer to the same locus when their token sets intersect.

    The implementation is bin/panel_labels.py, shared with every other
    script that reads a panel label, so that the comma the aWGS_AL_v2 build
    writes between merged entries is read the same way everywhere.
    """
    return panel_labels.norm_tokens(name)


def strip_chr(chrom: str) -> str:
    return chrom[3:] if chrom.startswith("chr") else chrom


# -----------------------------------------------------------------------------
# Dictionary and anchors
# -----------------------------------------------------------------------------
@dataclass
class DictEntry:
    tok_a: frozenset
    tok_b: frozenset
    band_b: str
    row: dict


DISEASE_SCOPES = ("AML", "ALL", "ANY")


def in_scope(disease: str, scope: str) -> bool:
    """Whether a table row marked `disease` applies under `scope`.

    The scope is a property of the panel, declared in conf/panels.config,
    not of its name. A panel built for one disease has scope AML or ALL and
    keeps that disease's rows plus the BOTH rows. A panel that serves both
    has scope ANY and keeps every row.

    A row marked ANY applies only under scope ANY: it is how a row is kept
    off the single-disease panels, whose output is not to change.
    """
    scope = scope.upper()
    return scope == "ANY" or disease in ("BOTH", scope)


def load_dictionary(path: Path, scope: str) -> List[DictEntry]:
    """Load named fusion pairs, keeping rows in the panel's disease scope.

    A missing dictionary is fatal here (unlike the MM version): running an
    acute-leukaemia panel with no priors would silently report every junction
    as unnamed, which is worse than failing at launch.
    """
    if not path.exists():
        sys.stderr.write(f"ERROR: dictionary not found: {path}\n")
        sys.exit(1)
    out: List[DictEntry] = []
    with open(path) as fh:
        for row in csv.DictReader(fh, delimiter="\t"):
            disease = (row.get("disease") or "BOTH").strip().upper()
            if not in_scope(disease, scope):
                continue
            a = (row.get("partner_a") or "").strip()
            b = (row.get("partner_b") or "").strip()
            if not a or not b:
                continue
            out.append(DictEntry(norm_tokens(a), norm_tokens(b),
                                 (row.get("partner_b_band") or "").strip(), row))
    check_with_rows(path)
    check_expected_junction(path)
    return out


WITH_COLUMNS = ("with_row", "tier_with", "entity_with")
# expected_junction_v1: the type of junction a row expects, for a name
# that states none. The kinds are those of name_call_kinds.
EXPECTED_COLUMN = "expected_junction"
# expected_junction_panels_v1: the panels on which a row's
# expected_junction is read, joined by a comma. An empty cell means every
# panel. A panel is named as --panel names it; case is not read.
EXPECTED_PANELS_COLUMN = "expected_junction_panels"
CALL_KINDS = ("DEL", "DUP", "INV", "INTER")


def expected_panels(text) -> Optional[frozenset]:
    """The panels a cell of expected_junction_panels names, in upper case,
    or None for an empty cell: every panel."""
    parts = [p.strip().upper() for p in (text or "").split(",") if p.strip()]
    return frozenset(parts) if parts else None


def expected_for(row, panel_name) -> str:
    """The expected_junction of a dictionary row as this panel reads it:
    the row's cell, or nothing where the row names the panels that read
    the cell and this panel is not one of them."""
    panels = expected_panels(row.get(EXPECTED_PANELS_COLUMN))
    if panels is not None and (panel_name or "").strip().upper() not in panels:
        return ""
    return row.get(EXPECTED_COLUMN) or ""


def expected_kinds(text) -> Optional[frozenset]:
    """The kinds a cell of expected_junction gives, or None for an empty
    cell. ValueError for a value that is not a kind."""
    parts = [p.strip().upper() for p in (text or "").split(",") if p.strip()]
    unknown = [p for p in parts if p not in CALL_KINDS]
    if unknown:
        raise ValueError(f"{', '.join(unknown)} (known: "
                         f"{', '.join(CALL_KINDS)})")
    return frozenset(parts) if parts else None


def check_expected_junction(path: Path) -> None:
    """Stop when a cell of expected_junction holds something that is not
    a kind of junction, or when it is filled on a row whose name states
    its type: the type is said in one place. Stop also when a row names
    the panels that read the cell and the cell is empty. Read without the
    disease scope: the rule is a property of the file. A dictionary
    without the columns passes."""
    with open(path) as fh:
        rows = list(csv.DictReader(fh, delimiter="\t"))
    for r in rows:
        cell = (r.get(EXPECTED_COLUMN) or "").strip()
        label = f"{r.get('partner_a')}, {r.get('partner_b')}"
        if not cell:
            if (r.get(EXPECTED_PANELS_COLUMN) or "").strip():
                sys.stderr.write(f"ERROR: dictionary row {label}: "
                                 f"{EXPECTED_PANELS_COLUMN} names the panels "
                                 f"that read {EXPECTED_COLUMN}, and that "
                                 f"cell is empty\n")
                sys.exit(1)
            continue
        try:
            expected_kinds(cell)
        except ValueError as exc:
            sys.stderr.write(f"ERROR: dictionary row {label}: "
                             f"{EXPECTED_COLUMN} holds {exc}\n")
            sys.exit(1)
        if name_call_kinds(r.get("name") or "") is not None:
            sys.stderr.write(f"ERROR: dictionary row {label}: the name "
                             f"{r.get('name')!r} states its type; "
                             f"{EXPECTED_COLUMN} is for a name that states "
                             f"none\n")
            sys.exit(1)


def check_with_rows(path: Path) -> None:
    """Stop when a row's with_row names no row of the dictionary, or when
    the three columns are not filled together. Read without the disease
    scope: the rule is a property of the file."""
    with open(path) as fh:
        rows = list(csv.DictReader(fh, delimiter="\t"))
    names = {(r.get("name") or "").strip() for r in rows}
    for r in rows:
        vals = [(r.get(c) or "").strip() for c in WITH_COLUMNS]
        if not any(vals):
            continue
        label = f"{r.get('partner_a')}, {r.get('partner_b')}"
        if not all(vals):
            sys.stderr.write(f"ERROR: dictionary row {label}: with_row, "
                             "tier_with and entity_with go together\n")
            sys.exit(1)
        if vals[0] not in names or vals[0] == (r.get("name") or "").strip():
            sys.stderr.write(f"ERROR: dictionary row {label}: with_row "
                             f"{vals[0]!r} names no other row\n")
            sys.exit(1)


def apply_with_rows(rows, dictionary):
    """A row whose meaning depends on another call in the same sample.

    The 13q12.2 deletion between FLT3 and PAN3 defines B-ALL, CDX2/UBTF
    only together with the UBTF deletion; alone it is a cooperating lesion
    of other subtypes. Such a row carries with_row, tier_with and
    entity_with: when the row named by with_row is called in this sample,
    named in full and reportable, the junction prints tier_with and
    entity_with; otherwise it keeps its own. The notes say which applied.
    (Laboratory, 21 Dec 2026.)"""
    cond = {}
    for e in dictionary:
        if (e.row.get("with_row") or "").strip():
            cond[(e.row.get("name") or "").strip()] = e.row
    if not cond:
        return rows
    called = {r["known_pair"] for r in rows
              if r["known_pair"] and r["reportable"] == "yes"
              and r["match_quality"] == "full"}
    for r in rows:
        d = cond.get(r["known_pair"])
        if d is None or r["match_quality"] != "full":
            continue
        other = d["with_row"].strip()
        if other in called:
            r["tier"] = d["tier_with"].strip()
            r["entity"] = d["entity_with"].strip()
            said = (f"{other} is called in this sample: tier {r['tier']}, "
                    f"{r['entity']}.")
        else:
            said = (f"{other} is not called in this sample: tier stays "
                    f"{r['tier']}.")
        r["dict_notes"] = f"{said} {r['dict_notes']}".strip()
    return rows


def load_anchors(path: Path, scope: str) -> Dict[str, dict]:
    """Map gene token -> anchor row, for anchors in the disease scope."""
    out: Dict[str, dict] = {}
    if not path.exists():
        sys.stderr.write(f"WARNING: anchor table not found: {path}\n")
        return out
    with open(path) as fh:
        for row in csv.DictReader(fh, delimiter="\t"):
            disease = (row.get("disease") or "BOTH").strip().upper()
            if not in_scope(disease, scope):
                continue
            for tok in norm_tokens(row.get("anchor") or ""):
                out[tok] = row
    return out


def _band_levels(band: Optional[str]) -> List[str]:
    """Progressively coarser forms of a cytoband label, most precise first.

    '1q23.3' -> ['1q23.3', '1q23', '1q']

    Exact sub-band equality is too brittle to rely on: T2T-CHM13 band
    boundaries differ from GRCh38's, and a breakpoint in an adjacent sub-band
    would otherwise silently lose a defining entity such as TCF3::PBX1. The
    levels are compared in order so the match records how precise it was.
    """
    if not band:
        return []
    out = [band]
    if "." in band:
        out.append(band.split(".", 1)[0])
    for i, ch in enumerate(out[-1]):
        if ch in "pq":
            arm = out[-1][:i + 1]
            if arm != out[-1]:
                out.append(arm)
            break
    return out


def _band_match(observed: Optional[str], expected: str) -> Optional[str]:
    """Return the match quality if observed and expected agree at any level."""
    if not observed or not expected:
        return None
    obs_levels = _band_levels(observed)
    exp_levels = _band_levels(expected)
    if not obs_levels or not exp_levels:
        return None
    # Walk coarse -> fine; remember the finest level that agrees and stop
    # at the first shared level that disagrees. 4q25 vs 4q35 agree on the
    # arm (level 0) but differ at the major band (level 1): that is a
    # contradiction, not a partial match.
    depth = -1
    for i in range(min(len(obs_levels), len(exp_levels))):
        if obs_levels[i] == exp_levels[i]:
            depth = i
        else:
            if depth < 0:
                return None
            break
    if depth >= 1:
        return "partial_band"   # major band (or finer) agrees
    if depth == 0:
        return "partial_arm"    # arm only: a lead, not a call
    return None


def dictionary_lookup(dictionary: List[DictEntry], label_a: str, label_b: str,
                      band_a: Optional[str], band_b: Optional[str]
                      ) -> Tuple[Optional[dict], str]:
    """Return (row, match_quality) for an unordered pair.

    'full'          both sides matched on gene identity
    'partial_band'  one side matched a gene, the other matched the
                    dictionary's expected cytoband for its off-panel partner
    'partial_arm'   as above but agreeing only at chromosome-arm level;
                    treat as a lead, not a call
    Returns (None, '') when nothing matches.
    """
    ta, tb = norm_tokens(label_a), norm_tokens(label_b)

    for e in dictionary:
        if (ta & e.tok_a and tb & e.tok_b) or (ta & e.tok_b and tb & e.tok_a):
            return e.row, "full"

    # One side on-panel, other side resolvable only to a band. The
    # dictionary's partner_b_band is what makes these nameable at all.
    best = None
    for e in dictionary:
        if not e.band_b:
            continue
        for gene_tok, other_band in ((ta, band_b), (tb, band_a)):
            if not (gene_tok & e.tok_a):
                continue
            q = _band_match(other_band, e.band_b)
            if q == "partial_band":
                return e.row, q
            if q and best is None:
                best = (e.row, q)
    return best if best else (None, "")


def anchor_hits(anchors: Dict[str, dict], label_a: str, label_b: str,
                sides: Optional[list] = None) -> List[dict]:
    """Anchor rows triggered by either side of a junction.

    With `sides` (a list), the end whose label fired each row is appended to
    it, "a" or "b", in the order of the rows returned: an anchor that both
    labels carry is fired by end a, the first one read.

    A self-pair returns nothing. An anchor is a claim about partners: the
    gene rearranges with many of them, so any partner is worth surfacing.
    A gene joined to itself has no partner, and the premise does not apply.
    Without this guard, every intragenic indel at an anchor inherits
    reportability from a rule that was never about it: on one validation
    sample 513 of 589 reportable rows were self-pairs, 335 of them V(D)J
    and somatic hypermutation products inside IGH, IGK, IGL and the TCR
    loci, which recombine physiologically and are not lesions.

    Dictionary matching is untouched. No row in the dictionary pairs a gene
    with itself or one locus with another, so no self-pair can carry a tier;
    if one ever could, the caller's `hit or hits` keeps that path open.

    Ordinary-gene self-pairs are real intragenic events and stay in the
    table as reportable=no. They are not fusions and should not be graded
    by a partner-pair dictionary; representing them properly is a separate
    change.
    """
    if label_a and label_b and label_a == label_b:
        return []
    hits, seen = [], set()
    for end, label in zip("ab", (label_a, label_b)):
        # Sorted, because the tokens are a set of strings and Python salts
        # string hashing per process: unsorted, two anchors on one row came
        # out in a different order from one run to the next.
        for tok in sorted(norm_tokens(label)):
            row = anchors.get(tok)
            if row and row["anchor"] not in seen:
                seen.add(row["anchor"])
                hits.append(row)
                if sides is not None:
                    sides.append(end)
    return hits


# -----------------------------------------------------------------------------
# VCF parsing (unchanged from the MM pipeline)
# -----------------------------------------------------------------------------
@dataclass
class SvRecord:
    chrom: str
    pos: int
    sv_id: str
    sv_type: str
    mate_chrom: Optional[str]
    mate_pos: Optional[int]
    filt: str
    info: Dict[str, str]
    callers: List[str] = field(default_factory=list)
    support: str = ""


def parse_info(info_field: str) -> Dict[str, str]:
    out: Dict[str, str] = {}
    for part in info_field.split(";"):
        if "=" in part:
            k, v = part.split("=", 1)
            out[k] = v
        else:
            out[part] = "True"
    return out


def parse_bnd_alt(alt: str) -> Tuple[Optional[str], Optional[int]]:
    """Parse a BND ALT such as N]chr11:69500000] or [chr9:133600000[N."""
    for bracket in ("]", "["):
        if bracket in alt:
            try:
                inner = alt.split(bracket)[1].split(bracket)[0]
                chrom, pos = inner.rsplit(":", 1)
                return chrom, int(pos)
            except (IndexError, ValueError):
                continue
    return None, None


def infer_callers(info: Dict[str, str]) -> List[str]:
    """Decode SURVIVOR's SUPP_VEC. Bit order is the order of input VCFs,
    which in this pipeline is [Sniffles, CuteSV, Severus] and, on a panel
    that runs it, SAVANA as the fourth and last. A three-bit vector decodes
    as before."""
    order = ["Sniffles", "CuteSV", "Severus", "SAVANA"]
    return [n for bit, n in zip(info.get("SUPP_VEC", ""), order) if bit == "1"]


def support_reads_from(info: Dict[str, str], fmt: str,
                       sample_cols: List[str]) -> str:
    """Variant-supporting read count. The merged VCF carries one sample column
    per input caller; only the caller that found the junction holds a real
    FORMAT/DV, so take the maximum across columns, then fall back to
    caller-specific INFO tags."""
    if fmt:
        keys = fmt.split(":")
        best = None
        for col in sample_cols:
            if not col or col in (".", "./."):
                continue
            f = dict(zip(keys, col.split(":")))
            dv = f.get("DV", "")
            if dv.isdigit():
                best = int(dv) if best is None else max(best, int(dv))
        if best is not None:
            return str(best)
    for tag in ("RE", "SUPPORT", "SR"):
        v = str(info.get(tag, ""))
        if v.isdigit():
            return v
    first = str(info.get("SUPP_READS", "")).split(":")[0]
    return first if first.isdigit() else ""


def open_vcf(path: Path):
    return gzip.open(path, "rt") if str(path).endswith(".gz") else open(path, "rt")


def parse_vcf(vcf_path: Path) -> List[SvRecord]:
    out: List[SvRecord] = []
    with open_vcf(vcf_path) as fh:
        for line in fh:
            if not line or line.startswith("#"):
                continue
            cols = line.rstrip("\n").split("\t")
            if len(cols) < 8:
                continue
            chrom, pos, sv_id, _ref, alt, _qual, filt, info_field = cols[:8]
            info = parse_info(info_field)
            sv_type = info.get("SVTYPE", "")
            mate_chrom, mate_pos = None, None

            if sv_type in ("BND", "TRA"):
                mate_chrom, mate_pos = parse_bnd_alt(alt)
                if mate_chrom is None:
                    chr2, end = info.get("CHR2"), info.get("END")
                    if chr2 and end:
                        try:
                            mate_chrom, mate_pos = chr2, int(end)
                        except ValueError:
                            pass
            elif sv_type in ("DEL", "DUP", "INV", "INS"):
                end = info.get("END")
                if end:
                    try:
                        mate_chrom, mate_pos = chrom, int(end)
                    except ValueError:
                        pass

            fmt = cols[8] if len(cols) > 8 else ""
            sample_cols = cols[9:] if len(cols) > 9 else []
            out.append(SvRecord(
                chrom=chrom, pos=int(pos), sv_id=sv_id, sv_type=sv_type,
                mate_chrom=mate_chrom, mate_pos=mate_pos, filt=filt, info=info,
                callers=infer_callers(info),
                support=support_reads_from(info, fmt, sample_cols)))
    return out


# -----------------------------------------------------------------------------
# Annotation
# -----------------------------------------------------------------------------
def region_for(chrom, pos, panel) -> Optional[PanelRegion]:
    if chrom is None or pos is None:
        return None
    for r in panel:
        if r.contains(chrom, pos):
            return r
    return None


def gene_for(chrom, pos, model):
    """Tightest gene-model feature containing this coordinate, or None.

    Tightest wins because gene models legitimately overlap (a gene inside
    another's intron); the smaller feature is the more specific answer."""
    if not model or chrom is None or pos is None:
        return None
    best = None
    for reg in model:
        if reg.chrom == chrom and reg.start <= pos < reg.end:
            if best is None or (reg.end - reg.start) < (best.end - best.start):
                best = reg
    return best.name if best else None


def dist_to_gene(chrom, pos, name, model):
    """Bases from this coordinate to the named gene's body; 0 if inside.

    None when the label is not a gene in the model - a named interval such as
    IGH_locus, or a cytoband - because there is no body to measure from.
    """
    if not model or chrom is None or pos is None or not name:
        return None
    best = None
    for reg in model:
        if reg.chrom == chrom and reg.name == name:
            d = max(reg.start - pos, pos - reg.end, 0)
            if best is None or d < best:
                best = d
    return best


def anchor_side(chrom, pos, label, model):
    """Return (dist, anchor_label) for one breakpoint side.

    dist is what goes in the gene_*_dist column; anchor_label is what the
    anchor table is allowed to see for this side, or None.

    A plain label follows the gene-body rule as it stood: the anchor may
    fire when the breakend is inside the gene (dist 0) or when the label is
    not a gene in the model (dist None: a named locus, or no model at all).

    A comma-joined label is a merged aWGS_AL_v2 interval, and each of its
    constituents is the name of one gene-model feature. The rule is applied
    to each constituent on its own, and only those that pass are handed to
    the anchor table. Without this, a compound label is "not a gene in the
    model", the whole label is exempt, and every anchor gene inside a
    merged interval fires anywhere in that interval - flank included.

    The reported distance for a compound label is to its nearest
    constituent."""
    parts = panel_labels.split_compound(label)
    if len(parts) <= 1:
        dist = dist_to_gene(chrom, pos, label, model)
        return dist, (label if dist in (0, None) else None)
    dists = [(dist_to_gene(chrom, pos, p, model), p) for p in parts]
    keep = [p for d, p in dists if d in (0, None)]
    known = [d for d, _ in dists if d is not None]
    return ((min(known) if known else None),
            (panel_labels.COMPOUND_SEPARATOR.join(keep) if keep else None))


def load_lesion_targets(path, scope):
    """Single-gene deletion targets in the disease scope, or [] when not
    supplied.

    Rows scoped to another disease are dropped here rather than at match
    time, so a mixed batch never tests an ALL lesion against a sample run on
    an AML-only panel.
    """
    if path is None:
        return []
    out = []
    with open(path) as fh:
        for line in fh:
            line = line.rstrip("\n")
            if not line or line.startswith("#"):
                continue
            f = line.split("\t")
            if len(f) < 10 or f[0] == "gene":
                continue
            if not in_scope(f[1], scope):
                continue
            try:
                out.append({
                    "gene": f[0], "mode": f[3],
                    "min_frac": float(f[4]), "min_len": int(f[5]),
                    "min_support": int(f[6]), "tier": f[7],
                    "label": f[8], "notes": f[9],
                })
            except ValueError:
                sys.stderr.write(f"lesion targets: unparsable row for {f[0]}\n")
    return out


def lesion_hit(record, targets, gene_model):
    """Return (target, covered_fraction) for a deletion covering a target gene.

    Matched by interval overlap with the gene body, not by what the breakends
    were named. That distinction is the point: a deletion of a small
    gene can have both breakends outside the gene body, so a
    label-based rule misses it entirely while an overlap rule does not.

    A deletion covering two targets (CDKN2A and CDKN2B lie 7.6 kb apart and
    are usually lost together) returns the one it covers most completely; the
    other is reported on its own row from its own record if it qualifies.
    """
    if not targets or not gene_model:
        return None, None
    if record.sv_type not in ("DEL",):
        return None, None
    if record.mate_chrom != record.chrom or record.mate_pos is None:
        return None, None
    lo, hi = sorted((record.pos, record.mate_pos))
    if (hi - lo) < min(t["min_len"] for t in targets):
        return None, None

    # Support is not tested here. The merged VCF carries SUPP and SUPP_VEC,
    # which count callers, and a FORMAT of GT:PSV:LN:DR:ST:QV:TY:ID:RAL:AAL:CO
    # with no DV, so support_reads_from returns nothing for every record at
    # this stage: AUGMENT_SV_SUPPORT exists because per-caller read support
    # cannot be recovered from the merge. Recovering a partial value here
    # would put a second, worse source of the same number into the pipeline.
    # The match is geometric; min_support in the targets file is enforced
    # downstream, where the real counts live.
    best, best_frac = None, 0.0
    for tgt in targets:
        for reg in gene_model:
            if reg.chrom != record.chrom or reg.name != tgt["gene"]:
                continue
            body = reg.end - reg.start
            if body <= 0:
                continue
            covered = max(0, min(hi, reg.end) - max(lo, reg.start))
            frac = covered / body
            if (frac >= tgt["min_frac"] and (hi - lo) >= tgt["min_len"]
                    and frac > best_frac):
                best, best_frac = tgt, frac
    return best, (best_frac if best else None)


def characterize_side(chrom, pos, region, cytobands, gene_model=None):
    """Return (label, source, band) for one breakpoint side.

    Resolution order: gene model, panel interval label, cytoband, coordinate.
    The gene model comes first because a panel interval may be a merged
    compound ("PAX5/ZCCHC7") or a named locus, neither of which names the gene
    a breakpoint actually fell in. Panel membership is decided separately, by
    region_for against the panel BED; this only supplies the label."""
    band = cytobands.band_for(chrom, pos)
    band_label = f"{strip_chr(chrom)}{band}" if band and chrom else None
    gene = gene_for(chrom, pos, gene_model)
    if gene:
        return gene, "gene_model", band_label
    if region is not None:
        return region.name, "panel", band_label
    if band_label:
        return band_label, "cytoband", band_label
    if chrom is not None and pos is not None:
        return f"{chrom}:{pos / 1e6:.1f}Mb", "coordinate", None
    return "OFF_PANEL", "coordinate", None


# -----------------------------------------------------------------------------
# Call type against the type a name states
# -----------------------------------------------------------------------------
# One alternative of a cytogenetic name: kind(chromosomes), bands optional.
_NAME_KIND = re.compile(r"^\s*([a-z]+)\(([0-9XY;]+)\)")
TYPE_NOTE = "call type differs from the named rearrangement"
# What match_flag says of a name given through partner_b_band.
BAND_FLAG = "partner matched by band, not by gene"
ARM_FLAG = BAND_FLAG + " (chromosome arm only)"
_KIND_WORDS = {"INTER": "a junction between two chromosomes",
               "INS": "an insertion", "DEL": "a deletion",
               "DUP": "a duplication", "INV": "an inversion"}


def name_call_kinds(name: str) -> Optional[frozenset]:
    """The kinds of call a name is compatible with; None when it states none.

    Kinds: DEL, DUP, INV (calls within one chromosome) and INTER (a junction
    between two chromosomes).

      't(9;22)(q34.1;q11.2)'        {INTER}
      'dic(9;12)(p13;p13)'          {INTER}
      'inv(9)(p13.2p13.2)'          {INV}
      'del(1)(p33p33)'              {DEL}
      'dup(22)(q12.3q12.3)'         {DUP}
      'inv(16)(p13.1q22)/t(16;16)'  {INV, DEL, DUP}
      'der(17)'                     None
      'PAR1 deletion'               None
      'episomal amplification'      None

    A translocation between the two homologues, t(N;N), is seen on one
    reference chromosome as a junction that keeps the orientation of both
    sides, which a caller writes as a deletion or a duplication and never
    as an inversion. Every alternative of a name written with '/' counts.
    A name with an alternative that states no type states none: 'der(17)'
    does not say what the junction looks like.

    A name in words states no type, whatever its words. By the laboratory's
    naming rule 5 such a name was chosen instead of a cytogenetic one and
    the expected junction type is in the row's notes, not in the name. That
    keeps 'PAR1 deletion' out of the comparison, deliberately: see the
    dictionary README.
    """
    kinds = set()
    for part in (name or "").split("/"):
        part = part.strip()
        if not part:
            continue
        m = _NAME_KIND.match(part)
        if not m:
            return None
        kind, chroms = m.group(1), m.group(2).split(";")
        if kind in ("t", "dic") and len(chroms) == 2:
            if chroms[0] != chroms[1]:
                kinds.add("INTER")
            elif kind == "t":
                kinds.update(("DEL", "DUP"))
            else:
                return None
        elif kind in ("inv", "del", "dup") and len(chroms) == 1:
            kinds.add(kind.upper())
        else:
            return None
    return frozenset(kinds) if kinds else None


# Breakend orientation of a junction within one chromosome, as the merged
# call file writes it in STRANDS, lower coordinate first.
_STRAND_KIND = {"+-": "DEL", "-+": "DUP", "++": "INV", "--": "INV"}
# Tier of a named junction whose call type contradicts the name.
REVIEW_TIER = "review"


# Orientation of a junction in words, beside the two-character code the call
# file gives. A convention of the call format, not biology.
ORIENTATION_WORDS = {
    "+-": "tail-to-head (deletion-like)",
    "-+": "head-to-tail (duplication-like)",
    "++": "tail-to-tail (inversion-like)",
    "--": "head-to-head (inversion-like)",
}


def breakend_interval(pos, ci) -> Tuple[str, str]:
    """(start, end) of one breakend: the position widened by the interval
    the call file gives for it ("lo,hi", offsets from the position), or the
    position twice when it gives none. '' twice when there is no position."""
    if pos is None:
        return "", ""
    lo = hi = 0
    parts = str(ci or "").split(",")
    if len(parts) == 2:
        try:
            lo, hi = sorted((int(float(parts[0])), int(float(parts[1]))))
        except ValueError:
            lo = hi = 0
    return str(max(1, pos + min(lo, 0))), str(max(1, pos + max(hi, 0)))


def record_length(record) -> str:
    """Size of the event in bp, or '' when it has none (a junction between
    two chromosomes). An insertion has no span on the reference, so its
    size is the inserted length the call file gives; otherwise the distance
    between the two breakends."""
    info = record.info or {}
    if record.sv_type == "INS":
        try:
            n = abs(int(float(info.get("SVLEN", ""))))
        except ValueError:
            return ""
        return str(n) if n else ""
    if record.mate_pos is None or record.mate_chrom != record.chrom:
        return ""
    return str(abs(record.mate_pos - record.pos))


def record_strands(record) -> str:
    """Breakend orientation from the call file, or '' when it gives none."""
    s = str((record.info or {}).get("STRANDS") or "").strip()
    return s if s in _STRAND_KIND else ""


def call_kind(record) -> Tuple[Optional[str], str]:
    """(kind, basis): the kind of a call, in the vocabulary of
    name_call_kinds, and what it was read from.

    Within one chromosome the kind is read from the orientation of the two
    breakends, not from the type a caller wrote: +- is a deletion-type
    junction, -+ a duplication-type junction, ++ and -- an inversion. A
    caller's label can disagree with its own breakends: one caller writes
    INV on junctions whose orientation is +- or -+. (Laboratory,
    21 Dec 2026.)

    basis is 'orientation' then. It is 'label' where the input carries no
    orientation (a table rebuilt from an older run), and the caller's DEL,
    DUP or INV is all there is; a breakend pair without orientation states
    nothing. An insertion has one position and no orientation of its own,
    so it is always read from its label; no name states it. A junction
    between two chromosomes is 'chromosomes'. A record without a mate
    cannot be compared.
    """
    if record.mate_chrom is None:
        return None, ""
    if record.mate_chrom != record.chrom:
        return "INTER", "chromosomes"
    t = (record.sv_type or "").upper()
    if t == "INS":
        return "INS", "label"
    strands = record_strands(record)
    if strands:
        return _STRAND_KIND[strands], "orientation"
    return (t, "label") if t in ("DEL", "DUP", "INV") else (None, "")


def type_contradiction(record, name, expected="") -> Optional[str]:
    """Why the call cannot be the rearrangement the row states, or None.

    The type is that of the name. Where the name states none (a name in
    words, der(...)), it is the row's expected_junction, if the dictionary
    gives one (expected_junction_v1); otherwise no call contradicts the
    row."""
    stated = name_call_kinds(name)
    given = None
    if stated is None:
        given = stated = expected_kinds(expected)
    kind, basis = call_kind(record)
    if stated is None or kind is None or kind in stated:
        return None
    how = ""
    if basis == "orientation":
        how = f" by breakend orientation ({record_strands(record)})"
    elif basis == "label" and kind != "INS":
        how = " by the caller's label (the input holds no breakend orientation)"
    if given is None:
        return (f"{TYPE_NOTE}: the call is {_KIND_WORDS[kind]}{how}, "
                f"the row is named {name}")
    words = " or ".join(_KIND_WORDS[k] for k in CALL_KINDS if k in given)
    return (f"{TYPE_NOTE}: the call is {_KIND_WORDS[kind]}{how}, "
            f"the row is named {name} and expects {words} "
            f"({EXPECTED_COLUMN})")


# -----------------------------------------------------------------------------
# Anchor windows
# -----------------------------------------------------------------------------
def load_anchor_windows(path):
    """[(tokens, anchor, chrom, window_start, window_end, gene_start,
    gene_end)] from the panel's anchor windows file
    (bin/derive_anchor_windows.py)."""
    out = []
    if path is None:
        return out
    with open(path) as fh:
        for row in csv.DictReader((l for l in fh if not l.startswith("#")),
                                  delimiter="\t"):
            start, end = int(row["gene_start"]), int(row["gene_end"])
            out.append((norm_tokens(row["anchor"]), row["anchor"],
                        row["chrom"], start - int(row["window_left_bp"]),
                        end + int(row["window_right_bp"]), start, end))
    return out


def windows_at(windows, chrom, pos):
    """The window rows whose window, gene body included, holds this
    breakend."""
    if chrom is None or pos is None:
        return []
    return [w for w in windows or () if w[2] == chrom and w[3] <= pos <= w[4]]


def window_anchor_hits(anchors, windows, hits, ends, sides=None):
    """Apply the per-anchor window to the gene-body hits of one junction.

    Returns (hits, rules, dists), aligned. A window anchor with both
    breakends in its window is dropped, however it fired. A breakend in a
    window and outside the gene body adds the anchor.

    `sides`, where given, is the list anchor_hits() filled for `hits`; it
    is changed in place to stay aligned with the hits returned: the end of
    a dropped anchor leaves it, and the end whose breakend lies in the
    window is added for an anchor the window adds."""
    at = [windows_at(windows, chrom, pos) for chrom, pos in ends]
    both = {w[1] for w in at[0]} & {w[1] for w in at[1]}
    both_tok = set()
    for w in at[0]:
        if w[1] in both:
            both_tok |= w[0]
    stays = [not (norm_tokens(h["anchor"]) & both_tok) for h in hits]
    kept = [h for h, stay in zip(hits, stays) if stay]
    if sides is not None:
        sides[:] = [s for s, stay in zip(sides, stays) if stay]
    rules = ["gene body"] * len(kept)
    dists = ["0"] * len(kept)
    seen = {h["anchor"] for h in kept}
    for end, ((chrom, pos), side) in zip("ab", zip(ends, at)):
        for tok, name, _c, _ws, _we, g_start, g_end in side:
            if name in both:
                continue
            dist = max(g_start - pos, pos - g_end, 0)
            if dist == 0:
                continue
            row = next((anchors[t] for t in sorted(tok) if t in anchors), None)
            if row is None or row["anchor"] in seen:
                continue
            seen.add(row["anchor"])
            kept.append(row)
            rules.append("window")
            dists.append(str(dist))
            if sides is not None:
                sides.append(end)
    return kept, rules, dists


# -----------------------------------------------------------------------------
# A named junction at the genes its name rests on (named_near_v2)
# -----------------------------------------------------------------------------
NEAR_COLUMNS = ["named_near_gene", "named_near_basis"]
# anchor_side_v1. Which end of the row fired each of its anchors: a or b,
# one per anchor, in the order of the column anchor and joined the same
# way; "not applicable" on a row without an anchor. End a is the end of
# chrom_a and pos_a. Written for a panel with evidence rules only, after
# the two columns above. A table that shows a junction with its anchor
# first reads the end here: it is the end the anchor table and the anchor
# windows fired on, and no reader has to work it out again from labels.
ANCHOR_SIDE_COLUMN = "anchor_side"
NOT_APPLICABLE = "not applicable"
NOT_ASSESSED = "not assessed"


def _near_side(chrom, pos, label, partner_tok, model, windows, fallback):
    """(near, distance, text) for one breakend of a named junction;
    (None, None, why) where nothing could be measured.

    The breakend is measured against what the name rests on: whatever
    carries a token shared by this side's label and the dictionary partner.
    A gene or locus with a row in the anchor windows table is measured
    with that row, and is near inside the window, the gene included; the
    fallback is not read for it. Any other gene is measured in the gene
    model, and is near inside the gene or within `fallback` of it.
    (Laboratory, 24 Dec 2026: the distance for a named junction comes
    from its own window where it has one. A window does not exempt a
    junction from the molecule condition of the default view: the ruling
    of 21 Dec 2026 stands, and bin/describe_junction_evidence.py waives
    the caller condition only.)"""
    matched = norm_tokens(label) & partner_tok
    found, windowed = [], set()
    for tok, name, w_chrom, w_start, w_end, g_start, g_end in windows or ():
        if not tok & matched:
            continue
        windowed |= tok
        if w_chrom != chrom:
            continue
        dist = max(g_start - pos, pos - g_end, 0)
        if dist == 0:
            found.append((False, 0, f"in {name}"))
            continue
        reach = g_start - w_start if pos < g_start else w_end - g_end
        found.append((not w_start <= pos <= w_end, dist,
                      f"{dist} bp from {name} (its window: {reach} bp)"))
    for g in model or ():
        tok = norm_tokens(g.name)
        if g.chrom != chrom or not tok & matched or tok & windowed:
            continue
        dist = max(g.start - pos, pos - g.end, 0)
        found.append((dist > fallback, dist,
                      f"in {g.name}" if dist == 0 else
                      f"{dist} bp from {g.name} (no window: limit "
                      f"{fallback} bp)"))
    if not found:
        return None, None, "distance to the named gene not measured"
    far, dist, text = min(found)
    return (not far), dist, text


def named_near(record, row, quality, dictionary, label_a, label_b, model,
               windows, fallback, band_a=None, band_b=None):
    """(named_near_gene, named_near_basis) for one junction.

    `row` and `quality` are what the dictionary lookup returned, before
    the type check renamed the quality: a name given through a band is a
    band match whatever the type of the call.

    A name given through a band rests on one gene and one band. The gene
    side is measured as for any named junction. The band side is at the
    name by the band match that gave the junction its name, _band_match
    of the breakend's band against the band of the dictionary row
    (`band_a`, `band_b`: the band of each breakend). (Laboratory,
    24 Dec 2026: a partner matched by band counts as matched for this
    rule.) A partner matched at the chromosome arm only is a lead, not a
    name to measure."""
    if row is None:
        return NOT_APPLICABLE, NOT_APPLICABLE
    if quality == "partial_arm":
        return NOT_ASSESSED, ARM_FLAG
    if quality not in ("full", "partial_band"):
        return NOT_ASSESSED, f"match quality '{quality}' is not measured"
    entry = next((e for e in dictionary if e.row is row), None)
    if entry is None:
        return NOT_ASSESSED, "dictionary row not found"
    ends = ((record.chrom, record.pos, label_a, band_a),
            (record.mate_chrom, record.mate_pos, label_b, band_b))

    def measured(end, tok):
        chrom, pos, label, _band = ends[end]
        if chrom is None or pos is None:
            return None, None, "breakend without a position"
        return _near_side(chrom, pos, label, tok, model, windows, fallback)

    tried = []
    if quality == "full":
        ta, tb = norm_tokens(label_a), norm_tokens(label_b)
        # Which breakend belongs to which partner. Two breakends in the
        # flank of one merged interval both carry both names, so both
        # assignments are tried and the junction is at its genes when
        # either fits.
        for tok_a, tok_b in ((entry.tok_a, entry.tok_b),
                             (entry.tok_b, entry.tok_a)):
            if ta & tok_a and tb & tok_b:
                tried.append([measured(0, tok_a), measured(1, tok_b)])
    else:
        # The gene of the row on one breakend and its band on the other,
        # as the lookup matched them.
        for gene_end, band_end in ((0, 1), (1, 0)):
            observed = ends[band_end][3]
            if not (norm_tokens(ends[gene_end][2]) & entry.tok_a
                    and _band_match(observed, entry.band_b) == "partial_band"):
                continue
            sides = [None, None]
            sides[gene_end] = measured(gene_end, entry.tok_a)
            sides[band_end] = (True, 0, f"in band {observed} (partner "
                                        f"matched by band {entry.band_b}, "
                                        f"not by gene)")
            tried.append(sides)
    if not tried:
        return NOT_ASSESSED, "partners not placed on the breakends"
    best = min(tried, key=lambda sides: (
        sum(1 for near, _d, _t in sides if not near),
        max((d or 0) for _n, d, _t in sides)))
    basis = "; ".join(text for _n, _d, text in best)
    if all(near for near, _d, _t in best):
        return "yes", basis
    if any(near is False for near, _d, _t in best):
        return "no", basis
    return NOT_ASSESSED, basis


def annotate(records, panel, dictionary, anchors, sample, cytobands, panel_name,
             gene_model=None, lesion_targets=None, windows=None,
             named_fallback_bp=None):
    out = []
    for r in records:
        side_a = region_for(r.chrom, r.pos, panel)
        side_b = region_for(r.mate_chrom, r.mate_pos, panel)
        if side_a is None and side_b is None:
            continue

        gene_a, src_a, band_a = characterize_side(
            r.chrom, r.pos, side_a, cytobands, gene_model)
        gene_b, src_b, band_b = characterize_side(
            r.mate_chrom, r.mate_pos, side_b, cytobands, gene_model)

        dist_a, anchor_a = anchor_side(r.chrom, r.pos, gene_a, gene_model)
        dist_b, anchor_b = anchor_side(r.mate_chrom, r.mate_pos, gene_b,
                                       gene_model)

        hit, quality = dictionary_lookup(dictionary, gene_a, gene_b, band_a, band_b)

        # Span guard. A cryptic-deletion pair whose two partners share one
        # panel interval matches on tokens alone, so any small intra-interval
        # event is stamped with a defining entity (observed: ~75 false CRLF2
        # calls across PAR1; a 36 bp del labelled del(1)(p33p33)). When the
        # dictionary row declares min_span_bp and the event is
        # intrachromosomal with both positions known, an undersized span
        # demotes the match: the record stays, the entity claim goes.
        span_note = ""
        if hit and quality == "full":
            _ms = (hit.get("min_span_bp") or "").strip()
            if (_ms and r.mate_chrom and r.mate_chrom == r.chrom
                    and r.mate_pos is not None):
                _span = abs(r.mate_pos - r.pos)
                if _span < int(_ms):
                    span_note = (f"span {_span}bp < min {_ms}bp for "
                                 f"{hit.get('name','pair')}; entity removed")
                    hit, quality = None, "below_span"

        # Call type against the name. A row is matched on its two genes,
        # whatever the junction looks like, so a deletion between PAX5 and
        # ZCCHC7 took the row's name, inv(9)(p13.2p13.2), and its tier.
        # Where the type of the call contradicts the type the name states,
        # the name is kept, so that the reader sees which known pair the
        # junction joins, the tier becomes 'review', and the note says why.
        # The type of the call is read from the orientation of its
        # breakends, not from a caller's label. (Laboratory, 21 Dec 2026.)
        lookup_row, lookup_quality = hit, quality
        if hit:
            _why = type_contradiction(r, hit.get("name", ""),
                                      expected_for(hit, panel_name))
            if _why:
                hit = dict(hit)
                hit["tier"] = REVIEW_TIER
                hit["notes"] = _why
                quality = "type_mismatch"

        # The flag beside the name. A name given through a band rests on
        # one gene and a stretch of chromosome several megabases long, not
        # on two genes, and a reader has to see that where the name is
        # printed, not only in match_quality. (Laboratory, 21 Dec 2026:
        # every match made by band must carry a visible flag.) A type
        # mismatch is flagged in the same column.
        match_flag = ""
        if hit and quality == "partial_band":
            match_flag = BAND_FLAG
        elif hit and quality == "partial_arm":
            match_flag = ARM_FLAG
        elif quality == "type_mismatch":
            match_flag = TYPE_NOTE

        # An anchor names a gene, so the breakend should be in that gene,
        # not merely inside the panel interval surrounding it. 22.8 Mb of the
        # 41.6 Mb panel is flank rather than gene body, so most gene-named
        # breakends can lie tens of kilobases from the gene they are named
        # after. The consequence is concrete: a germline copy-number variant
        # of a neighbouring gene is reported as a deletion of the anchor
        # when the anchor's panel interval begins before the gene and covers
        # the neighbour entirely.
        #
        # A named interval (IGH_locus, HOXA_cluster, PAR1_CRLF2_P2RY8) has no
        # gene body to measure from, so dist is None and it is exempt: those
        # labels describe the whole interval accurately, and IGH must still be
        # able to fire an anchor for IGH::CRLF2.
        #
        # A comma-joined label (a merged aWGS_AL_v2 interval) is not exempt:
        # anchor_side has already applied this rule to each of its
        # constituent genes.
        sides = []
        hits = anchor_hits(anchors, anchor_a, anchor_b, sides)

        # The per-anchor window (aWGS_AL_v2): for an enhancer-class anchor
        # and MECOM, a breakend in the entry's design flank fires the
        # anchor, unless both breakends lie in that one window. Every
        # other anchor keeps the gene-body rule above.
        anchor_rules = ["gene body"] * len(hits)
        anchor_dists = ["0"] * len(hits)
        if windows:
            hits, anchor_rules, anchor_dists = window_anchor_hits(
                anchors, windows, hits,
                ((r.chrom, r.pos), (r.mate_chrom, r.mate_pos)), sides)

        # Single-gene lesion. A deletion covering enough of a target gene is
        # a finding whatever its breakends were named: a deletion of a small
        # gene can have both ends outside the gene body, so
        # a label-based test misses it and an overlap test does not.
        #
        # The dictionary wins where both fire. EBF1::PDGFRB is an 8.5 Mb
        # deletion that covers the whole EBF1 body, so it matches EBF1-del on
        # overlap; it is a fusion, and its entity and tier stay the fusion's.
        # The lesion column still records the overlap, because the EBF1 loss
        # is real and worth seeing beside the fusion that caused it.
        les, les_frac = lesion_hit(r, lesion_targets, gene_model)

        # An event is reportable when the dictionary names it, when it
        # touches a promiscuous anchor, or when it is a single-gene lesion.
        # Everything else is emitted too but carries reportable=no, so the
        # on-panel callset stays auditable.
        reportable = "yes" if (hit or hits or les) else "no"

        # Support does not enter here. Molecules, callers and the default
        # view are described by JUNCTION_EVIDENCE; the reader filters on
        # them in the dashboard. (Laboratory, 22 Dec 2026.)

        out.append({
            "sample":          sample,
            "panel":           panel_name,
            "sv_id":           r.sv_id,
            "sv_type":         r.sv_type,
            "strands":         record_strands(r),
            "orientation":     ORIENTATION_WORDS.get(record_strands(r), ""),
            "sv_len":          record_length(r),
            "filter":          r.filt,
            "chrom_a":         r.chrom,
            "pos_a":           str(r.pos),
            "start_a":         breakend_interval(r.pos, (r.info or {}).get("CIPOS"))[0],
            "end_a":           breakend_interval(r.pos, (r.info or {}).get("CIPOS"))[1],
            "gene_a":          gene_a,
            "chrom_b":         r.mate_chrom or "",
            "pos_b":           str(r.mate_pos) if r.mate_pos is not None else "",
            "start_b":         breakend_interval(r.mate_pos, (r.info or {}).get("CIEND"))[0],
            "end_b":           breakend_interval(r.mate_pos, (r.info or {}).get("CIEND"))[1],
            "gene_b":          gene_b,
            "lesion":          (f"{les['label']} (fraction of gene deleted "
                                f"{les_frac:.0%})"
                                if les else ""),
            "gene_a_dist":     "" if dist_a is None else str(dist_a),
            "gene_b_dist":      "" if dist_b is None else str(dist_b),
            "gene_a_source":   src_a,
            "gene_b_source":   src_b,
            "band_a":          band_a or "",
            "band_b":          band_b or "",
            "known_pair":      hit.get("name", "") if hit else "",
            "match_flag":      match_flag,
            "entity":          hit.get("entity", "") if hit else "",
            "tier":            ((hit.get("tier", "")
                                 if quality in ("full", "type_mismatch")
                                 else (hit.get("tier", "") + "?" if hit.get("tier") else ""))
                                if hit else ""),
            "known_freq":      hit.get("frequency", "") if hit else "",
            "match_quality":   quality,
            "anchor":          ",".join(h["anchor"] for h in hits),
            "anchor_class":    ",".join(h["anchor_class"] for h in hits),
            "anchor_rule":     ",".join(anchor_rules),
            "anchor_dist":     ",".join(anchor_dists),
            "reportable":      reportable,
            "dict_notes":      (hit.get("notes", "") if hit else span_note),
            "callers":         ",".join(r.callers) or "unknown",
            "n_callers":       str(len(r.callers)),
            "supp_vec":        r.info.get("SUPP_VEC", ""),
            "support_reads":   r.support,
        })
        # named_near_v2: only for a panel with evidence rules; every other
        # panel's rows are what they were.
        if named_fallback_bp is not None:
            out[-1].update(zip(NEAR_COLUMNS, named_near(
                r, lookup_row, lookup_quality, dictionary, gene_a, gene_b,
                gene_model, windows, named_fallback_bp, band_a, band_b)))
            # anchor_side_v1: the end that fired each anchor of the row.
            out[-1][ANCHOR_SIDE_COLUMN] = ",".join(sides) or NOT_APPLICABLE
    return apply_with_rows(out, dictionary)


COLUMNS = [
    "sample", "panel", "sv_id", "sv_type", "strands", "orientation", "sv_len",
    "filter",
    "chrom_a", "pos_a", "start_a", "end_a", "gene_a",
    "chrom_b", "pos_b", "start_b", "end_b", "gene_b",
    "lesion",
    "gene_a_source", "gene_b_source", "gene_a_dist", "gene_b_dist",
    "band_a", "band_b",
    "known_pair", "match_flag", "entity", "tier", "known_freq", "match_quality",
    "anchor", "anchor_class", "anchor_rule", "anchor_dist",
    "reportable",
    "dict_notes",
    "callers", "n_callers", "supp_vec", "support_reads",
]


def load_excluded_junctions(paths):
    """Junctions to drop, keyed by chromosome pair, both orientations stored.

    Each entry was observed at base-identical coordinates in unrelated
    patients. Somatic breakpoints do not recur to the nucleotide across
    individuals: repair at a real junction is imprecise, so two patients
    sharing a rearrangement share the intron, not the base.

    Recurrence alone is not the criterion. Acute leukaemia's defining events
    are recurrent by definition, and a KMT2A or MECOM rearrangement in several
    patients is a finding. Coordinate identity is a different claim.

    Several lists may be given. A derived list
    (bin/derive_excluded_junctions.py) has the columns NAMED and MARK after
    NOTE. A row with a name and no "exclude" mark is inactive and not
    loaded; so is a row marked "keep". A row marked "exclude" carries the
    override flag, which excluded_reason() needs before it drops a junction
    the dictionary names.
    """
    out = {}
    if not paths:
        return out
    if isinstance(paths, (str, Path)):
        paths = [paths]
    for path in paths:
        if not path or not Path(str(path)).is_file():
            continue
        with open(path) as fh:
            for line in fh:
                if not line.strip() or line.startswith("#"):
                    continue
                f = line.rstrip("\n").split("\t")
                if len(f) < 5:
                    continue
                ca, pa, cb, pb, tol = (f[0], int(f[1]), f[2], int(f[3]),
                                       int(f[4]))
                note = f[6] if len(f) > 6 else ""
                named = f[7].strip() if len(f) > 7 else ""
                mark = f[8].strip() if len(f) > 8 else ""
                override = mark.startswith("exclude")
                patients = f[5].strip() if len(f) > 7 else ""
                if mark.startswith("keep") or (named and not override):
                    continue
                if len(f) > 7:
                    note = f"same coordinates in {f[5]}: {note}"
                    if override:
                        note += f"; marked {mark}"
                out.setdefault((ca, cb), []).append(
                    (pa, pb, tol, note, override, patients))
                out.setdefault((cb, ca), []).append(
                    (pb, pa, tol, note, override, patients))
    return out


def excluded_reason(excl, row):
    """Why this junction is excluded, or None. See excluded_detail()."""
    detail = excluded_detail(excl, row)
    return detail[0] if detail else None


def excluded_detail(excl, row):
    """(why, patients) for a junction that is excluded, or None. `patients`
    is the count a derived list gives ("3 of 9 patients"), empty for a row
    of the hand-kept list.

    A dictionary-named pair, a defining-tier entity or a lesion-table
    deletion is not excluded by coordinates alone: the list is a noise
    filter, RAG-mediated breakpoints do recur to the base between patients,
    and an entity the dictionary recognises has cleared a higher bar than
    coordinate recurrence can overturn. The one way round is a row of a
    derived list that the laboratory has marked "exclude".
    """
    if not excl:
        return None
    protected = bool(
        str(row.get("known_pair") or "").strip()
        or str(row.get("tier") or "").strip().lower() == "defining"
        or str(row.get("lesion") or "").strip())
    for pa, pb, tol, note, override, patients in excl.get(
            (row.get("chrom_a"), row.get("chrom_b")), []):
        if protected and not override:
            continue
        try:
            if abs(int(row["pos_a"]) - pa) <= tol and abs(int(row["pos_b"]) - pb) <= tol:
                return (note or "base-identical junction seen in unrelated "
                        "patients"), patients
        except (TypeError, ValueError, KeyError):
            continue
    return None


def load_gene_model(bed_path):
    """One feature per gene, unmerged and unflanked. Optional: absent means
    naming falls back to the panel label, which is the pre-gene-model
    behaviour. Unlike load_panel this does not exit on an empty file, since
    the model is not required for the run to be valid."""
    if bed_path is None:
        return []
    out = []
    with open(bed_path) as fh:
        for line in fh:
            line = line.rstrip("\n")
            if not line or line.startswith(("#", "track")):
                continue
            parts = line.split("\t")
            if len(parts) < 4:
                continue
            out.append(PanelRegion(parts[0], int(parts[1]), int(parts[2]),
                                   parts[3]))
    return out


def main() -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--vcf", required=True, type=Path)
    ap.add_argument("--panel-bed", required=True, type=Path)
    ap.add_argument("--lesion-targets", type=Path, default=None,
                    help="Single-gene deletion targets. Matched by overlap "
                         "with the gene body, independently of the fusion "
                         "dictionary.")
    ap.add_argument("--gene-model", type=Path, default=None,
                    help="One feature per gene, unmerged and unflanked. Used "
                         "for naming a breakpoint's gene; panel membership "
                         "still comes from --panel-bed.")
    ap.add_argument("--cytoband-bed", required=True, type=Path)
    ap.add_argument("--dictionary", required=True, type=Path)
    ap.add_argument("--anchors", required=True, type=Path)
    ap.add_argument("--excluded-junctions", default=None, nargs="+",
                    help="One or more TSVs of artefact junctions to drop, "
                         "each matched on both breakpoints within the "
                         "tolerance of its row, in either orientation. A "
                         "dictionary-named pair is dropped only by a row of "
                         "a derived list marked 'exclude'.")
    ap.add_argument("--anchor-windows", type=Path, default=None,
                    help="The panel's anchor windows. A breakend inside "
                         "an anchor's window fires that anchor, unless both "
                         "breakends lie in it. Without it every anchor "
                         "follows the gene-body rule.")
    ap.add_argument("--evidence-rules", type=Path, default=None,
                    help="The panel's evidence rules (al_evidence_rules.tsv). "
                         "With it the table carries named_near_gene and "
                         "named_near_basis: whether each breakend of a named "
                         "junction lies at what the name rests on: a gene "
                         "in its window of --anchor-windows or within "
                         "named_gene_fallback_bp, a partner given as a band "
                         "in that band. Without it the table has neither "
                         "column.")
    ap.add_argument("--known-places", type=Path, default=None,
                    help="The panel's table of places where a junction is "
                         "known not to be what it seems (known_places.py). "
                         "With it, and with --evidence-rules, the table "
                         "carries the columns known_place, the words of the "
                         "place a junction lies at, and known_place_event, "
                         "whether the table takes a junction there for an "
                         "event. Nothing is filtered.")
    ap.add_argument("--excluded-output", type=Path, default=None,
                    help="Write the junctions the exclusion list drops to "
                         "this TSV: the columns of the table, then "
                         "excluded_reason and excluded_patients. For "
                         "display only; the main table is the same with or "
                         "without it.")
    ap.add_argument("--excluded-tol", type=int, default=50,
                    help="Bases either breakpoint may differ from a listed "
                         "artefact and still match [50].")
    ap.add_argument("--panel", required=True,
                    help="Panel name, written to the 'panel' column. A "
                         "label only: it does not select any table row.")
    ap.add_argument("--disease-scope", choices=list(DISEASE_SCOPES),
                    help="Which rows of the dictionary, anchor and lesion "
                         "tables apply: AML or ALL keep that disease's rows "
                         "and the BOTH rows; ANY keeps every row. Read by "
                         "the pipeline from the panel's block in "
                         "conf/panels.config. May be omitted only when "
                         "--panel is itself AML or ALL.")
    ap.add_argument("--sample", required=True)
    ap.add_argument("--output", required=True, type=Path)
    ap.add_argument("--version", action="version",
                    version=f"%(prog)s {__version__}")
    args = ap.parse_args()

    scope = args.disease_scope
    if scope is None:
        if args.panel.upper() in ("AML", "ALL"):
            scope = args.panel.upper()
        else:
            ap.error(f"--disease-scope is required for panel '{args.panel}': "
                     f"its name does not say which disease rows apply")

    panel = load_panel(args.panel_bed)
    gene_model = load_gene_model(args.gene_model)
    if gene_model:
        sys.stderr.write(f"gene model: {len(gene_model)} genes from "
                         f"{args.gene_model}\n")
    dictionary = load_dictionary(args.dictionary, scope)
    anchors = load_anchors(args.anchors, scope)
    sys.stderr.write(f"disease scope {scope}: {len(dictionary)} dictionary "
                     f"row(s), {len(anchors)} anchor token(s)\n")
    cytobands = load_cytobands(args.cytoband_bed)
    records = parse_vcf(args.vcf)
    excl = load_excluded_junctions(args.excluded_junctions)
    if excl:
        sys.stderr.write(
            f"excluded junctions: {len(set(k[0] for k in excl))} chromosome "
            f"pair(s) from {', '.join(map(str, args.excluded_junctions))}\n")

    lesion_targets = load_lesion_targets(args.lesion_targets, scope)
    if lesion_targets:
        sys.stderr.write(f"lesion targets: {len(lesion_targets)} gene(s) from "
                         f"{args.lesion_targets}\n")

    windows = load_anchor_windows(args.anchor_windows)
    if windows:
        sys.stderr.write(f"{len(windows)} anchor window(s)\n")

    named_fallback_bp, columns = None, list(COLUMNS)
    if args.evidence_rules is not None:
        try:
            named_fallback_bp = evidence_rules.load(
                args.evidence_rules)["named_gene_fallback_bp"]
        except evidence_rules.RulesError as exc:
            sys.stderr.write(f"ERROR: {exc}\n")
            return 1
        columns += NEAR_COLUMNS + [ANCHOR_SIDE_COLUMN]
        sys.stderr.write(
            f"named junctions: at their genes inside the gene's own window, "
            f"or within {named_fallback_bp} bp of a gene without one\n")

    places = None
    if args.known_places is not None:
        if args.evidence_rules is None:
            ap.error("--known-places needs --evidence-rules: the ranges are "
                     "held to its junction_tolerance_bp")
        try:
            rules = evidence_rules.load(args.evidence_rules)
            places = known_places.load(args.known_places, rules["junction_tolerance_bp"],
                                       rules.get("mobile_element_gap_bp", 0))
        except known_places.PlaceError as exc:
            sys.stderr.write(f"ERROR: {exc}\n")
            return 1
        columns += known_places.ADDED

    rows = annotate(records, panel, dictionary, anchors, args.sample,
                    cytobands, args.panel, gene_model, lesion_targets,
                    windows=windows, named_fallback_bp=named_fallback_bp)
    if places is not None:
        for r in rows:
            r.update(known_places.cells(places, r))
        sys.stderr.write(
            f"known places: {len(places)}; "
            f"{sum(1 for r in rows if r[known_places.COLUMN])} row(s) lie at one\n")

    with open(args.output, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=columns, delimiter="\t",
                           lineterminator="\n", extrasaction="ignore")
        dropped = []
        keep = []
        for r in rows:
            detail = excluded_detail(excl, r)
            if detail:
                r = dict(r, excluded_reason=detail[0],
                         excluded_patients=detail[1])
            (dropped if detail else keep).append(
                (r, detail[0] if detail else None))
        w.writeheader()
        w.writerows([r for r, _ in keep])

    if args.excluded_output is not None:
        with open(args.excluded_output, "w", newline="") as fh:
            w = csv.DictWriter(
                fh, fieldnames=columns + ["excluded_reason",
                                          "excluded_patients"],
                delimiter="\t", lineterminator="\n", extrasaction="ignore")
            w.writeheader()
            w.writerows([r for r, _ in dropped])

    if dropped:
        sys.stderr.write(f"dropped {len(dropped)} junction(s) on the exclusion list:\n")
        seen = set()
        for r, why in dropped:
            k = (r.get("chrom_a"), r.get("pos_a"), r.get("chrom_b"), r.get("pos_b"))
            if k in seen:
                continue
            seen.add(k)
            sys.stderr.write(
                f"  {r.get('gene_a','')} x {r.get('gene_b','')}  "
                f"{k[0]}:{k[1]} x {k[2]}:{k[3]}  — {why}\n")

    # Count the table that was written, not the one before exclusion. These
    # were computed over `rows` while `keep` is what reaches the file, so the
    # summary described a table that did not exist: dropping junctions
    # left the reportable figure unchanged.
    written = [r for r, _ in keep]
    n_report = sum(1 for r in written if r["reportable"] == "yes")
    n_named = sum(1 for r in written if r["known_pair"])
    sys.stderr.write(
        f"{args.sample} [{args.panel}]: {len(written)} on-panel SV records "
        f"({len(dropped)} excluded), "
        f"{n_report} reportable, {n_named} named by dictionary "
        f"({len(dictionary)} pairs, {len(anchors)} anchor tokens in scope) "
        f"-> {args.output}\n")
    if named_fallback_bp is not None:
        said = [r.get(NEAR_COLUMNS[0]) for r in written if r["known_pair"]]
        sys.stderr.write(
            f"{args.sample}: of {len(said)} named row(s), "
            f"{said.count('yes')} at their genes, {said.count('no')} not, "
            f"{said.count(NOT_ASSESSED)} not assessed\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
