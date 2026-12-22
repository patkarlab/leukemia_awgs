#!/usr/bin/env python3
"""
# Handoff: tool outputs on aWGS_AL_v2

Branch `overhaul/v0.2`, tip 04b7e53 before this note's last commit. Nothing
pushed, no history rewritten. The note was written as the phase went, part by
part; the closing run and the list of what is open are at the end. Order of
work: A, F, B, C, E, G, H. Part D (copy number) is parked.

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

At the time this part was written the six processes had run under Nextflow as
stubs only, and their scripts by hand. They have since run for real in the
closing run (last section), which found one defect in the OncoVI step.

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

Open: synonymous variants are in the kept set as in the targeted pipeline
(about a third of the PASS rows). The old Clair3-only path still feeds the
report; retired in the reporting phase. `germline_disclosure` defaults to
true; not yet confirmed.

Corrected on 22 Dec 2026: an earlier version of this paragraph said that the
calls come from the whole genome and that most PASS rows lie outside the
panel. That was wrong. All three callers are restricted to the panel BED, so
every row lies inside a panel interval. The rows with `on_panel` = no lie
inside a panel interval but in a gene that is not in the panel's gene list
(a neighbouring gene inside the padding or inside a tiled region).

## Off-panel label (decision 1 of 22 Dec 2026, commit 5992c17)

Filter has four values, tried in this order: off panel, common, non-exonic,
PASS. "off panel" is a row outside the panel intervals padded as the gnomAD
extract is (the padding is a value of `assets/small_variant_filters.tsv`).
Rows stay in the all-rows table. The summary columns stay; synonymous stays.

Result on the three samples: no row reads "off panel" (0 / 0 / 0), because
the callers run on the panel BED. PASS rows are unchanged: 171 / 282 / 178
(B-lymphoblastic / acute myeloid / mixed phenotype); common and non-exonic
unchanged; every known variant PASS; germline candidates 6 / 6 / 7. The label
takes effect only if a caller is ever run beyond the panel.

For the laboratory to decide: the count that the label was perhaps meant to
give is the PASS rows in genes of the panel's list, `on_panel` = yes:
32 / 119 / 48. That is a column today, not a Filter value.

## Pharmacogenomics (part E): decisions 2 to 8 of 22 Dec 2026 as built

Commits 27329be (entries table, rule tables, scripts, tests) and c825552
(wiring). aWGS_AL_v2 only: a panel block that names `pgx_entries`. Own
switch `pharmacogenomics`, default true, apart from `germline_disclosure`.

Limit: regression only. No sample of known pharmacogenomic genotype has
been run, and every row says so. The results below are what the assay
calls, not what is true.

### What runs

| process | once per | what it does |
|---|---|---|
| PGX_ENGINE_FACTS | panel | reads from the pinned PharmCAT image its version (must equal `pharmcat_version`), its positions file and the dates of its allele definition tables; writes the regions of the reference-call run |
| CLAIR3_REFERENCE_CALLS | sample | Clair3 with its gVCF output over those regions only (same image and model as the main run, no phasing) |
| PHARMACOGENOMICS | sample | depth, the engine's call file, PharmCAT, the table, and two tests on the table (no empty cell; no retired allele name) |

Output under `hg38/calls/pharmacogenomics/<sample>/`:

- `<id>.pharmacogenomics.tsv`: 48 rows (42 entries of the panel and 6 pending
  allele classes), 38 columns: reporting class and the class of the design,
  diplotype, phenotype, activity score, allele function, the reason when not
  assessed, the engine's phase flags, the phase statement, depths and their
  gates, counts of defining positions by state, the no-call positions, the
  status, the origin note, the copy number note, engine version, data
  version and allele definition date, engine notes.
- `<id>.pgx_positions.tsv`: one row per allele-defining position (471 in 8
  entries): state (variant, reference, no call), reason, depth, gate,
  genotype quality, genotype, phase set.
- `<id>.pgx_phase_pairs.tsv`, the three depth tables, the engine's input call
  file, the engine's folder (report, version, definition dates), and the
  reference-call gVCF.

### The decisions as applied

2. PharmCAT is the engine for single-nucleotide star alleles. The status
   column of every row reads "pending validation: no sample of known genotype
   has been run on this assay".
3. Reference calls come from a Clair3 gVCF (see the first finding below for
   how). PharmCAT's option that reads missing positions as reference is not
   used anywhere. A defining position below the depth gate is a no call; an
   entry with a no call reads "not assessed" and lists the positions.
4. PharmCAT 3.4.0 by image digest; the version is a parameter and the run
   stops if the image reports another. The allele definition dates are read
   from the image and written on every row (TPMT 2026-02-04, NUDT15
   2026-06-06, G6PD 2023-09-26, CYP2C19 2026-02-05, CYP3A5 2026-06-05,
   SLCO1B1 2025-10-14; data version 2026-07-13). Open: 3.5.1 (18 Dec 2026) is
   the current release and has not been evaluated.
5. Section 9 and the module review: prescriptive and informational classes,
   CEP72 and CYP3A5 in the research tier; depth gates 30x over the sub-panel,
   25x per prescriptive gene and per prescriptive position, nothing below
   20x; the phase of the TPMT pair (rs1800460 with rs1142345) and of the
   NUDT15 pair (rs116855232 with the exon 1 repeat) stated per sample, with
   the ambiguity written out when the two are heterozygous and not in one
   phase set; SLCO1B1 as a star allele; a gate against four retired allele
   names. Every gene-specific value is in an asset table:
   `aWGS_AL_v2_pgx_entries.tsv` (derived from the bundle's workbook by
   `derive_pgx_entries.py`), `pgx_rules.tsv`, `pgx_reporting_overrides.tsv`,
   `pgx_phase_pairs.tsv`, `pgx_pending_alleles.tsv`,
   `pgx_retired_nomenclature.tsv`.
6. No caller in this phase for CYP2D6, HLA and the repeat and structural
   alleles. Six rows read "pending validation: no caller in this phase. A
   positive control is needed before this allele class is reported. Not a
   negative result.": NUDT15 *6 and *9 (exon 1 repeat), CYP2D6 *5, the
   duplications and the hybrid alleles, TYMS 28-bp repeat, DHFR 19-bp
   deletion, ABO c.261delG, HLA typing for asparaginase. CYP2D6 and CYP2D7
   are prescriptive in the design and informational in force (overrides
   table) until the copy number validation passes. Candidate tools are listed
   below.
7. Every row carries the origin note of section 9.3 (a germline result
   produced from a tumour sample). The copy number note reads "not assessed:
   the copy number section is not built yet" on every row; the column is
   there for the copy number call once that section exists. Test case: below.
8. Switch `pharmacogenomics`, default true.

### Findings

1. **The gVCF option changes the Clair3 call files.** The comparison asked
   for before wiring, on the B-lymphoblastic sample over the whole panel,
   option on against the stored run with it off: the variant call file and
   the phased call file are not byte-identical. Both keep the same 274,151
   records and columns 1 to 8 are identical in every record, but with the
   option every record gains a PL value in its sample column. With PL removed
   the records are identical. The header differs in the command line only.
   A run without the option reproduces the stored file to the byte. The
   option also costs 94 minutes at 96 threads (about 25 at 48 without it),
   20 GB of temporary files and a 3.1 GB gVCF per sample.
   **What was built instead:** the main Clair3 run is untouched, and the
   reference calls come from a second, short Clair3 run with the gVCF option
   over windows of 100 bases on each side of the engine's positions of the
   panel's entries (17 kb in all; 2 to 3 minutes per sample). At all 471
   positions the window run gives the same state as the whole-panel run.
   With and without the phasing options the window gVCF has the same
   reference blocks, positions, alleles and genotypes; ten variant records
   differ in their quality value only. If the laboratory prefers the option
   on the main run and accepts the PL field, it is one edit.
2. **Clair3 drops a reference block.** Its merged gVCF loses the first
   reference block of a chromosome on which the run calls no variant (the
   block is in the caller's temporary files and absent from the merged file;
   seen on all three samples). On the whole panel this does no harm; over
   small windows it removed NUDT15 exon 1. A lead-in window of 100 bases,
   1 kb before the first window of every chromosome, takes the loss (three
   values of the rules table). With it NUDT15 is called in all three samples.
3. **Depth gates are measured on the T2T alignment**, over the panel's T2T
   intervals, as section 8 of the sequencing procedure has it. The calls are
   made on hg38, and the hg38 gene depth is written beside
   (`gene_mean_depth_calls`) and gates nothing. Reason: hg38 holds alternate
   contigs for the HLA region and for CYP2D6, and reads go there. Sub-panel
   depth T2T / hg38: 81.1 / 48.2, 45.2 / 25.6, 67.0 / 43.3. CYP2D6 gene
   depth T2T / hg38: 78.2 / 0.0, 23.6 / 19.5, 74.6 / 0.3. TPMT, NUDT15, G6PD
   and CYP2C19 have the same depth on both. On hg38 alone the acute myeloid
   sample would have failed the sub-panel gate. A CYP2D6 caller will have to
   deal with the alternate contigs.
4. **G6PD lies on a single X chromosome in a male**, so its depth is half
   that of the autosomes and the 25x gate fails where the others pass (17.7
   and 28.5 in two of the three samples). Open: whether the gate for a
   hemizygous gene should differ, and how a hemizygous genotype is written
   (the engine's own note: it reads a hemizygous call as homozygous).
5. **Phase sets.** Checked on constructed input: the engine honours the
   caller's phase sets. Two heterozygous TPMT variants in trans in one phase
   set give *3B/*3C; in two phase sets, or unphased, the engine returns
   *1/*3A alone and does not list the alternative. The table's phase
   statement writes the alternative out in that case (pairs table).
6. **Reference calls are gated on depth only.** The genotype quality of the
   caller is shown per position and gates nothing. In the three samples all
   but two reference calls have a quality of 20 or more (two G6PD positions
   in the mixed phenotype sample: 9 and 4). The depth of a reference position
   is the lowest depth of its gVCF block, so it is a lower bound.
7. A variant record with a caller verdict other than PASS at a defining
   position is a no call (rules table). A variant in the gVCF that the main
   run's call file does not have is a no call with that reason.
8. The engine's dates for TPMT and NUDT15 (2026-02-04, 2026-06-06, UTC) are
   one day later than the dates section 9 cites (2026-02-03, 2026-06-05).
   Probably the same tables; for the laboratory to confirm.
9. 35 informational entries have no caller in this phase and read "not
   assessed: no caller for this entry in this phase": the engine covers
   TPMT, NUDT15, G6PD, CYP2C19, SLCO1B1, ABCG2 and CYP3A5 of the panel's
   entries (and CYP2D6, held back by decision 6).

### Results on the three samples (scratch run of the real scripts)

Sub-panel depth on T2T: 81.1 / 45.2 / 67.0 (gate 30). Defining positions,
variant / reference / no call: 6 / 307 / 158, 6 / 140 / 325, 4 / 275 / 192
(157 of the no calls are the CYP2D6 positions on hg38). Depth is the T2T
gene depth.

| entry | B-lymphoblastic | acute myeloid | mixed phenotype |
|---|---|---|---|
| TPMT | *1/*1, normal metaboliser, 85.5x | *1/*1, normal metaboliser, 42.6x | *1/*1, normal metaboliser, 67.9x |
| NUDT15 | *1/*1, normal metaboliser, 96.8x | *1/*1, normal metaboliser, 47.9x | *1/*1, normal metaboliser, 74.5x |
| G6PD | not assessed: 1 of 171 positions without a call (a reference block the caller did not genotype as reference), 71.4x | not assessed: gene depth 17.7x below 25; 167 of 171 positions below the gate | not assessed: 34 of 171 positions below the gate, 28.5x |
| CYP2C19 | *1/*17, rapid metaboliser, 81.3x | *2/*17, intermediate metaboliser, 50.1x | *2/*38, intermediate metaboliser, 70.5x |
| CYP2D6, CYP2D7 | no caller (78.2x, 81.9x) | no caller (23.6x, 30.0x) | no caller (74.6x, 73.8x) |
| SLCO1B1 (informational) | not assessed: the engine returned no diplotype (three heterozygous variants on one phased haplotype match no allele of its table) | *1/*37, normal function | not assessed: 1 of 35 positions without a call |
| ABCG2 (informational) | reference, normal function | reference, normal function | reference, normal function |
| CYP3A5 (research tier) | *1/*3, intermediate metaboliser | not assessed: 1 of 7 positions at depth 17, below 20 | *1/*3, intermediate metaboliser |

Phase: in all three samples both variants of the TPMT pair and of the NUDT15
pair are reference, so the statement reads "phase not at issue". The
unphased wording is covered by the tests, not by these samples.

Every "not assessed" per sample: the rows above, and the 35 entries without
a caller. The six pending allele classes read "pending validation" in every
sample.

### Test case for section 9.3: chromosome 7 in the acute myeloid sample

That sample has monosomy 7 in 95% of cells by FISH. The panel's
pharmacogenomic entries on chromosome 7 are ABCB1, CYP3A5, PRSS1 and PRSS2.
Their depth is about half that of the other chromosomes (CYP3A5 24.0x
against 42.6x for TPMT), and the CYP3A5 variant rs776746 is called
heterozygous at an allele fraction of 0.86 (3 reference reads, 19 variant
reads); in the other two samples it is 0.52 and 0.53. This is the case the
origin note describes: the genotype of the tumour is not the germline
genotype. In this run the entry reads "not assessed" because one position is
below the depth gate, not because of the copy number. Once the copy number
section exists, the copy number note of the four entries should name the
loss, and the test is that it does.

### Candidate tools for the alleles without a caller (survey, none evaluated)

- CYP2D6: PyPGx 0.28 has a long-read mode but no structural variant
  detection; Aldy 4.8.3 has no nanopore profile; Chinook (the nanopore
  vendor's workflow) is not public; StellarPGx, Cyrius and Stargazer are for
  short reads; pangu and StarPhase are for PacBio.
- HLA: HLA*LA (long-read mode marked experimental, T2T supported, GPL-3);
  SpecImmune (nanopore, MIT); HLA-Resolve (R10.4.1 sup basecalls only,
  pre-release, non-commercial licence). T1K, hifihla and FuFiHLA do not take
  nanopore reads.
- Repeats (TYMS, NUDT15 exon 1): LongTR, NanoRepeat, Straglr. TRGT is for
  PacBio.

### Open (pharmacogenomics)

- Samples of known genotype, from the laboratory; until then every row is
  "pending validation".
- PharmCAT 3.5.1.
- G6PD in males (finding 4); the single no call in the B-lymphoblastic
  sample (a reference block Clair3 left ungenotyped at depth 69).
- SLCO1B1 in the B-lymphoblastic sample: a haplotype the engine's table
  does not name.
- A sample enriched with the rev 5.1 BED: the entries added at rev 5.2 fail
  the depth gates and read "not assessed"; the table does not yet repeat the
  enrichment note of the run.
- The table is not in the report (reporting phase).

## Methylation add-ons (part G)

Commit 5024960. Wiring only, as planned.

- `--sparsh_multiome` (default false) runs SPARSH_MULTIOME on the hg38
  alignment of every sample. The tool is called from a checkout made for
  this pipeline (`/goast/leukemia_awgs_refs/sparsh_multiome/v0.5.9`, tag
  v0.5.9) that must match `assets/sparsh_multiome_pin.tsv`, with a copy of
  the weights that must match `assets/sparsh_multiome_weights.tsv` (72
  files, 2.56 GB). The maintainer's working clone is neither used nor
  touched, and nothing in either SPARSH repository was edited.
- Input gate: an alignment whose reads carry no modified-base tags gives
  "not assessed: no methylation calls" and the run goes on. All three
  December hg38 alignments carry the tags (5-methylcytosine and
  5-hydroxymethylcytosine), so the basecalling step of the SOP needs no
  change for this.
- One status row per sample (`<id>.sparsh_multiome.status.tsv`): assessed or
  not assessed with the reason, tool version, state of the pin and of the
  weights, and "research use only: this result does not feed the
  classification". The tool's own output folder is published beside it under
  `addons/sparsh_multiome/<sample>/`.
- Trial by hand on the acute myeloid sample from the pinned checkout: exit
  0, the tool's methylation check passed (98.3% of the model's CpGs after
  its rescue step), 49 minutes at 16 threads on a busy server, 26 MB of
  output, nothing written into the checkout.
- The environment is the maintainer's installed one. Its editable install
  points at the working clone; checked: when the tool is started from the
  pinned checkout its packages are loaded from the pinned checkout. An
  environment built from the pinned commit's own file needs internet access,
  which the pipeline's account on gandalf does not have.
- `--sparsh` (the classifier) stops the run at its start with the reason:
  no checkout of `patkarlab/sparsh` is on the server and the repository
  cannot be read from this account.
- `docs/SPARSH_INTERFACE_REQUESTS.md`: what the pipeline relies on, eight
  requests to the maintainer, and what is needed to wire the classifier.

Open (phase 8 of the brief, not done here): the comparison of inputs for the
applicability domain (off-target reads only; on-target CpGs brought down to
the genome-wide depth; all reads), on cases with a gold-standard diagnosis;
the add-on tab; the concordance check against the genomic findings.

## Closing run (part H)

Limit: regression only. The run shows what the pipeline calls and what
changed against the Part B run; which calls are true is the laboratory's to
judge.

### The run

`/goast/leukemia_awgs_runs/2026-12_tool_outputs`, the three December samples,
resumed on the work directory of the phase 1 rerun. Guards of the run: it
stops if an alignment or a read merge is submitted instead of taken from the
cache, or if /goast falls below 200 GB free. Because a background task of
this session may last two hours, the run was made in three resumed slices:

| slice | pipeline | what ran | result |
|---|---|---|---|
| 1 | 5024960 | everything but the report bundle and the methylation add-on | exit 0, 39 min, 93 tasks run, 24 from the cache (alignments, read merges, Sniffles, cuteSV, Severus, SAVANA, nanomonsv) |
| 2 | 5024960 | `--sparsh_multiome` added | exit 0, 78 min, the three add-on tasks |
| 3 | 04b7e53 | after the OncoVI fix | exit 0, 2 min: OncoVI, the outside services, the labels and the germline table for the three samples; 107 tasks from the cache |

Not run: the report bundle and the dashboard (`--skip_report`). Nothing in
this phase changes them, and in the Part B run the bundle took 84 minutes
and about 215 GB. One command builds them from this run if wanted.

New disk: 148 GB in the work directory, of which 143 GB are temporary files
ClairS-TO leaves in its own output folder (61, 51 and 32 GB for the three
samples). Open: remove them at the end of that step.

### Defect found by the run, and fixed (commit 04b7e53)

In the pipeline the OncoVI step scored no row: every selected row read "not
scored: OncoVI could not score this row (FileNotFoundError ...)", the step
ended with exit 0 and the run went on. The process passes a relative working
folder, and the script gave OncoVI a relative path while starting it from
another folder. The scratch runs had always used an absolute folder. Fixed in
`score_oncovi.py` 0.3.1, with a test that fails on the old version, and with
a gate: the step now fails when the tool stops with an error on every
selected row. After the fix the PASS tables of the run equal the scratch
tables cell for cell in all three samples.

### Against the Part B run (`bin/compare.sh`), per sample

| | B-lymphoblastic | acute myeloid | mixed phenotype |
|---|---|---|---|
| structural variant table rows | 5746, gained 0, lost 0 | 4244, gained 0, lost 0 | 4983, gained 0, lost 0 |
| reportable rows | 153, gained 0, lost 0 | 53, gained 0, lost 0 | 69, gained 0, lost 0 |
| default-view rows | 5, gained 0, lost 0 | 1, gained 0, lost 0 | 2, gained 0, lost 0 |
| breakend pages | 24 (24) | 14 (14) | 8 (8) |
| Clair3 call file and phased file | identical | identical | identical |
| old Clair3-only tables (clinical / filtered) | 14 / 16 rows, gained 2, lost 0 | 16 / 68, gained 5, lost 0 | 22 / 22, gained 9, lost 0 |
| ichorCNA | tumour fraction 0, ploidy 2, segments as in Part B; values differ below 1e-9 | the same | the same |

- The structural variant tables differ from Part B only by the columns added
  in part F: `start_a`, `end_a`, `start_b`, `end_b`, `sv_len`, `orientation`,
  `igv_page_a`, `igv_page_b`.
- The rows gained in the old Clair3-only tables are the ones announced in the
  plan of this phase for the panel-label commit (a comma-joined panel label
  hid its genes from that filter): 2, 5 and 9 calls, among them NRAS
  p.Gln61His in the acute myeloid sample and FLT3 p.Asp835Glu in the mixed
  phenotype sample. No call is lost.
- ClairS-TO files are published now; Part B published none.
- The Clair3 files are identical to Part B, so the pharmacogenomics wiring
  left the main run of the caller as it was.

### Known results, by lesion

- **Acute myeloid, MECOM rearrangement (FISH 50%):** reported and named,
  inv(3)(q21.3q26.2)/t(3;3), tier defining, the only row at the default
  view; Sniffles, Severus and SAVANA, 43 reads, 43 molecules, confirmed by
  nanomonsv. **Monosomy 7 (FISH 95%):** the ichorCNA segment table calls the
  whole of chromosome 7 as a one-copy loss (log ratio -0.85), as in Part B,
  while its tumour fraction still reads 0 for the reason given in the copy
  number section; no karyotype is written (part D, parked). The loss is also
  visible in the pharmacogenomic entries of chromosome 7 (above). **NRAS
  p.Gln61His (43.9%):** PASS, three callers, 18 of 46 reads.
- **Mixed phenotype, BCL11B rearrangement expected:** t(6;14)(q25;q32), tier
  "defining?", two rows of one event at the default view; four callers, 16
  reads, 26 molecules, confirmed by nanomonsv. **Eleven FISH negatives:** no
  row at the default view, as in Part B. FLT3 p.Asp835Glu: PASS, three
  callers, 14 of 41 reads.
- **B-lymphoblastic, IKZF1 deletion:** called (50.7 kb, four callers, 22
  reads, 25 molecules, nanomonsv). **ZNF384 rearrangement expected:** the
  table holds t(1;9)(p35.1;p24.3), ZNF362 with SMARCA2, tier emerging, as in
  Part B; no ZNF384 junction at the default view. For the laboratory to
  judge.

### New outputs of this phase in the run (first real run of each step)

| step | B-lymphoblastic | acute myeloid | mixed phenotype |
|---|---|---|---|
| all-rows table, rows | 287,248 | 290,436 | 287,156 |
| Filter: off panel / common / non-exonic / PASS | 0 / 268,191 / 18,886 / 171 | 0 / 269,578 / 20,576 / 282 | 0 / 266,030 / 20,948 / 178 |
| PASS rows in genes of the panel list | 32 | 119 | 48 |
| OncoVI on the PASS rows | 171 scored | 282 scored | 178 scored |
| outside services | answered from the cache | answered from the cache | answered from the cache |
| germline candidates | 6 | 6 | 7 |
| pharmacogenomics | 48 rows, as in part E | 48 rows | 48 rows |
| methylation add-on | assessed, tool check passed | assessed, tool check passed | assessed, tool check passed |

Every table equals its scratch result (PASS rows cell for cell, germline
rows, the pharmacogenomics table byte for byte). No empty cell in any
all-rows table. No answer of an outside service needed the network.

### Output files against the inputs of the myeloma report (table 4.1 of the plan)

| report input | state after this phase |
|---|---|
| on-target QC tables and plots | present, unchanged |
| pipeline checks file | absent (reporting phase) |
| rearrangement tables | present; start and end per breakend, size, orientation and breakend page names added |
| clinical and filtered variant tables with per-caller support | new tables `<id>.small_variants.pass.tsv` and `<id>.small_variants.all.tsv.gz` carry each caller's verdict, reads, depth and fraction; their names and columns are not the ones the myeloma builder looks for, and the old Clair3-only tables still feed the report |
| ichorCNA karyotype, plots, allelic state | absent (part D parked) |
| fingerprint, cohort screen | absent (reporting phase) |
| germline candidates, pharmacogenomics, methylation add-on | present as tables; no tab yet |

## Open at the end of the phase

For the laboratory to decide:
1. Clair3 gVCF: the separate reference-call run as built, or the option on
   the main run with the PL field accepted.
2. Off-panel label: a row outside the panel intervals (0 rows today), or a
   row in a gene outside the panel's list (the `on_panel` column).
3. G6PD on a single X chromosome: the gate and the way a hemizygous genotype
   is written.
4. `germline_disclosure` default true: not yet confirmed.
5. Review marks still open from Part B: I02, F02, F03, F04, C12.

Not done, by decision or by lack of access:
- Part D (ichorCNA tumour fraction 0, karyotype, allelic state): parked.
- Samples of known pharmacogenomic genotype; PharmCAT 3.5.1; callers for
  CYP2D6, HLA and the repeat alleles.
- SPARSH classifier (`--sparsh`); an environment for the multiome tool built
  from the pinned commit; the applicability-domain comparison. The first two
  need internet access or a clone on the server.
- VariantValidator still runs against the public service; the local
  container is the laboratory's to restart, and the endpoint is a parameter.
- ClairS-TO temporary files (143 GB per three samples) are left in the work
  directory.
- The report: the new tables are not shown anywhere, the old Clair3-only
  path still feeds it, and M2 is held for the reporting phase.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patchlib  # noqa: E402

EDITS = {'assets/pgx_rules.tsv': [('#                              other verdict is a no call\n# class_note:<class>           written on every row of the class\n', '#                              other verdict is a no call\n# single_x_min_depth           an entry on the X chromosome, outside the\n#                              regions present twice in either sex, is\n#                              present once in a sample with one X (the sex\n#                              table of bin/sample_sex.py: the sample sheet,\n#                              otherwise depth). For such an entry this value\n#                              replaces gene_min_depth and position_min_depth\n#                              of its class, and its genotype is written as\n#                              one allele (hemizygous). A sample whose sex is\n#                              not determined keeps the gates of the class.\n# class_note:<class>           written on every row of the class\n'), ('position_min_depth:other\t20\nposition_caller_verdict\tPASS\n', 'position_min_depth:other\t20\nsingle_x_min_depth\t13\nposition_caller_verdict\tPASS\n')], 'assets/sample_sheet_template.csv': [('sample_id,minknow_bam,panel,timepoint,notes,enrichment_bed_md5,enrichment_bed,minknow_report\nAL_001,/goast/al_awgs/runs/20261201_AL/barcode01,AL_v2,full,,07636853,aWGS_AL_v2_t2t_NC_forMaskedY.bed,\nAL_002,/goast/al_awgs/runs/20261201_AL/barcode02,AL_v2,full,ETP phenotype on flow,07636853,aWGS_AL_v2_t2t_NC_forMaskedY.bed,/goast/al_awgs/runs/20261201_AL/report_FLOWCELL.json\nAL_002_18h,/goast/al_awgs/runs/20261201_AL/barcode02_18h,AL_v2,18h,early snapshot of AL_002,07636853,,\nAL_OLD_001,/goast/al_awgs/runs/20260910_AL/barcode05,AL_v2,full,run started with the rev 5.1 target BED,4297f09f,,\nAML_LEGACY_001,/goast/al_awgs/runs/20260801_AML/AML_001/bam_pass,AML,full,legacy AML panel: reanalysis only,,,\n', 'sample_id,minknow_bam,panel,timepoint,notes,enrichment_bed_md5,enrichment_bed,minknow_report,sex\nAL_001,/goast/al_awgs/runs/20261201_AL/barcode01,AL_v2,full,,07636853,aWGS_AL_v2_t2t_NC_forMaskedY.bed,,male\nAL_002,/goast/al_awgs/runs/20261201_AL/barcode02,AL_v2,full,ETP phenotype on flow,07636853,aWGS_AL_v2_t2t_NC_forMaskedY.bed,/goast/al_awgs/runs/20261201_AL/report_FLOWCELL.json,female\nAL_002_18h,/goast/al_awgs/runs/20261201_AL/barcode02_18h,AL_v2,18h,early snapshot of AL_002,07636853,,,female\nAL_OLD_001,/goast/al_awgs/runs/20260910_AL/barcode05,AL_v2,full,run started with the rev 5.1 target BED; sex left empty: read from depth,4297f09f,,,\nAML_LEGACY_001,/goast/al_awgs/runs/20260801_AML/AML_001/bam_pass,AML,full,legacy AML panel: reanalysis only,,,,\n')], 'bin/pgx_prepare_calls.py': [('\nPhase of the pairs of the pairs table is stated here, from the genotypes just\n', '\nAn entry that the sample is read as having one copy of (bin/sex_table.py: an\nentry on the X chromosome outside the regions present twice in either sex, in\na sample with one X) differs in three ways: its gate is single_x_min_depth of\nthe rules table; its genotype is written as one allele, for the reference\nstate and for a variant the caller gives as homozygous; and a heterozygous\ngenotype of the caller there is a no call with that reason. An entry whose\ncopies are not determined is read as present twice.\n\nPhase of the pairs of the pairs table is stated here, from the genotypes just\n'), ('                   genotype quality, genotype, phase set\n', '                   copies, genotype quality, genotype, phase set\n'), ('__version__ = "0.2.0"\n', 'import sex_table\n\n__version__ = "0.3.0"\n'), ('def state_of(p, variants, blocks, gate, verdict):\n    """(state, reason, depth, genotype, phase set, record or None)."""\n', 'def state_of(p, variants, blocks, gate, verdict, one_copy=False):\n    """(state, reason, depth, genotype, phase set, record or None). one_copy:\n    the sample has one copy of the position; the genotype is one allele."""\n    ref_gt = "0" if one_copy else "0/0"\n'), ('                bad.append(f"no genotype at {r[0]}:{r[1]}")\n        s = sample_fields(here[0][3])\n', '                bad.append(f"no genotype at {r[0]}:{r[1]}")\n            elif one_copy and len(set(alleles(s["GT"]))) > 1:\n                fraction = f", allele fraction {s[\'AF\']}" if s.get("AF", ".") not in (".", "") else ""\n                bad.append(f"heterozygous genotype {s[\'GT\']} at {r[0]}:{r[1]} where the sample has one copy"\n                           f"{fraction}")\n        s = sample_fields(here[0][3])\n'), ('            return "no call", "; ".join(bad), depth, s.get("GT", "."), s.get("PS", "."), None\n        return "variant", "record of the phased call file", depth, s.get("GT", "."), s.get("PS", "."), here\n', '            return "no call", "; ".join(bad), depth, s.get("GT", "."), s.get("PS", "."), None\n        if one_copy:\n            return "variant", "record of the phased call file; one copy, written as one allele", depth, \\\n                alleles(s["GT"])[0], ".", here\n        return "variant", "record of the phased call file", depth, s.get("GT", "."), s.get("PS", "."), here\n'), ('        return "no call", "reference block without a depth", "not given", "0/0", ".", None\n', '        return "no call", "reference block without a depth", "not given", ref_gt, ".", None\n'), ('        return "no call", f"depth {depth:g} below {gate:g}", f"{depth:g}", "0/0", ".", None\n    return "reference", "reference block of the gVCF", f"{depth:g}", "0/0", ".", None\n', '        return "no call", f"depth {depth:g} below {gate:g}", f"{depth:g}", ref_gt, ".", None\n    if one_copy:\n        return "reference", "reference block of the gVCF; one copy, written as one allele", f"{depth:g}", \\\n            ref_gt, ".", None\n    return "reference", "reference block of the gVCF", f"{depth:g}", ref_gt, ".", None\n'), ('    ap.add_argument("--pairs-table", required=True, type=Path)\n    ap.add_argument("--sample", required=True)\n', '    ap.add_argument("--pairs-table", required=True, type=Path)\n    ap.add_argument("--sex-table", required=True, type=Path, help="the one-line table of sample_sex.py")\n    ap.add_argument("--sample", required=True)\n'), ('        entries = {r["symbol"]: r["reporting_class"]\n                   for r in read_tsv(args.entries_table, ("symbol", "reporting_class"))}\n', '        entry_rows = read_tsv(args.entries_table, ("symbol", "reporting_class", "hg38_chrom", "hg38_start",\n                                                   "hg38_end"))\n        entries = {r["symbol"]: r["reporting_class"] for r in entry_rows}\n        # Entries the sample has one copy of; one whose copies are not\n        # determined is read as present twice.\n        try:\n            sex = sex_table.read(args.sex_table)\n        except sex_table.SexTableError as exc:\n            raise PrepError(str(exc))\n        one_copy = {r["symbol"] for r in entry_rows\n                    if sex_table.copies(sex, r["hg38_chrom"], r["hg38_start"], r["hg38_end"]) == "1"}\n        single_gate = number(rules.get("single_x_min_depth"))\n        if single_gate is None:\n            raise PrepError("rules table: single_x_min_depth missing or not a number")\n'), ('            gate = class_value(rules, "position_min_depth", entries[p["entry"]])\n            p["gate"] = gate\n', '            single = p["entry"] in one_copy\n            gate = single_gate if single else class_value(rules, "position_min_depth", entries[p["entry"]])\n            p["gate"], p["copies"] = gate, "1" if single else "2"\n'), ('                state_of(p, variants, blocks, gate, verdict)\n', '                state_of(p, variants, blocks, gate, verdict, single)\n'), ('                        s = sample_fields(r[3])\n                        fmt = ["GT"] + [k for k in ("PS", "DP") if s.get(k, ".") not in (".", "")]\n', '                        s = sample_fields(r[3])\n                        if single:\n                            s = dict(s, GT=alleles(s["GT"])[0], PS=".")\n                        fmt = ["GT"] + [k for k in ("PS", "DP") if s.get(k, ".") not in (".", "")]\n'), ('                                         "GT:DP", f"0/0:{p[\'depth\']}"]))\n', '                                         "GT:DP", f"{p[\'genotype\']}:{p[\'depth\']}"]))\n'), ('                      f"reference genotypes from the gVCF at the engine\'s positions; a position not written is a no call\\n")\n', '                      f"reference genotypes from the gVCF at the engine\'s positions; a position not written is a no call; "\n                      f"one allele where the sample has one copy\\n")\n'), ('                "min_depth", "genotype_quality", "genotype", "phase_set"]\n', '                "min_depth", "copies", "genotype_quality", "genotype", "phase_set"]\n'), ('                     f"that belongs to an entry of the panel; caller verdict required: {verdict}\\n")\n            w = csv.DictWriter(fh, fieldnames=cols, delimiter="\\t", lineterminator="\\n", extrasaction="ignore")\n', '                     f"that belongs to an entry of the panel; caller verdict required: {verdict}\\n")\n            fh.write(f"# sex: {sex[\'sex\']} ({sex[\'sex_source\']}); entries read as present once: "\n                     f"{\', \'.join(sorted(one_copy)) or \'none\'}; their gate is single_x_min_depth "\n                     f"{single_gate:g} and their genotype is one allele\\n")\n            w = csv.DictWriter(fh, fieldnames=cols, delimiter="\\t", lineterminator="\\n", extrasaction="ignore")\n')], 'bin/pgx_table.py': [('                   them, its phase flags, the function of each allele\n\n', '                   them, its phase flags, the function of each allele\n\nAn entry the sample is read as having one copy of (bin/sex_table.py: on the X\nchromosome outside the regions present twice in either sex, sample with one\nX) has single_x_min_depth of the rules table as its gene gate, as\npgx_prepare_calls.py has it for its positions, and its result is one allele,\nwritten with the word hemizygous. Sex and where it was read from (the sample\nsheet, otherwise depth) are on every row; column copies says what the entry\nwas read as. An entry on the X chromosome in a sample whose sex is not\ndetermined is read as present twice, and the column says so.\n\n'), ('__version__ = "0.2.0"\n', 'import sex_table\n\n__version__ = "0.3.0"\n'), ('           "gene_mean_depth", "gene_min_depth", "gene_mean_depth_calls", "subpanel_mean_depth", "subpanel_min_depth",\n           "positions_defining", "positions_variant", "positions_reference", "positions_no_call",\n', '           "gene_mean_depth", "gene_min_depth", "gene_mean_depth_calls", "subpanel_mean_depth", "subpanel_min_depth",\n           "copies", "sex", "sex_source",\n           "positions_defining", "positions_variant", "positions_reference", "positions_no_call",\n'), ('    ap.add_argument("--pairs", required=True, type=Path, help="pairs table of pgx_prepare_calls.py")\n    ap.add_argument("--gene-depth", required=True, type=Path, help="bedcov table over the entries\' gene intervals")\n', '    ap.add_argument("--pairs", required=True, type=Path, help="pairs table of pgx_prepare_calls.py")\n    ap.add_argument("--sex-table", required=True, type=Path, help="the one-line table of sample_sex.py")\n    ap.add_argument("--gene-depth", required=True, type=Path, help="bedcov table over the entries\' gene intervals")\n'), ('        for need in ("engine", "subpanel_min_depth_any", "status", "origin_note", "copy_number_note",\n                     "no_caller", "pending"):\n', '        for need in ("engine", "subpanel_min_depth_any", "single_x_min_depth", "status", "origin_note",\n                     "copy_number_note", "no_caller", "pending"):\n'), ('        entries = read_tsv(args.entries_table, ("symbol", "drug_class", "reporting_class", "key_variants", "evidence"))\n', '        entries = read_tsv(args.entries_table, ("symbol", "drug_class", "reporting_class", "key_variants", "evidence",\n                                                "hg38_chrom", "hg38_start", "hg38_end"))\n        try:\n            sex = sex_table.read(args.sex_table)\n        except sex_table.SexTableError as exc:\n            raise TableError(str(exc))\n        single_gate = float(rules["single_x_min_depth"])\n'), ('        for r in read_tsv(args.positions, ("entry", "chrom", "pos", "id", "role", "state", "reason", "depth")):\n', '        for r in read_tsv(args.positions, ("entry", "chrom", "pos", "id", "role", "state", "reason", "depth",\n                                           "copies")):\n'), ('            s_need = max(x for x in (any_floor, s_gate) if x is not None)\n            base = {\n', '            s_need = max(x for x in (any_floor, s_gate) if x is not None)\n            # Copies of the entry in this sample; not determined is read as two.\n            read_as = sex_table.copies(sex, e["hg38_chrom"], e["hg38_start"], e["hg38_end"])\n            single = read_as == "1"\n            if single:\n                g_gate = single_gate\n                copies_text = (f"1: one {sex[\'x_chromosome\']} in this sample; gate {single_gate:g}, "\n                               f"genotype written as hemizygous")\n            elif read_as == "2":\n                copies_text = "2"\n            else:\n                copies_text = "not determined: read as 2, the sex of the sample is not determined"\n            stray = sorted({p["copies"] for p in positions.get(name, [])} - {"1" if single else "2"})\n            if stray:\n                raise TableError(f"{name}: the positions table reads its positions as {\', \'.join(stray)} "\n                                 f"cop(ies), the sex table as {\'1\' if single else \'2\'}")\n            base = {\n'), ('                "subpanel_mean_depth": f"{sub_depth:.1f}", "subpanel_min_depth": f"{s_need:g}",\n                "status": rules["status"], "origin_note": rules["origin_note"],\n', '                "subpanel_mean_depth": f"{sub_depth:.1f}", "subpanel_min_depth": f"{s_need:g}",\n                "copies": copies_text, "sex": sex["sex"], "sex_source": sex["sex_source"],\n                "status": rules["status"], "origin_note": rules["origin_note"],\n'), ('                labels = [d.get("label", "") for d in dips]\n                if sub_depth < any_floor:\n', '                labels = [d.get("label", "") for d in dips]\n                if single and any(d.get("allele2") for d in dips):\n                    raise TableError(f"{name}: the engine returned two alleles for an entry the sample has one "\n                                     f"copy of; its call file must give one allele at every position")\n                if sub_depth < any_floor:\n'), ('                    row["diplotype"] = " OR ".join(labels)\n', '                    row["diplotype"] = " OR ".join(f"{x} (hemizygous)" if single else x for x in labels)\n'), ('            out.write(f"# {rules[\'origin_note\']}\\n")\n            out.write(f"# a missing position is never read as reference; a cell without a value is "\n', '            out.write(f"# {rules[\'origin_note\']}\\n")\n            out.write(f"# sex: {sex[\'statement\']}\\n")\n            out.write(f"# an entry on {sex[\'x_chromosome\']} outside {sex[\'x_two_copy_regions\']} is present once in "\n                      f"a sample with one {sex[\'x_chromosome\']}: gate {single_gate:g} for its gene interval and its "\n                      f"positions (single_x_min_depth), genotype written as hemizygous\\n")\n            out.write(f"# a missing position is never read as reference; a cell without a value is "\n')], 'conf/modules.config': [("                       mode: 'copy', pattern: '*.{pharmacogenomics.tsv,pgx_positions.tsv,pgx_phase_pairs.tsv,pgx_gene_depth.tsv,pgx_subpanel_depth.tsv,pgx_gene_depth_calls.tsv,pgx_calls.vcf.gz,pgx_calls.vcf.gz.tbi,pgx_engine}' ]\n", "                       mode: 'copy', pattern: '*.{pharmacogenomics.tsv,sample_sex.tsv,pgx_positions.tsv,pgx_phase_pairs.tsv,pgx_gene_depth.tsv,pgx_subpanel_depth.tsv,pgx_gene_depth_calls.tsv,pgx_calls.vcf.gz,pgx_calls.vcf.gz.tbi,pgx_engine}' ]\n")], 'main.nf': [('                         enrichment_bed_md5,enrichment_bed,minknow_report\n', '                         enrichment_bed_md5,enrichment_bed,minknow_report,sex\n'), ('                         (see assets/sample_sheet_template.csv).\n                         enrichment_bed_md5 is required for every AL_v2\n', '                         (see assets/sample_sheet_template.csv).\n                         sex is optional (male or female); where it is\n                         empty, sex is read from depth and the tables say so.\n                         enrichment_bed_md5 is required for every AL_v2\n')], 'modules/local/pharmacogenomics.nf': [("//\n//   1. run-acceptance depth, as section 8 has it: mean depth over the panel's\n", "//\n//   0. sample_sex.py: the sex of the sample, from the sample sheet where it\n//      gives one, otherwise from depth on the T2T alignment (reads per base\n//      of the X and of the Y chromosome against the autosomes). An entry on\n//      the X chromosome outside the pseudo-autosomal regions is present once\n//      in a sample with one X: its gate is single_x_min_depth of the rules\n//      table and its genotype is written as one allele (hemizygous).\n//   1. run-acceptance depth, as section 8 has it: mean depth over the panel's\n"), ('          path(engine_positions), path(engine_version), path(engine_definitions)\n', '          path(engine_positions), path(engine_version), path(engine_definitions), val(sheet_sex)\n'), ('    path  retired_table\n\n', '    path  retired_table\n    path  sex_rules_table\n\n'), ('    tuple val(meta), path("${meta.id}.pharmacogenomics.tsv"),           emit: table\n    tuple val(meta), path("${meta.id}.pgx_positions.tsv"),              emit: positions\n', '    tuple val(meta), path("${meta.id}.pharmacogenomics.tsv"),           emit: table\n    tuple val(meta), path("${meta.id}.sample_sex.tsv"),                 emit: sex\n    tuple val(meta), path("${meta.id}.pgx_positions.tsv"),              emit: positions\n'), ('\n    # 1. Depth: run acceptance on the T2T alignment; the call alignment beside it\n', '\n    # 0. Sex: the sample sheet where it gives one, otherwise depth (T2T alignment)\n    samtools idxstats ${t2t_bam} > ${meta.id}.t2t_idxstats.tsv\n    sample_sex.py \\\\\n        --sample      ${meta.id} \\\\\n        --sheet-sex   "${sheet_sex}" \\\\\n        --idxstats    ${meta.id}.t2t_idxstats.tsv \\\\\n        --measured-on "T2T alignment" \\\\\n        --rules-table ${sex_rules_table} \\\\\n        --out         ${meta.id}.sample_sex.tsv\n\n    # 1. Depth: run acceptance on the T2T alignment; the call alignment beside it\n'), ('        --pairs-table   ${pairs_table} \\\\\n        --sample        ${meta.id} \\\\\n', '        --pairs-table   ${pairs_table} \\\\\n        --sex-table     ${meta.id}.sample_sex.tsv \\\\\n        --sample        ${meta.id} \\\\\n'), ('        --pairs           ${meta.id}.pgx_phase_pairs.tsv \\\\\n        --gene-depth      ${meta.id}.pgx_gene_depth.tsv \\\\\n', '        --pairs           ${meta.id}.pgx_phase_pairs.tsv \\\\\n        --sex-table       ${meta.id}.sample_sex.tsv \\\\\n        --gene-depth      ${meta.id}.pgx_gene_depth.tsv \\\\\n'), ('    check_table_cells.py --table ${meta.id}.pharmacogenomics.tsv\n    check_retired_names.py --table ${meta.id}.pharmacogenomics.tsv --retired ${retired_table} \\\\\n', '    check_table_cells.py --table ${meta.id}.pharmacogenomics.tsv\n    check_table_cells.py --table ${meta.id}.sample_sex.tsv\n    check_retired_names.py --table ${meta.id}.pharmacogenomics.tsv --retired ${retired_table} \\\\\n'), ("        pgx_table.py: \\$(pgx_table.py --version | awk '{print \\$NF}')\n        samtools: \\$(samtools --version | head -1 | awk '{print \\$NF}')\n", "        pgx_table.py: \\$(pgx_table.py --version | awk '{print \\$NF}')\n        sample_sex.py: \\$(sample_sex.py --version | awk '{print \\$NF}')\n        samtools: \\$(samtools --version | head -1 | awk '{print \\$NF}')\n"), ('    touch ${meta.id}.pharmacogenomics.tsv ${meta.id}.pgx_positions.tsv ${meta.id}.pgx_phase_pairs.tsv\n    touch ${meta.id}.pgx_gene_depth.tsv ${meta.id}.pgx_subpanel_depth.tsv ${meta.id}.pgx_gene_depth_calls.tsv\n', '    touch ${meta.id}.pharmacogenomics.tsv ${meta.id}.pgx_positions.tsv ${meta.id}.pgx_phase_pairs.tsv\n    touch ${meta.id}.sample_sex.tsv\n    touch ${meta.id}.pgx_gene_depth.tsv ${meta.id}.pgx_subpanel_depth.tsv ${meta.id}.pgx_gene_depth_calls.tsv\n')], 'nextflow.config': [('    //      enrichment_bed_md5,enrichment_bed,minknow_report\n', '    //      enrichment_bed_md5,enrichment_bed,minknow_report,sex\n'), ('    pgx_retired_nomenclature  = "${projectDir}/assets/pgx_retired_nomenclature.tsv"\n\n', '    pgx_retired_nomenclature  = "${projectDir}/assets/pgx_retired_nomenclature.tsv"\n    // How the sex of a sample is read where the sample sheet gives none\n    // (depth), and the regions of the X chromosome present twice in either\n    // sex. Sets the gate and the genotype of the entries on the X chromosome.\n    sample_sex_rules          = "${projectDir}/assets/sample_sex_rules.tsv"\n\n')], 'subworkflows/local/pharmacogenomics.nf': [('// sequencing procedure has it; the hg38 alignment carries the calls.\n\n', "// sequencing procedure has it; the hg38 alignment carries the calls.\n// The sex of the sample sheet goes to the table step as a value of its own\n// (it is no part of the sample's meta, so no other step depends on it);\n// where the sheet gives none the step reads sex from depth.\n\n"), ('    phased          // meta, phased call file, index: absent for a sample without one\n\n', "    phased          // meta, phased call file, index: absent for a sample without one\n    sheet_sex       // meta, sex as the sample sheet gives it: male, female or ''\n\n"), ('    rules = file(params.pgx_rules, checkIfExists: true)\n\n', '    rules = file(params.pgx_rules, checkIfExists: true)\n\n    // sample id -> sex of the sample sheet, as one value\n    sex_of = sheet_sex\n        .map { meta, sex -> [meta.id, sex] }\n        .toList()\n        .map { pairs -> pairs.collectEntries { pair -> [(pair[0]): pair[1]] } }\n\n'), ('            .combine(PGX_ENGINE_FACTS.out.facts, by: 0)\n            .map { row ->\n', '            .combine(PGX_ENGINE_FACTS.out.facts, by: 0)\n            .combine(sex_of)\n            .map { row ->\n'), ('                      row[8], row[9], row[10])\n', "                      row[8], row[9], row[10], row[11][meta.id] ?: '')\n"), ('        file(params.pgx_retired_nomenclature, checkIfExists: true)\n', '        file(params.pgx_retired_nomenclature, checkIfExists: true),\n        file(params.sample_sex_rules,         checkIfExists: true)\n'), ('    table     = PHARMACOGENOMICS.out.table\n    positions = PHARMACOGENOMICS.out.positions\n', '    table     = PHARMACOGENOMICS.out.table\n    sex       = PHARMACOGENOMICS.out.sex\n    positions = PHARMACOGENOMICS.out.positions\n')], 'subworkflows/local/prepare_input.nf': [(' *                BED it names is compared with the declared checksum.\n *\n', ' *                BED it names is compared with the declared checksum.\n *   sex          Optional. male or female (M or F), in either case. Where\n *                it is empty, the steps that need the sex read it from\n *                depth and say so. It is no part of meta: it reaches only\n *                the step that reads it (the pharmacogenomics table, for\n *                the entries on the X chromosome).\n *\n'), (' * sheet gives none.\n', " * sheet gives none, and [meta, sex] with '' where the sheet gives none.\n"), ("            ]\n            def report = (row.minknow_report ?: '').trim()\n", '            ]\n            def sex = (row.sex ?: \'\').trim().toLowerCase()\n            if (sex in [\'m\', \'f\']) {\n                sex = (sex == \'m\') ? \'male\' : \'female\'\n            }\n            if (!(sex in [\'\', \'male\', \'female\'])) {\n                error "Sample \'${row.sample_id}\': sex is \'${row.sex}\'. Give male or female (M or F), or leave " +\n                      "the cell empty to have the sex read from depth."\n            }\n            def report = (row.minknow_report ?: \'\').trim()\n'), ('                  report ? file(report, checkIfExists: true) : file("${projectDir}/assets/NO_FILE"))\n', '                  report ? file(report, checkIfExists: true) : file("${projectDir}/assets/NO_FILE"),\n                  sex)\n'), ('    minknow_bams    = rows.map { meta, input, _report -> tuple(meta, input) }\n    minknow_reports = rows.map { meta, _input, report -> tuple(meta, report) }\n', '    minknow_bams    = rows.map { meta, input, _report, _sex -> tuple(meta, input) }\n    minknow_reports = rows.map { meta, _input, report, _sex -> tuple(meta, report) }\n    sample_sex      = rows.map { meta, _input, _report, sex -> tuple(meta, sex) }\n')], 'tests/sample_sheet_stub.csv': [('sample_id,minknow_bam,panel,timepoint,notes,enrichment_bed_md5,enrichment_bed,minknow_report\nSTUB_AML,tests/refs/stub.bam,AML,full,stub,,,\nSTUB_ALL,tests/refs/stub.bam,ALL,full,stub,,,\nSTUB_AL_V2,tests/refs/stub.bam,AL_v2,full,stub,07636853,aWGS_AL_v2_t2t_NC_forMaskedY.bed,tests/refs/minknow_report_stub.json\nSTUB_AL_V2_REV51,tests/refs,AL_v2,full,stub enriched with the rev 5.1 BED; input given as a folder,4297f09f,,\n', 'sample_id,minknow_bam,panel,timepoint,notes,enrichment_bed_md5,enrichment_bed,minknow_report,sex\nSTUB_AML,tests/refs/stub.bam,AML,full,stub,,,,\nSTUB_ALL,tests/refs/stub.bam,ALL,full,stub,,,,F\nSTUB_AL_V2,tests/refs/stub.bam,AL_v2,full,stub,07636853,aWGS_AL_v2_t2t_NC_forMaskedY.bed,tests/refs/minknow_report_stub.json,male\nSTUB_AL_V2_REV51,tests/refs,AL_v2,full,stub enriched with the rev 5.1 BED; input given as a folder,4297f09f,,,\n')], 'tests/test_pharmacogenomics.py': [('     together (the text of the table), not at issue, no call\npgx_reference_regions.py\n', '     together (the text of the table), not at issue, no call\n 19. an entry on the X chromosome of the sex table, outside its two-copy\n     regions, in a sample with one X: the gate is single_x_min_depth, the\n     reference state and a homozygous variant are written as one allele, a\n     heterozygous genotype is a no call; an entry inside a two-copy region,\n     an entry on another chromosome, and every entry of a sample with two X\n     or of undetermined sex keep the gates of their class and two alleles\npgx_reference_regions.py\n'), ('     that gates, when given; the two sources are named in the notes\ncheck_retired_names.py\n', '     that gates, when given; the two sources are named in the notes\n 20. sex and its source on every row; an entry present once: gene gate\n     single_x_min_depth, result written as hemizygous; the engine returning\n     two alleles for it, or a positions table that disagrees, is refused;\n     undetermined sex is read as two copies and the row says so\ncheck_retired_names.py\n'), ('    cols = "symbol\\ttier\\tadded\\tdrug_class\\treporting_class\\treporting_class_text\\tkey_variants\\tevidence\\tvariant_type"\n', '    cols = ("symbol\\ttier\\tadded\\tdrug_class\\treporting_class\\treporting_class_text\\tkey_variants\\tevidence\\tvariant_type"\n            "\\thg38_chrom\\thg38_start\\thg38_end")\n'), ('        "GENEA\\t1\\tr\\tdrug a\\tinformational\\tI - x\\tkv a\\tev a\\tSNP\\n"\n        "GENEB\\t1\\tr\\tdrug b\\tprescriptive\\tP - x\\tkv b\\tev b\\tSNP\\n"\n        "GENEC\\t2\\tr\\tdrug c\\tresearch tier\\tR - x\\tkv c\\tev c\\tSNP\\n"\n        "GENED\\t2\\tr\\tdrug d\\tinformational\\tI - x\\tkv d\\tev d\\tSNP\\n"\n        "GENEE\\t1\\tr\\tdrug e\\tprescriptive\\tP - x\\tkv e\\tev e\\tSNP\\n"\n        "GENEF\\t1\\tr\\tdrug f\\tinformational\\tI - x\\tkv f\\tev f\\tSNP\\n")\n', '        "GENEA\\t1\\tr\\tdrug a\\tinformational\\tI - x\\tkv a\\tev a\\tSNP\\tchrT\\t0\\t1000\\n"\n        "GENEB\\t1\\tr\\tdrug b\\tprescriptive\\tP - x\\tkv b\\tev b\\tSNP\\tchrT\\t1000\\t2000\\n"\n        "GENEC\\t2\\tr\\tdrug c\\tresearch tier\\tR - x\\tkv c\\tev c\\tSNP\\tchrT\\t2000\\t3000\\n"\n        "GENED\\t2\\tr\\tdrug d\\tinformational\\tI - x\\tkv d\\tev d\\tSNP\\tchrT\\t3000\\t4000\\n"\n        "GENEE\\t1\\tr\\tdrug e\\tprescriptive\\tP - x\\tkv e\\tev e\\tSNP\\tchrT\\t4000\\t5000\\n"\n        "GENEF\\t1\\tr\\tdrug f\\tinformational\\tI - x\\tkv f\\tev f\\tSNP\\tchrT\\t5000\\t6000\\n")\n\n    # The table of sample_sex.py, constructed: the X chromosome is chrU here, present twice in either sex over chrU:1-150.\n    def sex_file(name, sex, source="depth"):\n        copies = {"male": "1", "female": "2"}.get(sex, "not determined")\n        (tmp / name).write_text(\n            "# note\\nsample\\tsex\\tsex_source\\tx_copies\\tx_chromosome\\tx_two_copy_regions\\tsex_from_depth\\tx_to_autosome\\t"\n            "y_to_autosome\\tautosomal_reads\\tmeasured_on\\tstatement\\n"\n            f"S\\t{sex}\\t{source}\\t{copies}\\tchrU\\tchrU:1-150\\t{sex}\\t0.5\\t0.4\\t5000000\\ttest alignment\\t"\n            f"STATEMENT OF SEX {sex}\\n")\n        return tmp / name\n    SEX_M, SEX_F, SEX_N = sex_file("sex_m.tsv", "male"), sex_file("sex_f.tsv", "female", "sample sheet"), \\\n        sex_file("sex_n.tsv", "not determined")\n'), ('        "position_min_depth:other\\t20\\nposition_caller_verdict\\tPASS\\nclass_note:prescriptive\\tnote P\\n"\n', '        "position_min_depth:other\\t20\\nsingle_x_min_depth\\t13\\nposition_caller_verdict\\tPASS\\nclass_note:prescriptive\\tnote P\\n"\n'), ('    p = run(PREP, "--positions-vcf", tmp / "positions.vcf", "--phased-vcf", tmp / "ph.vcf.gz", "--gvcf", tmp / "g.vcf.gz",\n            "--entries-table", tmp / "entries.tsv", "--rules-table", tmp / "rules.tsv", "--pairs-table", tmp / "pairs.tsv",\n            "--sample", "S", "--bcftools", BCFTOOLS, "--out-vcf", tmp / "in.vcf", "--out-positions", tmp / "pos.tsv",\n', '    p = run(PREP, "--positions-vcf", tmp / "positions.vcf", "--phased-vcf", tmp / "ph.vcf.gz", "--gvcf", tmp / "g.vcf.gz",\n            "--entries-table", tmp / "entries.tsv", "--rules-table", tmp / "rules.tsv", "--pairs-table", tmp / "pairs.tsv", "--sex-table", SEX_M,\n            "--sample", "S", "--bcftools", BCFTOOLS, "--out-vcf", tmp / "in.vcf", "--out-positions", tmp / "pos.tsv",\n'), ('    check("prepare: positions of the panel\'s entries only", "rsZ1" not in st and len(st) == 13, sorted(st))\n    check("variant: record with verdict and depth", st["rsA1"]["state"] == "variant" and st["rsA1"]["genotype"] == "0|1"\n', '    check("prepare: positions of the panel\'s entries only", "rsZ1" not in st and len(st) == 13, sorted(st))\n    check("a sample with one X: entries on other chromosomes are read as two copies",\n          {r["copies"] for r in st.values()} == {"2"}, {r["copies"] for r in st.values()})\n    check("variant: record with verdict and depth", st["rsA1"]["state"] == "variant" and st["rsA1"]["genotype"] == "0|1"\n'), ('    p = run(PREP, "--positions-vcf", tmp / "positions.vcf", "--phased-vcf", tmp / "ph.vcf.gz", "--gvcf", tmp / "g3.vcf.gz",\n            "--entries-table", tmp / "entries.tsv", "--rules-table", tmp / "rules.tsv", "--pairs-table", tmp / "pairs.tsv",\n            "--sample", "S", "--bcftools", BCFTOOLS, "--out-vcf", tmp / "in3.vcf", "--out-positions", tmp / "pos3.tsv",\n', '    p = run(PREP, "--positions-vcf", tmp / "positions.vcf", "--phased-vcf", tmp / "ph.vcf.gz", "--gvcf", tmp / "g3.vcf.gz",\n            "--entries-table", tmp / "entries.tsv", "--rules-table", tmp / "rules.tsv", "--pairs-table", tmp / "pairs.tsv", "--sex-table", SEX_M,\n            "--sample", "S", "--bcftools", BCFTOOLS, "--out-vcf", tmp / "in3.vcf", "--out-positions", tmp / "pos3.tsv",\n'), ('    p = run(PREP, "--positions-vcf", tmp / "positions.vcf", "--phased-vcf", tmp / "ph2.vcf.gz", "--gvcf", tmp / "g.vcf.gz",\n            "--entries-table", tmp / "entries.tsv", "--rules-table", tmp / "rules.tsv", "--pairs-table", tmp / "pairs.tsv",\n            "--sample", "S", "--bcftools", BCFTOOLS, "--out-vcf", tmp / "in2.vcf", "--out-positions", tmp / "pos2.tsv",\n', '    p = run(PREP, "--positions-vcf", tmp / "positions.vcf", "--phased-vcf", tmp / "ph2.vcf.gz", "--gvcf", tmp / "g.vcf.gz",\n            "--entries-table", tmp / "entries.tsv", "--rules-table", tmp / "rules.tsv", "--pairs-table", tmp / "pairs.tsv", "--sex-table", SEX_M,\n            "--sample", "S", "--bcftools", BCFTOOLS, "--out-vcf", tmp / "in2.vcf", "--out-positions", tmp / "pos2.tsv",\n'), ('          p.stderr)\n\n', '          p.stderr)\n\n    # ---- one copy: GENEX on the X chromosome of the sex table outside its two-copy region, GENEY inside it\n    (tmp / "entries_x.tsv").write_text(\n        "# note\\n" + cols + "\\n"\n        "GENEA\\t1\\tr\\tdrug a\\tinformational\\tI - x\\tkv a\\tev a\\tSNP\\tchrT\\t0\\t1000\\n"\n        "GENEX\\t1\\tr\\tdrug x\\tprescriptive\\tP - x\\tkv x\\tev x\\tSNP\\tchrU\\t500\\t900\\n"\n        "GENEY\\t1\\tr\\tdrug y\\tprescriptive\\tP - x\\tkv y\\tev y\\tSNP\\tchrU\\t100\\t140\\n")\n    posx = pos[:5] + ["chrT\\t100\\trsA1\\tA\\tG\\t.\\tPASS\\tPX=GENEA\\tGT\\t0/0"] + [\n        f"chrU\\t{p_}\\t{i}\\tA\\tG\\t.\\tPASS\\tPX={g_}\\tGT\\t0/0" for p_, i, g_ in (\n            (120, "rsY1", "GENEY"), (600, "rsX1", "GENEX"), (650, "rsX2", "GENEX"), (700, "rsX3", "GENEX"),\n            (750, "rsX4", "GENEX"), (800, "rsX5", "GENEX"))]\n    (tmp / "positions_x.vcf").write_text("\\n".join(posx) + "\\n")\n    vhx = vh[:2] + ["##contig=<ID=chrU,length=100000>", \'##FORMAT=<ID=AF,Number=1,Type=Float,Description="x">\'] + vh[2:]\n    varx = [("chrT", 100, "GT:GQ:DP:PS", "0|1:30:40:90"), ("chrU", 650, "GT:GQ:DP:AF", "1/1:30:15:0.98"),\n            ("chrU", 700, "GT:GQ:DP:AF", "0/1:30:40:0.31")]\n    (tmp / "phx.vcf").write_text("\\n".join(vhx + [f"{c}\\t{p_}\\t.\\tA\\tG\\t30\\tPASS\\tF\\t{fmt}\\t{s}"\n                                                 for c, p_, fmt, s in varx]) + "\\n")\n    blocksx = [("chrT", 1, 99, "0/0", 35), ("chrU", 100, 140, "0/0", 14), ("chrU", 590, 649, "0/0", 14),\n               ("chrU", 651, 699, "0/0", 40), ("chrU", 701, 760, "0/0", 12), ("chrU", 790, 810, "./.", 30)]\n    gx = [f"{c}\\t{s}\\t.\\tN\\t<NON_REF>\\t0\\t.\\tEND={e_}\\tGT:GQ:MIN_DP\\t{gt}:50:{dp}" for c, s, e_, gt, dp in blocksx]\n    gx += [f"{c}\\t{p_}\\t.\\tA\\tG,<NON_REF>\\t30\\tPASS\\t.\\t{fmt.replace(\':PS\', \'\')}\\t{s.rsplit(\':\', 1)[0] if \'PS\' in fmt else s}"\n           for c, p_, fmt, s in varx]\n    gx.sort(key=lambda l: (l.split("\\t")[0], int(l.split("\\t")[1])))\n    (tmp / "gx.vcf").write_text("\\n".join(vhx + gx) + "\\n")\n    for f_ in ("phx.vcf", "gx.vcf"):\n        subprocess.run([BGZIP, "-f", str(tmp / f_)], check=True)\n        subprocess.run([BCFTOOLS, "index", "-t", str(tmp / (f_ + ".gz"))], check=True)\n    (tmp / "pairs_x.tsv").write_text("entry\\tvariant_a\\tvariant_b\\tname_a\\tname_b\\tdistance\\tif_unphased\\n"\n                                     "GENEX\\trsX1\\trsX2\\trsX1\\trsX2\\t50 b\\tUNPHASED TEXT X.\\n")\n\n    def prep_x(sex, tag, rules_file="rules.tsv"):\n        q = run(PREP, "--positions-vcf", tmp / "positions_x.vcf", "--phased-vcf", tmp / "phx.vcf.gz", "--gvcf", tmp / "gx.vcf.gz",\n                "--entries-table", tmp / "entries_x.tsv", "--rules-table", tmp / rules_file, "--pairs-table", tmp / "pairs_x.tsv",\n                "--sex-table", sex, "--sample", "S", "--bcftools", BCFTOOLS, "--out-vcf", tmp / f"in_{tag}.vcf",\n                "--out-positions", tmp / f"pos_{tag}.tsv", "--out-pairs", tmp / f"pr_{tag}.tsv")\n        return q, ({r["id"]: r for r in table(tmp / f"pos_{tag}.tsv")} if q.returncode == 0 else {})\n    q, xm = prep_x(SEX_M, "xm")\n    check("one X: exit 0", q.returncode == 0, q.stderr[-400:])\n    check("one X: reference at the single-copy gate, written as one allele", xm["rsX1"]["state"] == "reference" and\n          xm["rsX1"]["genotype"] == "0" and xm["rsX1"]["copies"] == "1" and xm["rsX1"]["min_depth"] == "13" and\n          "one copy" in xm["rsX1"]["reason"], xm.get("rsX1"))\n    check("one X: a homozygous variant is written as one allele, without a phase set", xm["rsX2"]["state"] == "variant" and\n          xm["rsX2"]["genotype"] == "1" and xm["rsX2"]["phase_set"] == "." and xm["rsX2"]["depth"] == "15", xm.get("rsX2"))\n    check("one X: a heterozygous genotype is a no call, with the allele fraction", xm["rsX3"]["state"] == "no call" and\n          "heterozygous genotype 0/1 at chrU:700 where the sample has one copy, allele fraction 0.31" in xm["rsX3"]["reason"],\n          xm.get("rsX3"))\n    check("one X: below the single-copy gate, and a block not genotyped as reference: no call",\n          "depth 12 below 13" in xm["rsX4"]["reason"] and "not genotyped as reference" in xm["rsX5"]["reason"]\n          and xm["rsX4"]["state"] == xm["rsX5"]["state"] == "no call", (xm.get("rsX4"), xm.get("rsX5")))\n    check("one X: an entry inside a two-copy region, and one on another chromosome, keep class gate and two alleles",\n          xm["rsY1"]["copies"] == "2" and "depth 14 below 25" in xm["rsY1"]["reason"] and\n          xm["rsA1"]["copies"] == "2" and xm["rsA1"]["genotype"] == "0|1", (xm.get("rsY1"), xm.get("rsA1")))\n    bodyx = {(x[0], int(x[1])): x for x in (l.split("\\t") for l in (tmp / "in_xm.vcf").read_text().splitlines()\n                                            if not l.startswith("#"))}\n    check("one X: call file holds one allele at every position of the entry, nothing for a no call",\n          sorted(bodyx) == [("chrT", 100), ("chrU", 600), ("chrU", 650)] and bodyx[("chrU", 600)][8:] == ["GT:DP", "0:14"]\n          and bodyx[("chrU", 650)][8:] == ["GT:DP", "1:15"] and bodyx[("chrT", 100)][9] == "0|1:90:40", sorted(bodyx))\n    notes_x = [l for l in (tmp / "pos_xm.tsv").read_text().splitlines() if l.startswith("#")]\n    check("one X: the positions table names sex, source and the entries read as present once",\n          any("sex: male (depth)" in l and "present once: GENEX;" in l and "single_x_min_depth 13" in l for l in notes_x), notes_x)\n    check("one X: a pair of the entry is not at issue", table(tmp / "pr_xm.tsv")[0]["statement"].startswith("phase not at issue"),\n          table(tmp / "pr_xm.tsv")[0]["statement"])\n    for sex_, tag_ in ((SEX_F, "xf"), (SEX_N, "xn")):\n        q, xo = prep_x(sex_, tag_)\n        check(f"two X or sex not determined ({tag_}): class gate, two alleles, heterozygous call kept",\n              q.returncode == 0 and {r["copies"] for r in xo.values()} == {"2"} and "depth 14 below 25" in xo["rsX1"]["reason"]\n              and "depth 15 below 25" in xo["rsX2"]["reason"] and xo["rsX3"]["state"] == "variant"\n              and xo["rsX3"]["genotype"] == "0/1" and "present once: none;" in (tmp / f"pos_{tag_}.tsv").read_text(),\n              (q.stderr[-200:], xo.get("rsX1")))\n    (tmp / "rules_nox.tsv").write_text((tmp / "rules.tsv").read_text().replace("single_x_min_depth\\t13\\n", ""))\n    q, _ = prep_x(SEX_M, "xbad", "rules_nox.tsv")\n    check("a rules table without single_x_min_depth is refused", q.returncode == 1 and "single_x_min_depth" in q.stderr, q.stderr)\n    (tmp / "sex_bad.tsv").write_text((tmp / "sex_m.tsv").read_text().replace("chrU:1-150", "chrU:1_150"))\n    q, _ = prep_x(tmp / "sex_bad.tsv", "xbad2")\n    check("a sex table with an unreadable region is refused", q.returncode == 1 and "chromosome:first-last" in q.stderr, q.stderr)\n\n'), ('          "genotype", "phase_set"]\n', '          "genotype", "phase_set", "copies"]\n'), ('    def prow(entry, pos_, vid, state, reason="r", role="allele-defining"):\n        return ["S", entry, "chrT", str(pos_), vid, "A", "G", role, state, reason, "30", "20", "0/0", "."]\n', '    def prow(entry, pos_, vid, state, reason="r", role="allele-defining", copies="2"):\n        return ["S", entry, "chrT", str(pos_), vid, "A", "G", role, state, reason, "30", "20", "0/0", ".", copies]\n'), ('                "--pairs", tmp / "pp.tsv", "--gene-depth", tmp / "gd.tsv", "--subpanel-depth", tmp / "sd.tsv",\n', '                "--pairs", tmp / "pp.tsv", "--sex-table", SEX_M, "--gene-depth", tmp / "gd.tsv", "--subpanel-depth", tmp / "sd.tsv",\n'), ('        r["status"] == STATUS and r["origin_note"] == ORIGIN and r["copy_number_note"] == CN for r in t.values()))\n    q = run(CELLS, "--table", tmp / "t.tsv")\n', '        r["status"] == STATUS and r["origin_note"] == ORIGIN and r["copy_number_note"] == CN for r in t.values()))\n    check("sex and its source on every row; entries on other chromosomes read as two copies", all(\n        r["sex"] == "male" and r["sex_source"] == "depth" and r["copies"] == "2" for r in t.values()))\n    q = run(CELLS, "--table", tmp / "t.tsv")\n'), ('            "--rules-table", tmp / "rules.tsv", "--pending-table", tmp / "pend.tsv", "--positions", tmp / "p.tsv",\n            "--pairs", tmp / "pp.tsv", "--gene-depth", tmp / "gd.tsv", "--subpanel-depth", tmp / "sd.tsv",\n            "--call-gene-depth", tmp / "gdc.tsv", "--depth-source", "SOURCE ONE", "--call-depth-source", "SOURCE TWO",\n', '            "--rules-table", tmp / "rules.tsv", "--pending-table", tmp / "pend.tsv", "--positions", tmp / "p.tsv",\n            "--pairs", tmp / "pp.tsv", "--sex-table", SEX_M, "--gene-depth", tmp / "gd.tsv", "--subpanel-depth", tmp / "sd.tsv",\n            "--call-gene-depth", tmp / "gdc.tsv", "--depth-source", "SOURCE ONE", "--call-depth-source", "SOURCE TWO",\n'), ('            "--rules-table", tmp / "rules.tsv", "--pending-table", tmp / "pend.tsv", "--positions", tmp / "p.tsv",\n            "--pairs", tmp / "pp.tsv", "--gene-depth", tmp / "gd.tsv", "--subpanel-depth", tmp / "sd.tsv",\n            "--engine-report", tmp / "report.json", "--engine-version", "v", "--out", tmp / "bad.tsv")\n', '            "--rules-table", tmp / "rules.tsv", "--pending-table", tmp / "pend.tsv", "--positions", tmp / "p.tsv",\n            "--pairs", tmp / "pp.tsv", "--sex-table", SEX_M, "--gene-depth", tmp / "gd.tsv", "--subpanel-depth", tmp / "sd.tsv",\n            "--engine-report", tmp / "report.json", "--engine-version", "v", "--out", tmp / "bad.tsv")\n'), ('    check("an override for an entry the panel does not have is refused", p.returncode == 1 and "GENEQ" in p.stderr, p.stderr)\n\n', '    check("an override for an entry the panel does not have is refused", p.returncode == 1 and "GENEQ" in p.stderr, p.stderr)\n\n    # ---- pgx_table.py, an entry present once (GENEX) beside one inside a two-copy region (GENEY)\n    def px_rows(copies_x):\n        return "# n\\n" + "\\t".join(ph) + "\\n" + "\\n".join("\\t".join(r) for r in (\n            prow("GENEA", 100, "rsA1", "variant"), prow("GENEX", 600, "rsX1", "reference", copies=copies_x),\n            prow("GENEX", 650, "rsX2", "variant", copies=copies_x), prow("GENEY", 120, "rsY1", "reference"))) + "\\n"\n    (tmp / "px1.tsv").write_text(px_rows("1"))\n    (tmp / "px2.tsv").write_text(px_rows("2"))\n    (tmp / "ppx.tsv").write_text("sample\\tentry\\tvariant_a\\tvariant_b\\tstatement\\n")\n    (tmp / "ovx.tsv").write_text("entry\\treporting_class\\treason\\n")\n    (tmp / "pendx.tsv").write_text("entry\\tallele_class\\n")\n    (tmp / "gdx.tsv").write_text("chrT\\t0\\t1000\\tGENEA\\t40000\\nchrU\\t500\\t900\\tGENEX\\t5600\\nchrU\\t100\\t140\\tGENEY\\t1200\\n")\n    (tmp / "sdx.tsv").write_text("chrT\\t0\\t1000\\tGENEA\\t35000\\n")\n    one = {"label": "*1", "phenotypes": ["Normal"], "activityScore": None,\n           "allele1": {"name": "*1", "function": "Normal function"}, "allele2": None}\n\n    def table_x(sex, positions_file, x_dips, out):\n        rep = {"dataVersion": "data-9", "genes": {\n            "GENEA": report["genes"]["GENEA"],\n            "GENEX": {"callSource": "MATCHER", "phased": True, "effectivelyPhased": True, "sourceDiplotypes": x_dips,\n                      "messages": []},\n            "GENEY": {"callSource": "MATCHER", "phased": True, "effectivelyPhased": True,\n                      "sourceDiplotypes": [dip("*1/*1", ["Normal"])], "messages": []}}}\n        (tmp / "report_x.json").write_text(json.dumps(rep))\n        q = run(TABLE, "--sample", "S", "--entries-table", tmp / "entries_x.tsv", "--overrides-table", tmp / "ovx.tsv",\n                "--rules-table", tmp / "rules.tsv", "--pending-table", tmp / "pendx.tsv", "--positions", tmp / positions_file,\n                "--pairs", tmp / "ppx.tsv", "--sex-table", sex, "--gene-depth", tmp / "gdx.tsv",\n                "--subpanel-depth", tmp / "sdx.tsv", "--engine-report", tmp / "report_x.json", "--engine-version", "EngineX 9.9",\n                "--out", tmp / out)\n        return q, ({r["entry"]: r for r in table(tmp / out)} if q.returncode == 0 else {})\n    q, tx = table_x(SEX_M, "px1.tsv", [one], "tx.tsv")\n    check("one X: table exits 0", q.returncode == 0, q.stderr[-400:])\n    gx_ = tx.get("GENEX", {})\n    check("one X: the result is one allele, written as hemizygous", gx_.get("diplotype") == "*1 (hemizygous)" and\n          gx_.get("phenotype") == "Normal" and gx_.get("allele_function") == "*1: Normal function", gx_)\n    check("one X: gene gate is single_x_min_depth (14.0 passes 13, would fail 25)", gx_.get("gene_mean_depth") == "14.0" and\n          gx_.get("gene_min_depth") == "13" and gx_.get("not_assessed_reason") == ".", gx_)\n    check("one X: column copies says what the entry was read as", gx_.get("copies", "").startswith("1: one chrU in this sample")\n          and "hemizygous" in gx_["copies"] and tx["GENEY"]["copies"] == "2" and tx["GENEA"]["copies"] == "2" and\n          tx["GENEY"]["gene_min_depth"] == "25" and tx["GENEY"]["diplotype"] == "*1/*1", (gx_.get("copies"), tx.get("GENEY")))\n    notes_tx = [l for l in (tmp / "tx.tsv").read_text().splitlines() if l.startswith("#")]\n    check("one X: the notes carry the statement on sex and the single-copy rule",\n          any(l == "# sex: STATEMENT OF SEX male" for l in notes_tx) and\n          any("outside chrU:1-150" in l and "gate 13" in l and "hemizygous" in l for l in notes_tx), notes_tx)\n    check("one X: no empty cell", run(CELLS, "--table", tmp / "tx.tsv").returncode == 0)\n    q, _ = table_x(SEX_M, "px1.tsv", [dip("*1/*1", ["Normal"])], "tx_bad.tsv")\n    check("one X: an engine result of two alleles is refused", q.returncode == 1 and "two alleles" in q.stderr, q.stderr)\n    q, _ = table_x(SEX_M, "px2.tsv", [one], "tx_bad2.tsv")\n    check("a positions table that reads the entry differently from the sex table is refused",\n          q.returncode == 1 and "positions table" in q.stderr, q.stderr)\n    q, tf = table_x(SEX_F, "px2.tsv", [dip("*1/*1", ["Normal"])], "tf.tsv")\n    check("two X: class gate (14.0 below 25), sex from the sample sheet on every row", q.returncode == 0 and\n          "gene interval 14.0 below 25" in tf["GENEX"]["not_assessed_reason"] and tf["GENEX"]["copies"] == "2" and\n          all(r["sex"] == "female" and r["sex_source"] == "sample sheet" for r in tf.values()), (q.stderr[-200:], tf.get("GENEX")))\n    q, tn = table_x(SEX_N, "px2.tsv", [dip("*1/*1", ["Normal"])], "tn.tsv")\n    check("sex not determined: read as two copies, and the row says so", q.returncode == 0 and\n          tn["GENEX"]["copies"].startswith("not determined: read as 2") and tn["GENEX"]["gene_min_depth"] == "25" and\n          tn["GENEY"]["copies"] == "2" and tn["GENEX"]["sex"] == "not determined", (q.stderr[-200:], tn.get("GENEX")))\n\n'), ('      (rl["subpanel_min_depth_any"], rl["subpanel_min_depth:prescriptive"], rl["gene_min_depth:prescriptive"]) == ("20", "30", "25"))\n\n', '      (rl["subpanel_min_depth_any"], rl["subpanel_min_depth:prescriptive"], rl["gene_min_depth:prescriptive"]) == ("20", "30", "25"))\ncheck("the pipeline\'s rules: the gate of an entry present once", rl.get("single_x_min_depth") == "13", rl.get("single_x_min_depth"))\ncheck("the pipeline\'s entries: every entry has an interval", all(\n    r["hg38_chrom"] and r["hg38_start"].isdigit() and r["hg38_end"].isdigit() for r in ents.values()))\n\n')], 'workflows/al_awgs.nf': [('            HG38_TRACK.out.clair3_calls, HG38_TRACK.out.clair3_phased)\n', '            HG38_TRACK.out.clair3_calls, HG38_TRACK.out.clair3_phased,\n            PREPARE_INPUT.out.sample_sex)\n')]}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "SEX_AWARE_PGX_GATE", ".pre_sex_aware_gate.bak", EDITS))
