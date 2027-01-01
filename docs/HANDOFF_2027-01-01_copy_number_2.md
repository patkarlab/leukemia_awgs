# Copy number against the normals, second order; the basecalling beside the normals

State of 1 January 2027. The orders are `docs/copy_number_normals/WORK_2.md` and part A of `docs/normals/WORK_3.md` on `design/report-layout`. **This is regression and measurement only; which calls are true is the laboratory's to judge.**
Samples are named by their lesion, normals as N1 to N3. Every limit rests on three normals and is provisional.

**Fixed rule of the laboratory: the sequencer's BAM files in `/goast/leukemia_awgs/sequences` are never changed, and none is deleted without a proven backup.** All six samples have a proven copy on Google Drive and stay on the server as well.
Nothing was deleted. The work folder of the final run, `out_before_audit` and every `*_before_*` folder are kept.

## 1. What there is now

| Commit | What |
|---|---|
| 892f71c | part A: a gene lost in both copies enters the starting view |
| 560a720 | part B: the verdict against the normals makes the starting view of the pan-heme panel |
| bb60e2d | part C: small losses made in the reads, and called (`tools/measure_cnv_junctions.py`) |
| 47e373b | part D: `tools/normals.py add` and `version` |
| f9eae4e | the controls of the segments on one line in a full report |
| b114beb | the basecalling beside the normals: `bin/basecalling.py`, the step BASECALLING, one line in the tab Quality |

Each commit: all test files passed, four replays identical, stub run exit 0.

## 2. Part A: the rows that enter for AL_v2

No row left a view: 140 to 144 segments (acute myeloid), 81 to 97 (mixed phenotype), 105 to 106 (B-lymphoblastic); N1 116 to 118, N2 83 to 86, N3 110 to 110. Places on T2T; behind them the reads of the sample | of the two run-mates.

| Sample | Entering rows |
|---|---|
| acute myeloid | IGK 90,710,169-90,722,169 (16 \| 119, 145); IGK 90,929,169-90,935,169 (24 \| 79, 100); IGK 90,935,169-90,940,169 (9 \| 52, 75); TRG chr7 38,508,497-38,513,497 (9 \| 116, 109) |
| mixed phenotype | HLA chr6 32,352,458-32,356,458 (20 \| 39, 20); IGH chr14 100,681,762-100,685,762 (11 \| 47, 30); 14 pieces of IGK between 89,345,169 and 90,448,169 (0 to 19 \| 26 to 355) |
| B-lymphoblastic | HLA chr6 32,354,458-32,358,458 (51 \| 54, 53) |
| N1 | IGH 100,621,762-100,625,762 (18 \| 21, 75); IGH 99,869,762-99,873,762 (17 \| 95, 80) |
| N2 | DUX4L_22q 12,625,263-12,631,263 (6 \| 65, 55); DUX4/D4Z4 4q35 193,541,578-193,548,578 (0 \| 136, 89); IGK 90,249,169-90,253,169 (8 \| 32, 53) |

They lie in the receptor loci, in HLA and in the D4Z4 repeats, where healthy people and lymphoid clones lose both copies. The 60 made losses of both copies: the present method now shows the segment in 42 of 60 without a junction and 45 with one (before: 0 and 45), and
the segment or the region in 60 of 60.

**In the rebuilt final run** the same rows entered and nothing else changed: of 4,138 segments 21 changed their view, 22 more only the words that say why a row is outside. Every other table is the same, but for the run's own records. **All 16 known results hold**, each line equal to the
last reading. Steps that ran: 26, the callers and alignments came from the cache.

## 3. Part B: the starting view of N1 to N3

| Normal | Rows |
|---|---|
| N1 | DUSP22, whole gene lost, tier 1 (0.72 copies); GTF2I exons 29 to 30 lost, tier 2 |
| N2 | TNFRSF14, whole gene lost, tier 3, weak (1.32 copies); DUX4 exon 2 lost, tier 2, "no reads: both copies lost?" |
| N3 | PRKCQ exons 15 to 18 gained, tier 3, weak (2.52); CYP2D6 exon 1 with CYP2D7 exon 9 gained, tier 2 (3.99) |

Tier 3 brings 0, 1 and 1 row, so it stays for the marked genes. Behind the button "Present method only": 118, 85 and 109 segments.

Made changes in the marked genes, 60 trials in each cell of the table; in brackets those that were found by tier 3 alone ("weak").

| Change | Cells | new, with the junction | new, without | present, with | present, without |
|---|---|---|---|---|---|
| loss, one exon | 100 % | 60 | 1 (1) | 5 | 5 |
| | 50 % | 58 (17) | 1 (1) | 2 | 2 |
| | 30 % | 54 (37) | 1 (1) | 2 | 2 |
| loss, three exons | 100 % | 60 | 44 (9) | 37 | 37 |
| | 50 % | 60 (10) | 10 (4) | 16 | 14 |
| | 30 % | 56 (32) | 3 (3) | 7 | 6 |
| loss, whole gene | 100 % | 60 | 59 (3) | 58 | 56 |
| | 50 % | 59 (3) | 38 (5) | 32 | 32 |
| | 30 % | 51 (13) | 13 (7) | 16 | 15 |
| loss of both copies | 100 % | 60 | 60 | 60 | 60 |
| | 50 % | 60 | 60 (1) | 57 | 54 |
| | 30 % | 60 (1) | 40 (4) | 41 | 39 |
| gain, one exon | 100 % | 60 | 0 | 1 | 1 |
| | 50 % | 60 (19) | 0 | 0 | 0 |
| | 30 % | 55 (41) | 0 | 0 | 0 |
| gain, three exons | 100 % | 60 | 12 (7) | 21 | 21 |
| | 50 % | 60 (14) | 2 (1) | 5 | 5 |
| | 30 % | 56 (42) | 1 (1) | 1 | 1 |
| gain, whole gene | 100 % | 60 (1) | 55 (7) | 51 | 50 |
| | 50 % | 59 (10) | 29 (8) | 20 | 20 |
| | 30 % | 53 (19) | 16 (4) | 9 | 9 |
| gain by two copies | 100 % | 60 | 60 (1) | 60 | 60 |
| | 50 % | 60 | 47 (2) | 52 | 51 |
| | 30 % | 58 (1) | 27 (6) | 31 | 30 |

**Read it so:** a change of one to three exons is found by its junction, and without one it is found only where most cells carry it and three exons or more are lost.

## 4. Part C: does a caller see the junction?

180 losses cut out of the reads (ten genes, three normals, one or three exons, 100, 50 and 30 % of the cells), aligned again and called.

| | 100 % | 50 % | 30 % |
|---|---|---|---|
| one exon, found by a caller | 30 of 30 | 30 of 30 | 30 of 30 |
| three exons, found by a caller | 19 of 30 | 17 of 30 | 11 of 30 |

What decides is how many molecules cross the junction: none, 0 of 36 found; one or two, 15 of 22; three or four, 34 of 34; five or more, 88 of 88. All 122 with three molecules or more were found by at least four of the five callers. 60 places with untouched reads show none.
**So the callers miss nothing that the reads hold; a loss whose edges lie outside the enriched region has no reads over its junction.** That is the limit of the panel, not of a program.

## 5. Part D and the next normals

- One command takes a normal in, another makes the next version: the head of `tools/normals.py`. Its settings lie beside the panel (`normals/settings.tsv`), the limits in `assets/normal_admission_rules.tsv`.
- Trial with the normals there are: N3 as a fourth beside itself was refused (100.0 % of 2,805 sites alike; strangers have 41.8 and 42.5 %). N3 as the third was taken in 5.5 minutes, and the next version came in 4 minutes with the same counts. Six rows of the limits differ from the published version, three in the limit itself (Bayes factor of a method that is no longer read; gain of two to three exons 3.52 in place of 3.63; gain of a whole gene 3.59 in place of 3.88), three in the number of pieces behind it; the published version was made before the last change of the code and stays in use. Six of seven lists were equal; in the seventh
  one read differs in one of 43,913 rows.
- **The basecalling comes first** (`docs/normals/WORK_3.md`, points 1 to 3): with another model for the bases or for the modified bases the sample is not taken and nothing is run; another software version alone is taken, and said.
  **N1 to N3 and the three leukaemia samples all have the same:** `dna_r10.4.1_e8.2_400bps_hac@v5.2.0`, modified bases `5mCG_5hmCG@v2`, MinKNOW 6.10.17, in every file (96 files of each normal, 78 of each leukaemia sample). The kit, the type of the flow cell and the target file are
  **not named** in the heads; the model names the pore (R10.4.1) and the chemistry (E8.2). The table of all six lies on the server: `/goast/leukemia_awgs_runs/2026-12_heme_normals/basecalling_of_all.tsv`.
- Order of the next normals (point 9): the order said men first, since one man alone leaves X and Y unread in men. The next are probably women; then X and Y in men stay "not assessed" until there is a second man. Two at a time. The whole alignment to GRCh38 is not kept for them.
- The work folder of the final run (point 10, 412 GB) is the reserve for the last of them and goes only on the laboratory's word.
- The upload (point 11): larger chunks did not help; the speed came from taking turns by the minute, and now from the laboratory's own access. It is finished.

Part B of `docs/normals/WORK_3.md` starts when the laboratory says where the files of the new normals are.

## 6. Open points

1. The list of highlighted genes on the front page keeps its rule "a junction at both edges". So a whole gene that is lost by depth and copies (tier 1) without a junction is counted there, not named. Should it be named?
2. The second Wakhan trial (`docs/copy_number_trials/WAKHAN_TRIAL_2.md`) runs; its report will be `docs/copy_number_trials/WAKHAN_RESULT_2.md`.

## 7. Where things lie

| What | Where |
|---|---|
| the final run, rebuilt; before this order | `2026-12_final_run/out`; `out_before_cn2`, `pipeline_before_cn2` |
| the reports of N1 to N3; before | `2026-12_heme_N1` to `_N3`, `out/report_normals`; `report_normals_before_cn2` |
| the normals of the panel | `/goast/leukemia_awgs_panel/aWGS_HEME_v1_2/normals` |
| how the normals were basecalled | `basecalling.tsv` there; its path and MD5 stand in `nextflow.config` |
