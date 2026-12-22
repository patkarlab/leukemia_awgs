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

### Decisions of 22 Dec 2026 on part B, as applied

| decision | what changed | commit |
|---|---|---|
| a ClinVar oncogenicity (oncogenic, likely oncogenic) or any somatic clinical impact entry keeps a row in the selection whatever its frequency | `assets/small_variant_selection.tsv`, rule kind `always_present` | 48700e7 |
| OncoVI's value columns read "not scored" on every unscored row | `bin/score_oncovi.py` | 48700e7 |
| NO_CALLER_PASS and LOW_ALT_READS (fewer than 5) active by default | `assets/small_variant_filters.tsv` | 0c8d0cf |
| no empty cell in the all-rows table ('.' where there is no value), with a test on the output | `bin/label_small_variants.py`, new `bin/check_table_cells.py`, run by the module on both tables | 0c8d0cf |
| all-rows table compressed and indexed by position; PASS table plain | `<id>.small_variants.all.tsv.gz` and `.tbi`, about 46 MB per sample instead of 460 MB | 0c8d0cf |
| per service: transcript and consequence it assumed, and a flag where that differs from VEP | four columns per service, one rule (`compare` in `bin/query_variant_services.py`) | 6114474 |
| OncoVI clone checked against the pin at the start of the step | `assets/oncovi_pin.tsv`, `bin/check_pinned_clone.py` | d87100e |

Scratch results on the three samples (B-lymphoblastic / acute myeloid / mixed
phenotype), regression only:

- Selection 211 / 312 / 224 rows (was 199 / 289 / 215). The 12 / 23 / 9 rows
  added are all common variants that carry a somatic clinical impact entry
  in ClinVar; their entries read "Tier IV - Benign/Likely benign" (29),
  "no classification for the single variant" (12) and "Tier III - Unknown"
  (3). No row was added through an oncogenicity entry.
- PASS rows 15 / 17 / 28 (were 19 / 83 / 34). Every known variant keeps PASS:
  NRAS p.Gln61His, PAX5 p.Ile289Phe, FLT3 p.Ala352Pro, KDM6B p.Ser271Gly and
  SETBP1 p.Glu1403Asp in the acute myeloid sample; FLT3 p.Asp835Glu and the
  WT1 frameshift p.Thr382ArgfsTer9 (PASS verdict of one caller, 14 reads of
  59) in the mixed phenotype sample. Most of the rows that leave PASS in the
  acute myeloid sample are calls in DUX4 with one or two reads.
- Two rows that OncoVI scores "Likely Oncogenic" leave PASS and stay in the
  all-rows table with their label: a DDX10 frameshift in the acute myeloid
  sample (21 reads of 51; reported by DeepSomatic alone, with its germline
  verdict; NO_CALLER_PASS) and FLT3 p.Asp835Tyr in the mixed phenotype sample
  (2 reads of 38, DeepSomatic alone; LOW_ALT_READS; OncoKB "Oncogenic").
- Selected rows flagged as differing from VEP by at least one service:
  13 / 23 / 16, none a PASS row. By service: VariantValidator 0 / 0 / 0,
  GeneBe 11 / 18 / 14, MobiDetails 0 / 0 / 0, OncoKB 3 / 5 / 2. Nearly all
  come from the service reading the variant on another transcript. Four are
  on the same transcript: OncoKB reads an intronic variant near a splice site
  as a splice-region variant where VEP does not; three of these are the rows
  OncoKB calls "Likely Oncogenic" (finding 5 above), which is why. "Not
  compared" is frequent and expected: MobiDetails holds about a quarter of
  the selected variants, and OncoKB states a consequence only for genes it
  curates.
- OncoVI clone: at the pinned commit, no tracked file changed. The two files
  that differ are added files, the decompressed copies of two resource files
  the commit holds compressed. The check passes as "pin plus the 2 recorded
  added files".

### Open, for the laboratory

- **The earlier Clair3-only path (VEP_ANNOTATE_CLAIR3, FILTER_AL_REPORT) still
  runs beside the new one on aWGS_AL_v2 and still feeds the report on this
  panel. It is retired in the reporting phase.** Until then the report does
  not show the union tables.
- "Any somatic clinical impact entry" brings common polymorphisms into the
  selection (previous section). If only some tiers should do that, the rule
  is one row of the selection table.
- The difference flag ignores the version of a transcript (NM_x.4 against
  NM_x.5 is the same transcript to the rule); both versions are in the
  columns.
- The services, DeepSomatic and OncoVI steps have not yet run under Nextflow
  (previous section "Not yet run for real").
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patchlib  # noqa: E402

EDITS = {'conf/modules.config': [('    }\n    withName: ICHORCNA {\n', '    }\n    withName: GERMLINE_CANDIDATES {\n        publishDir = [ path: { "${params.outdir}/hg38/calls/germline/${meta.id}" },\n                       mode: \'copy\', pattern: \'*.germline_candidates*.tsv\' ]\n    }\n    withName: GERMLINE_GENE_SV {\n        publishDir = [ path: { "${params.outdir}/t2t/germline/${meta.id}" },\n                       mode: \'copy\', pattern: \'*.germline_gene_sv.tsv\' ]\n    }\n    withName: ICHORCNA {\n')], 'nextflow.config': [('    expected_variants         = null\n\n', '    expected_variants         = null\n    // Germline candidates tables (tumour sample, no matched normal). The\n    // switch follows the laboratory\'s consent policy: false writes neither\n    // table. The flag possible_germline of the small-variant tables is a\n    // caution on a somatic row and is not switched by it.\n    germline_disclosure       = true\n    germline_candidate_rules  = "${projectDir}/assets/germline_candidate_rules.tsv"\n\n')], 'subworkflows/local/hg38_track.nf': [("include { CHECK_EXPECTED_VARIANTS } from '../../modules/local/check_expected_variants.nf'\ninclude { panelPath           } from './utils.nf'\n", "include { CHECK_EXPECTED_VARIANTS } from '../../modules/local/check_expected_variants.nf'\ninclude { GERMLINE_CANDIDATES } from '../../modules/local/germline_candidates.nf'\ninclude { panelPath           } from './utils.nf'\n"), ('                                        file(params.expected_variants, checkIfExists: true))\n            }\n        }\n    }\n', '                                        file(params.expected_variants, checkIfExists: true))\n            }\n\n            // Germline candidates, for a panel whose block names\n            // germline_genes: the rows of the all-rows table in those genes\n            // that the germline caller calls, with zygosity and phase. A\n            // tumour sample with no matched normal: the table proves no\n            // origin and says so on every row. Written only while\n            // params.germline_disclosure is true. A sample without a phased\n            // call file keeps its table; the phase cells say why.\n            if (params.germline_disclosure) {\n                GERMLINE_CANDIDATES(\n                    ch_small_variants\n                        .join(CLAIR3_PHASED.out.phased, by: 0, remainder: true)\n                        .filter { row -> row[1] != null && params.panels[row[0].panel]?.germline_genes }\n                        .map { row ->\n                            def phased = row.size() > 3 && row[2]\n                                ? [row[2], row[3]]\n                                : [file("${projectDir}/assets/NO_FILE", checkIfExists: true)]\n                            tuple(row[0], row[1], phased,\n                                  file(params.panels[row[0].panel].germline_genes, checkIfExists: true))\n                        },\n                    file(params.germline_candidate_rules, checkIfExists: true),\n                    file(params.small_variant_callers,    checkIfExists: true),\n                    file(params.hg38_fasta, checkIfExists: true),\n                    file(params.hg38_fai,   checkIfExists: true)\n                )\n            }\n        }\n    }\n')], 'subworkflows/local/t2t_track.nf': [("include { MERGE_TRANSLOCATIONS } from '../../modules/local/merge_translocations.nf'\ninclude { QC_ONTARGET          } from '../../modules/local/qc_ontarget.nf'\n", "include { MERGE_TRANSLOCATIONS } from '../../modules/local/merge_translocations.nf'\ninclude { GERMLINE_GENE_SV     } from '../../modules/local/germline_gene_sv.nf'\ninclude { QC_ONTARGET          } from '../../modules/local/qc_ontarget.nf'\n"), ('                                 file(params.dispersed_anchors, checkIfExists: true))\n        }\n', '                                 file(params.dispersed_anchors, checkIfExists: true))\n\n            // Structural variants that touch a gene with the germline role\n            // of the panel design, for a panel whose block names\n            // germline_genes and while params.germline_disclosure is true.\n            // Rows of the annotated table, none dropped for its support.\n            if (params.germline_disclosure) {\n                GERMLINE_GENE_SV(\n                    JUNCTION_EVIDENCE.out.annotated\n                        .filter { meta, table -> params.panels[meta.panel]?.germline_genes }\n                        .map    { meta, table ->\n                            tuple(meta, table,\n                                  file(params.panels[meta.panel].germline_genes, checkIfExists: true)) },\n                    file(params.germline_candidate_rules, checkIfExists: true)\n                )\n            }\n        }\n')]}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "germline_tables_v1", ".germtables.bak", EDITS))
