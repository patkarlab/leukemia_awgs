#!/usr/bin/env python3
"""
merge_translocations.py

Collapse duplicate translocation (TRA) calls in an leukemia_annotated.tsv where the
same junction is reported multiple times - as reciprocal mates (Severus _1/_2
with A/B swapped) or as near-identical calls from different callers a few bp
apart. Two TRA rows are united when, after orientation normalisation, they share
the same chromosome pair AND BOTH breakpoints lie within --max-dist bp
(default 100). Non-TRA rows pass through unchanged.

Which anchors are treated so is read from the anchor table (--anchors): the
rows whose column dispersed_breakpoints is yes. An end is on such an anchor
where its label shares a gene token with the anchor's name, the reading the
annotator uses for anchors (bin/panel_labels.py), so IGH_locus, IGH_LOCUS and
a compound label that holds it are one anchor, and a gene whose symbol only
begins with the same letters is not. Until 23 Dec 2026 the list was a table
of its own, matched by the first letters of the label.

Ig-aware second pass (added): immunoglobulin-partner translocations are special.
The Ig locus (IGH/IGK/IGL) is large (IGH ~1.5 Mb) and the Ig-side breakpoint of
the *same* event lands at different J/switch positions across callers, so two
genuine FGFR3::IGH calls have Ig-side coordinates far more than --max-dist apart
and never collapse under the positional rule - producing many redundant rows.
The second pass therefore collapses any partner::Ig translocations that share
the same unordered gene pair and a partner-side breakpoint within
--ig-partner-tol bp (default 2000), treating the whole Ig locus as one anchor
and ignoring the Ig-side coordinate. Non-Ig::non-Ig pairs keep the positional
rule unchanged. The loci are found by their label, so this is
reference-agnostic.

Standard-library only; runs in any python3 (incl. awgs_sv).

Merge semantics per cluster:
  - orientation normalised: each row's two ends are ordered canonically
    (chrom-sorted), so a mate's swapped A/B collapses onto its partner;
  - representative row = most callers, then most support_reads, then first;
  - positions/genes taken from the representative (gene stays with its end;
    a panel-gene annotation is preferred over OFF_PANEL);
  - callers = union across members; n_callers recomputed from that union;
  - known_mm_pair / known_freq = first non-empty across members;
  - filter = PASS if any member is PASS;
  - two columns added: n_merged, merged_sv_ids.

A row built that way holds only the columns named above: every other column
of the input table is in the header and empty in every row. That is how the
step has always written its table, and it is kept as the default so that a
panel which does not ask for more gets the table it always got.

Complete rows (--complete-rows)
-------------------------------
The row of a cluster is the representative's own row of the input table,
every column of it, turned so that end A is the cluster's first end (the
lower chromosome). Turning moves every cell that belongs to one end with
its end (any pair of columns named ..._a... and ..._b...: position, span,
gene, source, distance, band, page), and writes the strand code and its
words as read from the other end. With --orientation-columns the cells of
the callers' own orientation (two signs, end a first; the columns the
table given with the option names) are turned in the same way. These cells then describe the cluster:

  callers, n_callers, supp_vec   every caller that saw a member
  support_reads, support_<caller>
                                 the highest among the members (not the sum:
                                 callers count the same molecules)
  support_representative (added) the representative's own support_reads,
                                 beside the cluster's highest
  filter                         PASS if any member is PASS
  start_a .. end_b               the span of the members at each end
  gene, source, distance of an end
                                 from the member with the strongest source
                                 at that end, by the ranking the merge has
                                 always used; all three from that member
  known_pair, entity, tier and the other cells of the name;
  anchor and its class, rule and distance
                                 the representative's; where it has none,
                                 those of the best member that has one,
                                 taken together
  reportable                     yes if any member is
  default_view with evidence, molecules and junction callers
                                 the representative's; where it is not in
                                 the default view and a member is, that
                                 member's four cells together
  nanomonsv_confirmed            yes if any member is
  igv_page_a, igv_page_b         the representative's; where it has none,
                                 those of the best member that has them
  n_merged, merged_sv_ids        as above

Every other cell is the representative's own and describes that one junction
(sv_id names it): band, strands, orientation, the filters of the callers.
The representative is the best member: named ends first, then a name of the
dictionary, then callers, then reads.

The pairing distance (--rules)
------------------------------
With --rules the distance within which two junctions are paired is the row
exchange_pairing_bp of the evidence rules (assets/al_evidence_rules.tsv),
and --max-dist is not given. bin/junction_ids.py writes the column
exchange_id from the same row with the functions of this script. Where the
input table has that column, the clusters of this step must be the ids of
the column, and the step stops if they are not. In a complete row
exchange_id is the cluster's, and junction_id lists the junctions of all
its members; junction_rows and the nearest junction are the
representative's.

Single-linkage clustering (transitive) is used; clusters stay small so chaining
is not a concern.

Usage:
  python3 merge_translocations.py --input <sample>.leukemia_annotated.tsv [...] \
      [--outdir DIR] [--max-dist 100 | --rules TABLE] [--event-max-spread 100000] \
      [--ig-partner-tol 2000] [--anchors TABLE] [--complete-rows] \
      [--keep-all-sv]
"""

# [cytoband-partner-annotation applied]
import argparse
import csv
import os
import re
import sys

import evidence_rules
import panel_labels

CALLER_ORDER = {"Sniffles": 0, "CuteSV": 1, "Severus": 2, "SAVANA": 3,
                "nanomonsv": 4}


def chrom_sort_key(chrom):
    name = chrom[3:] if chrom.lower().startswith("chr") else chrom
    if name.isdigit():
        return (0, int(name), "")
    return (1, {"X": 0, "Y": 1, "M": 2, "MT": 2}.get(name.upper(), 99), name.upper())


def to_int(value, default=None):
    try:
        return int(str(value).strip())
    except (ValueError, TypeError):
        return default


DISPERSED_COLUMN = "dispersed_breakpoints"


def load_dispersed_anchors(path):
    """Gene tokens of the anchors whose breakpoints scatter over a wide
    locus: the rows of the anchor table whose column dispersed_breakpoints
    is yes. Every row must say yes or no. No table, no dispersed anchor."""
    tokens = set()
    if not path:
        return frozenset()
    with open(path) as fh:
        rows = csv.DictReader((l for l in fh if not l.startswith("#")),
                              delimiter="\t")
        missing = [c for c in ("anchor", DISPERSED_COLUMN)
                   if c not in (rows.fieldnames or [])]
        if missing:
            sys.stderr.write(f"ERROR: {path}: no column {', '.join(missing)}\n")
            sys.exit(1)
        for row in rows:
            anchor = (row.get("anchor") or "").strip()
            value = (row.get(DISPERSED_COLUMN) or "").strip().lower()
            if value == "yes":
                tokens |= panel_labels.norm_tokens(anchor)
            elif value != "no":
                sys.stderr.write(f"ERROR: {path}: {DISPERSED_COLUMN} of {anchor} "
                                 f"is {value!r}, not yes or no\n")
                sys.exit(1)
    return frozenset(tokens)


def is_dispersed_anchor(gene, dispersed):
    """True if the end lies on a dispersed-breakpoint translocation anchor:
    its label shares a gene token with an anchor marked so in the anchor
    table (an @ suffix is ignored).

    These loci carry the same event's breakpoint at scattered positions across a
    wide region, so redundant calls must be collapsed on the *partner* side
    rather than by requiring both breakpoints to coincide. Reference-agnostic;
    keyed on gene symbol so it is independent of coordinates/assembly."""
    if not dispersed:
        return False
    return bool(panel_labels.norm_tokens((gene or "").replace("@", "")) & dispersed)


def canonical_ends(row):
    """Return ((chromA,posA,geneA),(chromB,posB,geneB)) chrom-sorted so that
    reciprocal mates normalise identically."""
    a = (row["chrom_a"], to_int(row["pos_a"], 0), row.get("gene_a", ""),
         (row.get("gene_a_source", "") or "coordinate"))
    b = (row["chrom_b"], to_int(row["pos_b"], 0), row.get("gene_b", ""),
         (row.get("gene_b_source", "") or "coordinate"))
    ka = (chrom_sort_key(a[0]), a[1])
    kb = (chrom_sort_key(b[0]), b[1])
    return (a, b) if ka <= kb else (b, a)


def callers_set(row):
    raw = (row.get("callers") or "").strip()
    return {c.strip() for c in raw.split(",") if c.strip()}


_SOURCE_RANK = {"panel": 0, "cytoband": 1, "coordinate": 2}


def best_end(members, end_index):
    """Pick the best (gene, source) for end 0 or 1 across clustered members.

    Prefers the strongest provenance (panel > cytoband > coordinate). This
    replaces the old string test against "OFF_PANEL": off-panel partners are
    now labelled by cytoband, so the merge must rank on the provenance token
    rather than a magic gene name. Ties are broken by taking the end from the
    representative member (most callers / most support), so an adjacent-band
    disagreement resolves to the highest-support call rather than input order.
    """
    best = None
    best_rank = None
    ranked = sorted(members, key=_rep_key, reverse=True)
    for m in ranked:
        end = m["_ends"][end_index]
        gene = end[2].strip()
        source = (end[3] if len(end) > 3 else "coordinate").strip() or "coordinate"
        if not gene:
            continue
        rank = _SOURCE_RANK.get(source, 3)
        if best is None or rank < best_rank:
            best, best_rank = (gene, source), rank
    return best if best is not None else ("", "coordinate")


def best_gene(members, end_index):
    """Backwards-compatible shim: return only the gene label."""
    return best_end(members, end_index)[0]


def first_nonempty(members, col):
    for m in members:
        v = (m.get(col) or "").strip()
        if v:
            return v
    return ""


def _named_ends(m):
    """Count ends that landed on a named panel region. A cytoband is a
    position, not a gene."""
    n = 0
    for col in ("gene_a", "gene_b"):
        g = (m.get(col) or "").strip()
        if g and not re.match(r"^[0-9XY]+[pq]\d", g):
            n += 1
    return n


def _rep_key(m):
    # Named ends and a dictionary hit outrank support: the representative
    # supplies the row's gene names and entity, so choosing on support alone
    # can collapse a named finding into an anonymous junction.
    named = 1 if (m.get("known_mm_pair") or m.get("known_pair") or "").strip() else 0
    return (_named_ends(m), named,
            to_int(m.get("n_callers"), 0), to_int(m.get("support_reads"), 0))


def merge_cluster(members):
    # representative: most callers, then most support_reads, then first.
    rep = max(members, key=_rep_key)

    end1, end2 = rep["_ends"]
    callers = set()
    for m in members:
        callers |= callers_set(m)
    callers_sorted = sorted(callers, key=lambda c: (CALLER_ORDER.get(c, 99), c))

    # max, not sum: the same junction seen by multiple callers is overlapping
    # read sets, so summing would double/triple-count the same molecules.
    supports = [to_int(m.get("support_reads")) for m in members]
    supports = [s for s in supports if s is not None]
    support_reads = str(max(supports)) if supports else ""

    def _max_col(col):
        vals = [to_int(m.get(col)) for m in members]
        vals = [v for v in vals if v is not None]
        return str(max(vals)) if vals else ""
    sup_snf = _max_col("support_sniffles")
    sup_cut = _max_col("support_cutesv")
    sup_sev = _max_col("support_severus")

    filt = "PASS" if any((m.get("filter") or "").strip() == "PASS" for m in members) \
        else (rep.get("filter") or "")

    merged = {
        "sample": rep.get("sample", ""),
        "sv_id": rep.get("sv_id", ""),
        "sv_type": "TRA",
        "filter": filt,
        "chrom_a": end1[0], "pos_a": str(end1[1]),
        "gene_a": best_end(members, 0)[0],
        "gene_a_source": best_end(members, 0)[1],
        "chrom_b": end2[0], "pos_b": str(end2[1]),
        "gene_b": best_end(members, 1)[0],
        "gene_b_source": best_end(members, 1)[1],
        "known_mm_pair": first_nonempty(members, "known_mm_pair"),
        "known_freq": first_nonempty(members, "known_freq"),
        "callers": ",".join(callers_sorted),
        "n_callers": str(len(callers_sorted)),
        "supp_vec": rep.get("supp_vec", ""),
        "support_reads": support_reads,
        "support_sniffles": sup_snf,
        "support_cutesv": sup_cut,
        "support_severus": sup_sev,
        "n_merged": str(len(members)),
        "merged_sv_ids": ",".join(m.get("sv_id", "") for m in members),
    }
    # Breakend intervals, where the table has them: the span of the cluster
    # at each end, each member's two ends taken in the cluster's order.
    if any("start_a" in m for m in members):
        spans = {0: [], 1: []}
        for m in members:
            own = (m.get("chrom_a"), to_int(m.get("pos_a"), 0))
            swapped = (m["_ends"][0][0], m["_ends"][0][1]) != own
            for k, side in ((0, "b" if swapped else "a"), (1, "a" if swapped else "b")):
                for col in (f"start_{side}", f"end_{side}"):
                    v = to_int(m.get(col))
                    if v is not None:
                        spans[k].append(v)
        for k, side in ((0, "a"), (1, "b")):
            merged[f"start_{side}"] = str(min(spans[k])) if spans[k] else ""
            merged[f"end_{side}"] = str(max(spans[k])) if spans[k] else ""
    if any("support_savana" in m for m in members):
        merged["support_savana"] = _max_col("support_savana")
    # nanomonsv, where the table has it: confirmed if any member is, and
    # the cluster maximum for its support, as for the callers.
    if any("nanomonsv_confirmed" in m for m in members):
        values = [(m.get("nanomonsv_confirmed") or "").strip() for m in members]
        merged["nanomonsv_confirmed"] = ("yes" if "yes" in values
                                         else ("no" if "no" in values else ""))
        merged["support_nanomonsv"] = _max_col("support_nanomonsv")
        merged["filter_nanomonsv"] = next(
            ((m.get("filter_nanomonsv") or "") for m in members
             if (m.get("nanomonsv_confirmed") or "") == merged["nanomonsv_confirmed"]),
            "")
    return merged


# Columns of the name a junction carries, of its anchor and of its evidence.
# Each group is written by one step for one junction, so a merged row takes
# a group from one member and never cell by cell from several.
NAME_COLUMNS = ("known_pair", "match_flag", "entity", "tier", "known_freq",
                "match_quality", "dict_notes")
ANCHOR_COLUMNS = ("anchor", "anchor_class", "anchor_rule", "anchor_dist")
EVIDENCE_COLUMNS = ("default_view", "default_view_reason", "evidence",
                    "support_molecules", "junction_reads", "molecules_from",
                    "junction_callers")
# named_near_v1: whether a named junction lies at its genes, and what was
# measured (bin/annotate_al_fusions.py, a panel with evidence rules).
NEAR_COLUMNS = ("named_near_gene", "named_near_basis")
PAGE_COLUMNS = ("igv_page_a", "igv_page_b")

_SIDE = re.compile(r"_a(?=_|$)")


# A column that names an end of its own record by the letter a or b
# (anchor_side of the annotator) is not carried into this table. The row of
# a cluster has its own first end, which need not be end a of any one
# record, and each anchor it names stands beside the gene of its end. The
# table of the records keeps the column.
NOT_CARRIED = ("anchor_side",)


def side_columns(columns):
    """Pairs of columns that describe one end each: a name with the token _a
    whose twin with _b is in the table too (pos_a and pos_b, gene_a_dist and
    gene_b_dist). Read from the header, so a new per-end column of the
    annotated table needs no change here."""
    have = set(columns)
    pairs = []
    for col in columns:
        if _SIDE.search(col):
            twin = _SIDE.sub("_b", col, count=1)
            if twin in have:
                pairs.append((col, twin))
    return pairs


def is_turned(member):
    """True where the member's own end A is the cluster's second end."""
    first = member["_ends"][0]
    return (first[0], first[1]) != (member.get("chrom_a"),
                                    to_int(member.get("pos_a"), 0))


def turned_strands(value):
    """The two-character strand code of a junction, read from its other end:
    the two characters change places. Any other value comes back as it is."""
    v = (value or "").strip()
    return v[::-1] if len(v) == 2 and set(v) <= set("+-") else (value or "")


# The columns that hold a caller's own orientation, two signs with end a of
# the row first: turned with the row. Filled from --orientation-columns.
SIGN_COLUMNS = []


def load_sign_columns(path):
    """The names of the columns that hold a caller's own orientation: the
    rows of kind column of the table that the step before was given
    (assets/caller_orientation_columns.tsv), other than the one that says
    whether the callers agree. No table, no such column."""
    if not path:
        return []
    names = []
    with open(path) as fh:
        rows = csv.DictReader((l for l in fh if not l.startswith("#")),
                              delimiter="\t")
        missing = [c for c in ("kind", "key", "value")
                   if c not in (rows.fieldnames or [])]
        if missing:
            sys.stderr.write(f"ERROR: {path}: no column {', '.join(missing)}\n")
            sys.exit(1)
        for row in rows:
            if row["kind"] == "column" and row["key"] != "agree":
                names.append(row["value"])
    return names


def turned_cell(value):
    """A cell of such a column read from the other end: every two-sign code
    in it changes places; a wording stays."""
    return "; ".join(turned_strands(part) for part in (value or "").split("; "))


def orientation_words(strands):
    """The words the annotator writes beside a strand code, taken from the
    annotator itself so that the two tables cannot differ."""
    from annotate_al_fusions import ORIENTATION_WORDS
    return ORIENTATION_WORDS.get(strands, "")


def best_end_member(ranked, end_index):
    """best_end, with the member the label came from: (gene, source, member).
    ranked is the cluster, best member first."""
    best = None
    for m in ranked:
        end = m["_ends"][end_index]
        gene = end[2].strip()
        source = (end[3] if len(end) > 3 else "coordinate").strip() or "coordinate"
        if not gene:
            continue
        rank = _SOURCE_RANK.get(source, 3)
        if best is None or rank < best[0]:
            best = (rank, gene, source, m)
    return (best[1], best[2], best[3]) if best else ("", "coordinate", None)


def filled(member, columns):
    return any((member.get(c) or "").strip() for c in columns)


def complete_row(members, columns):
    """The row of a cluster with every column of the input table (see the
    head of this file, "Complete rows")."""
    ranked = sorted(members, key=_rep_key, reverse=True)   # stable: first of equals first
    rep = ranked[0]
    cluster = merge_cluster(members)
    row = {c: rep.get(c, "") for c in columns}

    # The representative's row, turned so that end A is the cluster's first end.
    if is_turned(rep):
        for a, b in side_columns(columns):
            row[a], row[b] = rep.get(b, ""), rep.get(a, "")
        if "strands" in row:
            row["strands"] = turned_strands(rep.get("strands"))
            if "orientation" in row and row["strands"] != (rep.get("strands") or ""):
                row["orientation"] = orientation_words(row["strands"])
        for c in SIGN_COLUMNS:
            if c in row:
                row[c] = turned_cell(rep.get(c))

    # The cells that describe the cluster, as merge_cluster computes them.
    # The name and the end labels are set below, each from one member.
    for col, value in cluster.items():
        if col not in ("known_mm_pair", "known_freq", "supp_vec", "gene_a",
                       "gene_a_source", "gene_b", "gene_b_source"):
            row[col] = value
    vectors = [(m.get("supp_vec") or "").strip() for m in members]
    if all(v and set(v) <= set("01") and len(v) == len(vectors[0]) for v in vectors):
        row["supp_vec"] = "".join("1" if any(v[i] == "1" for v in vectors) else "0"
                                  for i in range(len(vectors[0])))
    row["support_representative"] = rep.get("support_reads", "")

    # Each end: label, source and distance from one member.
    for k, side in ((0, "a"), (1, "b")):
        gene, source, member = best_end_member(ranked, k)
        row[f"gene_{side}"], row[f"gene_{side}_source"] = gene, source
        if member is not None and f"gene_{side}_dist" in row:
            own = ("ba" if is_turned(member) else "ab")[k]
            row[f"gene_{side}_dist"] = member.get(f"gene_{own}_dist", "")

    # Name and anchor: the representative's, or those of the best member that
    # has one where the representative has none.
    for group, keys in ((NAME_COLUMNS, ("known_pair", "entity")),
                        (ANCHOR_COLUMNS, ("anchor",))):
        if not filled(rep, keys):
            donor = next((m for m in ranked if filled(m, keys)), None)
            if donor is not None:
                for c in group:
                    if c in row:
                        row[c] = donor.get(c, "")
    if any((m.get("reportable") or "").strip() == "yes" for m in members) \
            and "reportable" in row:
        row["reportable"] = "yes"

    # Default view: a cluster is in it if a member is, and then shows the
    # evidence of that member.
    if "default_view" in row and (rep.get("default_view") or "").strip() != "yes":
        donor = next((m for m in ranked
                      if (m.get("default_view") or "").strip() == "yes"), None)
        if donor is not None:
            for c in EVIDENCE_COLUMNS:
                if c in row:
                    row[c] = donor.get(c, "")

    # At its genes (named_near_v1): a cluster is if a member is, and then
    # shows what was measured for that member; otherwise the cells of the
    # member whose name the row carries.
    if NEAR_COLUMNS[0] in row:
        name_keys = ("known_pair", "entity")
        named = rep if filled(rep, name_keys) else next(
            (m for m in ranked if filled(m, name_keys)), rep)
        donor = next((m for m in ranked
                      if (m.get(NEAR_COLUMNS[0]) or "").strip() == "yes"), named)
        for c in NEAR_COLUMNS:
            if c in row:
                row[c] = donor.get(c, "")

    # Pages: those of the best member that has them, each with its end.
    if all(c in row for c in PAGE_COLUMNS) and not filled(rep, PAGE_COLUMNS):
        donor = next((m for m in ranked if filled(m, PAGE_COLUMNS)), None)
        if donor is not None:
            first, second = (PAGE_COLUMNS[::-1] if is_turned(donor) else PAGE_COLUMNS)
            row["igv_page_a"], row["igv_page_b"] = donor.get(first, ""), donor.get(second, "")
    return row


def cluster_tra(tra_rows, max_dist):
    """Single-linkage union-find on canonical-pair + both-ends-within-threshold."""
    n = len(tra_rows)
    parent = list(range(n))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(x, y):
        parent[find(x)] = find(y)

    for i in range(n):
        e1i, e2i = tra_rows[i]["_ends"]
        for j in range(i + 1, n):
            e1j, e2j = tra_rows[j]["_ends"]
            if e1i[0] != e1j[0] or e2i[0] != e2j[0]:
                continue
            if abs(e1i[1] - e1j[1]) <= max_dist and abs(e2i[1] - e2j[1]) <= max_dist:
                union(i, j)

    clusters = {}
    for i in range(n):
        clusters.setdefault(find(i), []).append(tra_rows[i])
    return clusters


def arm_of(band, fallback_chrom):
    """Chromosome arm as 'chr6p', parsed from the cytoband alone.

    The band names its own chromosome, so it must not be combined with a
    chromosome taken from elsewhere: canonical_ends sorts a junction's ends by
    chromosome, which swaps them relative to band_a/band_b on a reciprocal
    mate. Falls back to the bare chromosome when no band is available, which
    only loosens grouping.
    """
    m = re.match(r"^([0-9]+|[XY])([pq])", (band or "").strip())
    return f"chr{m.group(1)}{m.group(2)}" if m else str(fallback_chrom)


def arm_pair_union(clusters, max_spread):
    """Group junctions joining the same two chromosome arms into one event.

    Positional clustering asks whether two calls are the same breakpoint. This
    asks whether they are the same rearrangement, which is what a report needs.
    Imperfect double-strand break repair leaves a single translocation with
    several junctions tens of kilobases apart, beyond any breakpoint tolerance.

    Rule: cluster translocations sharing common arms at both ends (LINX,
    Hartwig, bioRxiv 2020.12.03.410860). Bound: 100 kb, after Malhotra et al.,
    Genome Res 2013;23:762. Disease- and panel-agnostic; arms need no gene
    annotation, so a breakend resolving to a cytoband groups as readily as one
    on a named gene.
    """
    by_arms = {}
    out = {}
    for key, members in clusters.items():
        arms = set()
        for m in members:
            e1, e2 = m["_ends"]
            # Bands are read from the row, chromosomes from the sorted ends
            # only as a fallback. A reciprocal mate carries the same two bands
            # in the opposite order, so the set is identical either way.
            arms.add(arm_of(m.get("band_a"), e1[0]))
            arms.add(arm_of(m.get("band_b"), e2[0]))
        if len(arms) != 2:
            # Not a clean two-arm junction: intrachromosomal, or already a
            # multi-arm cluster. Leave it as the earlier passes resolved it.
            out[key] = members
            continue
        by_arms.setdefault(tuple(sorted(arms)), []).append((key, members))

    for arms, group in by_arms.items():
        if len(group) == 1:
            k, m = group[0]
            out[k] = m
            continue

        # Single-linkage rather than one span across the group, so an
        # unrelated junction between the same arms cannot inflate the span and
        # block a real merge.
        reps = []
        for k, ms in group:
            reps.append((k, ms,
                         min(m["_ends"][0][1] for m in ms),
                         min(m["_ends"][1][1] for m in ms)))
        n = len(reps)
        parent = list(range(n))

        def find(x):
            while parent[x] != x:
                parent[x] = parent[parent[x]]
                x = parent[x]
            return x

        for i in range(n):
            for j in range(i + 1, n):
                if abs(reps[i][2] - reps[j][2]) <= max_spread and \
                   abs(reps[i][3] - reps[j][3]) <= max_spread:
                    parent[find(i)] = find(j)

        linked = {}
        for i in range(n):
            linked.setdefault(find(i), []).append(i)

        for idxs in linked.values():
            members = [m for i in idxs for m in reps[i][1]]
            key = reps[idxs[0]][0]
            out[key] = members
            if len(idxs) > 1:
                pa = [m["_ends"][0][1] for m in members]
                pb = [m["_ends"][1][1] for m in members]
                sys.stderr.write(
                    f"  arm-pair merge: {arms[0]}::{arms[1]}  "
                    f"{len(idxs)} clusters -> 1 event, {len(members)} junction(s), "
                    f"breakpoint spread {max(pa)-min(pa):,} / {max(pb)-min(pb):,} bp\n")
    return out


def ig_aware_union(clusters, ig_partner_tol, dispersed):
    """Second pass over positional clusters: collapse partner::anchor translocations
    whose anchor-side breakpoints are scattered across a dispersed anchor (Ig
    locus or MYC).

    The anchor side is identified by is_dispersed_anchor (the anchor table).
    Eligible clusters are those with exactly one anchor end. They are grouped by
    (Ig-side chromosome, partner chromosome) and then single-linkage clustered on
    the *partner* breakpoint position: two clusters merge if their partner
    positions are within --ig-partner-tol bp. Partner gene name is NOT used, so
    off-panel/unnamed partners (e.g. OFF_PANEL::MYC, IGH_locus::OFF_PANEL) still
    collapse on position. The Ig-side coordinate is ignored entirely. Clusters
    that are not partner::Ig (both Ig, or neither) are left exactly as the
    positional pass produced them.

    Returns a new clusters-style dict (values are member lists)."""
    cluster_list = list(clusters.values())
    n = len(cluster_list)
    parent = list(range(n))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(x, y):
        parent[find(x)] = find(y)

    tol = max(1, ig_partner_tol)

    # Collect eligible clusters with their partner anchor (ig_chrom, partner_chrom, partner_pos).
    groups = {}
    for ci, members in enumerate(cluster_list):
        rep = max(members, key=_rep_key)
        (ca, pa, ga, _), (cb, pb, gb, _) = rep["_ends"]
        a_ig, b_ig = (is_dispersed_anchor(ga, dispersed),
                      is_dispersed_anchor(gb, dispersed))
        if a_ig == b_ig:                       # both Ig or neither -> leave alone
            continue
        if a_ig:
            ig_c, partner_c, partner_p = ca, cb, pb
        else:
            ig_c, partner_c, partner_p = cb, ca, pa
        groups.setdefault((ig_c, partner_c), []).append((partner_p, ci))

    # Single-linkage on partner position within each (ig_chrom, partner_chrom) group.
    for members in groups.values():
        members.sort()
        for k in range(1, len(members)):
            if members[k][0] - members[k - 1][0] <= tol:
                union(members[k][1], members[k - 1][1])

    merged = {}
    for ci in range(n):
        merged.setdefault(find(ci), []).extend(cluster_list[ci])
    return merged


def exchange_clusters(tra_rows, max_dist, ig_partner_tol, event_max_spread,
                      dispersed):
    """The clusters of translocation rows that are one exchange: junctions
    paired by position, then the two other rules of the merge (an anchor
    with dispersed breakpoints collapsed on the partner side; the same two
    chromosome arms within the spread). Every row carries _ends
    (canonical_ends). This script writes its merged rows from these
    clusters and bin/junction_ids.py the column exchange_id, so the two
    cannot differ."""
    clusters = cluster_tra(tra_rows, max_dist)
    clusters = ig_aware_union(clusters, ig_partner_tol, dispersed)
    return arm_pair_union(clusters, event_max_spread)


def check_exchange_ids(clusters, columns, stem):
    """Where the table says which rows are one exchange, the clusters must
    be those: one id per cluster, no id in two clusters. Stops the step
    otherwise: the table and the merged rows would describe two
    groupings."""
    if "exchange_id" not in columns:
        return
    seen = set()
    for members in clusters.values():
        ids = {(m.get("exchange_id") or "").strip() for m in members}
        one = next(iter(ids)) if len(ids) == 1 else ""
        if not one or one in seen:
            sys.stderr.write(
                f"ERROR: [{stem}] the column exchange_id does not agree with "
                f"the clusters of this step: rows "
                f"{', '.join(m.get('sv_id', '?') for m in members)} carry "
                f"{', '.join(sorted(ids)) or 'no id'}"
                f"{' (an id of another cluster)' if one in seen else ''}. The "
                f"table and this step must be run with the same rules, "
                f"anchors and spread.\n")
            sys.exit(1)
        seen.add(one)


def process_file(path, outdir, max_dist, keep_all_sv, ig_partner_tol,
                 event_max_spread=100000, dispersed=frozenset(),
                 complete=False):
    stem = os.path.basename(path)
    # default: translocations-only file; --keep-all-sv: full table w/ TRA merged
    suffix = ".sv_tra_merged.tsv" if keep_all_sv else ".translocations.tsv"
    base = stem
    for s_ in (".leukemia_annotated.tsv", "_leukemia_annotated.tsv", ".tsv"):
        if base.endswith(s_):
            base = base[: -len(s_)]
            break
    out_name = base + suffix
    os.makedirs(outdir, exist_ok=True)
    out_path = os.path.join(outdir, out_name)

    # Lines beginning with # at the head of the table (the statements a
    # step before this one wrote about its columns) are carried to the head
    # of the merged table, which holds the same columns. A table without
    # such lines is read as it always was.
    with open(path, newline="") as fh:
        notes = []
        while True:
            at = fh.tell()
            line = fh.readline()
            if not line.startswith("#"):
                fh.seek(at)
                break
            notes.append(line)
        reader = csv.DictReader(fh, delimiter="\t")
        in_cols = [c for c in (reader.fieldnames or []) if c not in NOT_CARRIED]
        rows = [{c: v for c, v in r.items() if c not in NOT_CARRIED}
                for r in reader]

    added = ("n_merged", "merged_sv_ids") + (("support_representative",) if complete else ())
    out_cols = in_cols + [c for c in added if c not in in_cols]

    # Index TRA rows; precompute canonical ends.
    tra_idx = []
    for i, r in enumerate(rows):
        if (r.get("sv_type") or "").strip() == "TRA":
            r["_ends"] = canonical_ends(r)
            tra_idx.append(i)

    tra_rows = [rows[i] for i in tra_idx]
    clusters = exchange_clusters(tra_rows, max_dist, ig_partner_tol,
                                 event_max_spread, dispersed)
    check_exchange_ids(clusters, in_cols, stem)

    # Map each TRA row's original position -> its cluster's representative output,
    # emitted once at the earliest member position.
    pos_of = {id(r): tra_idx[k] for k, r in enumerate(tra_rows)}
    merged_by_first = {}
    member_first = {}
    for members in clusters.values():
        first_pos = min(pos_of[id(m)] for m in members)
        merged = (complete_row(members, in_cols) if complete
                  else merge_cluster(members))
        if complete and "junction_id" in in_cols:
            merged["junction_id"] = ",".join(sorted(
                {(m.get("junction_id") or "").strip() for m in members} - {""}))
        merged_by_first[first_pos] = merged
        for m in members:
            member_first[pos_of[id(m)]] = first_pos

    out_rows = []
    n_tra_in = len(tra_rows)
    for i, r in enumerate(rows):
        if (r.get("sv_type") or "").strip() == "TRA":
            if member_first.get(i) == i:        # representative emission point
                out_rows.append(merged_by_first[i])
            # else: a non-first cluster member -> skip
        elif keep_all_sv:
            rr = {k: r.get(k, "") for k in in_cols}
            rr["n_merged"] = "1"
            rr["merged_sv_ids"] = r.get("sv_id", "")
            if complete:
                rr["support_representative"] = r.get("support_reads", "")
            out_rows.append(rr)
        # else: non-TRA rows are dropped (translocations-only output)

    with open(out_path, "w", newline="") as out:
        out.writelines(notes)
        w = csv.DictWriter(out, fieldnames=out_cols, delimiter="\t",
                           extrasaction="ignore", restval="", lineterminator="\n")
        w.writeheader()
        for rr in out_rows:
            w.writerow(rr)

    n_tra_out = sum(1 for rr in out_rows if rr.get("sv_type") == "TRA")
    scope = "full SV table" if keep_all_sv else "translocations only"
    sys.stderr.write(
        f"[{stem}] TRA {n_tra_in} -> {n_tra_out} merged; "
        f"{len(out_rows)} rows written ({scope}); {out_path}\n"
    )
    return out_path


def build_parser():
    """The options. bin/junction_ids.py reads the defaults of the spread
    and of the partner tolerance from here, so that it runs with the values
    this script runs with."""
    ap = argparse.ArgumentParser(description="Unite near-identical translocation calls in leukemia_annotated.tsv.")
    ap.add_argument("-i", "--input", required=True, nargs="+", help="One or more *.leukemia_annotated.tsv files.")
    ap.add_argument("-o", "--outdir", default=None, help="Output dir (default: alongside each input).")
    ap.add_argument("--max-dist", type=int, default=None, help="Max bp between breakpoints to unite non-Ig pairs (default 100). Not given with --rules.")
    ap.add_argument("--rules", default=None,
                    help="The evidence rules (assets/al_evidence_rules.tsv). "
                         "With it the distance within which two junctions are "
                         "paired is the row exchange_pairing_bp of the table.")
    ap.add_argument("--event-max-spread", type=int, default=100000,
                    help="Collapse junctions joining the same two chromosome "
                         "arms into one event when their breakpoints span no "
                         "more than this on both sides [100000]. LINX's "
                         "shared-arms rule with the 100 kb bound from Malhotra "
                         "et al., Genome Res 2013. Set to 0 to disable.")
    ap.add_argument("--ig-partner-tol", type=int, default=2000,
                    help="bp tolerance on the partner side when collapsing partner::anchor "
                         "translocations across a dispersed anchor (default 2000).")
    ap.add_argument("--anchors", default=None,
                    help="The anchor table. Its rows with dispersed_breakpoints = yes "
                         "are the anchors collapsed on the partner side. Without "
                         "it no anchor is treated as dispersed.")
    ap.add_argument("--keep-all-sv", action="store_true", help="Keep all SV types in output (TRA merged, others passthrough). Default: translocations only.")
    ap.add_argument("--complete-rows", action="store_true",
                    help="Write every column of the input table in the merged rows, "
                         "and the column support_representative (see the head of "
                         "this file). Without it the rows hold the named columns "
                         "only, as they always did.")
    ap.add_argument("--orientation-columns", default=None,
                    help="The table of the columns for each caller's own "
                         "orientation (assets/caller_orientation_columns.tsv). "
                         "With --complete-rows the cells of those columns are "
                         "turned with a row that is turned. Without it no "
                         "such column is known.")
    return ap


def main():
    ap = build_parser()
    args = ap.parse_args()
    if args.rules:
        if args.max_dist is not None:
            ap.error("--max-dist is not given with --rules: the distance is "
                     "the row exchange_pairing_bp of the rules")
        try:
            max_dist = evidence_rules.load(args.rules)["exchange_pairing_bp"]
        except evidence_rules.RulesError as exc:
            sys.stderr.write(f"ERROR: {exc}\n")
            sys.exit(1)
    else:
        max_dist = 100 if args.max_dist is None else args.max_dist
    dispersed = load_dispersed_anchors(args.anchors)
    SIGN_COLUMNS[:] = load_sign_columns(args.orientation_columns)
    for path in args.input:
        if not os.path.isfile(path):
            sys.stderr.write(f"ERROR: not found: {path}\n"); sys.exit(1)
        outdir = args.outdir or os.path.dirname(os.path.abspath(path))
        process_file(path, outdir, max_dist, args.keep_all_sv, args.ig_partner_tol,
                     event_max_spread=args.event_max_spread, dispersed=dispersed,
                     complete=args.complete_rows)


if __name__ == "__main__":
    main()
