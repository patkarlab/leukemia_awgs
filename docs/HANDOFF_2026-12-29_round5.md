# Handoff of round 5: the signatures of the methylation tool, 29 Dec 2026

It closes `docs/layout_drawing/v5/WORK.md` (branch `design/report-layout`, 5f6d9d2), points 1 to 20, and the repair of
the report page that went into `main` before it. `docs/HANDOFF_2026-12-29_v0.2.0.md` holds the state of the release.
The rules, the user's decisions, the working procedure and the paths are in
`docs/HANDOFF_2026-12-27_report_phase.md`, sections 2 to 5, and stay in force; the known results that must hold
are in `docs/HANDOFF_2026-12-27_report_phase_end.md`, section 2.

Samples are never named. The order is always **B-lymphoblastic / acute myeloid / mixed phenotype**.

Limit of everything reported here: **regression only**. Which calls and which readings are true is for the user to
judge. No validation sample sheet was asked for.

## 1. State

| What | Where |
|---|---|
| `main` | **16625d3**, pull request 1 as one squash commit on 7a01ac8. The workflows tests, stub-run and lint are green on it |
| Tag | v0.2.0 stays on 7a01ac8 |
| `develop/v0.3` | da81150 (main merged in, no force) / ab5ebc4 (part C) / 1c11666 (part B) / dc18a01 and 1f7fcbf (part A) / this note |
| `overhaul/v0.2` | ends at 8e07377, not touched |

The leave to write to `main` was for pull request 1. It is used up: **`main` is closed again.**

Each commit: all test files pass (141, 142, 143, 143), lint 101 files without error, stub run 334 tasks, both
stored replays of the legacy panels identical, scan zero.

## 2. The repair of the page, in `main`

The page kept things it had read from a table that was not loaded yet. The list of row keys is now stored only when it is
complete; a drawing that asks early waits and draws again; "is no longer in the table" and the dropping of a chosen
hypothesis can happen only after that table has loaded. The same pattern was looked for in the rest of the page and put
right. `tests/test_report_browser_late.py` holds each table and each kind of drawing file back in turn, by a script in
the page and not by a clock.

## 3. What round 5 changed

**A. Signatures.** `bin/report_builder/signature_rows.py` reads from the tool's file of figures which kind of
reading a signature has, in this order: not assessed, two cutoffs, one limit, place among the reference cases, none.
A signature the tool does not assess prints "Not assessed" and nothing else, although the file holds two cutoffs for it.
The tab has a table, then a card with the scale, cutoffs and their basis, meaning, limits, source, what was not
read, and the picture with the cutoffs as lines and a legend. The final report has a part of its own for the included ones;
a picture stands there only by its own box. Every word, cutoff and sentence can be changed in both places, with one store.
A changed cutoff works the word out again: "Cutoff set by the reader", with the tool's beside it.
The sentences are rows of `assets/report_signature_words.tsv`, taken from the texts of the tool; without a row the text
of the tool stands and the log of the build names it. In the three reports that log is empty.

**B. The box "The tables have changed since this selection was made" is gone.** Another wording says nothing. Another
result is one line on the screen with Accept; nothing is printed.

**C. Drug response.** A sentence made for named genotypes is the meaning only of a patient who has one.

**D. Checks.** `tests/test_report_signatures.py`, `test_report_final_differs.py`, `test_report_final_drugs.py`; also held
to one processor. For every signature of every lineage in the tool's own tables exactly one kind of reading applies; for one
signature in one lineage it is "none" (section 6, 1). That part needs the tool and says SKIP where it is not installed.

## 4. The three cases

Signatures the tool assesses (no age is given, so the adult / the paediatric reading):

**B-lymphoblastic: 1 of 30.** ETV6::RUNX1 / -like program: Low, 0.85, cutoffs 0.90 and 2.38, with a caution; 3 of 4 genes
are in the score.

**Acute myeloid: 12 of 30.**

| Signature | Reading | Score |
|---|---|---|
| LSC17 | High / High | 0.89 |
| pLSC6 | High / High | 3.60 |
| HOXA and MEIS1 | Average | 19.94 |
| Lymphoid-primed progenitor-like state | High / High | 2.79 |
| Stem and multipotent progenitor-like state | High / High | 1.43 |
| Megakaryocyte-erythroid progenitor-like state (caution) | High / High | -1.51 |
| Monocyte-like state (caution) | Indeterminate / Indeterminate | 2.37 |
| Granulocyte-macrophage progenitor-like state (caution) | Low / Low | 0.77 |
| Venetoclax axis (caution) | Indeterminate / Primitive pattern: the two differ | -0.74 |
| KMT2A-r B-ALL axis | No cutoff | 4.16 |
| Stem-like, low MPO | High | 4.94 |
| Jung 2015 (caution) | High / High | -4.25 |

**Mixed phenotype: none of 30.** One sentence says so.

### Point 7: the Jung 2015 score with the reads at the targets

A measurement only. Nothing was changed because of it.

| Case | As now: reads outside the targets | With all reads |
|---|---|---|
| B-lymphoblastic | -5.85, 58 of 78 regions, Low / Indeterminate | -6.77, 78 of 78, Low / Low |
| Acute myeloid | -4.25, 55 of 78, High / High | -4.16, 75 of 78, High / High |
| Mixed phenotype | -6.37, 58 of 78, Low / Low | -7.23, 78 of 78, Low / Low |

Cutoffs -5.82 and -4.53 (adult), -5.97 and -4.86 (paediatric). Each case gains 20 regions and loses none; almost the whole
change comes from them. The tool assesses this signature in the acute myeloid case alone, and there the word stays. 22 of
the 78 regions lie within 10,000 bases of a target. The step in the paediatric word of the B-lymphoblastic case is not in any report.

## 5. The three reports, built again

From 1f7fcbf, by resuming the timed run under the guard: 211 s, exit 0, after a first rebuild at dc18a01 (217 s). **No alignment,
caller, classifier or multiome run.** Only the pharmacogenomic table (part C), the pages for IGV, the checks, the versions, the index
and the reports were made again.

- **16 of 16 known results hold**, line for line as before. Checks: 135 passed, 0 failed in each report.
- In the pharmacogenomic tables only the three columns of the meaning differ, 40 rows over the three cases; no genotype and no
  state. In the pages for IGV only the time stamp inside the packed part differs. Outside those, the reports and the records of the run, every
  published file is the same byte for byte; the six alignments were not in the older list of checksums, and their dates are those of the run.
- Each report was opened in a browser, every tab, without an error of the page, and its final report was printed to PDF with rows
  of every part: no box on changed tables, no line about builds.
- Uploaded once, as permitted: `leukemia_reports_v5.zip`, 695,608,794 bytes, private folder (the owner alone), md5
  99f6c2cec8dcd487e9c3875ea7c0982d on both sides. Local copies deleted. **The leave is used up.**
- The reports before it lie in `report_before_v9/` of the run. The runs and the work folder stay as they are.

## 6. Open, for the user or for the session of the tool

1. **KMT2A-r B-ALL axis in acute myeloid leukaemia.** The tool assesses it there but gives neither a word nor a cutoff: its
   detail holds the signature for B-lymphoblastic leukaemia only. The report prints "No cutoff" and its place.
2. **The word "high, average, low".** At 0.6.8 the tool leaves the tag of its detail empty. The report applies the tool's own rule to
   the two cutoffs the tool stores there. No cutoff is ours.
3. **Point 7.** Whether the tool should be given the reads at the targets for this score is the user's to decide.
4. **Age.** With an age in the sample sheet one reading would stand instead of two.
5. **A row of another hypothesis.** Done after this round, see section 7.
6. Speed, and the pan-heme panel with its normals, as in the note of the release: neither is begun; both need a plan first.

## 7. After round 5: round 6, part A

A row ticked under one hypothesis is left out of the final report without a word on the page after another is chosen, in every
table that follows a choice (`form.follows`). The screen says it in one line with a list; the tick is kept, and the row is printed
again with its hypothesis (`tests/test_report_final_other_choice.py`). Testing is regression only. The three reports were not
built again: they show this after their next build. **Part B of round 6 waits until SPARSH multiome 0.7.0 is tagged; nothing of it is begun.**

What then still reached the printed page and spoke of the working of the report was named for the user, who decided:

- the box "An edited text is not applied, because its original has changed since ...": on the screen only, above the page, with the name of the
  part and a button that goes to it. It also comes when a text that names the hypothesis
  (the line beside the heading, the karyotype) is edited and another hypothesis is then chosen;
- "To make a rerun of the pipeline read hypothesis ...": on the screen only;
- "chosen in this report; the pipeline selected hypothesis ...", beside the heading and under the drawings: stays in print;
- the sentence at copy numbers of another hypothesis than the chosen one: stays in print as "The copy numbers in this table are those of
  hypothesis X, not of the chosen hypothesis Y.", can be neither written over nor left out, and stands only at a table that prints such a
  number. The summary holds the chosen hypothesis as well, so there the sentence names the table it is about. The reports as built hold
  the columns of every hypothesis, so it is met only where a file of one is lacking;
- "The drawing of the genome is not included." and "The karyotype is not included.": not printed, one line on the screen says which is
  missing, also where the reader took the part out;
- the line of the drug response: "No finding among the included entries.";
- in the table of hypotheses only the chosen one is printed; another that is ticked is treated like the rows of part A.

The log of `render_final_report.py` has what left the page. High, average and low of a signature that is read from its place among the
reference cases are worked out by the report alone, so a tool that gives no word changes nothing; what the word is stands beside
each, on the tab and in print. Tests: `tests/test_report_final_off_paper.py`, `tests/test_report_signatures.py`.

Then the user decided on drawings that would be plain grey, which reads as "no change":

- the karyotype out, and the circle on page 1 shows copy number only or has no arc: the circle is not printed;
- the karyotype out, and the circle shows an included rearrangement: the arcs and their names stay, the ring of the copies is not drawn, and
  "Rearrangements only; copy number is not shown." stands under it, which can be neither written over nor left out;
- the diagnosis stays on page 1 in both; one line on the screen says what was left out and why; the three buttons keep the reader's choice, and
  with the karyotype in again the circle is as it was;
- the drawing of the genome, of a chromosome and of a gene is not printed where the report holds no copy numbers for it, and is named on the
  screen; the large circle keeps its rearrangements without the ring. Such a drawing says so itself (`data-copy-number="none"`,
  `report_drawings.js`), so the command line knows it from the file of the selection. A gene whose copies were measured and are not settled is
  an answer and prints, hollow dots and all;
- "the karyotype out" means that the chosen hypothesis is not included. These drawings read the tables of the chosen hypothesis, so they keep
  their colours then. Where the hypothesis is included and only its part of the page is taken out by its x, the circle keeps its colours too.

A report built before this carries the circle with its ring and shows the change after its next build. Test:
`tests/test_report_final_no_copies.py`.
