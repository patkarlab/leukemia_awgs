# Panel notes

Four panel blocks are declared in `conf/panels.config`. A sample takes its
panel from the `panel` column of the sample sheet, or from `--panel` when the
column is empty.

| Block | What it is | Use |
|---|---|---|
| `AL_v2` | aWGS_AL_v2, the unified acute-leukaemia panel, BEDs as released at rev 5.2 | The default for a new run of an acute leukaemia |
| `HEME_v1_2` | aWGS_HEME v1.2, every blood cancer; its files lie in a folder of the server, not here (below) | New runs of any blood cancer |
| `AML` | The first AML panel | Reanalysis of runs sequenced on it |
| `ALL` | The first ALL panel | Reanalysis of runs sequenced on it |

The design of aWGS_AL_v2 (what each entry is for, the flank rule, the
revision history) is the design summary in the panel bundle,
`AL_aWGS_panel_T2T_design.md`. This file says only what the pipeline needs:
which files it holds, what reads them, and what is and is not analysed yet.

## aWGS_AL_v2 in figures

| | T2T-CHM13v2.0 | hg38 |
|---|---|---|
| Entries (genes, loci, regions) | 537 | 519 |
| Merged, flanked intervals | 472 | 455 |
| Target size | 177,765,287 bp | 176,274,360 bp |
| Per-entry features, unmerged and unflanked | 537, 62.23 Mb | 519, 60.16 Mb |

The 18 entries present on T2T only are the DUX4L and D4Z4 arrays, which are
defined on the T2T assembly and have no hg38 counterpart. That is by design.
The panel-consistency gate lists them as accepted exceptions.

Rev 5.2 added 22 intervals (2,857,927 bp) and 26 pharmacogenomic entries to
rev 5.1, which had 450 intervals. Two of the 26, PRSS1 and PRSS2, lie inside
the TRB locus interval that rev 5.1 already enriched; the other 24 lie in the
22 added intervals.

The panel is 5.7% of the genome, against 1.0% and 1.3% for the two legacy
panels. The design summary works from about 48x on target and states that
depth is nearly insensitive to panel size at the laboratory's read length.
The first three samples run on the rev 5.2 BED had a mean depth over the
panel of 45x, 66x and 80x in the MinKNOW alignments, and 4.5x to 8.9x
outside it.

## Files and checksums

The BEDs are copied from the panel bundle, not built here. The pipeline
checks every file of the block against the first eight characters of its MD5
at launch and stops on a mismatch. The values below are those of
`conf/panels.config`; the configuration is the authority if the two differ.

| Key in `conf/panels.config` | File in `assets/` | MD5 | Intervals | What it is |
|---|---|---|---|---|
| `t2t_chr` | `aWGS_AL_v2_t2t_chr.bed` | `ba9a12d2` | 472 | Merged, flanked intervals, chr-named |
| `t2t_nc` | `aWGS_AL_v2_t2t_NC_forMaskedY.bed` | `07636853` | 472 | The MinKNOW target for the PAR-masked reference |
| `t2t_nc_mirror` | `aWGS_AL_v2_t2t_NC.bed` | `7a4b13a0` | 473 | The MinKNOW target for the unmasked reference; one more interval, the chrY PAR1 mirror |
| `gene_model_t2t` | `aWGS_AL_v2_t2t_genes_chr.bed` | `58ef19d4` | 537 | One feature per entry, unmerged, unflanked |
| `hg38` | `aWGS_AL_v2_hg38_chr.bed` | `27d813db` | 455 | Merged, flanked intervals on hg38 |
| `hg38_genes` | `aWGS_AL_v2_hg38_genes_chr.bed` | `d00c3a91` | 519 | One feature per entry on hg38 |
| `pgx_t2t` | `aWGS_AL_v2_pgx_t2t.bed` | `7926f352` | 39 | Pharmacogenomic intervals, T2T |
| `pgx_genes_t2t` | `aWGS_AL_v2_pgx_genes_t2t.bed` | `321b12cb` | 42 | Pharmacogenomic entries, T2T |
| `pgx_hg38` | `aWGS_AL_v2_pgx_hg38.bed` | `d86e8252` | 39 | Pharmacogenomic intervals, hg38 |
| `pgx_genes_hg38` | `aWGS_AL_v2_pgx_genes_hg38.bed` | `e9c889ae` | 42 | Pharmacogenomic entries, hg38 |
| `rev51_t2t_chr` | `aWGS_AL_v2_rev51_t2t_chr.bed` | `cb0e5ff6` | 450 | Rev 5.1 intervals, chr-named |
| `rev51_t2t_nc` | `aWGS_AL_v2_rev51_t2t_NC_forMaskedY.bed` | `4297f09f` | 450 | The rev 5.1 MinKNOW target |
| `rev52_added_chr` | `aWGS_AL_v2_rev52_added_intervals_chr.bed` | `fb49f9fa` | 22 | What rev 5.2 added; derived, see below |
| `rev52_added_pgx` | `aWGS_AL_v2_rev52_added_pgx.tsv` | `83d8a5fd` | 26 rows | The entries added at rev 5.2; derived |

The last two are not in the bundle. `bin/derive_enrichment_assets.py` writes
them from the two releases and asserts the specification's figures (22
intervals, 2,857,927 bp, 26 entries). Run it with `--check` to confirm the
files in `assets/` are what it would write.

## aWGS_HEME v1.2: a panel outside the repository

The files of this panel are not part of the repository. They lie in the folder
`params.heme_panel_dir`, and the block `HEME_v1_2` holds their names and the
first eight characters of the checksum of each. The panel is locked: a new
release is a new block. Where the folder is absent every other panel runs as
before; a sample of this one stops the run with one line that names the folder.

A run may hold samples of both panels. Every table is chosen by the panel of
the sample (`panelTable`, `panelPath` and `reportTablesOfPanel` in
`subworkflows/local/utils.nf`), and a panel without a key of its own uses the
shared table. For each key of `AL_v2`:

| Keys | `HEME_v1_2` |
|---|---|
| `t2t_chr`, `t2t_nc`, `gene_model_t2t`, `anchor_windows`, `hg38`, `hg38_genes`, `germline_genes`, `partly_covered_genes`, `risk_lesions`, `risk_rules`, `pgx_t2t`, `pgx_genes_t2t`, `pgx_hg38`, `pgx_genes_hg38`, `pgx_entries` | its own, from the package |
| `gene_transcripts`, `coding_exons_hg38`, `coding_exons_t2t` | its own, made in its folder with the scripts named under "Coding exons" and `bin/derive_reference_transcripts.py --aliases` |
| `enrichment_beds` | its own: one target BED, for the PAR-masked reference |
| `evidence_rules`, `known_places`, `gene_cnv_rules`, `copy_state_columns`, `pgx_depth_facts_columns`, `receptor_loci`, `caller_orientation_columns`, `qc_xy_window_rules`, `qc_figures_rules`, the switches | shared |
| `excluded_junctions_derived` | shared: derived from samples of `AL_v2`, until this panel has a cohort |
| `t2t_nc_mirror` | none: there is no BED for the unmasked reference |
| `rev51_t2t_chr`, `rev51_t2t_nc`, `rev52_added_chr`, `rev52_added_pgx`, `enrichment_check` | none: the panel has had one release |

and the keys only this block has:

| Key | Stands in the place of |
|---|---|
| `fusion_dictionary`, `fusion_anchors`, `lesion_targets`, `gene_aliases`, `karyotype_lesions`, `small_variant_hotspots`, `panel_consistency_exceptions` | the table of the same purpose in `assets/`, named by a parameter of the run |
| `report_virtual_panels`, `report_gene_groups`, `report_gene_group_notes`, `report_therapy_markers` | the table of the report of that name |
| `report_texts` | single rows of `assets/report_texts.tsv`: the title of the final report |
| `variant_source_files` | the extracts of gnomAD: those of the run hold the regions of `AL_v2`, and a variant outside an extract would read as absent from gnomAD |

## Which step reads which file

| Step | Reads | For |
|---|---|---|
| Launch check (`verifyPanelFiles`) | every file of the block | presence and checksum |
| `PANEL_CONSISTENCY` | `t2t_chr`, `t2t_nc`, `hg38`, `gene_model_t2t`, `hg38_genes`, the fusion dictionary, the anchors, the lesion targets | the gate described below |
| `ENRICHMENT_CHECK` | `t2t_chr`, `rev52_added_chr` | the depth cross-check described below |
| `QC_ONTARGET` | `t2t_chr`, or `rev51_t2t_chr` for a sample enriched with the rev 5.1 BED | on-target depth against what was enriched |
| `GENE_CNV` | the same choice as `QC_ONTARGET` | copy number from panel depth |
| `FOCAL_INTRAGENIC_DUP` | `t2t_chr` | the interval of each target gene |
| Sniffles2, CuteSV, Severus | no panel file | they call over the whole genome; the panel enters at annotation |
| `ANNOTATE_AL_FUSIONS` | `t2t_chr` and `gene_model_t2t` | panel membership from the first, the gene name of a breakend from the second |
| ClairS-TO, Clair3, `FOCAL_TANDEM_DUP`, the variant filter | `hg38` | the regions analysed |
| ichorCNA | `hg38` | the regions left out: it works from the reads outside the panel |
| `REPORT_BUNDLE` | `t2t_chr` and `hg38` of each sample's own panel | slicing the alignments for the report |

The pharmacogenomic steps read `pgx_t2t`, `pgx_genes_t2t`, `pgx_hg38` and
`pgx_genes_hg38`: the depth of every entry, the regions of the reference calls
and the copies of a gene.

## Interval labels

Where the panel build merged neighbouring entries, the interval's label is
the entries joined by commas: `CRLF2,P2RY8,CSF2RA`, `TLX3,NPM1`,
`CBL,KMT2A,USP2,ARHGEF12`. The legacy panels joined with `/` and `_`
instead. `bin/panel_labels.py` is the one reader of labels for every script.

A breakend is named from the per-entry BED when it lies inside an entry, and
from the interval label otherwise. Two partners inside one interval
(P2RY8 and CRLF2, STIL and TAL1, PAX5 and ZCCHC7) are therefore told apart
by the per-entry BED, and their dictionary rows carry `min_span_bp` so that a
small event inside the interval is not given the name of the deletion.

## Flank classes

From section 6 of the design summary.

| Class | Flank |
|---|---|
| Mutation gene, fusion partner | 50 kb |
| Fusion or SV anchor, region | 100 kb |
| Germline only | 20 kb |
| Pharmacogenomics only | 20 kb |
| CN-LOH anchor | 1 Mb (HLA region and CD19: 500 kb) |
| Enhancer hijacking, IG and TCR loci, distant-breakpoint loci | 500 kb (BCL11B 1.5 Mb; ETV6 and FLT3 2 Mb) |
| DUX4L arrays | none: explicit coordinates |

### How the annotator uses the flanks (aWGS_AL_v2 only)

Three files of the `AL_v2` block work together. A legacy panel has none of
the three keys and keeps the older behaviour: an anchor fires only inside
the gene body, and nothing is filtered on support.

| Key of the block | File | What it does |
|---|---|---|
| `anchor_windows` | `aWGS_AL_v2_anchor_windows.tsv` | For each anchor of class `enhancer_target` or `enhancer_hijack`, and for MECOM, the design flank of its entry. A breakend inside the window and outside the gene fires the anchor, unless the other breakend lies in the same window. Written by `bin/derive_anchor_windows.py` from the bundle and checked by the panel gate against the released BED. |
| `excluded_junctions_derived` | `excluded_junctions.derived.tsv` | Junctions whose two breakends agree within 200 bp in two or more unrelated patients: artefacts of mapping, not somatic events. Written by `bin/derive_excluded_junctions.py`. A junction the dictionary names is listed but not excluded unless the laboratory marks it in `excluded_junctions.marks.tsv`. |
| `known_places` | `known_places_t2t.tsv` | Optional. Places where a junction is known not to be what it seems: the reference lacks a piece, or people inherit a difference. The words stand beside every junction there (column `known_place`), and whether it is an event at all (`known_place_event`): where it is none and every read that carries the junction runs through in one piece on GRCh38, the report says "not an event" in place of the tier and keeps the tier of the dictionary beside it; where a read does not, or none was counted, the tier stays and a line says that the reads do not confirm the words. They filter nothing. |
| `partly_covered_genes` | `partly_covered_genes_AL_v2.tsv` | Optional. Genes the run cannot read as a whole: an entry of the panel, the words to print, and their basis. The words stand beside the gene in the tab Genes, in every row of the report that names it (column `partly_covered`), in the final report where such a row is included, and once on the tab Quality. They filter nothing. A panel without the table prints nothing. |
| `risk_lesions`, `risk_rules` | none for `AL_v2` | Optional, both or neither. The lesions of the risk group of one disease (where each is read, its target and condition, the share of tumour cells it needs) and the rules, of which the first that is met gives the group. The head of `risk_lesions` names the disease group ("For disease group X."), one of the virtual panels; the lines of the head of `risk_rules` are printed on the card. A dictionary with a column `risk_group` (cells "x: words", x the disease group) gives the words beside the tier of a named pair. A disease group with rules needs a row in `assets/report_disease_groups.tsv`. They print for a sample of that disease group only, and filter nothing. |
| `receptor_loci` | `aWGS_AL_v2_receptor_loci.tsv` | Optional. The immunoglobulin and T-cell receptor loci of the panel, by their entries in its gene model. A deletion of a whole pharmacogenomic entry that lies inside one is probably a rearrangement of the leukaemic cells, and the sentence beside the entry says so. It changes no state and no result. |
| `evidence_rules` | `al_evidence_rules.tsv` | How support is counted, and the default view of the dashboard: 3 distinct molecules, counted from the alignments by `bin/count_junction_molecules.py`, and more than 1 of Sniffles, cuteSV and Severus. It gates nothing. |

Support does not decide what is reportable (laboratory, 22 Dec 2026).
`reportable` depends on the name, the anchor, the tier and the exclusion
list only. Every junction stays in the table and in the file, with its
reads, molecules, callers, nanomonsv confirmation and SAVANA class, and the
reader filters on them in the Rearrangements tab of the dashboard. The
values of `al_evidence_rules.tsv` are where that tab opens: a junction with
fewer than 3 molecules, or with fewer than 2 of the three counted callers,
is not shown at the default view and is shown when the filter is lowered.
One exception, for the callers only: a junction the dictionary names, with
each breakend at what the name rests on (its gene's window in the anchor
windows table, else within `named_gene_fallback_bp` of the gene; for a
partner given as a band, in that band), is shown at 3 molecules whatever its
caller count. A named junction below 3 molecules is not shown, inside a
window or outside it, and nothing is waived for a junction whose call type
contradicts its name (`match_quality` type_mismatch). The column
`default_view` says which rows are shown
and `default_view_reason` why, with "caller condition waived" where the
name let a row in. The reader's caller
filter counts all four callers, SAVANA included. IGV pages are made for
the rows of the default view and for every junction the dictionary names,
whatever its support.

Columns to read: `anchor_rule` (gene body or window) and `anchor_dist`;
`support_molecules`, `junction_callers`, `evidence` and `default_view`;
`match_flag` for a name given by band. Every row carries one position per
breakend (`pos_a`, `pos_b`) and the interval the callers give around it
(`start_a`, `end_a`, `start_b`, `end_b`; the position twice when they give
none), the size `sv_len` (the distance between the breakends on one
chromosome, the inserted length of an insertion, blank between two
chromosomes), the orientation as a code (`strands`) and in words
(`orientation`), and, where the row has alignment pages, their file names
(`igv_page_a`, `igv_page_b`).

**What a negative result means.** An enhancer rearrangement at TLX3, TAL1,
TLX1, LMO2, MEF2C, MYC, BCL11B, MECOM, NKX2-1, NKX2-5 or an IG or TCR
locus is reported when a breakend falls in the window and the junction has
3 molecules from 2 callers. A rearrangement with fewer molecules is listed
and not reported. The window rule is validated on one FISH-confirmed MECOM
rearrangement; for TLX1, TLX3, LMO2, MEF2C and MYC it is tested on
constructed junctions only, because no positive patient sample was
available. The exclusion list rests on nine patients, and for the regions
only this panel covers on three: a true recurrent breakpoint that repeats
to the base (RAG-mediated ones do) is protected only when the dictionary
or the lesion table names it.

## Which rows of the tables apply

`disease_scope` of the block decides. `AL_v2` has `ANY`: every row of
`al_fusion_dictionary.tsv`, every anchor and every focal duplication target
applies, whatever the `disease` column says, because one panel serves AML
and ALL. The legacy blocks have `AML` and `ALL` and keep their filter.

A consequence: on `AL_v2` the entity text of a row can name a lineage the
sample does not have. The pipeline does not know the lineage.

## The enrichment BED of a sample

MinKNOW holds the target BED under the same file name at rev 5.1 and rev
5.2, so the name cannot tell them apart. The sample sheet gives the first
eight characters of the MD5 of the file that was loaded, in the column
`enrichment_bed_md5`. It is required for every sample of a panel whose block
lists `enrichment_beds` (`AL_v2`, `HEME_v1_2`).

| `enrichment_bed_md5` | BED | What the pipeline does |
|---|---|---|
| `07636853` | rev 5.2, PAR-masked reference | Analyses everything |
| `7a4b13a0` | rev 5.2 mirror BED, unmasked reference | Analyses everything and records the BED in the report |
| `4297f09f` | rev 5.1 | Restricted: the 26 pharmacogenomic entries added at rev 5.2 are reported as not assessed, and copy number is not called over the 22 added intervals |
| anything else, or empty | | Stops at launch, naming the sample and the accepted values |

The declared value is then checked against the reads. `ENRICHMENT_CHECK`
compares depth over the 22 intervals that only rev 5.2 enriched with depth
over the rest of the panel, and with depth well outside the panel. A rev 5.2
sample reads the 22 intervals at panel depth; a rev 5.1 sample reads them at
background. If the pattern contradicts the declared checksum the run stops
and reports both. Too little depth to tell is recorded as a warning, not a
stop.

A panel that has had one release names no such intervals (no key
`enrichment_check`). Its depth is compared with that of the genome outside it:
reads that were not enriched for the panel stop the run. That does not tell two
panels that share most of their intervals apart; the declared checksum and
MinKNOW's own report do.

The two thresholds are `enrichment_ratio_enriched_min` (0.5) and
`enrichment_ratio_not_enriched_max` (0.25) in `nextflow.config`. They were
derived from three rev 5.2 samples and confirmed by the laboratory on 21 Dec
2026. In those samples the ratio of the added
intervals to the rest of the panel was 0.98 to 1.02 and the ratio of
off-panel depth to panel depth 0.10 to 0.11. No sample enriched with the rev
5.1 BED has been measured, so the lower threshold rests on the off-panel
figure alone.

Each sample's record is published as `<sample>.enrichment_status.tsv` and
shown on the QC tab of the report; a restricted sample also carries a
warning on the overview.

Legacy `AML` and `ALL` samples may leave the column empty; their record
says "not recorded".

## The panel-consistency gate

`PANEL_CONSISTENCY` runs `bin/check_panel_consistency.py --strict` once for
each panel in the sample sheet, before any sample is processed. No sample
starts until every panel has passed. It checks that

- the chr-named and NC-named T2T BEDs describe the same intervals;
- what is sequenced (T2T) and what is analysed (hg38) cover the same
  entries, and neither BED is empty;
- every per-entry feature lies inside a merged interval, and every
  constituent of an interval label is the name of a per-entry feature;
- every pair in the fusion dictionary can be named on this panel: both
  partners on it, or the absent one given a band;
- two dictionary partners that share an interval have `min_span_bp`;
- the chromosomes and arms in the name of each dictionary row fit where its
  two partners lie on T2T. Bands are not compared below the arm: where a
  publication gives a karyotype, the row carries the published bands, and
  these can differ from the T2T cytoband file;
- no pair and no anchor is listed twice, and every anchor and every lesion
  target names something on the panel.

A finding stops the run unless `assets/panel_consistency_exceptions.tsv`
lists it for that panel with a reason. An exception that no longer matches
any finding is itself a finding, so the list cannot go stale. The report is
published under `pipeline_info/panel_consistency/`.

To run it by hand for the default panel:

    python3 bin/check_panel_consistency.py --panel AL_v2 --disease-scope ANY \
        --t2t-chr assets/aWGS_AL_v2_t2t_chr.bed \
        --t2t-nc  assets/aWGS_AL_v2_t2t_NC_forMaskedY.bed \
        --hg38    assets/aWGS_AL_v2_hg38_chr.bed \
        --gene-model      assets/aWGS_AL_v2_t2t_genes_chr.bed \
        --hg38-gene-model assets/aWGS_AL_v2_hg38_genes_chr.bed \
        --dictionary-table assets/al_fusion_dictionary.tsv \
        --anchors          assets/al_fusion_anchors.tsv \
        --lesion-targets   assets/al_lesion_targets.tsv \
        --cytobands        assets/chm13v2.0_cytobands_allchrs.bed \
        --exceptions       assets/panel_consistency_exceptions.tsv --strict

## Lesions that are not a junction between two genes

`FLT3` internal tandem duplication and the other tandem duplications listed
for hg38 in `assets/focal_duplication_targets.tsv` are called by
`bin/call_tandem_dup.py`. `KMT2A` partial tandem duplication and the other
intragenic duplications listed for T2T are called by
`bin/call_intragenic_dup.py`. Both report evidence, not a diagnosis.

On `AL_v2` every row of the two callers says three more things about its
site (`bin/duplication_facts.py`): whether it overlaps coding exon sequence
of the reference transcript of its gene (`exon_overlap`), whether it lies in
a simple repeat of the reference (`in_simple_repeat`), and how far the
lengths its reads carry lie apart (`read_length_spread_bp`). They are facts
for the reader. One of them takes part in where the Rearrangements tab
opens: a duplication is in the default view when it lies inside its named
gene, has the reads of the default view, and overlaps coding exon sequence
(laboratory, 26 Dec 2026). Every other row stays in the table and is shown
when the filter is changed. The simple repeat and the spread take part in
nothing.

| Key of the block | File | What it holds |
|---|---|---|
| `coding_exons_hg38` | `aWGS_AL_v2_coding_exons_hg38.tsv` | The stretches of GRCh38 on which the coding sequence of each reference transcript of the panel (`gene_transcripts`) lies. Read by the tandem caller. |
| `coding_exons_t2t` | `aWGS_AL_v2_coding_exons_t2t.tsv` | The same on T2T-CHM13v2.0, where the transcripts are found by their accession. Read by the intragenic caller. |

Both are written by `bin/derive_coding_exons.py`; the head of each names the
annotation it was derived from, with its checksum, and the transcripts table.
When the transcripts table changes, derive both again:
`tests/test_derive_coding_exons.py` fails until the head names the table as
it stands. A gene whose transcript the annotation does not hold reads
"not assessed". The simple repeats are not part of the panel: they belong
to the reference and are parameters of the run
(`focal_dup_simple_repeat_bed_hg38`, `focal_dup_simple_repeat_bed_t2t`).

Single-gene deletions that are findings in their own right (IKZF1, CDKN2A
and the others in `assets/al_lesion_targets.tsv`) are named by the fusion
annotator from that table.

Copy number comes from two sources. `GENE_CNV` works from depth over the
panel intervals and has no panel of normals yet. ichorCNA works from
off-target reads in 1 Mb bins with ploidy fixed at 2, normal fraction 0.1 to
0.5 and a maximum copy number of 4 (`ichorcna_ploidy`, `ichorcna_normal`,
`ichorcna_max_cn` in `nextflow.config`); it is a screen for large changes,
not a ploidy classifier. On aWGS_AL_v2 the ploidy, the purity and the allele
state come from the fit of the whole genome (the `COPY_NUMBER_*` steps), which
gives a set of hypotheses, each with its class of chromosome count
(`assets/karyotype_classes.tsv`). Intrachromosomal amplification of chromosome
21 is not named as a finding.

## Not analysed yet on aWGS_AL_v2

- The pharmacogenomic entries that need a caller of their own: CYP2D6, the
  HLA types and several structural and repeat alleles. Their rows say so.
- Focal copy number against a panel of normals.
- The 18 DUX4L and D4Z4 arrays on hg38: they exist on T2T only, so the
  hg38 track has nothing to analyse there.

## Legacy panels (AML, ALL)

Kept so that runs sequenced on them can be reanalysed with the same result.
Their tables keep the disease filter and their labels keep the `/` and `_`
separators.

| | AML | ALL |
|---|---|---|
| T2T intervals / bases | 117 / 31.83 Mb | 129 / 41.60 Mb |
| hg38 intervals / bases | 117 / 31.32 Mb | 128 / 40.59 Mb |

Files, per panel: `<PANEL>_panel_t2t_chr.bed` (chr-named, read by the
pipeline), `<PANEL>_panel_t2t_NC.bed` (NC-named, the MinKNOW target),
`<PANEL>_panel_hg38.bed`, `<PANEL>_gene_model_t2t.bed` and
`<PANEL>_panel_targets.tsv` (the design table, with a `GROUP` column giving
each region's rationale). The hg38 BEDs are built by `bin/build_panel.py`
from the design table and RefSeq, the T2T BEDs by `bin/build_panel_t2t.py`.

The consistency gate passes the AML panel with no exception. The ALL panel
carries exceptions for the hg38 chrY PAR1 interval (described below) and
for dictionary rows and anchors that name genes not on it.

Some dictionary rows name a partner that a legacy panel does not carry
(PBX1 in TCF3::PBX1, DUX4 in IGH::DUX4, and others). Those rows carry
`partner_b_band`, and the annotator names the event from the on-panel side
and the partner's band. On aWGS_AL_v2 most of those partners are on the
panel; the bands stay in the table for the legacy panels.

### History of the ALL panel

**CDKN2A and CDKN2B added.** The two genes lie about 8 kb apart and merge at
the default flank into one region of about 141.6 kb:
`chr9:21,917,751-22,059,313` in hg38 and `chr9:21,932,051-22,073,690` in
T2T. The flank supports deletion detection by depth, which is what the
IKZF1plus call needs.

**LYN and NTRK3 added**, reusing the AML intervals, for LYN::NCOR1 and
ETV6::NTRK3.

**RANBP2 removed.** T2T RefSeq annotates RANBP2 as one 1,123,905 bp gene
model across the 2q13 RGPD paralogue cluster, against about 66 kb in hg38.
Keeping it spent 1.22 Mb of target on segmental duplication. RANBP2::ABL1 is
still named: ABL1 is an anchor, and the dictionary row carries
`partner_b_band=2q13`. Any gene in a T2T-assembled segmental duplication may
carry a similarly inflated model; `ZNF362` at 1.91 times its hg38 span is
the remaining candidate.

**chrY PAR1 interval removed from the T2T design (2026-08-20).** The
unmasked chrY PAR1 of T2T gave the aligner a second, near-identical copy of
the region; the SV callers emitted chrX to chrY junctions between the
paralogues, which the dictionary named as the PAR1 deletion. The chrX
region stayed, and was later split into three abutting features (`CRLF2`,
`PAR1_CRLF2_P2RY8`, `P2RY8`) so that the two genes are told apart;
P2RY8::CRLF2 remains nameable. The hg38 panel
keeps its chrY interval, where PAR1 is masked and the interval is inert.
Before the removal, the T2T BEDs carried a 175 kb P2RY8 gene-body region on
chrY where the design specified 500 kb, so samples sequenced on that BED
were never enriched over the rest of chrY PAR1.

### Known limitations of the legacy panels

**`build_panel_t2t.py` matches labels by token, not exactly.** That is
right for compound labels such as `TAL1/STIL` and wrong for a pair of X and
Y paralogous intervals, whose labels share every token but one. No such
pair remains in the design; the behaviour would recur if one were added.

**Spans larger on T2T than on hg38.** `ZNF362` on the ALL panel (1.91
times) is unexplained and has not been checked against the T2T annotation
the way RANBP2 was. `IGK_locus` (1.60 times) is expected: the locus is
larger and fully assembled in T2T.
`HOXB_cluster` on the AML panel is 310 kb on T2T against 110 kb on hg38.

**AML 17p.** TP53 has a centred window of plus or minus 500 kb. `CENTERED`
in `build_panel.py` is shared by both legacy panels, so changing its
half-width changes TP53 on the ALL panel too.

**Depth threshold.** `qc_depth_threshold` (15) was inherited from the
myeloma pipeline and has not been derived again for any panel here.

### Regenerating the legacy records

`BASES` in the legacy target tables and `panel_summary.tsv` are computed,
not written by hand. After a change to a legacy panel:

    python3 bin/update_panel_records.py \
        --assets  assets \
        --refgene <path>/refGene.txt.gz \
        --sizes   <path>/hg38.chrom.sizes

`BASES` is the span of each target before merging. It is not the sum of the
emitted BED regions, because overlapping targets merge into one region.
