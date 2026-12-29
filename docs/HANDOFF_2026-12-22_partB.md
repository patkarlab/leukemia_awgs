# HANDOFF — 2026-12-22 (Part B: structural variant callers and filterable output) → tool outputs

Part B is done. Branch `overhaul/v0.2`; nothing pushed; `main` untouched. Structural variant work stops here by the laboratory's instruction. Next: the outputs of the other tools on the same three samples (copy number, small variants somatic and germline, pharmacogenomics), plan first.

**Limit of every test.** Validation against orthogonal results is the laboratory head's. My test is regression only: stored result sets replayed before and after each change, and one pipeline run of the three December samples. Whether a call is true is for the laboratory to judge.

## What changed

| Commit | Change |
|---|---|
| c6096f8 | B1. Breakend mates collapsed before the SURVIVOR merge, on panels that ask for it |
| 1d9d733 | B2. nanomonsv as a confirmation layer; three columns; gates nothing |
| 563d9c2 | B3. SAVANA as the fourth caller of the merge |
| 5b81510 | B3b. Evidence describes, the reader filters: no support floor; `reportable` depends on name, anchor, tier and exclusion list only; `evidence` is a description; `default_view` marks 3 molecules and more than 1 of Sniffles, cuteSV, Severus |
| 5994a17 | C07. PTK2B anchor, scoped to panels of scope ANY so legacy ALL is untouched |
| b52158e | B4. `compare_sv_callers.py` for the leukaemia anchors |
| 8645045 | B5. Excluded junctions written to `<id>.excluded_junctions.tsv` |
| 52b3b72 | B6. Rearrangements tab; translocations tab shows `default_view` rows and points to it |
| 71f7f00 | B7. `check_report_interactive.py`: every filter of the tab must act |
| 042ec42 | `tools/apply_review_rows.py`, one applier for accepted review rows |
| dfb49fd | Review row I01 applied by it: ZNF362 with SMARCA2, tier emerging, name inferred |
| 6862a7c | 22 one-off patch scripts deleted, 35 moved to `tools/patches/` with `patchlib.py`; the evidence step renamed `describe_junction_evidence.py` |
| 7157ae2 | Dispersed-breakpoint anchors moved from code to `assets/dispersed_breakpoint_anchors.tsv`; case wording removed from comments |
| cada405 | Gate `check_code_symbols.py` (CODE_SYMBOLS in PANEL_GATE); titration script and table moved to `/goast/leukemia_awgs_regression/titration/` |

## Working rules set on 22 Dec 2026

- No gene-specific or case-specific file. Every rule and every file applies to all cases.
- Edits to asset tables go through `tools/apply_review_rows.py` (review table machine columns, mark `accept`) and the gates. Patch scripts are for code and live in `tools/patches/`. Nothing in `bin/` is a patch script or a maintainer's tool.
- The code-symbol gate fails on a panel gene symbol in code, and on a sample label or case description in code, comments or tests. Its exception table (`assets/code_symbol_exceptions.tsv`, keyed by file and symbol) has 26 entries; the ceiling may only go down.
- No hard evidence rule. The support values are the dashboard's default view only.

## The run

`/goast/leukemia_awgs_runs/2026-12_partB`, pipeline at cada405, status SUCCESS, 1 h 54 min. It resumed on the work directory of the phase 1 rerun: alignments, read merges and the three earlier callers came from the cache; nanomonsv, SAVANA, the merge, annotation, evidence, snapshots, the hg38 steps and the report ran. /goast free space after the run: 560 GB.

Against the phase 1 output (`bin/compare.sh`): the T2T fusion tables differ as intended (four-caller merge, mate collapse, no floor). hg38: Clair3 and the filtered variant tables are identical; ichorCNA segments differ only beyond the third decimal of the log ratio, with the same calls.

## Three known cases, from the run

| Case | Expected | Call at the default view | Molecules | Callers | nanomonsv |
|---|---|---|---|---|---|
| Acute myeloid | MECOM rearrangement (FISH) | inv(3)(q21.3q26.2)/t(3;3), defining, ++ | 43 | Sniffles, Severus, SAVANA | yes |
| Mixed phenotype | BCL11B rearrangement | t(6;14)(q25;q32), "defining?", both junctions | 26 | all four | yes |
| B-lymphoblastic | IKZF1 deletion (FISH) | IKZF1-del, 50.7 kb, +- | 25 | all four | yes |
| B-lymphoblastic | ZNF384 rearrangement expected | t(1;9)(p35.1;p24.3), ZNF362 with SMARCA2, emerging, three junction rows | 82 | all four | yes |
| B-lymphoblastic | not expected | del(13)(q12.2q12.2), FLT3 to PAN3, emerging; "del(17)(q21.31q21.31) is not called in this sample: tier stays emerging" | 14 | Sniffles, Severus, SAVANA | yes |

| Case | Table rows | Reportable rows (junctions) | Default view rows (junctions) | Excluded rows | IGV events (pages) |
|---|---|---|---|---|---|
| Acute myeloid | 4244 | 53 (49) | 1 (1) | 151 | 7 (14) |
| Mixed phenotype | 4983 | 69 (66) | 2 (2) | 255 | 4 (8) |
| B-lymphoblastic | 5746 | 153 (140) | 5 (4) | 244 | 12 (24) |

Mixed phenotype, the genes of the FISH-negative rearrangements: 0 rows at the default view. Not shown at the default view, shown when the filter is lowered: 16 reportable rows in 15 junctions (MECOM window 14, BCR 2), none above 3 molecules.

## Columns of `<id>.leukemia_annotated.tsv` for the reporting phase

Present on every row: chromosome and one position per breakend, type, `strands`, name, tier, callers of the row and of the junction, nanomonsv status, `sv_id`. `support_reads` is empty where no caller gives a count; `support_molecules` is counted on reportable rows only.

Missing: a start and an end per breakend (the table has one position; the callers' confidence intervals are not carried); a size column (it can be computed for calls within a chromosome; an insertion's length is not carried); the IGV snapshot file name (the files are `<sv_id>.A.html` and `<sv_id>.B.html`, and a manifest sits beside them, but the table has no column for it).

## Open

- Named junctions in or within 100 kb of their gene are not yet shown at the default view whatever their support (deferred to the reporting phase). The P2RY8::CRLF2 case is the example: in the stored replay 32 named or lesion rows that the old exemption reported are reportable but outside the default view.
- `bin/filter_al_somatic_candidates.py` does not split a panel label at commas, so a gene in a comma-joined interval of aWGS_AL_v2 counts as off panel and its variants leave the somatic table (110 symbols hidden; a known codon 61 variant of the acute myeloid case and a ClinVar-pathogenic kinase-domain variant of the mixed phenotype case among them). First commit of the next phase.
- 16 gate exceptions of class asset_biology (legacy panel builder, copy-number gallery, dashboard labels tied to one gene's caller): first item of the next phase's plan. 10 of class display_text.
- ClairS-TO publishes nothing into `hg38/calls/clairs_to`; ichorCNA reports tumour fraction 0 on all three samples while calling the chromosome 7 loss of the acute myeloid case. Both for the next phase.
- PTK2B is scoped by disease ANY; the alternative lets the anchor fire on 31 stored legacy ALL rows.
- The Include column for the Reporting tab is not ported. The B7 check evaluates the page's filter specification, because gandalf has no browser.
- `merge_translocations.py` reads `--event-max-spread` but does not pass it on; the default is always used. Found while moving its gene list to a table; not changed.
- Review rows still open: I02, F02, F03, F04, and C12 (held). NTRK1, NTRK2, ROS1 are anchors without a gene-model entry.
- A changelog of the dashboard builder carried a string of the form of an accession number; removed at the tip, still in history. The laboratory head decides on the public repository.
- Copy number and the NRAS variant of the known cases are checks for the next phase.
