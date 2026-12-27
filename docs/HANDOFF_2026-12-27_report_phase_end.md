# Closing handoff of the report phase, 27 Dec 2026

**The state and the open points have moved on: read `docs/HANDOFF_2026-12-27_report_layout.md` first.**
Section 2 here, the known results that must hold, stays in force.

Written for a reader who has only this repository and the disks of the server (gandalf, user hemat).
It closes the phase that `docs/HANDOFF_2026-12-27_report_phase.md` left at Stop 4 (called "the Stop 4
note" here). **Read both.** Of the Stop 4 note these stay in force and are not repeated: section 2
(standing rules, in full), section 3 (decisions since 24 Dec), section 4 (working procedure) and
section 5 (paths). This file replaces its sections 1, 6, 7 and 8.

Samples are never named. They are called by lesion, always in this order: **B-lymphoblastic / acute
myeloid / mixed phenotype**. A triple "a / b / c" is in that order.

Limit of everything reported here: **regression only**. Result sets on the server are replayed before
and after each change and every call gained or lost is reported. Which calls are true is for the user
to judge. No validation sample sheet was asked for.

## 1. State

- Branch `overhaul/v0.2`. Origin holds the commit that adds this file; the code before it is 0de1f74.
  `main` on origin is untouched at d819ba6.
- At 0de1f74: 108 of 108 test files pass, lint 96 files without error, stub run 325 tasks, both stored
  replays identical to the commit before, panel gates 0 open findings (23 accepted exceptions), code
  symbols 6 hits against a ceiling of 6.
- Items 1 to 19, 21 and 22 of the reply to Stop 4 are done. **Item 20 is not: it waits for the user**
  (section 5).

| Items | Delivered | Commit |
|---|---|---|
| 2 | The row for the variant pages moved to `assets/small_variant_rules.tsv` | 4b98019 |
| 9 | Fact column `exact_allele_not_common`, the population of VEP's maximum, a Show button on the all-rows tab | 400617b |
| 4, 6, 7, 8 | "Clear all triage"; the clinical tab starts on panel; short introductions; cards fill the window | 3d40142 |
| 11 | Predicted allele fraction of a variant of the leukaemia, on one copy and on every copy of the major allele | 8d40c9e |
| 12 | Run-mate fact columns on the stretch and arm tables (new step `COPY_NUMBER_RUN_MATES`) | f5477a9 |
| 19 | The path of one caller and the old collecting step are retired for a panel with `case_report` | 1e05577 |
| 13 to 16 | Overview, Quality control, IGV, Files, the page of the run (new steps `PIPELINE_CHECKS`, `SAMPLE_SHEET_ROW`, `RUN_INDEX`) | c65f4fd |
| 17, 18 | The complete final report, as wide as a printed A4 page; nothing enters it by itself | c6589cc |
| 22 | Print style, the example and its pictures; this file | 0de1f74 and this commit |

Items 1, 3 and 5 confirmed what was built. Item 10 was a trial (section 4).

How the parts of Part D hang together: every step that reports a version sends it to a topic;
`COLLECT_VERSIONS` writes the table when all of them have ended; `PIPELINE_CHECKS` then reads the
output folder against `assets/report_inputs.tsv`; `REPORT_CASE` builds the report; `RUN_INDEX` writes
`out/report/index.html`. A step after `COLLECT_VERSIONS` must not send to the topic, or it waits for
itself (`tests/test_collect_versions.py` holds the list).

## 2. Known results that must hold

Read from the three built reports of slice u1 with
`/goast/leukemia_awgs_refs/handoff_report_phase_end/scripts/known_reports.py`. If one leaves the
starting view or leaves PASS, stop and show it before going on.

| Sample | Result | Read in the report |
|---|---|---|
| B-lymphoblastic | IKZF1 deletion with its junction | starting view of Rearrangements: 22 molecules, 4 callers, nanomonsv confirmed; gene-level: segments of loss with a junction at both edges |
| B-lymphoblastic | ZNF362 junction of the t(1;9) | starting view, named, 82 molecules, 4 callers |
| B-lymphoblastic | ZNF384-rearranged B-ALL | both classifiers |
| acute myeloid | MECOM rearrangement | starting view, named inv(3)/t(3;3), first; 43 molecules, 3 callers |
| acute myeloid | Monosomy 7 | chosen hypothesis, both ISCN lines |
| acute myeloid | NRAS p.Gln61His; PAX5 p.Ile289Phe; FLT3 p.Ala352Pro; KDM6B p.Ser271Gly; SETBP1 p.Glu1403Asp | PASS, on panel, 3 callers each; 18 of 46, 23 of 41, 21 of 46, 11 of 29, 28 of 52 alternate reads |
| mixed phenotype | BCL11B rearrangement | starting view, named t(6;14), 26 molecules, 4 callers; both classifiers |
| mixed phenotype | Eleven FISH-negative lesions | none: no such event in the starting view, chosen hypothesis 46,XY, no changed TP53 segment |
| mixed phenotype | FLT3 p.Asp835Glu; WT1 p.Thr382ArgfsTer9 | PASS, on panel; 3 callers, 14 of 41; one caller, 14 of 59 |

All hold. The starting view of Rearrangements holds 3 / 1 / 1 events; the third of the B-lymphoblastic
sample is the deletion of row A13, still at review.

### Slice u1, the run they were read from

The three samples at c6589cc, resumed on the work directory of the earlier runs, so the alignments and
the callers came from the cache: 135 tasks, 16 minutes, exit 0. The commits after it change the print
style, pictures and documents only.

- Pipeline checks: 125 of 125 passed in each case. One note per case: 6 files of earlier versions of
  the pipeline lie in this old output folder.
- Each report: 54 tables, none "not run", its own check passed, 127 / 117 / 125 linked pages. Every
  one of the 1,459 / 1,455 / 1,446 listed files opens by its link. No file of the reports, the
  service caches or the run's records holds a credential.
- Against the run at eef84b5, 40 tables changed: columns added, note lines, the moved rule row,
  counters of the service cache. Every other cell is the same.
- With up to 300 rows of every table included, no section of the three final reports is wider than
  A4 less its margins.

## 3. Item 9: rows labelled common by VEP's maximum whose exact allele is not

Impact MODERATE or HIGH and on panel. No row is HIGH. No conclusion is drawn. All such rows, on panel
or off, of any impact: 869 / 812 / 880; MODERATE 8 / 4 / 6.

| Sample | Gene, change | Callers | Alternate reads of depth | VEP's maximum, population | Exact allele in gnomAD v4.1: highest population; overall genomes / exomes |
|---|---|---|---|---|---|
| B-lymphoblastic | POT1 p.Gln341Arg | 3 | 45 of 91 | 0.0194, SAS | 0.00954; 0.000309 / 0.000467 |
| acute myeloid | CTC1 p.Pro599Ser | 3 | 23 of 47 | 0.0169, EAS | 0.00926; 0.000505 / 0.000211 |
| mixed phenotype | LAMA2 p.Thr2895Ser | 3 | 33 of 73 | 0.0123, SAS | 0.00581; 0.000190 / 0.000248 |

SAS and EAS are VEP's names for the 1000 Genomes groups.

## 4. Item 10: the multiome tool's outside classifiers, one trial

B-lymphoblastic sample, tool 0.6.5, its own option `--run_r_classifiers`. Nothing changed by default.

- **To install:** an R 4.4 environment made with the tool's own installer; the one made for the trial
  is `/goast/leukemia_awgs_refs/envs/multiome_outside_trial`, 2.7 GB, about six and a half minutes.
  AMLmapR, ALLCatchR2 and MD-ALL work in it. ClinAML does not run: its model weights (OEZ007857 of
  BioSino NODE) are not on the server. BALL6 needs an environment and models of its own and is hidden
  by the tool, "not verified against the authors' program"; not tried. `SPARSH_RSCRIPT_BIN` must
  name the Rscript, or the tool writes a file into its own folder.
- **Time:** the step took 1,231 s with them and 1,096 s without: 135 s more.
- **What the tool's page then shows,** none of it without the option: a row ALLCatchR2 Lineage; a row
  ALLCatchR2 B-ALL with its score picture; a row MD-ALL with two pictures (map; tiles and drivers).
  The page grows from 0.9 to 3.5 MB. For this sample all three rows name the class both methylation
  classifiers name.
- **Written but not on the page of this sample:** the AMLmapR result and picture, the T-ALL result and
  two pictures. The page chooses by lineage. No myeloid and no mixed sample was tried.
- The pinned clone is unchanged. **The user decides whether to switch it on.**

## 5. Item 20 waits for a decision

One run from the sequencer files keeps about 554 GB in its work directory until it ends, measured on
the tasks of the last run: merged sequencer reads 212 GB, alignments 236 GB, pileups for the
classifiers 98 GB, the rest 8 GB. That is above the limit of 300 GB, and above what is free (about
500 GB). It was not started, so there is no total wall time, no list of the ten slowest steps and no
waiting time.

What would make it possible: the word of the user for about 560 GB, and room for it. The work
directory of the earlier runs, `/goast/leukemia_awgs_runs/2026-12_rerun_phase1/work`, holds 914 GB. The
published results do not need it, but a resumed run does: once it is gone, the alignments are made
again. **It must not be deleted without the user's word.** The published alignments in `out/` are
hard links to files in it and survive its deletion.

The known results of section 2 were to be read after this run (item 21). They were read after slice u1
in its place, and are to be read again when the timed run has been made.

## 6. Open points

### For the user to decide

1. Item 20: the disk (section 5).
2. Item 10: whether the outside classifiers are switched on, and whether ClinAML's weights are to be
   fetched.
3. Whether the final report should have a field in which the reader writes an interpretation beside a
   finding. Both models have one under a copy number plot, the myeloma report also beside a
   rearrangement. It was not asked for and is not built.
4. Whether a finding outside the variant tabs should also be excludable with a reason. Built: a box on
   every row of every table includes it or not; the exclusion with a reason, as in nf-core-tspipe, is
   on the variant tabs.

### Proposed rows, none applied (item 5)

`docs/SMALL_VARIANT_PROPOSED_HOTSPOT_ROWS.tsv` (gene-level and lymphoid hotspot rows),
`docs/PHASE1_PROPOSED_FUSION_ROWS.tsv`, `docs/COPY_NUMBER_REVIEW_ROWS.tsv` (rows without a mark), row
A13 at review, and the blacklist builder `tools/blacklist_rows_from_normals.py`, which is not run.
Requests to the maintainer of the multiome tool: `docs/SPARSH_INTERFACE_REQUESTS.md`, request 15 open.

### Provisional values

- Small variants: alternate-read floor 2, caller floor 1, read-count margin 5, joining rules (2 reads,
  share 0.9), flank of the variant pages 50 bp.
- Copy number: the limits of `docs/HANDOFF_2026-12-23_copy_number.md`, and since item 12
  `run_mate_one_parent_min_covered` 0.5 (a run-mate counts when half of the region is of one parent
  in it too). It feeds no rule.
- `germline_disclosure` keeps its default until the user decides.

### Things to know

- **D11, the rescue at a locus with a copy in the reference:** the cause is a copy of the locus in the
  reference itself, on which part of the reads is placed. Masking the copy would cure it and would
  change every alignment, so it is not done. In the mixed phenotype sample about half of the reads of
  one such locus lie on its copy on 21p; the rescue wrote no row.
- **Evidence for normal samples:** `docs/HANDOFF_2026-12-23_copy_number.md`, section 16, with its four
  items: the mirror effect of a two-sample reference, six regions that read a loss in every sample,
  no baseline for the CYP2D6 depth, a region of distal Xq that reads low in every sample. New in this
  phase: the run-mate columns of item 12 compare with two run-mates only, so a region of one parent
  that they do not share says little; and the blacklist rows all come from another assay.
- **Differences from nf-core-tspipe:** section 5 of `docs/TSPIPE_DEFECTS_FOUND.md`, now with those of
  the final report. **Differences from the myeloma report:** the final report prints in the order of
  the tabs, not of the clicks; it states the sample, the chosen hypothesis, the filters in force and
  the versions; it has no interpretation field and no "Copy as TSV"; it is cut to A4. The Overview
  has no cards of tumour fraction or of clinical variants as findings: it states what its tabs hold
  and links there. The pipeline checks are read against the table of the kinds of file, not a list
  of their own, and the page of the run holds links, not a pooled table.
- The list of files names files that no kind describes. In the folder of the validation run they are
  left from earlier versions of the pipeline; a new output folder has none.
- The Overview's "Rows of each tab" counts the first table of a tab; the others stand under the
  pointer.
- The user's note that the page of an opened variant should stand beside the list follows the user's
  words; nf-core-tspipe itself opens a row inside its card.

## 7. Slips in this part

None reached a file, a log or a commit.

| Slip | Habit |
|---|---|
| My push script twice refused a clean commit: it read a line of counts as a finding | A check of a scan reads numbers from the lines it knows, and is tried on a clean and on a dirty case |
| Two messages of a new test were worded like a description of a patient; the gate on names in code stopped the stub run | Word a test by what it holds ("one sample", "the second one") |
| A step's helper script named with a comma after it was not seen by Nextflow, so a change to it would not have run the step again | In a script block a helper's name stands as a word of its own |
| A loop of pictures was run with a relative path and failed four times over | Try a loop on its first item |
| The disk of item 20 was measured only when its turn came, though the limit was known from the start | Measure what an item needs when the plan is made |

## 8. Kept outside the repository

`/goast/leukemia_awgs_refs/handoff_report_phase_end/`: `notes/` (the list of item 9, the trial of item 10,
the disk of item 20, the known results, the checksums after slice u1), `scripts/` (`known_reports.py`, `rebuild_real.py`, the width
measurement, the checks before a commit and the push), `procedure/`. Nothing from it is committed: some
files hold results of patients by lesion.

The scratch of this part is `/goast/tmp/claude_phase1/partd/`. The report of a case can be built again
in scratch from a run's output folder with `rebuild_real.py`, without touching the run.
