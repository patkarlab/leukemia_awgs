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

EDITS = {'bin/pgx_prepare_calls.py': [('  reference   no such record, and the gVCF of the same caller has reference\n', "  reference   no such record, and the gVCF of the same caller (its\n              reference-call run over the engine's positions) has reference\n"), ('              caller, no record at all): nothing is written, so the engine\n              sees a no call, and the reason is recorded\n', '              caller, a reference block the caller did not genotype, a variant\n              record in the gVCF that the call file does not have, no record\n              at all): nothing is written, so the engine sees a no call, and\n              the reason is recorded\n'), ('A missing position is never read as reference.\n', 'A missing position is never read as reference. The genotype quality the\ncaller gives is written beside each state (the lowest one of the records\nused); it is a fact for the reader and no gate.\n'), ('                   genotype, phase set\n', '                   genotype quality, genotype, phase set\n'), ('__version__ = "0.1.0"\n', '__version__ = "0.2.0"\n'), ('    cover = sorted((r for r in blocks if r[0] == p["chrom"] and r[1] <= last and r[2] >= first\n                    and r[3][4] == "<NON_REF>"), key=lambda r: r[1])\n', '    over = [r for r in blocks if r[0] == p["chrom"] and r[1] <= last and r[2] >= first]\n    other = [r for r in over if r[3][4] != "<NON_REF>"]\n    if other:\n        r = other[0]\n        s = sample_fields(r[3])\n        return "no call", (f"the gVCF has a variant record at {r[0]}:{r[1]} (verdict {r[3][6]}) "\n                           f"that the phased call file does not have"), \\\n            s.get("DP", "not given"), s.get("GT", "."), ".", None\n    cover = sorted((r for r in over if r[3][4] == "<NON_REF>"), key=lambda r: r[1])\n'), ('    return "reference", "reference block of the gVCF", f"{depth:g}", "0/0", ".", None\n\n', '    return "reference", "reference block of the gVCF", f"{depth:g}", "0/0", ".", None\n\n\ndef quality_of(p, variants, blocks):\n    """Lowest genotype quality of the records over the position: those of the call file, else of the gVCF."""\n    first, last = p["pos"], p["pos"] + len(p["ref"]) - 1\n    for source in (variants, blocks):\n        values = [number(sample_fields(r[3]).get("GQ")) for r in source\n                  if r[0] == p["chrom"] and r[1] <= last and r[2] >= first]\n        if values:\n            known = [v for v in values if v is not None]\n            return f"{min(known):g}" if known else "not given"\n    return "not given"\n\n'), ('                state_of(p, variants, blocks, gate, verdict)\n            if p["state"] == "variant":\n', '                state_of(p, variants, blocks, gate, verdict)\n            p["genotype_quality"] = quality_of(p, variants, blocks)\n            if p["state"] == "variant":\n'), ('                "min_depth", "genotype", "phase_set"]\n', '                "min_depth", "genotype_quality", "genotype", "phase_set"]\n')], 'bin/pgx_table.py': [('per-base depths); the mean is that sum over the length.\n', 'per-base depths); the mean is that sum over the length. The gates use\n--gene-depth and --subpanel-depth (the alignment and intervals of the run\nacceptance). --call-gene-depth, when given, is the same measure on the\nalignment the calls are made on; it is shown beside the first\n(gene_mean_depth_calls) and gates nothing. The two sources are named in the\nnotes at the top of the table.\n'), ('__version__ = "0.1.0"\n', '__version__ = "0.2.0"\n'), ('           "gene_mean_depth", "gene_min_depth", "subpanel_mean_depth", "subpanel_min_depth",\n', '           "gene_mean_depth", "gene_min_depth", "gene_mean_depth_calls", "subpanel_mean_depth", "subpanel_min_depth",\n'), ('    ap.add_argument("--subpanel-depth", required=True, type=Path, help="bedcov table over the sub-panel")\n    ap.add_argument("--engine-report", required=True, type=Path, help="the engine\'s report (JSON)")\n', '    ap.add_argument("--subpanel-depth", required=True, type=Path, help="bedcov table over the sub-panel")\n    ap.add_argument("--call-gene-depth", type=Path,\n                    help="bedcov table over the gene intervals on the alignment the calls are made on")\n    ap.add_argument("--depth-source", help="what --gene-depth and --subpanel-depth were measured on (for the notes)")\n    ap.add_argument("--call-depth-source", help="what --call-gene-depth was measured on (for the notes)")\n    ap.add_argument("--engine-report", required=True, type=Path, help="the engine\'s report (JSON)")\n'), ('        _, sub_depth = mean_depths(args.subpanel_depth)\n        report = json.loads(args.engine_report.read_text())\n', '        _, sub_depth = mean_depths(args.subpanel_depth)\n        call_depth = mean_depths(args.call_gene_depth)[0] if args.call_gene_depth else {}\n        report = json.loads(args.engine_report.read_text())\n'), ('                "gene_min_depth": "" if g_gate is None else f"{g_gate:g}",\n                "subpanel_mean_depth": f"{sub_depth:.1f}", "subpanel_min_depth": f"{s_need:g}",\n', '                "gene_min_depth": "" if g_gate is None else f"{g_gate:g}",\n                "gene_mean_depth_calls": f"{call_depth[name]:.1f}" if name in call_depth else "",\n                "subpanel_mean_depth": f"{sub_depth:.1f}", "subpanel_min_depth": f"{s_need:g}",\n'), ('                          + "; ".join(f"{k} {v}" for k, v in sorted(dates.items()) if k in known) + "\\n")\n            out.write(f"# every row: {rules[\'status\']}\\n")\n', '                          + "; ".join(f"{k} {v}" for k, v in sorted(dates.items()) if k in known) + "\\n")\n            if args.depth_source:\n                out.write(f"# gene_mean_depth and subpanel_mean_depth (the gates): {args.depth_source}\\n")\n            if args.call_depth_source:\n                out.write(f"# gene_mean_depth_calls (no gate): {args.call_depth_source}\\n")\n            out.write(f"# every row: {rules[\'status\']}\\n")\n')], 'conf/modules.config': [('    }\n    withName: GERMLINE_GENE_SV {\n', '    }\n    withName: PGX_ENGINE_FACTS {\n        publishDir = [ path: { "${params.outdir}/hg38/calls/pharmacogenomics/engine/${panel}" },\n                       mode: \'copy\', pattern: \'*.{bed,txt,tsv}\' ]\n    }\n    withName: CLAIR3_REFERENCE_CALLS {\n        publishDir = [ path: { "${params.outdir}/hg38/calls/pharmacogenomics/${meta.id}" },\n                       mode: \'copy\', pattern: \'*.reference_calls.gvcf.gz*\' ]\n    }\n    withName: PHARMACOGENOMICS {\n        publishDir = [ path: { "${params.outdir}/hg38/calls/pharmacogenomics/${meta.id}" },\n                       mode: \'copy\', pattern: \'*.{pharmacogenomics.tsv,pgx_positions.tsv,pgx_phase_pairs.tsv,pgx_gene_depth.tsv,pgx_subpanel_depth.tsv,pgx_gene_depth_calls.tsv,pgx_calls.vcf.gz,pgx_calls.vcf.gz.tbi,pgx_engine}\' ]\n    }\n    withName: GERMLINE_GENE_SV {\n')], 'conf/panels.config': [('            pgx_genes_hg38 = "${projectDir}/assets/aWGS_AL_v2_pgx_genes_hg38.bed"\n\n', '            pgx_genes_hg38 = "${projectDir}/assets/aWGS_AL_v2_pgx_genes_hg38.bed"\n            // Pharmacogenomic entries with their reporting class, derived\n            // from the bundle\'s workbook by bin/derive_pgx_entries.py. A\n            // panel without this key gets no pharmacogenomics table and no\n            // reference-call run.\n            pgx_entries    = "${projectDir}/assets/aWGS_AL_v2_pgx_entries.tsv"\n\n'), ("                germline_genes  : '64fac122',\n            ]\n", "                germline_genes  : '64fac122',\n                pgx_entries     : '11dfae8e',\n            ]\n")], 'nextflow.config': [('\n    // ===== ichorCNA (hg38 large CNV) =====\n', '\n    // ===== Pharmacogenomics (a panel whose block names pgx_entries) =====\n    // Its own switch, apart from germline_disclosure. false: no table and\n    // no reference-call run.\n    pharmacogenomics          = true\n    // The star-allele engine: a pinned image and the version it must report.\n    // The dates of its allele definition tables are read from the image and\n    // written into every table.\n    pharmcat_image            = \'pgkb/pharmcat@sha256:bc498d55c33094002bd7e14221a6b3fcd7243a587675369bc1a5ecf6ac0e5319\'\n    pharmcat_version          = \'3.4.0\'\n    // Depth gates, the texts written on every row, the regions of the\n    // reference-call run, and the gene-specific values (classes in force,\n    // phase pairs, pending allele classes, retired allele names).\n    pgx_rules                 = "${projectDir}/assets/pgx_rules.tsv"\n    pgx_reporting_overrides   = "${projectDir}/assets/pgx_reporting_overrides.tsv"\n    pgx_phase_pairs           = "${projectDir}/assets/pgx_phase_pairs.tsv"\n    pgx_pending_alleles       = "${projectDir}/assets/pgx_pending_alleles.tsv"\n    pgx_retired_nomenclature  = "${projectDir}/assets/pgx_retired_nomenclature.tsv"\n\n    // ===== ichorCNA (hg38 large CNV) =====\n')], 'subworkflows/local/hg38_track.nf': [('    clair3_phased_outdir = params.skip_clair3_phased ? Channel.empty() : CLAIR3_PHASED.out.outdir\n    al_report            = (params.skip_clair3_phased || params.skip_vep_annotate || params.skip_al_filter) ? Channel.empty() : FILTER_AL_REPORT.out.clinical\n', '    clair3_phased_outdir = params.skip_clair3_phased ? Channel.empty() : CLAIR3_PHASED.out.outdir\n    clair3_calls         = params.skip_clair3_phased ? Channel.empty() : CLAIR3_PHASED.out.merge_output\n    clair3_phased        = params.skip_clair3_phased ? Channel.empty() : CLAIR3_PHASED.out.phased\n    al_report            = (params.skip_clair3_phased || params.skip_vep_annotate || params.skip_al_filter) ? Channel.empty() : FILTER_AL_REPORT.out.clinical\n')], 'tests/test_pharmacogenomics.py': [('bin/derive_pgx_entries.py, bin/pgx_prepare_calls.py, bin/pgx_table.py and\n', 'bin/derive_pgx_entries.py, bin/pgx_prepare_calls.py,\nbin/pgx_reference_regions.py, bin/pgx_table.py and\n'), ('     that is no position of the engine: a missing position is never reference\n  8. pairs: phased together (cis or trans, calls between counted), not phased\n', '     that is no position of the engine: a missing position is never reference\n 17. the genotype quality of the records used is written beside each state;\n     a variant record of the gVCF that the call file does not have is a no\n     call with that reason\n  8. pairs: phased together (cis or trans, calls between counted), not phased\n'), ('     together (the text of the table), not at issue, no call\npgx_table.py\n', '     together (the text of the table), not at issue, no call\npgx_reference_regions.py\n 16. a window around every position of an entry of the panel, widened by the\n     padding of the rules table, merged where they touch, entries named; a\n     position of another gene gives no window; a lead-in window before the\n     first window of a chromosome, none when its length is 0 or it does not\n     fit; a missing value of the rules table is refused\npgx_table.py\n'), (' 14. status, origin and copy number text on every row; no empty cell\ncheck_retired_names.py\n', ' 14. status, origin and copy number text on every row; no empty cell\n 18. the gene depth on the alignment of the calls is shown beside the depth\n     that gates, when given; the two sources are named in the notes\ncheck_retired_names.py\n'), ('RETIRED = REPO / "bin" / "check_retired_names.py"\nCELLS = REPO / "bin" / "check_table_cells.py"\n', 'RETIRED = REPO / "bin" / "check_retired_names.py"\nREGIONS = REPO / "bin" / "pgx_reference_regions.py"\nCELLS = REPO / "bin" / "check_table_cells.py"\n'), ('          "not genotyped as reference" in st["rsA7"]["reason"], st["rsA7"])\n    check("position of interest marked", st["rsA4"]["role"] == "position of interest" and st["rsA4"]["state"] == "reference"\n', '          "not genotyped as reference" in st["rsA7"]["reason"], st["rsA7"])\n    check("genotype quality: of the call record, of the blocks, not given without a record",\n          (st["rsA1"]["genotype_quality"], st["rsA3"]["genotype_quality"], st["rsA6"]["genotype_quality"],\n           st["rsB1"]["genotype_quality"]) == ("30", "50", "not given", "3"),\n          [st[k]["genotype_quality"] for k in ("rsA1", "rsA3", "rsA6", "rsB1")])\n    check("position of interest marked", st["rsA4"]["role"] == "position of interest" and st["rsA4"]["state"] == "reference"\n'), ('    check("pair with an unknown variant: not assessed", "rsQ9 is not a position of the engine" in pr[("rsC1", "rsQ9")])\n    # cis\n', '    check("pair with an unknown variant: not assessed", "rsQ9 is not a position of the engine" in pr[("rsC1", "rsQ9")])\n    # a variant record of the gVCF that the call file does not have\n    g3 = g + ["chrT\\t400\\t.\\tG\\tA,<NON_REF>\\t30\\tPASS\\t.\\tGT:GQ:DP\\t0/1:28:40"]\n    g3.sort(key=lambda l: int(l.split("\\t")[1]))\n    (tmp / "g3.vcf").write_text("\\n".join(vh + g3) + "\\n")\n    subprocess.run([BGZIP, "-f", str(tmp / "g3.vcf")], check=True)\n    subprocess.run([BCFTOOLS, "index", "-t", str(tmp / "g3.vcf.gz")], check=True)\n    p = run(PREP, "--positions-vcf", tmp / "positions.vcf", "--phased-vcf", tmp / "ph.vcf.gz", "--gvcf", tmp / "g3.vcf.gz",\n            "--entries-table", tmp / "entries.tsv", "--rules-table", tmp / "rules.tsv", "--pairs-table", tmp / "pairs.tsv",\n            "--sample", "S", "--bcftools", BCFTOOLS, "--out-vcf", tmp / "in3.vcf", "--out-positions", tmp / "pos3.tsv",\n            "--out-pairs", tmp / "pr3.tsv")\n    st3 = {r["id"]: r for r in table(tmp / "pos3.tsv")} if p.returncode == 0 else {}\n    check("no call: the gVCF has a variant record the call file does not have", st3.get("rsA4", {}).get("state") == "no call"\n          and "variant record at chrT:400 (verdict PASS)" in st3["rsA4"]["reason"] and st3["rsA4"]["genotype_quality"] == "28",\n          st3.get("rsA4"))\n    check("that position is not written to the call file",\n          not any(l.startswith("chrT\\t400\\t") for l in (tmp / "in3.vcf").read_text().splitlines()))\n    check("every other position is as before",\n          all(st3[k]["state"] == st[k]["state"] for k in st if k != "rsA4"))\n    # cis\n'), ('          p.stderr)\n\n', '          p.stderr)\n\n    # ---- pgx_reference_regions.py\n    p = run(REGIONS, "--positions-vcf", tmp / "positions.vcf", "--entries-table", tmp / "entries.tsv",\n            "--rules-table", tmp / "rules.tsv", "--out", tmp / "regions.bed")\n    check("regions: no padding value in the rules table is refused", p.returncode != 0 and "reference_window_padding" in p.stderr, p.stderr)\n    (tmp / "rules_nolead.tsv").write_text((tmp / "rules.tsv").read_text() + "reference_window_padding\\t10\\n")\n    p = run(REGIONS, "--positions-vcf", tmp / "positions.vcf", "--entries-table", tmp / "entries.tsv",\n            "--rules-table", tmp / "rules_nolead.tsv", "--out", tmp / "regions.bed")\n    check("regions: no lead-in value in the rules table is refused", p.returncode != 0 and "reference_lead_in" in p.stderr, p.stderr)\n    (tmp / "rules_pad.tsv").write_text((tmp / "rules.tsv").read_text() + "reference_window_padding\\t10\\n"\n                                       "reference_lead_in_distance\\t50\\nreference_lead_in_length\\t0\\n")\n    p = run(REGIONS, "--positions-vcf", tmp / "positions.vcf", "--entries-table", tmp / "entries.tsv",\n            "--rules-table", tmp / "rules_pad.tsv", "--out", tmp / "regions.bed")\n    got = [tuple(l.split("\\t")) for l in (tmp / "regions.bed").read_text().splitlines()] if p.returncode == 0 else []\n    want = [("chrT", "89", "110", "GENEA"), ("chrT", "189", "210", "GENEA"), ("chrT", "289", "313", "GENEA"),\n            ("chrT", "389", "410", "GENEA"), ("chrT", "439", "510", "GENEA,GENEB"), ("chrT", "589", "610", "GENEB"),\n            ("chrT", "789", "830", "GENEC"), ("chrT", "889", "910", "GENEA"), ("chrT", "939", "960", "GENEA")]\n    check("regions: padded windows, merged where they touch, entries named", got == want, got)\n    check("regions: a position of another gene gives no window", not any(int(a) <= 699 < int(b) for _, a, b, _ in got), got)\n    def regions_with(distance, length):\n        (tmp / "rules_lead.tsv").write_text((tmp / "rules.tsv").read_text() + "reference_window_padding\\t10\\n"\n                                            f"reference_lead_in_distance\\t{distance}\\nreference_lead_in_length\\t{length}\\n")\n        q = run(REGIONS, "--positions-vcf", tmp / "positions.vcf", "--entries-table", tmp / "entries.tsv",\n                "--rules-table", tmp / "rules_lead.tsv", "--out", tmp / "regions_lead.bed")\n        return [tuple(l.split("\\t")) for l in (tmp / "regions_lead.bed").read_text().splitlines()] if q.returncode == 0 else []\n    check("regions: a lead-in window before the first window of the chromosome",\n          regions_with(50, 20) == [("chrT", "19", "39", "lead-in")] + want, regions_with(50, 20)[:2])\n    check("regions: no lead-in when it does not fit before the first window", regions_with(80, 20) == want)\n    (tmp / "rules_pad0.tsv").write_text((tmp / "rules.tsv").read_text() + "reference_window_padding\\t0\\n"\n                                        "reference_lead_in_distance\\t0\\nreference_lead_in_length\\t0\\n")\n    p = run(REGIONS, "--positions-vcf", tmp / "positions.vcf", "--entries-table", tmp / "entries.tsv",\n            "--rules-table", tmp / "rules_pad0.tsv", "--out", tmp / "regions0.bed")\n    got0 = [l.split("\\t")[:3] for l in (tmp / "regions0.bed").read_text().splitlines()] if p.returncode == 0 else []\n    check("regions: without padding a window is the reference allele", ["chrT", "299", "303"] in got0 and ["chrT", "99", "100"] in got0, got0)\n    (tmp / "entries_none.tsv").write_text("# note\\n" + cols + "\\nGENEQ\\t1\\tr\\tdrug q\\tinformational\\tI - x\\tkv\\tev\\tSNP\\n")\n    p = run(REGIONS, "--positions-vcf", tmp / "positions.vcf", "--entries-table", tmp / "entries_none.tsv",\n            "--rules-table", tmp / "rules_pad.tsv", "--out", tmp / "regions_none.bed")\n    check("regions: no position of any entry is refused", p.returncode != 0 and "no position" in p.stderr, p.stderr)\n\n'), ('          and "GENEA 2026-01-02" in notes[1] and "GENEZ" not in notes[1] and STATUS in notes[2], notes[:3])\n    p, t2 = make("t2.tsv", 28000)\n', '          and "GENEA 2026-01-02" in notes[1] and "GENEZ" not in notes[1] and STATUS in notes[2], notes[:3])\n    check("no depth of the call alignment given: the cell reads \'.\'", a["gene_mean_depth_calls"] == ".", a["gene_mean_depth_calls"])\n    (tmp / "gdc.tsv").write_text("chrT\\t0\\t1000\\tGENEA\\t500\\nchrT\\t1000\\t2000\\tGENEB\\t30000\\n")\n    (tmp / "sd.tsv").write_text("chrT\\t0\\t1000\\tGENEA,GENEB\\t35000\\nchrT\\t5000\\t6000\\tGENEF\\t35000\\n")\n    p = run(TABLE, "--sample", "S", "--entries-table", tmp / "entries.tsv", "--overrides-table", tmp / "ov.tsv",\n            "--rules-table", tmp / "rules.tsv", "--pending-table", tmp / "pend.tsv", "--positions", tmp / "p.tsv",\n            "--pairs", tmp / "pp.tsv", "--gene-depth", tmp / "gd.tsv", "--subpanel-depth", tmp / "sd.tsv",\n            "--call-gene-depth", tmp / "gdc.tsv", "--depth-source", "SOURCE ONE", "--call-depth-source", "SOURCE TWO",\n            "--engine-report", tmp / "report.json", "--engine-version", "EngineX 9.9", "--definitions", tmp / "defs.tsv",\n            "--out", tmp / "tc.tsv")\n    tc = {(r["entry"], r["allele_class"]): r for r in table(tmp / "tc.tsv")} if p.returncode == 0 else {}\n    check("depth on the alignment of the calls beside the depth that gates",\n          p.returncode == 0 and tc[("GENEA", ".")]["gene_mean_depth_calls"] == "0.5" and tc[("GENEA", ".")]["gene_mean_depth"] == "40.0"\n          and tc[("GENEA", ".")]["diplotype"] == a["diplotype"] and tc[("GENEC", ".")]["gene_mean_depth_calls"] == ".", p.stderr[-300:])\n    notes_c = [l for l in (tmp / "tc.tsv").read_text().splitlines() if l.startswith("#")]\n    check("the two depth sources are named in the notes", any("(the gates): SOURCE ONE" in l for l in notes_c)\n          and any("(no gate): SOURCE TWO" in l for l in notes_c), notes_c)\n    check("no empty cell with the extra depth", run(CELLS, "--table", tmp / "tc.tsv").returncode == 0)\n    p, t2 = make("t2.tsv", 28000)\n')], 'workflows/al_awgs.nf': [("include { HG38_TRACK    } from '../subworkflows/local/hg38_track.nf'\ninclude { IGV_SNAPSHOTS } from '../modules/local/igv_snapshots.nf'\n", "include { HG38_TRACK    } from '../subworkflows/local/hg38_track.nf'\ninclude { PGX           } from '../subworkflows/local/pharmacogenomics.nf'\ninclude { IGV_SNAPSHOTS } from '../modules/local/igv_snapshots.nf'\n"), ('    if (!params.skip_hg38_track) { HG38_TRACK(minknow_bams) }\n\n', '    if (!params.skip_hg38_track) { HG38_TRACK(minknow_bams) }\n\n    // Pharmacogenomics table, for the samples of a panel that names\n    // pharmacogenomic entries. Its own switch. Needs both alignments (depth\n    // for run acceptance on T2T, calls on hg38) and the calls of the\n    // germline caller, whose own run it leaves as it is.\n    if (params.pharmacogenomics && !params.skip_t2t_track && !params.skip_hg38_track &&\n            !params.skip_clair3_phased) {\n        PGX(HG38_TRACK.out.hg38_bam_bai, T2T_TRACK.out.t2t_bam_bai,\n            HG38_TRACK.out.clair3_calls, HG38_TRACK.out.clair3_phased)\n    }\n\n')]}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "PGX_WIRING_APPLIED", ".pre_pgx_wiring.bak", EDITS))
