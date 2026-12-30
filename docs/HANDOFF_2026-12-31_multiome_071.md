# SPARSH multiome 0.7.1: the proofs, and the old work folder

State of 31 December 2026. The order is `docs/multiome_pin/PROOF_0.7.1.md` on `design/report-layout` (ef5fad2). Under test: a341570 of the
tool; compared with the tag v0.7.0 (90ce33c). **All four proofs passed. The pin of the pipeline stays at 0.7.0**; nothing was pushed or tagged
in the repository of the tool. **The old work folder was not deleted: one of the checks before it failed (section 6).**
This is regression and measurement only; which calls are true is the laboratory's to judge.

## 1. The tests: passed

| | 0.7.0 | 0.7.1 |
|---|---|---|
| tests | 548 | 557 |
| passed | 512 | 521 |
| failed | 20 | 20 |
| skipped | 16 | 16 |

The same 20 fail on both, with the same messages. No test fails on 0.7.1 that passes on 0.7.0. The nine new tests pass. The 16 skipped look
for Google Chrome under `/usr/bin`, which this server does not have.

The four tests that need the weights pass on both versions. They were found by a third run of 0.7.1 without the weights, where they fail:
`test_pipeline_prediction_step_applies_offsets_to_main_model_only_when_on`, `test_cohort_entry_point_stops_before_any_work_and_not_when_the_rule_is_given`,
`test_c4_folder_check_before_a_reuse_or_refresh`, `test_c4_cohort_entry_point_stops_before_any_work_on_a_mismatch`.

The number 20 is the one of the machine without weights, but not the same 20. Two tests fail here only because the weights are there, on both versions:
`test_demo_fixture_default_unchanged_and_option_on_changes_only_downstream` (more output files than its stored list) and
`test_b3_four_routes_identical_with_nondefault_signature_norms` (another file name of the norms). They are for the tool's own session.

## 2. The three leukaemia samples: passed

| Compared | What differs |
|---|---|
| 0.7.0 with the published result | times and dates; the pixels of one picture (ALLCatchR2, T-ALL map), whose table of coordinates is equal |
| 0.7.1 without the switch with 0.7.0 | the same, with the version and the code of the page |
| 0.7.1 with the switch | what the order expects, and the four points below |

With the switch there is no `structural_sv.json`; `structural_sv` says `not_run`, `--no_sv_screen`; `outputs.structural_sv_json` is empty. Not in the
list of the order, and harmless:

1. `cohort_summary.tsv`: the cell `SV_Call` says "rearrangement screen not run"; it was empty.
2. The page of the batch carries the same in its fields for the fusion (`fusion_status`, `fusion_findings`).
3. `server_paths.tsv` lists one file fewer (71 instead of 72), so the status row of the pipeline counts one fewer.
4. The picture named above, and the date where a run passed midnight.

Class, probability, expression, signatures, markers, hot spot reads, marrow populations with their intervals, marrow panel and outside classifiers
are the same by value.

**No consensus and no tier changed.** The same in the published result and in all three runs:

| Sample | consensus call | confidence | tier |
|---|---|---|---|
| acute myeloid | AML-CEBPA | 0.5779 | SINGLE_MODALITY_EXPRESSION |
| mixed phenotype | ALAL-BCL11B | 0.9989 | SINGLE_MODALITY_EXPRESSION |
| B-lymphoblastic | BALL-ZNF384-r | 0.9988 | SINGLE_MODALITY_EXPRESSION |

The tool's screen found no fusion in any of the three, so no tier rested on one. These samples cannot show what the switch does to a tier that does.

## 3. What the report takes from the fields that go away

Nothing would stop the builder, and nothing would say that no rearrangement was found.

| Place | What it reads | With the switch |
|---|---|---|
| `modules/local/sparsh_multiome.nf`, the status row | call, confidence and `concordance_tier` | the word of the tier can fall in a sample whose tier rests on the tool's fusion |
| the page of the tool, embedded in the tab | its own fusion part | it says "rearrangement screen not run" |
| the status row, number of files | the list of files | one fewer |
| `bin/tool_pictures.py` | `figures.json` | no change |

When the pin moves: the switch in the command of the module and in its text of options, the pin row, the version prefixes and line references of
`assets/addon_column_descriptions.tsv`. Nothing of this is changed yet.

## 4. A routine low-pass sample: passed

An acute myeloid leukaemia with an inversion of chromosome 16. The fusion is the same in the earlier run, in 0.7.0 and in 0.7.1:

| | |
|---|---|
| Fusion | CBFB::MYH11, chr16:67,125,070 to chr16:15,815,192 |
| Reads | 3 concordant of 5 that qualify |
| Consensus | AML-CBFB::MYH11, 0.9998, CONCORDANT |

The tier rests on the fusion: without it the rule gives SINGLE_MODALITY_EXPRESSION. All 49 files are the same by value but for times and the code of the page.

## 5. The times: passed

Seconds, as 0.7.0 / 0.7.1 / 0.7.1 with the switch. One run at a time; no other work of ours beside it, and never more than one processor of others.

| | acute myeloid | mixed phenotype | B-lymphoblastic | routine (0.7.0 / 0.7.1) |
|---|---|---|---|---|
| extraction, both inputs | 131 / 127 / 127 | 162 / 158 / 159 | 184 / 183 / 183 | 75 / 72 |
| expression | 3 / 4 / 4 | 3 / 4 / 4 | 4 / 4 / 4 | not taken |
| rearrangement screen, with hot spots | 167 / 168 / 0 | 275 / 272 / 0 | 331 / 332 / 0 | 121 / 121 |
| marrow population view | 186 / 191 / 197 | 223 / 225 / 223 | 253 / 254 / 255 | 172 / 179 |
| marrow panel | 170 / 171 / 172 | 279 / 278 / 277 | 347 / 341 / 341 | 147 / 149 |
| both marrow steps | 356 / 191 / 197 | 501 / 278 / 277 | 600 / 341 / 341 | 318 / 179 |
| outside classifiers | 117 / 119 / 121 | 118 / 118 / 120 | 123 / 122 / 122 | none |
| pages | 8 / 7 / 7 | 11 / 12 / 12 | 11 / 13 / 14 | not taken |
| **whole** | **818 / 652 / 492** | **1103 / 876 / 604** | **1287 / 1032 / 696** | **678 / 541** |
| highest memory, GB | 7.5 / 8.2 | 7.8 / 9.5 | 9.8 / 11.2 | 6.9 / 6.9 |

| Saved, seconds | acute myeloid | mixed phenotype | B-lymphoblastic | routine |
|---|---|---|---|---|
| side by side | 166 | 227 | 255 | 137 |
| the switch | 160 | 272 | 336 | |
| both | 326 | 499 | 591 | |

The label of the step gives 32 GB and still holds it. The routine sample also has copy number and alleles, 136 / 140 seconds.

The clones, the runs and the scripts of the trial are in `/goast/tmp/claude_phase1/pin071` and stay until the laboratory has accepted 0.7.1.

## 6. The work folder of the first timed run: not deleted

`/goast/leukemia_awgs_runs/2026-12_timed_run/work`, 691 GB by `du` (the order said about 554 GB); 253 GB of that is in 12 files that are
also published under a second name, so its deletion would free about 438 GB.

| Check | Result |
|---|---|
| not the work folder of the final timed run | holds: another path, another inode |
| no process has a file open in it | holds for every process this user can see |
| no published result, stored replay, test or configuration points into it | holds; logs and the trace of its own run name it as text |
| no link points into it | **fails: 48 symbolic links** |

The 48 links are inputs of finished trials of this session: `/goast/tmp/claude_phase1/r5/c` (18), `/goast/tmp/claude_phase1/speed/g3` (12) and
`/goast/tmp/claude_phase1/speed/gene` (18). Nothing needs them any more, but the order says to delete nothing if a check fails. The laboratory decides.
Free space before and after: 440 GB.
