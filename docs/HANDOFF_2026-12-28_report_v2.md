# Closing handoff of the second drawing of the report, 28 Dec 2026

Written for a reader who has only this repository and the disks of the server (gandalf, user hemat).
It closes `docs/layout_drawing/v2/REMAINING_WORK.md` (branch `design/report-layout`, 1fd799f), steps
D-a to F-e. The rules, the user's decisions, the working procedure and the paths are in
`docs/HANDOFF_2026-12-27_report_phase.md`, sections 2 to 5, and stay in force. The known results that
must hold are in `docs/HANDOFF_2026-12-27_report_phase_end.md`, section 2. The timed run and its times
are in `docs/HANDOFF_2026-12-27_report_layout.md`, section 3.

Samples are never named. The order is always **B-lymphoblastic / acute myeloid / mixed phenotype**.

Limit of everything reported here: **regression only**. Which calls are true is for the user to judge.
No validation sample sheet was asked for.

## 1. State

- Branch `overhaul/v0.2`. Origin holds the commit that adds this file; the code before it is c926e37,
  the commit of the three reports. `main` is untouched at d819ba6.
- At c926e37: 124 of 124 test files pass, lint 100 files without error, stub run 334 tasks, both
  stored replays of the legacy panels identical (4 files), panel gates 0 open findings (23 accepted
  exceptions), code symbols 6 hits against a ceiling of 6.

| Commit | Step | What |
|---|---|---|
| b4090e2, d798fbb, 15a571e, 0c45bb9 | A, B, C, item 0 | layout, copy number in colours with bins of 100 kb, tab Genes (accepted) |
| fd6f340 | D-a | a row for every entry of the panel, with its state and its meaning |
| b33fbe8 | D-b | a named position without a call is read from the counted bases |
| 013febf | D-c | tab Pharmacogenomics |
| d1eecb6 | E-a | the final report as one page |
| be8951a | E-b | typed diagnosis, reviewer and date; short small print |
| 7912c0f | E-c | the page on paper |
| c926e37 | F-a | a walk through the whole report; every state of the drawing in the example |

## 2. Pharmacogenomics

- The rules stand in `assets/pgx_entry_rules.tsv`, apart from `pgx_rules.tsv`, so that the engine's own
  step stays cached. A common allele is one above 0.5 in the South Asian population; that frequency
  counts only from 200 alleles on, else the frequency in all populations is used. By this rule three
  positions use all populations: NFATC2 rs6021191 (0.037), NWD2 rs2973215 T (0.801), BCL2L11
  rs2241843 A (0.583).
- An entry that carries only a common effect allele has the state "no variant"; the genotype and the
  frequency are shown and "no finding is counted" is said.
- The one attempt with the small cut alignment failed: the caller ends without a gVCF in a round that
  has no uncertain candidate. The counted bases were taken instead: mapping quality 20, base quality
  10, at least 15 reads, at most 0.10 of other bases. At the 33 positions that both ways read, 33
  genotypes agree. Each row names what it was read from.
- The seven entries the engine reads are the same as in the published table, in all three samples.

**Not assessed in every sample, and why**

| Entries | Reason |
|---|---|
| CYP2D6, CYP2D7, PRSS2, TYMS, DHFR, HLA_REGION, ABO | no caller for this kind of locus in the pipeline |
| CEP72, PRSS1, CNOT3 | too few reads at the position |
| CD33, SLC19A1, SHMT1, MTR, GRIA1, ACP1, SH3YL1, NR3C1, HFE | no source states the effect allele; the genotype is shown |

Three entries that the engine reads are not assessed in some samples only (2 / 2 / 1 entries): G6PD in
two samples (1 and 35 of its 171 positions without a call), SLCO1B1 in two (no diplotype returned; 1 of
35 positions without a call) and CYP3A5 in one (1 of 7). A position without a call is never read as
the reference.

For the user to look at: ClinPGx has no annotation for a drug of the entry for CD33, GRIA1 (it
annotates rs4958381, not rs4958351), PRSS1, ABO rs687289, ACP1, SH3YL1, NR3C1, CNOT3 and HFE. For
BCL2L11 the sentence of the table says fractures, ClinPGx osteonecrosis. The text behind the NWD2 entry
is not openly available, so the group it was stated for reads "not stated". Some effects are stated by
ClinPGx only for the homozygote.

## 3. The final report

- What stands where is a table: `assets/report_final_sections.tsv` (parts), `report_final_cells.tsv`
  (what is said of a row), `report_karyotype_words.tsv`, `report_final.tsv`. One page is worked out as a
  tree by `final_sheet.py` (command line) and `report_sheet.js` (browser); a test holds both to each
  other node for node, another measures both prints.
- The software fills in no diagnosis. Diagnosis, reviewer and date are typed on the page and saved with
  the selection. Earlier selections load.
- The karyotype in words, its ISCN lines and the changes on the circle are printed only where the
  reader includes the chosen hypothesis; the strip of the genome only where its drawing is included.
- On paper: no text below 8 points, no label of a drawing below 6 (lowest measured 6.2). Nothing is
  cut, no row, drawing or heading is split. Both ways put every box at the same place.

**Where it differs from the drawing**

- "Complex" is not said of a karyotype: that is a clinical judgement. The class of the karyotype record
  is printed instead, where it says more than the number of chromosomes.
- Sample type and date received are blank lines: the sample sheet does not hold them.
- Excluded rows with their reasons, all filters and all versions stand in the tab Files. The page has
  the filters that differ from the starting view and the versions of callers and classifiers.
- The card Pharmacogenomics of the tab Case now counts as its tab does.

## 4. The three reports

Built by a resumed run in `/goast/leukemia_awgs_runs/2026-12_timed_run` at c926e37, 217 s, exit 0. A
job of the SPARSH multiome session was running, so the run was held to 48 processors; the job was not
touched. 221 tasks came from the cache. Ran: the count per 100 kb (3), the table of the pharmacogenomic
entries (3), the pages for IGV (6), the reports (3), checks, versions, symbols and the page of the run.
**No alignment, no caller of the whole panel and no classifier ran**; any other step would have ended
before its command (`only_reports.config` in the run's folder). Every published table of before is the
same byte for byte. The work folder is kept; 406 GB are free. The reports of before lie in
`report_before_v2/` there.

Each report passes its own check with 62 tables, 135 checks of the pipeline passed and none failed.
Every chromosome, all 473 regions, every hypothesis and about 400 events of each open without an error
and without a request to the outside.

**The known results hold in all three, line for line** (16 of 16, compared with the reports of before).

| | B-lymphoblastic | acute myeloid | mixed phenotype |
|---|---|---|---|
| Hypothesis chosen by the pipeline | 1: 46 chromosomes, 2 changes | 1: near-diploid, 45 chromosomes, 1 change | 1: 46 chromosomes, no change |
| Drivers highlighted (genes) | 23 (18) | 18 (14) | 9 (8) |
| of them in a changed chromosome or part / inside a gene | 0 / 23 | 7 / 11 | 0 / 9 |
| Findings: all | 134 | 179 | 121 |
| Leukemia | 117 | 148 | 105 |
| Lymphoma | 51 | 52 | 38 |
| Myeloma | 12 | 16 | 8 |
| MDS/MPN | 32 | 26 | 24 |
| Myeloid | 81 | 115 | 79 |
| Germline | 24 | 35 | 11 |
| Therapy resistance | 30 | 26 | 25 |
| Other | 6 | 14 | 8 |
| Pharmacogenomics: finding / no variant / not assessed | 6 / 15 / 21 | 4 / 17 / 21 | 5 / 17 / 20 |

A finding is a row of the starting view of another tab; most (105 / 147 / 81) are changes of copy
number inside a gene. A gene stands in several groups, so the groups add up to more than all.

`leukemia_reports_new_layout_v2.zip` (681,499,096 bytes) lies in the user's Drive folder. The folder and
the file are open to the owner only; size and checksum are equal; the local copies are deleted. **The
permission is used up: no patient report leaves the server again.** 25 links of each list of files
lead out of the zip, as before.

## 5. What could not be done

1. The entries of section 2 that are not assessed.
2. The gVCF of the named positions from the small cut alignment (section 2).
3. No sample of known genotype has been run, so every pharmacogenomic row says "pending validation".
4. Bins of 100 kb exist for 26,005 of 30,440 places; the rest has too little to count and stays empty.
   They serve the drawing only; no call is made from them.
5. The user's message with "earlier corrections" never reached the session; what it held is not known.
6. The wide tables behind the findings (regions, segments, hypotheses, all junctions) still scroll
   sideways.

## 6. Open points for the user

1. Section 2: the entries without a stated effect allele, and the BCL2L11 sentence.
2. Most highlighted drivers are changes inside a gene, many without a junction. Whether these should be
   highlighted like those of a changed chromosome is the user's to decide.
3. The pin of the multiome tool stays at 0.6.5 until the user says otherwise.
4. The open points 3 and 4 of `docs/HANDOFF_2026-12-27_report_layout.md`, section 7.

**Answered on 28 Dec 2026: see section 8.** Point 1 for CD33 and BCL2L11, and point 2.

## 7. Slips and corrections

| What | Now |
|---|---|
| A saved selection naming a gene without exons in its region stopped the final report from opening | the stretch of the region is drawn; held by `tests/test_report_print.py` |
| The page of the command line was 16 px narrower than that of the browser, and its charts lacked the light edge of their labels | both are measured against each other |
| A long summary left the first page nearly empty | it goes on over the page |
| The reason in an empty cell was printed as the change of a variant from the duplication caller | the genomic change is printed |
| An attempt to copy the user's earlier message into the notes was stopped by a safety check | not repeated; the file on the design branch made it needless |
| The rebuild of section 8 was first started with a list of allowed steps that left out the pages for IGV; the guard stopped it after 30 s | both steps read the folder of the report builder, so a change to the builder runs them again: they belong on the list |

## 8. After the closing: three decisions of the user, 28 Dec 2026

| Commit | What |
|---|---|
| 4e7dc80 | CD33 and BCL2L11 |
| f16c35a | the highlighted genes |

1. **CD33 rs12459419: T counts**, for CT and TT (COG AAML0531, PMID 28644774: relapse 26% against 49% with
   CC, 39% against 40% with CT or TT). T is not the common allele (0.145, South Asian, 876 alleles). The
   sentence says that later studies in adults did not confirm it. Read: the abstract of the trial and that
   of the PETHEMA group (PMID 36051360); of the UK letter (PMID 29229596) only the title, "No evidence that
   CD33 splicing SNP impacts the response to GO in younger adults with AML treated on UK MRC/NCRI trials".
   The entry stays informational. The eight others keep the genotype only.
2. **BCL2L11: osteonecrosis, not fractures** (PMID 29282361, abstract read). The table of the entries is
   generated from the panel bundle and also said fractures. It is not edited: `assets/pgx_entry_corrections.tsv`
   holds the corrected words, and the step stops where the design no longer says what a row replaces. The
   engine's own table keeps the design's words in a column that is hidden at the start (`key_variants` of
   `pharmacogenomics`), since a change there would run the star-allele engine again.
3. **Highlighted genes:** those of a changed chromosome or part of one, and a change inside a gene only
   with a junction at both edges. The last button of the line counts the others and shows them. The same
   holds for the marks on a chromosome and the arrows of the tab Genes. No table, finding or count changed.

The three reports were built again at f16c35a (204 s, exit 0; ran: entries, pages for IGV, reports, checks,
versions, page of the run). Beside the entries and those pages every published file is the same byte for
byte, and the known results hold line for line (16 of 16). The reports of section 4 lie in
`report_before_v3/`. The zip in the user's Drive folder is that of section 4; it does not have these changes.

| | B-lymphoblastic | acute myeloid | mixed phenotype |
|---|---|---|---|
| Highlighted before | 23 | 18 | 9 |
| Highlighted now: in a changed chromosome / inside a gene | 0 / 3 | 7 / 1 | 0 / 1 |
| Pharmacogenomics: finding / no variant / not assessed | 6 / 16 / 20 | 4 / 18 / 20 | 5 / 18 / 19 |

**Open for the user**

- **One highlighted loss is the same in all three samples**: a segment of 5 kb in the region of IKZF1
  (T2T-CHM13 chr7:49,842,274-49,847,274), no copy, a junction at both edges. It covers no exon and lies
  about 620 kb from the nearest one. It is not the IKZF1 deletion of exons 4 to 7, which only the
  B-lymphoblastic sample has. The TET2 loss of that sample covers no exon either. If a change also had to
  cover an exon, 1 / 7 / 0 genes would be highlighted.
- ACP1 says fractures too, from the same "2025 bone-toxicity study" as BCL2L11 did. It was not changed.
