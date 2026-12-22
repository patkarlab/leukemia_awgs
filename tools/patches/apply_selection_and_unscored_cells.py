#!/usr/bin/env python3
"""
# Handoff: tool outputs on aWGS_AL_v2 (in progress)

Branch `overhaul/v0.2`. Nothing pushed. This note is written as the phase goes;
sections are added as each part closes.

Limit of every statement below: regression only. Calls are reported; which are
true is for the laboratory to judge against its orthogonal results.

## Copy number

### 1. ichorCNA reports tumour fraction 0 on all three validation samples (open, parked 22 Dec 2026)

Nothing in ichorCNA or its settings was changed. ICHORKARYO, the karyotype
plots and GENEBAF are not ported. Four decisions are open (below).

**Cause.** The ichorCNA run script (`runIchorCNA.R`, 0.4.0) sets the normal
fraction to 1, which prints as tumour fraction 0, when on the training
chromosomes the largest altered segment has 50 bins or fewer
(`--minSegmentBins`) and 5% or less of the bins are altered
(`--altFracThreshold`). The pipeline trains on the even chromosomes only
(`params.ichorcna_chrtrain`).

- Acute myeloid case: the only event is the loss of chromosome 7, which is not
  a training chromosome, so nothing counts as altered.
- B-lymphoblastic case: the only event is a 27 Mb loss on distal 4q (27 bins,
  2% of the bins), below both limits.
- Mixed phenotype case: no segment is called; 0 is the only possible output.

The segments are called the same in every variant below; only the reported
fraction changes.

**Scratch fits on the run's own bin counts** (tumour fraction):

| setting | acute myeloid (49% blasts) | B-lymphoblastic (90%) | mixed phenotype (89%) |
|---|---|---|---|
| as run (even chromosomes) | 0 | 0 | 0 |
| train on all autosomes | 0.89 | 0 | 0 |
| all autosomes, limits lowered to 5 bins and 0.1% | 0.89 | 0.77 | 0 |
| even chromosomes, limits off | 0 | 0.77 | 0 |
| started from 1 minus blasts, estimated | 0.89 | 0.77 | 0 |
| fixed at 1 minus blasts | 0.49 | 0.90 | 0 (printed although the fit was fixed at 0.89) |

Starting the fit from the blast percentage changes nothing. Fixing it there
returns the number put in, and the reset rule still prints 0 when no segment
is altered.

**Chromosome 7 in the acute myeloid case.**

- Depth: log2 ratio -0.85 over all 158 bins, 1.11 copies on average, one copy
  in 89% of cells.
- Allele fractions (Clair3 single-nucleotide calls at depth 20 or more, 11,308
  sites on chromosome 7): 2% lie between 0.35 and 0.65, against 59% on the
  other autosomes; the major-allele group has median 0.906, one copy in 90% of
  cells. The minor-allele group (median 0.19) is biased upward because the
  caller misses the lowest fractions and is not relied on.
- Known results: FISH 95%; blasts 49%.

**Consequences for a purity rule.** The blast percentage is not the clone
fraction (49% against about 90% here). A leukaemia without a chromosomal copy
change gives ichorCNA nothing to estimate from, so 0 means "not estimable",
not "no tumour". The IKZF1 deletion of the B-lymphoblastic case (51 kb) is far
below the 1 Mb bins and comes from the structural and gene-level calls.

**Open decisions (laboratory).**

1. Training set: all autosomes, or the even chromosomes as now.
2. Reset rule: keep 50 bins and 5%, or lower them.
3. Wording when no segment is altered: "not estimable from copy number"
   instead of 0.
4. Blast percentage: left out of the fit, a start value, or a fixed value.

Scratch files: `/goast/tmp/claude_phase1/ichor/` (run script, per-setting
output, allele-fraction script).

### 2. Gene-level copy number reference (decided 22 Dec 2026, not yet done)

No panel of normals exists. The run-mate route stays; every output is to be
labelled "run-mate reference, no panel of normals" and the reference becomes a
parameter.

## Small variants (part B), built on the design of the targeted pipeline

Limit of everything below: regression and scratch runs only. Which calls are
true is the laboratory's to judge against its own results.

### What runs now on aWGS_AL_v2 (legacy panels unchanged)

| step | process | commit |
|---|---|---|
| every record of Clair3, ClairS-TO and DeepSomatic, one row per variant | DEEPSOMATIC, UNION_SMALL_VARIANTS | 7fcf79e |
| gnomAD v4.1 and ClinVar by exact allele (self-tested), VEP 113, all-rows table, selection label | ANNOTATE_SMALL_VARIANTS | 8da3014 |
| OncoVI on the selection | SCORE_ONCOVI | 21cd08f |
| VariantValidator, GeneBe, MobiDetails, OncoKB on the selection, shared cache | QUERY_VARIANT_SERVICES | 24acc03 |
| Filter label, all-rows and PASS tables | LABEL_SMALL_VARIANTS | 2728309 |
| optional expected-variant check | CHECK_EXPECTED_VARIANTS | 3b21294 |

No step removes a row. Rows per sample in the scratch runs: 287,248
(B-lymphoblastic), 290,436 (acute myeloid), 287,156 (mixed phenotype), in and
out of every step. Selection: 199 / 289 / 215 rows.

Reference data, outside the repository, each with a VERSION.tsv:
`/goast/leukemia_awgs_refs/gnomad/v4.1_panel_AL_v2_2026-12-22` (3.6 GB),
`/goast/leukemia_awgs_refs/clinvar/2026-12-22` (file date 15 Dec 2026),
`/goast/leukemia_awgs_refs/service_cache` (26 MB),
`/goast/leukemia_awgs_refs/envs/oncovi` (OncoVI's own environment).

To have the service credentials in the run, start it as
`bin/with_service_credentials.py -- nextflow run ...`; without them GeneBe and
OncoKB read "not assessed" and nothing fails.

### Not yet run for real

The six processes have run under Nextflow as stubs only. Their scripts ran by
hand, in order, on the three samples. The first real run is the closing run of
this phase.

### Findings

1. ClairS-TO published nothing on any panel (directory output declared beside
   its files). Fixed in 7fcf79e.
2. VEP's cache missed 457 of 4,357 gnomAD v4.1 records sampled (all rare);
   the extract returns all of them. VEP's clinical-significance field is not
   specific to the allele and is no longer carried.
3. Clair3 and ClairS-TO report 43 to 46 rows per sample up to 34 bp past
   interval ends. The gnomAD extract is padded by 1 kb, and a row outside the
   regions of an extract reads "not assessed", never "absent".
4. OncoVI stops on a protein notation it cannot read; the step isolates such a
   row and scores the rest.
5. OncoKB calls two intronic indels of the acute myeloid sample "Likely
   Oncogenic" through its genomic-change lookup; shown as OncoKB gives it.

### Open, for the laboratory

- The two proposed rules (NO_CALLER_PASS; LOW_ALT_READS below 5) are in the
  filters table, not active.
- Whether a ClinVar oncogenicity or somatic-impact entry should also keep a
  common variant in the selection (today only the germline terms do).
- OncoVI's three value columns are empty on rows that were not scored (the
  status column carries the reason); the service columns carry the words in
  every cell. Say if OncoVI's should match.
- The earlier Clair3-only path (VEP_ANNOTATE_CLAIR3, FILTER_AL_REPORT) still
  runs beside the new one on aWGS_AL_v2 and still feeds the report. Retiring
  it on this panel belongs to the reporting phase.
- The all-rows table is about 460 MB per sample (141 columns).
- OncoVI's clone differs from its pinned commit in two files (not ours).
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patchlib  # noqa: E402

EDITS = {'assets/small_variant_selection.tsv': [('#    column named under always holds one of the listed terms).\n', '#    column named under always holds one of the listed terms, or a column\n#    named under always_present has any value).\n'), ('always\tclinvar_CLNSIG\tConflicting_classifications_of_pathogenicity\n', 'always\tclinvar_CLNSIG\tConflicting_classifications_of_pathogenicity\nalways\tclinvar_ONC\tOncogenic\nalways\tclinvar_ONC\tLikely_oncogenic\nalways_present\tclinvar_SCI\t\n')], 'bin/score_oncovi.py': [('  oncovi_status   "scored", or "not scored: <reason>"\n\n', '  oncovi_status   "scored", or "not scored: <reason>"\nOn a row that was not scored the three value columns read "not scored"; no\ncell is left empty.\n\n'), ('__version__ = "0.1.0"\n', '__version__ = "0.2.0"\n'), ('OUT_COLS = ["oncovi_points", "oncovi_classification", "oncovi_criteria", "oncovi_status"]\n\n', 'OUT_COLS = ["oncovi_points", "oncovi_classification", "oncovi_criteria", "oncovi_status"]\nNOT_SCORED = "not scored"\n\n'), ('                return {key_of(rows[0]): ("", "", "",\n', '                return {key_of(rows[0]): (NOT_SCORED, NOT_SCORED, NOT_SCORED,\n'), ('                ("", "", "", "not scored: OncoVI returned no result for this row")\n', '                (NOT_SCORED, NOT_SCORED, NOT_SCORED,\n                 "not scored: OncoVI returned no result for this row")\n'), ('                v = results.get(key_of(r)) or ("", "", "", "not scored: no result")\n', '                v = results.get(key_of(r)) or (NOT_SCORED,) * 3 + ("not scored: no result",)\n'), ('                v = ("", "", "", f"not scored: not in the selection ({r[\'selection_reason\']})")\n', '                v = (NOT_SCORED,) * 3 + (f"not scored: not in the selection ({r[\'selection_reason\']})",)\n')], 'bin/small_variant_table.py': [('__version__ = "0.1.0"\n', '__version__ = "0.2.0"\n'), ('    sel = {"consequence": set(), "present": [], "max": None, "always": []}\n', '    sel = {"consequence": set(), "present": [], "max": None, "always": [], "always_present": []}\n'), ('            sel["always"].append((col, val))\n        else:\n', '            sel["always"].append((col, val))\n        elif rule == "always_present":\n            sel["always_present"].append(col)\n        else:\n'), ('                return "yes", f"selected whatever the frequency: {acol} {term}"\n        return "no", f"not selected: {col} {freq:.4g} above {limit:g}"\n', '                return "yes", f"selected whatever the frequency: {acol} {term}"\n        for acol in sel["always_present"]:\n            if row.get(acol, "") not in ("", "."):\n                return "yes", f"selected whatever the frequency: entry in {acol}"\n        return "no", f"not selected: {col} {freq:.4g} above {limit:g}"\n')], 'tests/test_score_oncovi.py': [('          and "STOP" in out[7]["oncovi_status"] and out[7]["oncovi_classification"] == "", out[7]["oncovi_status"])\n', '          and "STOP" in out[7]["oncovi_status"] and out[7]["oncovi_classification"] == "not scored", out[7]["oncovi_status"])\n    check("no empty cell in the tool\'s columns", all(\n        r[c] != "" for r in out for c in ("oncovi_points", "oncovi_classification", "oncovi_criteria", "oncovi_status")))\n    check("unscored rows say so in every value cell", all(\n        r["oncovi_points"] == r["oncovi_classification"] == r["oncovi_criteria"] == "not scored"\n        for r in out if r["oncovi_status"] != "scored"))\n')], 'tests/test_small_variant_annotation.py': [('\n    # an "always" term keeps a common variant in the selection\n', '\n    # a column named under always_present keeps a common variant whatever its value\n    (tmp / "sel3.tsv").write_text((tmp / "sel.tsv").read_text() + "always_present\\tcl_REV\\t\\n")\n    subprocess.run([sys.executable, str(TABLE), "--in-vcf", str(tmp / "v.vcf"), "--sources-table",\n                    str(tmp / "sources.tsv"), "--selection-table", str(tmp / "sel3.tsv"),\n                    "--sample", "S", "--out", str(tmp / "t3.tsv")], check=True, capture_output=True)\n    body3 = [l.split("\\t") for l in (tmp / "t3.tsv").read_text().splitlines() if not l.startswith("#")]\n    t3 = {(int(x[2]), x[3], x[4]): dict(zip(body3[0], x)) for x in body3[1:]}\n    check("always_present keeps a common variant", t3[(500, "C", "G")]["in_selection"] == "yes" and\n          t3[(500, "C", "G")]["selection_reason"] == "selected whatever the frequency: entry in cl_REV",\n          t3[(500, "C", "G")]["selection_reason"])\n    check("always_present changes nothing else", all(\n        t3[k]["in_selection"] == t[k]["in_selection"] for k in t if k != (500, "C", "G")))\n\n    # an "always" term keeps a common variant in the selection\n')]}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "selection_unscored_v1", ".selcells.bak", EDITS))
