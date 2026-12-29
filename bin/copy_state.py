#!/usr/bin/env python3
"""
copy_state.py

The copy state of the selected hypothesis at the rows of a table.

The copy number fit lists hypotheses for a sample and COPY_NUMBER_SELECT
selects one. This step reads that hypothesis and says, for the interval of
each row of a table, what the hypothesis holds there. It completes any
table: the table keeps its note lines, its rows and every cell it had, and
gains the columns of assets/copy_state_columns.tsv. The same columns, under
the same names and with the same wording, stand in every table.

what is read
  <id>.cn_selected.tsv              the one-row record of the selection
  <id>.cn_selected.segments.tsv     the segments of the selected hypothesis
  <id>.cn_selected.karyotype.json   its karyotype record: the changes, their
                                    labels, their items of the sequence-based
                                    line and the share of cells of each
  <id>.cn_bins.tsv                  the bins of the fit, to say how many bins
                                    at an interval took part in it
  the rules table of the fit        the size of the bins and the names of the
                                    sex chromosomes
  the table of sex complements      the copies of the sex chromosomes in a
                                    normal cell of the sample's sex

the interval of a row
  --chrom-column and --pos-column   a position (1-based), or
  --label-column and --intervals    a label of the row looked up in a BED file
                                    of labelled intervals on the reference of
                                    the copy number section

parts (--parts; the columns table says which column belongs to which)
  note              one sentence for the reader. A column of that name that
                    the table already holds is filled in place, and the
                    new columns then stand after it unless --insert-after
                    names another column.
  state             hypothesis, who selected it, total and minor copies,
                    copies expected, the change that covers the interval with
                    its label, its sequence-based item and its share of
                    cells, how the state was read, the size of the bins
  allele_fractions  the two allele fractions that a heterozygous variant of
                    the normal cells is expected to show under that state
  leukaemia_fractions  the allele fractions that a variant present in every
                    leukaemia cell, and in no normal cell, is expected to
                    show under that state: on one copy, and on every copy of
                    the parental copy held more often
  mean_copies       mean copies over all cells that the hypothesis expects,
                    mean copies that the depth of the row gives
                    (--measured-log2-column, --measured-expected-column), and
                    the difference

Predicted values are those of the hypothesis at its purity: a share p of the
cells holds the state, the other cells are normal cells. They are computed,
not measured, and no column is a verdict on a row.

An interval that reaches two states is written with both, in order of
position. An interval that no segment of the fit reaches is not assessed;
where its chromosome has segments, the row says how far the nearest one lies
and what it holds, as a fact about the neighbour. A sample for which the
copy number section wrote nothing has "not assessed" in every cell; no cell
is empty. Nothing is gated and no row is dropped.
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from copy_number_tables import Rules, die, number, read_table  # noqa: E402

__version__ = "0.3.0"

COLUMN_TABLE = ["kind", "key", "value", "part", "description"]
PARTS = ("note", "state", "allele_fractions", "leukaemia_fractions", "mean_copies")
# The handles this script fills. The columns table must hold exactly these.
HANDLES = ("note", "hypothesis", "het_fraction_lower", "het_fraction_higher", "leukaemia_fraction_one_copy",
           "leukaemia_fraction_major_copies", "selected_by", "total_copies",
           "minor_copies", "copies_expected", "change", "change_sequence_based", "cell_fraction",
           "cell_fraction_interval", "mean_predicted", "mean_measured", "mean_difference", "reading", "resolution")
# The files of a sample's copy number result, by the end of their names.
STATE_FILES = {"selected": ".cn_selected.tsv", "segments": ".cn_selected.segments.tsv",
               "karyotype": ".cn_selected.karyotype.json", "bins": ".cn_bins.tsv"}
# Copies of an autosome in a normal cell. Also the row of the table of sex
# complements that gives the sex chromosomes of a normal cell.
NORMAL_LEVEL = 2
BIN_USED = "yes"


class Columns:
    """assets/copy_state_columns.tsv: the columns, the wordings and the note lines."""

    def __init__(self, path):
        self.path = Path(path)
        self.columns, self.words, self.notes = [], {}, {}
        with open(path) as fh:
            rows = [ln.rstrip("\n").split("\t") for ln in fh if ln.strip() and not ln.startswith("#")]
        if not rows or rows[0] != COLUMN_TABLE:
            die(f"{path}: the header must be {' '.join(COLUMN_TABLE)}")
        for r in rows[1:]:
            if len(r) != len(COLUMN_TABLE):
                die(f"{path}: row '{r[1] if len(r) > 1 else r[0]}' has {len(r)} cells, not {len(COLUMN_TABLE)}")
            kind, key, value, part, description = r
            if not value.strip() or not description.strip():
                die(f"{path}: '{key}' needs a value and a description")
            if kind == "column":
                if part not in PARTS:
                    die(f"{path}: column '{key}' has part '{part}', not one of {', '.join(PARTS)}")
                if key in self.handles() or value in self.names():
                    die(f"{path}: column '{key}' ({value}) is listed twice")
                self.columns.append((key, value, part))
            elif kind in ("wording", "note"):
                held = self.words if kind == "wording" else self.notes
                if part != "." or key in held:
                    die(f"{path}: {kind} '{key}' is listed twice or names a part")
                held[key] = value
            else:
                die(f"{path}: '{key}' has kind '{kind}', not column, wording or note")
        if sorted(self.handles()) != sorted(HANDLES):
            die(f"{path}: the columns must be those this script fills ({', '.join(HANDLES)}); "
                f"it lists {', '.join(self.handles())}")

    def handles(self, parts=PARTS) -> list:
        return [h for h, _name, part in self.columns if part in parts]

    def names(self, parts=PARTS) -> list:
        return [name for _h, name, part in self.columns if part in parts]

    def name(self, handle) -> str:
        return {h: name for h, name, _part in self.columns}[handle]

    def w(self, key, **values) -> str:
        if key not in self.words:
            die(f"{self.path}: no wording '{key}'")
        return self.words[key].format(**values)

    def note(self, key, **values) -> str:
        if key not in self.notes:
            die(f"{self.path}: no note '{key}'")
        return self.notes[key].format(**values)

    def joined(self, separator, values) -> str:
        """Several values in one cell. One value, or the same value throughout, is written once."""
        values = [str(v) for v in values]
        if len(set(values)) == 1:
            return values[0]
        return f" {self.w(separator)} ".join(values)

    def md5(self) -> str:
        return hashlib.md5(self.path.read_bytes()).hexdigest()[:8]


class Segment:
    def __init__(self, row):
        self.chrom, self.start, self.end = row["chrom"], int(row["start"]), int(row["end"])
        self.bins = int(row["bins"])
        self.total = int(row["total_copies"])
        self.minor = int(row["minor_copies"]) if row["minor_copies"].isdigit() else None
        self.minor_text = row["minor_copies"]
        self.altered = row["altered"] == "yes"
        self.cell_fraction = row["cell_fraction_from_depth"]
        self.cell_fraction_interval = row["cell_fraction_from_depth_interval"]


class Change:
    def __init__(self, record, items):
        self.chrom, self.start, self.end = record["chrom"], int(record["start"]), int(record["end"])
        self.kind, self.label = str(record["kind"]), str(record["label"])
        self.cell_fraction = str(record["cell_fraction"])
        self.cell_fraction_interval = str(record["cell_fraction_interval"])
        self.sequence_based = items.get(self.label)


class Piece:
    """The part of an interval that one state covers: one segment, or neighbours of the same state."""

    def __init__(self, segment, lo, hi, changes):
        self.segments, self.lo, self.hi, self.changes = [segment], lo, hi, changes
        self.covered = hi - lo
        self.total, self.minor, self.minor_text, self.altered = (segment.total, segment.minor, segment.minor_text,
                                                                 segment.altered)
        self.key = (segment.total, segment.minor_text, segment.altered, tuple(c.label for c in changes))

    def length(self) -> int:
        """Bases of the interval that the segments of the piece cover."""
        return self.covered


class CopyState:
    """The selected hypothesis of one sample."""

    def __init__(self, sample, files: dict, rules: Rules, complement_path):
        selected = read_table(files["selected"])
        if len(selected) != 1:
            die(f"{files['selected']}: {len(selected)} rows, not the one row of a selection")
        selected = selected[0]
        if selected["sample"] != sample:
            die(f"{files['selected']} is the selection of sample '{selected['sample']}', not of '{sample}'")
        with open(files["karyotype"]) as fh:
            record = json.load(fh)
        if str(record["hypothesis"]) != selected["hypothesis"]:
            die(f"{files['karyotype']} is the record of hypothesis {record['hypothesis']}, "
                f"the selection names hypothesis {selected['hypothesis']}")
        self.hypothesis, self.listed = selected["hypothesis"], selected["hypotheses_in_index"]
        self.selected_by = selected["selected_by"]
        self.karyotype = str(record["iscn_karyotype"])
        self.purity_text = str(record["purity"])
        self.purity = number(self.purity_text)
        self.baseline = int(record["baseline_copies"])
        self.sex = str(record["sex"])
        self.x_name, self.y_name = rules.s("sex_x_chromosome"), rules.s("sex_y_chromosome")
        self.bin_size = rules.i("bin_size_bp")
        self.expected = {self.x_name: int(record["x_copies_expected"]), self.y_name: int(record["y_copies_expected"])}
        self.normal = dict(zip((self.x_name, self.y_name), normal_sex_copies(complement_path, self.sex)))
        self.segments = {}
        for row in read_table(files["segments"]):
            if row["hypothesis"] != self.hypothesis:
                die(f"{files['segments']} holds a segment of hypothesis {row['hypothesis']}, "
                    f"the selection names hypothesis {self.hypothesis}")
            self.segments.setdefault(row["chrom"], []).append(Segment(row))
        for chrom in self.segments:
            self.segments[chrom].sort(key=lambda s: s.start)
        items = {t["label"]: t["sequence_based"] for t in record.get("iscn_terms_of_changes", [])}
        self.changes = [Change(a, items) for a in record["abnormalities"]]
        self.bins = {}
        for row in read_table(files["bins"]):
            self.bins.setdefault(row["chrom"], []).append((int(row["start"]), int(row["end"]), row["used"]))

    # -- what the hypothesis expects on a chromosome ------------------------
    def expected_at(self, chrom) -> int:
        """Copies where nothing is changed, in the cells of the hypothesis."""
        return self.expected.get(chrom, self.baseline)

    def normal_at(self, chrom) -> int:
        """Copies in a normal cell of the sample's sex."""
        return self.normal.get(chrom, NORMAL_LEVEL)

    def mean_autosomal(self):
        """Mean copies over all cells of an unchanged autosome; None where it needs a purity
        that the hypothesis does not have."""
        if self.baseline == NORMAL_LEVEL:
            return float(NORMAL_LEVEL)
        if self.purity is None:
            return None
        return self.purity * self.baseline + (1 - self.purity) * NORMAL_LEVEL

    # -- an interval --------------------------------------------------------
    def at(self, chrom, start, end) -> "Answer":
        """The interval chrom:start-end (start counted from 0, end not included)."""
        pieces = []
        for seg in self.segments.get(chrom, []):
            lo, hi = max(start, seg.start), min(end, seg.end)
            if lo >= hi:
                continue
            changes = sorted((c for c in self.changes if c.chrom == chrom and c.start < hi and lo < c.end),
                             key=lambda c: (-(c.end - c.start), c.start))
            piece = Piece(seg, lo, hi, changes)
            if pieces and pieces[-1].key == piece.key:
                pieces[-1].segments.append(seg)
                pieces[-1].hi = hi
                pieces[-1].covered += hi - lo
            else:
                pieces.append(piece)
        at = [used for (b_start, b_end, used) in self.bins.get(chrom, []) if b_start < end and start < b_end]
        nearest = None
        if not pieces and self.segments.get(chrom):
            # No segment reaches the interval: the nearest one, as a fact about the neighbour.
            seg = min(self.segments[chrom], key=lambda s: max(s.start - end, start - s.end))
            edge = seg.start if seg.start >= end else seg.end - 1
            changes = sorted((c for c in self.changes if c.chrom == chrom and c.start <= edge < c.end),
                             key=lambda c: (-(c.end - c.start), c.start))
            nearest = (Piece(seg, seg.start, seg.end, changes), max(seg.start - end, start - seg.end))
        return Answer(self, chrom, start, end, pieces, at, nearest)


class Answer:
    """What the hypothesis holds at one interval."""

    def __init__(self, state: CopyState, chrom, start, end, pieces, bins_at, nearest=None):
        self.state, self.chrom, self.start, self.end, self.pieces, self.bins_at = (state, chrom, start, end, pieces,
                                                                                   bins_at)
        self.nearest = nearest
        self.partly_outside = bool(pieces) and sum(p.length() for p in pieces) < end - start
        self.no_bin_used = bool(pieces) and not any(u == BIN_USED for u in bins_at)

    # -- the cells of one state ----------------------------------------------
    @staticmethod
    def _change(cols: Columns, piece: Piece) -> dict:
        if piece.changes:
            return {
                "kind": cols.joined("changes_separator", [c.kind for c in piece.changes]),
                "change": cols.joined("changes_separator", [c.label for c in piece.changes]),
                "change_sequence_based": cols.joined("changes_separator", [
                    c.sequence_based or cols.w("no_sequence_based_item") for c in piece.changes]),
                "cell_fraction": cols.joined("changes_separator", [c.cell_fraction for c in piece.changes]),
                "cell_fraction_interval": cols.joined("changes_separator",
                                                      [c.cell_fraction_interval for c in piece.changes]),
            }
        if piece.altered:
            seg = piece.segments[0]
            return {"kind": cols.w("kind_not_named"), "change": cols.w("change_not_named"),
                    "change_sequence_based": cols.w("no_sequence_based_item"),
                    "cell_fraction": seg.cell_fraction, "cell_fraction_interval": seg.cell_fraction_interval}
        none = cols.w("not_applicable_no_change")
        return {"kind": cols.w("no_change"), "change": cols.w("no_change"), "change_sequence_based": none,
                "cell_fraction": none, "cell_fraction_interval": none}

    def _het_fractions(self, cols: Columns, piece: Piece) -> tuple:
        """The two allele fractions of a heterozygous variant of the normal cells: a share p of
        the cells holds the state, the others hold one copy of each parent."""
        s = self.state
        normal = s.normal_at(self.chrom)
        if normal != NORMAL_LEVEL:
            return (cols.w("het_not_applicable", normal=normal),) * 2
        if piece.minor is None:
            return (cols.w("not_assessed_minor"),) * 2
        major = piece.total - piece.minor
        if major == piece.minor and piece.total > 0:
            return ("0.500", "0.500")            # the same for every purity
        if s.purity is None:
            return (cols.w("not_assessed_no_purity"),) * 2
        p, each = s.purity, NORMAL_LEVEL / 2
        cells = p * piece.total + (1 - p) * NORMAL_LEVEL
        if cells <= 0:
            return (cols.w("not_assessed_no_copies"),) * 2
        return (f"{(p * piece.minor + (1 - p) * each) / cells:.3f}", f"{(p * major + (1 - p) * each) / cells:.3f}")

    def _leukaemia_fractions(self, cols: Columns, piece: Piece) -> tuple:
        """The two allele fractions of a variant that every leukaemia cell carries and no normal
        cell: a share p of the cells holds the state, with the variant on one of its copies, or on
        every copy of the parental copy held more often; the others are normal cells without it."""
        s = self.state
        if piece.total == 0:
            return (cols.w("leukaemia_not_applicable"),) * 2
        if s.purity is None:
            return (cols.w("not_assessed_no_purity"),) * 2
        p, cells = s.purity, s.purity * piece.total + (1 - s.purity) * s.normal_at(self.chrom)
        if cells <= 0:
            return (cols.w("not_assessed_no_copies"),) * 2
        major = cols.w("not_assessed_minor") if piece.minor is None else f"{p * (piece.total - piece.minor) / cells:.3f}"
        return f"{p / cells:.3f}", major

    def mean_predicted(self):
        """Mean copies over all cells that the hypothesis expects over the part of the interval
        its segments cover; None where that needs a purity the hypothesis does not have."""
        s = self.state
        normal = s.normal_at(self.chrom)
        total = 0.0
        for piece in self.pieces:
            if piece.total == normal:
                mean = float(normal)
            elif s.purity is None:
                return None
            else:
                mean = s.purity * piece.total + (1 - s.purity) * normal
            total += mean * piece.length()
        return total / sum(p.length() for p in self.pieces)

    # -- the cells of the row -------------------------------------------------
    def cells(self, cols: Columns) -> dict:
        """Handle -> text, for the parts note, state, allele_fractions and leukaemia_fractions."""
        s = self.state
        bin_mb = f"{s.bin_size / 1e6:g}"
        out = {"hypothesis": cols.w("hypothesis", hypothesis=s.hypothesis, listed=s.listed),
               "selected_by": s.selected_by, "resolution": cols.w("resolution", bin_mb=bin_mb)}
        expected = s.expected_at(self.chrom)
        if not self.pieces:
            missing = cols.w("not_assessed_no_segment")
            out.update({h: missing for h in cols.handles(
                ("note", "state", "allele_fractions", "leukaemia_fractions")) if h not in out})
            if self.nearest:
                piece, distance = self.nearest
                change = self._change(cols, piece)
                where = {"chrom": self.chrom, "start": piece.lo + 1, "end": piece.hi, "distance": distance,
                         "total": piece.total, "expected": expected}
                nearest = (cols.w("nearest_change", kind=change["kind"], change=change["change"],
                                  cell_fraction=change["cell_fraction"],
                                  cell_fraction_interval=change["cell_fraction_interval"], **where)
                           if piece.changes or piece.altered else cols.w("nearest_no_change", **where))
                why = cols.joined("changes_separator", sorted(set(self.bins_at)) or [cols.w("no_bin_record")])
                out["reading"] = out["note"] = cols.w("not_assessed_no_segment_nearest", not_assessed=missing,
                                                      why=why, nearest=nearest)
            return out
        changes = [self._change(cols, p) for p in self.pieces]
        fractions = [self._het_fractions(cols, p) for p in self.pieces]
        leukaemia = [self._leukaemia_fractions(cols, p) for p in self.pieces]
        out.update({
            "total_copies": cols.joined("states_separator", [p.total for p in self.pieces]),
            "minor_copies": cols.joined("states_separator", [p.minor_text for p in self.pieces]),
            "copies_expected": str(expected),
            "het_fraction_lower": cols.joined("states_separator", [f[0] for f in fractions]),
            "het_fraction_higher": cols.joined("states_separator", [f[1] for f in fractions]),
            "leukaemia_fraction_one_copy": cols.joined("states_separator", [f[0] for f in leukaemia]),
            "leukaemia_fraction_major_copies": cols.joined("states_separator", [f[1] for f in leukaemia]),
        })
        for h in ("change", "change_sequence_based", "cell_fraction", "cell_fraction_interval"):
            out[h] = cols.joined("states_separator", [c[h] for c in changes])
        common = {"hypothesis": out["hypothesis"], "selected_by": s.selected_by, "bin_mb": bin_mb}
        if len(self.pieces) == 1:
            piece, change = self.pieces[0], changes[0]
            where = {"chrom": self.chrom, "start": piece.segments[0].start + 1, "end": piece.segments[-1].end,
                     "segment_bins": sum(seg.bins for seg in piece.segments)}
            if self.no_bin_used:
                why = cols.joined("changes_separator", sorted(set(self.bins_at)) or [cols.w("no_bin_record")])
                reading = cols.w("reading_no_bin_used", why=why, **where)
            else:
                reading = cols.w("reading_one_state", used=sum(u == BIN_USED for u in self.bins_at),
                                 at=len(self.bins_at), **where)
            if piece.changes or piece.altered:
                note = cols.w("note_change", kind=change["kind"], change=change["change"], total=piece.total,
                              expected=expected, cell_fraction=change["cell_fraction"],
                              cell_fraction_interval=change["cell_fraction_interval"], **common)
            else:
                note = cols.w("note_no_change", total=piece.total, expected=expected, **common)
            if self.no_bin_used:
                note = cols.w("note_no_bin_used", note=note)
        else:
            sep = f"{cols.w('changes_separator')} "
            reading = cols.w("reading_states", n=len(self.pieces), pieces=sep.join(
                cols.w("reading_piece", chrom=self.chrom, start=p.lo + 1, end=p.hi, total=p.total, minor=p.minor_text)
                for p in self.pieces))
            note = cols.w("note_states", n=len(self.pieces), pieces=sep.join(
                cols.w("note_piece", chrom=self.chrom, start=p.lo + 1, end=p.hi, change=c["change"], total=p.total)
                for p, c in zip(self.pieces, changes)), **common)
        if self.partly_outside:
            reading = cols.w("reading_partly_outside", reading=reading)
            note = cols.w("note_partly_outside", note=note)
        out.update({"reading": reading, "note": note})
        return out

    def mean_cells(self, cols: Columns, log2_text, expected_text) -> dict:
        """Handle -> text, for the part mean_copies. `log2_text` is the level of the row against
        the autosomal median of the sample at the copies expected there; `expected_text` those
        copies, counted for a cell with NORMAL_LEVEL copies of every autosome."""
        if not self.pieces:
            return {h: cols.w("not_assessed_no_segment") for h in cols.handles(("mean_copies",))}
        predicted = self.mean_predicted()
        level, expected, autosomal = number(log2_text), number(expected_text), self.state.mean_autosomal()
        if level is None or expected is None:
            measured, measured_text = None, cols.w("not_assessed_no_level", cells=f"{log2_text}; {expected_text}")
        elif autosomal is None:
            measured, measured_text = None, cols.w("not_assessed_no_purity")
        else:
            measured = 2 ** level * expected / NORMAL_LEVEL * autosomal
            measured_text = f"{measured:.2f}"
        if measured is None or predicted is None:
            difference = cols.w("not_assessed_no_difference")
        else:
            # Of the two values as they are written, so that the three cells agree.
            d = round(round(measured, 2) - round(predicted, 2), 2)
            difference = f"{d:+.2f}" if d else "0.00"
        return {
            "mean_predicted": f"{predicted:.2f}" if predicted is not None else cols.w("not_assessed_no_purity"),
            "mean_measured": measured_text,
            "mean_difference": difference,
        }


def normal_sex_copies(path, sex) -> tuple:
    """Copies of X and of Y in a normal cell of that sex: the row of the table of sex complements
    for a cell with NORMAL_LEVEL copies of the autosomes."""
    rows = [r for r in read_table(path) if r["ploidy_level"] == str(NORMAL_LEVEL) and r["sex"] == sex]
    if len(rows) != 1:
        die(f"{path}: {len(rows)} rows for a {sex} cell at {NORMAL_LEVEL} copies, not one")
    return int(rows[0]["x_copies"]), int(rows[0]["y_copies"])


def read_intervals(path) -> dict:
    """Label -> (chrom, start, end) of a BED file of labelled intervals. A label on several lines
    of one chromosome takes their span; on more than one chromosome it has no interval."""
    found = {}
    with open(path) as fh:
        for ln in fh:
            cells = ln.rstrip("\n").split("\t")
            if ln.startswith(("#", "track", "browser")) or len(cells) < 4:
                continue
            chrom, start, end, label = cells[0], int(cells[1]), int(cells[2]), cells[3]
            if label not in found:
                found[label] = (chrom, start, end)
            elif found[label] is not None and found[label][0] == chrom:
                found[label] = (chrom, min(start, found[label][1]), max(end, found[label][2]))
            else:
                found[label] = None
    return {label: where for label, where in found.items() if where is not None}


def read_lines(path):
    """Note lines, header and rows of a table, cells as they are."""
    with open(path) as fh:
        lines = [ln.rstrip("\n") for ln in fh]
    n = 0
    while n < len(lines) and lines[n].startswith("#"):
        n += 1
    if n >= len(lines):
        die(f"{path}: no header line")
    header = lines[n].split("\t")
    rows = [ln.split("\t") for ln in lines[n + 1:]]
    for i, r in enumerate(rows, 1):
        if len(r) != len(header):
            die(f"{path}: row {i} has {len(r)} cells, the header {len(header)}")
    return lines[:n], header, rows


def state_files(paths) -> dict:
    """The four files of a sample's copy number result among `paths`; {} where none is given."""
    if not paths:
        return {}
    found = {}
    for key, ending in STATE_FILES.items():
        hits = [p for p in paths if str(p).endswith(ending)]
        if len(hits) != 1:
            die(f"the copy number result needs one file ending in {ending}; {len(hits)} given "
                f"among {', '.join(Path(p).name for p in paths)}")
        found[key] = hits[0]
    return found


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    ap.add_argument("--sample", required=True)
    ap.add_argument("--table", required=True, type=Path, help="the table to complete")
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--state-files", nargs="*", default=[], type=Path,
                    help="the selection, its segments, its karyotype record and the bins of the fit; "
                         "none for a sample without a copy number result")
    ap.add_argument("--columns", required=True, type=Path, help="assets/copy_state_columns.tsv")
    ap.add_argument("--rules", required=True, type=Path, help="the rules table of the copy number fit")
    ap.add_argument("--sex-complement", required=True, type=Path, help="the table of sex complements")
    ap.add_argument("--parts", required=True, help=f"comma-separated, of: {', '.join(PARTS)}")
    ap.add_argument("--chrom-column")
    ap.add_argument("--pos-column")
    ap.add_argument("--label-column")
    ap.add_argument("--intervals", type=Path, help="BED file of labelled intervals (label in column 4)")
    ap.add_argument("--insert-after", help="the column after which the new columns stand; default: after a note "
                                           "column that is filled in place, otherwise at the end")
    ap.add_argument("--measured-log2-column")
    ap.add_argument("--measured-expected-column")
    args = ap.parse_args(argv)

    if args.out.resolve() == args.table.resolve():
        die(f"--out {args.out} is the table itself (the same file, or a link to it): the step writes "
            "a new file and leaves the table it was handed as it is")
    cols = Columns(args.columns)
    parts = tuple(p.strip() for p in args.parts.split(",") if p.strip())
    if not parts or any(p not in PARTS for p in parts):
        die(f"--parts '{args.parts}': name one or more of {', '.join(PARTS)}")
    parts = tuple(p for p in PARTS if p in parts)
    by_position = bool(args.chrom_column and args.pos_column)
    by_label = bool(args.label_column and args.intervals)
    if by_position == by_label or (args.chrom_column or args.pos_column) and (args.label_column or args.intervals):
        die("give the interval of a row either by --chrom-column and --pos-column, "
            "or by --label-column and --intervals")
    measured = "mean_copies" in parts
    if measured != bool(args.measured_log2_column and args.measured_expected_column):
        die("--measured-log2-column and --measured-expected-column go with the part mean_copies, and only with it")

    notes, header, rows = read_lines(args.table)
    needed = ([args.chrom_column, args.pos_column] if by_position else [args.label_column]) + (
        [args.measured_log2_column, args.measured_expected_column] if measured else []) + (
        [args.insert_after] if args.insert_after else [])
    for c in needed:
        if c not in header:
            die(f"{args.table}: no column '{c}'")
    handles = cols.handles(parts)
    in_place = [h for h in handles if h == "note" and cols.name(h) in header]
    new = [h for h in handles if h not in in_place]
    held = [cols.name(h) for h in new if cols.name(h) in header]
    if held:
        die(f"{args.table} holds {', '.join(held)} already: the table was completed before")
    if "sample" in header:
        other = sorted({r[header.index("sample")] for r in rows} - {args.sample})
        if other:
            die(f"{args.table} holds rows of {', '.join(other)}, not only of '{args.sample}'")

    files = state_files(args.state_files)
    state = CopyState(args.sample, files, Rules(args.rules), args.sex_complement) if files else None
    intervals = read_intervals(args.intervals) if by_label else {}

    def interval_of(row):
        if by_label:
            return intervals.get(row[header.index(args.label_column)])
        chrom, pos = row[header.index(args.chrom_column)], row[header.index(args.pos_column)]
        return (chrom, int(pos) - 1, int(pos)) if pos.isdigit() and int(pos) > 0 else None

    filled = []
    for row in rows:
        if state is None:
            cells = {h: cols.w("not_assessed_no_result") for h in handles}
        else:
            where = interval_of(row)
            if where is None:
                cells = Answer(state, ".", 0, 0, [], []).cells(cols)
                cells.update({h: cols.w("not_assessed_no_interval") for h in handles
                              if h not in ("hypothesis", "selected_by", "resolution")})
            else:
                answer = state.at(*where)
                cells = answer.cells(cols)
                if measured:
                    cells.update(answer.mean_cells(cols, row[header.index(args.measured_log2_column)],
                                                   row[header.index(args.measured_expected_column)]))
        filled.append(cells)

    after = args.insert_after or (cols.name(in_place[0]) if in_place else None)
    at = header.index(after) + 1 if after else len(header)
    out_header = header[:at] + [cols.name(h) for h in new] + header[at:]
    out_notes = list(notes) + ["# " + cols.note("head_step", script=Path(__file__).name, version=__version__,
                                                table=args.columns.name, md5=cols.md5())]
    if state is None:
        out_notes.append("# " + cols.note("head_no_result"))
    else:
        bin_mb = f"{state.bin_size / 1e6:g}"
        source = (cols.w("interval_by_label", label_column=args.label_column, intervals=args.intervals.name)
                  if by_label else
                  cols.w("interval_by_position", chrom_column=args.chrom_column, pos_column=args.pos_column))
        shown = [cols.name(h) for h in handles]
        out_notes.append("# " + cols.note("head_selected", hypothesis=cols.w(
            "hypothesis", hypothesis=state.hypothesis, listed=state.listed), selected_by=state.selected_by,
            karyotype=state.karyotype, purity=state.purity_text))
        out_notes.append("# " + cols.note("head_columns", first=shown[0], last=shown[-1], interval_source=source,
                                          bin_mb=bin_mb))
        if "allele_fractions" in parts or "leukaemia_fractions" in parts or measured:
            out_notes.append("# " + cols.note("head_predicted"))
        if measured:
            autosomal = state.mean_autosomal()
            out_notes.append("# " + cols.note(
                "head_measured", measured=cols.name("mean_measured"), log2_column=args.measured_log2_column,
                expected_column=args.measured_expected_column,
                mean_autosomal=f"{autosomal:.2f}" if autosomal is not None else cols.w("not_assessed_no_purity")))

    with open(args.out, "w") as out:
        for ln in out_notes:
            out.write(ln + "\n")
        out.write("\t".join(out_header) + "\n")
        for row, cells in zip(rows, filled):
            row = list(row)
            for h in in_place:
                row[header.index(cols.name(h))] = cells[h]
            line = row[:at] + [cells[h] for h in new] + row[at:]
            if any(c == "" for c in line):
                die(f"{args.out}: an empty cell in the row of {line[0]}")
            out.write("\t".join(line) + "\n")
    sys.stderr.write(f"{args.sample}: {len(rows)} row(s), {len(new)} column(s) added"
                     f"{', ' + str(len(in_place)) + ' filled in place' if in_place else ''}; "
                     f"{'hypothesis ' + state.hypothesis if state else 'no copy number result'}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
