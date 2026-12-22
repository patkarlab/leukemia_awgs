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


## Germline (part C)

Limit: regression and scratch runs only. Every sample is a tumour with no
matched normal, so nothing below proves a germline origin; the tables say so
on every row. The wording of the flag is "possible germline", nothing
stronger.

### What runs now on aWGS_AL_v2 (legacy panels unchanged)

| step | where | commit |
|---|---|---|
| the panel's 91 germline-role genes as a table derived from the bundle's gene table (MD5 of the source in its header, `--check` reproduces it) | `bin/derive_gene_roles.py`, `assets/aWGS_AL_v2_germline_genes.tsv`, panel key `germline_genes` | 0f271d9, ca8cab5 |
| column `germline_role_gene` and flag `possible_germline` (with `possible_germline_evidence`) on every row of the all-rows and PASS tables; no row moved or dropped, Filter unchanged | LABEL_SMALL_VARIANTS, `assets/small_variant_flags.tsv` | 0f271d9 |
| germline candidates table: every Clair3 call in those genes, with zygosity, phase set and haplotype from the phased call file, and all annotation columns | GERMLINE_CANDIDATES, `assets/germline_candidate_rules.tsv` | 81f6d07 |
| structural variants with a breakend inside such a gene, or a deletion or duplication spanning one | GERMLINE_GENE_SV | 81f6d07 |

`params.germline_disclosure` (default true) writes neither table when false.
The flag in the small-variant tables is a caution on a somatic row and is not
switched by it.

### For the laboratory to decide

- The two allele-fraction values of the flag: 0.30 to 0.70, and 0.85 or
  above. Measured on the three samples: of the common autosomal sites Clair3
  genotypes heterozygous at 20 reads or more, 96 to 99% lie between 0.30 and
  0.70 (5th to 95th percentile 0.34 to 0.63; widest in the acute myeloid
  sample); of those it genotypes homozygous, 96 to 97% lie at 0.85 or above.
- Three further rules are in the flags table, not active: the germline
  verdict of DeepSomatic, the non-somatic verdict of ClairS-TO, and presence
  in gnomAD.
- Whether `germline_disclosure` should default to true.

### Scratch results (B-lymphoblastic / acute myeloid / mixed phenotype)

- PASS rows carrying the flag: 12 of 15, 17 of 17, 23 of 28. The known
  somatic NRAS p.Gln61His carries it: at 49 to 90% blasts a clonal
  heterozygous somatic variant has the allele fraction of a germline one.
  The flag is a caution on the row, not a finding.
- Germline candidates: 9,396 / 9,354 / 9,342 rows; 17 / 29 / 19 in the
  selection; 4 / 2 / 3 with Filter PASS; none with a ClinVar pathogenic or
  likely pathogenic classification. About 53 to 55% of the rows are phased.
- Structural rows in these genes: 117 / 114 / 106; reportable 12 / 2 / 2.

### Open (phase 6 of the brief, not done here)

- Intragenic deletions and duplications and loss of heterozygosity in these
  genes: copy number is parked (first section of this note).
- Read-level handling of pseudogene and gene-conversion alleles.
- Genetic rescue in bone marrow failure and the clonal haematopoiesis
  markers of aplastic anaemia; both need copy number and allelic state.
- The reproduction of the gene table from the bundle is checked by
  `bin/derive_gene_roles.py --check`, by hand: the bundle is not in the
  repository, so the pipeline's own gate checks the table's checksum only.
- The two processes have run under Nextflow as stubs only; their scripts ran
  by hand on the three samples. First real run: the closing run of the phase.

## Correction of 22 Dec 2026: two rules only (supersedes the rule and flag text of parts B and C above)

Decision: no hard filtering and no evidence rules; the reader decides germline
or somatic, pathogenic or benign. Wherever the sections above describe
NO_CALLER_PASS, LOW_ALT_READS, LOW_CALLERS, the ClinVar benign label,
OFF_PANEL or EXCLUDED_LOCUS as labels, the column Filter_all, the selection
table or the flag possible_germline, that text is history: all of it is
removed from code, assets, parameters and tests (commit "Small variants: two
rules only").

As built:

- `assets/small_variant_filters.tsv` holds the two rules, taken from the
  targeted pipeline's variant filter. (1) common: highest population frequency
  above 0.01 (gnomAD v4.1 genomes and exomes, every population); no frequency
  is never common; tried first. (2) non-exonic: no consequence of the kept set
  of 14 terms, unless ClinVar reads Pathogenic or Likely_pathogenic.
- Filter has three values: PASS, common, non-exonic. The all-rows table is
  otherwise as before (compressed, indexed, no empty cell).
- The PASS table is the PASS rows with every column: each caller's verdict,
  reads, depth and fraction; panel membership and excluded locus are columns.
- OncoVI and the outside services receive exactly the PASS rows.
- The germline candidates table is the PASS rows of the genes with the
  germline role, whichever caller calls them, with the tumour-sample statement
  on each row. No column interprets origin.
- Columns that are arithmetic over the callers and stay: n_callers_pass,
  best_alt_reads, best_depth, best_allele_fraction. The per-service
  differs-from-VEP columns stay (decision 4 of the earlier message).

Regression on the three December samples (scratch run of the real scripts,
services live; limit: regression only, truth is the laboratory's to judge):

| sample | PASS before | PASS now | of these on panel genes | common | non-exonic | germline candidates |
|---|---|---|---|---|---|---|
| B-lymphoblastic | 15 | 171 | 32 | 268,191 | 18,886 | 6 |
| acute myeloid | 17 | 282 | 119 | 269,578 | 20,576 | 6 |
| mixed phenotype | 28 | 178 | 48 | 266,030 | 20,948 | 7 |

No row is PASS through the ClinVar exception in these samples. Every known
variant reads PASS: in the acute myeloid case NRAS p.Gln61His, PAX5
p.Ile289Phe, FLT3 p.Ala352Pro, KDM6B p.Ser271Gly, SETBP1 p.Glu1403Asp (all
three callers); in the mixed phenotype case FLT3 p.Asp835Glu (three callers)
and WT1 p.Thr382ArgfsTer9 (Clair3 alone).

Open: PASS now includes rows of genes outside the panel (calls come from the
whole genome; on_panel is a column). Synonymous variants are in the kept set
as in the targeted pipeline (about a third of the PASS rows). The old
Clair3-only path still feeds the report; retired in the reporting phase.
`germline_disclosure` defaults to true; not yet confirmed.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patchlib  # noqa: E402

EDITS = {'conf/modules.config': [('    }\n    withName: PGX_ENGINE_FACTS {\n', '    }\n    withName: SPARSH_MULTIOME {\n        publishDir = [ path: { "${params.outdir}/addons/sparsh_multiome/${meta.id}" },\n                       mode: \'copy\', pattern: \'*.{sparsh_multiome.status.tsv,sparsh_multiome}\' ]\n    }\n    withName: PGX_ENGINE_FACTS {\n')], 'main.nf': [('        --skip_report --skip_igv\n\n', '        --skip_report --skip_igv\n\n    OPTIONAL TABLES AND ADD-ONS\n        --pharmacogenomics false  No pharmacogenomics table (on by default\n                                  for a panel that names pgx_entries)\n        --germline_disclosure false  No germline candidates table\n        --sparsh_multiome         SPARSH multiome on the hg38 alignment\n                                  (off by default; research use)\n        --sparsh                  The SPARSH classifier: not wired, stops\n                                  the run with the reason\n\n')], 'nextflow.config': [("    conda_oncovi    = '/goast/leukemia_awgs_refs/envs/oncovi'\n\n", "    conda_oncovi    = '/goast/leukemia_awgs_refs/envs/oncovi'\n    // The environment of the SPARSH multiome add-on (the tool's own\n    // envs/ file; python, torch, pysam).\n    conda_sparsh_multiome = '/home/hemat/anaconda3/envs/sparsh_multiome_v043'\n\n"), ('\n    // ===== Pharmacogenomics (a panel whose block names pgx_entries) =====\n', '\n    // ===== Methylation add-ons (optional, off by default, research use) =====\n    // Both read the modified-base tags (MM, ML) of the hg38 alignment. An\n    // alignment without them gives "not assessed: no methylation calls" and\n    // the run goes on.\n    // sparsh: the classifier. Not wired: true stops the run at its start\n    // with the reason (docs/SPARSH_INTERFACE_REQUESTS.md).\n    sparsh                    = false\n    // sparsh_multiome: virtual expression, signatures and subtype.\n    sparsh_multiome           = false\n    // The tool, as a pinned external dependency: a checkout that must be the\n    // commit of the pin table with no file changed, and a weights folder\n    // that must hold exactly the files of the checksum table.\n    sparsh_multiome_dir       = \'/goast/leukemia_awgs_refs/sparsh_multiome/v0.5.9\'\n    sparsh_multiome_pin       = "${projectDir}/assets/sparsh_multiome_pin.tsv"\n    sparsh_multiome_weights   = \'/goast/leukemia_awgs_refs/sparsh_multiome/weights_2026-12-22\'\n    sparsh_multiome_weights_table = "${projectDir}/assets/sparsh_multiome_weights.tsv"\n    // modkit, which the tool calls to read the modified-base tags.\n    sparsh_multiome_modkit    = \'/home/hemat/anaconda3/envs/sparsh_multiome/bin/modkit\'\n    // Primary alignments read by the input gate before the tool is started.\n    methylation_gate_reads    = 20000\n    // Written on the status row of every add-on result.\n    addon_use_note            = \'research use only: this result does not feed the classification\'\n\n    // ===== Pharmacogenomics (a panel whose block names pgx_entries) =====\n')], 'workflows/al_awgs.nf': [("include { PGX           } from '../subworkflows/local/pharmacogenomics.nf'\ninclude { IGV_SNAPSHOTS } from '../modules/local/igv_snapshots.nf'\n", "include { PGX           } from '../subworkflows/local/pharmacogenomics.nf'\ninclude { SPARSH_MULTIOME } from '../modules/local/sparsh_multiome.nf'\ninclude { IGV_SNAPSHOTS } from '../modules/local/igv_snapshots.nf'\n"), ('            HG38_TRACK.out.clair3_calls, HG38_TRACK.out.clair3_phased)\n    }\n', '            HG38_TRACK.out.clair3_calls, HG38_TRACK.out.clair3_phased)\n    }\n\n    // Methylation add-ons. Optional, off by default, research use: neither\n    // feeds any other step. Both read the modified-base tags of the reads,\n    // which the hg38 alignment keeps and the T2T alignment does not.\n    //\n    // The classifier (--sparsh) has no pinned checkout this pipeline can\n    // call yet: the switch stops the run at its start and says why, so that\n    // nobody takes a run without the classifier for a run with it\n    // (docs/SPARSH_INTERFACE_REQUESTS.md).\n    if (params.sparsh) {\n        error "--sparsh: the classifier is not wired. No pinned checkout of it is available to this " +\n              "pipeline (docs/SPARSH_INTERFACE_REQUESTS.md). Run without --sparsh; --sparsh_multiome is available."\n    }\n    if (params.sparsh_multiome) {\n        if (params.skip_hg38_track) {\n            error "--sparsh_multiome reads the hg38 alignment: it cannot run with --skip_hg38_track."\n        }\n        SPARSH_MULTIOME(\n            HG38_TRACK.out.hg38_bam_bai,\n            file(params.sparsh_multiome_pin,           checkIfExists: true),\n            file(params.sparsh_multiome_weights_table, checkIfExists: true)\n        )\n    }\n')]}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "METHYLATION_ADDON_WIRING_APPLIED", ".pre_addon_wiring.bak", EDITS))
