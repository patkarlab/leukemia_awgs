# Fourth round: the final report (28 December 2026, evening)

The laboratory likes the report. These are its last small changes, seen in the v4 zip. `final_report_v4.html` in this folder shows them on
an invented case; open it in a browser. The rules of `../v3/WORK.md` stay in force: general rules, words and lists in asset tables, no
identifiers, new panel only, legacy identical, never `main`; browser and command line print the same; what the reader does is saved
with the selection, and a selection saved earlier still loads. Commit and push after each part.

## A. Everything can be removed

1. Every line of the diagnostic summary, every section, every row and every drawing has a small x. What is removed is absent on paper,
   with its heading. On the screen the bar says how many parts are removed, names them, and puts back one or all.
2. "Remove empty parts" takes out at once every line and section that holds nothing ("none included").
3. Removing a section that holds included rows asks once and says how many. The rows stay included on the tabs.
4. Only two things cannot be removed: a failed pipeline check, and "The software makes no diagnosis".

## B. Everything can be edited

5. Every text of the final report is edited in place by a click: title, head (patient number, sex, sample type, date received),
   summary, every cell of every table, captions, meanings, interpretation. This includes measured values and genotypes: the reader signs.
6. An edited text has a mark on the screen, not on paper, with "Back to the original". The selection keeps the original beside the
   edit. The tabs and the tables of the pipeline never change by an edit.
7. When a report is built again and the original under an edit has changed, the edit is not applied silently: the screen shows both
   and the reader chooses.
8. Pasted text loses its formatting and is escaped. Bold and italic can be set. An empty box for an interpretation does not print.

## C. The small print

9. Only "Abbreviations" stays, and of these only those that occur in this report. "Filters that differ", "Sources consulted and not printed" and
   "Versions" leave the final report. They stay on the tab Files and in the selection. The screen still warns when a source left
   out contradicts a printed one (item 30 of v3).
10. The box "The selection was made on report build ..." is for the screen only, and can be closed.

## D. The circle on page 1

11. The reader chooses the circle around the final diagnosis: copy number; rearrangements and copy number; none. The diagnosis stays in the
    centre in every choice. Starting choice: rearrangements and copy number where a rearrangement is included, else copy number.
12. With the diagnosis in the centre no arc crosses it: the arcs run in the band between the inner ring and the text, also between
    opposite chromosomes, and several arcs stand at different depths. A short event keeps an arc that can be seen (a smallest depth). Each
    event has its colour, and its name stands under the circle. A long diagnosis gets smaller type down to a limit, then more lines.
13. The large circle under Rearrangements is not printed twice: it starts switched off where page 1 holds the rearrangements, and one
    click brings it back.

## E. The size of drawings

14. Every drawing of the final report can be resized: a handle at its corner, arrow keys on the handle, and 33, 50, 75 and 100 percent of the page
    width. The large circle starts at 50 percent. The size is saved and paper follows it.
15. Words in a drawing keep a readable size (7 points on paper) when it gets smaller; labels that would touch are moved apart or every
    second one is left out (chromosomes 19 to 22). Two drawings of 50 percent or less stand side by side.

## F. Pharmacogenomics

16. Four columns: gene, drug, result, what it means (the widest). One line for each entry where the words allow it. Two groups in place of
    the column Class: "Guideline dosing" and "Information only, no dosing advice".
17. The result is the genotype and the phenotype in plain words. The positions, ClinPGx sentences, annotation numbers and levels leave the final report and
    stay on the tab.
18. The meaning says what it means for the drug and not what the gene does. Entries whose sentence names only a mechanism (GGH: "methotrexate
    polyglutamate breakdown; read together with FPGS") get a short sentence from the source they already carry. List every entry changed, old and
    new, in the handoff. No new claim without a source.
19. **NUDT15 contradicts itself**: "Normal Metabolizer ... no change of the starting dose" beside "*6 and *9: no caller yet. Not a negative result". Find
    out which is true for the position rs746071566, which `pgx_named_positions.tsv` says the engine reads. If it is read, the warning goes. If it is
    not, the meaning says "for the alleles read; *6 and *9 were not read". The same rule holds for every entry with a pending allele: the meaning
    never says more than was read.
20. The line "Drug response" of the summary names positions with a finding only. Today it also prints "rs7317112 A/A (the common allele)".

## G. Small faults seen in the screenshots

21. "AWGS" in the head is aWGS. "INV", "DEL" and the like are words: inversion, deletion. Gene lists have a space after the comma. Depth has one decimal
    ("4.5x"), a length of 40,507,584 bases reads 40.5 Mb with the exact number on the tab. The caption of the circle has two full stops ("arm..").
22. The summary line of copy number names the changes ("monosomy 7") and not only their count; with more than five it names whole chromosomes and arms
    first and counts the rest.

## H. Proof and rebuild

23. Tests on the constructed example for A to G, among them: an edit kept through a rebuild, an edit whose original changed, a removed
    section, the three circles with two rearrangements between opposite chromosomes, a drawing at 33 percent, page and command line equal. Full
    gate. Look at the pages yourself, on the screen and as PDF.
24. Rebuild the three reports under the guard. No alignment, caller, classifier or multiome run. The 16 known results hold.
25. Upload only as the laboratory permits in its own message. Update the handoff and push.
