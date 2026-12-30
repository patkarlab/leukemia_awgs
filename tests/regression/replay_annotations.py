#!/usr/bin/env python3
"""
replay_annotations.py

Regression replay for the fusion annotator.

What it does
------------
Reads every stored annotated table of earlier runs, rebuilds the structural
variant records from the coordinate columns, and runs them through a given
copy of bin/annotate_al_fusions.py under a given panel configuration. It
writes one line per junction with the fields that decide what is reported:
labels, dictionary name, tier, match quality, anchors, lesion, reportable.

Run it on the annotator before a change and after it, then compare the two
outputs with diff_replay.py. Every call gained, lost or altered is listed.

What it can and cannot show
---------------------------
It shows whether a change to the annotator, the dictionary, the anchors or
the panel files alters the annotation of junctions that earlier runs already
called. It cannot show anything about junctions those runs never called, and
it says nothing about whether a call is true. Deciding that needs orthogonal
results and is not done here.

The stored tables hold only junctions with at least one breakend on the
panel the sample was run with, so a replay under a larger panel does not see
junctions that were off the original panel.

Patient data
------------
The tables are patient-derived. Output therefore goes outside the repository
(default /goast/leukemia_awgs_regression), sample names are replaced by a
hash, and nothing this script writes should be committed.

Analyses and patients
---------------------
One stored table is one analysis, not one patient. The same sample was
analysed at several run times, and each analysis is stored in a result set
of its own; those analyses are one sequencing run cut at different times
and are not independent. 'case' identifies the table (a hash of its file
name). 'patient' is a hash of the sample name with the run-time suffix
(_<n>hr) removed, so it is the same for every analysis of one sample.
diff_replay.py counts both. A table whose name has no such suffix gets a
patient key of its own.

Usage
-----
    replay_annotations.py --label before --config as_run
    replay_annotations.py --label after  --config as_run
    replay_annotations.py --label after  --config AL_v2 \\
        --annotator bin/annotate_al_fusions.py

    --config as_run   each table under the legacy panel named in its own
                      'panel' column (what the run actually used)
    --config AL_v2    every table under the aWGS_AL_v2 BEDs, all rows in scope
    --config AL_v2_as_ALL   the aWGS_AL_v2 BEDs under the ALL disease scope
    --config AML|ALL  every table under that legacy panel
"""

from __future__ import annotations

import argparse
import csv
import glob
import hashlib
import importlib.util
import inspect
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
DEFAULT_TABLES = "/goast/rebuild/*/report/*/translocations/*.leukemia_annotated.tsv"
DEFAULT_OUT = "/goast/leukemia_awgs_regression"

# Panel files per configuration: (merged BED, per-gene BED, disease scope).
PANEL_FILES = {
    "AML":   ("AML_panel_t2t_chr.bed", "AML_gene_model_t2t.bed", "AML"),
    "ALL":   ("ALL_panel_t2t_chr.bed", "ALL_gene_model_t2t.bed", "ALL"),
    "AL_v2": ("aWGS_AL_v2_t2t_chr.bed", "aWGS_AL_v2_t2t_genes_chr.bed", "ANY"),
    # The aWGS_AL_v2 BEDs under the ALL disease scope: how AL_v2 samples were
    # run before the panel had its own block (docs/patches/).
    "AL_v2_as_ALL": ("aWGS_AL_v2_t2t_chr.bed", "aWGS_AL_v2_t2t_genes_chr.bed", "ALL"),
}

# Stored tables are named <sample>_<n>hr.leukemia_annotated.tsv.
TABLE_SUFFIX = ".leukemia_annotated.tsv"
RUN_TIME_SUFFIX = re.compile(r"_[0-9]+hr$")

OUT_COLUMNS = [
    "result_set", "case", "patient", "config", "sv_id", "sv_type",
    "chrom_a", "pos_a", "chrom_b", "pos_b",
    "gene_a", "gene_b", "known_pair", "tier", "match_quality",
    "anchor", "lesion", "reportable", "callers", "support_reads",
    "gene_a_source", "gene_b_source", "gene_a_dist", "gene_b_dist",
    "junction_callers", "evidence", "default_view",
    "anchor_rule", "anchor_dist",
]


def load_annotator(path: Path):
    """Import a copy of the annotator as a module, with its own directory on
    sys.path so that any helper it imports from bin/ resolves beside it."""
    path = path.resolve()
    sys.path.insert(0, str(path.parent))
    spec = importlib.util.spec_from_file_location("annotator_under_test", path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["annotator_under_test"] = mod
    spec.loader.exec_module(mod)
    return mod


def scoped_load(fn, path, scope):
    """Call a table loader with whichever scope argument this copy takes.

    Older copies filter on the panel name ('AML' / 'ALL'); copies with
    --disease-scope filter on the scope. 'ANY' has no meaning to an older
    copy: it would keep only the BOTH rows, so the replay refuses rather
    than produce a table that looks valid and is not."""
    params = list(inspect.signature(fn).parameters)
    takes_scope = any("scope" in p for p in params[1:])
    if takes_scope:
        return fn(path, scope)
    if scope == "ANY":
        return None
    return fn(path, scope)


def records_from_table(ann, table: Path):
    """Rebuild SvRecord objects from an annotated table's own columns."""
    recs, panel_name = [], None
    with open(table) as fh:
        for row in csv.DictReader(fh, delimiter="\t"):
            panel_name = panel_name or (row.get("panel") or "").strip().upper()
            try:
                pos_a = int(row["pos_a"])
            except (KeyError, ValueError):
                continue
            try:
                pos_b = int(row["pos_b"]) if row.get("pos_b") else None
            except ValueError:
                pos_b = None
            callers = [c for c in (row.get("callers") or "").split(",")
                       if c and c != "unknown"]
            recs.append(ann.SvRecord(
                chrom=row["chrom_a"], pos=pos_a,
                sv_id=row.get("sv_id", ""), sv_type=row.get("sv_type", ""),
                mate_chrom=(row.get("chrom_b") or None), mate_pos=pos_b,
                filt=row.get("filter", ""),
                # 'strands' is in tables written by annotator 0.6.0 and later;
                # older tables have none and their calls are typed by label.
                info={"SUPP_VEC": row.get("supp_vec", ""),
                      "STRANDS": row.get("strands", "")},
                callers=callers, support=row.get("support_reads", "")))
    return recs, panel_name


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--annotator", type=Path,
                    default=REPO / "bin" / "annotate_al_fusions.py")
    ap.add_argument("--assets", type=Path, default=REPO / "assets")
    ap.add_argument("--tables", default=DEFAULT_TABLES,
                    help="glob of stored *.leukemia_annotated.tsv files")
    ap.add_argument("--config", default="as_run",
                    choices=["as_run"] + sorted(PANEL_FILES))
    ap.add_argument("--lesion-targets", action="store_true",
                    help="also load assets/al_lesion_targets.tsv, as the "
                         "pipeline does once --lesion-targets is wired")
    ap.add_argument("--evidence", action="store_true",
                    help="describe the support on AL_v2, as the pipeline "
                         "does. A stored analysis has no alignments: the "
                         "callers' largest read count stands in for "
                         "molecules and the evidence column says so.")
    ap.add_argument("--excluded", action="store_true",
                    help="apply the exclusion lists as the pipeline does: "
                         "assets/excluded_junctions.tsv on every "
                         "configuration and the derived list on AL_v2. What "
                         "they remove is written to "
                         "replay.<label>.<config>.excluded.tsv.")
    ap.add_argument("--label", required=True,
                    help="name of this replay, e.g. before / after")
    ap.add_argument("--outdir", type=Path, default=Path(DEFAULT_OUT))
    args = ap.parse_args()

    tables = sorted(glob.glob(args.tables))
    if not tables:
        sys.stderr.write(f"ERROR: no tables match {args.tables}\n")
        return 1

    ann = load_annotator(args.annotator)
    cyto = ann.load_cytobands(args.assets / "chm13v2.0_cytobands_allchrs.bed")

    cache = {}

    def config_for(name):
        if name not in cache:
            bed, model, scope = PANEL_FILES[name]
            dic = scoped_load(ann.load_dictionary,
                              args.assets / "al_fusion_dictionary.tsv", scope)
            anc = scoped_load(ann.load_anchors,
                              args.assets / "al_fusion_anchors.tsv", scope)
            if dic is None or anc is None:
                sys.stderr.write(
                    f"ERROR: this copy of the annotator has no disease scope "
                    f"'{scope}'; it cannot be replayed under {name}. Use "
                    f"--config as_run, AML or ALL, or a newer copy.\n")
                sys.exit(1)
            les = None
            if args.lesion_targets:
                les = scoped_load(ann.load_lesion_targets,
                                  args.assets / "al_lesion_targets.tsv", scope)
            cache[name] = (ann.load_panel(args.assets / bed),
                           ann.load_gene_model(args.assets / model), dic, anc, les)
        return cache[name]

    floor_rules = None
    floor_windows = ann.load_anchor_windows(
        args.assets / "aWGS_AL_v2_anchor_windows.tsv")
    if args.evidence:
        sys.path.insert(0, str(REPO / "bin"))
        import describe_junction_evidence
        import count_junction_molecules
        import evidence_rules
        floor_rules = evidence_rules.load(args.assets / "al_evidence_rules.tsv")

    excl_cache = {}

    def exclusions_for(name):
        if name not in excl_cache:
            lists = [args.assets / "excluded_junctions.tsv"]
            if name == "AL_v2":
                lists.append(args.assets / "excluded_junctions.derived.tsv")
            excl_cache[name] = ann.load_excluded_junctions(lists)
        return excl_cache[name]

    args.outdir.mkdir(parents=True, exist_ok=True)
    out_path = args.outdir / f"replay.{args.label}.{args.config}.tsv"
    dropped_rows = []
    n_tables = n_rows = n_no_suffix = 0
    patients = set()
    with open(out_path, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=OUT_COLUMNS, delimiter="\t",
                           extrasaction="ignore")
        w.writeheader()
        for t in tables:
            tp = Path(t)
            result_set = tp.parents[3].name
            case = "case_" + hashlib.md5(tp.name.encode()).hexdigest()[:6]
            sample = tp.name[:-len(TABLE_SUFFIX)] \
                if tp.name.endswith(TABLE_SUFFIX) else tp.name
            if not RUN_TIME_SUFFIX.search(sample):
                n_no_suffix += 1
            sample = RUN_TIME_SUFFIX.sub("", sample)
            patient = "pt_" + hashlib.md5(sample.encode()).hexdigest()[:6]
            patients.add(patient)
            recs, table_panel = records_from_table(ann, tp)
            name = table_panel if args.config == "as_run" else args.config
            if name not in PANEL_FILES:
                sys.stderr.write(f"ERROR: table {result_set}/{case} names panel "
                                 f"'{table_panel}', which has no configuration\n")
                return 1
            panel, model, dic, anc, les = config_for(name)
            kwargs = {"gene_model": model}
            if les is not None:
                kwargs["lesion_targets"] = les
            floored = args.evidence and name == "AL_v2"
            if floored:
                kwargs.update(windows=floor_windows)
                # named_near_v1: a copy of the annotator that measures a
                # named junction against its genes is given the rule, as
                # the pipeline gives it to a panel with evidence rules.
                if "named_fallback_bp" in inspect.signature(
                        ann.annotate).parameters:
                    kwargs.update(named_fallback_bp=floor_rules[
                        "named_gene_fallback_bp"])
            rows = ann.annotate(recs, panel, dic, anc, case, cyto, name, **kwargs)
            if floored:
                tol = floor_rules["junction_tolerance_bp"]
                united = count_junction_molecules.unite_callers(rows, tol)
                reads = describe_junction_evidence.junction_reads(rows, tol)
                for r, callers, n in zip(rows, united, reads):
                    r["junction_callers"] = callers
                    r[describe_junction_evidence.STAND_IN] = str(n)
                    r["support_molecules"] = ""
                    r["evidence"], r["default_view"] = describe_junction_evidence.decide(
                        r, floor_rules, reads_as_molecules=True)
            for r in rows:
                r.update(result_set=result_set, case=case, patient=patient,
                         config=name)
                why = ann.excluded_reason(exclusions_for(name), r) \
                    if args.excluded else None
                if why:
                    dropped_rows.append(dict(r, reason=why))
                    continue
                w.writerow(r)
            n_tables += 1
            n_rows += len(rows)
    if args.excluded:
        ex_path = args.outdir / f"replay.{args.label}.{args.config}.excluded.tsv"
        with open(ex_path, "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=OUT_COLUMNS + ["reason"],
                               delimiter="\t", extrasaction="ignore")
            w.writeheader()
            w.writerows(dropped_rows)
        print(f"{len(dropped_rows)} of them on an exclusion list -> {ex_path}")
    print(f"{n_tables} tables ({len(patients)} patients), {n_rows} junctions "
          f"-> {out_path}")
    if n_no_suffix:
        print(f"note: {n_no_suffix} table(s) had no run-time suffix in the "
              f"name; each counts as a patient of its own")
    return 0


if __name__ == "__main__":
    sys.exit(main())
