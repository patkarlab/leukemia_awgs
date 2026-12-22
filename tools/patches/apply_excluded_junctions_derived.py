#!/usr/bin/env python3
"""
apply_excluded_junctions_derived.py

Use the derived exclusion list on aWGS_AL_v2.

Why
---
The hand-kept assets/excluded_junctions.tsv holds 12 junctions. Widening
the anchor rule to the design flank brings in junctions that sit at the
same coordinates in several unrelated patients; they are artefacts of the
reference or the aligner and are listed by bin/derive_excluded_junctions.py
in assets/excluded_junctions.derived.tsv (both breakends within 200 bp in 2
or more of 9 patients; laboratory, 21 Dec 2026). The laboratory's decisions
on single rows are in assets/excluded_junctions.marks.tsv.

Change
------
  bin/annotate_al_fusions.py  (0.6.0 -> 0.7.0)
      --excluded-junctions takes several lists. A derived list has two
      more columns, NAMED and MARK: a row with a name and no "exclude" mark
      is not loaded, nor is a row marked "keep". A junction the dictionary
      names, one of tier defining and (new) a lesion-table deletion stay
      protected from every list, except from a row marked "exclude", which
      is how a named artefact is removed on the laboratory's word. The
      reason printed for a derived row states the number of patients.
  conf/panels.config
      Key excluded_junctions_derived in the AL_v2 block, with its checksum.
      The legacy panels have no such key and keep the hand list alone.
  modules/local/annotate_al_fusions.nf, subworkflows/local/t2t_track.nf
      The panel's derived list reaches the annotator as one more optional
      element of the per-sample tuple (NO_FILE without the key).
  tests/regression/replay_annotations.py
      --excluded applies the lists as the pipeline would (hand list on every
      configuration, the derived list on AL_v2) and writes what they remove
      to replay.<label>.<config>.excluded.tsv with the reason.

Usage
-----
    python3 tools/patches/apply_excluded_junctions_derived.py --check
    python3 tools/patches/apply_excluded_junctions_derived.py
    python3 tools/patches/apply_excluded_junctions_derived.py --revert

Backup: <file>.excl_derived.bak beside each patched file.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patchlib  # noqa: E402

ANNOTATOR = [
    ('__version__ = "0.6.0"', '__version__ = "0.7.0"'),
    ('''def load_excluded_junctions(path):
''',
     '''def load_excluded_junctions(paths):
'''),
    ('''    patients is a finding. Coordinate identity is a different claim.
    """
    out = {}
    if not path or not Path(str(path)).is_file():
        return out
    with open(path) as fh:
        for line in fh:
            if not line.strip() or line.startswith("#"):
                continue
            f = line.rstrip("\\n").split("\\t")
            if len(f) < 5:
                continue
            ca, pa, cb, pb, tol = f[0], int(f[1]), f[2], int(f[3]), int(f[4])
            note = f[6] if len(f) > 6 else ""
            out.setdefault((ca, cb), []).append((pa, pb, tol, note))
            out.setdefault((cb, ca), []).append((pb, pa, tol, note))
    return out
''',
     '''    patients is a finding. Coordinate identity is a different claim.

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
                f = line.rstrip("\\n").split("\\t")
                if len(f) < 5:
                    continue
                ca, pa, cb, pb, tol = (f[0], int(f[1]), f[2], int(f[3]),
                                       int(f[4]))
                note = f[6] if len(f) > 6 else ""
                named = f[7].strip() if len(f) > 7 else ""
                mark = f[8].strip() if len(f) > 8 else ""
                override = mark.startswith("exclude")
                if mark.startswith("keep") or (named and not override):
                    continue
                if len(f) > 7:
                    note = f"same coordinates in {f[5]}: {note}"
                    if override:
                        note += f"; marked {mark}"
                out.setdefault((ca, cb), []).append((pa, pb, tol, note, override))
                out.setdefault((cb, ca), []).append((pb, pa, tol, note, override))
    return out
'''),
    ('''    A dictionary-named pair or a defining-tier entity is never excluded: the
    list is a noise filter, and an entity the dictionary recognises has cleared
    a higher bar than coordinate recurrence can overturn.
    """
    if not excl:
        return None
    if str(row.get("known_pair") or "").strip():
        return None
    if str(row.get("tier") or "").strip().lower() == "defining":
        return None
    for pa, pb, tol, note in excl.get((row.get("chrom_a"), row.get("chrom_b")), []):
        try:
''',
     '''    A dictionary-named pair, a defining-tier entity or a lesion-table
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
    for pa, pb, tol, note, override in excl.get(
            (row.get("chrom_a"), row.get("chrom_b")), []):
        if protected and not override:
            continue
        try:
'''),
    ('''    ap.add_argument("--excluded-junctions", default=None,
                    help="TSV of recurrent artefact junctions to drop. Matched "
                         "on both breakpoints within --excluded-tol, in either "
                         "orientation. A dictionary-named pair is never "
                         "dropped.")
''',
     '''    ap.add_argument("--excluded-junctions", default=None, nargs="+",
                    help="One or more TSVs of artefact junctions to drop, "
                         "each matched on both breakpoints within the "
                         "tolerance of its row, in either orientation. A "
                         "dictionary-named pair is dropped only by a row of "
                         "a derived list marked 'exclude'.")
'''),
    ('''            f"pair(s) from {args.excluded_junctions}\\n")
''',
     '''            f"pair(s) from {', '.join(map(str, args.excluded_junctions))}\\n")
'''),
]

PANELS_CONFIG = [
    ('''            anchor_windows = "${projectDir}/assets/aWGS_AL_v2_anchor_windows.tsv"
''',
     '''            anchor_windows = "${projectDir}/assets/aWGS_AL_v2_anchor_windows.tsv"
            // Artefact junctions derived from the cohort's own tables by
            // bin/derive_excluded_junctions.py, used beside the hand-kept
            // params.al_excluded_junctions. The laboratory's decisions on
            // single rows are in assets/excluded_junctions.marks.tsv.
            excluded_junctions_derived = "${projectDir}/assets/excluded_junctions.derived.tsv"
'''),
    ('''                anchor_windows  : '7bdbf15b',
''',
     '''                anchor_windows  : '7bdbf15b',
                excluded_junctions_derived : 'f4d69c08',
'''),
]

MODULE = [
    ('''    tuple val(meta), path(merged_vcf), path(merged_tbi), path(panel_bed), path(gene_model)
''',
     '''    tuple val(meta), path(merged_vcf), path(merged_tbi), path(panel_bed), path(gene_model), path(excluded_derived, stageAs: 'excluded_derived/*')
'''),
    ('''    def lesion_arg = lesion_off ? '' : "--lesion-targets ${lesion_targets}"
''',
     '''    def lesion_arg = lesion_off ? '' : "--lesion-targets ${lesion_targets}"
    // The panel's derived exclusion list, read after the hand-kept one. A
    // panel without one sends the placeholder.
    def derived_arg = excluded_derived.toString().tokenize('/').last() == 'NO_FILE' ? '' : "${excluded_derived}"
'''),
    ('''        --excluded-junctions ${excluded_junctions} \\\\
''',
     '''        --excluded-junctions ${excluded_junctions} ${derived_arg} \\\\
'''),
]

T2T_TRACK = [
    ('''                          file(panelPath(meta, 'gene_model_t2t'), checkIfExists: true))
                },
                file(params.cytoband_bed_t2t,   checkIfExists: true),
                file(params.al_fusion_dict,     checkIfExists: true),
''',
     '''                          file(panelPath(meta, 'gene_model_t2t'), checkIfExists: true),
                          file(params.panels[meta.panel].excluded_junctions_derived
                                   ?: "${projectDir}/assets/NO_FILE", checkIfExists: true))
                },
                file(params.cytoband_bed_t2t,   checkIfExists: true),
                file(params.al_fusion_dict,     checkIfExists: true),
'''),
]

REPLAY = [
    ('''    ap.add_argument("--label", required=True,
''',
     '''    ap.add_argument("--excluded", action="store_true",
                    help="apply the exclusion lists as the pipeline does: "
                         "assets/excluded_junctions.tsv on every "
                         "configuration and the derived list on AL_v2. What "
                         "they remove is written to "
                         "replay.<label>.<config>.excluded.tsv.")
    ap.add_argument("--label", required=True,
'''),
    ('''    args.outdir.mkdir(parents=True, exist_ok=True)
    out_path = args.outdir / f"replay.{args.label}.{args.config}.tsv"
''',
     '''    excl_cache = {}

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
'''),
    ('''            for r in rows:
                r.update(result_set=result_set, case=case, patient=patient,
                         config=name)
                w.writerow(r)
''',
     '''            for r in rows:
                r.update(result_set=result_set, case=case, patient=patient,
                         config=name)
                why = ann.excluded_reason(exclusions_for(name), r) \\
                    if args.excluded else None
                if why:
                    dropped_rows.append(dict(r, reason=why))
                    continue
                w.writerow(r)
'''),
    ('''    print(f"{n_tables} tables ({len(patients)} patients), {n_rows} junctions "
''',
     '''    if args.excluded:
        ex_path = args.outdir / f"replay.{args.label}.{args.config}.excluded.tsv"
        with open(ex_path, "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=OUT_COLUMNS + ["reason"],
                               delimiter="\\t", extrasaction="ignore")
            w.writeheader()
            w.writerows(dropped_rows)
        print(f"{len(dropped_rows)} of them on an exclusion list -> {ex_path}")
    print(f"{n_tables} tables ({len(patients)} patients), {n_rows} junctions "
'''),
]

EDITS = {
    "bin/annotate_al_fusions.py": ANNOTATOR,
    "conf/panels.config": PANELS_CONFIG,
    "modules/local/annotate_al_fusions.nf": MODULE,
    "subworkflows/local/t2t_track.nf": T2T_TRACK,
    "tests/regression/replay_annotations.py": REPLAY,
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "excluded_junctions_derived_v1",
                          ".excl_derived.bak", EDITS))
