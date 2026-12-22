# Handoff: tool outputs on aWGS_AL_v2

Branch `overhaul/v0.2`, tip 82e17c9 before this note's last commit. Nothing
pushed, no history rewritten. The decisions that followed the closing run
(reference-call run, off-panel label, sex-aware gate, ClairS-TO temporary
files, what the methylation add-on returned, backup) are in the section
"Decisions after the closing run" near the end; where it differs from an
earlier section, it is the later one that holds. The note was written as the phase went, part by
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

**Withdrawn by the later decision of 22 Dec 2026 (commit fdfcad2): Filter
values are PASS, common and non-exonic; `on_panel` stays a column.** The text
below records what was built first.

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
   **Decided later on 22 Dec 2026 and built (commit 82e17c9): see "Sex-aware
   gate" in the section "Decisions after the closing run". The G6PD row of
   the results table below is superseded by the table there.**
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
- G6PD: the gate and the wording are decided and built (sex-aware gate,
  below). Still open: the single-base reference blocks Clair3 leaves
  ungenotyped on the X chromosome of a male sample, and the provisional
  thresholds for sex from depth.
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

## Decisions after the closing run (second message of 22 Dec 2026), as applied

Commits ecc8523 (ClairS-TO temporary files), fdfcad2 (off-panel label
withdrawn) and 82e17c9 (sex-aware gate). Each passed the gates (0 open,
ceiling 6), every test file (31 now), lint, the stub run (129 tasks) and the
stored replays (identical). The changed steps then ran once for real: slice
s4 of the closing run, same run folder, pipeline copy brought to 82e17c9 by
replacing the changed files only. Exit 0, 25 minutes, 29 tasks submitted, 91
from the cache (alignments and structural-variant callers among them).

### 1. Reference calls: the separate run stays

The main Clair3 run is untouched. The reference calls for pharmacogenomics
come from the short second run over the engine's positions, as built.
Nothing changed.

### 2. Filter value "off panel" withdrawn

Filter values are PASS, common, non-exonic. `on_panel` (with `panel_label`)
stays a column. The row `off_panel_padding` is gone from
`assets/small_variant_filters.tsv`; a table that still carries it is refused
as an unknown rule, and a table whose Filter reads "off panel" is refused by
the labelling step. The line above the header of the all-rows table states
the order: common, then non-exonic, else PASS.

In the run, against the tables of the closing run before the change:

| | B-lymphoblastic | acute myeloid | mixed phenotype |
|---|---|---|---|
| all rows | 287,248 | 290,436 | 287,156 |
| common | 268,191 | 269,578 | 266,030 |
| non-exonic | 18,886 | 20,576 | 20,948 |
| PASS | 171 | 282 | 178 |
| rows of the all-rows, PASS, scored and services tables | identical | identical | identical |
| germline candidates table | identical | identical | identical |

No row carried the withdrawn value, so nothing but the counts table (one
line fewer) and the notes above the headers changed.

### 3. Sex-aware gate for the entries on the X chromosome

**The rule, as built.** An entry of the panel's pharmacogenomic table that
lies on the X chromosome outside the pseudo-autosomal regions is present once
in a sample with one X. For such an entry:
- the gate of the gene interval and of every allele-defining position is
  `single_x_min_depth` of `assets/pgx_rules.tsv` (13) in place of the gates
  of its class (25 for the prescriptive class);
- the genotype is written as one allele: the engine's call file carries
  haploid genotypes, and the table reads "<allele> (hemizygous)";
- a heterozygous genotype of the caller at one of its positions is a no call,
  with that reason and the allele fraction.
No gene is named: which entries are concerned follows from their interval.
G6PD is the only such entry of this panel. An entry in a sample with two X,
or in a sample whose sex is not determined, keeps the gates of its class and
two alleles.

**Sex.** Optional column `sex` in the sample sheet (male or female, M or F;
any other value stops the run at launch). It is no part of `meta`, so adding
it invalidates no cached task. Where the sheet gives none, `bin/sample_sex.py`
reads sex from depth on the T2T alignment: mapped reads per base of X and of
Y, each against the autosomes. Male at a Y figure of 0.15 or more; female at
a Y figure of 0.08 or less with an X figure of 0.75 or more; anything else
"not determined", and the X chromosome is then read as present twice (the
stricter gates). Chromosome names, thresholds and the two-copy regions are in
`assets/sample_sex_rules.tsv`. The source is written on every row of the
pharmacogenomics table (columns `sex`, `sex_source`, `copies`), in its notes,
and in `<id>.sample_sex.tsv`, which also keeps the reading from depth beside a
sex given in the sheet and says when the two disagree.

**Limits.**
- The thresholds are provisional: three male samples of this assay (Y 0.36 to
  0.40) and one female T2T alignment found on the server (Y 0.02, X 0.87). No
  sample of recorded sex was supplied.
- Depth reads the tumour. A male sample whose cells lost the Y chromosome and
  a female sample whose cells lost one X both read "not determined"; the sex
  then belongs in the sample sheet. A female sample is never read as one X
  from depth alone.
- PharmCAT 3.4.0 was tried on constructed input before the change: haploid
  genotypes give one allele and its phenotype; haploid and diploid genotypes
  mixed within the gene give no result. Hence one allele at every position.

**The three samples under this rule** (run = scratch run of the committed
scripts, byte for byte; no sex in the sheet, so all three are from depth):

| | B-lymphoblastic | acute myeloid | mixed phenotype |
|---|---|---|---|
| sex, source | male, depth | male, depth | male, depth |
| Y / X to autosome | 0.398 / 0.705 | 0.361 / 0.538 | 0.389 / 0.527 |
| G6PD gene depth (gate 13) | 71.4 | 17.7 | 28.5 |
| positions: reference / variant / no call (of 171) | 170 / 0 / 1 | 136 / 0 / 35 | 171 / 0 / 0 |
| lowest depth of a called position | 54 | 13 | 22 |
| G6PD | not assessed: 1 position without a call | not assessed: 35 positions without a call | B (reference) (hemizygous), phenotype Normal |

- B-lymphoblastic: the one position (chrX:154533004, depth 69) lies in a
  single-base reference block that Clair3 left ungenotyped (see the finding
  below).
- Acute myeloid: 34 positions have a depth of 11 or 12, below 13; one more
  lies in an ungenotyped block at depth 18. The gene's mean depth (17.7)
  passes the gate; one stretch of the gene does not.
- Every other row of the three tables is unchanged apart from the three new
  columns.

**Correction.** An earlier report said that G6PD sits on a single X in these
samples and that its depth is therefore half the autosomal one. All three
samples are male by Y reads, but that holds for two of them only. In the
B-lymphoblastic sample the X figure is 0.705 and the methylation add-on's
copy number reads 44% of the X chromosome at two copies: a gain over part of
X in the tumour. Its G6PD depth (71.4) is close to that of the autosomal
entries, which fits the gene lying in the gained part. The germline still has
one X, and a duplicated X carries the same alleles, so the hemizygous reading
stands; the sample shows why sex is read from the Y figure and not from the
depth of X.

**Finding: reference blocks left ungenotyped on a single X.** At a few
single bases of a GC-rich stretch of the gene (chrX:154533002 to 154533014)
the reference-call run writes a block with no genotype and quality 0, its
likelihoods favouring a heterozygous site (for instance 32 / 0 / 1622 for
reference / heterozygous / alternative at depth 69). The caller's model has
two copies; on one X a heterozygous site cannot be germline, and between the
two genotypes one X allows the reference is far more likely. It happens in
all three samples at neighbouring bases; where the base is an engine position
the gene reads "not assessed" (B-lymphoblastic, acute myeloid). Not changed:
turning such a block into a reference call is a rule, and a missing or
ungenotyped position is never read as reference without a decision. For the
laboratory: for an entry present once, read such a block as reference when
its likelihood for the reference genotype beats the one for the alternative
genotype by a margin kept in the rules table, or leave it a no call.

### 4. `germline_disclosure`

Default left as it is (true), until the laboratory decides.

### 5. ClairS-TO temporary files

The tool keeps its working files in `tmp_<sample>` inside its output folder.
The step now removes every such folder when it ends, whether the tool
finished or failed, and writes the size of the output folder to the task log.
The tool is called exactly as before; the SNV and indel records of the run
after the fix are identical to those before it in all three samples.

Disk written to the work directory, measured by task folder:

| | closing run before the fix | after the fix |
|---|---|---|
| ClairS-TO, B-lymphoblastic | 61.1 GB | 9.4 MB |
| ClairS-TO, acute myeloid | 31.8 GB | 9.0 MB |
| ClairS-TO, mixed phenotype | 50.6 GB | 9.2 MB |
| ClairS-TO, three samples | 143.5 GB | 28 MB |
| every task of the run from the cached alignments (110 tasks) | 150.1 GB | 6.6 GB |
| slice s4 alone (29 tasks: the changed steps and what follows them) | | 2.8 GB |

After the fix the largest steps are the outside-services step (1.3 GB for the
three samples), the annotation step (0.65 GB), the OncoVI step (0.62 GB),
the IGV pages (0.70 GB) and the phased Clair3 run (0.58 GB). The peak during
the run is unchanged: while the three ClairS-TO tasks run side by side their
temporary files take about 143 GB (free space on /goast went from 592 to
450 GB and back to 591).

Leftovers: the three temporary folders that the closing run had left were
removed (144 GB freed; the call files and logs beside them are kept). Nine
more, from the three earlier runs of this branch on the same work directory
(21 Dec 17:22 to 18:10, 21 Dec 22:02 to 22:08, 22 Dec 07:24 to 07:29), held
435 GB. They were removed later on 22 Dec 2026 on the laboratory's word, the
nine listed folders and nothing else: free space on /goast went from 589 to
1020 GB, and the call files and task logs beside each of them are kept. No
ClairS-TO temporary folder is left in that work directory.

Not changed, noted: the ClairS-TO image is referenced by a moving tag
(`hkubal/clairs-to:latest`); the image on the server is
`sha256:4587ee63...` of 11 May 2026.

### 6. What the methylation add-on returned

From `addons/sparsh_multiome/<sample>/<sample>.sparsh_multiome/` of the
closing run (`<sample>.summary.json`, `.class_call.tsv`,
`.ichorcna_ploidy.json`), tool at its pinned tag v0.5.9. Research use only: none of it
feeds the classification, and none of it was compared with a gold standard
here. The tool's lineage gate reads "not assigned" in all three, because the
SPARSH classifier is not wired and hands it no prediction; the readings that
depend on that gate are "not applicable".

| | B-lymphoblastic | acute myeloid | mixed phenotype |
|---|---|---|---|
| methylation check | passed, 99.4% of the model's CpGs | passed, 98.3% | passed, 99.7% |
| class | BALL-ZNF384-r | none at class level; family AML | ALAL-BCL11B |
| probability | 0.998 (class) | 0.969 (family); best class candidates AML-CEBPA 0.40, AML-HOXdys 0.35, AML-KMT2A-r 0.17 | 0.999 (class) |
| lineage probability | B-ALL 0.9996 | AML 0.969, T-ALL 0.023 | mixed or ambiguous lineage 0.99998 |
| the tool's own verdict | primary call, one modality | unplaced: low confidence at class level | primary call, one modality |
| runner-up | BALL-BCR_ABL1_PAX5alt 0.0013 | AML-HOXdys | ALAL-MLLT10-r 0.0012 |
| copy number summary | 46 chromosomes, 1 abnormality: del(4q) | 45 chromosomes, 1 abnormality: -7 | 46 chromosomes, no large abnormality |
| focal changes listed | deletions at 8p23 (2 Mb), 14q31 (3 Mb), 15q11 (3 Mb), 19q13 (1 Mb) | deletions at 8p23 (2 Mb), 15q11 (3 Mb) | deletions at 8p23 (2 Mb), 14q31 (3 Mb) |
| ploidy, tumour fraction | 1.98, 0.83 | 1.94, 0.90 | 2.00, 0.77 |
| allele balance | balanced on two-copy chromosomes; one parent on 4q | balanced on two-copy chromosomes; one parent on chromosome 7 | balanced on two-copy chromosomes |
| its junction scan (catalogue pairs) | none | GATA2::MECOM, 3q21.3 to 3q26.2, 20 reads, "requires confirmation" | none |
| sex (Y reads) | male | male | male |

Against the known results, by lesion, as facts only:
- Acute myeloid: the add-on's copy number calls the loss of chromosome 7 (the
  pipeline's own ichorCNA reports tumour fraction 0; part D is parked) and
  reads MECOM at 3q26 as two copies with no gain; its junction scan sees the
  inv(3) junction between GATA2 and MECOM. Its class list has no class for
  that lesion, and the sample stays at family level.
- B-lymphoblastic: the class is the ZNF384-rearranged one; its junction scan
  finds no junction of its catalogue pairs. It lists no IKZF1 deletion (its
  copy number works on 2,546 bins for the genome, each about 1 Mb; the
  pipeline's structural table has the 50.7 kb deletion).
  Its copy number also has 44% of the X chromosome at two copies, which is
  not in its list of abnormalities.
- Mixed phenotype: the class is the BCL11B one; no loss of 5 or 5q, 7 or 7q,
  no gain of 8, in line with the FISH negatives. The fit with the lowest
  penalty was a near-tetraploid one (3.99n, tumour fraction 0.97); the tool
  set it aside for the near-diploid one and says that a doubled genome cannot
  be excluded on copy number alone.
- The focal deletions at 8p23 and 15q11 are listed in all three samples and
  the one at 14q31 in two. The same focal changes in unrelated samples point
  to the assay or the reference rather than to three tumours; not looked into
  (copy number is parked).

### 7. Backup

A git bundle of `overhaul/v0.2` on the system disk (`/home`, a different
physical disk from `/goast`), in `/home/hemat/backups/leukemia_awgs/`, each
with a `.sha256` file beside it: one of tip 298056e, written before these
changes, and one of each later tip up to the one that holds this note (each
name carries its short commit). Each was verified (`git bundle verify`, checksum) and the first was
restored once as a test (same tip, 153 commits, 356 files). Nothing was
pushed. The bundles hold the branch only: the untracked `docs/OVERHAUL_BRIEF.md`
and `docs/design/` are not in them, and `/home` has about 23 GB free.

## Open at the end of the phase

Decided on 22 Dec 2026 after the closing run, and applied (section above):
the separate reference-call run stays; the Filter value "off panel" is
withdrawn; the sex-aware gate for entries on the X chromosome.

For the laboratory to decide:
1. `germline_disclosure` default true: left as it is until decided.
2. Reference blocks that Clair3 leaves ungenotyped on a single X: a no call
   as now, or read as reference by a margin of likelihoods kept in the rules
   table.
3. The thresholds for sex from depth: provisional until samples of recorded
   sex are run; the sample sheet column overrides them today.
4. Review marks still open from Part B: I02, F02, F03, F04, C12.

Not done, by decision or by lack of access:
- Part D (ichorCNA tumour fraction 0, karyotype, allelic state): parked.
- Samples of known pharmacogenomic genotype; PharmCAT 3.5.1; callers for
  CYP2D6, HLA and the repeat alleles.
- SPARSH classifier (`--sparsh`); an environment for the multiome tool built
  from the pinned commit; the applicability-domain comparison. The first two
  need internet access or a clone on the server.
- VariantValidator still runs against the public service; the local
  container is the laboratory's to restart, and the endpoint is a parameter.
- The ClairS-TO image is referenced by a moving tag, not by a digest.
- The report bundle was not built in the closing run (as before).
- The report: the new tables are not shown anywhere, the old Clair3-only
  path still feeds it, and M2 is held for the reporting phase.
