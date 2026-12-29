# Overhaul audit (phase 0)

21 December 2026. Read-only audit of `patkarlab/leukemia_awgs` against `docs/OVERHAUL_BRIEF.md`, the four design documents in `docs/design/`, the panel bundle `AL_aWGS_panel_rev5.3` and the sister pipeline `mm-awgs-nextflow` (HEAD 907ce85).

Nothing in the repository was changed, committed or pushed. The only files written are this document and scratch scripts outside the repository. Validation cases are referred to by lesion; no accession number appears here.

Sections (a) to (e) follow the brief. The summary comes first, and the questions I need answered before phase 1 are at the end.

## Summary

1. **The working tree on `main` is not the committed pipeline.** Five tracked files carry uncommitted edits, and ten `aWGS_AL_v2_*.bed` files sit untracked in `assets/`. The `ALL` block of `conf/panels.config` already points at the AL_v2 BEDs, and the T2T reference is switched to the PAR-masked FASTA. The brief says the new panel "is not in the repository yet"; on disk it is half in, under the name of a legacy panel. The December 78 h run was launched this way.

2. **On AL_v2 the P2RY8::CRLF2 validation junction is no longer reported.** Replaying that case's coordinates through the current annotator with the AL_v2 BEDs gives a CRLF2-side label of `CRLF2,P2RY8,CSF2RA`, which matches no dictionary row and no anchor. The cause is a new defect: merged AL_v2 intervals are named with commas, and the three tokenisers in `bin/` split on `/`, `_` and `+` only. It affects 47 of 472 intervals, 19 of which hold an anchor gene.

3. **The anchor gene-body rule (commit 4520546) does disable enhancer anchors, as you expected,** but the named pairs survive on the legacy panel through the dictionary, which is label-based. What fails there is the anchor's real job, a novel or off-panel partner at an enhancer locus. On AL_v2 both routes fail, because of item 2.

4. **A per-anchor window alone would re-admit a recurrent artefact.** In six of six earlier cases, the best-supported junction the window lets back in is the same coordinate pair, a fixed site on chr2 joined to a fixed position in the MYC flank. The window has to land together with the derived exclusion list and a read-support floor.

5. **The single-gene deletion feature (commit e8a97fa) is not wired.** `annotate_al_fusions.py` accepts `--lesion-targets`, but the module never passes it, so IKZF1, CDKN2A/B, PAX5, ETV6, EBF1 and TP53 deletions are not reported by that route.

6. **Fusion table coverage.** 52 of the design's anchor-role entries have no anchor row, and 19 of those have no dictionary row either. Section (d) lists the entities.

7. **The bundle checks out.** All ten BEDs match the SOP and manifest checksums, and the bin-scheme script reproduces the specification's 8,557 bins. `scripts/pon/` exists and is a starting point, as the brief says; it is further from the specification than its README admits (section (c)).

## State of the repository at the start

- Branch `main`, HEAD 336c9e0 (23 August 2026). 54 commits in all, none in the last three months.
- Uncommitted edits, not mine:

| File | Change |
|---|---|
| `conf/panels.config` | `ALL` block now points at `aWGS_AL_v2_t2t_chr.bed`, `..._NC_forMaskedY.bed`, `..._hg38_chr.bed` and `..._t2t_genes_chr.bed`; `targets` still names `ALL_panel_targets.tsv` |
| `nextflow.config` | T2T reference switched to `chm13v2.0.ucsc.PARmask_v2.fa` with its `.fai` and `.ont.mmi` |
| `modules/local/ichorcna.nf` | adds `--genomeBuild hg38 --genomeStyle UCSC` |
| `bin/call_intragenic_dup.py`, `bin/call_tandem_dup.py` | `gene_region_from_bed` also splits labels on commas |

- Untracked: the ten AL_v2 BEDs in `assets/`, `docs/` and `nextflow.config.bak_pre_parmask_v2`. Seven `.bak` files in `bin/` and `modules/local/` are hidden by `.gitignore`.
- No `.github/` directory. `tests/` holds a stub sample sheet and empty stub references. `tools/` is empty.
- The commit-msg hook matches one accession format only. Other identifier formats used in the laboratory's sample sheets would pass it. Ground rule 4 therefore rests on care, not on the hook, until the hook is widened.

## (a) Where the code assumes two panels

The per-sample mechanism is sound: `meta.panel` is set once in `PREPARE_INPUT` and `panelPath(meta, key)` resolves every BED from `params.panels`. The two-panel assumption lives in the places below.

| Where | What it assumes | What AL_v2 needs |
|---|---|---|
| `conf/panels.config:15-36` | Default `panel = 'AML'`; blocks `AML` and `ALL` with keys `t2t_chr`, `t2t_nc`, `hg38`, `targets`, `gene_model_t2t` | A third block. No key exists for the hg38 gene BED or the four pharmacogenomic BEDs. `t2t_nc` and `targets` are read by no Nextflow code |
| `subworkflows/local/utils.nf:14-18` | `panelPath` upper-cases the panel name before the lookup | A block named `AL_v2` would not be found. Name it `AL_V2`, or stop upper-casing |
| `subworkflows/local/prepare_input.nf:28,37` | Validates the sheet's `panel` against the upper-cased block names. Sheet columns are `sample_id, minknow_bam, panel, timepoint, notes` | No column records the MinKNOW BED the sample was enriched with, so the mismatch gate the brief asks for has nothing to read |
| `subworkflows/local/t2t_track.nf:51`, `hg38_track.nf:44` | Focal duplication targets filtered by `disease == 'BOTH' \|\| disease == meta.panel` | With `meta.panel = AL_V2` only the `BOTH` rows survive (FLT3, KMT2A). UBTF, MYB and PAX5 targets would be dropped silently |
| `subworkflows/local/t2t_track.nf:62-64` | GENE_CNV reference pool is every other sample in the run with the same `meta.panel` | See risk 2 |
| `bin/annotate_al_fusions.py:801` | `--panel` accepts `AML` or `ALL` only | Run fails for any other panel name |
| `bin/annotate_al_fusions.py:173-174, 193-194, 483` | Dictionary, anchors and lesion targets filtered to `BOTH` or the panel name | Under a new panel name only 8 of 200 dictionary rows and 20 of 54 anchors would load. The filter must be dropped explicitly for AL_v2 in all three loaders |
| `workflows/al_awgs.nf:92-93` | `REPORT_BUNDLE` takes the BEDs of `params.panel`, the run default, not of each sample | In a mixed run every sample's bundle coverage is measured against the default panel. `build_report_bundle.sh:413-414` falls back to the AML BEDs. mm-awgs-nextflow has the same defect, so this must not be copied across |
| `bin/check_panel_consistency.py` | Expects `assets/<PANEL>_panel_{targets.tsv,t2t_chr.bed,t2t_NC.bed,hg38.bed}`; disease filter at line 135 | Cannot read the AL_v2 file names. It is not called by the pipeline, so it is not a gate today |
| `bin/build_panel.py`, `build_panel_t2t.py`, `update_panel_records.py:110` | Build the two legacy panels from their target tables | Superseded for AL_v2 by the bundle's `build_rev52_beds.py`. Keep for legacy reanalysis only |
| `assets/al_fusion_anchors.tsv` | `disease`: 26 ALL, 8 AML, 20 BOTH | Column becomes descriptive for AL_v2 |
| `assets/al_fusion_dictionary.tsv` | `disease`: 115 ALL, 77 AML, 8 BOTH | Same |
| `assets/focal_duplication_targets.tsv` | FLT3 BOTH, UBTF AML, KMT2A BOTH, MYB ALL, PAX5 ALL | Same |
| `assets/al_lesion_targets.tsv` | IKZF1, CDKN2A, CDKN2B, PAX5, ETV6, EBF1 as ALL; TP53 BOTH | Same, and the table is unwired (risk 5) |
| `main.nf:26,34`, `README.md`, `assets/PANEL_README.md`, comments in `nextflow.config:118-119,185` | Describe AML or ALL | Rewrite in phase 1. `PANEL_README.md` also still gives the old ichorCNA ploidy grid, and `README.md` names two scripts that do not exist (`call_flt3_itd.py`, `call_kmt2a_ptd.py`) |

Two assumptions are not about the number of panels but only bite on AL_v2:

- **Comma-joined labels.** The legacy merged BEDs join names with `/` (`TLX3/NPM1`); AL_v2 joins them with `,` (`TLX3,NPM1`). `norm_tokens` in `annotate_al_fusions.py:129`, the tokeniser in `check_panel_consistency.py` and the one in `call_gene_cnv.py` do not split on commas. The uncommitted edits fix this in the two duplication callers only.
- **ichorCNA** runs `--chrs "c(1:22)"`, so chrX and chrY are not assessed (phase 5 asks for both).

## (b) mm-awgs-nextflow compared, item by item

"Ports" means the code is tool-generic and moves across with path and parameter changes. "Adapt" means it carries a myeloma assumption that has to become a table or a parameter.

| Item in mm-awgs-nextflow | Here today | Verdict | What changes for acute leukaemia |
|---|---|---|---|
| Four-caller ensemble, SAVANA appended last, unfiltered `classified.vcf`, classification carried as annotation | Sniffles2, cuteSV, Severus. `infer_callers` hard-codes those three names (`annotate_al_fusions.py:361`) | Adapt | Repeat the classifier-as-depth-filter measurement on the leukaemia cases before wiring (phase 3.1). SAVANA already has its own environment on gandalf. Caller names should come from the merge order, not a literal list |
| `collapse_bnd_mates.py` before SURVIVOR | Absent | Ports | Gate with `check_caller_retention.sh` before and after, as the brief says |
| nanomonsv confirmation layer with the published CHM13 control panel | Absent. nanomonsv is installed in `awgs_sv` and in its own environment; the control panel is on gandalf | Ports | Control-panel path as a parameter, replaced by the laboratory's normals when they exist |
| `derive_excluded_junctions.py` | Hand-made `assets/excluded_junctions.tsv`, 12 rows | Adapt | "Never a named or tiered junction" must read the leukaemia dictionary. The replay in risk 1 already shows two candidates by coordinate identity |
| `build_ig_segments.py` | Absent | Adapt | Covers IGH, IGK and IGL only. Needs TRA/TRD, TRB and TRG; the bundle's `scripts/igtcr_loci_t2t.json` gives the locus coordinates |
| `compare_sv_callers.py`, `check_caller_retention.sh` | Absent. `check_titration.py` is already here | Ports | Caller list only |
| Rearrangements dashboard parser | `parsers/translocations.py` only | Adapt | `rearrangements.py` hard-codes `ANCHOR_PRIORITY` (MYC, IGH, IGK, IGL), `IG_TOKENS` and `TRANSLOCATION_TYPES = {TRA, BND}`. Anchors must come from `al_fusion_anchors.tsv`, and the type filter must admit tiered deletions, duplications and inversions, or STIL::TAL1 and P2RY8::CRLF2 disappear from the tab |
| DeepSomatic and `UNION_CALLSET` | ClairS-TO and Clair3, VEP on Clair3 only | Adapt | Runs as an inline `docker run` of a pinned image with the tumour-only nanopore model. Restrict the union to each sample's hg38 panel BED through `panelPath`, not a global parameter. `FILTER_AL_REPORT` input and the verdict column change with it |
| `genebaf.py`, `baf_loh_screen.py` | `parsers/baf_loh.py` exists, no producer | Adapt | Windows become the 23 CN-LOH anchors of the design. The immunoglobulin exclusion is a hard-coded rule and must become a table that also covers the T-cell receptor loci. The population SNP resource and its South Asian frequency field carry over |
| `ichorkaryo.py`, ichorCNA plot module | ichorCNA only, autosomes only | Adapt | The myeloma trisomy set and hyperdiploidy convention are hard-coded. B-lymphoblastic ploidy classes, ISCN 2024 output, chrX and chrY, and the complex and monosomal karyotype counts are new. Purity comes from a sample-sheet column in mm; this sheet has none |
| `mmfingerprint.py` | Absent | Ports | Rename, and take the SNP set from the AL_v2 on-target regions |
| `pipeline_qc.py` with manifest | `qc_al_sample.py`, `sample_qc.py`; no manifest | Adapt | The script ports; the manifest is rewritten for this pipeline's outputs |
| `check_published_outputs.sh`, bundle guard with required kinds | `REPORT_BUNDLE` waits on a ready signal only | Ports | Each report input becomes a required kind in the commit that makes it an input (phase 9) |
| `publishDir` overwrite on resumed runs | Set on three modules only (`igv_snapshots`, `embed_report_assets`, `report_zip`) | Ports | Apply to every entry in `conf/modules.config` |
| Stub block in every module | Missing in `augment_sv_support.nf` and `merge_translocations.nf`; those two also set `publishDir` inside the module rather than in `conf/modules.config` | Ports | Add both in phase 1 |
| Lint and stub-run GitHub workflows | None | Ports | In mm the lint job is informational (it cannot fail); the stub run is the real gate. Worth making lint binding here |

Other differences found while reading:

- mm's sample sheet carries purity, sex and panel version per sample; this one carries none of them. Phase 1 needs the enrichment BED, phase 5 needs sex (panel-of-normals stratum) and blast percentage.
- mm's `REPORT_BUNDLE` reads global panel parameters, the same defect as here.
- The T2T realignment here drops read tags; the hg38 realignment keeps MM and ML. That is the right input for phase 8 and needs no change.
- This repository has one patch script (`bin/apply_igv_report_wiring.py`); mm has about forty and a settled convention (string-anchored, backup, sentinel, `--check`, `--revert`). I will follow mm's.

## (c) The rev 5.2 BEDs in the rev 5.3 bundle

The bundle is at `/goast/leukemia_awgs_panel/AL_aWGS_panel_rev5.3`. It holds `bed/` (10 files), `docs/` (13, including the four design documents, the workbook and the run worksheet), `scripts/` (23, plus `pon/` with 8), `qc/` (3 shell tests for PAR1 and reference discovery), `reference/` (4, the chrY PAR mask files) and three legacy folders (`legacy_rev51`, `legacy_rev3`, `legacy_backbone_v1`).

The four documents in `docs/design/` are byte-identical to the bundle's copies.

### Checksums

Every BED in `bed/` matches the SOP, the manifest and the brief. The ten untracked copies in `assets/` are byte-identical to the bundle's.

| BED | MD5 (first 8) | Expected | Intervals | Bases |
|---|---|---|---|---|
| `aWGS_AL_v2_t2t_chr.bed` | ba9a12d2 | ba9a12d2 | 472 | 177,765,287 |
| `aWGS_AL_v2_t2t_genes_chr.bed` | 58ef19d4 | 58ef19d4 | 537 | 62,229,388 |
| `aWGS_AL_v2_pgx_t2t.bed` | 7926f352 | 7926f352 | 39 | 8,830,015 |
| `aWGS_AL_v2_pgx_genes_t2t.bed` | 321b12cb | 321b12cb | 42 | |
| `aWGS_AL_v2_hg38_chr.bed` | 27d813db | 27d813db | 455 | 176,274,360 |
| `aWGS_AL_v2_hg38_genes_chr.bed` | d00c3a91 | d00c3a91 | 519 | 60,163,290 |
| `aWGS_AL_v2_pgx_hg38.bed` | d86e8252 | d86e8252 | 39 | |
| `aWGS_AL_v2_pgx_genes_hg38.bed` | e9c889ae | e9c889ae | 42 | |
| `aWGS_AL_v2_t2t_NC_forMaskedY.bed` (MinKNOW) | 07636853 | 07636853 | 472 | |
| `aWGS_AL_v2_t2t_NC.bed` (unmasked reference only) | 7a4b13a0 | in manifest | 473 | |

Further checks on the content:

- The 537 names in the T2T gene BED are exactly the 537 entries of Appendix A of the design summary. No name is duplicated.
- Flank classes in Appendix A: 299 at 50 kb, 98 at 20 kb, 66 at 100 kb, 35 at 500 kb, 18 at 1 Mb, 18 at zero (the DUX4 arrays), 2 at 2 Mb (ETV6, FLT3), 1 at 1.5 Mb (BCL11B).
- 47 merged intervals carry a comma-joined label. The gene BEDs carry none, which is why the brief's instruction never to annotate from the merged BED matters.
- The hg38 gene BED has 519 features against 537 on T2T. The 18 missing are the D4Z4 array and the 17 DUX4L arrays, checked name by name; nothing else differs.

### scripts/pon/

It exists. Contents: `pon_bins.py`, `pon_build.sh` with `pon_build.py`, `pon_call.sh` with `pon_call.py`, `make_pgx_interval_flags.py`, its output `pgx_interval_flags.tsv`, and a README.

**What works.** I ran `pon_bins.py` on the rev 5.2 BED at a 5,000 bp margin, writing to scratch. It gives 8,557 bins (6,371 at 10 kb, 2,186 at 50 kb), 645 pre-flagged, 173,045,287 bp binned, exactly the specification's figures. `pgx_interval_flags.tsv` holds 39 intervals: 30 `PGX_NOREPORT`, 1 `PGX_CNV_TARGET`, 8 `REPORT`, as the specification states.

**What is implemented.** Depth per bin with mosdepth at MAPQ 1 and 0; per-sample normalisation to the median of autosomal unflagged bins; a LOESS GC correction; per-bin median and MAD across normals; LOWDEPTH, MAPQ0 and CHRY flags; leave-one-out QC; a permutation-tested binary segmentation per interval; and loss, gain and homozygous-deletion calls at the proposed thresholds.

**What is missing or wrong against the specification.** The README names the first three; the rest I found in the code.

| Gap | Specification |
|---|---|
| No `PGX_NOREPORT` or `PGX_CNV_TARGET` flags in the bin scheme or the panel of normals | 4.1, 5 step 5 |
| No CYP2D6 diploid-anchored baseline, no `pon_cyp2d6.tsv`, no CYP2D6 copy number in `pon.json` | 4.1, 5 step 6 |
| No `cnv_pgx_suppressed.tsv` | 6 step 5 |
| Pharmacogenomic bins are included in the per-sample median | 5 step 2 |
| `pon.json` is written with the version string of PON v1 and a hint to expect the rev 5.1 BED checksum; reference, BED, aligner and basecaller fields are placeholders to fill by hand | 2, 5 step 8 |
| `pon_call.py` never reads `pon.json`, so nothing refuses a panel of normals built on another BED, reference or read-length class | 2 |
| Leave-one-out QC counts bins beyond 0.4, not segments; the iterative cleaning is manual | 3, 5 step 7 |
| BAF and SV confirmation columns are the literal string `TODO` | 6 steps 6 and 7 |
| No sample screening (clonal haematopoiesis drivers, tumour fraction, PAR1 ratio) | 3 |
| Sex handling is a stratum switch at build time only; no PAR1 pooling across sexes, no shrinkage of dispersion for a six-normal development set, no mosaic loss-of-Y check | Brief, panel-of-normals section |
| Section 8 of the specification refers to `pon_bins.py --emit-trimmed-bed`. No such option exists; the script always writes `pon_bins.trimmed.bed` | 8 |

I found no built panel of normals on gandalf.

## (d) Fusion dictionary and anchor table against section 5 of the design

Method: every entity named in sections 5.1 to 5.5 was checked against `al_fusion_dictionary.tsv` (200 rows) and `al_fusion_anchors.tsv` (54 rows), and the tables were also checked against the AL_v2 gene BED.

Table facts first. The anchor table has 54 rows but 53 anchors, because CRLF2 is listed twice. The dictionary has 104 defining, 66 actionable and 30 emerging rows, with six duplicated pairs (NUP214/ABL1, KMT2A/MLLT10, ETV6/NTRK3, BCL11B/TLX3 against TLX3_enhancer, MEF2D/CSF1R, PAX5/JAK2). The `partner_policy` column of the anchor table is read by no code.

### Entities with neither a dictionary row nor an anchor

| Design section | Entity | Note |
|---|---|---|
| 5.1 AML | NFIA::RUNX1T1 | NFIA has no anchor; only the CBFA2T3 partner is reachable, through the CBFA2T3 anchor |
| 5.1 | KAT6A::NCOA2, KAT6A::NCOA3 | KAT6A has no anchor |
| 5.1 | NPM1::CCDC28A and the other NPM1 partner fusions | NPM1 has no anchor |
| 5.1 | RARG with CPSF6, NABP1, HNRNPC | RARG has no anchor; NUP98::RARG is reachable through NUP98 only |
| 5.1 | NIPBL::HOXB9 | HOXB_CLUSTER has no row in either table |
| 5.1 | MN1 rearrangement other than with ETV6 | MN1 has no row in either table |
| 5.1 | PRDM16 rearrangement with a non-anchor partner | PRDM16 has no anchor |
| 5.1 | MYB::GATA1 | GATA1 has no row; the MYB anchor is ALL-scoped and of class tandem duplication |
| 5.1 | inv(3)/t(3;3) with the breakend at the GATA2 enhancer | Dictionary row is MECOM with RPN1; GATA2 has no row, so a junction labelled GATA2 is unnamed |
| 5.2 B-ALL | 13q12 deletion bringing the PAN3 enhancer to CDX2 | CDX2 and PAN3 have no row in either table |
| 5.2 | UBTF::ATXN7L3 17q21 deletion | ATXN7L3 has no row; the UBTF anchor is AML-scoped and of class tandem duplication |
| 5.2 | TCF4::HLF | HLF has no anchor |
| 5.2 | IQGAP2::TSLP | Neither gene has a row |
| 5.2 | PTK2B with KDM6A, STAG2 or CEMIP2 | PTK2B has no anchor |
| 5.3 T-ALL | SEC16A::NOTCH1, IKZF2::NOTCH1 | NOTCH1 has no row; TRB::NOTCH1 is reachable through TRB only |
| 5.3 | STAG2::LMO2 and the 11p upstream deletion at LMO2 | LMO2 is an anchor, but both events break outside the gene body (risk 1) |
| 5.3 | NKX2-2 and NKX2-4 with a non-anchor partner | No row in either table |
| 5.3 | MYBL1 rearrangement (BPDCN) | No row |
| 5.3, 5.4 | FOXF1/FENDRR t(14;16) | No row in either table; the BCL11B side is an enhancer breakend (risk 1) |
| 5.5 MLN-TK | FGFR2 rearrangement | FGFR2 has no row |

### Entities reachable only through an anchor, so reported without a name

IGH::IL3, IGH::IGF2BP1, IGH::BCL2 and IGH with CEBPA, CEBPB, CEBPD or CEBPE are surfaced by the IGH anchor but carry no entity name or tier. ETV6::MNX1 is surfaced by the ETV6 anchor only. TRA/TRD::LMO2 is surfaced by the T-cell receptor anchor only.

### Single-locus lesions with no route in the fusion table

ERG intragenic deletion, biallelic TRG deletion, the LEF1, BTG1, RB1, PTEN and MTAP deletions, and intrachromosomal amplification of chromosome 21 have no row and no lesion target. IKZF1 exon 4 to 7 deletion has a lesion target that is unwired. The TAL1 upstream micro-insertion is an indel-class event and belongs to phase 4.

### Anchor-role entries of Appendix A with no anchor row

Appendix A gives 118 entries the anchor role, 19 of them DUX4 arrays. Of the other 99, 52 have no row in the anchor table:

PRDM16, STIL, NFIA, RBM15, PBX1, RARB, GATA2, TSLP, IL3, NPM1, NKX2-5, DEK, HOXA_CLUSTER, IKZF1, MNX1, PTK2B, KAT6A, CEBPD, MYBL1, RUNX1T1, TAL2, NOTCH1, FGFR2, LMO1, RARG, CDX2, PAN3, CEBPE, NKX2-1, PML, GLIS2, MYH11, CD19, FUS, CBFB, FENDRR, FOXF1, ATXN7L3, HOXB_CLUSTER, IGF2BP1, HLF, LYL1, CD22, NKX2-4, NKX2-2, CEBPB, BCR, MN1, IL2RB, MRTFA, P2RY8, GATA1.

Nineteen of these have no dictionary row either: GATA2, TSLP, IL3, MYBL1, NOTCH1, FGFR2, CDX2, PAN3, CD19, FENDRR, FOXF1, ATXN7L3, HOXB_CLUSTER, IGF2BP1, CD22, NKX2-4, NKX2-2, MN1, GATA1.

Many of the 52 need no anchor because their recurrent pairs are named in the dictionary (PML, MYH11, CBFB, RUNX1T1, BCR, PBX1, DEK). Which of the rest should become promiscuous anchors is a curation decision for phase 1, each with its source. DUX4 has no anchor row; IGH::DUX4 is named by the dictionary when the breakend is in the D4Z4 array, and reachable only through IGH for the 18 DUX4L arrays.

### Table rows that do not fit the AL_v2 panel

- Anchors not on the panel: NTRK1, NTRK2, ROS1. RAF1 and ZNF362 are anchors in the table but not anchor-role entries in Appendix A.
- Dictionary `partner_a` not on the panel: DGKH, HDAC9, KANK1.
- 25 rows whose `partner_b` is not on the panel, most without a `partner_b_band` to fall back on: HOXA9 (the panel entry is HOXA_CLUSTER), JADE2, BPTF, CHIC2, GOLGA4 (2 rows), HIP1, RABEP1, SPTBN1 (2), TP53BP1, MYO18A (3), LRRFIP1, ROS1, NTRK2, NTRK1, ID4, DACH2, POM121, SOX5, USP25, ZFAND3, LMO3.
- 12 rows carry a `partner_b_band` although the partner is now on the panel: TBL1XR1, ABL2, PBX1, DUX4, EWSR1, CUX1, BRD9, RANBP2, LAIR1, SMU1, STAG2, ARID1B.

## (e) Risks

### The three you named

**1. Anchor gene-body rule and enhancer loci.** Confirmed, with two qualifications that change the fix.

How the rule behaves. An anchor fires only when the breakend's distance to the gene it is labelled with is zero, or when the label is not a gene in the gene model. The second clause was written to exempt named loci such as IGH. It also exempts, by accident, every merged interval whose label is a compound: on the legacy ALL panel a breakend 30 kb from TLX3 is labelled `TLX3/NPM1`, which is not a gene-model name, so the TLX3 anchor still fires there. Intervals with a single-gene label (MYC, LMO2, TLX1, MEF2C, BCL11B) get no such exemption.

Synthetic junctions, placed relative to gene-model coordinates and run through the current annotator:

| Junction | Legacy ALL panel | AL_v2 | AL_v2, prototype fix |
|---|---|---|---|
| BCL11B enhancer (1 Mb from gene) with TLX3 flank | reported, named by dictionary | **not reported** | reported |
| TRB with 20 kb upstream of TLX1 | reported | reported | reported |
| TRA/TRD with 60 kb from LMO2 | reported, TR anchor only | reported, TR anchor only | reported |
| Off-panel partner with 60 kb from LMO2 | **not reported** | **not reported** | reported |
| Off-panel partner with 20 kb from TLX1 | **not reported** | **not reported** | reported |
| Off-panel partner with 30 kb from TLX3 | reported (compound-label accident) | **not reported** | reported |
| Off-panel partner with 300 kb from MYC | **not reported** | **not reported** | reported |
| Off-panel partner with 100 kb from MEF2C | **not reported** | **not reported** | reported |
| Off-panel partner with BCL11B enhancer | **not reported** | **not reported** | reported |
| P2RY8 intron with 4 kb from CRLF2 | reported | **not reported** | reported |
| STIL with 5 kb from TAL1 | reported | **not reported** | reported |
| EBF1 with 10 kb outside PDGFRB | reported | **not reported** | reported |
| Off-panel partner with 40 kb before NUP98 (the ART1 pattern) | not reported | not reported | not reported |
| Deletion within the NUP98 flank (the ART1 pattern) | not reported | not reported | not reported |

So on the legacy panel the named enhancer pairs still report, because the dictionary matches on labels and ignores the body rule. What is lost is any enhancer event with a partner the dictionary does not name. On AL_v2 the named pairs are lost too, through the comma labels (risk 4).

I could not test the real TLX3 and TLX1 cases. None of the six earlier result sets on gandalf contains an obvious BCL11B::TLX3 or TLX1 junction. I need the validation sample sheet for that.

The prototype in the third column lived in a scratch script only. It does two things: it resolves a merged label to its constituent genes and measures distance to each, and it lets an anchor fire within a per-anchor window of its gene body.

**Proposal.** A column `allowed_window_bp` in `al_fusion_anchors.tsv`, default 0 (gene body), filled from the design flank class of the entry: 1,500,000 for BCL11B; 500,000 for MYC, TLX3, TAL1, LMO2, MEF2C, MECOM and CRLF2; and for the new anchors MNX1, CDX2 with PAN3, PRDM16 and FOXF1 with FENDRR at whatever flank the design gives each. `check_panel_consistency.py` should assert that no window exceeds the entry's flank. Three conditions, each shown by the replay:

- **Comma-aware label resolution comes first.** Splitting on commas alone would make every merged AL_v2 label a non-gene name and exempt all 47 merged intervals from the body rule, which brings the ART1 problem back on a larger scale. The distance must be measured to each constituent gene.
- **The window needs the derived exclusion list and a support floor.** Replayed over six earlier cases on the legacy panel, the window re-admits 1 to 15 junctions per sample, nearly all interchromosomal at MYC or BCL11B and most with two reads or fewer. Every re-admitted junction with five or more reads, one in each of five cases, is the same pair of coordinates: a fixed site on chr2 joined to a fixed position in the MYC flank, called by cuteSV alone. The sixth case has it at four reads. A second pair (chr3 to the same MYC position, Severus alone) recurs in three. Identical coordinates in unrelated patients are artefacts by the rule in phase 3 item 4. I therefore suggest items 4 and 7 of phase 3 land together, and that the anchor table carries a second column for the minimum supporting reads outside the gene body.
- **The self-pair guard stays.** Both ART1-pattern junctions remain unreported under the prototype.

One point needs your decision. The brief gives 500 kb for the enhancer loci, but the design flank of TLX1 is 100 kb, not 500 kb.

**2. GENE_CNV reference from run-mates.** Confirmed in `t2t_track.nf:62-64` and `bin/call_gene_cnv.py`. Whole-gene and chromosome calls are normalised within the sample. The run-mate reference is used for intragenic segments and to tell a homozygous deletion from an unenriched target. With three barcodes per flow cell the reference is two samples, both leukaemias, and with a single-sample run it is empty. A shared lesion (9p21 loss in two T-lymphoblastic cases on one flow cell) cancels itself. The chrX scaling uses the sample's own X to autosome ratio. Phase 5 item 4 replaces this; the fallback must be labelled on the report.

**3. ichorCNA ploidy fixed at 2.** Confirmed in `nextflow.config` and `modules/local/ichorcna.nf`: ploidy `c(2)`, ploidy estimation off, normal-fraction grid 0.1 to 0.5, maximum copy number 4, autosomes only. Beyond the cost the commit message records, the normal grid assumes at least 50% tumour, so a low-blast sample cannot be fitted either. This also disagrees with the design summary (question 3 below).

### Risks found in this audit

**4. Comma-joined labels on AL_v2.** Described above. 47 merged intervals; 19 contain an anchor gene and 25 a dictionary gene. A breakend in the flank of any of them, outside every gene body, gets the whole label as one token and matches nothing. Affected anchors include TAL1 (`TAL1,STIL`), MECOM, PDGFRB and CSF1R, TLX3, TRB, FGFR1, JAK2, PAX5, LMO2, KMT2A, ZNF384, ETV6, FLT3 with CDX2 and PAN3, TRA/TRD, BCL11B, NUTM1, UBTF, IGL with BCR, and CRLF2 with P2RY8.

Replay of real junctions from earlier result tables under the AL_v2 BEDs: PAX5::ETV6, BCR::ABL1, the EBF1::PDGFRB deletion, PAX5::ZCCHC7 and PAX5::FBRSL1 keep their names. The P2RY8::CRLF2 deletion (9 reads, CRLF2-side breakend about 3.5 kb outside the gene) loses its name and its anchor, and becomes not reportable.

**5. The working tree runs AL_v2 as "ALL".** Consequences for any run launched from it, including the December 78 h run: risk 4 applies in full; AML-scoped rows are filtered out (77 dictionary rows, 8 anchors including NUP98, RARA, MECOM, RUNX1 and UBTF, and the UBTF duplication target), so an AML sample on the unified panel is annotated as an ALL; and the panel of record in the outputs says ALL. I would treat the fusion tables from those runs as incomplete until rerun.

**6. Single-gene deletion targets unwired.** `modules/local/annotate_al_fusions.nf` passes no `--lesion-targets`, and no parameter points at `assets/al_lesion_targets.tsv`. The feature of commit e8a97fa does not run in the pipeline.

**7. Report bundle uses the run's default panel.** Described in (a). Harmless in a single-panel run, wrong in a mixed one, and wrong for every legacy sample once AL_v2 becomes the default.

**8. No record of the enrichment BED.** Neither the sample sheet nor any module reads `report_*.json`. The SOP notes that file is the only record of which BED MinKNOW used. Until phase 1 adds the column and the gate, nothing stops an on-target QC against the wrong BED.

**9. `check_panel_consistency.py` is not a gate and cannot read AL_v2.** Phase 1 already plans to extend and gate it; noted so that the plan includes the comma tokeniser and the window-within-flank assertion.

**10. Panel-of-normals scripts trust their inputs.** The validity table in section 2 of the specification is not enforced anywhere (section (c)). Wiring them in as they stand would let a panel of normals be applied to data from another BED or read-length class without complaint.

**11. Accession hook covers one identifier format.** See the repository state above. Several result folders and handoff notes on gandalf, including mm-awgs-nextflow's handoff files, contain identifiers, so anything copied from them into a tracked file needs masking by hand.

**12. Smaller items.** The dictionary README says four rows carry `panel:` references; three do. Seven ignored `.bak` files and the untracked `nextflow.config.bak_pre_parmask_v2` sit in the tree. The stale statements in `README.md` and `PANEL_README.md` are listed in (a).

## What I did not check

- The real TLX1 and TLX3 cases, trisomy 21, del(9p21) and PAX5::CBFA2T2: no sample sheet yet.
- Any caller on real data. SAVANA, nanomonsv and DeepSomatic were read, not run.
- The hg38 side of the dictionary and the VEP report filter against the AL_v2 hg38 gene BED.
- The bone marrow failure gene review (phase 2).
- Documents in the older rev 5.2 and rev 5.2.1 bundles, as instructed.
- In mm-awgs-nextflow, the bin scripts named in the brief were read at the level of their header documentation and main logic, not line by line.

## Questions before phase 1

1. **Working tree.** May I create `overhaul/v0.2` from the current HEAD and carry the uncommitted edits onto it as separate, labelled commits (reference switch, ichorCNA genome flags, comma split in the two duplication callers), leaving out the `ALL` block swap, which phase 1 replaces with a proper AL_V2 block? Or do you want those edits handled differently?
2. **Validation sample sheet.** Please send it, with the enrichment BED and orthogonal result for each case. The TLX1 and TLX3 cases are the ones I most need for risk 1.
3. **ichorCNA settings.** Section 5.11 of the design summary says ploidy grid `c(2,3)` with a normal-fraction grid of 0.5 to 0.95, "identical to mm-awgs-nextflow". This repository fixes ploidy at 2 with a normal grid of 0.1 to 0.5, and mm now forces ploidy 2 with the normal fraction taken from flow purity. Which is the specification for phase 5?
4. **TLX1 window.** 100 kb, as its design flank, or should the TLX1 flank go to 500 kb at the next content revision?
5. **LIG4.** Section 5.7 of the design summary lists it under DNA repair in the germline text, while Appendix A and the brief give it a somatic role only. I have taken the brief's reading; phase 2 revisits it anyway.
6. **PGx role count.** Appendix A marks 38 entries with the PGX role; the text and the sub-BEDs say 42. The difference is the four role-only adoptions (HLA_REGION, CNOT3, BCL2L11, NR3C1), which carry no PGX role in the appendix. Is the appendix to be corrected at the next documentation revision, and should the pipeline take roles from `panel_definitions.py` in the meantime, as the panel-of-normals specification does?
7. **`compare.sh`.** Ground rule 10 and the SOP name it. It does not exist here; mm has `compare_t2t_outputs.sh` and `compare_hg38_outputs.sh`. Port those under that name?
8. **The December 78 h run.** Do you want it rerun once phase 1 is in, or flagged in its report as annotated under the ALL scope?
