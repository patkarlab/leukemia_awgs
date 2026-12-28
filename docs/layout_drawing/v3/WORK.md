# Third round on the report, 28 December 2026, after 77278e5

The laboratory has read the reports (v3 zip). This is what it asks for. `report_v3.html` in this folder shows it on an
invented case with the real gene panel; open it in a browser. The rules of `../v2/REMAINING_WORK.md` stay in force: general
rules only, no hard filter, clinical content in asset tables, no identifiers, new panel only, legacy identical, never `main`.
Commit and push after each part.

## A. Errors seen in the reports (first)

1. **A gene on a lost chromosome reads "NEUTRAL, 1.82 copies" and "No change is found".** The call is relative to the gene's
   own chromosome, the reader takes it as absolute. The heading and the finding line give the copies under the chosen
   hypothesis and why ("1 copy, because chromosome 7 is lost"), then the measured copies of the whole sample, then what is
   seen inside the gene "compared with its own chromosome". The word NEUTRAL is not shown alone anywhere on the page or in
   print. The same number of copies stands in the heading, on the gene button, in the Genes tab and in the drawing. Check by
   machine for every gene, hypothesis and sample. Explain the 1.82: if it is a relative value, it does not carry the word copies.
2. **A result that was not assessed prints the meaning of a deficient result** (G6PD: "Deficient: rasburicase is contraindicated").
   Rule for all entries: not assessed prints "Not assessed: no statement is possible from this test." and, for a prescriptive
   entry, "Use an established test before the drug is given." The general sentence is not printed beside such a result.
3. **CYP2C19 intermediate metaboliser prints the sentence for poor, rapid and ultrarapid metabolisers.** The table lacked that row.
   Add it after checking the CPIC voriconazole guideline (PMID 27981572): standard dose, no change because of this gene, if the
   guideline says so. General rule: where the phenotype found has no row of its own, a prescriptive entry prints "No sentence
   is held for this phenotype" and never the general sentence. A test lists every phenotype PharmCAT can give for the
   prescriptive entries that has no row.
4. **A finding is counted only when the genotype found is among the genotypes the source states** (FPGS rs1544105 C/T, stated for TT).
   Otherwise the state is "Other genotype": shown, no finding. Check all 65 positions, say which entries change.
5. No internal names in print ("listed in no_call_positions").
6. In the final report the switch "In the report" has a column of its own and does not push the sentence aside.

## B. Virtual panels and filters (points 1, 2 and 4)

7. `panel_virtual_panels.tsv` becomes an asset: virtual panels (Myeloid leukemia, Lymphoid leukemia, B-lymphoblastic,
   T-lymphoblastic, Lymphoma, Myeloma, MDS/MPN, Germline, Therapy resistance, Other) and what a gene is used for (mutated,
   lost or gained, rearranged, germline, drug response). It replaces the group buttons of the Genes tab and the group filter of
   the Variants tab. The next panel needs new rows and no code.
8. One filter bar, the same on Genes and Variants, with one state for both:
   - virtual panels, several at once, any of them or all of them;
   - used for, with "Driver genes" = mutated, or lost or gained;
   - minimum callers 1, 2, 3; minimum alternate reads 2 to 10 and a free number; minimum share;
   - hide synonymous; population frequency; hotspots;
   - oncogenic potential: any, one source, two or more sources that say oncogenic or pathogenic (OncoKB, ClinVar, ACMG of GeneBe,
     CancerVar tier I or II, OncoVI). "Likely" counts. AlphaMissense, REVEL and SpliceAI are shown but do not count;
   - for copy number inside genes: with a junction at both edges and an exon (starting view), or all;
   - find a gene; clear all filters; "n of N shown", and how many the filters hide.
   A finding with an unknown value is never hidden without being counted there. An included finding stays in the final report
   when a filter hides it, and the bar says how many included findings are hidden.
9. The former detailed filters stay behind "More filters". The filters are saved with the selection.
10. Every column of both tables sorts by a click on its heading, both ways. A click on a gene shows its findings only.
11. The Variants tab has one line for each variant, no cards: include, gene, change with consequence, share, reads, callers,
    tablets. The exclude control stays, small. Coordinates, transcripts and the CAVA line move into the opened record.

## C. Outside services as tablets (point 5)

12. In every line, on Genes, Variants and Germline, and in the small variant table of the final report: hotspot, OncoKB, ClinVar, ACMG
    (GeneBe) with its criteria on hover, CancerVar tier, OncoVI, AlphaMissense, REVEL, SpliceAI, population frequency.
    Red: oncogenic, pathogenic, tier I. Pale red: likely, tier II, or a damaging score. Yellow: uncertain. Green: benign. White with a
    dash: the service has no record. "Not asked" or "failed" is a state of its own and never looks like no record. The
    thresholds and colours stand in a rules table with their source. The words carry the meaning, not the colour alone.
13. Tablets take the values already fetched and cached. A click on a line opens the full record, services first. Where services
    disagree, all are shown and none is chosen.
14. Sorted first by the number of sources that say oncogenic or pathogenic. The sort is a view, not a classification.

## D. Copy number by gene (point 3)

15. Depth axis from -2 to +2 with lines at 0, 0.5, 1, 1.5 and 2 on both sides, each with its number; 0 a full strong line; +0.5 and
    -0.5 dotted and in a colour of their own. The axis goes lower only where a gene has no copies left; a point outside is
    drawn at the edge with a mark. The same on the exon drawing, the true scale drawing below it and the chromosome drawing,
    on the page and in print.
16. The empty B-allele frame goes. Where a gene has no informative site, one line says so.

## E. Pictures of the methylation tool (point 6)

17. Drawn by our report, not copied: a) the genes most over- and under-expressed, 100 up and 100 down, from the table
    methylation_expression (z-score and log2 fold change are there today); b) the signature heatmaps, sample placed among the
    reference cases in order of score; c) virtual immunophenotype, virtual flow plots, reference map, and the marrow
    populations.
18. The figures file of 0.6.8 holds sig_detail with the reference cases, their scores and z-values. The tool's page at the
    present pin holds the same data in window.__REPORT_DATA. Read them through one reader with the key names of the figures
    file, so that the move to 0.6.8 changes the source only. If a key is missing at 0.6.5, leave that picture out and say
    which.
19. A picture is shown only when the tool's quality check passed and the signature applies to the lineage. Blue low, red high, with
    a scale. A check compares drawn values with the file. Each picture has its own switch for the final report. Beside each:
    "Research use only: this result does not feed the classification."

## F. Order of the final report (point 7)

20. Every section and every drawing is a block that can be moved: by a handle, by arrows for the keyboard, and "to the top". A
    drawing can stand anywhere, also above the first section. In the starting order the drawing of a rearrangement stands directly
    below the table of rearrangements, and that of a copy number change below the copy number section.
21. Rows inside a section can be moved the same way. The order is saved with the selection, "Standard order" restores it, and print
    follows it, in the browser and on the command line. The title, failed checks, the reviewer line and the small print keep
    their places. Selections saved earlier still load.

## F2. Tablets in the final report (added 28 December, evening; after F, before G)

The laboratory likes the tablets. On the tabs all of them stay. The final report prints fewer, and the reader decides which.

26. `report_tablets.tsv` gets a column for the starting set of the final report, one for each table:
    - small variants: Hotspot, OncoKB, ClinVar, CancerVar, OncoVI;
    - germline candidates: ClinVar, ACMG, Population.
    The others start switched off. A change of the starting set is a change of the table, no code.
27. Above the small variants and above the germline candidates of the final report stands one row of switches, one for each tablet,
    for all variants of that section. Beside it "Starting set" and "All". The row is on the screen only, never on paper.
28. One tablet of one variant is taken out by a click on it and put back the same way. On the screen it stays, pale and struck
    through; on paper it is absent. The choice for one variant goes before the switch of the section, both ways.
29. A tablet with no record is not printed. A service that is switched on and failed or was not asked is printed as such, because a
    missing answer is not a negative one.
30. Nothing is hidden unseen. Where a tablet left out says the opposite of one that is printed (oncogenic or pathogenic against
    benign, or conflicting), the screen says so beside the variant; the reader decides. The small print has one line with the names
    of the sources consulted and not printed. The tablets left out change neither the number of sources, the sort nor the filters.
31. The choices are saved with the selection. Browser and command line print the same. A selection saved earlier loads with the
    starting set. Tests on the constructed example for 26 to 31, with a variant whose services disagree and a service that failed.
32. A low SpliceAI score is grey, not green, on all tabs: it says that no change of splicing is predicted, not that the variant is
    benign.

## G. Proof and rebuild

22. Tests for every part on the constructed example, which gets a gene on a lost chromosome, services that disagree, a service that
    failed, and each phenotype case of part A. Full gate. Look at the pages yourself at 1280, 1440 and 2560 points.
23. Rebuild the three reports under the same guard. No alignment, caller, classifier or multiome run. The 16 known results hold.
24. Upload only as the laboratory permits in its own message.
25. Report by lesion, no genotypes: how many small variants remain for "Driver genes, 2 callers, 5 reads, synonymous hidden" in each
    sample; what A1 and A4 changed. Push pictures of the constructed example, update the handoff, stop.
