# Remaining work on the report, 28 December 2026

Instructions of the laboratory for the session that works on `overhaul/v0.2`. Parts A, B, C and item 0
are pushed (0c45bb9) and accepted. This file replaces the earlier messages for what is left.
Tick a step off in your own notes when its commit is pushed.

## Rules that stay

General rules only: no gene, sample or case in code. Clinical content stands in asset tables. Evidence
describes, the reader filters. New panel only; legacy output identical by replay. No identifiers in
messages, commits or files: samples by lesion, in the order B-lymphoblastic, acute myeloid, mixed
phenotype. Stated blast percentages are not printed or logged. Credentials through the environment only.
Push to `overhaul/v0.2` after each checked and scanned commit. Never `main`, never merge, never rewrite
history. Do not ask for a validation sheet. Do not touch the job, folders or files of the SPARSH multiome
session. Pictures only of the constructed example. The multiome pin stays at 0.6.5. "Not validated on
adaptive sampling data." is printed nowhere.

## D. Pharmacogenomics

**D-a. Commit what is written.** The positions, frequencies and rulings. One change to the frequency rule:
the South Asian frequency is used only when it rests on at least 200 alleles, else the frequency in all
populations. The limit stands in the rules table. BCL2L11 rs2241843 (52 alleles; 0.583 in all
populations) is therefore a common allele.

**D-b. The named positions get a run of their own**, a separate step with at most 16 processors. The run of
the PharmCAT entries is not touched.
1. Cut the alignment to the windows around the named positions, and give Clair3 only that small alignment
   with its call regions, one chromosome at a time if that is needed to avoid scanning empty stretches. Up
   to 15 minutes per sample is accepted. The genotypes must agree with the main call file wherever it has
   a call.
2. If that does not hold after one attempt on one sample, use this instead and go on: variants from the main
   call file, and "no variant" from the counted bases at the position, with at least 15 reads of sufficient
   quality and less than 10 percent of them with another base. From 10 to 25 percent without a call reads
   "not assessed: reads disagree"; above 25 percent without a call reads the same. The row names its source.
   These values stand in the rules table.

**D-c. The tab**, as in `report_v2.html`: all 42 entries, with and without a finding, buttons for the drug
groups, a small table, a larger table with result and meaning.
- States: finding, no variant, not assessed with its reason. The genotype is shown wherever one was read,
  also without a stated effect allele. The tables of positions, phase and depth facts stay reachable.
- A common effect allele (frequency above 0.5) shows genotype and meaning, says "the common allele" and
  counts no finding.
- Entries without a caller read "not assessed", never negative. ABO reads "not assessed" for blood group;
  the genotype at rs687289 is shown.
- Meaning: the row of the phenotype found, else the row "any". The two-gene row for TPMT and NUDT15
  applies when both are intermediate. A possible intermediate metaboliser takes the row of the
  intermediate. An indeterminate phenotype gets no dosing sentence. Where phase or a repeat leaves the
  phenotype open, the possibilities are written out, as today.
- The statements in force stay: pending validation, germline result from a tumour sample, the class of each
  entry, CYP2D6 informational until its copy number is validated. The results of the PharmCAT entries do
  not change; show that by comparison.

## E. Final report

After `report_v2.html` and the pictures `final_report_page_1.png` and `final_report_page_2.png`.

**E-a. The page.** In order: title and patient fields; one line of quality; the circle of the chromosomes with the
final diagnosis in its centre, beside the diagnostic summary; copy number and allele strip; the karyotype in
words and in ISCN, with the driver lines; rearrangements; small variants; germline candidates;
pharmacogenomics; included drawings; interpretation; reviewer and date; "The software makes no
diagnosis."; versions and abbreviations in small print.

**E-b. What it may say.**
- The final diagnosis is typed by the reader and saved with the selection. Until then: "Final diagnosis: to be
  entered by the reviewer". The software never fills it.
- Only what the reader included is printed, each finding with its own switch. An empty section says "None
  included". Failed pipeline checks, targets not assessed and regions below the depth threshold are always
  printed when there are any. Patient fields that the sample sheet does not hold are blank lines.
- The long list of filters moves to the Files tab. The final report prints in one or two lines only the filter values
  that differ from the starting view, and the versions of the callers and classifiers.
- Selections saved by earlier reports still load.

**E-c. Print.** A4 portrait: no cut text, no table row split between pages, no drawing split, body text at least 8
points, labels inside drawings at least 6 points. The browser and the command line print the same. Look at
the printed pages yourself.

## F. Proof and rebuild

**F-a.** Tests on the constructed example, which must hold every state of the drawing. Walk every tab, group,
chromosome and gene in the browser without an error and without a request to the outside. Full test suite,
lint, stub run, legacy replays, panel gates.

**F-b.** Look whether the SPARSH multiome session has a job running. If it has, use at most 48 processors. Do not
stop it. Rebuild the three reports by a resumed run in the folder of the timed run. Only the 100 kb count, the
pharmacogenomic calls and table, the figures and the report steps may run. If the resume would run an
alignment, a structural or small variant caller of the whole panel, or a classifier again, stop and say so
before it starts. Keep the work folder. Keep at least 200 GB free.

**F-c.** The known results hold in all three, line for line. Report for each sample, by lesion: hypothesis, number of
drivers highlighted, number of findings in each group, pharmacogenomic entries by state. No genotype in
the message.

**F-d.** Upload of the reports: only as the laboratory permits in its own message, not by this file.

**F-e.** Push the constructed example with pictures of the Copy number, Genes and Pharmacogenomics tabs and of the
printed final report. Write the closing handoff, list what could not be done, and stop.
