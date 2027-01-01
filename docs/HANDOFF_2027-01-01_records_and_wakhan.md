# Named genes without a junction, small records of the normals, second trial of Wakhan

State of 1 January 2027, evening. The orders are `docs/normals/WORK_4.md` and `docs/copy_number_trials/WAKHAN_TRIAL_2.md` on `design/report-layout`, and the message on the highlighted genes. **This is regression and measurement only; which calls are true is the
laboratory's to judge.** Samples are named by their lesion, normals as N1 to N3.

**Fixed rule of the laboratory: the sequencer's BAM files in `/goast/leukemia_awgs/sequences` are never changed, and none is deleted without a proven backup.** Nothing was deleted. The whole alignments of N1 to N3, the work folder of the final run, `out_before_audit` and every `*_before_*` folder are kept.

## 1. What there is now

| Commit | What |
|---|---|
| 85b8ca9 | a highlighted gene is named on the front page without a junction too, by `assets/report_named_genes.tsv` |
| 8146a1e | a small record stands for a normal: `bin/normal_record.py`, `tools/normals.py record`, `docs/NORMALS_RECORDS.md` |
| f7f6b39 | the pipeline reads the records, no alignment of a normal |
| this commit | `docs/copy_number_trials/WAKHAN_RESULT_2.md`, this note, a correction in the last handoff |

Each commit: all test files passed, four replays identical, stub run exit 0.

## 2. Named genes

One name enters: N1, DUSP22, loss, 0.72 copies, "by depth and allele copies, no junction seen". None for N2, N3 and the three leukaemia samples; their genes without a junction lie in receptor loci, HLA or repeat arrays or have no exon, and are counted. All 16 known results hold.

## 3. Records

- 1.67, 1.72 and 1.62 GB in place of 87, 93 and 86 GB; 3 to 5 minutes each with 40 processes. The target was 2 GB.
- From the alignments and from the records every row of every list, limit, count and of the pool is the same. N3 as a newcomer to N1 and N2, whose alignments were out of reach: the same. The tables behind the reports of N1 to N3 are the same byte for byte; their pages were not rebuilt for it.
- The final run was resumed with the records: every table of results is the same. What changed are the run's own notes of its version, and the time stamp of the packing in 192 pages of reads.
- What a record cannot answer, the life of a normal and what another server needs: `docs/NORMALS_RECORDS.md`.

## 4. Wakhan

Gates 1 and 2 met, but for chromosome 7 of the acute myeloid sample, which was left out as the order says. Gate 3 in part: the normals and the mixed phenotype sample are right with the setting chosen on them, and with the same setting the loss in 4q of the B-lymphoblastic sample is missed.
Nothing is wired in. One observation for the laboratory: 9 Mb of 4q (113.5 to 122.7 Mb on GRCh38) of the acute myeloid sample have two copies and nearly no heterozygous site, and no table of the pipeline names it. N3 has such a stretch in 1q.

## 5. Open points

1. The whole alignments of N1 to N3 (266 GB) may go when the laboratory says so; the proof of the records has passed.
2. Should the pipeline mark stretches without a second allele that are shorter than an arm, such as the 9 Mb in 4q? That needs filled-in sites or more pairs of reads for each Mb, and a list of the places where healthy people have such stretches.
3. The evened alignments (164 GB), the set of people (33 GB) and the runs (33 GB) of the trial are kept until the laboratory says so.
4. `From_Gandalf` through the laboratory's own access: Google refuses with "User rate limit exceeded"; a small made-up file is tried again every hour. The old entry stays until one file has come back equal.
5. Part B of `docs/normals/WORK_3.md` starts when the laboratory says where the files of the new normals are.

## 6. Where things lie

| What | Where |
|---|---|
| the records, their tables | `/goast/leukemia_awgs_panel/aWGS_HEME_v1_2/normals/records`, `normals_hg38_records.tsv`, `normals_t2t_records.tsv` beside it; the path and MD5 stand in `nextflow.config` |
| the final run, before the names and before the records | `2026-12_final_run/out_before_named`, `out_before_records` |
| the reports of N1 to N3 before the names | `out/report_normals_before_named` |
| the trial of Wakhan | `/goast/tmp/claude_phase1/wak2`, on the server only |
