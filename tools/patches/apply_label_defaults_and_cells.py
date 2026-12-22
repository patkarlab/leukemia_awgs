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

EDITS = {'assets/small_variant_filters.tsv': [('#   and is not applied until the laboratory decides.\n', '#   and is not applied until the laboratory decides. The values are defaults:\n#   the all-rows table carries every column a rule reads.\n'), ('6\tNO_CALLER_PASS\tno\tn_callers_pass\tlt\t1\tproposed 22 Dec 2026: no caller gives the call its PASS verdict\n7\tLOW_ALT_READS\tno\tbest_alt_reads\tlt\t5\tproposed 22 Dec 2026: fewer than 5 reads with the allele in every caller\n', '6\tNO_CALLER_PASS\tyes\tn_callers_pass\tlt\t1\tswitched on by the laboratory, 22 Dec 2026: no caller gives the call its PASS verdict\n7\tLOW_ALT_READS\tyes\tbest_alt_reads\tlt\t5\tswitched on by the laboratory, 22 Dec 2026: fewer than 5 reads with the allele in every caller\n')], 'bin/check_expected_variants.py': [('row of the all-rows small-variant table. For each, the Filter label of its\n', 'row of the all-rows small-variant table (plain or compressed). For each, the Filter label of its\n'), ('import csv\nimport sys\n', 'import csv\nimport gzip\nimport sys\n'), ('__version__ = "0.1.0"\n', '__version__ = "0.2.0"\n'), ('    with open(args.table, newline="") as fh:\n', '    opener = gzip.open if str(args.table).endswith(".gz") else open\n    with opener(args.table, "rt", newline="") as fh:\n')], 'bin/label_small_variants.py': [('no threshold is written in this script, and no gene or caller is named.\n"""\n', 'no threshold is written in this script, and no gene or caller is named.\n\nNo cell of either table is left empty: a cell without a value is written as\n\'.\', which is stated in a note line of the table. The rules read the cells\nbefore that, and \'.\' is not a number, so it never triggers a numeric rule.\n"""\n'), ('__version__ = "0.1.0"\n', '__version__ = "0.2.0"\nEMPTY = "."\n'), ('        note = f"# label_small_variants.py {__version__}; active rules in order: {active}\\n"\n', '        note = (f"# label_small_variants.py {__version__}; active rules in order: {active}\\n"\n                f"# a cell without a value is written as \'{EMPTY}\'; no cell is empty\\n")\n'), ('            n += 1\n            wa.writerow(row)\n', '            n += 1\n            for k in fields:\n                if not (row.get(k) or "").strip():\n                    row[k] = EMPTY\n            wa.writerow(row)\n')], 'conf/modules.config': [("                       mode: 'copy', pattern: '*.small_variants.{all,pass,filter_counts}.tsv' ]\n", "                       mode: 'copy', pattern: '*.small_variants.{all.tsv.gz,all.tsv.gz.tbi,pass.tsv,filter_counts.tsv}' ]\n")], 'modules/local/label_small_variants.nf': [('// rows (none removed) and the PASS rows. The rules are rows of\n', '// rows (none removed; compressed and indexed by position) and the PASS rows\n// (plain). The rules are rows of\n'), ('    tuple val(meta), path("${meta.id}.small_variants.all.tsv"),           emit: all\n', '    tuple val(meta), path("${meta.id}.small_variants.all.tsv.gz"),        emit: all\n    tuple val(meta), path("${meta.id}.small_variants.all.tsv.gz.tbi"),    emit: all_index\n'), ('\n    cat <<-END_VERSIONS > versions.yml\n', '\n    # All rows: compressed, indexed by position (columns chrom and pos; the\n    # note lines and the header line are skipped by the index).\n    cols=\\$(grep -v \'^#\' ${meta.id}.small_variants.all.tsv | head -1 | cut -f2,3 || true)\n    if [ "\\$cols" != "\\$(printf \'chrom\\\\tpos\')" ]; then\n        echo "ERROR: columns 2 and 3 of the all-rows table are not chrom and pos" >&2\n        exit 1\n    fi\n    skip=\\$(( \\$(grep -c \'^#\' ${meta.id}.small_variants.all.tsv || true) + 1 ))\n    bgzip -f ${meta.id}.small_variants.all.tsv\n    tabix -f -s 2 -b 3 -e 3 -S \\$skip ${meta.id}.small_variants.all.tsv.gz\n\n    # Test on the output: no empty cell in either table.\n    check_table_cells.py --table ${meta.id}.small_variants.all.tsv.gz\n    check_table_cells.py --table ${meta.id}.small_variants.pass.tsv\n\n    cat <<-END_VERSIONS > versions.yml\n'), ("        label_small_variants.py: \\$(label_small_variants.py --version | awk '{print \\$NF}')\n    END_VERSIONS\n", "        label_small_variants.py: \\$(label_small_variants.py --version | awk '{print \\$NF}')\n        check_table_cells.py: \\$(check_table_cells.py --version | awk '{print \\$NF}')\n        tabix: \\$(tabix --version | head -1 | awk '{print \\$NF}')\n    END_VERSIONS\n"), ('    touch ${meta.id}.small_variants.all.tsv ${meta.id}.small_variants.pass.tsv ${meta.id}.small_variants.filter_counts.tsv\n', '    touch ${meta.id}.small_variants.all.tsv.gz ${meta.id}.small_variants.all.tsv.gz.tbi ${meta.id}.small_variants.pass.tsv ${meta.id}.small_variants.filter_counts.tsv\n')], 'tests/test_label_small_variants.py': [('    check("no number never triggers", a["90"]["Filter"] == "PASS" and a["90"]["best_alt_reads"] == "")\n', '    check("no number never triggers", a["90"]["Filter"] == "PASS" and a["90"]["best_alt_reads"] == ".")\n'), ('    notes = [l for l in (tmp / "all.tsv").read_text().splitlines() if l.startswith("#")]\n    check("notes kept, rules stated", notes[0] == "# note" and "active rules in order" in notes[1] and "LOW_CALLERS" not in notes[1])\n', '    notes = [l for l in (tmp / "all.tsv").read_text().splitlines() if l.startswith("#")]\n    body = [l.split("\\t") for l in (tmp / "all.tsv").read_text().splitlines() if not l.startswith("#")]\n    check("no empty cell in the all-rows table", all(c.strip() for r in body for c in r) and\n          len({len(r) for r in body}) == 1)\n    check("empty cells of the input read \'.\'", a["20"]["two_FILTER"] == "." and a["10"]["cl_SIG"] == ".")\n    check("the empty-cell word is stated in a note", any("no cell is empty" in l for l in notes))\n    cells = REPO / "bin" / "check_table_cells.py"\n    q = subprocess.run([sys.executable, str(cells), "--table", str(tmp / "all.tsv")], capture_output=True, text=True)\n    check("output test passes on the all-rows table", q.returncode == 0, q.stderr)\n    q = subprocess.run([sys.executable, str(cells), "--table", str(tmp / "pass.tsv")], capture_output=True, text=True)\n    check("output test passes on the PASS table", q.returncode == 0, q.stderr)\n    q = subprocess.run([sys.executable, str(cells), "--table", str(tmp / "t.tsv")], capture_output=True, text=True)\n    check("output test fails on a table with empty cells and names the columns",\n          q.returncode == 1 and "cl_SIG" in q.stderr, q.stderr[-300:])\n    import gzip\n    with gzip.open(tmp / "all.tsv.gz", "wt") as gz:\n        gz.write((tmp / "all.tsv").read_text())\n    q = subprocess.run([sys.executable, str(cells), "--table", str(tmp / "all.tsv.gz")], capture_output=True, text=True)\n    check("output test reads a compressed table", q.returncode == 0, q.stderr)\n    q = subprocess.run([sys.executable, str(CHECK), "--table", str(tmp / "all.tsv.gz"), "--expected", str(tmp / "expgz.tsv"),\n                        "--sample", "S", "--out", str(tmp / "egz.tsv")], capture_output=True, text=True) if (\n        (tmp / "expgz.tsv").write_text("sample\\tgene\\tprotein\\nS\\tGENEA\\tp.Xaa1Yaa\\n")) else None\n    check("expected-variant check reads the compressed table", q.returncode == 0 and\n          table(tmp / "egz.tsv")[0]["Filter"] == "PASS", q.stderr)\n    check("notes kept, rules stated", notes[0] == "# note" and "active rules in order" in notes[1] and "LOW_CALLERS" not in notes[1])\n')]}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "label_cells_v1", ".labelcells.bak", EDITS))
