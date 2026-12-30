# Work after the proofs of 0.7.1: known places, three facts, and the resumed run

State of 31 December 2026. The order is `docs/after_audit/WORK_2.md` on `design/report-layout` (ef5fad2), points 1 to 14. All points are done but
point 12: **nothing was deleted**, because the proof it asks for does not hold (section 6). No caller, filter, limit or starting view changed.
This is regression only; which calls are true is the laboratory's to judge.

| Commit | What |
|---|---|
| 0b27895 | the note on SPARSH multiome 0.7.1 |
| 899d41d | known places: "not an event" in place of the tier, the PAR1 inversions, 21 places from the normals |
| 5cfe9d2 | the line of the changes inside genes lists only segments that meet a gene |
| f248f0b | reads whole on GRCh38, molecules behind an allele, a deleted pharmacogenomic entry |

Samples are named by their leukaemia: B-lymphoblastic, acute myeloid, mixed phenotype. The normals are N1 to N3.

## 1. The known places and their counts in the normals

`assets/known_places_t2t.tsv`. The column `event` says yes, no or not said. Where it says no of both ends of a junction, the report shows
"not an event" in place of the tier; the tier of the dictionary stays in its own column and the row stays in the table.

Not an event: the PAR1 inversion chrX 600,927 to 1,307,341 (3 of 3 normals), the PAR1 inversion 1,307,341 to 1,655,270 (2 of 3), the PAR1 deletion
956,739 to 1,307,341 (1 of 3), the inversion chr9 3,560,193 to 4,381,289 (3 of 3). One end alone in PAR1 stays "not said".

These 21 places were found by `bin/derive_known_place_normals.py --seen-in`: junctions at both edges of a copy number segment that more than one of
the three leukaemia samples has, looked for in the three normals. The script takes no list of names. All are real losses against T2T but one, an
inversion, so all say yes, and their tier does not change. The position is the middle of the window of 400 bases.

| Place on T2T | Type | Where | Normals |
|---|---|---|---|
| chr1:2,195,007 to 2,200,348 | DEL | PRDM16 | 1 of 3 |
| chr1:2,206,675 to 2,210,837 | DEL | PRDM16 | 1 of 3 |
| chr1:2,207,337 to 2,211,822 | DEL | PRDM16 | 1 of 3 |
| chr11:47,192,908 to 47,199,008 | DEL | SPI1 | 2 of 3 |
| chr2:90,887,271 to 90,893,257 | DEL | immunoglobulin kappa | 1 of 3 |
| chr2:90,888,586 to 90,894,698 | DEL | immunoglobulin kappa | 2 of 3 |
| chr4:91,497,698 to 91,502,455 | DEL | ABCG2 | 2 of 3 |
| chr4:109,446,503 to 109,453,285 | DEL | TET2 | 2 of 3 |
| chr5:720,985 to 728,087 | DEL | BRD9 | 3 of 3 |
| chr6:31,870,628 to 31,876,994 | DEL | HLA region | 2 of 3 |
| chr6:32,364,494 to 32,370,606 | DEL | HLA region | 2 of 3 |
| chr6:32,365,651 to 32,370,695 | DEL | HLA region | 2 of 3 |
| chr6:32,365,848 to 32,372,176 | DEL | HLA region | 1 of 3 |
| chr6:32,366,495 to 32,372,182 | DEL | HLA region | 2 of 3 |
| chr6:32,366,737 to 32,372,282 | DEL | HLA region | 2 of 3 |
| chr6:32,503,185 to 32,510,526 | DEL | HLA region | 2 of 3 |
| chr6:32,503,185 to 32,510,814 | INV | HLA region | 2 of 3 |
| chr7:143,678,292 to 143,682,825 | DEL | T-cell receptor beta region | 1 of 3 |
| chrX:883,684 to 887,891 | DEL | PAR1 | 2 of 3 |
| chrX:884,480 to 890,003 | DEL | PAR1 | 1 of 3 |
| chrX:884,637 to 889,157 | DEL | PAR1 | 2 of 3 |

Two junctions had no normal and got no row: an insertion at chr6:31,177,370 and a deletion at chr6:31,837,890.

## 2. The three facts

**Reads in one piece on GRCh38** (`bin/junctions_on_hg38.py`). For each junction: of the reads that carry it on T2T, how many run through in one piece on
GRCh38. In the starting view none does:

| Event | Molecules | Reads whole on GRCh38 |
|---|---|---|
| B-lymphoblastic, t(1;9) | 74 | 0 of 82 |
| B-lymphoblastic, deletion on chr13, FLT3 to PAN3 | 13 | 0 of 14 |
| B-lymphoblastic, IKZF1 deletion | 20 | 0 of 22 |
| acute myeloid, inv(3)/t(3;3) | 40 | 0 of 43 |
| mixed phenotype, t(6;14) | 26 | 0 of 26 |

**Molecules behind the alternate reads** (`bin/allele_molecules.py`), beside every clinical variant. The two strands of one molecule count once.

| | B-lymphoblastic | acute myeloid | mixed phenotype |
|---|---|---|---|
| variants | 126 | 153 | 136 |
| fewer molecules than reads | 66 | 85 | 68 |
| the alignment holds another number of reads than the caller gave | 18 | 10 | 14 |

The variant the order took as its example (SUZ12, 12 of 87 reads) reads "12 of 87 reads, 13 molecules (13 reads found)". The alignment holds 13 such reads,
one more than the caller counted, and no two are strands of one molecule. The order's "11 molecules" is therefore not what the data give.

**A deletion of a whole pharmacogenomic entry** (`bin/pgx_depth_facts.py`) is said in the entry itself:

- acute myeloid, CYP2D6: "Deletion of the whole gene on 6 molecules, by 4 callers; the genotype is not given until the copy number is validated."
- B-lymphoblastic, PRSS1 and PRSS2: "Deletion of the whole gene on 26 molecules, by 4 callers; the result does not take it into account." The deletion
  lies inside the T-cell receptor beta region and is probably a rearrangement of the receptor. **For the laboratory to judge** (section 7).

The limits and the words of all three stand in `assets/alignment_fact_rules.tsv` and the text tables. None feeds a rule, a tier or a view.

## 3. What was checked

159 of 159 test files; the panel gate; 6 code symbols (ceiling 6); both stored replays identical; `nextflow lint`; a stub run of 354 tasks. In the
real run: 141 checks passed, none failed, one noted (section 6). Every tab of the three reports opens in a browser at two widths without error or
outside request, and the final report prints.

## 4. Before and after, in the final run

All 16 known results hold. The starting view has the same events in the same order. 447 published tables have the same bytes. In the reports 49 of 62 tables
are equal by value. The others differ by the new columns, the words of the known places, the notes on version and checksum of the pharmacogenomic
tables, and the new files in the lists.

The tier shown changed in eight rows, all outside the starting view:

| Sample | Junction | Before | Reads whole on GRCh38 |
|---|---|---|---|
| B-lymphoblastic | chr9 inversion | actionable | 17 of 17 |
| B-lymphoblastic | PAR1 inversion 600,927 to 1,307,341 | review | 5 of 5 |
| B-lymphoblastic | PAR1 inversion 1,307,341 to 1,655,270 | review | 3 of 3 |
| B-lymphoblastic | PAR1 deletion | defining | 2 of 2 |
| acute myeloid | chr9 inversion | actionable | 13 of 13 |
| acute myeloid | PAR1 inversion 600,927 to 1,307,341 | review | 3 of 3 |
| acute myeloid | PAR1 inversion 1,307,341 to 1,655,270 | review | 3 of 3 |
| mixed phenotype | PAR1 inversion 600,927 to 1,307,341 | review | 5 of 5 |

After: "not an event" in all eight. Words of a known place now stand at 19, 14 and 20 junctions and at 6, 4 and 7 changes inside genes (B-lymphoblastic,
acute myeloid, mixed phenotype).

## 5. The resume

`/goast/leukemia_awgs_runs/2026-12_final_run`, `launch_work2.sh` with `only_work2.config`; the pipeline copy is recorded at f248f0b. Exit 0, 5 min 52 s,
at most 48 processors, free space 438 GB before and 437 GB after. 181 steps came from the cache and ten from their stored results (SPARSH multiome and
nine annotation steps). **No alignment, caller or classifier ran.** These steps ran: ANNOTATE_AL_FUSIONS, AUGMENT_SV_SUPPORT, JUNCTION_EVIDENCE,
MERGE_TRANSLOCATIONS, GENE_CNV_JUNCTIONS, GENE_CNV_RUN, COPY_STATE_GENE_CNV, GERMLINE_GENE_SV, JUNCTION_CARRIERS, PGX_DEPTH_FACTS, IGV_SNAPSHOTS,
IGV_DUPLICATION_PAGES, IGV_VARIANT_PAGES, JUNCTIONS_ON_HG38, ALLELE_MOLECULES, CODE_SYMBOLS, COLLECT_VERSIONS, PIPELINE_CHECKS, REPORT_CASE, RUN_INDEX.

Two earlier starts were ended within a minute by the guard of the configuration, because the list of steps lacked the two steps of the read pages and
AUGMENT_SV_SUPPORT. Nothing wrong was published. A change in the report builder always runs the two read-page steps again; a change in
ANNOTATE_AL_FUSIONS runs AUGMENT_SV_SUPPORT and all that follows.

Copies of the state before the resume: `out_before_work2` and `pipeline_before_work2` in the same folder.

## 6. Point 12: the old files, listed and not deleted

223 files, 195 MB: 220 old read pages (75 B-lymphoblastic, 70 acute myeloid, 75 mixed phenotype) and three `t2t/qc/<sample>/versions.yml`.

| Proof asked for | Result |
|---|---|
| no report links to one of the pages | holds: each report opens only its own copies of the 27, 32 and 41 current pages |
| no table names one | **fails** |

Every one of the 223 is a row of the list of published files (`<sample>.published_files.tsv`), which the report shows as a table. The three `versions.yml` are
also named in the table of checks, as the one point noted there. No other table or report names any of them. The list names every file of the folder, so
no file could pass this proof as it is written. If the files go, the list and the reports name files that are gone until PIPELINE_CHECKS and REPORT_CASE
run again.

The list with size and checksum is `/goast/tmp/claude_phase1/w2/d12.list`. All 223 also stand with the same bytes in `out_before_work2`.

## 7. Open, for the laboratory

1. The 223 old files of section 6: delete or keep.
2. The work folder of the first timed run: 48 links of finished trials lead into it (`docs/HANDOFF_2026-12-31_multiome_071.md`, section 6).
3. The words beside PRSS1 and PRSS2, where the deletion is probably a receptor rearrangement.
4. Whether SPARSH multiome 0.7.1 is accepted. The pin stays at 0.7.0, and the trial in `/goast/tmp/claude_phase1/pin071` stays until then.
