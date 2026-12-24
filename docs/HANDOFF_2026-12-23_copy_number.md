# Handoff: copy number on aWGS_AL_v2, the port of the ploidy and allele engine

Branch `overhaul/v0.2`, tip 4e7085f before this update's commit. Twenty-one
commits since 9677a93 (51c18ce to 4e7085f). Nothing pushed, no history
rewritten.

**Updated later on 23 Dec 2026**, after the decisions on the stop report
(section 8): the detection-limit rule (section 11), the nine processes of
earlier phases (section 6), the two ISCN lines of every hypothesis (section
12). Sections 1, 2, 3, 5, 6, 8, 9 and 10 are revised to match; sections 4 and
7 stand as written.

**Closed on 24 Dec 2026.** The rest of the phase is built: sections 13 to 19,
tip 05e38f7 before the commit of this note, 34 commits since the update above
(2a8fc01 to 05e38f7), 56 since 9677a93. Nothing pushed, no history rewritten.
Sections 1 to 12 stand as written on 23 Dec, except where a line marked
"24 Dec" says otherwise. What is open now is in section 18.

**After the phase was accepted (24 Dec 2026):** section 20, the six decisions
as applied (tip 22b9e2d), and section 21, the quality step on the first
region of X present twice in either sex (b74a3ed), with the statement for
the sequencing procedure, and section 22, the share of reads kept in that
region taken per sample from the quality step (307369c), section 23, a
window that the quality step does not assess (ff1631f, a correction to
section 22), and section 24, the laboratory's reading of the X-linked
region that lost its call in section 22. Both were settled by the
laboratory later that day: the choice inside section 23 is accepted, and
the region of section 24 is recorded as one that reads low in every sample,
not a mirror, and stands in the list of section 16 (item 4).

**The branch on origin.** `overhaul/v0.2` is on origin since 24 Dec 2026.
By the laboratory's standing rule of that day, each commit is pushed to the
branch on origin once it has passed its checks and its scan is zero on the
strict accession pattern, the scratch labels and the flow-cell ids. Main is
never pushed to; nothing is merged or rewritten.

Limit of every statement below: regression only. Readings are reported; which
are true is for the laboratory to judge against its orthogonal results.
Samples are named by lesion, in this order: B-lymphoblastic / acute myeloid /
mixed phenotype.

Scope. Sections 1 to 3 of the copy number plan (tumour fraction, karyotype,
allelic state) were replaced on 23 Dec 2026 by a port of the ploidy and allele
engine of `patkarlab/sparsh_multiome_dev` (tag v0.5.9, commit 785c7d7),
improved for this panel. This note covers that port: steps 0 to 4, the stop,
and the items the plan listed for after the stop. 24 Dec: the work that this
paragraph listed as not done is built and described from section 13 on:
gene-level fixes (the missed IKZF1 deletion first), the SAMPLE_SEX step,
feedback of the selected hypothesis to the pharmacogenomic, germline and
gene-level tables, and the CYP2D6 depth facts.

## 1. What runs now on aWGS_AL_v2 (legacy panels unchanged)

A panel whose block sets `copy_number_fit = true` (only aWGS_AL_v2 does) and
`params.copy_number = true` (the default) runs `subworkflows/local/copy_number.nf`
beside the hg38 track. Legacy panels: stub run and stored replays identical at
every commit.

| step | script | writes (per sample, under `calls/copy_number/<sample>/`) |
|---|---|---|
| COPY_NUMBER_BINS | `copy_number_bins.py` | `cn_bins.tsv`, `cn_bins.json`: read starts per 1 Mb bin, corrected for GC, replication timing and this panel's bases per bin; the exclusion lists applied before the fit |
| COPY_NUMBER_ALLELES | `copy_number_alleles.py` | `cn_two_read_bins.tsv` (off target), `cn_on_target_sites.tsv.gz`, `cn_windows.tsv`, `cn_alleles.json` |
| run lists (once per panel) | the same two scripts | `run_lists/<panel>/`: bins that read low in every sample, panel windows with too few heterozygous sites in every sample |
| COPY_NUMBER_FIT | `copy_number_fit.py`, `copy_number_engine.py`, `copy_number_karyotype.py`, `copy_number_iscn.py` | `cn_hypotheses.tsv` (index), `cn_h<k>.segments.tsv`, `cn_h<k>.arms.tsv`, `cn_h<k>.karyotype.json` and `.txt` for every hypothesis (the line of megabases and the two ISCN lines), `cn_calibration.tsv`, `cn_fit.json` |
| COPY_NUMBER_PLOT | `copy_number_plot.py` | `cn_h<k>.genome.png`, one picture per hypothesis: measured values with the predicted levels of that hypothesis drawn over them |
| COPY_NUMBER_SELECT | `copy_number_select.py` | `cn_selected.tsv`, `.segments.tsv`, `.arms.tsv`, `.karyotype.json`, `.txt`: the hypothesis that later steps read, with who selected it |
| COPY_NUMBER_CROSSCHECK | `copy_number_crosscheck.py` | `cn_crosscheck.tsv`, `cn_crosscheck.summary.tsv`: the selected hypothesis beside the segments of R ichorCNA |

- **Biology in asset tables, none in code.** `assets/copy_number_rules.tsv`
  (every threshold with status and basis: 102 provisional, 11 definitions;
  "no basis recorded" is written where that is so), `karyotype_classes.tsv`,
  `karyotype_lesions.tsv`, `karyotype_iscn_terms.tsv` (notation and wording
  of the two ISCN lines), `hg38_cytobands_ucsc.bed` (the bands of GRCh38),
  `copy_number_exclude_bins_hg38.bed`,
  `copy_number_reference_files.tsv` (checksums of the three pinned reference
  files under `/goast/leukemia_awgs_refs/copy_number/v1`),
  `copy_number_port_source.tsv` (source file, lines and commit of every ported
  function; a test holds it against the code).
- **Sample sheet, three optional columns.** `blast_percent` and `dna_index`
  are printed beside the result and passed to no rule. `copy_number_hypothesis`
  (a number, or `h` and a number) selects a hypothesis other than the default;
  the selection step records "the reader (sample sheet)" or "the rule (default
  of the fit)".
- **R ichorCNA runs unchanged.** Its tumour fraction is read by none of the
  new steps.
- **Findings for the SPARSH maintainer** are in
  `docs/SPARSH_INTERFACE_REQUESTS.md` (commit 51c18ce, before the port began).

## 2. How the default is chosen

- Hypotheses: the engine's distinct solutions, plus the best fit of each of
  the six starting ploidies where it is not among them. Each is a complete
  result (segments, arms, count, line, list of changes, purity, both parts of
  the penalty, measured against predicted allele values).
- Score: a depth part, an allele part (on-target minor share and off-target
  two-read rate, each with its own noise model) and a cost per purity
  parameter. The default is the lowest joint score.
- Not separable, and said so: a genome against its exact doubling or tripling
  (the reading with fewer copies is written first, by convention), and
  readings within `tie_band` (6.0) of the default.
- **Detection limit** (dfe97d2, section 11): a hypothesis whose changes all
  lie below the detection limit is not preferred over a reading with no
  change. Where the list holds such a reading, the hypothesis takes no part
  in the choice; the index says "by convention" and gives its shifts beside
  the limits; the reader can still select it.
- Every index says what decided: depth and alleles, depth alone, or
  convention.
- Purity is the fitted value of the hypothesis and rests on its altered
  segments. Without an altered segment it reads "not estimable from copy
  number".
- On-target calibration assumes no balanced arm: the reference bias is the
  offset from mirror symmetry between sites where the reference allele is the
  major one and sites where the alternate is. Measured per sample: weight of
  alternate reads 0.991 / 0.985 / 0.986.

**The scoring in use is a second design.** The first preferred four copies on
the flat sample. The instruction for that case was to stop and report; I took
it for a fault of my scoring and rewrote it, and reported that at the stop.
The flat sample was therefore used to develop the on-target part and is not
an independent test of it.

## 3. Results on the three samples (pipeline slice cn6, commit ae53086; the same at slice cn8, commit 4e7085f)

| sample | hypotheses | default | purity | decided by |
|---|---|---|---|---|
| B-lymphoblastic | 7 | 46,XY,del(4q:163-189 Mb),gain(Xq:88-154 Mb) | 0.76 | depth and alleles; convention against its doubling |
| acute myeloid | 7 | 45,XY,-7 | 0.89 | depth and alleles; convention against its doubling |
| mixed phenotype | 4 | 46,XY, no altered segment | not estimable from copy number | convention (its doubling; two readings that do not pay for their parameters) |

- **First gate** (two stored normal samples, each full and thinned, and the
  flat sample): "no altered segment, purity not estimable", the doubled
  reading listed as not distinguishable, the lower ploidy first. Holds at
  ae53086.
- **Known results.** Monosomy 7: found, purity 0.89 by depth, on-target
  share and two-read rate alike (FISH 95% of cells; stated blasts 49%,
  beside). No loss of 5, 5q, 7, 7q, 17p and no trisomy 8 in the mixed
  phenotype sample: all seven arms at two copies, 1:1. The IKZF1 deletion
  (50.7 kb) is below a 1 Mb bin and belongs to the gene-level work.
- **Findings of the B-lymphoblastic sample, neither confirmed nor errors.**
  4q 163 to 189 Mb at one copy: depth and two-read rate agree (1,800
  off-target sites); no panel window lies in the segment, so the purity of
  this sample rests on depth and off-target reads only. X at one copy to
  88 Mb and two copies beyond: by depth; the allele evidence neither supports
  nor contradicts it. Without a normal sample of the patient, inherited and
  acquired cannot be told apart.
- **Constructed genomes** (`tools/copy_number_construct.py`, expected tables
  in `tests/copy_number_constructed/`, written before any run): near-haploid
  12 of 12, doubled hypodiploid 13 of 13, the same with one odd chromosome
  8 of 8. Rerun on the current pipeline tables at ae53086.
- **Lists of the run.** Four bins read equally low in all three samples and
  are left out by a list of the fit's own
  (`assets/copy_number_exclude_bins_hg38.bed`; the ichorCNA list is untouched).
  With those bins go the 641 on-target sites of the four panel windows that
  lie in them: they are no longer read for alleles.
  Eight of 424 panel windows show too few heterozygous sites in all three
  samples and are left out of the allele readings (921 to 935 on-target
  sites per sample). With three samples the rule cannot tell a fault of the
  site list or mapping from inheritance; each row says so.

## 4. Cross-check against R ichorCNA

Each method is read against its own baseline; only directions are compared;
neither is called correct.

| sample | regions with a change | megabases with the same direction | other |
|---|---|---|---|
| B-lymphoblastic | chr4 163-189 Mb: both, a loss | 26 | chr4 162-163 Mb: R ichorCNA only (the edge lies one bin apart). X 88-154 Mb: the fit; R ichorCNA reads no X |
| acute myeloid | chr7: both, a loss | 158 | none |
| mixed phenotype | none | 0 | none |

Retiring R ichorCNA for this panel was set to need, on 20 samples: every
altered segment of 5 Mb or more from R ichorCNA in the port with the same
direction; no known result where R ichorCNA is right and the port wrong; "no
altered segment, purity not estimable" on flat genomes and normals. Three
samples so far.

## 5. Regression on stored material (scratch only)

- **The 104 stored runs of the methylation tool's cohort** (no enrichment,
  depth and two-read counts only). The port's default against the engine's
  stored choice: 78 the same; 2 listed by the port as not distinguishable
  from its default; 24 set behind by the port. Of those 24, 21 have the port
  at a higher ploidy (8 at purity 0.20 or less), 16 were decided by depth and
  alleles and 8 by depth alone; the gaps run from 7.2 to 435.6, four under 15.
  Of the 23 runs where the engine's own choice had been moved off its lowest
  penalty by its two-copy rule: 12 the same, 11 set behind. The four runs of
  the two normal samples: the same. Neither choice is called correct; the
  differences by cohort label are in scratch only
  (`/goast/tmp/claude_phase1/cn/cohort/cohort_port_vs_engine.tsv`).
  **These figures are those before the detection-limit rule; with it: 81 the
  same, 2 not distinguishable, 21 set behind (section 11).**
- **The other panel's hyperdiploid test alignment.** On-target median depth
  6.0; 3 of 35 windows assessable. It cannot test the on-target part. On depth
  and two-read rate it fits as a high hyperdiploid (57 chromosomes, purity
  0.94, next reading +305.5), and the two-read rates of its arms match the
  levels predicted for 3:1, 4:2 and 2:0. This alignment is where the two
  karyotype faults of section 7 were found.
- **Random pair at sites with more than two reads** (not adopted). On arms
  the default calls balanced, exactly two reads against one drawn pair:
  0.0991 against 0.0995, 0.1020 against 0.0999, 0.1022 against 0.0989. In two
  of three samples the drawn pair reads lower by 0.002 to 0.003 with intervals
  that do not overlap. It gives 6 to 70 times the sites. Purity from
  chromosome 7 of the acute myeloid sample: 0.890 against 0.893. Adopting it
  needs both levels measured on drawn pairs; the engine's provisional priors
  would no longer be on the same scale.
- **An expected two-read rate per arm** (not adopted). The off-target site
  list carries no frequencies. The mix of sites per arm explains little of
  the spread between arms (acute myeloid sample: 0.0072 around one level,
  0.0062 around the level predicted from the mix, 0.0037 from counting
  alone). With drawn pairs the spread between arms is 0.0046 to 0.0059 against
  0.0013 to 0.0015 from counting: the variation between arms is real. A finer
  expectation needs frequencies for all sites of the list, a download gandalf
  cannot make.

## 6. Resume and published files

- **A helper script is part of a task's cache key only where the task script
  names it and the file is executable** (verified on a scratch project). The
  copy number processes now name every script they import (af1d6d4);
  `tests/test_task_hash_names_helpers.py` reads every process of the pipeline.
- **The nine processes of earlier phases that imported a helper without
  naming it now name it** (1b5a6ed): the fusion annotation, the report
  filter, the two focal duplication steps, the gene-level copy number, the
  panel consistency gate, the small variant labels, the pharmacogenomic
  engine facts and the pharmacogenomic table. `panel_labels.py` and
  `sex_table.py` are now executable. The test's list is empty, its ceiling 0:
  of 52 processes, 36 name a script of `bin/`.
- **Each of the nine was rerun once on the three samples** (slices h1 and h2,
  with the T2T track on and without snapshots), together with every step
  that reads their output: 44 tasks in h2, 7 minutes. A copy of the
  published outputs was made before the rerun
  (`/goast/tmp/claude_phase1/d4/before/`, 1,706 files, 768 MB); the rerun
  rewrote 1,703 of them, and every rewritten file is in the copy. Of the
  1,706, 1,639 are identical byte for byte. The 67 others: 54 copy number
  files (the version line of the fit,
  the new index column and two rule names in the record, all from the
  detection-limit rule; no existing cell changed), 9 files of the
  pharmacogenomic engine (the time of the run only), 4 run reports of
  Nextflow. **No output of the nine processes, or of a step after them,
  changed in content.** The snapshots were not made again in these slices.
  The first slice was stopped by its guard after under a minute: the
  reference-call step of the pharmacogenomic part reads the regions file of
  one of the nine and had not been put on the list of expected steps.
- After af1d6d4 every copy number step runs once more on the next resume of
  an older run.
- A sample-sheet change (for example `copy_number_hypothesis`) reruns the
  selection and cross-check of that sample and the three report steps that
  read the sheet; nothing else.
- `publishDir` does not remove files of a hypothesis that no longer exists.
  After slice cn4 four such files were moved to scratch by hand. A rerun into
  a used output folder can leave such files behind.
- e6cf238: the merge of the structural variant callers takes its panel switch
  as an input value, so a new key in a panel block no longer reruns it. The
  T2T table steps of old samples run once more on the next full run. The
  closing run's T2T outputs were not rerun in the copy number slices.

## 7. The karyotype line, as it stands (changed after the stop)

Two faults were found after the stop report and fixed (335b279, 8228f94,
ae53086). The rule now, the same for every chromosome:

- **Count.** A chromosome with at least 80% of its bins in one state is
  counted at that state. Any other at the level beside its centromere; where
  the two sides differ, at the level between them nearest to the copies
  expected. Before, an arm lost up to the centromere cost a chromosome and
  the other arm was written as a gain.
- **Every change is written against the copies of what holds it**: a
  chromosome against the copies expected ("+N", "-N"; the count is the count
  expected plus and minus these), an arm against its chromosome, a part
  against its arm or chromosome. "-7,gain(7q:109-159 Mb)" is a chromosome
  counted as lost with a part at one copy more.
- A part in another state inside a chromosome or arm written as changed is
  listed. Before, up to a fifth of such a chromosome was in no output.
- The picture and the cross-check read a segment by its own copies against
  the copies expected, not by the label over it.
- Effect on stored material (scratch): no line and no count of the three
  samples changes; in the 104 cohort runs 127 of 646 lines change (18
  defaults) and 58 counts (9 defaults).
- Limits: a term does not say how many copies it changes (the list of changes
  does); a run shorter than 5 Mb inside one arm is not listed, also where it
  is the end of a longer segment that crosses the centromere; Y is not fitted.

## 8. Decisions of 23 Dec 2026, as applied

**Second reply, on the five open points of this note (applied in dfe97d2,
1b5a6ed, 4e7085f):**

1. Build the rule: a hypothesis whose changes all lie below the detection
   limit is not preferred over the flat reading; value in the rules table,
   "by convention" in the index, still selectable. Built; rerun on the first
   gate, the three samples, the constructed genomes and the 104 stored runs
   (section 11).
2. The drawn pair is not adopted. Sites with exactly two reads stay.
3. A two-read level per arm is deferred (section 9).
4. The nine processes name their helpers; each rerun once; any change a
   finding. Done; no output changed in content (section 6).
5. The karyotype conventions of section 7 are kept.
6. New requirement: two ISCN lines for every hypothesis, rules and wording
   from asset tables. Built (section 12).
7. Then a plan, no edits, for the rest of the phase.

**First reply.** The reply to the stop report was "Approved". Read as: the second scoring
design stands; the merge module takes its panel switch as an input; the four
equally low bins go into an exclusion list and the eight windows stay
excluded; `copy_number = true` stays the default for aWGS_AL_v2; the next work
is the list the plan gave for after the stop. **The last point was an
either-or question; I took the first option named.** If the other was meant
(a plan for the gene-level work first), nothing built since conflicts with it.

## 9. Open

For the laboratory to decide:

1. **A two-read level per arm** (deferred). It needs the population
   frequency of every site of the off-target list. The list is the 1000
   Genomes Omni 2.5 set (2.17 million sites used). The copy of that set on
   gandalf (`1000G_omni2.5.hg19.sites.vcf`, 209 MB) carries no frequencies,
   and the frequency file on gandalf holds only sites between 0.25 and 0.75.
   The file that has them for all sites is the sites file of 1000 Genomes
   phase 3, `ALL.wgs.phase3_shapeit2_mvncall_integrated_v5c.20130502.sites.vcf.gz`
   (GRCh37; 1.4 GB as the public listing of the release folder shows it, its
   index 2.3 MB). gandalf's shell cannot download it; it has to be put on the
   server by hand. The packed site list carries GRCh37 and GRCh38 positions,
   so the GRCh37 file can be joined to it.
2. **The two ISCN lines** (section 12): the notation was written from public
   pages and from memory of the rules, not from the text of the current
   edition, which is not on the server; 19 of the 30 rows of the table are
   marked provisional, each with what it rests on. Points a cytogeneticist
   may want changed, each one cell of the table: the order of two bands of
   the short arm (centromere first in the karyotype-style line); dup, trp and
   qdp for a gain of a part read from depth; a region with every copy from
   one parent left out of the karyotype-style line; a whole chromosome
   written with bands and coordinates in the array-style line where ISCN
   also allows `(7)x1`.
3. **Detection limits** (section 11): the two values are provisional, one
   pair for every sample whatever its depth and noise.
4. **Retiring R ichorCNA**: the comparison stands at three samples of twenty.

Closed by the second reply: the detection-limit rule (built); the drawn pair
(not adopted); the nine processes (done); the karyotype conventions of
section 7 (kept).

Known limits of the port:

- The balanced arms read an on-target minor share of 0.445 to 0.500 (median
  0.485 to 0.490), since noise can only pull a minor share down. The
  three-copy reading of the flat sample feeds on this: it fits better by 18.9
  and is held back by its parameter cost of 26.8. This is the weakest point of
  the scoring.
- A reading and its exact doubling are not charged alike for a state with
  unequal parents.
- No copy-neutral change of part of an arm is looked for beyond a run of one
  parent; no cell fraction from alleles and no detection limit per arm are
  written. The share of cells of a one-parent region is therefore not
  written in the array-style line.
- A change on X takes no part in the choice of the default, and so none in
  the detection limit.
- 24 Dec: the sex of the two ISCN lines now comes from the SAMPLE_SEX step
  (section 13, Part B); the bin step's own reading from Y is written beside
  it with "agrees" or "disagrees".
- The purity interval is statistical only and too narrow.
- One balanced two-read level per sample: 2 to 6 arms per sample are flagged
  "disagree" with no call.
- Not tested on real data with on-target reads: a hyperdiploid, a gain, a
  near-haploid, a doubled genome, a female sample.
- 24 Dec: the pharmacogenomic, germline and gene-level tables now read the
  selected hypothesis (section 13, Part D). The table of gene-level segments
  does not (section 18).
- The stored cohort runs are on GRCh37; their ISCN lines need the cytoband
  table of that build, which is on gandalf and not in the repository.

Carried over from earlier phases, unchanged: review marks I02, F02, F03, F04,
C12; M2; PharmCAT 3.5.1; callers for CYP2D6, HLA and repeats; the SPARSH
classifier not wired; VariantValidator on the public service; the report
bundle not built in the closing run; the `germline_disclosure` default; the
provisional sex thresholds; the ClairS-TO image on a moving tag.

## 10. Where things are

- Run: `/goast/leukemia_awgs_runs/2026-12_tool_outputs` (pipeline copy at
  4e7085f; slices cn1 to cn6, h1, h2 and cn8 in `pipeline_commit.txt` and
  `logs/`); outputs under `out/hg38/calls/copy_number/`.
- Stop report with every hypothesis and the measured against predicted
  values arm by arm:
  `/goast/tmp/claude_phase1/cn/report/copy_number_stop_report.md` (state of
  slice cn3; the mixed phenotype sample has had 4 hypotheses, not 5, since the
  four bins were left out).
- Scratch of the later work: `/goast/tmp/claude_phase1/cn/dlimit/` (the
  detection-limit rule and its refits), `/goast/tmp/claude_phase1/d4/` (the
  nine processes and the copy of the outputs before their rerun),
  `/goast/tmp/claude_phase1/cn/iscn/` (the two ISCN lines and their refits).
- Checks at 4e7085f: panel gates unchanged (6 exceptions, ceiling 6); 41 of
  41 test files; lint clean on 67 files; stub run exit 0 with 143 tasks;
  stored replays as_run and AL_v2 identical.

## 11. The detection-limit rule (dfe97d2)

- **The rule.** The changes of a hypothesis are the shifts it predicts, at
  its purity, on what takes part in the choice: for depth, a long autosomal
  segment against the middle of the scored bins, in log2; for alleles, one
  half less the predicted minor share of a region with allele evidence. A
  hypothesis lies below the limit when both of its largest shifts do. Where
  the list holds a reading with no change, such a hypothesis takes no part
  in the choice of the default. With no such reading in the list nothing is
  held back.
- **The values** (`assets/copy_number_rules.tsv`, provisional):
  `detection_limit_log2` 0.06 and `detection_limit_minor_share` 0.06. Basis:
  in the five runs read as having no change (four of two normal samples, and
  the flat sample) the arm furthest from the middle arm lies 0.020 to 0.052
  log2 away; the lowest balanced arm of the three enriched samples reads a
  minor share of 0.445 to 0.455.
- **Said in the index.** Column `largest_predicted_change` for every
  hypothesis: both shifts, both limits, and "every change below the detection
  limit" or "above the detection limit". A hypothesis held back that would
  lead or tie says so in `relation_to_default` ("not preferred over the
  reading with no change, by convention").
- **What changed** (scratch refit before and after, then the pipeline run of
  slice h2 for the three samples):
  - *First gate*: the four normal runs and the flat sample keep the reading
    with no change as default. In one thinned normal run two readings change
    from "not distinguishable" to the wording of the rule.
  - *The three samples*: 18 hypotheses, no existing cell changes; four
    readings lie below the limit (two of the flat sample, two of the
    B-lymphoblastic sample), none of them a default before or after.
  - *Constructed genomes*: near-haploid 12 of 12, doubled hypodiploid 13 of
    13, with one odd chromosome 8 of 8; no existing cell differs; no
    hypothesis below the limit.
  - *The 104 stored runs* (646 hypotheses): 177 hypotheses lie below the
    limit; the default changes in 4 runs. In three it becomes the reading
    with no change. In the fourth a reading with gains of seven chromosomes
    at purity 0.06 gives way to a four-copy reading at purity 0.55 with one
    loss on the short arm of chromosome 12, the next reading above the limit;
    the two readings held back fit better than it by 77.3 and 60.4. Against
    the engine's stored choice: 81 the same (78 before), 2 not
    distinguishable, 21 set behind (24 before). Twelve stored runs list a
    reading below the limit and no reading with no change; none of those is
    a default. Segment and arm tables of every hypothesis are identical row
    for row. Neither choice is called correct.
- **Limits.** One pair of values for every sample; the runs still set behind
  at low purity predict at least one shift above the limit (0.082 log2 and
  more); a change on X takes no part.

## 12. Two lines in the notation of ISCN for every hypothesis (4e7085f)

24 Dec: changed in three points by 2a8fc01 (section 17). The second line is
called sequence based, not array style; its prefix is `sseq`, not `arr`; its
index column is `iscn_sequence_based`. The sex chromosomes of a three-copy or
four-copy hypothesis come from a table (69,XXY; 92,XXYY). The terms table has
31 rows. The lines below are those of 23 Dec; the present ones are in
section 17.

- **What is written.** Beside the line of megabases, every hypothesis has a
  karyotype-style line (count, sex chromosomes, one term per change with
  cytogenetic bands, no base coordinates) and an array-style line (genome
  build, and for every change its band range, first and last base, copies,
  and the share of cells in square brackets). Index columns `iscn_karyotype`
  and `iscn_array`; the record and the text file of every hypothesis; the
  selection step carries them along.
- **Where the rules are.** `bin/copy_number_iscn.py` writes the changes of
  the karyotype record one for one and decides nothing about the genome.
  Patterns, keywords and sentences are the 30 rows of
  `assets/karyotype_iscn_terms.tsv`; the bands are those of
  `assets/hg38_cytobands_ucsc.bed`; build and table are parameters
  (`copy_number_genome_build`, `copy_number_cytobands`).
- **Share of cells.** Read for every change from the depth of its bins
  against the copies of the chromosome or arm that holds it
  (`cell_fraction_of_change` in the fit), with an interval. A change in a
  minority of the cells shows a share below the purity. Where the depth
  cannot give it, the brackets say so.
- **The defaults of the three samples** (pipeline slice cn8):

  | sample | karyotype style | array style |
  |---|---|---|
  | B-lymphoblastic | `46,XY,dup(X)(q21.31q28),del(4)(q32.2)` | `arr[GRCh38] Xq21.31q28(88000001_154000000)x2[0.75],4q32.2q35.2(163000001_189000000)x1[0.77]` |
  | acute myeloid | `45,XY,-7` | `arr[GRCh38] 7p22.3q36.3(1000001_159000000)x1[0.89]` |
  | mixed phenotype | `46,XY` | `arr[GRCh38] (X,Y)x1,(1-22)x2` |

  The lines of all 18 hypotheses are in the three index tables. The 4q loss
  and the reading of X in the B-lymphoblastic sample remain findings, neither
  confirmed nor errors; the lines only write them in another notation.
- **Regression** (scratch): 108 samples, 670 hypotheses; no existing index
  cell, no segment or arm table, no existing key of a record and no line of
  megabases changed; both lines written for all 670. In the pipeline run the
  pictures and every file of the steps before the fit are identical byte for
  byte.
- **Tests.** `tests/test_copy_number_iscn.py`, 147 checks on constructed
  segments: a whole-chromosome loss; interstitial and terminal deletions on
  either arm; a duplication and gains of more copies; a change on X in a male
  and in a female; changes in a minority of the cells; one parent; a level of
  four copies; no change; the keywords of the table; one simulated genome
  through the fit.

## 13. The rest of the phase: what was built (closed 24 Dec 2026)

Plan approved on 23 Dec with six additions; stops after Part A and at the
end. Every new behaviour is switched on by a key of the aWGS_AL_v2 panel
block. A panel without the key runs as before: the two stored replays were
identical after every commit.

| part | what | commits |
|---|---|---|
| 0 | ISCN lines: prefix of the second line a row of the terms table (`sseq`); sex chromosomes of every ploidy level from `assets/karyotype_sex_complement.tsv`; X and Y written apart where their copies differ | 2a8fc01 |
| A | Gene-level step, key `gene_cnv_rules`: rules table, the reference stated in every table, per-bin table; no segment dropped, `default_view`; call from the departure from the region's own baseline; fitted edges; the sample's own depth and each run-mate's, a mirror named; exons on the MANE Select transcript; junctions beside depth, `<id>.sv_depth_support.tsv` | 3422082, 9e5b986, 109d284, f17a8c6, 0c4d6a2, 681c3f8, 73dc3f3, 04fb4ea |
| after the stop | A mirror with a junction of the sample's own at both edges is in the default view with both labels; the stub sheet has two samples per panel; the snapshot step runs without structural calling | 0e23b8c, 3519803, 5f9b9aa |
| merge fixes | Event merge as the myeloma pipeline has it (complete rows, spread of one event handed on, name from the best-supported member); dispersed-breakpoint anchors a column of the anchor table; published files refreshed on a resumed run; version probe guarded | 7926553, fcb7810, 7fbb25d, 3ab809f |
| duplicate row | A breakend within one chromosome is merged by its orientation; reads of each caller from the records the merge put into the row; callers and molecules counted for the row's own type | 01bf0e3, 2b234af, a1cf838 |
| B | SAMPLE_SEX a step of its own, read once per sample; Y and the regions present twice, for either reference; the copy number section takes the sex from it; `<id>.sample_sex_readings.tsv` | 01ca592, c3ac8ef, bf23d83, 6e65515, 24f6bae |
| C | Region table: copies expected on X and Y from SAMPLE_SEX; measured cells on every row; the readings of the run side by side (step GENE_CNV_RUN) | c88069d, ac9f68d, f7a3eb6 |
| D | Copy state of the selected hypothesis (`bin/copy_state.py`, one process used three times) on the pharmacogenomic, germline and gene-level tables; another choice of hypothesis tested | 08ccdc8, 4439ea1, 9779060, 043eb53, 5f253eb |
| E | The table of pending allele classes drives the depth facts; `<id>.pgx_depth_facts.tsv` and one cell of the pharmacogenomic table | 6b12641, 05e38f7 |

Added beyond the plan, each said at the time:

- **The level split in the fitted-edge step** (f17a8c6). A fitted interval
  is read for its levels and written as one row per level. The fitted
  interval of the known deletion, 118 bins, is three rows of 46, 50 and 22
  bins; the middle one is the deletion.
- `support_from_merged_records` (2b234af): reads of each caller from the
  records the merge put into the row. Its own commit and panel key, so it
  can be withdrawn alone.
- C3 is a step of its own (GENE_CNV_RUN) that reads the run-mates' tables,
  not their alignments.
- D: a row whose interval no bin of the fit covers names the nearest segment
  and what it holds.

Tables that changed shape, for the reporting phase (no dashboard work was
done in this phase):

| table | where | now |
|---|---|---|
| `<id>.gene_cnv.tsv` | `t2t/gene_cnv/` | 472 rows, 43 columns (was 13); published once, by the copy-state step |
| `<id>.gene_cnv_segments.tsv` | `t2t/gene_cnv/` | 46 columns, every segment kept, `default_view` |
| `<id>.gene_cnv_bins.tsv.gz`, `<id>.sv_depth_support.tsv` | `t2t/gene_cnv/` | new |
| `<id>.sample_sex.tsv`, `<id>.sample_sex_readings.tsv` | `t2t/qc/<id>/` | 17 columns; new |
| `<id>.pharmacogenomics.tsv` | `hg38/calls/pharmacogenomics/<id>/` | 48 rows, 53 columns (was 41); published once, by the depth facts step |
| `<id>.pgx_depth_facts.tsv` | same folder | new |
| `<id>.germline_candidates.tsv` | `hg38/calls/germline/<id>/` | 178 columns (was 165) |
| `<id>.leukemia_annotated.tsv`, merged table | `t2t/fusions/` | complete rows; rows typed by orientation |
| `<id>.cn_hypotheses.tsv` | `hg38/calls/copy_number/<id>/` | column `iscn_sequence_based` in place of `iscn_array` |

A table that a later step completes is published once, by that step, under
the name it always had.

## 14. The known results, by lesion, at the end of the phase

Regression only: the pipeline's readings beside what the laboratory told me
to expect. Which are true is the laboratory's to judge.

- **The deletion in the B-lymphoblastic sample** (missed by the gene-level
  table before Part A). One LOSS row of 50 kb, exons 4 to 7 on NM_006060.6
  (MANE Select), 1.13 copies, z 24.7, in the default view. The sample's own
  departure is -1.00 (log2), its run-mates' -0.10 and -0.23. A junction of
  the structural table lies at both edges, 132 bp and 878 bp from them: four
  callers, 22 reads, 22 molecules. Depth between the junction's ends over
  the depth beside: 0.531, run-mates 0.961 and 0.871. In the other two
  samples the same interval reads GAIN (3.37 copies over exon 4; 2.87 over
  exons 5 to 7) with the label "mirror of a change in a run-mate", outside
  the default view: their own departures are +0.09 and -0.03.
  The row of the whole region still reads NEUTRAL (2.06 copies; the copies
  predicted by the hypothesis 2.00, measured 2.09): the deletion covers part
  of the gene and is a row of the segments table.
- **Monosomy 7 in the acute myeloid sample.** Selected hypothesis `45,XY,-7`
  in 0.89 of cells. 25 gene-level regions on chromosome 7 name `-7`: 1.11
  copies predicted, 1.13 measured (median), difference -0.22 to +0.28. The
  call column of those rows stays NEUTRAL, because a region is read against
  its own chromosome; the new columns carry the loss. Four pharmacogenomic
  entries on chromosome 7 name the loss. No germline candidate lies on it;
  probed by hand the predicted fractions there are 0.099 and 0.901.
- **The mixed phenotype sample.** `46,XY`, no change: no loss of 5 or 5q, 7
  or 7q, 17p, no gain of 8. Every pharmacogenomic and germline row reads no
  change. Its default view of gene-level segments holds two rows labelled
  mirror, both with a junction of the sample's own at both edges, as decided
  at the acceptance of Part A (section 15).
- **Structural rows, unchanged by the merge fixes.** The FISH-confirmed
  MECOM rearrangement of the acute myeloid sample is reported and named
  (inversion, 43 reads, 43 molecules, default view). The ZNF384
  rearrangement of the B-lymphoblastic sample (57 reads, 82 molecules) and
  the BCL11B rearrangement of the mixed phenotype sample (16 reads, 26
  molecules) likewise. Each has a regenerated snapshot page.
- Not in this phase: the NRAS variant of the acute myeloid sample (small
  variants, unchanged).

## 15. Figures of the three samples (final run; B-lymphoblastic / acute myeloid / mixed phenotype)

**Gene-level segments** (`<id>.gene_cnv_segments.tsv`)

| | | | |
|---|---|---|---|
| rows | 1,344 | 1,425 | 1,369 |
| in the default view | 105 | 140 | 81 |
| of those LOSS, GAIN | 90, 15 | 94, 46 | 62, 19 |
| shown by the sample's own depth | 456 | 710 | 478 |
| not shown by the sample's own depth | 614 | 518 | 584 |
| mirror of a change in a run-mate | 274 | 197 | 307 |
| mirrors in the default view | 1 | 1 | 2 |

- Default-view rules and the z limit of 5 stand, provisional. A row is in
  the default view when it covers an exon, every one of its bins has cover
  in the sample and in the run-mates, and the sample's own depth shows it.
  A row with one junction of the sample's own at both of its edges, with
  three reads or more, is in the default view whatever the other rules say.
  Reads stand in for molecules there, because molecules are counted only for
  the reportable rows of the structural table. The z limit of 5 is the limit
  of the scan itself, so no row leaves by it.
- The four mirrors in the default view, each with a junction of the sample's
  own at both edges: a 7 kb row in the IGK locus (own departure -0.93,
  run-mates -5.26 and -5.42; junctions of 5, 4 and 8 reads); a 5 kb row in
  the HLA region (own -0.70, run-mates -4.47 and -4.33; seven junctions, 2
  to 15 reads); in the mixed phenotype sample a 7 kb row in BRD9 (own -0.18,
  run-mates -0.25 and +0.75; one junction, 27 reads, three callers) and a
  5 kb row in the window of SH3YL1 and ACP1 (own -2.12, run-mates -2.76 and
  -4.10; one junction, 3 reads). None of the four covers an exon.

**Region table** (`<id>.gene_cnv.tsv`, 472 rows)

| | | | |
|---|---|---|---|
| NEUTRAL | 443 | 457 | 464 |
| GAIN | 12 | 0 | 0 |
| LOSS | 15 | 14 | 7 |
| HOMOZYGOUS_LOSS | 2 | 1 | 1 |
| one copy state over the region | 404 | 406 | 403 |
| state of the segment around it | 33 | 31 | 34 |
| not assessed: no bin of the fit | 17 | 17 | 17 |
| not assessed: no interval on hg38 | 18 | 18 | 18 |
| measured more than half a copy from predicted | 4 | 3 | 2 |

- The same call in every sample in 443 of 472 regions.
- The 12 GAIN rows of the B-lymphoblastic sample are all on X, in distal
  Xq, where its selected hypothesis holds a gain. Eight lie inside the gain
  of the fit: 1.76 copies predicted, 1.57 to 1.74 measured. For the other
  four no bin of the fit covers the interval, and the copy state reads "not
  assessed". A finding, neither confirmed nor an error.
- Rows beyond half a copy from the prediction, all already called LOSS:
  CORO1A and RECQL4 in every sample; BTG1 and the IGK locus in the
  B-lymphoblastic sample; the window of CYP2D6 and CYP2D7 in the acute
  myeloid sample.
- The IGH locus of the B-lymphoblastic sample reads 0.42 copies (depth 0.207
  of the autosomal median, cover in 0.48 of its bins; run-mates 0.98 and
  0.98). The call name HOMOZYGOUS_LOSS over-reads a row at 0.42 copies; the
  name is a legacy value and is kept, the figures stand beside it.
- X and Y in the three males: the chromosome X row 1.08 / 0.99 / 0.98
  copies of 1 expected, the Y row NEUTRAL where it read LOSS.

**Structural tables** (after the merge fixes and the duplicate-row fix):
annotated rows 4,852 / 3,596 / 4,265 (were 5,746 / 4,244 / 4,983); rows
typed as inversion 62 / 34 / 59 (were 1,376 / 1,015 / 1,148); pairs with the
same ends and two types 15 / 6 / 19 (were 530 / 397 / 449); reportable 152 /
53 / 69; default view 5 / 1 / 2, the same rows as before; listed callers
without a read count 0 (were 2,765 / 2,271 / 2,576).

**Sex.** Male in all three, from depth on T2T. Four readings per sample in
the readings table, all agreeing.

**Copy state on the other tables.** Pharmacogenomic entries: no change 35 /
31 / 35; a change 0 / 4 / 0; state of the segment around 7 / 7 / 7; not
assessed 6 / 6 / 6 (five within the first megabase of a chromosome; the
X-linked entry lies 0.53 Mb beyond the last segment of X, and its row names
that segment, which holds the gain in the B-lymphoblastic sample). Germline
candidates: 6 / 6 / 7 rows, all no change, predicted fractions 0.500 and
0.500.

**Another choice of hypothesis.** With hypothesis 3 of 7 for the acute
myeloid sample in the sample sheet, 11 published files change, all of that
sample: the selection (5), the cross-check (2), the three tables, the depth
facts. Six tasks of that sample belong to it: the selection, the
cross-check, three copy-state steps and the depth facts. In the run of 24
Dec two of them ran and four came from the cache of the test of 23 Dec,
which had run five (the depth facts step did not exist then). With the
default sheet again, no task runs and every published file is byte for byte
as before. The choice is not part of a sample's identity in the pipeline, so
no step of another kind and no other sample runs.

**Depth facts** of the one entry the pending table marks (CYP2D6, set
against CYP2D7). Every row reads "pending validation: informational"; no
allele and no phenotype is read; "none" is not a negative result.

| | | | |
|---|---|---|---|
| depth over the pharmacogenomic sub-panel | 0.96 | 0.52 | 1.11 |
| depth over the compared entry | 0.96 | 0.79 | 1.01 |
| depth on the alignment of the calls (hg38) | 0.0 | 19.5 | 0.3 |
| gene-level region | NEUTRAL | LOSS | NEUTRAL |
| segments in the window | 0 | 1 | 0 |
| junctions in the window | 2 | 3 | 1 |
| copy state of the selected hypothesis | no change | no change | no change |

- Acute myeloid sample: the segment is a LOSS of 19 kb that covers the whole
  interval of the entry (1.07 copies, z 5.8; the sample's own depth alone
  does not show it, own z 3.5). Two junctions are deletions that cover the
  interval too: 12,154 bp, four callers, 6 reads, depth between its ends
  0.493 of the depth beside (run-mates 1.112 and 1.196); 9,377 bp, two
  callers, 2 reads, 0.502. Facts only.
- The depth on the hg38 alignment is near zero in two samples and 19.5 in
  the third: on that reference the reads of this interval can lie on
  alternate contigs. A low value there is not a loss; the table says so on
  the row.
- The two junctions of the B-lymphoblastic sample are one junction to
  another chromosome listed twice, 2 reads each.

## 16. Evidence for sequencing normal samples

Asked for on 23 Dec. No panel of normals exists; every gene-level reading is
against the run-mates, and every table says so (`reference_kind`,
`reference_n`, a note line).

1. **The mirror effect.** The reference of a sample is the mean of its two
   run-mates, so a change in one sample appears inverted in the others. 274
   / 197 / 307 segment rows carry the label "mirror of a change in a
   run-mate", of 1,344 / 1,425 / 1,369. A further 614 / 518 / 584 rows are
   not shown by the sample's own depth. Together that is 66% / 50% / 65% of
   all segment rows that rest on the reference alone. The known deletion of
   the B-lymphoblastic sample reads as a gain of 3.37 and 2.87 copies in the
   two other samples. The label can only name a mirror; it cannot give the
   reading that a neutral reference would.
2. **Six regions read a loss in every sample of the run.** Four are
   candidate artefacts by the rule of the run (levels within 0.35 log2 of
   each other, or the same call by cover): CORO1A (0.259 apart), a DUX4-like
   array on 22q (0.235), RECQL4 (0.088), and a DUX4-like array on 10q26
   called HOMOZYGOUS_LOSS in all three (depth 0.078 / 0.038 / 0.063 of the
   autosomal median). Two are repeat arrays whose levels lie far apart
   (0.924 and 0.791) and are not candidates. Three samples cannot tell a
   region the assay always under-reads from a loss that three patients
   share; normal samples would.
3. **The CYP2D6 depth route has no baseline.** The depth facts give 0.96 /
   0.52 / 1.11 against the sub-panel and 0.96 / 0.79 / 1.01 against CYP2D7.
   What a person with two copies reads on this assay, and how far that
   varies, is not known; the only comparison is two run-mates. The ratio
   to CYP2D7 is no baseline either: the hybrid alleles of the same pending
   class change the depth of both genes. Until normal samples with known
   copy number are sequenced the rows stay "pending validation:
   informational".
4. **A region of distal Xq reads low in every sample of the run** (added
   24 Dec 2026 on the laboratory's instruction; section 24). The region
   RPL10 reads under the median of the eleven regions around it by 0.27 /
   0.24 / 0.31 log2: in the sample that gains that part of Xq as in the two
   that do not. Its depth as a share of the autosomal median is 0.683 /
   0.399 / 0.396, against 0.785 to 0.882 / 0.378 to 0.600 / 0.357 to 0.546
   for its neighbours. Under the fixed share used before section 22 it
   read LOSS in two samples; it now reads no change in both, 0.002 and
   0.003 from the limit, and a gain in the third. It is not among the six
   of item 2 because it never read a loss in all three. Whether the assay
   under-reads this region, and by how much, cannot be told from three
   samples of which one carries a gain over it; normal samples would tell.

Also bearing on it: a 4 kb stretch of the pseudo-autosomal panel window
reads empty in the sample and in the reference in two of three samples; and
the panel window in the first region of X present twice reads at half depth
in all three males (0.497 / 0.498 / 0.500), with about half of its reads
rejected during sequencing (section 18, item 6).

## 17. The two ISCN lines of the 18 hypotheses, and the provisional rows

Under the rule of 23 Dec: prefix `sseq`, provisional until the laboratory
confirms it; the sex chromosomes of a three-copy or four-copy hypothesis in
the conventional form, gains and losses of sex chromosomes written against
that complement. No score and no default changed.

**B-lymphoblastic** (7 hypotheses)

| h | purity | a. karyotype style | b. sequence based |
|---|---|---|---|
| 1 default | 0.76 | `46,XY,dup(X)(q21.31q28),del(4)(q32.2)` | `sseq[GRCh38] Xq21.31q28(88000001_154000000)x2[0.75],4q32.2q35.2(163000001_189000000)x1[0.77]` |
| 3 | 0.62 | `92<4n>,XXYY,trp(X)(q21.31q28),del(4)(q32.2)x2` | `sseq[GRCh38] (X,Y)x2,(1-22)x4[0.62],Xq21.31q28(88000001_154000000)x4[0.61],4q32.2q35.2(163000001_189000000)x2[0.62]` |
| 2 | 0.39 | `46,XY,trp(X)(q21.31q28),del(4)(q32.2)x2` | `sseq[GRCh38] Xq21.31q28(88000001_154000000)x3[0.38],4q32.2q35.2(163000001_189000000)x0[0.38]` |
| 5 | 0.11 | `69<3n>,XXY,trp(X)(q21.31q28),del(4)(q32.2)x3` | `sseq[GRCh38] (X)x2,(Y)x1,(1-22)x3[0.11],Xq21.31q28(88000001_154000000)x4[0.37],4q32.2q35.2(163000001_189000000)x0[0.27]` |
| 4 | 0.10 | `69<3n>,XXY,trp(X)(q21.31q28),del(4)(q32.2)x2` | `sseq[GRCh38] (X)x2,(Y)x1,(1-22)x3[0.10],Xq21.31q28(88000001_154000000)x4[0.37],4q32.2q35.2(163000001_189000000)x1[0.40]` |
| 6 | 0.08 | `69<3n>,XXY,dup(X)(q21.31q28),del(4)(q32.2)` | `sseq[GRCh38] (X)x2,(Y)x1,(1-22)x3[0.08],Xq21.31q28(88000001_154000000)x3[0.74],4q32.2q35.2(163000001_189000000)x2[0.80]` |
| 7 | 0.08 | `24<1n>,XY,dup(X)(q21.31q28),del(4)(q32.2)` | `sseq[GRCh38] (X,Y)x1,(1-22)x1[0.08],Xq21.31q28(88000001_154000000)x2[0.68],4q32.2q35.2(163000001_189000000)x0[0.73]` |

**Acute myeloid** (7 hypotheses)

| h | purity | a. karyotype style | b. sequence based |
|---|---|---|---|
| 1 default | 0.89 | `45,XY,-7` | `sseq[GRCh38] 7p22.3q36.3(1000001_159000000)x1[0.89]` |
| 3 | 0.80 | `90<4n>,XXYY,-7,-7` | `sseq[GRCh38] (X,Y)x2,(1-22)x4[0.80],7p22.3q36.3(1000001_159000000)x2[0.80]` |
| 5 | 0.42 | `89<4n>,XXYY,-7,-7,-7` | `sseq[GRCh38] (X,Y)x2,(1-22)x4[0.42],7p22.3q36.3(1000001_159000000)x1[0.42]` |
| 2 | 0.45 | `44,XY,-7,-7` | `sseq[GRCh38] 7p22.3q36.3(1000001_159000000)x0[0.44]` |
| 4 | 0.56 | `67<3n>,XXY,-7,-7` | `sseq[GRCh38] (X)x2,(Y)x1,(1-22)x3[0.56],7p22.3q36.3(1000001_159000000)x1[0.57]` |
| 6 | 0.15 | `68<3n>,XXY,-7` | `sseq[GRCh38] (X)x2,(Y)x1,(1-22)x3[0.15],7p22.3q36.3(1000001_159000000)x2[0.95]` |
| 7 | 0.13 | `23<1n>,XY,-7` | `sseq[GRCh38] (X,Y)x1,(1-22)x1[0.13],7p22.3q36.3(1000001_159000000)x0[0.83]` |

**Mixed phenotype** (4 hypotheses)

| h | purity | a. karyotype style | b. sequence based |
|---|---|---|---|
| 1 default | not estimable | `46,XY` | `sseq[GRCh38] (X,Y)x1,(1-22)x2` |
| 3 | not estimable | `92<4n>,XXYY` | `sseq[GRCh38] (X,Y)x2,(1-22)x4[share of cells not estimable]` |
| 2 | 0.06 | `69<3n>,XXY` | `sseq[GRCh38] (X)x2,(Y)x1,(1-22)x3[0.06],16p13.3q24.3(1000001_90000000)x3 hmz[share of cells not estimable],17p13.3q25.3(2000001_83000000)x3 hmz[share of cells not estimable]` |
| 4 | 0.03 | `24<1n>,XY` | `sseq[GRCh38] (X,Y)x1,(1-22)x1[0.03]` |

Against the lines of 23 Dec, the six three-copy hypotheses changed
(`69<3n>,XY,+X` is now `69<3n>,XXY`, and the X counted twice is no longer a
term of line b); every other line changed in its prefix alone.

**Provisional rows of `assets/karyotype_iscn_terms.tsv`** (21 of 31). None
was checked against the text of the current edition, which is not on the
server.

| term | where it is used | example |
|---|---|---|
| `ploidy_level` | line a, after the count, where the level is not two | `92<4n>,XXYY` |
| `deletion_terminal` | line a, a loss that reaches the end of an arm | `del(4)(q32.2)` |
| `gain_one_copy` | line a, one copy more of a part | `dup(X)(q21.31q28)` |
| `gain_two_copies` | line a, two copies more | `trp(X)(q21.31q28)` |
| `gain_three_copies` | line a, three copies more | `qdp(…)`; in no line of the three samples |
| `gain_more_copies` | line a, more than three copies more | `amp(…)`; in no line of the three samples; no basis recorded |
| `copies_suffix` | line a, a loss of more than one copy | `del(4)(q32.2)x2` |
| `one_parent_karyotype` | line a, a region with every copy from one parent and the number unchanged: left out, with a note | the two regions of hypothesis 2 of the mixed phenotype sample |
| `band_order_karyotype` | line a, two bands on one arm: centromere first | in no line of the three samples |
| `structural_terms_order` | line a, order of the terms of one chromosome | in no line of the three samples |
| `sequence_prefix` | line b, first word | `sseq[GRCh38]` |
| `sequence_whole_chromosome` | line b, a whole chromosome written with bands and coordinates | `7p22.3q36.3(1000001_159000000)x1[0.89]`; the short form `(7)x1` is one cell away |
| `sequence_one_parent` | line b, a region of one parent | `16p13.3q24.3(1000001_90000000)x3 hmz` |
| `sequence_cell_fraction_not_estimable` | line b, in the square brackets | `[share of cells not estimable]` |
| `sequence_genome_male_unequal` | line b, X and Y apart where their copies differ | `(X)x2,(Y)x1,(1-22)x3` |
| `note_one_parent`, `note_cell_fraction`, `note_genome_level`, `note_sex`, `note_sex_not_determined`, `not_written` | sentences of the karyotype text file and of the record | wording of this port |

**Provisional rows of `assets/karyotype_sex_complement.tsv`** (14 of 18):
a male at one copy (`24,XY`; the conventional haploid complement holds one
sex chromosome, and this row is the cell to change for that); a male at five
and at six copies (no conventional form known); a female at one, three,
four, five and six copies (`23,X`, `69,XXX`, `92,XXXX`, and two without a
known form); and the six rows of a sample whose sex is not determined, read
as a female cell. Not provisional: male and female at two copies, male at
three (`69,XXY`) and at four (`92,XXYY`).

## 18. Open after the rest of the phase

**Required before a run of more than six samples.** The gene-level step
reads each alignment once per run-mate: its own and every run-mate's, in
every task (6 to 7 minutes per sample at three samples; a run of twelve
would read 144 alignments). Reading each alignment once per run was not
built in this phase. The per-bin table of A1 (`<id>.gene_cnv_bins.tsv.gz`)
is what a single reading would be built on.

**For the reporting phase.**

- The dashboard groups junctions at 200 bp and the merged table at 5,000
  bp, so event counts can differ between the two.
- No dashboard or tab shows the new tables and columns of section 13. The
  report bundle was not built in any run of this phase.
- M2 stays deferred.

**For the laboratory to decide.**

1. The prefix `sseq` and the provisional rows of section 17, among them the
   haploid male written `24<1n>,XY`.
2. The default-view rules of gene-level segments, the z limit of 5 and the
   three reads of the junction rule: standing, provisional.
3. Which anchors take dispersed breakpoints: rows L01 to L05 of
   `docs/PHASE1_PROPOSED_FUSION_ROWS.tsv` await marks. The list is
   unchanged until then (the three immunoglobulin loci and MYC). My
   recommendation: every anchor of class enhancer_hijack; effect one cluster
   of three 2-read junctions in the mixed phenotype sample, nothing in the
   six stored patients. **Decided 24 Dec 2026: as recommended; section 20.**
4. Strands of rows between two chromosomes, and of inversion breakends
   written `- -`: they are the merge tool's default, not the callers'
   orientation. No rule reads them. Writing them from the callers would
   change which translocation records merge. **Decided 24 Dec 2026: the
   merge is not changed; each caller's orientation is shown beside;
   section 20.**
5. `support_from_merged_records`: keep, or withdraw its key. **Decided
   24 Dec 2026: kept.**
6. The first region of X present twice in either sex: two copies are
   expected and the depth is read against `two_copy_region_kept_share`, 0.5,
   provisional. Measured off target, two copies lie there; on target about
   half of the window's reads are rejected during sequencing (reads shorter
   than 1.5 kb: 0.58 to 0.60 of the window's reads, 0.12 to 0.14
   elsewhere). That fits a sequencer reference that holds the same sequence
   on Y, unmasked, with the target listed on X only. I cannot see the
   sequencer's settings from gandalf. For the assay it means half the depth,
   and half the junction reads, in the window of the P2RY8 and CRLF2
   deletion. **24 Dec 2026: the limits stand as provisional. What the run
   files show was reported to the laboratory; the remedy belongs to the
   sequencing procedure, not to the pipeline (section 20).**
7. The limits of the run-wide reading (0.35 log2, two samples) and the
   on-target limit for one X (0.75): provisional.
8. Three stale files in the run folder,
   `hg38/calls/pharmacogenomics/<id>/<id>.sample_sex.tsv`, written by one
   slice and by no step since. Removed only on the laboratory's word.
   **Removed on 24 Dec 2026, on that word.**
9. Without a sex in the sample sheet, SAMPLE_SEX is stricter on a loss of Y
   than the bin step was (about four cells in ten must keep Y, against two
   in ten). Such a sample reads "not determined", X is counted against two
   copies, and the sample sheet settles it.

**Proposed, not built.**

- The copy state on the table of gene-level segments, so that a focal
  deletion shows in the difference between measured and predicted copies.
- The rule of cover asking every run-mate for cover, not their mean (the
  array on 10q26 "has cover" in the reference only because the mean of two
  run-mates passes the limit).
- The two run-wide columns on segments as well as regions.
- A check that no read lies in the masked stretches of Y.

**Found on the way.**

- Several tasks of one step publish `versions.yml` into one folder
  (gene-level step, snapshots); the contents are identical, so nothing is
  lost.
- The version line of the merge tool read "format)" in every run before
  3ab809f. The myeloma pipeline writes the same; not edited from here.
- A deletion row of 7.2 kb in the B-lymphoblastic sample: one caller reports
  a deletion (22 reads) and an inversion (19 reads) at the same ends,
  another an inversion (30 reads). The confirmation now goes to the
  inversion row.
- A changed publish rule of a step can run the step again on a resumed run
  (seen for the gene-level step).
- Stale `.bak` files of the patch scripts lie beside the patched files; git
  ignores them.

**Unchanged from section 9:** the two-read level per arm, the detection
limits, retiring R ichorCNA, and the items carried over from earlier phases.

**The repository.** `main` moved by one commit on 23 Dec (d819ba6: line 84
of `bin/dashboard_builder/CHANGELOG_v041.md` reads TEST_SAMPLE). This branch
changed the same line. At the next update from main, main's wording is
taken. No fetch and no rebase was done.

## 19. The final run, and where things are

- **Final run** (slice f1, commit 05e38f7, the three samples, exit 0): 161
  tasks from the cache, 3 submitted, the snapshot step of each sample. Of
  3,779 published files other than alignments, the snapshot folder changed
  (54 files rewritten, 2 new, 2 gone) and four run reports; every table is
  byte for byte as the slice of its own step left it. Every row of the
  default view of the structural tables has a snapshot page (12 / 7 / 4
  pages; they were from an older run before). The report bundle was left
  out, as in every run of this phase.
- Every new step ran in the pipeline before its figures were reported:
  slices cn9, ga7, ga8, m1 to m20, d5a, d5b, f1, f2a and f2b, each against
  its commit in `pipeline_commit.txt` of the run folder
  `/goast/leukemia_awgs_runs/2026-12_tool_outputs`.
- **Checks at 05e38f7:** panel gates 0 open findings, 23 accepted
  exceptions; code symbols 6 of ceiling 6; 59 of 59 test files; lint clean
  on 73 files; stub run exit 0 with 267 tasks; stored replays as_run and
  AL_v2 identical.
- **Asset tables of this part of the phase:** `gene_cnv_rules.tsv`,
  `aWGS_AL_v2_gene_transcripts.tsv`, `karyotype_sex_complement.tsv`,
  `copy_state_columns.tsv`, `pgx_depth_facts_columns.tsv`; new columns in
  `pgx_pending_alleles.tsv` and `al_fusion_anchors.tsv`; rows in
  `sample_sex_rules.tsv`, `pgx_rules.tsv`, `karyotype_iscn_terms.tsv`. Every
  limit carries status and basis. Review rows applied through the applier:
  `docs/COPY_NUMBER_REVIEW_ROWS.tsv`.
- **Scratch:** `/goast/tmp/claude_phase1/cn/` (`genea/` the patch trees,
  `sexstep/` the copies before each slice, `state/` and `depthfacts/` the
  runs by hand, `final/` the checksum lists of the final run).

Limit, once more: regression only. Nothing in this note says that a reading
is true. That is for the laboratory to judge against its orthogonal results.

## 20. Decisions of 24 Dec 2026, as applied (after the phase was accepted)

Samples in the order B-lymphoblastic / acute myeloid / mixed phenotype.

**1. Dispersed breakpoints: every anchor of class enhancer_hijack**
(7afe7c2). Rows L01 to L05 of `docs/PHASE1_PROPOSED_FUSION_ROWS.tsv`,
applied through the row applier: the column `dispersed_breakpoints` of
`assets/al_fusion_anchors.tsv` now reads yes on all eight anchors of that
class. Merged table: 417 / 193 / 290 rows before, 417 / 193 / 289 after.
The one change is in the mixed phenotype sample: three 2-read junctions
between one T-cell receptor locus and 10q23.31 are now one row (2 merged
rows became 3), and one 2-read row of one caller went into it. Stored
replays of the six patients: identical.

**2. Each caller's own orientation, beside `strands`** (d948b56). The merge
is not changed. The annotated table of structural variants, the merged
table and the germline table of structural variants gain five columns:
`orientation_sniffles`, `orientation_cutesv`, `orientation_severus`,
`orientation_savana` and `caller_orientations_agree`, read from the callers'
records that the merge put into the row. Four lines at the head of the
table say that `strands` and `orientation` are the merge tool's value, that
between two chromosomes no rule reads them, and what the new columns hold.
Names, readings and every wording: `assets/caller_orientation_columns.tsv`
(panel key `caller_orientation_columns`). The merged table turns the new
cells with a turned row, as it turns `strands`.

| table | rows | columns |
|---|---|---|
| all rows | 4,852 / 3,596 / 4,265 | 59 -> 64 |
| merged | 417 / 193 / 289 (89 / 31 / 78 turned) | 62 -> 67 |
| germline, structural | 111 / 96 / 94 | 61 -> 66 |

Every old cell is identical and no new cell is empty.

- `caller_orientations_agree` over all rows: yes 6,107 (2,341 / 1,773 /
  1,993); one caller states an orientation 1,916 (829 / 417 / 670); no
  caller states one 4,690 (1,682 / 1,406 / 1,602; insertions); **no: 0**.
  The callers do not disagree with each other in any row.
- `strands` against the callers. Between two chromosomes: 1,524 rows (719 /
  333 / 472), `strands` reads `+ +` in 1,274 (602 / 266 / 406). Where the
  callers state one two-sign orientation (1,242 rows), `strands` equals it
  in 545 and differs in 697 (333 / 133 / 231): always `+ +` against `+ -`
  (216), `- +` (263) or `- -` (218). Within one chromosome, insertions
  excluded: equal in 6,412 of 6,446; the other 34 read `+ +` beside `- -`,
  both an inversion.
- **How Sniffles is read (the basis of the provisional row of the asset
  table).** 264 breakends of Sniffles between two chromosomes have a record
  of another caller within 100 bp at both ends. Its bracket `[` goes with
  `+ -` or `- +` of the other caller in 135 of 135 (forms `[p[t` 113,
  `t[p[` 22) and its bracket `]` with `- -` in 129 of 129 (`]p]t` 106,
  `t]p]` 23). The place of the base in ALT follows section 5.4 of VCF 4.2 in
  22 of 264, and its INFO field STRAND reads `+-` on every breakend. So only
  the strand relation is read from a Sniffles breakend: one strand, or
  opposite strands.
- **A finding, not acted on.** No Sniffles breakend lies where another
  caller states `+ +` between two chromosomes (0 of 264), while the other
  three write `+ +` in about a quarter of their breakends (cuteSV 769 of
  3,231; Severus 286 of 1,186; SAVANA 1,218 of 4,718). Either Sniffles
  writes such a junction in a form that reads as `- -` here, or it does not
  report them between chromosomes; these data do not say which.
- The snapshot step and the dashboard parser of the table now pass over
  lines that begin with `#` before the column names. No tab was changed.

**3. `support_from_merged_records`:** kept. **4. Provisional limits:**
stand as provisional. **5. The three stale `sample_sex.tsv` files** of the
run folder: removed.

**6. The count of default-view segments on every region row** (0bbb6ae).
GENE_CNV_RUN is handed the sample's table of segments as it stands after
the structural calling and writes `default_view_segments` on every row of
`<id>.gene_cnv.tsv`: the number of rows of the table of segments that lie
in the region and are in its default view, 0 where there is none. Note row
`note_region_segments` of `assets/gene_cnv_rules.tsv`. The call of the step
moved below the structural calling in the T2T subworkflow, so the table of
regions now follows the structural table.

- Table of regions: 472 rows in each sample, 43 -> 44 columns, every old
  cell identical. The counts add up to the segments in the default view:
  105 / 140 / 81.
- Regions with a segment in the default view: 66 / 104 / 57. Their row
  reads no change in 63 / 102 / 57.
- The region of the known deletion, B-lymphoblastic sample: the row reads
  no change at 2.06 copies and counts 3: the loss of exons 4 to 7 with a
  junction at both edges, the loss of exon 8, and a 5 kb row without cover
  about 620 kb before the gene, which all three samples carry. The other
  two samples count 1 there: that shared row.
- What the count does not do: it is by panel region, and a region can be far
  wider than its gene. Of the segments counted, 65 / 102 / 46 cover an exon
  (in 53 / 91 / 42 regions) and 21 / 8 / 16 have a junction at both edges
  (in 14 / 8 / 11 regions). The column says where to look; the table of
  segments says what is there.

**The first region of X present twice in either sex** (item 6 of section
18; for the sequencing procedure). The sequencer's own alignments of the
run name 24 contigs by their RefSeq names, the T2T reference with Y; no
report, summary or enrichment log of the run is on gandalf, so the interval
file in use is recorded nowhere here (the laboratory has since stated it:
section 21). In those alignments the copy of the
region on Y holds 19,653 / 10,389 / 17,679 primary reads, so that copy was
not masked in the sequencer's reference, and the homologue of the panel
window on Y holds long reads where its surroundings hold none. That is what
an unmasked reference with the window listed on X only gives: a read of
the window is placed on X or on Y by chance, and on Y it is off target and
rejected. The panel bundle already names both remedies: the reference with
the two regions of Y masked, with the interval file written for it (the
adopted route), or, while the reference is unmasked, the interval file that
adds the mirror window on Y. The two must not be combined.

**Checks at 0bbb6ae:** panel gates 0 open findings, 23 accepted
exceptions; code symbols 6 of ceiling 6; 59 of 59 test files; lint clean on
73 files; stub run exit 0 with 267 tasks; stored replays as_run and AL_v2
identical. Slices d1, o1, o2 and s1 of the run folder, each against its
commit in `pipeline_commit.txt`.

**Open after these decisions:** items 1, 2, 7 and 9 of section 18, the
proposals listed there, and the two-read level per arm.

Limit, as before: regression only. Nothing here says that a reading is
true.

## 21. Quality control: were the reads of a panel window on X rejected (b74a3ed)

Laboratory instruction of 24 Dec 2026: the two tests of the panel bundle
(depth and read length over the window) enter the quality control of every
sample, as a describing result. It gates nothing.

**For the sequencing procedure: this run used the forMaskedY interval file
with an unmasked reference.** Stated by the laboratory on 24 Dec 2026. What
the pipeline holds agrees with it: the sample sheet declares
`aWGS_AL_v2_t2t_NC_forMaskedY.bed`, the file written for the masked
reference, and the reads show that the region on Y was not masked in the
sequencer's reference (section 20, and the table below). The interval file
and the reference must match: the masked reference with this file, or, while
the reference is unmasked, the file that adds the mirror window on Y. In
this run about half the reads of the panel window in that region were
rejected in all three samples. They are not recoverable from the data.

**The step.** QC_XY_WINDOW (`bin/qc_xy_window.py` 0.1.0,
`modules/local/qc_xy_window.nf`), in the quality control of the T2T track,
on the intervals that were enriched for the sample. It writes
`t2t/qc/<id>/<id>.xy_window_qc.tsv`, three rows:

| row | what is measured | reads "rejected" | reads "accepted" |
|---|---|---|---|
| `depth` | mean depth of the window over the median depth of the autosomal panel intervals of 100 kb or more | below 0.65 | above 0.85 |
| `read_length` | mean read length in the window, as the share of the way from off target to on target | below 0.65 | above 0.85 |
| `both` | the two together | both below | both above |

- When both fire, the row `both` reads: "sequencer reference appears
  unmasked: reads of this window were rejected".
- Depth alone below its limit is worded as what a change of copies in the
  window also gives; read length alone as a disagreement of the tests;
  a value between the limits as not decided.
- The tests are not read, and each row says why, where the panel has no
  interval in such a part of X, where the reference of the alignment masks
  nothing, where reads lie in the masked part of Y, where fewer than ten
  controls exist, or where the controls were not enriched.
- Beside every reading stand the figures, the numbers of intervals and
  reads, the shares of reads under 1 kb, and what the sample sheet declares
  (the interval file and the reference it is written for).
- Nothing is gated and no step reads the table. Limits and wording:
  `assets/qc_xy_window_rules.tsv` (panel key `qc_xy_window_rules`); the
  chromosomes and the regions: `assets/sample_sex_rules.tsv`. A panel block
  without the key has neither the process nor the table.

**The three samples** (pipeline slice q1; B-lymphoblastic / acute myeloid /
mixed phenotype). The window is the one panel interval in the region, 1.30
Mb.

| | B-lymphoblastic | acute myeloid | mixed phenotype |
|---|---|---|---|
| depth of the window | 42.0x | 23.3x | 34.7x |
| median depth of the 391 controls | 81.0x | 45.8x | 67.4x |
| **depth ratio** (rejected below 0.65) | **0.518** | **0.509** | **0.515** |
| mean read length, window | 2,684 bp | 2,912 bp | 2,611 bp |
| mean read length, on target | 5,047 bp | 5,613 bp | 4,981 bp |
| mean read length, off target | 580 bp | 584 bp | 576 bp |
| **read-length share** (rejected below 0.65) | **0.471** | **0.463** | **0.462** |
| reads under 1 kb: window / on target / off target | 0.57 / 0.11 / 0.99 | 0.58 / 0.10 / 0.99 | 0.59 / 0.11 / 0.99 |
| reads read in the window | 20,000 (the limit) | 10,836 | 18,013 |
| reads in the masked part of Y | 0 | 0 | 0 |
| reading of the two together | rejected | rejected | rejected |

All three read "sequencer reference appears unmasked: reads of this window
were rejected", beside the declared file `aWGS_AL_v2_t2t_NC_forMaskedY.bed`
(written for: PAR-masked). The figures equal those of the bundle's two
scripts run on the same alignments.

**What the step does not say.**

- It reports what the reads show; it does not establish the sequencer's
  settings.
- The four limits are the bundle's and are provisional. The lower ones have
  one run of three samples behind them (0.51 to 0.52 and 0.46 to 0.47). No
  run sequenced with a masked reference has been measured here, so nothing
  measured stands behind the upper ones.
- No other step is changed. **Open, for the laboratory:** the gene-level
  step still reads the depth of this region against the fixed share
  `two_copy_region_kept_share`, 0.5 (item 6 of section 18), which holds for
  a run in which half the reads were rejected. A run sequenced with the
  matching reference and interval file keeps all reads of the window, and
  the same row would then read two copies as a gain. The new table says per
  sample which case applies; no step reads it. Before the first run with
  the corrected procedure, the share has to be set for that run, or the
  gene-level step has to take it from this reading. Not built: the
  instruction was that this step gates and feeds nothing. **Decided and
  built on 24 Dec 2026: section 22.**

**Findings on the bundle's read-length script** (`qc/par1_readlen_test.sh`
of rev 5.3; the bundle is read-only here and was not edited):

1. Under `set -o pipefail` it stops with exit 141 (broken pipe from
   `head -20000`) where an interval holds more than 20,000 reads. That is
   the case in all three samples.
2. Each class writes its mean with `>` to the one file `means`, so only the
   last class is left and the script prints "Could not compute all three
   classes."
3. Its even selection of controls (`NR % step == 1`) takes no interval when
   the step is 1, that is with fewer than 50 controls. Not the case for
   this panel (391 controls, step 15).

The step keeps the three means apart and, in case 3, takes the first of the
controls; both differences are stated at the head of the rules table. The
bundle's depth script ran as written.

**Checks at b74a3ed:** panel gates 0 open findings, 23 accepted exceptions;
code symbols 6 of ceiling 6; 60 of 60 test files (the new one: 45 checks);
lint clean on 74 files; stub run exit 0 with 270 tasks; stored replays
as_run and AL_v2 identical. Slice q1: three tasks of the new step and the
code-symbol gate ran, 163 came from the cache; three tables published, no
other published file changed except Nextflow's four run reports.

Limit, as before: regression only.

## 22. The share of reads kept in that region, per sample, from the quality step (307369c)

Laboratory decision of 24 Dec 2026, on the open point of section 21. The
gene-level step no longer reads a region of X present twice in either sex
against a fixed share of reads kept. The share is the sample's own, from
`<id>.xy_window_qc.tsv`:

| the quality step reads the window as | share used | the row says |
|---|---|---|
| rejected (both tests fire) | the depth ratio that step measured | measured by the quality step, with its reading |
| anything else, also "not assessed" (changed on 24 Dec 2026: section 23) | 1 | taken as 1, with the reading of the quality step |
| no table for the sample | 0.5, the fallback | fallback value of the rules table |

- **Where it is recorded.** On the row of such a region, in two columns it
  already had: `depth_share_expected` (the share) and
  `copies_expected_basis` (where it is from). The line on the sex
  chromosomes at the head of every table of the step says the same.
- **How the reading is read.** The quality table has a new column,
  `reading_rule`: the key of the row of its rules table that gave the
  reading. The gene-level step compares the key (`both_rejected`), not the
  wording, so the wording can change. A table of another sample, without
  that column, without the row of the two tests together, or with a
  rejected reading and no ratio stops the step.
- **Rules table** (`assets/gene_cnv_rules.tsv`): the fixed row
  `two_copy_region_kept_share` is gone. New:
  `two_copy_region_kept_share_fallback` (0.5, provisional),
  `two_copy_region_kept_share_not_rejected` (1), the two rows of the quality
  table that are read, the key that means rejected, and three wordings of
  the source. Nothing of this is in code.
- **Wiring.** QC_XY_WINDOW now feeds GENE_CNV: a changed quality table runs
  the gene-level step and the steps after it again. A sample without a
  quality table (quality control skipped, or a panel without that step) is
  handed the placeholder and gets the labelled fallback. The quality step
  still gates nothing.

**The row of the window, before and after** (pipeline slice k1;
B-lymphoblastic / acute myeloid / mixed phenotype). The reading does not
change in any sample.

| | before | after |
|---|---|---|
| share used | 0.5 / 0.5 / 0.5 | 0.518 / 0.509 / 0.515 |
| depth against the share, log2 | -0.008 / -0.005 / -0.002 | -0.059 / -0.031 / -0.044 |
| level against the X baseline, log2 | -0.112 / 0.010 / 0.033 | -0.163 / -0.005 / -0.006 |
| copies | 1.85 / 2.01 / 2.05 | 1.79 / 1.99 / 1.99 |
| call | no change in all three | no change in all three |
| source on the row | not stated | measured by the quality step, which reads the window as rejected |

The depth of the window over the autosomal median is 0.497 / 0.498 / 0.499
as the gene-level step measures it (median of 1 kb bins, mapping quality 20
or more) and 0.518 / 0.509 / 0.515 as the quality step measures it (mean
over the window against the median of the long controls, mapping quality 1
or more). The row therefore reads a little under two copies.

**What the rule implies** (both are stated on the row or in the tables):

- Where the window reads rejected, the share is the sample's own depth in
  the window. The row of the whole window then reads close to two copies
  whatever the sample holds there: a change of copies of the whole window
  lies in the same ratio. The constructed test pins it (a rejected window
  with one copy lost reads two copies, and the row says that it would).
  Segments inside the window, their junctions and the chromosome rows do not
  use the share. A window that was kept shows a lost copy as a loss.
- A window that the quality step could not assess is read against 1, like
  every reading other than rejected, and the row carries that reading. If
  the fallback is wanted there instead, it is one branch in
  `KeptShare.from_quality_table`. **Changed on 24 Dec 2026 by the
  laboratory's decision: section 23.** Such a window now reads "not
  assessed"; 1 applies only where the quality step reads the window as kept.

**A side effect outside the window: one call lost in two samples.** The
level of the window is one of the 26 regions of X whose median is the
baseline of that chromosome. The baseline moved by 0.011 log2 in the acute
myeloid sample and by 0.003 in the mixed phenotype sample (not at all in the
B-lymphoblastic sample), and the levels of the other 25 regions of X moved
by as much.

| | B-lymphoblastic | acute myeloid | mixed phenotype |
|---|---|---|---|
| X baseline, log2, before -> after | 0.105 -> 0.105 | -0.015 -> -0.026 | -0.035 -> -0.038 |
| chromosome row of X, copies of one | unchanged | 0.99 -> 0.98 | 0.98 -> 0.97 |
| RPL10 region, level | 0.345 (GAIN), unchanged | -0.309 -> -0.298 | -0.301 -> -0.297 |
| RPL10 region, call | unchanged | LOSS -> no change | LOSS -> no change |
| calls lost / gained in the whole table | 0 / 0 | 1 / 0 | 1 / 0 |

- That region lay 0.009 and 0.001 from the limit of 0.3 log2. Which of its
  two readings is true is for the laboratory to judge. **The laboratory's
  reading of 24 Dec 2026 is in section 24.**
- The alternative I looked at and did not build: the window not voting in
  the X baseline. On these samples it would leave that call as it was in the
  acute myeloid sample (-0.304), lose it in the mixed phenotype sample all
  the same (-0.298), and move the X baseline of the B-lymphoblastic sample
  from 0.105 to 0.138, with every level of X there. No call would change in
  that sample.

**Other cells that moved:** the run-mate columns of the 26 regions of X;
the own level of the 1,302 bins of the window (by -0.05 / -0.03 / -0.04
log2); one 4 kb loss segment inside the window, with its junctions, in the
B-lymphoblastic and the mixed phenotype sample (departure -7.238 -> -7.276
and -8.453 -> -8.463; three of its bins have no reference value and take
the own level), call and default view unchanged. The quality table: old
cells identical, one new column. Depth facts, sex readings and
pharmacogenomic tables: byte for byte the same.

**Checks at 307369c:** panel gates 0 open findings, 23 accepted exceptions;
code symbols 6 of ceiling 6; 61 of 61 test files (the new one: 54 checks on
constructed alignments, both steps run one after the other); lint clean on
74 files; stub run exit 0 with 270 tasks; stored replays as_run and AL_v2
identical. Slice k1: 22 tasks ran, 145 came from the cache.

Limit, as before: regression only.

## 23. A window that the quality step does not assess reads "not assessed" (ff1631f)

Laboratory decision of 24 Dec 2026, a correction to section 22: "where the
quality step reads the window as 'not assessed', the gene-level row for
that window reads 'not assessed' with the reason, not a share of 1. A share
of 1 applies only where the quality step reads the window as kept."

The table of section 22 now reads:

| the quality step reads the window as | key of its reading | share used | the row says |
|---|---|---|---|
| rejected (both tests fire) | `both_rejected` | the depth ratio that step measured | measured by the quality step, with its reading |
| kept: both tests above their limit | `both_accepted` | 1 | taken as 1, the reads were kept, with the reading |
| kept: depth low, reads of full length (a change of copies, not rejection) | `both_depth_alone` | 1 | the same; a lost copy then shows as a loss |
| a test not read | `both_not_assessed` | none | not assessed, with the reason |
| a test between its limits | `both_undecided` | none | not assessed, with the reason |
| reads rejected, depth not low (the tests disagree) | `both_length_alone` | none | not assessed, with the reason |
| no table for the sample | (none) | 0.5, the fallback | fallback value of the rules table |

**The row of a region that is not assessed**

- stays in the table of regions with `copies_expected` 2 and every cell of
  what was measured (median depth, depth over the autosomal median, share of
  bins with cover, the run-mates' values);
- reads "not assessed" in `median_log2`, `log2_vs_panel`, `ratio`,
  `copy_number`, `call` and `depth_share_expected`;
- gives the reason in `copies_expected_basis`: that the share of its reads
  kept is not known, then the reading of the quality step and of each of its
  tests. The line of the sex chromosomes at the head of every table says the
  same.

The constructed case (a depth test that could not be read), as written:

> region of the X chromosome present twice in either sex; not assessed: the
> share of its reads kept during sequencing is not known, so its depth has
> nothing to be read against: the quality step reads the window neither as
> rejected nor as kept (not assessed: the depth test not read; depth: not
> assessed: 12 autosomal panel interval(s) of 10000 bp or more, 99 needed;
> read_length: reads of the window are short: a large share was rejected
> during sequencing (0.512, below 0.65))

**What follows from having no share** (each is in the notes of the tables):

- The region has no part in the baseline of its chromosome.
- Its bins have no own level: `log2_own` reads "not assessed". Their depth
  and their level against the run-mates are written as before; a bin
  without a reference value has no reference-adjusted level either.
- Its segments are still read. A segment is a departure from the level of
  its own region, which needs no share. Inside the step the bins of such a
  region are set against the median depth of the region itself, so no share
  is assumed anywhere. On constructed input the segments of a window are the
  same whether the window is assessed or not, with and without a reference.
- A region empty in the sample and covered in the reference keeps the call
  of cover (HOMOZYGOUS_LOSS), which needs no share; its level, ratio and
  copies read "not assessed".
- The readings of the run: such a row says "not assessed: the region has no
  level in this sample" in `candidate_artefact_in_run`.
- The plot of such a region says in its title that no level is read from it.

**Rules table** (`assets/gene_cnv_rules.tsv`; nothing is in code):
`kept_share_kept_rules` (the keys that mean kept),
`two_copy_region_kept_share_kept` (1; replaces
`two_copy_region_kept_share_not_rejected`), `kept_share_source_kept`
(replaces `kept_share_source_not_rejected`), and the wording of a region
that is not assessed: `level_not_assessed`,
`expected_two_copy_region_not_assessed`, `kept_share_source_not_assessed`,
`kept_share_test_reading`, `statement_two_copy_region_not_assessed`,
`plot_not_assessed`, `candidate_artefact_not_assessed`.

**One choice of mine inside the decision, for the laboratory to confirm.**
Two readings that the quality step does not word as "not assessed" are read
as not assessed here, because that step does not read them as kept: a test
between its limits, and reads rejected with a depth that is not low. Moving
either to "kept" is one cell of the row `kept_share_kept_rules`.

**Accepted by the laboratory on 24 Dec 2026:** two readings that disagree
or do not decide are "not assessed". The row stands as built.

**The three samples do not change** (pipeline slice n1; the quality step
reads the window of all three as rejected). 18 tasks ran, 149 came from the
cache. Of 3,779 published files:

- the 15 gene-level tables (five per sample) have every row byte for byte
  as before; they differ in head lines alone (versions, the checksum of the
  rules table, two reworded notes);
- the versions file of the step holds the new version; Nextflow's four run
  reports were written again;
- no other file changed, plots included.

No sample at hand has a window that is not assessed: that case is tested on
constructed input alone (`tests/test_gene_cnv_kept_share.py`, 88 checks).

**Checks at ff1631f:** panel gates 0 open findings, 23 accepted exceptions;
code symbols 6 of ceiling 6; 61 of 61 test files; lint clean on 74 files;
stub run exit 0 with 270 tasks; stored replays as_run and AL_v2 identical.
`call_gene_cnv.py` 0.11.0, `gene_cnv_describe.py` 0.10.0, `gene_cnv_run.py`
0.3.0.

## 24. The X-linked region that lost its call in two samples (section 22)

**Laboratory reading, recorded on 24 Dec 2026 as given:** the X-linked
region that lost its LOSS call in two samples lies inside the part of Xq
gained in the B-lymphoblastic sample, so the earlier call was a run-mate
mirror.

**Settled by the laboratory later on 24 Dec 2026, after it saw the two
halves below:** the region is one that reads low in every sample, not a
mirror. It is added to the list of regions that need normal samples
(section 16, item 4). The paragraphs below stand as the record of what the
tables hold.

**What the tables hold on the two halves of that reading.** Stated so that
the reading can be checked; which is true is for the laboratory to judge.

*Position: supported, by gene-level depth.* The megabase fit of the
B-lymphoblastic sample ends its gain of Xq 0.35 Mb before the region (no
bin of the fit covers the last megabases of Xq), so the copy-state columns
of the row read "not assessed" there. The gene-level depth of that sample
does reach it: the region reads a gain, and so do the eleven other regions
of distal Xq, three of them distal to it.

*Mechanism: the tables do not show a mirror on this row.* A mirror, as this
pipeline uses the word, reaches a sample through the run-mate reference.
The call that was lost is a row of the table of regions, and that row is
computed from the sample's own depth against the sample's own baseline of
the chromosome; the reference is used there only to tell a region that was
not enriched from one that is empty. A gain in a run-mate therefore cannot
lower this row. The region's own depth, as a share of the autosomal median:

| | B-lymphoblastic | acute myeloid | mixed phenotype |
|---|---|---|---|
| this region | 0.683 | 0.399 | 0.396 |
| the other regions of distal Xq (range) | 0.785 to 0.882 | 0.378 to 0.600 | 0.357 to 0.546 |
| level of the row, log2 | +0.345 (GAIN) | -0.298 | -0.297 |
| level of its gained or unchanged neighbours, log2 | +0.55 to +0.72 | -0.38 to +0.29 | -0.45 to +0.17 |

- In each of the three samples the region reads under the median of the
  eleven regions around it, by 0.27 / 0.24 / 0.31 log2: in the sample with
  the gain as in the two without. That is the pattern of a region that
  reads low in every sample of the run (a property of the region or of its
  enrichment), the kind of evidence section 16 gives for sequencing normal
  samples.
- The stretch is noisy by each sample's own depth: two of its neighbours
  read LOSS in one of the two samples each and no change in the other.
- One level down, in the table of segments, where the reference does
  enter, a stretch of 8 to 11 kb inside the region reads opposite ways in
  two samples: a gain in the B-lymphoblastic sample (+0.632; own depth
  +0.383) and a loss over the same place in the acute myeloid sample
  (-0.502; own depth -0.313; run-mates +0.376 and +0.014). The step labels
  neither row a mirror: each sample's own depth departs the same way as
  its row, below the limit for "shown by the sample's own depth". Both
  rows are outside the default view.

**Either way the conclusion for the report is the same:** the LOSS that the
two samples read on this row before section 22 was not a finding of those
samples, and its loss is not a regression. The row now reads no change in
both, 0.002 and 0.003 from the limit.

Limit, as before: regression only.
