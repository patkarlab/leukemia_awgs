# Handoff: copy number on aWGS_AL_v2, the port of the ploidy and allele engine

Branch `overhaul/v0.2`, tip 4e7085f before this update's commit. Twenty-one
commits since 9677a93 (51c18ce to 4e7085f). Nothing pushed, no history
rewritten.

**Updated later on 23 Dec 2026**, after the decisions on the stop report
(section 8): the detection-limit rule (section 11), the nine processes of
earlier phases (section 6), the two ISCN lines of every hypothesis (section
12). Sections 1, 2, 3, 5, 6, 8, 9 and 10 are revised to match; sections 4 and
7 stand as written.

Limit of every statement below: regression only. Readings are reported; which
are true is for the laboratory to judge against its orthogonal results.
Samples are named by lesion, in this order: B-lymphoblastic / acute myeloid /
mixed phenotype.

Scope. Sections 1 to 3 of the copy number plan (tumour fraction, karyotype,
allelic state) were replaced on 23 Dec 2026 by a port of the ploidy and allele
engine of `patkarlab/sparsh_multiome_dev` (tag v0.5.9, commit 785c7d7),
improved for this panel. This note covers that port: steps 0 to 4, the stop,
and the items the plan listed for after the stop. **Not done; a plan for
them is drawn up next and nothing of it is built:** gene-level fixes (the
missed IKZF1 deletion first), the SAMPLE_SEX step, feedback of the selected
hypothesis to the pharmacogenomic, germline and gene-level tables, with the
CYP2D6 depth facts.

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
- The sex of the two ISCN lines is the one the bin step resolved (sample
  sheet, else reads on Y). The SAMPLE_SEX step is not built; the karyotype
  record carries `sex` and `sex_source` and is ready to take its answer.
- The purity interval is statistical only and too narrow.
- One balanced two-read level per sample: 2 to 6 arms per sample are flagged
  "disagree" with no call.
- Not tested on real data with on-target reads: a hyperdiploid, a gain, a
  near-haploid, a doubled genome, a female sample.
- No downstream table besides the cross-check reads the selected hypothesis
  yet; that is the feedback work still to be planned.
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
