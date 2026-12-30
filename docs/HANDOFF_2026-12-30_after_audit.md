# After the audit: molecules, places, drivers, the smaller report, and the resumed run

State of 30 December 2026. The work orders are on `design/report-layout` at e36cd03: `docs/after_audit`, `docs/leukaemia_corrections`,
`docs/smaller_report`. All their points are done. **This is regression and measurement only; which calls are true is the laboratory's to judge.**
No call, no filter and no label changed. No event left or entered the starting view. The 16 known results hold.

| Part | Commit | What it does |
|---|---|---|
| b | 96f48c3 | the two strands of a molecule count once |
| b | 66b19e1 | known places are said beside the event (`assets/known_places_t2t.tsv`) |
| b | a78c154 | consequence and description name their transcripts, a frequency its source, a deletion of an entry its molecules |
| c | f80fec9 | 39 cells of 33 rows of the fusion dictionary |
| c | 33cbd67 | a transcript of which T2T holds a part is placed by its sequence, and its drawing says what is missing |
| c | 6a4800d | genes that are read in part: the words of the panel stand wherever the gene stands |
| d | a012987 | the report carries small variants in exons and at splice sites; every row stays in its file on the server |

## 1. Molecules

A pair of consecutive reads of one pore, in opposite directions, at most 5 s apart, over the same place (half of the shorter one) is one
molecule. 103 pairs lie at junctions; 102 are less than 3 s apart. One pair, 10 s apart (mixed phenotype), stays two molecules.

Of 200 counted junctions 122 changed: 119 by one, one each by 2, 3 and 8; 113 of them fell from 2 to 1. In the starting view:

| Event | Sample | before | now |
|---|---|---|---|
| t(1;9)(p35.1;p24.3) | B-lymphoblastic | 82 | 74 |
| IKZF1 deletion | B-lymphoblastic | 22 | 20 |
| del(13)(q12.2q12.2), FLT3 to PAN3 | B-lymphoblastic | 14 | 13 |
| inv(3)(q21.3q26.2)/t(3;3) | acute myeloid | 43 | 40 |
| t(6;14)(q25;q32) | mixed phenotype | 26 | 26 |

## 2. Measurements (after_audit, part D)

**Reads that run through the break in one piece on GRCh38.** Every event of the starting view: none (0 of 82, 14, 22, 43 and 26 reads). The
PAR1 deletion of the B-lymphoblastic sample: 2 of 2. The two PAR1 inversions, seen in all three samples: every read (11 junction sets). The
inversion on chromosome 9 (RFX3, GLIS3): 17 of 17 and 13 of 13. Of the 158 junctions with reads, the 6 of the starting view read none; of the 152
others 119 read none, 30 all, 3 some. The two groups part. Proposed as a fact for every event.

**Small variants, molecules instead of reads.** 415 rows with a base change in the three clinical tables. 228 rest on fewer molecules than
reads: 125 on one less, 103 on two or more less. One row rests on one molecule alone (TNXB C>G, mixed phenotype, 2 reads).

**P2RY8 (leukaemia_corrections, 6 and 7).** Over chrX:1465478-1466558 on GRCh38 the depth is 11.0x, 7.9x and 20.6x, against 79.9x, 43.9x and
66.7x on the panel. No caller writes the missing 41.6 kb as an insertion.

## 3. The smaller report

Rows of the table "Set aside by the filter: exons and splice sites":

| | B-lymphoblastic | acute myeloid | mixed phenotype |
|---|---|---|---|
| called | 291,225 | 294,350 | 291,167 |
| kept | 27,441 | 27,991 | 28,059 |
| left out | 263,784 | 266,359 | 263,108 |
| of them common polymorphism | 239,734 | 240,801 | 237,706 |
| low impact | 16,247 | 17,765 | 17,583 |
| part of a joined variant | 7,803 | 7,793 | 7,819 |

Every row under any other Filter value is kept. A second way (`tools/check_exon_rows.py`), which reads the descriptions and terms and not
the new step, asks for 2,607 to 2,802 rows with a protein change, 2,413 to 2,607 in a coding sequence, 964 to 979 within 10 bases of
one and 1,236 to 1,270 with a splice term: **none is missing**. The rows of the stored selections are all there.

**An addition to the work order.** The order takes the exons from RefSeq. VEP also reads Ensembl transcripts. With RefSeq alone about 150 rows of
each sample within 10 bases of an exon of such a transcript would have been left out. So a row that VEP places in an exon, or at most
10 bases from one, stays too. The cost is about 10,000 rows of a sample, nearly all in exons that do not code.

Hotspots are read as the filter reads them, by gene and residue. Its rows for a whole gene are not a reason to keep a row.

Size in MB (10^6 bytes), before and now. The table of all variants and the read pages carry the difference; every other folder is as it was.

| | B-lymphoblastic | acute myeloid | mixed phenotype |
|---|---|---|---|
| whole report | 522 → 149 | 472 → 130 | 475 → 135 |
| table of the rows set aside | 334 → 41 | 336 → 41 | 309 → 39 |
| read pages of small variants | 109 → 29 | 71 → 24 | 107 → 38 |
| number of those pages | 100 → 25 | 100 → 30 | 113 → 38 |

A row outside the panel genes has a page only where ClinVar calls it pathogenic, likely pathogenic or conflicting (4, 2 and 4 rows). The
others say "no page built".

## 4. The resumed run

The final run was resumed in its own work folder from a012987: 5 min 9 s, exit 0, 48 processors, 446 GB free. **No alignment, no caller and no
classifier ran**; a guard ends every other step before its command. The outside services were answered from the cache; nothing was asked.

- Ten steps were handed over from their stored results (`storeDir`, reflink copies under `stored/` of the run): SPARSH multiome, whose
  script names the table of the panels, and the nine annotation steps of the small variants, which stage the rules table. That table has new
  rows none of the nine reads.
- PHARMACOGENOMICS ran, as point 3 of the audit order names it: the correction that takes the web marks out of the notes of the engine is in
  its script. One cell of each sample changed, that note. It was missing in the first list of steps and was added before it ran to its end.
- The first resume of the audit (its point 3) had stopped at the pages for IGV. It was not finished by itself; its effect came with this run.
- Three starts were ended by the guard within a minute, twice because the setting lacked the other name of a step that is used under two
  names, once for PHARMACOGENOMICS. Nothing of them was published wrongly: every published file was compared after the last run.

**Checked after it.** All 22 small-variant files of the calls are the same byte for byte; the three of the new step are new. The number of events
is the same (4,468, 3,404, 4,012), with the same places. `check_report` passed for the three; 138 checks passed, 0 failed in each. Every tab was
opened in a browser without an error and without a request to any host, and a final report with rows of every part was printed.

## 5. The two files

Uploaded once, as permitted, to the private folder (the owner alone); size and checksum are the same on both sides. **The leave is used up.**

- `leukemia_reports_v8.zip`, 247,249,520 bytes, md5 9d45c6ad34628102d135e476665e7a5d: the three reports with their read pages, as version 7.
- `leukemia_reports_v8_small.zip`, 3,424,080 bytes, md5 0daaf96e6001d9474cc9cad10287b863: six tables and eleven pictures of each sample. Every table and picture was
  looked at; the samples are named by their lesion.

## 6. Open, for the laboratory

1. The two PAR1 inversions (600927 to 1307341, 1307341 to 1655270 on chrX) are in all three samples and all normals. Shall their tier be reviewed?
2. "Runs through in one piece on GRCh38" as a fact for every event?
3. Molecules beside reads for small variants?
4. The pair of reads 10 s apart: one molecule or two?
5. The added rule of section 3: keep it, or RefSeq alone?
6. Seen on the way and not changed: the row of drug buttons on the tab Pharmacogenomics has no style of its own ("All42 genes"), and the word
   "Informational" breaks in the narrow list. Both stood in version 7.
7. `igv_pages/` of the run still holds the read pages of the run before beside the new ones, because nothing is deleted. No report links them.

Both work folders are kept. The new panel and the second Wakhan trial are not begun.
