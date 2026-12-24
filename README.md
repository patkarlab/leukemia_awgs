# leukemia_awgs

**Adaptive whole-genome sequencing (Oxford Nanopore) for acute leukaemia —
a dual-reference, multi-caller pipeline covering AML and B/T-ALL, ported from
[patkarlab/mm-awgs-nextflow](https://github.com/patkarlab/mm-awgs-nextflow).**

Status: `v0.1.0-dev`. See [Scope](#scope) and [Known limitations](#known-limitations).

## Why dual reference

| Reference | Used for | Why |
|---|---|---|
| **T2T-CHM13v2.0** | **Adaptive sampling on the P2i**, SV calling, fusion annotation, intragenic duplication, on-target QC | Fusion partners cluster in regions hg38 represents poorly. KMT2A sits in a segmentally duplicated stretch of 11q23 where hg38 alt-contigs pull away the supplementary alignments that intragenic duplication calling depends on. The Ig and TR loci are fully assembled in T2T and fragmented in hg38. |
| **hg38** | SNV, indel, large CNV, phased germline, VEP annotation, tandem duplication | Mature tooling. ClairS-TO, ichorCNA, Clair3 and VEP all ship hg38-coordinate reference panels. Clinical exon numbering and the ELN 2022 risk tables assume hg38. |

Both tracks consume the same MinKNOW BAM and run in parallel, but they are not
equal partners. Adaptive sampling runs against T2T on the P2i, so the
NC_-named T2T BED is the contract with the instrument and decides whether
reads exist at all; reads outside it are ejected mid-strand. The hg38 BED is
downstream only and decides whether data that already exists gets analysed.

That asymmetry matters when the two disagree. A region on T2T but not hg38 was
sequenced and merely goes unanalysed, which a rebuilt hg38 BED and a re-run of
the hg38 track recovers from the existing BAMs. A region on hg38 but not T2T
was never enriched, so downstream callers run over it and find close to
nothing, and no reanalysis recovers it. `bin/check_panel_consistency.py`
reports both, worst first.

## One panel, and two legacy panels

New runs use `AL_v2`: aWGS_AL_v2, the laboratory's unified acute-leukaemia
panel, with the BEDs as released at rev 5.2. One panel serves AML and ALL, so
every row of the fusion dictionary, every anchor and every focal duplication
target applies to every sample. The first AML and ALL panels are kept as the
blocks `AML` and `ALL`, so that runs sequenced on them can be reanalysed with
the same result. They are not for new runs.

Panel selection is per sample, by the `panel` column of the sample sheet,
falling back to `--panel` (default `AL_v2`). A batch spanning several flow
cells runs in one invocation and each sample resolves its own files.

| | AL_v2 | AML (legacy) | ALL (legacy) |
|---|---|---|---|
| T2T intervals / bases | 472 / 177.77 Mb | 117 / 31.83 Mb | 129 / 41.60 Mb |
| hg38 intervals / bases | 455 / 176.27 Mb | 117 / 31.32 Mb | 128 / 40.59 Mb |
| Fraction of T2T-CHM13v2.0 | 5.70% | 1.02% | 1.33% |
| Rows of the disease-scoped tables that apply | all | AML and BOTH | ALL and BOTH |

Two gates run before any sample is processed. The panel-consistency gate
checks that the BEDs, the dictionary, the anchors and the lesion targets of
each panel in the sheet agree. The enrichment gate asks, for every `AL_v2`
sample, which target BED MinKNOW was loaded with: the sheet gives the first
eight characters of that file's MD5 (`enrichment_bed_md5`), a value that is
not one of the accepted three stops the run, and the depth over the intervals
that only the current release enriches must agree with the declared value.
Both are described in [`assets/PANEL_README.md`](assets/PANEL_README.md).

Adding a panel means adding a block to `conf/panels.config` and dropping its
BEDs in `assets/`. No workflow code changes.

## What this pipeline does

```
sample sheet (sample_id, minknow_bam, panel, enrichment_bed_md5, ...)
    │
    ├── gates ──────┬─► panel consistency, once per panel in the sheet
    │               └─► enrichment BED: declared checksum against measured depth
    │
    ├── T2T track ──┬─► Sniffles2 + CuteSV + Severus ─► SURVIVOR merge
    │               │        └─► AL fusion annotation ─► support enrichment ─► junction merge
    │               ├─► on-target QC (per-region coverage, read length, Q)
    │               ├─► gene-level copy number from panel depth
    │               └─► intragenic duplication (split reads + insertions + exon coverage)
    │
    └── hg38 track ─┬─► ClairS-TO (somatic SNV/indel, panel-restricted)
                    ├─► ichorCNA (large CNV from off-target reads)
                    ├─► Clair3 phased germline ─► VEP ─► AL panel filter
                    └─► tandem duplication (CIGAR insertions + tandem verification)
```

The results of both tracks go into a report bundle per run, with an HTML
dashboard and IGV snapshots.

## Nothing biological is hardcoded

Every clinical prior, gene list, coordinate and synonym lives in a TSV or BED
under `assets/`. No gene symbol, genomic coordinate or known mutation appears
in any `.py`, `.nf` or `.config` file.

| Asset | What it drives | Extend by |
|---|---|---|
| `al_fusion_dictionary.tsv` | the named recurrent pairs | adding a row |
| `al_fusion_anchors.tsv` | the promiscuous anchors, reported whatever the partner; its column `dispersed_breakpoints` says which anchors have breakpoints scattered over a wide locus, so that the table of merged translocations joins their junctions on the partner side | adding a row |
| `al_lesion_targets.tsv` | single-gene deletions that are findings in their own right | adding a row |
| `focal_duplication_targets.tsv` | which genes are scanned for ITD/PTD, on which reference, with which thresholds | adding a row |
| `gene_aliases.tsv` | synonyms VEP emits that no BED label carries | adding a row |
| `excluded_loci.tsv` | loci excluded from the SNV report (Ig, TR) | adding a row |
| `panel_consistency_exceptions.tsv` | findings of the panel-consistency gate that are accepted, each with its reason | adding a row |
| `aWGS_AL_v2_*.bed` | panel membership, calling regions, gene intervals of `AL_v2` | copying a release from the panel bundle and updating the checksums in `conf/panels.config` |
| `<PANEL>_panel_*.bed` | the same for the legacy panels | rebuilding with `bin/build_panel.py` |

The focal-duplication callers take a gene symbol and resolve its interval from
the panel BED at runtime, so they cannot drift out of step with the panel.
The aWGS_AL_v2 BEDs are copied from the panel bundle, not built here, and are
checked against their checksums at launch. For the legacy panels,
`build_panel.py` builds the hg38 BEDs from a target table plus RefSeq.

## Two priors acute leukaemia needs that myeloma did not

**Promiscuous anchors.** KMT2A has over a hundred described partners, NUP98
more than thirty, and any RARA junction is APL until proven otherwise. A
named-pair dictionary cannot cover these, and missing a KMT2A junction because
its partner was novel would be a clinically material false negative. Anchors
are reported whenever they appear on either side of a junction, whatever the
partner is, including when the partner is off-panel.

**Single-sided cytoband matching.** On the legacy ALL panel two defining
B-ALL entities have an off-panel partner by design: PBX1 in TCF3::PBX1, and
DUX4 in IGH::DUX4. aWGS_AL_v2 carries both, and the band remains the fallback
for any partner a panel does not carry. When one side is on-panel
and the other resolves only to a cytoband, a dictionary row carrying the
expected band for its partner still names the event. Band comparison is
tiered — exact sub-band, then major band, then arm — because T2T-CHM13 band
boundaries differ from GRCh38's and exact-string matching would lose a
defining entity to a one-band shift. Arm-level agreement is recorded as
`partial_arm` and should be read as a lead, not a call.

## Quick start

```bash
git clone https://github.com/patkarlab/leukemia_awgs
cd leukemia_awgs

# Tests of the scripts: plain Python, no data needed
for t in tests/test_*.py; do python3 "$t" || break; done

# Smoke test, no real data needed
nextflow run main.nf -profile stub -stub-run --sample_sheet tests/sample_sheet_stub.csv

# Real run
# Every AL_v2 row needs enrichment_bed_md5: the first eight characters of
# the MD5 of the target BED that was loaded in MinKNOW for that sample.
cp assets/sample_sheet_template.csv my_samples.csv
$EDITOR my_samples.csv
nextflow run main.nf -profile conda,docker,gandalf \
    --sample_sheet my_samples.csv --outdir results/
```

Reference paths default to the gandalf locations; override any with
`--<name> <value>`. See `--help`.

A run names the commit it was made with, in
`pipeline_info/software_versions.tsv`. Started in a git checkout, it reads
the commit from the checkout, when no tracked file has a local change. To
run from a plain copy of the pipeline, make the copy with

```bash
bin/pipeline_commit.py record --checkout /path/to/leukemia_awgs --copy /path/to/run/pipeline
```

which writes the commit and the checksum of every file beside the code; the
run checks the copy against that record. A copy that was changed after it
was made, or a checkout with local changes, reads `pipeline commit: not
found`, with the reason in the row beside it.

The pipeline runs the panel-consistency check itself, before any sample. The
command to run it by hand is in
[`assets/PANEL_README.md`](assets/PANEL_README.md).

## Scope

**In:** dual-reference realignment; the panel-consistency gate and the
enrichment gate; three-caller SV ensemble with SURVIVOR merge; AL fusion
annotation with named pairs, promiscuous anchors, single-gene lesion targets
and cytoband fallback; ClairS-TO, ichorCNA, Clair3 phased germline and VEP; AL
panel variant filter; tandem-duplication and intragenic-duplication callers;
gene-level copy number from panel depth; on-target QC; per-sample panel
resolution; report bundle, HTML dashboard and IGV snapshots.

**Not yet:** the pharmacogenomic entries of aWGS_AL_v2, which are sequenced
and not analysed; focal copy number against a panel of normals; enhancer
rearrangements with a partner the dictionary does not name (limitation 1);
BAF/LOH screen; ELN 2022 risk assignment; cohort summary assembly; the SPARSH
methylation classifier hook; iAMP21 detection from on-target depth; ploidy
classification.

## Known limitations

1. **On aWGS_AL_v2 an enhancer rearrangement with a partner the dictionary
   does not name is not reported.** An anchor fires only for a breakend
   inside the gene body, and the breakpoints of an enhancer rearrangement lie
   outside it. A negative result at TLX3, LMO2, TLX1, MYC or MEF2C is
   therefore not yet reliable. A pair the dictionary names is reported
   wherever in the interval the breakend lies.

2. **The enrichment thresholds rest on three samples.** The depth check that
   tells a sample enriched with the rev 5.2 BED from one enriched with rev 5.1
   uses two ratios (`enrichment_ratio_enriched_min`,
   `enrichment_ratio_not_enriched_max` in `nextflow.config`). They were set
   from three rev 5.2 samples and confirmed by the laboratory. No sample enriched with the rev 5.1 BED has
   been measured.

3. **QC and caller thresholds are inherited, not re-derived.**
   `qc_depth_threshold = 15` and the SV callers' `min_support = 2` come from
   the myeloma pipeline, where the panel was 0.776% of the genome. They have
   not been derived again for aWGS_AL_v2 (5.7% of the genome) or for the
   legacy panels (1.0% and 1.3%). Where depth is low, `min_support = 2` pushes
   toward false negatives, so it is sensitivity that needs rechecking against
   real AL runs, not specificity.

   The history and the limitations of the legacy panels, among them the
   regions whose T2T span exceeds the hg38 one, are in
   [`assets/PANEL_README.md`](assets/PANEL_README.md).

4. **The duplication callers are untested against real data.** The
   tandem-duplication caller recovers a synthetic 45 bp duplication at the
   correct position, length, frame and allelic ratio, and correctly rejects a
   gene absent from the panel BED. The intragenic-duplication caller has no
   test beyond stub execution. Both report evidence, not diagnoses; confirm
   with an orthogonal assay before clinical reporting.

5. **Allelic ratio is a read-level ratio.** The clinical ELN mutant:wild-type
   ratio from fragment-analysis PCR is a different measurement. They are not
   interchangeable without local validation.

6. **Three `emerging`-tier dictionary rows carry `panel:` references** rather
   than citations, meaning they reflect the panel design's own designation and
   have not been independently verified. Curate them before clinical use.

## Panel and dictionary documentation

- [`assets/PANEL_README.md`](assets/PANEL_README.md) — the three panel
  blocks, the aWGS_AL_v2 files and their checksums, which step reads which
  file, the two gates, what is not analysed yet, and the legacy panels
- [`assets/al_fusion_dictionary.README`](assets/al_fusion_dictionary.README) —
  dictionary and anchor schema, matching semantics, curation status

## Environment

| Step | Mechanism |
|---|---|
| SV callers, realignment, annotation, QC, duplication callers | conda `awgs_sv` (needs pysam) |
| ClairS-TO | docker `hkubal/clairs-to:latest` |
| ichorCNA | conda env `ichorCNA`, absolute paths, no activation |
| Clair3 | docker `hkubal/clair3:latest` |
| VEP | docker `ensemblorg/ensembl-vep:release_113.0` |

Docker-based steps invoke `docker run` inline rather than via Nextflow's
`container` directive, which would nest docker in docker. See
`conf/envs.config`.

## Porting notes

Four patterns in the myeloma repository do not compile on Nextflow 24.10 and
later and were rewritten here in a form that parses on 23.10 through 26.04: a
`def check_max()` function inside `conf/base.config`; top-level statements in
`main.nf`; an unescaped `${CONDA_PREFIX}` in a process script block; and a
bare-string `publishDir` referencing `meta`. A fifth is version-independent:
inside a workflow body the name `workflow` is shadowed, so completion handlers
must capture the metadata reference at registration time.

## Roadmap

- [x] v0.1 — dual-reference tracks, AL fusion annotation, duplication callers, panel switch
- [ ] v0.2 — in: the unified panel aWGS_AL_v2 with its two gates, report bundle, dashboard, IGV snapshots; not yet: BAF/LOH, ELN 2022 risk
- [ ] v0.3 — SPARSH methylation hook, iAMP21, ploidy classification
- [ ] v1.0 — validation cohort, peer-reviewed publication

## License

MIT. See [LICENSE](LICENSE).
