# After WORK_2: two corrections, SPARSH multiome 0.7.1, two deletions, and the reports built again

State of 31 December 2026. The order is `docs/after_audit/WORK_3.md` on `design/report-layout` (d6df525). Its 11 points are done.
**This is regression and measurement only; which calls are true is the laboratory's to judge.** Samples are named by their lesion.

## 1. What changed

| Points | Commit | What |
|---|---|---|
| 1, 2 | ba55552 | "not an event" needs the reads as well as the place; a deleted drug entry inside a receptor locus has its own sentence |
| 3 to 5 | e2553db | the pin of SPARSH multiome moves to 0.7.1, with `--no_sv_screen` as a parameter that is on by default |
| | 1b89922 | three steps name the environment they run in (section 3) |

**Not an event.** The eight rows of WORK_2 stay "not an event": every read of theirs is placed and runs through in one piece on GRCh38 (17 of 17, 5 of 5, 3 of 3,
2 of 2; 13 of 13, 3 of 3, 3 of 3; 5 of 5). One read that is split there, one that has no place, or no count at all, and the tier of the dictionary stands
again with the line "The reads do not confirm this: look at them on GRCh38." Tested with a true deletion at the same place, with mixed reads and without the
fact. The tables of the copy number show the words of the place without that line, for they carry no fact of the reads.

**Receptor loci.** The loci are a table of the panel (`receptor_loci`), their intervals come from its gene model. In the B-lymphoblastic sample PRSS1 and PRSS2 now
read "Deleted in 26 molecules by 4 callers, inside the T-cell receptor beta region: probably a receptor rearrangement of the leukaemic cells, not an inherited
loss. The genotype may rest on one copy only." CYP2D6 of the acute myeloid sample keeps its sentence. State, class and result are the same.

## 2. SPARSH multiome 0.7.1

The tag v0.7.1 leads to a34157085de3150e9fe0df444768e59c75ac53dd. The clone and the weights (133 files, the bytes of 0.7.0) lie beside those of 0.7.0, in
`/goast/leukemia_awgs_refs/sparsh_multiome/`. The step itself ran again for the three samples, side by side.

| | acute myeloid | mixed phenotype | B-lymphoblastic |
|---|---|---|---|
| consensus | AML-CEBPA, 0.5779 | ALAL-BCL11B, 0.9989 | BALL-ZNF384-r, 0.9988 |
| tier | SINGLE_MODALITY_EXPRESSION | the same | the same |
| time of the step, s | 624 | 754 | 826 |

Every file was compared by value with the result of 0.7.0. What differs is the list of `docs/HANDOFF_2026-12-31_multiome_071.md`, sections 2 and 3, and nothing
else: no `structural_sv.json`, `structural_sv` "not_run", the word "rearrangement screen not run" in two places, one file fewer, times, dates, the version and
the pixels of one picture.

## 3. The resume, and a step without an environment

It ran ANNOTATE_AL_FUSIONS, AUGMENT_SV_SUPPORT, JUNCTION_EVIDENCE, MERGE_TRANSLOCATIONS, GENE_CNV_JUNCTIONS, GENE_CNV_RUN, COPY_STATE_GENE_CNV,
GERMLINE_GENE_SV, JUNCTION_CARRIERS, PGX_DEPTH_FACTS, the three steps of the read pages, JUNCTIONS_ON_HG38, SPARSH_MULTIOME, OFF_TARGET_STATUS, the checks, the
versions, REPORT_CASE and RUN_INDEX: no alignment, no caller, no other classifier. The nine annotation steps of the small variants were handed over as before.

The first try stopped at PGX_DEPTH_FACTS. This step reads an alignment and named no environment, so it ran with the Python of the shell the run was started from, and
this shell had no `pysam`. GENE_CNV_RUN and GENE_CNV_JUNCTIONS had the same gap. All three name the environment now, and `tests/test_step_environments.py` finds such
a step. The second try finished.

| Compared with the output before | Result |
|---|---|
| published tables | 441 the same byte for byte, 18 but for dates; the others differ in the words and columns above alone |
| known results | 16 of 16 hold, the same text |
| starting view | the same events in the same order; no tier changed |
| tables of the report | no row differs but the sentence of PRSS1 and PRSS2, the row of the multiome tool, and the lists of files and versions |
| checks of the run | 142 passed, none noted (before: 141 and one noted, the old files) |
| in a browser | ten tabs, no error, no request to any host |

Size of the reports: 145, 127 and 132 MB.

## 4. The deletions

- **The 223 old files** of `out/`: size and checksum agreed for all, then deleted, just before the resume (194 MB).
- **The work folder of the first timed run.** The 48 links of the finished trials were removed, only the links. Then every check held: another folder than
  the one of the final run, no file open, no link, and no result, replay, test or configuration that points into it (logs name it as text). Not
  looked into, by standing rule: two folders of others. Deleted without an error. The 12 files with a second name are there with the same size, and the six
  alignments among them open; each has one name now. **Free space: 434 GB before, 872 GB after.**
- The clone and weights of 0.7.0 and the trial folder of 0.7.1 stay until the laboratory has seen the reports.

## 5. The upload

`leukemia_reports_v9_small.zip`, 9,348,673 bytes, md5 0f4df09d67844edb828f63141985f382: eleven pictures and six tables of each sample, without a sample label. Uploaded once
to the private folder; size and checksum are the same on both sides. **The leave is used up.** The reports themselves are in
`/goast/leukemia_awgs_runs/2026-12_final_run/out/report/`; the output before is `out_before_work3`.

## 6. Next

`docs/panels/HEME_V1_2_WORK.md`, points 1 to 17: the panel aWGS_HEME v1.2.
