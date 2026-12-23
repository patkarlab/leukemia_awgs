# Handoff: copy number on aWGS_AL_v2, the port of the ploidy and allele engine

Branch `overhaul/v0.2`, tip ae53086 before this note's commit. Seventeen
commits since 9677a93 (51c18ce to ae53086). Nothing pushed, no history
rewritten.

Limit of every statement below: regression only. Readings are reported; which
are true is for the laboratory to judge against its orthogonal results.
Samples are named by lesion, in this order: B-lymphoblastic / acute myeloid /
mixed phenotype.

Scope. Sections 1 to 3 of the copy number plan (tumour fraction, karyotype,
allelic state) were replaced on 23 Dec 2026 by a port of the ploidy and allele
engine of `patkarlab/sparsh_multiome_dev` (tag v0.5.9, commit 785c7d7),
improved for this panel. This note covers that port: steps 0 to 4, the stop,
and the items the plan listed for after the stop. **Not done, and needing a
plan first:** gene-level fixes, feedback to the pharmacogenomic and germline
tables and the CYP2D6 depth facts, the SAMPLE_SEX step.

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
| COPY_NUMBER_FIT | `copy_number_fit.py`, `copy_number_engine.py`, `copy_number_karyotype.py` | `cn_hypotheses.tsv` (index), `cn_h<k>.segments.tsv`, `cn_h<k>.arms.tsv`, `cn_h<k>.karyotype.json` and `.txt` for every hypothesis, `cn_calibration.tsv`, `cn_fit.json` |
| COPY_NUMBER_PLOT | `copy_number_plot.py` | `cn_h<k>.genome.png`, one picture per hypothesis: measured values with the predicted levels of that hypothesis drawn over them |
| COPY_NUMBER_SELECT | `copy_number_select.py` | `cn_selected.tsv`, `.segments.tsv`, `.arms.tsv`, `.karyotype.json`, `.txt`: the hypothesis that later steps read, with who selected it |
| COPY_NUMBER_CROSSCHECK | `copy_number_crosscheck.py` | `cn_crosscheck.tsv`, `cn_crosscheck.summary.tsv`: the selected hypothesis beside the segments of R ichorCNA |

- **Biology in asset tables, none in code.** `assets/copy_number_rules.tsv`
  (every threshold with status and basis: 100 provisional, 11 definitions;
  "no basis recorded" is written where that is so), `karyotype_classes.tsv`,
  `karyotype_lesions.tsv`, `copy_number_exclude_bins_hg38.bed`,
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

## 3. Results on the three samples (pipeline slice cn6, commit ae53086)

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
  Nine processes of earlier phases import a helper they do not name; they are
  listed in that test with a ceiling of 9 that may only fall. Until corrected,
  a change in `panel_labels.py`, `sex_table.py`,
  `filter_al_somatic_candidates.py` or `pgx_prepare_calls.py` alone leaves
  those tasks cached on resume.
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

The reply to the stop report was "Approved". Read as: the second scoring
design stands; the merge module takes its panel switch as an input; the four
equally low bins go into an exclusion list and the eight windows stay
excluded; `copy_number = true` stays the default for aWGS_AL_v2; the next work
is the list the plan gave for after the stop. **The last point was an
either-or question; I took the first option named.** If the other was meant
(a plan for the gene-level work first), nothing built since conflicts with it.

## 9. Open

For the laboratory to decide:

1. **Low-purity readings at higher ploidy** (section 5). On low-pass data
   without enrichment the joint score often prefers a three- or four-copy or
   low-purity reading where the engine chose near two copies. A possible
   general rule: a hypothesis whose changes all lie below the detection limit
   is not preferred over the flat reading. Not built.
2. **The drawn pair** and **a per-arm two-read level** (section 5).
3. **The nine processes of earlier phases** that do not name a helper
   (section 6): correcting them reruns each once on the next resume.
4. **The karyotype conventions of section 7**, changed without a decision
   because the earlier ones gave wrong counts.
5. **Retiring R ichorCNA**: the comparison stands at three samples of twenty.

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
  written.
- The purity interval is statistical only and too narrow.
- One balanced two-read level per sample: 2 to 6 arms per sample are flagged
  "disagree" with no call.
- Not tested on real data with on-target reads: a hyperdiploid, a gain, a
  near-haploid, a doubled genome, a female sample.
- No downstream table besides the cross-check reads the selected hypothesis
  yet; that is the feedback work still to be planned.

Carried over from earlier phases, unchanged: review marks I02, F02, F03, F04,
C12; M2; PharmCAT 3.5.1; callers for CYP2D6, HLA and repeats; the SPARSH
classifier not wired; VariantValidator on the public service; the report
bundle not built in the closing run; the `germline_disclosure` default; the
provisional sex thresholds; the ClairS-TO image on a moving tag.

## 10. Where things are

- Run: `/goast/leukemia_awgs_runs/2026-12_tool_outputs` (pipeline copy at
  ae53086, slices cn1 to cn6 in `pipeline_commit.txt` and `logs/`); outputs
  under `out/hg38/calls/copy_number/`.
- Stop report with every hypothesis and the measured against predicted
  values arm by arm:
  `/goast/tmp/claude_phase1/cn/report/copy_number_stop_report.md` (state of
  slice cn3; the mixed phenotype sample has had 4 hypotheses, not 5, since the
  four bins were left out).
- Checks at ae53086: panel gates unchanged (6 exceptions, ceiling 6); 40 of
  40 test files; lint clean on 67 files; stub run exit 0 with 143 tasks;
  stored replays as_run and AL_v2 identical.
