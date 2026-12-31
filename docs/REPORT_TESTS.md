# Testing the case report

The report of a case is a page with tables a reader sorts, filters and ticks.
The tests below cover it. None of them is part of a pipeline run.

| what | how | needs |
|---|---|---|
| the logic of the tables (sort, filter, row keys, the selection, the final report; an internet address in a cell or a note held without its scheme; a compressed source read as the plain one) | `tests/test_report_engine.py` runs `report_engine.js` under node and the same rules in Python, on constructed tables | node |
| the builder (rows equal the source, every column reachable, starting view as the asset tables say, pages that open without a network) | `tests/test_report_builder.py` builds a constructed case, and holds the final report of the command line to the engine's | Python, node |
| a table shown as events (one row per event, made from the rows of another table by the ids the pipeline writes: which record leads, which end is side A, what an event group is, what a flag states, the links to the pages of both sides) | `tests/test_event_table.py` runs `bin/report_builder/event_table.py` on constructed rows | Python only |
| the form of a table (its asset tables and what the reader refuses; the made table held to one worked out by hand; the header line, the cards, the keys and the row of controls in the manifest; the check of a built report works the made table and the form out again; the controls read back from the filters the same way by the page's engine and by Python; the final report printed in the form, by the page and by the command line) | `tests/test_report_forms.py` builds a constructed case with a form | Python, node |
| the boxes of a filter row that take a number which need not be whole (a lowest value, a highest value): what the asset tables may say; step by step, the rows left and the values in force, by hand, by the page's engine and by Python; a number written the same way by both; the final report of a saved view | `tests/test_report_number_boxes.py` changes two controls of the made-up case of `tests/test_report_forms.py` | Python, node |
| the asset tables of the report as the repository holds them: every tab, part of a tab, card, table, column, form, control and style reads and hangs together; a row whose table cell names several tables stands for each; what the reader refuses, case by case | `tests/test_report_config.py` reads `assets/report_*.tsv` with the builder's reader, and copies of them with one thing changed | Python only |
| the step of the pipeline (it builds, moves the folder, then checks it; a report that fails the check fails the step) | `tests/test_report_case_step.py` runs the script of the module outside Nextflow on a constructed case | Python only |
| the pages of a table (which rows get a page, which rows share one, each kind of file on its own reads, the index the builder reads, how a page is finished) | `tests/test_igv_table_pages.py` runs `bin/igv_table_pages.py` and the script of its module on constructed tables, with a made-up tool in place of igv-reports, and builds a report from what comes out | Python only |
| what an IGV page packs (the bases it opens with, soft-clipped bases shown, no program line and no comment line in the header of its reads, the reads themselves untouched, the place a link names, the search for a path of the machine) | `tests/test_igv_page_parts.py` makes reads and a page of the shape igv-reports writes, finishes the page with `bin/igv_page_parts.py` and reads the reads back | Python with pysam |
| the page itself. A table shown as events: each Show button, each button of a lowest value, a whole number typed into each box, each quick button (it only fills the box), text that is not a number, Reset, a click on each heading that sorts, a row opened with its records and every other column of each, two IGV pages side by side, Include. A table kept as a grid: sort, filters, reset, the column chooser over every column. Then: a selection saved with the values in force and loaded again, the final report in the form with the values in force, an IGV link of a row, of a record and of a pair opens a page that draws at its place, no page contacts a host | `tests/test_report_browser.py` opens the constructed example in a browser without a screen, clicks and types, and holds what the page shows to the tables of the report and to the same rules in Python | the test environment |
| a table on which the reader chooses one row, the tables that follow it and the pictures of rows (the rules of the asset tables and what the reader refuses; the row a report starts on; the rows of a following table joined to the row they belong to, and the rows that belong to every choice; the check of a built report; the chosen row in the final report of the page's engine and of the command line, without any picture the reader did not include) | `tests/test_report_links.py` builds a constructed case with such tables | Python, node |
| before anything is ticked, the final report holds no row of any table. Every table of every tab, once: its tab shown, one row ticked and unticked with the final report gaining and losing that row, "Include all shown" and "Clear included". The row a reader chooses: the strip with its cards, lines and picture, the tables that follow, a row included under one row and not counted under another, without a question, and included again with the first. A plain table with a row of controls: every Show button, and every box of every kind (typed, its quick value, emptied). A row of a plain table opened: its columns under the headings of the form, every column once, the cells of the row. One row of every table ticked, saved, the final report with the sample, the chosen row with its lines, the values in force of every filter, the versions, and no section wider than a printed A4 page, the command line, opened again, cleared, loaded; a file whose rows belong to a row that is not chosen: not on the page, named in one line above it. A table whose columns follow the chosen row: the columns the page holds, the cells it draws and the value in force are those of that row, an included row stays included, and the final report prints its cells as they read for the chosen row. The pages of tools a tab shows whole: the frame holds no page before its tab is opened, then the first page of the view; each button puts its page into the frame; a link of one page to another is followed inside the frame | `tests/test_report_browser_tabs.py` opens the constructed example in a browser without a screen | the test environment |
| the layout and the drawings, at 1440 by 820 points: the tabs in one row, one line of controls above every table, the first finding on the first screen, the columns that hold the result in view; the cards of the case, six rows at the most, a tick there and on the tab the same; the genome, a chromosome, a gene, an exon, each opened by a click and held to the tables and the drawing files; another hypothesis at all levels; one event of every kind drawn as its model says; the circle, which follows the filters; every switch of a drawing with save, load, print and the command line, no trace of one that is off, and a selection from before there were switches | `tests/test_report_browser_drawings.py` opens the constructed example in a browser without a screen | the test environment |
| the tab Genes: the bar of filters (virtual panels, any and all of them, what a gene is used for, a part of its name, clear all), the genes left and the findings hidden, a gene clicked and its findings only, a gene without a variation and one that was not assessed, what is known of a gene, every heading sorted both ways, one state for a finding on both tabs, one state of the bar for the tabs Genes and Variants | `python3 tests/test_report_browser_genes.py` opens the constructed example in a browser without a screen | the test environment |
| `tests/test_report_browser_drugs.py` | the tab Pharmacogenomics: the groups of drugs, both tables, every state, one entry, one state for tick and exclusion, the statements in force |
| a file that arrives late: each table and each kind of drawing file held back in its turn, by a script in the page and not by a clock, while every part of every tab is opened; then the chosen hypothesis, its karyotype, the first chromosome and every word of the final report are those of the page that had every file, without an error; a selection loaded and saved, another hypothesis chosen and a change clicked before their tables are there | `python3 tests/test_report_browser_late.py` opens the constructed example in a browser without a screen | the test environment |
| the copies on the drawings: a dot for each bin in the colour of its copies under the chosen hypothesis, 1 Mb and 100 kb, the X of a man, the highlighted genes, a hypothesis near three copies | `python3 tests/test_report_browser_copies.py` opens the constructed example in a browser without a screen | the test environment |
| what the drawings are drawn from: the exons of both references, the models of the events (their kind, whether the orientation is settled, what is joined and what is not, the reading frame), the files under `data/drawing/`, the table of their rules | `tests/test_derive_transcript_exons.py`, `tests/test_report_drawing_data.py` | Python only |
| the parts of the tabs (every table stands in one part, or the builder stops and names it), the cards of the case, the table of the changes of copy number, a drawing of a saved selection (written anew from shapes and words; anything that loads, links or runs is refused) and where it is printed | `tests/test_report_parts.py` | Python only |
| the columns of a table that follow the row chosen in another (the copy state under every hypothesis of the copy number fit): the two rules of the asset tables and what the reader refuses; for the row the pipeline selected the columns are the table's own, for any other row what the script of the pipeline writes when that row is the selected one, cell for cell; a table without the columns gains them; a table that differs, a rules file not handed over, the scripts of the pipeline not found stop the build; a case without a copy number result; the check of a built report (a bent cell, a changed rules file); the files of a chosen row in the store; the final report of the command line | `tests/test_report_follow_columns.py` builds from the constructed example | Python only |
| the pages another tool wrote that a tab shows whole (`assets/report_page_views.tsv`): what the reader of the asset table refuses; each page copied byte for byte into the folder the table names, so that two pages of a tool that link each other still do; a page whose kind has no file reads "not run" with the reason; the check of a built report fails a page that was changed, that holds a path of the machine, that links a file outside the report or loads from an internet address | `tests/test_report_page_views.py` builds a constructed case with the pages of two made-up tools | Python only |
| a table shown as a browser (one line for a variant, a panel of further filters; the Variants tab): what the asset tables may say and what the reader refuses; the rows a list of ticks, a text and a typed number leave, by the page's engine and by Python on made-up states; the three states of a row (included, excluded with a reason, neither) and the tier in the selection; the pieces of rows an opened row is read from, and the check of a built report catching a piece that was bent or is missing; the final report in the cells of the form, the excluded rows with their reasons, by the engine and by the command line; no address with a scheme in any file of the report | `tests/test_report_variant_browser.py` builds a constructed case with such a table | Python, node |
| a junction with one end in a mobile element: inserted whole, forwards and backwards, with both edges called or one of them only in the reads; one edge alone, two places too far apart, a break of a rearrangement inside the element, a partner in a receptor locus; the tier of the event | `tests/test_mobile_elements.py` | Python, pysam |
| the risk group of a disease: the tables that are refused; made-up rules with the groups written by hand, and all combinations of the lesions of each panel that has such tables, found, not found or not read, against an oracle that reads the rules from the top; copies against what the hypothesis expects; a variant and a junction in each state, a locus under each of its spellings; the card in a browser under every hypothesis, the words beside the tier, the line over the germline candidates; without a disease group none of it; the share the laboratory measured in place of a missing one alone; the card in the final report only once it is included, on the page and by the command line | `tests/test_report_risk_group.py` | Python, a browser |
| the hotspots by their reads: one line for each hotspot of the published table with the reads of its change, none included at the start; every change in the opened line; an included line that no caller reports says so on the page and by the command line; the first tab names only a change above the normals that no caller has, and counts the others | `tests/test_report_hotspots.py` | Python, a browser |
| the lists of what the normals carry: when two places are one, for each of the five kinds; the classes; the regions that read low in every normal, found again under other names and edges; the receptor loci; the head and the checksum of a list; a place that was not read is not one that was not seen; the marks beside the rows of a sample, a normal read against the others only; the three things that always stay in view; without lists the step does not run | `tests/test_normal_lists.py` | Python |
| a report without the two methylation tools, and with one of them alone: it is built and passes its check, and says once why nothing of them is there | `tests/test_report_without_addons.py` | Python |
| the disease group of the sample sheet: the report opens on that virtual panel and says so, what lies outside is counted and one click away, eleven buttons on a laptop and on a phone; without a value nothing is said | `tests/test_report_disease_group.py` | Python, node, a browser |
| the bar of filters above Genes and Variants (`assets/report_filter_bar.tsv`, `assets/panel_virtual_panels.tsv`): what its table may say and is refused for, the genes and the rows each filter leaves, a cell that says nothing stays in view and is counted, what an included finding does when a filter hides it, the lines of the final report | `tests/test_report_filter_bar.py` works the filters out by the page's code and by Python on made-up rows | Python, node |
| the tablets of the outside services (`assets/report_tablets.tsv`, `assets/report_tablet_rules.tsv`): the words and levels, services that disagree, no record beside not asked and failed, the number of sources that say oncogenic, their words on the final report the same by the page's engine and by Python | `tests/test_report_service_tablets.py` | Python, node |
| the browser shape in the page, in both parts of the Variants tab of the constructed example: every control of the panel behind "More filters" (each list of ticks with the number of rows per value, a text, each typed number and its quick button, two together, Reset), each heading sorted both ways, every line (gene, change, share, reads, callers, tablets), every row opened (the services first, coordinates, transcripts, the link to its IGV page or the words that it has none, marks with their meaning, links out built from the asset table, copy buttons, the blocks of the services), a set of show buttons, the rows the tab starts without shown by one click and left out again, the list reaching the lower edge of the window with the opened row beside it on a wide window and below it on a narrow one, a row included, its tier, unticked and ticked again, a row excluded with a reason, the three states, "Include all shown" under a filter, "Clear included", "Clear all triage" after its one question, the final report cell for cell against the command line, the page opened again; what stands behind "How to read this" of every table. Then the same report built with a made-up table of 290,000 rows in the place of the table of every variant: the rows left by a tick, a text and a number, a sort, the last row, the wheel, a row opened, the number of lines in the page, and how long each took (it prints the times, and fails on a step slower than 20 s) | `tests/test_report_browser_variants.py` | the test environment |
| the page of the final report: what its asset tables may say and what is refused; the pieces of a cell; a hypothesis in words and as a circle; a page with nothing included, with one row of every table, with six of every table of findings, with another hypothesis; what the reader wrote; the page of the command line node for node that of the browser. The tests of the browser read the page through `tests/final_report_page.py` | `tests/test_report_sheet.py` | the test environment (node) |
| the final report on paper, from the browser and from the command line, with many rows of every table, long interpretations and drawings of every kind: the sizes of the text and of the labels in the drawings, nothing cut, no row, drawing or heading split between two pages, both printed the same | `tests/test_report_print.py` | the test environment (browser), `pdftotext` |
| a walk through the whole report: every tab and part, hypothesis, chromosome, region, event of the starting view, group, gene and entry opens without an error and without a request to the outside; the example holds every state of the drawing of the laboratory | `tests/test_report_walk.py` | the test environment (browser) |
| the blocks of figures of the Case tab and the others, the index of IGV pages, the links to published files: what the asset table of the blocks may say and what is refused; every figure held to the published files, read by code of the test; a run whose commit is not known; one row per page of the report and the rows that open it; the way from the report to each published file; a figure that is changed fails the check. In the browser: every link of a block opens its tab, what follows the hypothesis changes with it, an included row is counted, a page of the index draws, a file link is the file | `tests/test_report_overview.py` | the test environment |
| what a reader decides and writes: the three states of a row (included, excluded with a reason, neither) on every table of findings and on no other; the field for an interpretation under every included finding and the one for the case; the final report, on the screen, on paper and from the command line, with the excluded rows under their heading and nothing for an empty field; a selection saved, cleared and loaded; "Clear all triage" of one tab | `tests/test_report_triage.py` opens the constructed example in a browser without a screen | the test environment |
| the quality figures of a case: every figure held to the same value counted base by base and read by read; reads that say why they ended and reads that do not; a small made-up alignment counted by samtools and pysam beside mosdepth; the outputs of the old step unchanged by the flag; no word of a verdict | `tests/test_qc_figures.py` | Python with pysam, mosdepth, samtools |
| the Quality tab: the order, the cards, the four pictures (one dot per region at its height, the names, the loss, the region off the axis, the marked values, the classes, what lies beyond the axis), the pointer, a click to the row, another hypothesis, paper, 472 made-up regions | `tests/test_report_quality_tab.py` opens the constructed example in a browser without a screen | the test environment |
| the outside classifiers of the multiome add-on: their table, the two left out with the reason, the pin of their R environment, how the step asks for them | `tests/test_outside_classifiers.py` | Python only |
| what a run published and what its sample sheet states: files that are missing, empty or do not read; steps that do not run; the commit of the pipeline; the list of files; a file that arrives late; a stated value that reaches the table and no message; the page of the run, which holds links only; the order of the steps | `tests/test_pipeline_checks.py` runs `bin/pipeline_checks.py`, `bin/sample_sheet_row.py` and `bin/run_index.py` on made-up folders | Python only |
| the constructed example the repository carries (it still passes the pipeline's check after being unpacked elsewhere; nothing of a patient or of a machine is in it) | `tests/test_constructed_case.py` | Python only |
| the pictures the repository keeps (one of every tab of the constructed example, one more of the tab Variants with a line opened, three of the levels under the genome, one of every kind of event, one of its printed final report, one of an IGV page, and nothing else; the table beside them describes each file; the tool that takes them has no option that names a report, so it cannot be pointed at any other) | `tests/test_report_pictures.py` runs the comparison of `tools/report_pictures.py` on the folder and on changed copies of it | Python only |
| `tests/test_report_depth_axis.py` | the depth axis of the drawings of a chromosome, a gene and its exons: a line with its number at every half step on both sides, zero full and strong, the half steps next to it dotted in a colour of their own; lower only where a gene has no copies left; a point beyond the axis at its edge with a mark; one line of words where a gene has no informative site, and no empty frame |
| `tests/test_report_tool_pictures.py` | the pictures of the methylation tool (`assets/report_tool_pictures.tsv`, `report_tool_rows.tsv`, `report_tool_marrow.tsv`, `report_tool_lineages.tsv`, `report_tool_maps.tsv`): what the tables may say; only the tool's file of figures is read, at the one format and version, and another stops the builder; the page is no fallback; what is left out, by name; the markers and signatures that are shown nowhere; the marrow panel in each state and for each lineage, the rule on the stated share of blasts, of which only the outcome is handed on; no picture without a passed quality check, no signature the tool does not apply; every cell, marker, plot, map and population read back from the drawing against the file; the check of the report finds a changed value; the page, a switch for each, the final report from the browser and from the command line |
| `tests/test_report_order.py` | the order of the final report: where a drawing stands before anything is moved; a part, a drawing, a row and a line of the summary moved by the arrows with the keyboard and by the handle; what stays in its place; what stands under a row goes with it; saved, loaded, taken back; a selection saved earlier; a row that comes later; the command line in the order of the browser; nothing to move with on paper |
| `tests/test_report_final_tablets.py` | which tablets of the outside services the final report prints: the starting set of the table (`assets/report_tablets.tsv`, column `final`), the switches of a part, a click on one tablet of one variant, which of the two goes first; one without a record is not printed, one that failed or was not asked is; the line where one left out says otherwise than a printed one; the small print of what was consulted and is not printed; saved, loaded, a selection saved earlier, the command line; the grey of a low score for splicing |
| `tests/test_report_final_removed.py` | what the reader leaves out of the final report: an x at every line, section, row and drawing and none at a failed check; one question for a section with rows; the rows stay included; the bar names what is out and puts it back; "Remove empty parts"; saved, loaded, the command line equal to the browser (`tests/final_driver.py` drives the page) |
| `tests/test_report_final_edits.py` | what the reader writes over a text of the final report: every text but a failed check and the last line of the foot; the mark and the original on the screen; back to the original, one or all; pasted text without its marks, bold and italic; saved with the original; the original changed by another build: both shown, the reader chooses; the diagnosis and the interpretations typed where they print; the command line equal to the browser |
| `tests/test_report_final_small_print.py` | the small print of the final report: the abbreviations that occur on the page (`assets/report_abbreviations.tsv`), at once when the reader writes a word in or out; each can be left out and written over; the filters, the versions and the sources that are not printed stand on the tab Files; nothing is said of another build; the command line prints the same page |
| `tests/test_report_signatures.py` | the signatures of the methylation tool (`bin/report_builder/signature_rows.py`, `assets/js/report_signatures.js`, `assets/report_signature_words.tsv`, `report_signature_regions.tsv`): every kind of reading and word on invented signatures; "Not assessed" although the file holds a word and cutoffs; one limit; two ages that differ; what was not read, by design or not; the text of the tool where the table of words has no row; a changed cutoff, a word by hand, no number, an edit that waits; the builder and the page give the same for several hundred sets of edits; the tool's own tables: for every signature of every lineage one kind of reading (`tests/tool_signature_tables.py`, run in the environment of the tool, which it only reads; where the tool is not installed this part says SKIP); an edit on the tab stands in the final report, on paper, after saving and loading and from the command line; undo; a changed result is one line on the screen and nothing on paper |
| `tests/test_report_final_off_paper.py` | what the final report says on the screen and not on paper: an edit that waits (with the part it stands in and a button that goes to it), how a rerun follows another hypothesis, the drawing of the genome or the karyotype that is not included, a ticked hypothesis that is not the chosen one; what stays on paper and cannot be taken away by itself: who chose the hypothesis, the sentence at copy numbers of another hypothesis, what the word of a signature is that is read from the place among the reference cases; the line of the drug response; the command line prints the same and its log says the rest; once more on one processor | the test environment |
| `tests/test_report_final_no_copies.py` | the final report without copy number: the karyotype out and nothing to draw (no rearrangement, every arc left out, the circle asked for copy number only): no circle; with a rearrangement: the arcs and their names without the ring of the copies, and the sentence under them, which cannot be changed; the diagnosis on page 1, also typed there; one line on the screen with the reason; the three buttons keep the choice and the circle comes back as it was; the drawing of the genome, a chromosome, a gene and the large circle of a report that holds no copy numbers for them; the command line prints the same and its log says the rest; once more on one processor |
| `tests/test_report_final_other_choice.py` | rows included under one hypothesis, after another is chosen, for every table that follows a choice: no row, no box and no word of them on the page, on paper or from the command line; one line on the screen with a list and a button; the header and the counters; the page opened again in between; back again, word for word the page of before; an excluded row keeps its reason; all of it once more with the browser held to one processor |
| `tests/test_report_final_differs.py` | a selection made on an earlier report: another wording is silent; a result that differs, a row and a chosen hypothesis that are gone stand in one line above the page, on the screen only, with a list; printing and saving ask once; Accept stores the new values for good; the log and the last line of the command line; an edit over a changed original waits as before |
| `tests/test_report_final_circle.py` | the circle around the final diagnosis: the three choices and the one a report starts with, no arc through the diagnosis (two rearrangements between opposite chromosomes, a long diagnosis, a short event; fourteen arcs with the longest diagnosis the circle holds, and a longer one, which stands under it), a colour and a name for each event, the large circle off and brought back by its button; saved, and the same on the command line |
| `tests/test_report_final_sizes.py` | the size of the drawings of the final report: the buttons, the arrow keys and the drag of the handle, the least size; no word under 7 points on paper, cut or over another at 33, 50, 75 and 100 percent; two drawings of half the width in one row; saved, loaded, and the same on the command line |
| `tests/test_report_final_drugs.py` | the part Pharmacogenomics of the final report: four columns, two groups with a heading, genotype and phenotype in plain words, one sentence on the drug; a class of alleles that was not read is named; the summary names the position with a finding alone; a selection saved before the short columns existed prints the same |

A test that cannot find what it needs **fails and says what is missing**. It
does not pass in silence: a control that no test clicks looks exactly like one
that works.

## The constructed example

`tests/constructed_case/constructed_case.zip` is the report of a case that no
patient ever was. `tools/make_report_example.py` makes every part of it from a
fixed seed: three contigs of random sequence, reads written from them and
aligned, the rows of the tables cell by cell, the IGV pages by the pipeline's
own scripts, and the report by the builder. It is what is opened, clicked and
pictured in place of a patient's report, and it can be sent to anyone.

Unpack it and open `constructed_case/report/index.html`. The zip also holds
the files the report was built from, laid out as a run publishes them, their
kinds (`inputs.tsv`), the asset tables as they were, and what the pipeline's
check said.

To make it again, after a change to what the report shows:

```bash
python3 tools/make_report_example.py --work /a/folder/of/its/own \
    --tools-bin /path/to/awgs_sv/bin \
    --zip tests/constructed_case/constructed_case.zip
```

The maker builds the report in one folder, moves it and runs the pipeline's
check where it was moved to, as the step of the pipeline does. It then
searches every file for a path of the machine it runs on, opening what the
IGV pages carry packed (the reads of a page come with the header of their
alignment file, and that header names the commands that made it), and writes
no zip if it finds one.

The example is made again at the stops of a phase, not with every commit:
`tests/test_constructed_case.py` says, without failing, when the asset tables
have moved on since it was made.

`tests/constructed_case/pictures/` holds pictures of the example as the test
browser draws it, and nothing else: one of every tab as it opens
(`tab_NN_ID.png`, in the order of the page); one more of a tab whose table is
shown as a browser (Variants), with its first line opened
(`tab_NN_ID_opened.png`); a chromosome, a gene and a region without a gene
(`copy_number_*.png`); one event of every kind the example holds
(`event_*.png`); the printed final report, its pages side by side, with
findings of every tab, a row excluded with a made-up reason and drawings with
captions (`final_report.png`); and one of an IGV page the report links
(`igv_page.png`). `pictures.tsv` beside them says
what each shows, its size, and the zip and the build of the example they were
taken of. They are of the constructed example only; no picture of a patient's
report is ever taken. One tool takes them:

```bash
REPORT_TEST_ENV=/path/to/report_test python3 tools/report_pictures.py   # needs pdftoppm
python3 tools/report_pictures.py --check     # no browser: is the set right?
```

The tool has no option that names a report: it unpacks the zip of its own
checkout and opens that copy, so it cannot be pointed at any other report. It
removes from the folder every file that is not one of the set, so a picture of
a tab that no longer exists does not stay. The pictures are taken again at the
stops of a phase, as the zip is; `--check` says, without failing, when the zip
has been made again since.

Two of the browser tests (`test_report_browser.py`, `test_report_browser_tabs.py`) can keep a picture of each of their steps with
`--shots DIR`. That is for looking at a step that fails: the folder is one of
the maintainer's choice outside the repository, and
`tests/test_report_pictures.py` fails when a file that is not one of the set
lies in the repository's folder.

## The test environment

A conda environment of its own, used by the tests and by nothing else. It is
not `awgs_sv`, no step of the pipeline runs in it, and no report of a patient
is opened in it: the pictures and the clicks are of constructed cases only.

It holds:

| | version (24 Dec 2026) |
|---|---|
| Python | 3.12 |
| node | 22 |
| Playwright (Python) | 1.66.1 |
| Chromium, headless shell | the build Playwright 1.66.1 names |

How it was made (needs the internet once: conda-forge, PyPI and Playwright's
browser download):

```bash
ENV=/goast/leukemia_awgs_refs/envs/report_test
micromamba create -y -p "$ENV" -c conda-forge --override-channels python=3.12 nodejs=22 pip
"$ENV/bin/pip" install playwright==1.66.1
PLAYWRIGHT_BROWSERS_PATH="$ENV/browsers" "$ENV/bin/playwright" install --only-shell chromium
```

The browser is kept inside the environment (`$ENV/browsers`), not in a home
directory, so the environment is one folder (about 830 MB).

How the tests find it: the variable `REPORT_TEST_ENV` names the folder. When
it is not set the tests look in `/goast/leukemia_awgs_refs/envs/report_test`,
its place on the laboratory's server.

```bash
REPORT_TEST_ENV=/path/to/report_test python3 tests/test_report_browser.py
```

## Files of other projects

The report carries two files it did not write: the IGV viewer and the
Bootstrap stylesheet. They are kept once, under `assets/vendor/`, each with its
version, licence, source and checksum in `assets/vendor/VENDORED.tsv`. The
builder checks each against its checksum before copying it into a report, the
check of a built report checks the copy, and `tests/test_vendored_files.py`
checks the repository's copies.

To take a new version of one: fetch the package from the registry, verify the
download against the registry's own checksum, replace the file and its row of
`VENDORED.tsv` in one commit.

They are under `assets/` and not beside the builder because they are not code
of the pipeline. The gate that reads the pipeline's code for gene names and
sample labels does not read `assets/`; the viewer file would otherwise trip
it on drawing instructions that happen to have the form of a label.
