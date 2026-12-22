#!/usr/bin/env python3
"""
apply_docs_al_v2.py

The documentation says what the pipeline now does: one panel, aWGS_AL_v2,
with two gates in front of it, and two legacy panels kept for reanalysis.

The fault
---------
The panel notes, the main README and the --help text still described the
two-panel pipeline. Statements that were false after the earlier commits of
this phase:

  - assets/PANEL_README.md described only the AML and ALL panels, and told
    the reader to run check_panel_consistency.py by hand with a command the
    gate has replaced. It named two scripts that do not exist
    (call_flt3_itd.py, call_kmt2a_ptd.py; the callers are call_tandem_dup.py
    and call_intragenic_dup.py) and gave an ichorCNA grid (ploidy 1 to 4,
    maximum copy number 6) that is not the configured one (ploidy 2, normal
    fraction 0.1 to 0.5, maximum copy number 4). It gave the X-side PAR1
    interval of the ALL panel as 1.80 times its hg38 span; that region has
    since been split into three features and the figure no longer holds.
  - README.md gave "--panel AML | ALL", a panel table with figures that no
    longer match the BEDs, counts of dictionary rows and anchors that go
    stale with every row, the by-hand gate command, and listed the report
    bundle, the dashboard and the IGV snapshots as deferred although the
    workflow runs them. Its first two limitations described the RANBP2
    region and the chrY PAR1 window of the legacy ALL panel, both removed
    from that panel since.
  - main.nf --help gave AML as the example panel, an incomplete list of
    sample-sheet columns and no mention of the two gates or of the
    gene-CNV, report and IGV switches.
  - assets/al_fusion_dictionary.README said rows are filtered to the panel
    in use; they are filtered by the panel's disease scope, and on AL_v2
    none is filtered.

Change
------
  assets/PANEL_README.md   rewritten as one edit; the whole of the previous
                           text is the expected text. Sections: the three
                           blocks; aWGS_AL_v2 in figures; files and
                           checksums; which step reads which file; interval
                           labels; flank classes; disease scope; the
                           enrichment BED of a sample; the panel-consistency
                           gate; lesions that are not a junction; what is
                           not analysed yet; the legacy panels with their
                           history and limitations.
  README.md                the panel section, the flow sketch, the asset
                           table, the quick start, the scope, limitations 1
                           to 3, the pointer to the panel notes, one roadmap
                           line.
  main.nf                  the --help text only.
  nextflow.config          one comment (the sheet's columns).
  assets/al_fusion_dictionary.README
                           the description of the disease column.

What the new text states and where it comes from: interval and base counts
are counted from the BEDs in assets/; checksums are those of
conf/panels.config; the flank classes are section 6 of the design summary;
"which step reads which file" was read from the subworkflows; depth figures
and ratios are those measured on the first three samples enriched with the
rev 5.2 BED.

It states plainly that on aWGS_AL_v2 an enhancer rearrangement with a
partner the dictionary does not name is not reported, so a negative result
at TLX3, LMO2, TLX1, MYC or MEF2C is not yet reliable.

Not changed: the roadmap beyond one line, the porting notes, limitations 4
to 6 of README.md.

No code path changes: text and one comment only. The --help text is a
string in main.nf, so the lint and the stub run are repeated after it.

Usage
-----
    python3 tools/patches/apply_docs_al_v2.py --check
    python3 tools/patches/apply_docs_al_v2.py
    python3 tools/patches/apply_docs_al_v2.py --revert

Backup: <file>.docsalv2.bak beside each patched file.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patchlib  # noqa: E402

# ----------------------------------------------------------------------------
# README.md
# ----------------------------------------------------------------------------

README_EDITS = [
    # Link to the renamed scope section.
    (r'''See [Scope](#v01-scope) and [Known limitations]''',
     r'''See [Scope](#scope) and [Known limitations]'''),

    # The panel section.
    (r'''## One pipeline, two panels

Lineage is assigned before this reflex assay fires, so an AML and an ALL panel
never share a flow cell. They do share a pipeline. Panel selection is per
sample, via an optional `panel` column in the sample sheet falling back to
`--panel`, so a batch spanning several flow cells runs in a single invocation
and each sample resolves its own BEDs.

| | AML | ALL |
|---|---|---|
| Design targets | 120 | 133 |
| T2T regions / bases | 117 / 29.94 Mb | 126 / 40.74 Mb |
| hg38 regions / bases | 117 / 29.43 Mb | 126 / 38.00 Mb |
| Fraction of T2T-CHM13v2.0 | 0.960% | 1.307% |
| Shared region labels | 54 | 54 |

Adding a third panel means adding a block to `conf/panels.config` and dropping
its BEDs in `assets/`. No workflow code changes.
''',
     r'''## One panel, and two legacy panels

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
'''),

    # The flow sketch: the gates and gene-level copy number.
    (r'''sample sheet (sample_id, minknow_bam, panel, ...)
    │
    ├── T2T track ──┬─►''',
     r'''sample sheet (sample_id, minknow_bam, panel, enrichment_bed_md5, ...)
    │
    ├── gates ──────┬─► panel consistency, once per panel in the sheet
    │               └─► enrichment BED: declared checksum against measured depth
    │
    ├── T2T track ──┬─►'''),
    (r'''    │               ├─► on-target QC (per-region coverage, read length, Q)
''',
     r'''    │               ├─► on-target QC (per-region coverage, read length, Q)
    │               ├─► gene-level copy number from panel depth
'''),
    (r'''                    └─► tandem duplication (CIGAR insertions + tandem verification)
```
''',
     r'''                    └─► tandem duplication (CIGAR insertions + tandem verification)
```

The results of both tracks go into a report bundle per run, with an HTML
dashboard and IGV snapshots.
'''),

    # The asset table: no counts that go stale, and the files added since.
    (r'''| `al_fusion_dictionary.tsv` | 200 named recurrent pairs | adding a row |
| `al_fusion_anchors.tsv` | 54 promiscuous anchors reported partner-agnostically | adding a row |
''',
     r'''| `al_fusion_dictionary.tsv` | the named recurrent pairs | adding a row |
| `al_fusion_anchors.tsv` | the promiscuous anchors, reported whatever the partner | adding a row |
| `al_lesion_targets.tsv` | single-gene deletions that are findings in their own right | adding a row |
'''),
    (r'''| `<PANEL>_panel_*.bed` | panel membership, calling regions, gene intervals | rebuilding with `bin/build_panel.py` |

The focal-duplication callers take a gene symbol and resolve its interval from
the panel BED at runtime, so they cannot drift out of step with the panel.
`build_panel.py` builds the hg38 BEDs from a target table plus RefSeq, so the
panel itself is reproducible from its design table.
''',
     r'''| `panel_consistency_exceptions.tsv` | findings of the panel-consistency gate that are accepted, each with its reason | adding a row |
| `aWGS_AL_v2_*.bed` | panel membership, calling regions, gene intervals of `AL_v2` | copying a release from the panel bundle and updating the checksums in `conf/panels.config` |
| `<PANEL>_panel_*.bed` | the same for the legacy panels | rebuilding with `bin/build_panel.py` |

The focal-duplication callers take a gene symbol and resolve its interval from
the panel BED at runtime, so they cannot drift out of step with the panel.
The aWGS_AL_v2 BEDs are copied from the panel bundle, not built here, and are
checked against their checksums at launch. For the legacy panels,
`build_panel.py` builds the hg38 BEDs from a target table plus RefSeq.
'''),

    # Cytoband matching: the off-panel partners are a legacy-panel matter.
    (r'''**Single-sided cytoband matching.** Two defining B-ALL entities have an
off-panel partner by design: PBX1 in TCF3::PBX1, and DUX4 in IGH::DUX4, which
is unmappable anyway inside the D4Z4 macrosatellite. When one side is on-panel
''',
     r'''**Single-sided cytoband matching.** On the legacy ALL panel two defining
B-ALL entities have an off-panel partner by design: PBX1 in TCF3::PBX1, and
DUX4 in IGH::DUX4. aWGS_AL_v2 carries both, and the band remains the fallback
for any partner a panel does not carry. When one side is on-panel
'''),

    # Quick start: the gate is run by the pipeline.
    (r'''# Confirm all four descriptions of each panel agree before anything else.
# Exits non-zero on a missing or empty BED; --strict also fails on warnings.
python3 bin/check_panel_consistency.py --panel AML --dictionary
python3 bin/check_panel_consistency.py --panel ALL --dictionary

''',
     r'''# Tests of the scripts: plain Python, no data needed
for t in tests/test_*.py; do python3 "$t" || break; done

'''),
    (r'''cp assets/sample_sheet_template.csv my_samples.csv
$EDITOR my_samples.csv
''',
     r'''# Every AL_v2 row needs enrichment_bed_md5: the first eight characters of
# the MD5 of the target BED that was loaded in MinKNOW for that sample.
cp assets/sample_sheet_template.csv my_samples.csv
$EDITOR my_samples.csv
'''),
    (r'''Reference paths default to the gandalf locations; override any with
`--<name> <value>`. See `--help`.
''',
     r'''Reference paths default to the gandalf locations; override any with
`--<name> <value>`. See `--help`.

The pipeline runs the panel-consistency check itself, before any sample. The
command to run it by hand is in
[`assets/PANEL_README.md`](assets/PANEL_README.md).
'''),

    # Scope.
    (r'''## v0.1 scope

**In:** dual-reference realignment; three-caller SV ensemble with SURVIVOR
merge; AL fusion annotation with promiscuous anchors and cytoband fallback;
ClairS-TO, ichorCNA, Clair3 phased germline and VEP; AL panel variant filter;
tandem-duplication and intragenic-duplication callers; on-target QC; per-sample
panel resolution.

**Deferred to v0.2:** report bundle and HTML dashboard (the myeloma versions
have MM-specific parsers); IGV snapshot generation; BAF/LOH screen; ELN 2022
risk assignment; cohort summary assembly.

**Deferred to v0.3:** the SPARSH methylation classifier hook; iAMP21 detection
from on-target depth; ploidy classification.
''',
     r'''## Scope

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
'''),

    # Limitations 1 and 2 described regions since removed from the legacy ALL
    # panel. Their history is in assets/PANEL_README.md.
    (r'''1. **The ALL T2T BEDs carry liftover drift the hg38 BEDs do not.** The panel
   is designed in hg38 (`bin/build_panel.py` reads RefSeq hg38), and the T2T
   BEDs are downstream of it. Three ALL regions are materially larger on T2T,
   totalling 2.33 Mb, which is 5.7% of the T2T panel:

   | Region | hg38 | T2T | Ratio |
   |---|---|---|---|
   | `RANBP2` | 166,328 bp | 1,223,906 bp | 7.4x |
   | `IGK_locus` | 1,450,000 bp | 2,324,577 bp | 1.6x |
   | `IGL_locus` | 910,000 bp | 1,306,194 bp | 1.4x |

   The Ig loci are defensible: they are genuinely larger and fully assembled
   in T2T, where the hg38 `NAMED_REGIONS` windows are fixed intervals that may
   under-cover. `RANBP2` is not. It sits at 2q13 inside a segmental
   duplication block, and a 7.4x expansion of a gene-body-plus-flank window is
   the signature of a chain mapping across an SD rather than a real coverage
   requirement.

   This costs sequencing, not just tidiness: the NC_-named T2T BED is the
   MinKNOW adaptive-sampling configuration, so 1.06 Mb of flowcell capacity
   (2.6% of the ALL panel) is being spent on that expansion. `HOXB_cluster` on
   the AML panel shows the same pattern at smaller scale (110 kb to 310 kb,
   0.7% of that panel). Worth re-deriving the T2T BEDs from the current hg38
   design and checking `RANBP2` specifically.

2. **The ALL T2T chrY window is a sequencing gap, not an annotation gap.** The
   design specifies `PAR1_CRLF2_P2RY8_Y` as a fixed 500 kb window at
   chrY:1,150,000 to 1,650,000, and the hg38 BED has it. The T2T BEDs instead
   carry a 175 kb `P2RY8` gene-body region at chrY:1,275,950 to 1,451,516.

   Because adaptive sampling runs against T2T, the missing 325 kb was never
   enriched on any sample sequenced with the current NC_ BED. P2RY8::CRLF2
   arises from an interstitial PAR1 deletion whose breakpoints are distributed
   across PAR1, so breakpoints falling outside the P2RY8 gene body are absent
   from the data rather than merely unreported. Re-sequencing is the only
   remedy for samples already run.

   Two further consequences follow from PAR1 being real sequence on both X and
   Y in T2T-CHM13v2.0 rather than N-masked as in the hg38 analysis set. PAR1
   reads become multi-mapping, so anything filtering on MAPQ sees depleted
   coverage there, which includes on-target QC and the intragenic-duplication
   caller at its default `min_mapq = 20`. Sniffles and CuteSV run at
   `mapq = 0` and are unaffected. Worth confirming how your T2T reference
   handles the Y PARs before reading PAR1 coverage numbers.

3. **QC and caller thresholds are inherited, not re-derived.**
   `qc_depth_threshold = 15` and the SV callers' `min_support = 2` come from
   the myeloma pipeline, where the panel was 0.776% of the genome. These
   panels are 0.96% and 1.31%, so adaptive-sampling enrichment per region is
   lower and per-region depth should be roughly proportionally lower at equal
   flowcell output. Lower depth at `min_support = 2` pushes toward false
   negatives, so it is sensitivity that needs rechecking against a real AL run,
   not specificity.
''',
     r'''1. **On aWGS_AL_v2 an enhancer rearrangement with a partner the dictionary
   does not name is not reported.** An anchor fires only for a breakend
   inside the gene body, and the breakpoints of an enhancer rearrangement lie
   outside it. A negative result at TLX3, LMO2, TLX1, MYC or MEF2C is
   therefore not yet reliable. A pair the dictionary names is reported
   wherever in the interval the breakend lies.

2. **The enrichment thresholds rest on three samples.** The depth check that
   tells a sample enriched with the rev 5.2 BED from one enriched with rev 5.1
   uses two ratios (`enrichment_ratio_enriched_min`,
   `enrichment_ratio_not_enriched_max` in `nextflow.config`). They were set
   from three rev 5.2 samples. No sample enriched with the rev 5.1 BED has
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
'''),

    # Pointer to the panel notes.
    (r'''- [`assets/PANEL_README.md`](assets/PANEL_README.md) — panel composition,
  enrichment expectations, dictionary coverage, and gaps worth confirming
''',
     r'''- [`assets/PANEL_README.md`](assets/PANEL_README.md) — the three panel
  blocks, the aWGS_AL_v2 files and their checksums, which step reads which
  file, the two gates, what is not analysed yet, and the legacy panels
'''),

    # Roadmap.
    (r'''- [ ] v0.2 — report bundle, dashboard, IGV snapshots, BAF/LOH, ELN 2022 risk
''',
     r'''- [ ] v0.2 — in: the unified panel aWGS_AL_v2 with its two gates, report bundle, dashboard, IGV snapshots; not yet: BAF/LOH, ELN 2022 risk
'''),
]

# ----------------------------------------------------------------------------
# main.nf: the --help text
# ----------------------------------------------------------------------------

MAIN_EDITS = [
    (r'''            --panel        AML \\
''',
     r'''            --panel        AL_v2 \\
'''),
    (r'''        --sample_sheet   CSV: sample_id,minknow_bam,panel,timepoint,notes
                         (see assets/sample_sheet_template.csv)

    PANEL
        --panel          AML | ALL. Default panel for sample-sheet rows with
                         no `panel` column [${params.panel}]. A sheet may mix
                         both; each sample resolves its own BEDs.
''',
     r'''        --sample_sheet   CSV: sample_id,minknow_bam,panel,timepoint,notes,
                         enrichment_bed_md5,enrichment_bed,minknow_report
                         (see assets/sample_sheet_template.csv).
                         enrichment_bed_md5 is required for every AL_v2
                         sample: the first eight characters of the MD5 of
                         the target BED loaded in MinKNOW.

    PANEL
        --panel          AL_v2 | AML | ALL. Default panel for sample-sheet
                         rows with no `panel` column [${params.panel}].
                         AML and ALL are the legacy panels, kept for
                         reanalysis. A sheet may mix panels; each sample
                         resolves its own BEDs.
'''),
    (r'''        --skip_sv_calling --skip_fusion_annotation --skip_qc
        --skip_focal_dup
        --skip_clairs_to --skip_ichorcna --skip_clair3_phased
        --skip_vep_annotate --skip_al_filter
''',
     r'''        --skip_sv_calling --skip_fusion_annotation --skip_qc
        --skip_focal_dup --skip_gene_cnv
        --skip_clairs_to --skip_ichorcna --skip_clair3_phased
        --skip_vep_annotate --skip_al_filter
        --skip_report --skip_igv

    GATES (on by default; skipping one removes a safeguard)
        --skip_panel_consistency  Do not check each panel's BEDs and the
                                  fusion tables against it before the run
        --skip_enrichment_check   Do not check the declared enrichment BED
                                  against measured depth. The sheet column
                                  is still required.
'''),
]

# ----------------------------------------------------------------------------
# nextflow.config: one comment
# ----------------------------------------------------------------------------

CONFIG_EDITS = [
    (r'''    sample_sheet  = null      // CSV: sample_id,minknow_bam,panel,timepoint,notes
''',
     r'''    // CSV: sample_id,minknow_bam,panel,timepoint,notes,
    //      enrichment_bed_md5,enrichment_bed,minknow_report
    sample_sheet  = null
'''),
]

# ----------------------------------------------------------------------------
# assets/al_fusion_dictionary.README: the disease column
# ----------------------------------------------------------------------------

DICT_README_EDITS = [
    (r'''  disease                AML, ALL, or BOTH. Rows are filtered to the panel in
                         use, so an ALL run does not report AML entities.
''',
     r'''  disease                AML, ALL, or BOTH. Rows are filtered by the disease
                         scope of the sample's panel. On AL_v2 the scope is
                         ANY and every row applies; on the legacy ALL panel
                         an AML row is not reported, and the reverse.
'''),
]

# ----------------------------------------------------------------------------
# assets/PANEL_README.md: the whole file
# ----------------------------------------------------------------------------

OLD_PANEL_README = r'''# Panel design notes

Two adaptive-sampling panels, selected per sample via `meta.panel`.

| | AML | ALL |
|---|---|---|
| Design targets | 120 | 136 |
| T2T regions / bases | 117 / 29.94 Mb | 128 / 40.66 Mb |
| hg38 regions / bases | 117 / 29.43 Mb | 128 / 38.70 Mb |
| Fraction of T2T-CHM13v2.0 | 0.960% | 1.304% |

Both panels report full consistency across all four of their descriptions
(`bin/check_panel_consistency.py --panel <PANEL> --dictionary`).

The ALL panel was revised after its T2T BEDs were first built: sixteen
MPN/eosinophilia partner genes were dropped, keeping the five kinases
themselves (ABL1, BCR, FGFR1, PDGFRA, PDGFRB), and `PAR1_CRLF2_P2RY8_Y` was
added for the chrY pseudoautosomal copy. The T2T BEDs here have been trimmed
to match; see the known limitations in the top-level README for what still
needs re-deriving from the current hg38 design.

Files, per panel: `<PANEL>_panel_t2t_chr.bed` (chr-named, used by the
pipeline), `<PANEL>_panel_t2t_NC.bed` (NC_-named, for the MinKNOW adaptive
sampling configuration), `<PANEL>_panel_hg38.bed` (SNV calling, currently a
placeholder), and `<PANEL>_panel_targets.tsv` (the design table, with a
`GROUP` column giving each region's rationale).

## Enrichment expectation differs from myeloma

The MM v7 PCN panel covers 0.776% of the genome. These panels cover 0.96% and
1.31%. Adaptive sampling rejects off-target reads, so per-region depth falls
roughly in proportion as the target fraction rises: at equal flowcell output,
the ALL panel should yield roughly 60% of the per-region depth the MM panel
does.

Two consequences. First, `qc_depth_threshold` is inherited from MM at 15 and
has not been re-derived for these panels; treat it as a placeholder until you
have on-target depth from a real AL run. Second, the SV callers are configured
at `min_support = 2` with `mapq = 0`, tuning that was validated at MM depths.
Lower depth pushes toward false negatives at that setting rather than false
positives, so it is the sensitivity that needs rechecking, not the specificity.

## Dictionary coverage

Of 200 rows in `al_fusion_dictionary.tsv`, 186 have both partners present in
the corresponding panel BED. The 14 that do not fall into two groups.

**Off-panel by design.** PBX1 (TCF3::PBX1), DUX4 (IGH::DUX4), CUX1 and BRD9
(NUTM1 partners), ARID1B (BCL11B partner), LAIR1 and SMU1 (Ph-like JAK-class
partners), ZFAND3, STAG2. These carry a `partner_b_band` so the annotator can
still name the event from the on-panel side plus the partner's cytoband. For
TCF3::PBX1 and IGH::DUX4 this is the only route to a call, so the mechanism is
load-bearing, not a convenience.

DUX4 additionally sits in the D4Z4 macrosatellite and is not reliably
mappable even when targeted. The intended detection route is an IGH breakpoint
at 4q35 together with the ERG intragenic deletion that accompanies the
subtype; ERG is on the ALL panel.

**Present on one panel but not the other.** LYN and NTRK3 were AML-only
despite each participating in a described Ph-like ALL fusion whose partner was
already on the ALL panel: LYN::NCOR1 is ABL-class and dasatinib-sensitive,
ETV6::NTRK3 is other-kinase and TRK-inhibitor sensitive under a tumour-agnostic
approval. Both have been added to the ALL panel, reusing the AML intervals
verbatim since the build parameters and reference are identical. Together they
add 731,461 bp, 1.80% of the ALL panel — less than the RANBP2 over-expansion
described in the top-level README, so fixing that funds both with room over.

ABL2 and EWSR1 remain single-panel. ETV6::ABL2 is a kinase fusion of both
lineages and ZNF384::EWSR1 is a recognised ZNF384-rearranged B-ALL, but in each
case the on-panel side carries the subtype signal and the off-panel partner has
a cytoband fallback in the dictionary, so the entity is still nameable. Worth
confirming these two omissions are intentional.

## Gaps worth confirming

These are absences relative to what a comprehensive panel for each disease
would carry. If SNVs are covered by a separate assay and these panels are
deliberately fusion-focused, several of them are not gaps at all — but they
are worth an explicit decision rather than an implicit one.

**AML.** DNMT3A and TET2 are the two most frequently mutated genes in adult
AML and neither is present. NRAS, KRAS and PTPN11 cover the RAS pathway and
are absent. WT1 is absent despite modifying risk in NPM1-mutant and
NUP98::NSD1 disease. DDX41 is absent despite now being a recognised germline
predisposition entity in both WHO-5 and ICC. RAD21, SMC1A, SMC3 and PHF6
complete the cohesin and chromatin comutation set that ASXL1, BCOR, EZH2 and
STAG2 have started.

**ALL.** CDKN2A/CDKN2B are absent. The 9p21 deletion is among the commonest
lesions in both B-ALL and T-ALL and is a standard part of the diagnostic
workup. NOTCH1 and FBXW7 are absent, and they are the two most frequently
mutated genes in T-ALL, with NOTCH1/FBXW7 status entering several risk
algorithms. PTEN is absent despite marking glucocorticoid resistance in T-ALL.
PAX5 is present, which covers PAX5 P80R, and IKZF1 is present, which covers
both the deletion and N159Y.

**Both.** Adaptive sampling captures the whole targeted interval including
introns and regulatory sequence, so a gene on the panel is fully available for
SNV, indel and breakpoint detection. That makes the absent genes above a real
coverage limit rather than a resolution limit.

## Detection routes that need something other than a junction call

Several defining lesions produce no gene-to-gene junction and will not appear
in the fusion table however well the panel performs.

`FLT3-ITD` and `KMT2A-PTD` are handled by dedicated callers in this pipeline
(`bin/call_flt3_itd.py`, `bin/call_kmt2a_ptd.py`). `UBTF-TD` is an exon-13
tandem duplication and `MYB` duplication is intragenic; both are marked
`partner_policy=self` in the anchor table but have no dedicated caller yet,
and would need one modelled on the KMT2A-PTD approach.

High hyperdiploidy, near-haploidy and low hypodiploidy in B-ALL are ploidy
states. The ichorCNA ploidy grid has been widened from the myeloma `c(2,3)` to
`c(1,2,3,4)` and `maxCN` from 5 to 6 to accommodate them, but ichorCNA was
built for tumour-fraction estimation from low-pass off-target reads and is not
a validated ploidy classifier. Treat its output as a screen.

iAMP21 needs finer resolution than the 1 Mb ichorCNA bins can give. The
amplified region is typically a few megabases of 21q22 and the diagnostic
criterion is copy number of the RUNX1 region specifically. RUNX1 is on both
panels, so per-region on-target depth from `QC_ONTARGET` is a better starting
point than the genome-wide CNV track. This is not yet automated.

## Change log

### CDKN2A and CDKN2B added to the ALL panel

9p21 deletion occurs in roughly 70% of T-ALL and 30% of B-ALL, making it one
of the commonest lesions in the disease, and it is the fourth term of the
IKZF1plus classifier alongside IKZF1, PAX5 and PAR1, all three of which were
already on the panel.

The two genes lie about 8 kb apart and merge at the default flank into one
region of roughly 141.6 kb: `chr9:21,917,751-22,059,313` in hg38 and
`chr9:21,932,051-22,073,690` in T2T. The ~14 kb offset between them is the
genuine assembly difference at 9p21. The default flank is deliberate; it
supports deletion detection by depth, which is what the clinical call needs,
rather than breakpoint mapping, which would not resolve at this panel's
on-target depth.

### RANBP2 removed from the ALL panel

T2T RefSeq annotates RANBP2 as a single 1,123,905 bp gene model spanning the
2q13 RGPD paralogue cluster, against roughly 66 kb in hg38. This was verified
as a real annotation rather than a liftover artefact: the GFF holds one gene
entry at that span, so re-deriving returns the same result.

Keeping it cost 1.22 Mb of adaptive-sampling target, 2.9% of the ALL panel,
across segmental duplication where reads are multi-mapping and discarded by
anything filtering on MAPQ. The capacity was spent on reads most of the
pipeline throws away.

`RANBP2::ABL1` detection is unaffected. ABL1 is on the panel and is a
promiscuous anchor, so any ABL1 junction is reportable whatever the partner,
and the dictionary row carries `partner_b_band=2q13` so the entity is still
named from the ABL1 side. What is lost is breakpoint resolution on the RANBP2
side.

This is a general hazard rather than a RANBP2 one. Any gene sitting in a
T2T-assembled segmental duplication may carry a similarly inflated model. The
`--hg38-bed` span comparison in `build_panel_t2t.py` is what surfaces them;
`ZNF362` at 1.91x is the remaining candidate on the ALL panel.

### chrY PAR1 window corrected on the ALL T2T panel

**Superseded (2026-08-20): the chrY interval was removed from the ALL T2T
design entirely.** T2T's unmasked chrY PAR1 gave the aligner a second,
near-identical copy of the region; SV callers emitted chrX<->chrY junctions
between the paralogues, which the fusion dictionary named 'PAR1 deletion'
at defining tier (five such calls across two validation samples). Removed
from ALL_panel_targets.tsv, NAMED_REGIONS, extra_regions_ALL_t2t.bed and
both T2T BEDs (128 -> 127 intervals). The chrX interval is unchanged and
its label tokenises to {PAR1, CRLF2, P2RY8}, so P2RY8::CRLF2 remains fully
nameable, with the dictionary's min_span_bp guarding interval-internal
noise. The hg38 panel keeps its chrY interval: PAR1 is masked on chrY in
hg38, so it is inert there.

The design specifies `PAR1_CRLF2_P2RY8_Y` as a 500 kb interval and the hg38
BED carried it, but the T2T BEDs held a 175 kb P2RY8 gene-body region instead.
Because adaptive sampling runs against T2T, that 325 kb was never enriched:
P2RY8::CRLF2 arises from an interstitial PAR1 deletion whose breakpoints are
distributed across PAR1, so breakpoints outside the P2RY8 gene body were
absent from the data rather than merely unreported. Samples sequenced against
the previous NC_ BED cannot be recovered by reanalysis.

Replaced with `chrY:1,000,430-1,451,516`, 451,086 bp, spanning CRLF2 (start
1,050,430) to P2RY8 (end 1,401,516) in T2T coordinates plus 50 kb margin,
supplied through `assets/extra_regions_ALL_t2t.bed`.

## Known limitations

**`build_panel_t2t.py` matches labels by token, not exactly.** The X-side
`PAR1_CRLF2_P2RY8` and the Y-side `PAR1_CRLF2_P2RY8_Y` share every token but
`Y`, so they collide and the emitted chrY label needed manual correction. A
rebuild of the ALL panel will reproduce that and needs the same repair until
named intervals are matched exactly. Token matching is correct for compound
labels like `TAL1/STIL` and wrong for X/Y paralogous intervals.

**Resolved by removal (2026-08-20):** with `PAR1_CRLF2_P2RY8_Y` deleted from
the design, no Y-side paralogous label remains to collide. The token-matching
behaviour itself is unchanged and would recur if an X/Y interval pair were
ever reintroduced.

**Two spans still exceed their hg38 counterparts.** `ZNF362` at 1.91x is
unexplained and worth checking against the T2T annotation the way RANBP2 was.
`IGK_locus` at 1.60x and the X-side PAR1 interval at 1.80x are expected: the
Ig loci are genuinely larger and fully assembled in T2T, where the hg38
`NAMED_REGIONS` entries are fixed windows that may under-cover.

**AML 17p / TP53 window deferred.** TP53 currently receives a centred window
of plus or minus 500 kb. Widening it was considered and deferred pending
review of data from the batch currently sequencing. Note when revisiting that
`CENTERED` in `build_panel.py` is shared across both panels and TP53 is
`SCOPE=BOTH`, so changing its half-width widens TP53 on the ALL panel too
unless `CENTERED` is made panel-aware first.

## Regenerating the derived records

`BASES` in the target tables and `panel_summary.tsv` are computed, not
authored. After any panel change:

    python3 bin/update_panel_records.py \
        --assets  assets \
        --refgene <path>/refGene.txt.gz \
        --sizes   <path>/hg38.chrom.sizes

`BASES` is the per-target span before merging, matching what `build_panel.py`
accumulates. It is not the sum of the emitted BED regions: overlapping targets
merge into one region whose span is smaller than the individual spans added
together.
'''

NEW_PANEL_README = r'''# Panel notes

Three panel blocks are declared in `conf/panels.config`. A sample takes its
panel from the `panel` column of the sample sheet, or from `--panel` when the
column is empty.

| Block | What it is | Use |
|---|---|---|
| `AL_v2` | aWGS_AL_v2, the unified acute-leukaemia panel, BEDs as released at rev 5.2 | The default, and the only panel for new runs |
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

No step reads the four pharmacogenomic BEDs yet. They are checked at launch
and wait for the pharmacogenomic module.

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

The annotator does not use these flanks yet. An anchor fires only for a
breakend inside the gene body, whatever the entry's flank. **So on
aWGS_AL_v2 an enhancer rearrangement whose partner the dictionary does not
name is not reported, and a negative result at TLX3, LMO2, TLX1, MYC or
MEF2C is not yet reliable.** A pair the dictionary names is matched on the
interval label and is reported wherever in the interval the breakend lies.
The per-anchor window, taken from each entry's own flank, is the next piece
of work on the annotator.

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
`enrichment_bed_md5`. It is required for every `AL_v2` sample.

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

The two thresholds are `enrichment_ratio_enriched_min` (0.5) and
`enrichment_ratio_not_enriched_max` (0.25) in `nextflow.config`. They were
proposed from three rev 5.2 samples, in which the ratio of the added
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
        --exceptions       assets/panel_consistency_exceptions.tsv --strict

## Lesions that are not a junction between two genes

`FLT3` internal tandem duplication and the other tandem duplications listed
for hg38 in `assets/focal_duplication_targets.tsv` are called by
`bin/call_tandem_dup.py`. `KMT2A` partial tandem duplication and the other
intragenic duplications listed for T2T are called by
`bin/call_intragenic_dup.py`. Both report evidence, not a diagnosis.

Single-gene deletions that are findings in their own right (IKZF1, CDKN2A
and the others in `assets/al_lesion_targets.tsv`) are named by the fusion
annotator from that table.

Copy number comes from two sources. `GENE_CNV` works from depth over the
panel intervals and has no panel of normals yet. ichorCNA works from
off-target reads in 1 Mb bins with ploidy fixed at 2, normal fraction 0.1 to
0.5 and a maximum copy number of 4 (`ichorcna_ploidy`, `ichorcna_normal`,
`ichorcna_max_cn` in `nextflow.config`); it is a screen for large changes,
not a ploidy classifier. Hyperdiploidy, hypodiploidy and intrachromosomal
amplification of chromosome 21 are not classified by the pipeline.

## Not analysed yet on aWGS_AL_v2

- The pharmacogenomic entries: sequenced, checked at launch, read by no
  step.
- Focal copy number against a panel of normals.
- Enhancer rearrangements with a partner the dictionary does not name (see
  "Flank classes").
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
'''

EDITS = {
    "assets/PANEL_README.md": [(OLD_PANEL_README, NEW_PANEL_README)],
    "README.md": README_EDITS,
    "main.nf": MAIN_EDITS,
    "nextflow.config": CONFIG_EDITS,
    "assets/al_fusion_dictionary.README": DICT_README_EDITS,
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "docs_al_v2_v1", ".docsalv2.bak", EDITS))
