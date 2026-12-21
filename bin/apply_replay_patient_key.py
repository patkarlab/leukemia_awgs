#!/usr/bin/env python3
r'''
apply_replay_patient_key.py

The regression replay counts patients, not only stored tables.

Why
---
The replay reads 18 stored tables, and its figures were reported as "18
samples". They are six patients, each analysed three times: by the names of
the result sets, the three analyses of a patient are one sequencing run cut
at different run times, so they are not independent. A junction seen in
three tables of one patient was read as recurring, and one figure in the
review table said so (corrected there on 21 Dec 2026). The tools should give
the per-patient count themselves.

What changes
------------
  tests/regression/replay_annotations.py
      New output column 'patient': a hash of the sample name with the
      run-time suffix (_<n>hr) removed, so the analyses of one patient share
      it across result sets. 'case' stays as it was (a hash of the file
      name) and still identifies one stored table within a result set.

      This rests on how the stored tables are named
      (<sample>_<n>hr.leukemia_annotated.tsv). A table named otherwise gets
      a patient key of its own, which errs towards counting too many
      patients, and the script says how many tables had no such suffix.

  tests/regression/diff_replay.py
      Each line of the summary says in how many analyses and how many
      patients the differences lie, out of how many were replayed, and each
      listed junction shows its patient key. A replay file written before
      this change has no patient column; the summary then says that
      patients are not known.

No call changes: the annotator and its tables are not touched.

Usage
-----
    python3 bin/apply_replay_patient_key.py --check
    python3 bin/apply_replay_patient_key.py
    python3 bin/apply_replay_patient_key.py --revert
'''

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patchlib  # noqa: E402

REPLAY = [
    ('''(default /goast/leukemia_awgs_regression), sample names are replaced by a
hash, and nothing this script writes should be committed.
''',
     '''(default /goast/leukemia_awgs_regression), sample names are replaced by a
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
'''),
    ('''import inspect
import sys
''',
     '''import inspect
import re
import sys
'''),
    ('''OUT_COLUMNS = [
    "result_set", "case", "config", "sv_id", "sv_type",
''',
     '''# Stored tables are named <sample>_<n>hr.leukemia_annotated.tsv.
TABLE_SUFFIX = ".leukemia_annotated.tsv"
RUN_TIME_SUFFIX = re.compile(r"_[0-9]+hr$")

OUT_COLUMNS = [
    "result_set", "case", "patient", "config", "sv_id", "sv_type",
'''),
    ('''    n_tables = n_rows = 0
    with open(out_path, "w", newline="") as fh:
''',
     '''    n_tables = n_rows = n_no_suffix = 0
    patients = set()
    with open(out_path, "w", newline="") as fh:
'''),
    ('''            case = "case_" + hashlib.md5(tp.name.encode()).hexdigest()[:6]
            recs, table_panel = records_from_table(ann, tp)
''',
     '''            case = "case_" + hashlib.md5(tp.name.encode()).hexdigest()[:6]
            sample = tp.name[:-len(TABLE_SUFFIX)] \\
                if tp.name.endswith(TABLE_SUFFIX) else tp.name
            if not RUN_TIME_SUFFIX.search(sample):
                n_no_suffix += 1
            sample = RUN_TIME_SUFFIX.sub("", sample)
            patient = "pt_" + hashlib.md5(sample.encode()).hexdigest()[:6]
            patients.add(patient)
            recs, table_panel = records_from_table(ann, tp)
'''),
    ('''                r.update(result_set=result_set, case=case, config=name)
''',
     '''                r.update(result_set=result_set, case=case, patient=patient,
                         config=name)
'''),
    ('''    print(f"{n_tables} tables, {n_rows} junctions -> {out_path}")
''',
     '''    print(f"{n_tables} tables ({len(patients)} patients), {n_rows} junctions "
          f"-> {out_path}")
    if n_no_suffix:
        print(f"note: {n_no_suffix} table(s) had no run-time suffix in the "
              f"name; each counts as a patient of its own")
'''),
]

DIFF = [
    ('''The listing is patient-derived (coordinates). It goes to stdout; do not paste
it into a tracked file. Sample names are already hashed by the replay.
''',
     '''The summary says for each kind of difference in how many analyses and in how
many patients it lies. One stored table is one analysis; the analyses of one
patient are the same sequencing run cut at different run times, so a
junction in three analyses of one patient has been seen once, not three
times. Count recurrence by patient.

The listing is patient-derived (coordinates). It goes to stdout; do not paste
it into a tracked file. Sample names are already hashed by the replay.
'''),
    ('''def show(row):
    return (f"{row['result_set']} {row['case']} {row['sv_type']} "
''',
     '''def analysis(row):
    return (row["result_set"], row["case"])


def show(row):
    return (f"{row['result_set']} {row.get('patient') or 'pt_unknown'} "
            f"{row['case']} {row['sv_type']} "
'''),
    ('''    a, b = load(args.before), load(args.after)
    counts, lines = Counter(), []
''',
     '''    a, b = load(args.before), load(args.after)
    counts, lines = Counter(), []
    where = {}                      # kind -> (analyses, patients)
    every = list(a.values()) + list(b.values())
    all_analyses = {analysis(r) for r in every}
    all_patients = {r["patient"] for r in every if r.get("patient")}
    patients_known = bool(every) and all(r.get("patient") for r in every)

    def count(kind, row):
        counts[kind] += 1
        analyses, patients = where.setdefault(kind, (set(), set()))
        analyses.add(analysis(row))
        patients.add(row.get("patient", ""))
'''),
    ('''        if ra is None:
            counts["added (junction only in after)"] += 1
''',
     '''        if ra is None:
            count("added (junction only in after)", rb)
'''),
    ('''        if rb is None:
            counts["dropped (junction only in before)"] += 1
''',
     '''        if rb is None:
            count("dropped (junction only in before)", ra)
'''),
    ('''            counts["gained (reportable no -> yes)" if rb["reportable"] == "yes"
                   else "lost (reportable yes -> no)"] += 1
        else:
            kind = "CHANGED"
            counts["changed (reportable unchanged)"] += 1
''',
     '''            count("gained (reportable no -> yes)" if rb["reportable"] == "yes"
                  else "lost (reportable yes -> no)", rb)
        else:
            kind = "CHANGED"
            count("changed (reportable unchanged)", rb)
'''),
    ('''    print(f"before: {len(a)} junctions   after: {len(b)} junctions")
    if not counts:
        print("identical: no junction differs in " + ", ".join(WATCH))
        return 0
    for k, v in sorted(counts.items()):
        print(f"  {v:6d}  {k}")
''',
     '''    print(f"before: {len(a)} junctions   after: {len(b)} junctions")
    replayed = (f"{len(all_analyses)} analyses of {len(all_patients)} patients"
                if patients_known else
                f"{len(all_analyses)} analyses; patients not known (a replay "
                f"file without the patient column)")
    print(f"replayed: {replayed}")
    if not counts:
        print("identical: no junction differs in " + ", ".join(WATCH))
        return 0
    for k, v in sorted(counts.items()):
        analyses, patients = where[k]
        spread = f"in {len(analyses)} of {len(all_analyses)} analyses"
        if patients_known:
            spread += f", {len(patients)} of {len(all_patients)} patients"
        print(f"  {v:6d}  {k:36s} {spread}")
'''),
]

EDITS = {
    "tests/regression/replay_annotations.py": REPLAY,
    "tests/regression/diff_replay.py": DIFF,
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "replay_patient_key_v1",
                          ".patientkey.bak", EDITS))
