#!/usr/bin/env python3
"""
pgx_depth_facts.py

Depth facts for the allele classes of the pending table that are marked for
them (columns depth_facts and compare_with of the table of pending allele
classes). An allele class that is a change of copy number has no caller on
this assay and no baseline to be read against: no panel of normals exists.
What the pipeline already measured at the interval of its entry stood in
four tables that did not know of each other. This step puts it side by side
and calls nothing.

  <id>.pgx_depth_facts.tsv
      One row per fact, for every marked class that the pharmacogenomic table
      of the sample holds:
        - first, every deletion of the structural table that takes in the
          whole interval of the entry, with its molecules and its callers.
          The structural table counts molecules only behind the junctions
          that the report names, so they are counted here, by the same
          functions and with the same rules, the two strands of a molecule
          once
        - mean depth of the interval of the entry over the mean depth of the
          pharmacogenomic sub-panel of the sample, and over that of the
          entry named in compare_with; the same two ratios in each run-mate
        - mean depth of the interval on the alignment the calls are made on,
          in the sample and in each run-mate, with the statement that reads
          of a region can lie on alternate contigs of that reference
        - the row of the gene-level table whose region reaches the interval
          (the window), and every row of the table of segments in it
        - every row of the structural table with an end in the window, with
          its reads, molecules and callers and, where that table has a row
          for it, the depth between its ends
        - what the selected hypothesis of the copy number fit holds at the
          interval, as the pharmacogenomic table states it
      Every row carries the same status. A fact that has no row reads
      "none"; a table that the sample does not have reads "not assessed".
      No cell is empty.

  <id>.pharmacogenomics.tsv
      The pharmacogenomic table, completed: one new column, which holds the
      facts in one line on the row of a marked allele class and "." on every
      other row, and two note lines. No other cell is changed; diplotype and
      phenotype of the class stay as they were.

  <id>.pgx_entry_deletions.tsv   (--out-entries)
      One row per entry of the pharmacogenomic table, marked or not: a
      sentence where junctions show a deletion of its whole interval, with
      the molecules of all such deletions, counted once each, and the number
      of their callers; else "none". An entry that lies as a whole inside a
      receptor locus of the panel (--receptor-loci) has a sentence of its
      own, since leukaemic cells rearrange these loci. The report shows the
      sentence with the entry. Its state, its class and its result stay as
      they are.

Run-mates are the other samples of the run on the same panel. They appear as
values only, numbered in the order of their file names, which is the order of
the sample ids.

Nothing here names a gene, a sample or a coordinate: the classes come from
the pending table, the intervals from the panel's file of gene intervals,
and every column name and wording from the wording table
(assets/pgx_depth_facts_columns.tsv).

  pgx_depth_facts.py --sample ID --table ID.pharmacogenomics.tsv \\
      --pending-table PENDING.tsv --wording WORDING.tsv --genes-bed GENES.bed \\
      --gene-depth ID.pgx_gene_depth.tsv --subpanel-depth ID.pgx_subpanel_depth.tsv \\
      --call-gene-depth ID.pgx_gene_depth_calls.tsv \\
      --run-gene-depth ... --run-subpanel-depth ... --run-call-gene-depth ... \\
      [--gene-table ID.gene_cnv.tsv] [--segments ID.gene_cnv_segments.tsv] \\
      [--junctions ID.annotated.tsv] [--junction-depth ID.sv_depth_support.tsv] \\
      [--bam ID.bam --rules RULES.tsv [--reads-from FOLDER ...] [--threads N]] \\
      --depth-source TEXT --call-depth-source TEXT \\
      --out-table OUT/ID.pharmacogenomics.tsv --out-facts ID.pgx_depth_facts.tsv \\
      [--out-entries ID.pgx_entry_deletions.tsv \\
       --receptor-loci LOCI.tsv --panel-genes-bed PANEL_GENES.bed]
"""
from __future__ import annotations

import argparse
import hashlib
import sys
from pathlib import Path

import copy_number_tables as cnt
import count_junction_molecules as counting
import evidence_rules
import strand_pairs

__version__ = "0.4.0"

WORDING_TABLE = ["kind", "key", "value", "description"]
KINDS = ("column", "entry_column", "cell", "fact", "wording", "quote", "note")
COLUMN_HANDLES = ["sample", "entry", "allele_class", "fact", "of", "value", "detail", "status"]
ENTRY_HANDLES = ["entry", "whole_deletion", "deletions"]
FACT_HANDLES = ["whole_deletion", "depth_over_subpanel", "depth_over_compared", "depth_on_call_alignment", "gene_level_region",
                "gene_level_segment", "junction", "copy_state"]
DELETION = "DEL"        # the class of a row of the structural table, as counting.row_class names it
QUOTE_HANDLES = ["region", "segment", "junction", "copy_state_value", "copy_state_detail"]
CELL_HANDLE = "table_cell"
# The pending table: its columns, and the values that the two driving columns take.
PENDING_COLUMNS = ["entry", "allele_class", "depth_facts", "compare_with"]
LOCUS_COLUMNS = ["entry", "locus"]     # the table of the receptor loci
MARKED, NOT_MARKED = "yes", "no"
NO_ENTRY = ("not applicable", ".", "")
TABLE_COLUMNS = ["sample", "entry", "allele_class"]
REGION_COLUMNS = ["region", "chrom", "start", "end", "call"]
JUNCTION_COLUMNS = ["sv_id", "sv_type", "chrom_a", "pos_a", "chrom_b", "pos_b"]
JUNCTION_DEPTH_COLUMNS = ["sv_id", "start", "end", "depth_inside_over_beside",
                          "run_mate_depth_inside_over_beside", "segments_at_both_edges"]


def die(msg: str) -> None:
    cnt.die(f"depth facts: {msg}")


# ---------------------------------------------------------------------------
# the wording table
# ---------------------------------------------------------------------------
class Words:
    """The wording table: columns, the cell, facts, wordings, quoted columns and note lines."""

    def __init__(self, path):
        self.path = Path(path)
        self.held = {kind: {} for kind in KINDS}
        with open(path) as fh:
            rows = [ln.rstrip("\n").split("\t") for ln in fh if ln.strip() and not ln.startswith("#")]
        if not rows or rows[0] != WORDING_TABLE:
            die(f"{path}: the header must be {' '.join(WORDING_TABLE)}")
        for r in rows[1:]:
            if len(r) != len(WORDING_TABLE):
                die(f"{path}: row '{r[1] if len(r) > 1 else r[0]}' has {len(r)} cells, not {len(WORDING_TABLE)}")
            kind, key, value, description = r
            if kind not in KINDS:
                die(f"{path}: '{key}' has kind '{kind}', not one of {', '.join(KINDS)}")
            if not value.strip() or not description.strip():
                die(f"{path}: '{key}' needs a value and a description")
            if key in self.held[kind]:
                die(f"{path}: {kind} '{key}' is listed twice")
            self.held[kind][key] = value
        for kind, handles in (("column", COLUMN_HANDLES), ("entry_column", ENTRY_HANDLES), ("fact", FACT_HANDLES), ("quote", QUOTE_HANDLES),
                              ("cell", [CELL_HANDLE])):
            if sorted(self.held[kind]) != sorted(handles):
                die(f"{path}: the rows of kind {kind} must be those this script fills ({', '.join(handles)}); "
                    f"it lists {', '.join(self.held[kind])}")
        if list(self.held["column"]) != COLUMN_HANDLES:
            die(f"{path}: the columns must stand in the order {', '.join(COLUMN_HANDLES)}")

    def md5(self) -> str:
        return hashlib.md5(self.path.read_bytes()).hexdigest()[:8]

    def columns(self) -> list:
        return [self.held["column"][h] for h in COLUMN_HANDLES]

    def column(self, handle) -> str:
        return self.held["column"][handle]

    def entry_columns(self) -> list:
        return [self.held["entry_column"][h] for h in ENTRY_HANDLES]

    def cell_column(self) -> str:
        return self.held["cell"][CELL_HANDLE]

    def fact(self, handle) -> str:
        return self.held["fact"][handle]

    def quoted(self, handle) -> list:
        return [c.strip() for c in self.held["quote"][handle].split(",") if c.strip()]

    def _text(self, kind, key, values) -> str:
        if key not in self.held[kind]:
            die(f"{self.path}: no {kind} '{key}'")
        try:
            return self.held[kind][key].format(**values)
        except (KeyError, IndexError) as e:
            die(f"{self.path}: {kind} '{key}' names {e}, which the script does not fill")

    def w(self, key, **values) -> str:
        return self._text("wording", key, values)

    def note(self, key, **values) -> str:
        return self._text("note", key, values)


# ---------------------------------------------------------------------------
# readers
# ---------------------------------------------------------------------------
def read_lines(path):
    """A table as its note lines, its header and its rows of cells."""
    notes, body = [], []
    with open(path) as fh:
        for line in fh:
            line = line.rstrip("\n")
            if line.startswith("#") and not body:
                notes.append(line)
            elif line.strip():
                body.append(line.split("\t"))
    if not body:
        die(f"{path}: no header")
    header, rows = body[0], body[1:]
    for r in rows:
        if len(r) != len(header):
            die(f"{path}: a row with {len(r)} cells under {len(header)} columns")
    return notes, header, rows


def read_rows(path, needed, what) -> list:
    """Rows of a table as dictionaries; stops when a needed column is absent."""
    with open(path) as fh:
        lines = [ln.rstrip("\n").split("\t") for ln in fh if ln.strip() and not ln.startswith("#")]
    if not lines:
        die(f"{path}: no header")
    missing = [c for c in needed if c not in lines[0]]
    if missing:
        die(f"{path}: not {what}; no column {', '.join(missing)}")
    return [dict(zip(lines[0], cells)) for cells in lines[1:]]


def mean_depths(path):
    """Entry -> mean depth, and the mean over all lines, of a table of depth summed per interval
    (chromosome, start, end, names, sum): the measure of the pharmacogenomic table."""
    by_name, total, length = {}, 0.0, 0
    with open(path) as fh:
        for ln in fh:
            if not ln.strip() or ln.startswith("#"):
                continue
            c = ln.rstrip("\n").split("\t")
            try:
                span, depth_sum = int(c[2]) - int(c[1]), float(c[-1])
            except (IndexError, ValueError):
                die(f"{path}: not a table of depth summed per interval: {ln.strip()[:60]}")
            total += depth_sum
            length += span
            for name in (c[3].split(",") if len(c) > 4 else []):
                s, n = by_name.get(name, (0.0, 0))
                by_name[name] = (s + depth_sum, n + span)
    if not length:
        die(f"{path}: no interval")
    return {k: s / n for k, (s, n) in by_name.items() if n}, total / length


class Depths:
    """The three depth tables of one sample."""

    def __init__(self, gene, subpanel, call):
        self.gene, _ = mean_depths(gene)
        _, self.subpanel = mean_depths(subpanel)
        self.call, _ = mean_depths(call)


def run_mates(sample, own, run, what) -> dict:
    """The tables of the other samples of the run, by sample: every file of the run but the sample's
    own. A file of the run is named as the sample's own is, with another sample in its place."""
    own = Path(own)
    if not own.name.startswith(sample):
        die(f"{what}: the sample's own table {own.name} does not begin with the sample")
    suffix = own.name[len(sample):]
    mates = {}
    for path in map(Path, run):
        if path.name == own.name:
            continue
        if not path.name.endswith(suffix) or len(path.name) == len(suffix):
            die(f"{what}: {path.name} is not named as the sample's own table ({suffix})")
        mate = path.name[:-len(suffix)]
        if mate in mates:
            die(f"{what}: two tables of one run-mate")
        mates[mate] = path
    return mates


def read_intervals(path) -> dict:
    """Entry -> its interval in a file of gene intervals (chromosome, start, end, name)."""
    found = {}
    with open(path) as fh:
        for ln in fh:
            if not ln.strip() or ln.startswith(("#", "track", "browser")):
                continue
            c = ln.rstrip("\n").split("\t")
            try:
                chrom, start, end, name = c[0], int(c[1]), int(c[2]), c[3]
            except (IndexError, ValueError):
                die(f"{path}: not a file of named intervals: {ln.strip()[:60]}")
            found.setdefault(name, []).append((chrom, start, end))
    return found


def receptor_loci(table, genes_bed) -> list:
    """[(chromosome, start, end, its name in a sentence)]: the receptor loci of the panel, each with
    its interval in the gene model of the panel."""
    intervals, out = read_intervals(genes_bed), []
    for row in read_rows(table, LOCUS_COLUMNS, "a table of receptor loci"):
        if not intervals.get(row["entry"]) or not row["locus"].strip():
            die(f"{table}: '{row['entry']}' needs a name for the sentence and an interval in {genes_bed}")
        out += [(chrom, start, end, row["locus"]) for chrom, start, end in intervals[row["entry"]]]
    return out


def overlap(a_start, a_end, b_start, b_end) -> int:
    return max(0, min(a_end, b_end) - max(a_start, b_start))


def whole(text, path, what) -> int:
    try:
        return int(float(text))
    except ValueError:
        die(f"{path}: {what} '{text}' is not a number")


# ---------------------------------------------------------------------------
# the facts of one class
# ---------------------------------------------------------------------------
class Facts:
    """The rows of one marked class, and the one-line form of them."""

    def __init__(self, words: Words, sample, entry, allele_class):
        self.words, self.sample, self.entry, self.allele_class = words, sample, entry, allele_class
        self.rows = []

    def add(self, fact, of, value, detail=None) -> None:
        w = self.words
        self.rows.append({w.column("sample"): self.sample, w.column("entry"): self.entry,
                          w.column("allele_class"): self.allele_class, w.column("fact"): w.fact(fact),
                          w.column("of"): of, w.column("value"): value,
                          w.column("detail"): detail if detail is not None else value,
                          w.column("status"): w.w("status")})


def ratio(words, numerator, denominator, what):
    """A ratio to two places, or why there is none."""
    if not denominator:
        return words.w("not_assessed_zero_depth", what=what)
    return f"{numerator / denominator:.2f}"


class Molecules:
    """The molecules behind a deletion, from the alignment of the structural table."""

    def __init__(self, bam, rules_path, reads_from, threads):
        import pysam
        try:
            self.rules = evidence_rules.load(rules_path)
            if reads_from:
                self.max_gap = evidence_rules.needed(self.rules, "strand_pair_max_gap_s", rules_path)
                self.min_cover = evidence_rules.needed(self.rules, "strand_pair_min_cover_pct", rules_path)
        except evidence_rules.RulesError as exc:
            die(str(exc))
        self.bam = pysam.AlignmentFile(str(bam))
        if not self.bam.has_index():
            die(f"{bam}: no index")
        self.reads_from, self.threads = reads_from, threads
        self.pores, self.asked = {}, set()

    def aligned(self, chrom, deletions) -> dict:
        """The reads that show one of the deletions. deletions: [(low, high)]"""
        out = {}
        for low, high in deletions:
            counting.molecules(self.bam, chrom, low, chrom, high, self.rules["molecule_window_bp"],
                               self.rules["molecule_min_mapq"], DELETION, out)
        return out

    def look_up(self, names):
        """Reads the pores of the reads not asked for before. The sequencer's files are read whole each
        time, so the reads of every deletion are asked for together first."""
        new = set(names) - self.asked
        if new:
            self.pores.update(strand_pairs.read_pores(self.reads_from, new, self.threads))
            self.asked |= new

    def count(self, chrom, deletions):
        """(molecules, how they were counted) of one deletion or of several together: a molecule
        that shows two of them counts once."""
        aligned = self.aligned(chrom, deletions)
        self.look_up(aligned)
        pores = {name: self.pores[name] for name in aligned if name in self.pores}
        pairs = strand_pairs.strand_pairs(aligned, pores, self.max_gap, self.min_cover) if pores else []
        return len(aligned) - len(pairs), strand_pairs.counted_from(len(aligned), len(pairs))


def whole_deletions(words, facts, interval, bed_name, junctions, molecules, tolerance) -> dict:
    """The rows of the deletions that take in the whole interval of the entry: one per deletion, however many
    rows of the structural table describe it. Returns a part of the one-line form."""
    w, entry = words, facts.entry
    own = w.w("of_sample")

    def one(text, detail=None):
        facts.add("whole_deletion", own, text, detail)
        return {"whole_deletion": text}

    if interval is None:
        return one(w.w("not_assessed_no_interval", entry=entry, bed=bed_name))
    if junctions is None:
        return one(w.w("not_assessed_no_junctions"))
    chrom, start, end = interval
    deletions = deletions_of(interval, junctions, tolerance)
    if not deletions:
        return one(w.w("none"), w.w("none_whole_deletion", entry=entry, chrom=chrom, start=start, end=end))
    said = []
    for low, high, rows in deletions:
        callers = ", ".join(callers_of(rows)) or w.w("no_value")
        number, how = number_of(w, molecules, chrom, [(low, high)])
        text = w.w("value_whole_deletion", chrom=chrom, start=low, end=high, molecules=number, callers=callers)
        facts.add("whole_deletion", own, text,
                  w.w("detail_whole_deletion", span=high - low, entry=entry, chrom=chrom, start=start, end=end,
                      counted=how, ids=", ".join(j["sv_id"] for j in rows)))
        said.append(text)
    return {"whole_deletion": w.w("list_separator").join(said)}


def deletions_of(interval, junctions, tolerance) -> list:
    """[(low, high, its rows)]: the deletions of the structural table that take in a whole interval."""
    chrom, start, end = interval
    held = []
    for j in junctions:
        if j["chrom_a"] != chrom or j["chrom_b"] != chrom or counting.row_class(j) != DELETION:
            continue
        low, high = sorted((whole(j["pos_a"], "structural table", "pos_a"),
                            whole(j["pos_b"], "structural table", "pos_b")))
        if low <= start and high >= end:
            held.append((low, high, j))
    held.sort(key=lambda h: (h[0], h[1], h[2]["sv_id"]))
    deletions = []
    for low, high, j in held:
        same = next((d for d in deletions if abs(d[0] - low) <= tolerance and abs(d[1] - high) <= tolerance), None)
        if same is None:
            deletions.append((low, high, [j]))
        else:
            same[2].append(j)
    return deletions


def callers_of(rows) -> list:
    """The callers of the rows of one deletion or of several, in the order of the pipeline."""
    named = {c.strip() for j in rows for c in ((j.get("junction_callers") or "").strip() or
                                               (j.get("callers") or "")).split(",") if c.strip()}
    order = {c: n for n, c in enumerate(counting.CALLER_ORDER)}
    return sorted(named, key=lambda c: (order.get(c, len(order)), c))


def number_of(w, molecules, chrom, deletions):
    """(the number of molecules in words, how they were counted)"""
    if molecules is None:
        return w.w("molecules_not_counted"), w.w("molecules_no_alignment")
    n, how = molecules.count(chrom, deletions)
    return (w.w("molecules_one", n=n) if n == 1 else w.w("molecules_many", n=n)), how


def entry_deletion(w, entry, interval, junctions, molecules, tolerance, marked, loci=()) -> dict:
    """The row of one entry in the table of --out-entries. marked: the entry has a class that depth
    decides, so that no genotype of it is given. loci: the receptor loci of the panel."""
    names = w.entry_columns()
    if interval is None or junctions is None:
        return dict(zip(names, (entry, w.w("entry_not_assessed"), w.w("entry_not_assessed"))))
    deletions = deletions_of(interval, junctions, tolerance)
    if not deletions:
        return dict(zip(names, (entry, w.w("none"), w.w("none"))))
    chrom = interval[0]
    number, _how = number_of(w, molecules, chrom, [(low, high) for low, high, _rows in deletions])
    n = len(callers_of([j for _low, _high, rows in deletions for j in rows]))
    callers = w.w("callers_one", n=n) if n == 1 else w.w("callers_many", n=n)
    inside = next((name for of, start, end, name in loci if of == chrom and start <= interval[1] and interval[2] <= end), None)
    if inside:
        text = w.w("entry_deletion_in_locus", molecules=number, callers=callers, locus=inside)
    else:
        text = w.w("entry_deletion", molecules=number, callers=callers,
                   what=w.w("entry_deletion_marked") if marked else w.w("entry_deletion_other"))
    return dict(zip(names, (entry, text, w.w("list_separator").join(f"{chrom}:{low}-{high}" for low, high, _rows in deletions))))


def depth_facts(words, facts, own: Depths, mates: list, compared, sources) -> dict:
    """The depth rows. Returns the parts of the one-line form."""
    w, entry = words, facts.entry
    line = {}
    people = [(w.w("of_sample"), own)] + [(w.w("of_run_mate", n=n), d) for n, d in enumerate(mates, 1)]

    def rows(fact, value_of):
        values = []
        for of, depths in people:
            value, detail = value_of(depths)
            facts.add(fact, of, value, detail)
            values.append(value)
        if not mates:
            facts.add(fact, w.w("of_no_run_mate"), w.w("not_assessed_no_run_mate"))
        return values[0], (w.w("list_separator").join(values[1:]) if mates else w.w("not_assessed_no_run_mate"))

    def over_subpanel(d: Depths):
        if entry not in d.gene:
            return w.w("not_assessed_no_depth_of", entry=entry), None
        return (ratio(w, d.gene[entry], d.subpanel, w.w("sub_panel")),
                w.w("detail_depth_over_subpanel", entry=entry, depth=f"{d.gene[entry]:.1f}",
                    subpanel=f"{d.subpanel:.1f}", source=sources[0]))

    def over_compared(d: Depths):
        if compared is None:
            return w.w("not_assessed_no_compared"), None
        for name in (entry, compared):
            if name not in d.gene:
                return w.w("not_assessed_no_depth_of", entry=name), None
        return (ratio(w, d.gene[entry], d.gene[compared], compared),
                w.w("detail_depth_over_compared", entry=entry, depth=f"{d.gene[entry]:.1f}", compared=compared,
                    compared_depth=f"{d.gene[compared]:.1f}", source=sources[0]))

    def on_call_alignment(d: Depths):
        if entry not in d.call:
            return w.w("not_assessed_no_depth_of", entry=entry), None
        other = f"{d.gene[entry]:.1f}" if entry in d.gene else w.w("not_assessed_no_depth_of", entry=entry)
        return (f"{d.call[entry]:.1f}",
                w.w("detail_depth_on_call_alignment", entry=entry, depth=other, source=sources[1]))

    line["subpanel"], line["mates_subpanel"] = rows("depth_over_subpanel", over_subpanel)
    line["over_compared"], line["mates_compared"] = rows("depth_over_compared", over_compared)
    line["call_depth"], line["mates_call"] = rows("depth_on_call_alignment", on_call_alignment)
    line["compared"] = compared if compared is not None else w.w("no_compared_entry")
    return line


def cell(words, row, column) -> str:
    """A cell of another table: what it holds, or that the table has no such column or no value there."""
    if column not in row:
        return words.w("not_in_table")
    return (row[column] or "").strip() or words.w("no_value")


def quote(words, row, columns) -> str:
    return words.w("quote_separator").join(f"{c}={cell(words, row, c)}" for c in columns)


def window_facts(words, facts, interval, bed_name, tables) -> dict:
    """The rows of the gene-level region, its segments and the junctions. Returns parts of the one-line form."""
    w, entry = words, facts.entry
    own = w.w("of_sample")
    line = {}
    if interval is None:
        reason = w.w("not_assessed_no_interval", entry=entry, bed=bed_name)
        for fact in ("gene_level_region", "gene_level_segment", "junction"):
            facts.add(fact, own, reason)
        return {"region": reason, "segments": reason, "junctions": reason}
    chrom, start, end = interval
    length = end - start
    window = (chrom, start, end, None)
    window_text = w.w("window_interval", chrom=chrom, start=start, end=end)

    # the gene-level region that reaches the interval
    regions = None
    if tables["gene"] is None:
        line["region"] = w.w("not_assessed_no_gene_table")
        facts.add("gene_level_region", own, line["region"])
    else:
        regions = [r for r in tables["gene"]
                   if r["chrom"] == chrom and overlap(whole(r["start"], "gene-level table", "start"),
                                                      whole(r["end"], "gene-level table", "end"), start, end)]
        for r in regions:
            facts.add("gene_level_region", own, w.w("value_region", call=r["call"]),
                      w.w("detail_region", region=r["region"], chrom=r["chrom"], start=r["start"], end=r["end"],
                          quoted=quote(w, r, w.quoted("region"))))
        if regions:
            first = regions[0]
            window = (chrom, min(int(float(r["start"])) for r in regions),
                      max(int(float(r["end"])) for r in regions), [r["region"] for r in regions])
            window_text = w.w("window_region", region=w.w("list_separator").join(window[3]), chrom=chrom,
                              start=window[1], end=window[2]) if len(regions) > 1 else \
                w.w("window_region", region=first["region"], chrom=chrom, start=first["start"], end=first["end"])
            line["region"] = w.w("list_separator").join(r["call"] for r in regions)
        else:
            line["region"] = w.w("none")
            facts.add("gene_level_region", own, w.w("none"), w.w("none_in_window", window=window_text))
    nothing = w.w("none_in_window", window=window_text)

    # the segments of the window
    if tables["segments"] is None:
        line["segments"] = w.w("not_assessed_no_segments")
        facts.add("gene_level_segment", own, line["segments"])
    else:
        def in_window(s) -> bool:
            if s["chrom"] != chrom:
                return False
            if window[3] is not None:
                return s["region"] in window[3]
            return bool(overlap(whole(s["start"], "table of segments", "start"),
                                whole(s["end"], "table of segments", "end"), start, end))
        held = sorted((s for s in tables["segments"] if in_window(s)),
                      key=lambda s: (int(float(s["start"])), int(float(s["end"]))))
        for s in held:
            covered = overlap(int(float(s["start"])), int(float(s["end"])), start, end)
            facts.add("gene_level_segment", own,
                      w.w("value_segment", call=s["call"], chrom=s["chrom"], start=s["start"], end=s["end"]),
                      w.w("detail_segment", region=s["region"], covered=covered, length=length, entry=entry,
                          quoted=quote(w, s, w.quoted("segment"))))
        if not held:
            facts.add("gene_level_segment", own, w.w("none"), nothing)
        line["segments"] = str(len(held))

    # the junctions with an end in the window
    if tables["junctions"] is None:
        line["junctions"] = w.w("not_assessed_no_junctions")
        facts.add("junction", own, line["junctions"])
    else:
        depth_of = {}
        for d in tables["junction_depth"] or []:
            depth_of[(d["sv_id"], d["start"], d["end"])] = d
        held = []
        for j in tables["junctions"]:
            pos_a = whole(j["pos_a"], "structural table", "pos_a")
            pos_b = whole(j["pos_b"], "structural table", "pos_b")
            inside = [c == window[0] and window[1] <= p <= window[2]
                      for c, p in ((j["chrom_a"], pos_a), (j["chrom_b"], pos_b))]
            if any(inside):
                # in the order of the end that lies in the window (the lower one where both do)
                at = min(p for p, is_in in zip((pos_a, pos_b), inside) if is_in)
                held.append((at, min(pos_a, pos_b), max(pos_a, pos_b), j["sv_id"], j, pos_a, pos_b))
        held.sort(key=lambda h: h[:4])
        for _at, low, high, sv_id, j, pos_a, pos_b in held:
            callers = (j.get("junction_callers") or "").strip() or cell(w, j, "callers")
            if j["chrom_a"] == j["chrom_b"]:
                value = w.w("value_junction_one", sv_id=sv_id, sv_type=j["sv_type"], chrom=j["chrom_a"],
                            start=low, end=high)
                span = w.w("junction_span", span=high - low)
                covers = w.w("junction_covers", covered=overlap(low, high, start, end) if j["chrom_a"] == chrom
                             else 0, length=length, entry=entry)
            else:
                value = w.w("value_junction_two", sv_id=sv_id, sv_type=j["sv_type"], chrom_a=j["chrom_a"],
                            pos_a=pos_a, chrom_b=j["chrom_b"], pos_b=pos_b)
                span = w.w("junction_no_span")
                covers = w.w("junction_covers_not_applicable", entry=entry)
            d = depth_of.get((sv_id, str(low), str(high)))
            if tables["junction_depth"] is None:
                depth = w.w("junction_depth_no_table")
            elif d is None:
                depth = w.w("junction_no_depth")
            else:
                depth = w.w("junction_depth", own=d["depth_inside_over_beside"],
                            mates=d["run_mate_depth_inside_over_beside"], segments=d["segments_at_both_edges"])
            facts.add("junction", own, value,
                      w.w("detail_junction", span=span, covers=covers, reads=cell(w, j, "support_reads"),
                          molecules=cell(w, j, "support_molecules"), callers=callers,
                          default_view=cell(w, j, "default_view"), depth=depth,
                          quoted=quote(w, j, w.quoted("junction"))))
        if not held:
            facts.add("junction", own, w.w("none"), nothing)
        line["junctions"] = str(len(held))
    return line


def copy_state_fact(words, facts, row) -> dict:
    """The copy state at the interval, as the row of the class in the pharmacogenomic table states it."""
    w = words
    cells = []
    for handle in ("copy_state_value", "copy_state_detail"):
        names = w.quoted(handle)
        if len(names) != 1:
            die(f"{w.path}: quote '{handle}' must name one column")
        cells.append(row[names[0]] if names[0] in row else w.w("not_assessed_no_copy_state"))
    facts.add("copy_state", w.w("of_sample"), cells[0], cells[1])
    return {"copy_state": cells[0]}


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------
def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sample", required=True)
    ap.add_argument("--table", required=True, type=Path, help="The pharmacogenomic table of the sample.")
    ap.add_argument("--pending-table", required=True, type=Path)
    ap.add_argument("--wording", required=True, type=Path, help="Column names and wording of this step.")
    ap.add_argument("--genes-bed", required=True, type=Path,
                    help="Intervals of the entries on the reference of the depth, the gene-level and the "
                         "structural tables.")
    ap.add_argument("--gene-depth", required=True, type=Path, help="Depth per entry: the sample's own table.")
    ap.add_argument("--subpanel-depth", required=True, type=Path)
    ap.add_argument("--call-gene-depth", required=True, type=Path,
                    help="Depth per entry on the alignment the calls are made on.")
    ap.add_argument("--run-gene-depth", nargs="*", default=[], type=Path,
                    help="The same table of every sample of the run; the sample's own may be among them.")
    ap.add_argument("--run-subpanel-depth", nargs="*", default=[], type=Path)
    ap.add_argument("--run-call-gene-depth", nargs="*", default=[], type=Path)
    ap.add_argument("--gene-table", type=Path, help="Gene-level table of regions of the sample.")
    ap.add_argument("--segments", type=Path, help="Table of segments of the gene-level step.")
    ap.add_argument("--junctions", type=Path, help="Structural table of the sample.")
    ap.add_argument("--junction-depth", type=Path, help="Table of depth beside junctions.")
    ap.add_argument("--bam", type=Path, help="Alignment of the structural table: the molecules behind a deletion "
                                             "of the whole interval are counted in it.")
    ap.add_argument("--rules", type=Path, help="The evidence rules of the panel; needed with --bam.")
    ap.add_argument("--reads-from", nargs="*", default=[], type=Path,
                    help="Files, or folders of *.bam, that hold the same reads with the tags of the sequencer, to "
                         "tell the two strands of a molecule from two molecules.")
    ap.add_argument("--threads", type=int, default=1)
    ap.add_argument("--depth-source", required=True, help="What the depth tables were measured on.")
    ap.add_argument("--call-depth-source", required=True)
    ap.add_argument("--out-table", required=True, type=Path)
    ap.add_argument("--out-facts", required=True, type=Path)
    ap.add_argument("--out-entries", type=Path, help="The table of the deletions of whole entries.")
    ap.add_argument("--receptor-loci", type=Path, help="The receptor loci of the panel: their entries and their names in a sentence.")
    ap.add_argument("--panel-genes-bed", type=Path, help="The gene model of the panel, which holds the intervals of these entries; needed with "
                                                         "--receptor-loci.")
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = ap.parse_args()

    words = Words(args.wording)
    if args.out_table.resolve() == args.table.resolve():
        die(f"{args.out_table}: the completed table would be written over the table it is read from")

    # the pending table
    pending = read_rows(args.pending_table, PENDING_COLUMNS, "the table of pending allele classes")
    marked = {}
    for r in pending:
        if r["depth_facts"] not in (MARKED, NOT_MARKED):
            die(f"{args.pending_table}: depth_facts of {r['entry']} is '{r['depth_facts']}', not {MARKED} or "
                f"{NOT_MARKED}")
        if r["depth_facts"] == MARKED:
            marked[(r["entry"], r["allele_class"])] = None if r["compare_with"].strip() in NO_ENTRY \
                else r["compare_with"].strip()

    # the pharmacogenomic table
    notes, header, rows = read_lines(args.table)
    missing = [c for c in TABLE_COLUMNS + [words.w("cell_after")] if c not in header]
    if missing:
        die(f"{args.table}: not the pharmacogenomic table; no column {', '.join(missing)}")
    if words.cell_column() in header:
        die(f"{args.table}: the table holds the column {words.cell_column()} already; it was completed before")
    at = {c: header.index(c) for c in header}
    strangers = sorted({r[at["sample"]] for r in rows} - {args.sample})
    if strangers:
        die(f"{args.table}: rows of another sample than {args.sample}")

    # depth: the sample and its run-mates
    own = Depths(args.gene_depth, args.subpanel_depth, args.call_gene_depth)
    lists = [run_mates(args.sample, o, run, what) for o, run, what in (
        (args.gene_depth, args.run_gene_depth, "depth per entry"),
        (args.subpanel_depth, args.run_subpanel_depth, "depth of the sub-panel"),
        (args.call_gene_depth, args.run_call_gene_depth, "depth on the alignment of the calls"))]
    if not (set(lists[0]) == set(lists[1]) == set(lists[2])):
        die("the three depth tables of the run do not hold the same samples")
    mates = [Depths(lists[0][m], lists[1][m], lists[2][m]) for m in sorted(lists[0])]

    intervals = read_intervals(args.genes_bed)
    tables = {
        "gene": read_rows(args.gene_table, REGION_COLUMNS, "a gene-level table of regions")
        if args.gene_table else None,
        "segments": read_rows(args.segments, REGION_COLUMNS, "a table of segments of the gene-level step")
        if args.segments else None,
        "junctions": read_rows(args.junctions, JUNCTION_COLUMNS, "a structural table")
        if args.junctions else None,
        "junction_depth": read_rows(args.junction_depth, JUNCTION_DEPTH_COLUMNS,
                                    "a table of depth beside junctions") if args.junction_depth else None,
    }

    if (args.bam is None) != (args.rules is None):
        die("--bam and --rules are given together")
    if (args.receptor_loci is None) != (args.panel_genes_bed is None):
        die("--receptor-loci and --panel-genes-bed are given together")
    loci = receptor_loci(args.receptor_loci, args.panel_genes_bed) if args.receptor_loci else []
    molecules = Molecules(args.bam, args.rules, args.reads_from, args.threads) if args.bam else None
    tolerance = molecules.rules["junction_tolerance_bp"] if molecules else 0
    if molecules and tables["junctions"] is not None:
        asked = {cells[at["entry"]] for cells in rows} if args.out_entries else {entry for entry, _class in marked}
        molecules.look_up({name for entry in asked for of in intervals.get(entry, [])
                           for low, high, _rows in deletions_of(of, tables["junctions"], tolerance)
                           for name in molecules.aligned(of[0], [(low, high)])})

    fact_rows, new_cells, classes = [], [], 0
    for cells in rows:
        key = (cells[at["entry"]], cells[at["allele_class"]])
        if key not in marked:
            new_cells.append(words.w("cell_other"))
            continue
        classes += 1
        entry, compared = key[0], marked[key]
        facts = Facts(words, args.sample, entry, key[1])
        found = intervals.get(entry, [])
        if len(found) > 1:
            die(f"{args.genes_bed}: {entry} has {len(found)} intervals; the depth facts read one")
        line = whole_deletions(words, facts, found[0] if found else None, args.genes_bed.name,
                               tables["junctions"], molecules, tolerance)
        line.update(depth_facts(words, facts, own, mates, compared, (args.depth_source, args.call_depth_source)))
        line.update(window_facts(words, facts, found[0] if found else None, args.genes_bed.name, tables))
        line.update(copy_state_fact(words, facts, dict(zip(header, cells))))
        fact_rows.extend(facts.rows)
        new_cells.append(words.w("cell", file=args.out_facts.name, **line))

    # the table of depth facts
    step = words.note("head_step", script=Path(sys.argv[0]).name, version=__version__, table=args.wording.name,
                      md5=words.md5())
    fact_notes = [step,
                  words.note("head_what", pending=args.pending_table.name, status=words.w("status")),
                  words.note("head_reference"),
                  words.note("head_sources", bed=args.genes_bed.name, source=args.depth_source,
                             call_source=args.call_depth_source)]
    if not classes:
        fact_notes.append(words.note("head_no_class"))
    cnt.write_table(args.out_facts, words.columns(), fact_rows, fact_notes)

    # every entry, with the deletions that take it in
    if args.out_entries:
        pending_entries = {entry for entry, _class in marked}
        entry_rows = []
        for entry in dict.fromkeys(cells[at["entry"]] for cells in rows):
            of = intervals.get(entry, [])
            entry_rows.append(entry_deletion(words, entry, of[0] if len(of) == 1 else None, tables["junctions"],
                                             molecules, tolerance, entry in pending_entries, loci))
        cnt.write_table(args.out_entries, words.entry_columns(), entry_rows, [step, words.note("head_entries", bed=args.genes_bed.name)])

    # the pharmacogenomic table, completed
    place = at[words.w("cell_after")] + 1
    with open(args.out_table, "w") as out:
        for line in notes:
            out.write(line + "\n")
        out.write(f"# {step}\n")
        out.write("# " + words.note("head_cell", column=words.cell_column(), pending=args.pending_table.name,
                                    file=args.out_facts.name, status=words.w("status")) + "\n")
        out.write("\t".join(header[:place] + [words.cell_column()] + header[place:]) + "\n")
        for cells, new in zip(rows, new_cells):
            if not new:
                die("an empty cell would be written")
            out.write("\t".join(cells[:place] + [new] + cells[place:]) + "\n")
    print(f"{args.sample}: {classes} marked allele class(es), {len(fact_rows)} fact row(s)", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
