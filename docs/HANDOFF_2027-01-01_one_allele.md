# Stretches with one allele only, and two loose ends

State of 1 January 2027, night. The order is `docs/copy_number_normals/WORK_3.md` on `design/report-layout` (42e0858), points 1 to 10, all done. **This is regression and measurement only; which calls are true is the
laboratory's to judge.** Samples are named by their lesion, normals as N1 to N3.

**Fixed rule of the laboratory: the sequencer's BAM files in `/goast/leukemia_awgs/sequences` are never changed, and none is deleted without a proven backup.** They, the work folder of the final run, `out_before_audit` and every `*_before_*` folder are in place. Wakhan is closed and not built in.

## 1. What there is now

| Commit | What |
|---|---|
| 8958e8c | `bin/one_allele.py`, the steps ONE_ALLELE_SITES and ONE_ALLELE_STRETCHES, the table, the bar, the card, `docs/ONE_ALLELE.md` |
| this commit | the measured table of `docs/ONE_ALLELE.md`, this note |

All 176 test files passed, four replays identical, stub run exit 0.

## 2. The method, in numbers

`docs/ONE_ALLELE.md` has all of it. About 2,000 sites in a million bases, none filled in. Written of every 100 stretches made in the reads of the normals:

| length | share of the cells | 4 reads | 6 reads | 7 reads |
|---|---|---|---|---|
| 3 Mb, at a marked gene | 100 % | 93 | 97 | 98 |
| 3 Mb, at a marked gene | 50 % | 85 | 93 | 89 |
| 3 Mb, at a marked gene | 30 % | 23 | 60 | 73 |
| 5 Mb | 100 % | 96 | 97 | 100 |
| 5 Mb | 50 % | 86 | 94 | 95 |
| 5 Mb | 30 % | 44 | 82 | 73 |
| 6 Mb | 100 % | 100 | 100 | 100 |
| 6 Mb | 50 % | 98 | 100 | 98 |
| 6 Mb | 30 % | 68 | 95 | 97 |
| 10 Mb | 100 % | 100 | 100 | 100 |
| 10 Mb | 50 % | 100 | 100 | 100 |
| 10 Mb | 30 % | 99 | 99 | 100 |

No normal has 8 reads at a site; 7 is the most that could be measured. The length is counted in whole readable bins, so 5 Mb read as 4.5 to 4.9 and 3 Mb as 2.7 to 2.9; the two limits stand at 4.5 and 2.7.

## 3. Every stretch of the six samples

| sample | place on GRCh38 | length | kind | cells | rest of the second allele | normals with one there | genes |
|---|---|---|---|---|---|---|---|
| B-lymphoblastic | 4q, 162.5 to 189.4 Mb | 26.9 Mb | loss of one copy, named del(4q:163-189 Mb) | 0.75 | 20 in 100, expected 19 | 0 of 3 | NAF1, not marked |
| acute myeloid | 7, all of it | 159.1 Mb | loss of one copy, named -7 | 0.89 | 10 in 100, expected 10 | 0 of 3 | 29, of them marked IKZF1 and EZH2 |
| acute myeloid | 4q, 113.2 to 122.8 Mb | 9.6 Mb | **one allele, copies not lost** | 0.99 to 1 | none (below 0.5 in 100); a stretch the tumour acquired would leave about 5 | 0 of 3 | none of the panel |
| mixed phenotype | none | | | | | | |
| N1, N2 | none | | | | | | |
| N3 | 1q, 216.1 to 228.9 Mb | 12.8 Mb | **one allele, copies not lost** | 0.99 to 1 | none | 0 of 2 | ITPKB, not marked |

- The losses are losses, the two new ones are of the new kind. The missing rest in the acute myeloid sample speaks for an inherited stretch, as in N3; it is no proof.
- No stretch holds a marked gene with a clinical variant of it, so the card of the first page names none and counts the others.
- All 16 known results hold. Against the state before, the final run has the new table and the pages of the report; no other table of results changed.

## 4. Time

In the resumed run counting took 80, 122 and 145 seconds with 16 processors, the stretches 6 seconds each. The counting runs beside the callers and nothing but its own table waits for it. All three samples need about 4,800 seconds of
processor time, 1.7 minutes of a run with 48 processors if no processor was free. A full timed run was not made for it.

## 5. Point 9: why the limits differ from version 1

Version 1 was made while ExomeDepth still proposed pieces, and its proposals in the normals were counted among the false pieces. Since 560a720 ExomeDepth does not vote and proposes nothing, and the limits come out otherwise: a whole gene gained 3.59 against 3.88, two to three exons gained 3.52 against 3.63, and the Bayes factor of ExomeDepth 0 against 14.3.
Proof: with `exome_depth_votes` on and its files given, today's program gives version 1 without one differing line. Both were right for their time; **the new values are right for the pipeline as it runs now**, and belong in version 2. In N1 to N3 no row lies between the
old and the new limit. Version 2 is made with the new normals, by `tools/normals.py version`.

## 6. Point 10: From_Gandalf

Google refused until 19:05 on 1 January ("Error 403: User rate limit exceeded"). At 20:05 the small made-up file went up through the laboratory's own login, came back equal, and was deleted. The old entry is left as it is.

## 7. The records in the archive

The three records (5 GB) went up encrypted to the archive, into `records_of_normals`. Before: 19 of 19 checksums each. After: 60 of 60 files equal (`/goast/leukemia_awgs_runs/archive_of_reads/records_cryptcheck.txt`).

## 8. What was deleted

By the laboratory's permission of 1 January 2027, and nothing else:

| What | Checks before | Freed on the disk |
|---|---|---|
| the whole alignments of N1 to N3 to T2T and GRCh38, with the copies and links of them in the folders of their runs | the records: 19 of 19 checksums each, every file read to its end; the sequencer's 288 files of the three are in place and agree in size and checksum with the archive table; no step, test, replay or link names them; `tools/normals.py version` was run with every alignment out of reach and gives the same limits, lists and stretches | 248 GB |
| the evened alignments of the Wakhan trial | no link, no open file | 196 GB together |
| its run folders, but for the result tables (607 MB, in the same place) | the tables of `WAKHAN_RESULT_2.md` made from what is kept are the same, letter for letter | |

Kept of the trial: the set of 3,202 people, the phase, the scripts, the numbers of the evening. The sequencer's files were read, and nothing else was done to them.

What no longer works: `tools/normals.py version --from-alignments`, which was for a comparison. The reports of N1 to N3 were built again, and their list of files does not name the alignments any more; **older copies of these reports (`report`,
`report_normals_before_*`) still list them, with a link that leads nowhere**. A note lies in each folder the files were in.

## 9. Open points

1. How long a stretch must be, and its weights, are measured again with the new normals (`docs/ONE_ALLELE.md`).
2. A stretch in the acute myeloid sample and one in N3, both probably inherited: nothing to do for the pipeline, for the laboratory to know.
3. Part B of `docs/normals/WORK_3.md` starts when the laboratory says where the files of the new normals are.

## 10. Where things lie

| What | Where |
|---|---|
| the sites | `/goast/leukemia_awgs_refs/one_allele/v1` |
| the marked genes of the pan-heme panel | beside its files, `aWGS_HEME_v1_2/pipeline`; path and MD5 in `conf/panels.config` |
| counts, stretches and measurement of the normals | `aWGS_HEME_v1_2/normals/one_allele_v1`; path and MD5 in `nextflow.config` |
| the final run and the reports of N1 to N3 before this | `2026-12_final_run/out_before_alone`, `out/report_normals_before_alone` |
