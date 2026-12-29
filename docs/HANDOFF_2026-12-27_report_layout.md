# Closing handoff of the new report layout and the timed run, 27 Dec 2026

Written for a reader who has only this repository and the disks of the server (gandalf, user hemat).
It closes the message of 27 Dec 2026 on quality control, the timed run and the new layout. The rules,
the user's decisions, the working procedure and the paths are in
`docs/HANDOFF_2026-12-27_report_phase.md`, sections 2 to 5, and stay in force. Of
`docs/HANDOFF_2026-12-27_report_phase_end.md` section 2 (the known results that must hold), section 3
and the provisional values of section 6 stay valid; its sections 1, 4 and 5 and the first four open
points are replaced by this file.

Samples are never named. The order is always **B-lymphoblastic / acute myeloid / mixed phenotype**.

Limit of everything reported here: **regression only**. Which calls are true is for the user to judge.
No validation sample sheet was asked for.

## 1. State

- Branch `overhaul/v0.2`. Origin holds the commit that adds this file; the code before it is 798748a.
  `main` is untouched at d819ba6.
- At 798748a: 116 of 116 test files pass, lint 98 files without error, stub run 328 tasks, both
  stored replays of the legacy panels identical, panel gates 0 open findings (23 accepted
  exceptions), code symbols 6 hits against a ceiling of 6.

| Commit | What |
|---|---|
| 17e867c, 60dcafa | exclusion with a reason and interpretation on every finding; outside classifiers |
| b605b2f | quality figures and their four pictures (items 7 to 11) |
| 855ab45 | outside classifiers: the lineage answer "Unclassified"; the commit of the timed run |
| f36aacb | exon tables of both references, models of the events, data of the drawings |
| ed11e09 | the layout, the drawings, the switches, their tests and pictures |
| 798748a | a long name of an event wraps; the commit of the three new reports |

## 2. The old work folder (items 13, 14)

All six checks passed, then `/goast/leukemia_awgs_runs/2026-12_rerun_phase1/work`, and only it, was
deleted. `df` showed 816.9 GB more free (840.2 GB had been measured). The twelve published alignments
open, the sequencer files are unchanged, the task records and traces are kept.

## 3. The timed run (items 15 to 17)

`/goast/leukemia_awgs_runs/2026-12_timed_run`, three samples from the sequencer files at 855ab45, no
resume, both classifier switches on. **2 h 42 min 33 s**, 234 tasks, all completed at the first try.
The machine has 192 processors. Until 17:50 the layout was built beside it on at most 8 processors.

| Step | Time per sample | Processors reserved / used on average | Peak memory (reserved) | Waited for processors |
|---|---|---|---|---|
| REALIGN_HG38 | 49:15 / 23:42 / 39:00 | 48 / 15.2 | 30.2 GB (128) | 15:38 / 0 / 8:01 |
| SPARSH_PILEUP | 30:17 / 17:38 / 24:48 | 32 / 20.2 | 30.4 GB (64) | 25:37 / 30:20 / 11:20 |
| REALIGN_T2T | 27:11 / 13:46 / 21:01 | 48 / 25.2 | 22.9 GB (128) | 18:43 / 0 / 0 |
| NANOMONSV | 22:34 / 11:02 / 18:58 | 16 / 5.1 | 10.6 GB (32) | 26:18 / 10:45 / 30:37 |
| SPARSH_MULTIOME | 19:55 / 15:26 / 20:14 | 16 / 17.2 | 7.2 GB (32) | 0 / 0:46 / 3:08 |
| CLAIRS_TO | 16:30 / 12:04 / 15:54 | 16 / not measured | not measured (32) | 11:23 / 20:09 / 10:59 |
| MERGE_MINKNOW | 12:57 / 6:14 / 11:20 | 16 / 0.7 | under 0.1 GB (32) | first step, none |
| QC_RUN_READS | 10:15 / 5:04 / 8:14 | 2 / 1.3 | 1.2 GB (4) | 21:33 / 0 / 8:47 |
| DEEPSOMATIC | 9:52 / 8:34 / 8:58 | 32 / not measured | not measured (64) | 21:49 / 30:18 / 18:54 |
| ICHORCNA | 8:19 / 4:33 / 6:51 | 16 / 1.1 | 0.4 GB (32) | 13:15 / 30:18 / 15:54 |

- Not measured: the callers that run in a container (ClairS-TO, DeepSomatic, Clair3, CAVA).
  Nextflow's trace sees only the program that starts the container.
- Nextflow writes a task as submitted when it starts, so its own waiting time is always zero. The
  waiting time here runs from the end of the last task whose output a step reads to its own start.
  Longest: QC_FIGURES 56:43, CLAIR3_PHASED 49:16, SAVANA 39:02. Of 70 steps with an input from
  another step 39 waited less than a minute in every task.
- Processor-hours: 296 reserved; 109 used in the steps that could be measured.
- Disk: at most 584 GB in use by the run; the least free space was 571 GB, the guard stood at 200 GB.
  The work folder holds 554 GB and is kept.
- The annotation services (GeneBe, CancerVar, OncoKB, MobiDetails) were asked **0** times and nothing
  failed: every answer was in the caches. MobiDetails cannot be asked for 15 / 11 / 10 variants,
  which have no genomic description of VariantValidator.

This is the baseline for the work on speed. Nothing was changed for speed.

## 4. Results against the earlier run (items 18 to 20)

- **Every known result holds**, line for line as before, read from the reports of the timed run and
  again from the reports with the new layout.
- 1,764 of 1,801 published tables are the same, row for row. The others:
  - running numbers of structural variant records (`sv_id` and the columns that quote it) in the
    merged junctions, translocations, gene-level segments, depth support and germline records;
  - the order of the words in nanomonsv's filter column, 34 rows of the acute myeloid and 77 of the
    mixed phenotype sample (32 of them among the annotated junctions); no filter changed;
  - the order of the read names in the raw Sniffles file and the record numbers in the raw SAVANA
    file: compared without them, every record has its twin;
  - two columns of R ichorCNA (`log2_TNratio_corrected`, `logR_Copy_Number`), by less than 1e-9.
  - No row is gained or lost, except where a cell with such a number or such an order is part of
    the row: one depth fact of the B-lymphoblastic sample, 34 rows of nanomonsv's own table.
- No change in a starting view, a PASS row, a named rearrangement, the chosen hypothesis, a call of
  SPARSH, SPARSH multiome or the outside classifiers, or a quality figure.

Quality figures, the panel as captured:

| Figure | B-lymphoblastic | acute myeloid | mixed phenotype |
|---|---|---|---|
| Median depth per base | 81 | 45 | 68 |
| Panel bases at 15x | 99.21 % | 99.23 % | 99.67 % |
| Regions with a mean depth below 15 | 0 | 1 | 0 |
| Median fragment; from 1,500 bases | 4,378; 4,878 | 4,654; 5,185 | 4,254; 4,716 |
| N50; from 1,500 bases | 6,407; 6,498 | 7,262; 7,350 | 6,268; 6,357 |
| Median read quality | 21.01 | 20.98 | 20.93 |
| Reads of the run; share on the panel | 52.3 million; 5.62 % | 25.5 million; 5.67 % | 43.0 million; 5.79 % |

The sequencer's files do not say why a read ended. A read it rejected cannot be told from a short
fragment, so the figures of all reads and of those from 1,500 bases stand side by side.

Classifiers. No conclusion is drawn on which is right.

| Tool | B-lymphoblastic | acute myeloid | mixed phenotype |
|---|---|---|---|
| SPARSH | B-ALL_ZNF384-r 0.997 | AML_HOXdys_NPM1_NUP98_DEK-NUP214_UBTF 0.954 | AL_BCL11B-r 0.998 |
| SPARSH multiome | BALL-ZNF384-r 0.998 | AML 0.962 | ALAL-BCL11B 0.999 |
| AMLmapR | AML.MRC.5. 0.446 | AML.MRC.4. 0.588 | CEBPA 0.050 |
| ALLCatchR2, lineage | B-ALL 0.895 | Unclassified (B 0.381, T 0.619) | Unclassified (B 0.351, T 0.649) |
| ALLCatchR2, B-ALL subtype | ZNF384 0.95, high confidence | Ph-pos 0.5, unclassified | KMT2A 0.55, candidate |
| ALLCatchR2, T-ALL cluster | no call | Immature T-ALL (ETP-like), candidate | C8 (BCL11B), high confidence |
| MD-ALL, support vector machine | ZNF384 1 | Unclassified 0.45 | Unclassified 0.45 |
| MD-ALL, PhenoGraph | ZNF384 1 | Low hypodiploid 0.57 | ZNF384 1 |

ClinAML and BALL6 are not run; the report says why. Every tool answers whatever the lineage of the
sample; the multiome tool chooses by lineage which answers stand on its own page.

## 5. The layout (L1 to L10)

**What was built**

- Nine tabs in one row. A tab has parts, one in view at a time. One line of controls above the rows;
  what does not fit is behind "More filters"; the explanation and the values in force behind "How to
  read this". No filter was removed and no starting view changed.
- The Case tab: failed checks, one line of quality figures, the karyotype with purity, ploidy, the
  hypothesis and the genome, then at most six rows of each kind of finding. A tick is the same tick
  as on the tab.
- Copy number at four levels: genome, chromosome, gene, exon, all under the hypothesis that is chosen.
- Rearrangements: every event is drawn; a circle follows the filters.
- A switch and a caption for the genome, the circle, each chromosome, gene and event, and the four
  quality pictures. They are saved, older selections load, the final report and the command line
  print the same.

What each tab, column, colour and word is stands in `assets/report_tabs.tsv`, `report_tab_parts.tsv`,
`report_case_cards.tsv`, `report_columns.tsv` and `report_drawing_rules.tsv`. The pages are drawn by
`report_drawings.js` (drawings alone) and `report_panels.js` (what a reader clicks). The exons come
from `assets/transcript_exons_*.tsv.gz`, made by `bin/derive_transcript_exons.py`.

Size and opening (three reports, middle of three openings on the server):

| | Before | After |
|---|---|---|
| Size of a report | 489 / 437 / 442 MB | 498 / 445 / 451 MB, of it 11 MB for the drawings |
| Until the page is ready | about 1.0 s | about 0.1 s |
| The Case tab whole, with drawing and cards | no such tab | 0.10 to 0.13 s |
| A chromosome opened | no such level | under 0.1 s |

It opens faster because a table is loaded when its part is first seen.

**Where each old table went.** Every table is still there; one is new.

| Old tab | Table | Now |
|---|---|---|
| Overview | quality cards, findings, karyotype | Case |
| Overview | sample sheet, versions of the run | Quality, "Sample sheet, run and versions" |
| Overview | rows of each tab | Files, "Rows of each tab" |
| Quality control | cards, four pictures, depth of each region | Quality, "Depth and fragments" |
| Quality control | enrichment (4 tables), not assessed, sex (2), window of X | Quality, "Enrichment and sex" |
| Quality control | sample sheet, software versions, both gates, pipeline checks | Quality, "Sample sheet, run and versions" |
| Quality control | every quality figure, the numbers behind three pictures | Quality, "Values of the figures" |
| Rearrangements | rearrangements | Rearrangements, first part |
| Rearrangements | tandem and intragenic duplications, all duplication rows | Rearrangements, "Duplications" |
| Rearrangements | other junctions, excluded junctions | Rearrangements, "Other junctions" |
| Copy number and karyotype | figure of the genome | the genome and chromosome drawings |
| Copy number and karyotype | hypotheses, segments, arms, stretches | Copy number, "Hypotheses and their tables" |
| Copy number and karyotype | second method (2), calibration, windows, two-read bins, bins | Copy number, "Measurements and second method" |
| Gene-level copy number | regions, segments, depth support, depth of each chromosome | Copy number, "Regions and segments of the panel" |
| none | **new:** changes of copy number, one row each | Copy number, first part |
| Variants (PASS) | clinical table, rows under each filter | Variants, "PASS" |
| Variants (all rows) | every variant row | Variants, "All rows" |
| Germline candidates | candidates, how they were counted | Germline, "Candidates" |
| Germline candidates | structural records | Germline, "Structural records" |
| Pharmacogenomics | entries | Pharmacogenomics, "Entries" |
| Pharmacogenomics | positions, phase | Pharmacogenomics, "Positions and phase" |
| Pharmacogenomics | depth facts | Pharmacogenomics, "Depth facts" |
| Methylation add-on | classifiers, outside classifiers | Methylation, "Classifiers" |
| Methylation add-on | pages of the two tools | Methylation, "Pages of the two tools" |
| Methylation add-on | the other seven tables | Methylation, "Tables of the two tools" |
| IGV | every IGV page | Files, "IGV pages"; each row keeps its own link |
| Files | files of the case and of the run | Files, first part |

**What differs from the drawing, and why**

1. A second row of buttons, the parts of a tab, stands under the tabs: the drawing shows no place for
   the tables behind the findings, and the message says every table stays reachable.
2. On Copy number a table of the changes stands between the genome and the chromosome. The message
   asks for its columns; the drawing has no such table.
3. **The buttons under the genome name the changes of the genome only, not those inside genes.** The
   message says every change. The three samples have 105 / 140 / 81 segments inside genes in the
   starting view, of them 21 / 8 / 16 with a junction at both edges. They stand in the table under
   the genome, those with a junction first, and a click there opens the gene.
4. Exons are numbered on the whole transcript, not on its coding part, as the message says.
5. Median lines of the arms and levels of the segments are drawn over each other, as the message
   says; the drawing has one line.
6. Bands are grey on every chromosome and the two partners differ in their outline, so that a band
   looks the same on every page. Every junction of a fusion has a line of its own instead of a
   dashed line to the derivative.
7. The rows on the Case tab have no IGV link and no position; a click opens the row on its tab, where
   both stand. The name of an arc is shown on hover, and the outside classifiers stand on their tab.
8. The line under an event counts reads by caller, not molecules: molecules are counted for the event,
   not for each caller.
9. The third state of a finding is a button "Exclude" beside the box, as on every table, instead of a
   menu.

**What could not be done**

- The multiome tool has no tag v0.6.7 (looked up twice on 27 Dec; v0.6.6 is the newest). The pin
  stays at 0.6.5. The commit it names now carries the tag v0.6.5; the note in
  `assets/sparsh_multiome_pin.tsv` still says it has none, and was left, because a change of that
  file runs the add-on again.
- Two genes have no exons to draw in NCBI's T2T annotation: P2RY8 (there only on Y) and IQCG. They are
  shown by their bins.
- No picture of a classifier is shown from a file in the report today: those pictures are part of the
  tools' own pages, which are shown whole. So no such switch exists.
- Not every published wide table fits the screen: those behind the findings scroll sideways.

**Found and corrected on the way**

- A selection loaded with another hypothesis left columns of an opened row at the hypothesis before.
- The final report printed the picture of an included hypothesis by itself; it no longer does.

## 6. The three new reports (L11, L12)

- Built at 798748a by a resumed run in the folder of the timed run, 181 s: 222 tasks came from the
  cache. Ran again: the builder, the checks, the versions, the page of the run and the pages of the
  variants and duplications for IGV, which read the builder's folder. The reads in those pages are
  the same. No caller and no alignment ran. A first start was stopped by its guard after 24 s,
  because the two IGV steps were not on its list.
- Each passes its check: 59 tables, 3,522 to 4,608 events, about 129,000 allele sites and 177,521 bins
  drawn as their sources give them. In a browser every chromosome, all 473 regions, every hypothesis
  and about 400 events of each report were opened without an error.
- The reports with the old layout are kept in `report_before_layout/` in the run's folder.
- `leukemia_reports_new_layout.zip` (680,594,271 bytes) lies in the user's Drive folder; size and
  checksum equal, permission for the owner only, nothing shared, local copies deleted. **Both
  exceptions are used up: no patient report leaves the server again.** 25 links of each list of files
  lead out of the zip, as in the first one.

## 7. Open points for the user

1. Whether changes inside genes should have buttons under the genome (point 3 above), and which: those
   with a junction at both edges, for example.
2. The pin of the multiome tool, once v0.6.7 is tagged.
3. Speed: the run is kept as the baseline. Its work folder holds 554 GB; 598 GB are free.
4. The proposed rows and the provisional values of the earlier note, unchanged.

## 8. Slips

| Slip | Habit |
|---|---|
| `git fetch --dry-run` was run to look at the state of origin | `git ls-remote` only |
| Tool output of mine showed a flow-cell id, a sample label of the targeted pipeline, scratch labels twice and the stated blast percentage of one sample. None is in a file, a commit or a report | Everything read from a run goes through the mask; the mask knows the stated values |
| A picture of a real report was attempted; the permission check stopped it and it was not gone around | Pictures only from `tools/report_pictures.py`, which can open nothing else |
| The multiome step stopped on real data (r02): a third answer of ALLCatchR2 was not known. The trial had covered one sample | A tool is tried on all three samples before its reader is written |
| That correction left the maker of the constructed example unable to run for one commit | The example is made again with every change of a reader |
| The first zip held links that lead out of it; so does the second | Said here; the list of files names files of the run |
| A waiting loop of mine matched its own command line and never ended | Wait for a line in a log, not for a name |

## 9. Kept outside the repository

`/goast/leukemia_awgs_refs/handoff_report_phase_end/`: `notes/` (known results, times, waits, the
comparison of the tables, sizes), `timed_run/` (trace and disk record), `scripts/timed_run/` (the
scripts behind sections 3 to 6), `procedure/`, `old_work_records/`. Some hold results by lesion, so
nothing of it is committed. `launch_reports.sh` in `procedure/` builds the reports of the timed run
again with only the steps it lists.
