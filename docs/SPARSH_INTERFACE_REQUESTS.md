# SPARSH interface requests

For the maintainer of `patkarlab/sparsh` and `patkarlab/sparsh_multiome_dev`.
This pipeline calls both as pinned external dependencies and edits neither;
what it needs changed is written here to be passed on.

State on 22 Dec 2026: the multiome tool is wired as an optional step
(`--sparsh_multiome`, off by default; `modules/local/sparsh_multiome.nf`).
The pin is tag v0.5.9 (commit 785c7d7e), a separate checkout made for this
pipeline; the maintainer's working clone on the same server is not used. One
trial ran on a real hg38 alignment of the December run: exit 0, the tool's
methylation check passed, about 49 minutes with 16 threads on a busy server
(29 of them in the methylation extraction), 26 MB of output, nothing written
into the checkout.

State on 25 Dec 2026: the classifier (`patkarlab/sparsh`) is wired as an
optional step as well (`--sparsh`, off by default; `modules/local/sparsh.nf`,
steps SPARSH_PILEUP and SPARSH). The pin is tag v1.1.0 (commit ef4b8c06), a
separate checkout beside the one of the multiome tool. Its environment was
made from `envs/sparsh.yml` of the pinned commit (Python 3.13.18, PyTorch
2.15.0 built for the processor, samtools 1.25, modkit 0.6.1, minimap2 2.31).
The model folder 0.4.0 is a copy of the one on the laboratory's server and
agrees with its own `SHA256SUMS`; the reference is byte for byte the
`hg19_main.fa` of the README. `tests/run_all.sh` in that environment: eight
test files pass, one does not (request 12). One trial ran on a real hg38
alignment of the December run (25.5 million reads): 26 minutes with 32
threads, of which 18 in the alignment to GRCh37, 3 in the pileup, 3 in the
conversion and under one in the prediction; nothing written into the
checkout.

State on 26 Dec 2026: the pin of the multiome tool moved, at the laboratory's
request, from tag v0.5.9 to commit 0617b884 (the head of the branch
`wip/hotspot-reads-25dec` on that day, the newest commit whose `VERSION`
reads 0.6.5). It carries no tag, so request 3 stands. A new checkout was made
beside the old one; the weights folder was made again for it by the tool's
own `scripts/setup_weights.py` (131 files, 2.6 GB) and has its own checksum
table. Nothing was written into the checkout or the weights folder by three
trials on a real sample.

State on 28 Dec 2026: the pin of the multiome tool moved, at the laboratory's
word, from commit 0617b884 (0.6.5) to the tag v0.6.8, which leads to commit
d7c0400e. Request 3 is met by it. A new checkout stands beside the old one;
the weights folder was made again by the tool's own script and holds the same
131 files, byte for byte. The old checkout and its weights stay until the
laboratory has accepted the results. For the panel AL_v2 the tool is now given
only the reads outside the targets (`docs/HANDOFF_2026-12-28_report_v2.md`,
section 9). Every place the column descriptions name was read again at the new
commit: the words are the same, and two headings of the page moved to another
file.

## What the pipeline relies on (please keep stable, or tell us before it changes)

1. `run_bam.py --sample_sheet <one row> --bam_build --reference
   --weights_root --modkit_bin --samtools_bin --threads --device cpu
   --out_dir` (26 Dec 2026, at 0.6.5), and `--no_ichorcna` (25 Dec 2026):
   the pipeline has its own copy number steps, so the add-on skips the
   tool's ploidy fit and allele scan unless `--sparsh_multiome_no_ichorcna
   false` is given. The sheet is tab-separated with the columns `sample`,
   `bam` and, where the pipeline's sample sheet states them, `blast_pct` and
   `age_years`; a value that is not stated has no column. The sheet is
   written inside the task from the step's environment and removed when the
   tool has ended (request 18).
2. `<out_dir>/<sample>/<sample>.summary.json` (the sheet form puts the
   sample's files one folder down) with `qc.qc_gate.passed` (true or false)
   and `qc.qc_gate.message`. The pipeline's status row is "assessed" or
   "not assessed: <that message>".
3. Exit code 0 when the methylation check fails (the pipeline does not pass
   `--strict_qc`: a sample that cannot be assessed is not a failed run).
4. Nothing is written into the tool's own folder during a run (the pin check
   refuses a checkout with an added or changed file). Bytecode is switched
   off by the pipeline (`PYTHONDONTWRITEBYTECODE=1`).

Of the classifier, at tag v1.1.0:

5. The step scripts and their options: `scripts/bedmethyl_to_csv.py
   --bedmethyl --manifest --sample --out --strands both`,
   `scripts/ont_coverage.py --run <model folder> <csv> --output`,
   `scripts/predict.py --model_dir --samples --output_dir --device cpu` and
   `scripts/report.py --predictions_dir --output_dir`.
6. The commands of the steps `bam` and `methylation` of
   `scripts/run_sample.py` for reads aligned to another reference (primary
   records back to unaligned reads with `samtools reset`, `samtools fastq -T
   MM,ML,MN`, `minimap2 -ax map-ont -y`, sort, index, the count of primary
   records; `modkit pileup --modified-bases 5mC 5hmC --combine-mods --cpg`).
   The pipeline writes them out itself, as one stream (request 10).
7. `prediction/predictions.csv`: one row per sample, a column `file`, and a
   column `note` that is empty when the reads cover enough of the model's
   sites and says what is wrong otherwise. The pipeline's status row is
   "assessed" or "not assessed: <that note>". `prediction_info.json` beside
   it.
8. `report/cases/`: one page per sample that holds everything it shows and
   has exactly one link, to the tool's list of the samples of a run, written
   as `<nav class="nav"><a href="../index.html">All samples</a></nav>`. The
   report of a case carries that page of the one sample alone, so the step
   takes that link out and stops if the page holds any other link or loads
   any other file (25 Dec 2026).

For the report of a case (25 Dec 2026), from the two summaries, by these
names. A name that is missing reads "not stated" in the report; none of them
stops a run.

- the classifier, in the row of the sample of `prediction/predictions.csv`:
  `reported_call`, `reported_level` (subtype, no_subtype, family, provisional,
  lineage, none), `confidence`, `family_prob`, `lineage_prob` (the score shown
  is the one of the level the call is reported at), `prediction`, `top2_class`,
  `top2_prob`, `family`, `lineage`, `coverage_pct`; and `model_name` of
  `prediction/prediction_info.json`.
- the multiome tool, in `summary.json`: `step4_class_call_row` (`class`,
  `family`, `lineage`, `reporting_tier`, `probability`),
  `clinical_signatures.consensus_diagnosis` (`consensus_call`,
  `consensus_confidence`, `concordance_tier`), `gate_lineage`,
  `methylation_reader.route`, `methylation_reader.pileup_settings_verified`,
  `qc.genome_build`; the tables and the pages of point 13.

Of the two together (25 Dec 2026):

9. `run_bam.py --sparsh_predictions <folder>`, where the folder is the
   `prediction` folder that `scripts/predict.py` of the classifier wrote
   (`predictions.csv` with its column `sample`, `prediction_info.json`).
   When both steps run, the pipeline hands the classifier's folder of the
   same sample to the multiome tool, unless
   `--sparsh_multiome_predictions false` is given. Tried at the two pins on
   one real sample: the tool reports "loaded=1/1 samples", takes its lineage
   from the classifier's call (`gate_lineage`, source SPARSH) and reads its
   lineage-bound patterns, which without predictions read "not applicable";
   its class-call row and its consensus did not change.
10. `run_bam.py --bam_build hg19 --reference <GRCh37>` on the reads the
   classifier's step aligned to its reference (26 Dec 2026): one alignment
   per sample when both steps run, and the multiome tool's own extraction
   from it. The classifier's step keeps that alignment in the work folder
   and the multiome step reads it, unless `--methylation_shared_alignment
   false` is given. The tool's positions, its split-read screen, its cover
   and its marrow population view are then on GRCh37. Until 26 Dec 2026 the
   multiome step read the classifier's pileup as well (`--modkit_pileup`);
   at 0.6.5 that costs every signature reading (request 15), so the
   laboratory decided for the tool's own extraction. Requests 13 and 15
   stay open: one pileup could serve both tools again once the tool gives
   its readings for a pileup it can verify.
11. The tool's log on standard output and standard error only, line by
   line: the pipeline pipes it through a mask for the stated values before
   any log is written (request 17).
12. Paths in the result files only as values of data: in the summaries, the
   lists, the log, and the data object of the batch page. The pipeline
   strikes the folders of every absolute path from the copies it publishes
   (`bin/server_paths.py`; request 19): a path inside the output folder
   becomes the path from that folder, any other keeps its last name. Three
   things follow for the tools. The sample's own page
   (`<sample>.expr_report.html`, and every page of the classifier) is never
   rewritten, so a path in it stops the step. The batch page is rewritten
   only where the text between its tags stays as it is; if a path ever
   stood in its wording, the page would be left out of what is published
   and the status row would say so. A path inside a binary table or an
   archive also stops the step. At each change of a pin the batch page is
   compared in a browser before and after (the page as written stays in the
   work folder of the step): on 26 Dec 2026, at 0617b88, it reads the same,
   with no error and no request to anything outside.
13. For the Methylation tab of the report of a case (26 Dec 2026, at
   0617b88). The tab shows the tool's pages whole, in a frame, from the
   report's own folder, and below them the tool's tables as the tool wrote
   them.
   - The pages: `<out_dir>/<sample>/<sample>.expr_report.html` and
     `<out_dir>/<sheet stem>_batch_report.html`. Each is one file that loads
     no other. They link each other by `../<sheet stem>_batch_report.html`
     and `<sample>/<sample>.expr_report.html`; the report keeps the two
     files in the same two folders, so the links hold inside the report and
     without a network. Any other link to a file, and any internet address,
     fails the check of the report. The text of a script that writes a link
     when it runs (`<a href="${href}">`) is not taken for a link. The
     classifier's page of the sample (point 8) is the third page of the
     frame.
   - The tables, each with the columns that name one row:
     `<sample>.class_call.tsv` (class, family, lineage),
     `<sample>.markers.tsv` (marker, gene), `cohort_signature_rows.tsv`
     (signature) and `<sample>.virtual_rnaseq_tpm.tsv.gz` (gene_id). A row
     must stay named by those columns; a column may be added without notice,
     and is then listed in the report under its own name.
     `<sample>.hotspot_reads.tsv` and `<sample>.populations.tsv` are no
     longer read (29 Dec 2026): nothing on mutations is taken from this
     tool, and the marrow panel stands in the file of figures.
   - The file of figures, `<sample>.figures.json` (from 0.6.8), and no
     other source, for the pictures. The report reads format
     `sparsh_multiome_figures` at formatVersion `1` and stops at any other
     value, naming both. It relies on the names `sample`, `signature_rows`
     (`all_rows`: the signatures shown, with their labels), `sig_detail`,
     `vipt`, `ellipses`, `gates`, `vip_ref_map`, `vip_placement` and
     `marrowPanel` (`status`, `gate_lineage`, `table_kind`, `lines`,
     `thymus_type_t`, `abnormal_b_word`, `picture`). A picture whose name is
     missing is left out and said to be.
   - The meaning the report gives each column is the tool's own wording,
     with file and line (`assets/addon_column_descriptions.tsv`), read at
     the pin. Request 20 asks for one file that says it.

## Requests

1. **README and code disagree on the methylation reader.** The README of
   v0.5.9 says the default is the pysam reader; the code's default is
   `--backend modkit`, which stops without `--reference` and a modkit binary.
   Please bring the README in step, and say which reader the model was
   validated with.
2. **Version and commit in the summary.** `summary.json` holds the modkit
   version but not the tool's own version or commit. The pipeline reads the
   version from the checkout's `VERSION` file instead; a field in the summary
   would let the result carry it on its own.
3. **A tag for every released state.** (Met on 28 Dec 2026: v0.6.8 is a tag.) The pin is a tag. On 22 Dec 2026 the
   working clone's `VERSION` read 0.6.0 with no tag; the newest tag was
   v0.5.9. The pipeline moves its pin only to a tag.
4. **Weights manifest.** The weights folder (72 files, 2.6 GB) has no
   checksum list of its own, and the tool chooses some files by pattern. The
   pipeline keeps a copy of the folder and checks every file against its own
   table (`assets/sparsh_multiome_weights.tsv`), refusing a folder with an
   extra file. A manifest written by `scripts/setup_weights.py`, naming the
   files a given version reads, would replace that table.
5. **Environment.** The installed environment used here
   (`sparsh_multiome_v043`) holds the Python packages of
   `envs/sparsh_multiome.yml` but neither samtools nor modkit, and its
   editable install points at the working clone. The pipeline passes samtools
   and modkit 0.6.4 by path from two other environments. The brief asks for
   an environment built from the pinned commit's own file; that needs
   internet access, which this server does not have from the pipeline's
   account. Please build one from the tag, or tell us which existing
   environment is the reference.
6. **Empty `bam_staging` folder** is left in the output folder (with a
   sample sheet, in the folder of the sample); the pipeline removes it. Not
   needed when the input is one indexed file.
7. **Run time.** The modkit extraction is the long step (29 minutes of 49).
   If a pileup restricted to the model's CpGs can be passed in
   (`--modkit_pileup` exists), please state the exact modkit command and
   settings the tool accepts as verified, so the pipeline can make that file
   once and share it with SPARSH.
8. **Adaptive sampling.** The brief's question is still open and is the
   maintainer's and the laboratory's to answer on cases with a gold-standard
   diagnosis: off-target reads only, all reads with on-target CpGs brought
   down to the genome-wide depth, or all reads as they are. A flag that takes
   a BED of regions to leave out, or to bring down to a stated depth, would
   let the pipeline run all three without preparing three alignments.
9. **An option that skips the split-read rearrangement screen** (25 Dec
   2026). At v0.5.9 no option does: `screen_bam_structural_rearrangements`
   runs whenever an alignment is given, and only a stored
   `<sample>.structural_sv.json` that matches is read again. The pipeline has
   its own junction callers, so the screen is work done twice: 6 to 13
   minutes per sample of the December run.
   30 Dec 2026, read and measured at v0.7.0: still no option. The screen took
   332, 166 and 273 s of 1,390, 939 and 1,226 s for the three samples of the
   timed run, so between a sixth and a quarter of the tool's time, and nothing of
   it is used: the pipeline tells the reader that what the tool says of
   rearrangements means nothing on the reads it is given. The step is the last
   of the longest chain of a run, so every second of it is a second of the
   run. Asked for: `--no_sv_screen`, with the summary saying "not run" where it
   now says what the screen found.
10. **An option of the classifier's sample runner that leaves out its copy
   number step** (25 Dec 2026). `scripts/run_sample.py` at v1.1.0 demands
   one of `--panel` and `--no_panel` and always runs `scripts/karyotype.py`.
   The pipeline has its own copy number steps, so it cannot call the runner
   and calls the step scripts one by one instead, with the runner's
   alignment and pileup commands written out in its module. With such an
   option the module would be one call of the runner.
11. **Methylation calls on GRCh38** (25 Dec 2026). The classifier places the
   array's probes on GRCh37 only (`MAPINFO_37`), so every sample of this
   pipeline is aligned a third time, to GRCh37, for this one step: 18 of the
   26 minutes of the trial, and a temporary alignment as large as the hg38
   one. The manifest holds the GRCh38 position of each probe as well. If the
   model may be given calls placed by those, please say so and give
   `bedmethyl_to_csv.py` the choice; the pipeline's hg38 alignment would
   then serve and one pileup could be shared with the multiome tool.
12. **One test of the classifier fails here**: `tests/test_karyotype_count.sh`,
   sub-test `rerun_skips` (the second run of `jobs/karyotype_count.sh` is
   expected to skip three samples). The other eight test files pass. The
   failing part belongs to the batch job of the copy number counting, which
   the pipeline does not call.
13. **One pileup that both tools call verified** (25 Dec 2026). The two
   pinned pileup commands differ in one setting. The multiome tool fixes
   `--filter-threshold 0.70` and calls a pileup verified only when a header
   or a side file states that value; the classifier's command leaves the
   threshold to modkit (0.72 on the one sample tried). So the classifier's
   pileup, which is the only one both can read, is marked "from outside,
   settings not verified" by the multiome tool, and
   `--require_verified_pileup` would refuse it. On the one sample tried the
   tool's class-call row kept its family and tier (probability 0.9694 with
   its own pileup, 0.9614 with the shared one) and its consensus call was
   the same. Please either bring the two commands to one threshold, or let
   the multiome tool accept the classifier's documented command as a named,
   verified setting.
14. **An option that skips the single-read hotspot check** (26 Dec 2026).
   At commit 0617b88 (`VERSION` 0.6.5, branch wip/hotspot-reads-25dec)
   `--run_hotspot_only` runs the check alone; no option leaves it out.
   Request 9 stands as written: no option leaves the split-read screen out
   either. The pipeline calls small variants and junctions itself, so both
   are work done twice. On the one sample tried the screen took about 4
   minutes 20 seconds of a 13 minute run, and the hotspot check under 2
   seconds.
15. **Signature readings with a pileup read from a file** (26 Dec 2026). At
   0.6.5 `evaluation/signature_rows.py` gives the transcriptomic signature
   readings only for the extraction route `modkit`. A run given
   `--modkit_pileup` has the route `modkit_pileup_file`, whether or not the
   pileup's settings are verified, and every row reads "not assessed: this
   run's methylation input is not the one these readings were checked on":
   32 of 32 rows on the one sample tried, where the tool's own extraction
   reads 13 of the 32. So the one pileup shared with the classifier
   (requests 7 and 13) now costs the signature readings. Please say whether
   a pileup made with the tool's own settings, and shown to match them, may
   count as the checked input.
16. **The marrow population view on GRCh38** (26 Dec 2026). With reads on
   GRCh38 the view is left out ("the marrow reference uses hg19
   coordinates, and coordinates are not converted"). The pipeline's own
   alignment is GRCh38. The view is computed here only when the classifier's
   GRCh37 alignment is kept and handed over.
17. **Stated values in the log** (26 Dec 2026). The line `[MarrowViewCheck]`
   writes the stated blast percentage, and its difference from the summed
   shares, to the log. The laboratory keeps stated clinical values out of
   log lines, so the pipeline has to strike them from the tool's log before
   the log is kept. Please leave them out, or put them behind an option.
18. **The age only through a sample sheet** (26 Dec 2026). `--blast_pct`
   exists for one sample. The age can be given only as a column of
   `--sample_sheet`, which is the cohort form: a batch page, cohort tables,
   and the sample's results one folder down. An option beside
   `--blast_pct`, or a small file for both values, would let one sample be
   run with both stated and neither on a command line.
19. **Paths of the server in the result files** (26 Dec 2026). The summary
   holds absolute paths of its inputs and of its own outputs (17 lines on
   the one sample tried). So do the marrow population file, the cohort
   summary of the predictions, the batch page and the lists under
   `classifiers/`. On this server such a path holds the sample's label. The
   pipeline publishes copies with the paths struck out (point 12 of the
   list above); relative paths, or an option, would make that unnecessary.
   The sample's own report page holds none. The classifier does the same in
   `prediction/prediction_info.json` (the folder of the model and two files
   of it) and in its log.
20. **A description of the columns of each table** (26 Dec 2026). The case
   report shows six tables (four since 29 Dec 2026) of the tool as the tool wrote them and gives each
   column the tool's own description. No file of the tool describes the
   columns, so the words were collected from its documents, the help of its
   options, the comments of its code and the headings of its page: 71
   columns, of which 49 have a sentence that describes the column, 6 have a
   heading or a label only, 7 are described only where the value is given
   to the tool (`sample`, `stated_blast_pct`), and 9 have no words at all:
   `negative_bound_undiluted` and `negative_bound_previous` of the markers,
   `rnaseq_class` and `coding_tpm` of the predicted expression,
   `marker_flag` of the class call, `gene`, `strands` and `read_names` of
   the hotspot reads, and `cell_type` of the populations. A table of
   columns and meanings beside the code (one row per table and column)
   would let the report read them at each pin without anyone reading code.
21. **Places where a document or comment and the code say different
   things** (26 Dec 2026, read at 0617b88; the pipeline changes nothing for
   any of them and shows the tool's cells as written):
   - signature rows per sample: "28 per sample" in the docstring of the
     writer (`run_bam.py:2386`), "30 expression + Jung84 + Borssén CIMP =
     32" in the row builder (`evaluation/signature_rows.py:3362`); the
     table holds 32;
   - `row_marked` of the signature rows: the rule is given in a docstring
     (`evaluation/signature_rows.py:2340`), and every row is built unmarked
     (the same file, lines 3227 and 3260), so the cell always reads "no";
   - `marker_flag` of the class call is always written empty
     (`run_bam.py:1445`);
   - the populations table "for the report's Marrow population view panel"
     (`evaluation/marrow_population_view.py:12`), and "Marrow Population
     View is omitted from the HTML report"
     (`evaluation/integrated_report_html.py:23`);
   - `negative_bound_frozen` of the markers: "filled on every row"
     (`evaluation/constants.py:2004`), and `None` for a marker without a
     line (the same file, line 1057); read in the code, not seen in an
     output;
   - `fold_std` of the predicted expression is written as zeros when the
     table is made again from stored predictions (`run_bam.py:3614`).
22. **The date received, when none is given** (28 Dec 2026, read at d7c0400e).
   The sample sheet may name `patient_id`, `sample_type`, `date_received` and
   `sex`. The pipeline hands over none of them. Without `date_received` the
   tool writes the day of the run into the summary under that name
   (`record_sample_sheet_header_fields` in `run_bam.py`), and its page shows it
   as the date received. An empty field would be right: the day of the run is
   not the day the sample came.

23. **The readings of the marrow population view and of the marrow panel one
   after the other** (30 Dec 2026, measured at v0.7.0). After the extraction and
   the expression the tool reads the same alignment three more times, one
   reading after another: for the rearrangement screen (request 9), for the
   population view (253, 197 and 221 s with its fit) and for the marrow panel
   (345, 173 and 284 s). None waits for a result of another. Side by side, with
   the same results, they would take the time of the longest, and together with
   request 9 the tool would need about 13 minutes instead of 23 for the
   largest sample.

## Findings on the ploidy and allele engine (23 Dec 2026)

Written before this pipeline starts its own copy number steps, which are a
port of `evaluation/ichorcna_ploidy.py` and `evaluation/allele_balance.py`
at tag v0.5.9 (commit 785c7d7e), changed for the leukaemia panel. The port
lives in this repository and records the source commit for every function
it carries; the multiome tool itself is not edited and keeps running for the
methylation result. The five findings below came from reading the four
engine files and their five test files at the tag, from the tool's output on
the three samples of the December run of this pipeline (hg38, adaptive
sampling, 4.4 to 8.8x off target), and from the 104 stored runs of the
tool's own cohort on the server (read only; nothing there was changed).

Samples of this pipeline are named by lesion only. Cohort runs are not named
in this file: the table by cohort label is kept outside the repository at
`/goast/tmp/claude_phase1/cn/maintainer_cohort_choice.tsv`. Every statement
about a stored run describes the tool's own stored output; none of them says
which reading is the true one.

### 1. Tumour fraction on a flat genome and on normal samples

- On the sample of this pipeline with no large copy number change (mixed
  phenotype) the chosen fit prints tumour fraction
  0.77; its six hypotheses print 0.97, 0.61, 0.68, 0.77, 0.97 and 0.97.
- On the four stored runs of the two normal samples of the cohort (each in
  full and thinned) the chosen fit prints 0.88, 0.91, 0.87 and 0.86, with the
  call "Euploid / Copy-Neutral (46 chr)".
- Over the 54 stored runs with that call the printed tumour fraction runs
  from 0.76 to 0.94, median 0.87.
- Why this is not a measurement: when every bin sits at the baseline copy
  number, the expected ratio is 0 for any normal fraction, so the likelihood
  does not depend on it. The printed value is where the fit happened to stop.
- Asked: where no segment departs from the baseline, write the tumour
  fraction as not estimable (an empty value with a reason), not as a number.
  The port does this.

### 2. The fit with the lowest penalty was set aside by the two-copy rule in 23 of 104 stored runs

- In step 6 of `_apply_ploidy_choice_rule` a fit with more than half of its
  autosomes at two copies is preferred to any fit without such a majority,
  whatever the difference in penalty. The 30-point band applies only among
  the fits that have the majority.
- Stored field: `ploidy_choice.decision_reason` reads
  `most_2copy_autosomes_hypothesis_selected` and `primary_hypothesis_changed`
  is true in 23 of the 104 stored runs. In all 23 the fit with the lowest
  penalty was above 2.5n (2.9n to 4.3n).
- The penalty of the chosen fit above the lowest: 2.3 to 1,402, median 201;
  above 30 in 21 runs and above 100 in 15.
- The chosen fits have 45 to 56 chromosomes; 15 of them have 46.
- One of the 23 is a normal sample in full (lowest penalty at 4.00n, the 2n
  fit 4.7 behind).
- The same happened on the mixed phenotype sample of this pipeline: lowest
  penalty at 3.99n, the 2.00n fit chosen 131.6 behind.
- Not established: why a three- or four-copy fit scores better on these
  genomes. A higher ploidy offers more copy number levels close to the
  baseline; whether that explains the gaps has not been tested here.
- Asked: nothing in the interface. For the record of the port: a genome and
  its exact doubling predict the same depth and the same allele fractions,
  so the port reports the two as not distinguishable and writes the lower
  ploidy first by convention, and says that convention decided.

### 3. Comments against code on allele evidence, and a counter that always reads 0

- `evaluation/allele_balance.py` line 97 (comment): "advisory only; never
  vetoes or alters choice/label/vote". Line 1758 (docstring): "Informs the
  reader only; never changes hypothesis choice, labels, calls, or votes."
- `evaluation/ichorcna_ploidy.py` lines 3704 to 3713 remove from the choice
  every hypothesis whose allele reading has `argues_against_codes` and whose
  tumour fraction is at least 0.50
  (`DOUBLED_HYPODIPLOID_EXCLUSION_MIN_TUMOR_FRACTION`). The docstring of the
  same function (lines 3652 to 3654) describes this rejection correctly.
- The stored field `allele_balance.n_hypotheses_vetoed` is the literal 0 at
  lines 4370, 4880 and 5262. The real count is in
  `allele_balance.n_hypotheses_rejected_by_allele` (line 5264).
- `tests/test_allele_balance_karyotype.py`, lines 578 to 651, assert
  `n_hypotheses_vetoed == 0`, which holds whatever the code does.
- In the 104 stored runs and in the three samples of this pipeline
  `n_hypotheses_rejected_by_allele` is 0: the rejection has not acted on any
  stored result.
- Asked: bring the comments and the docstring in step with the code, and
  drop the counter that cannot change or fill it.

### 4. Bins that read low on this pipeline's hg38 reference in every sample

- The tool's ratio (`interactive_karyotype.log2_raw`) in the three samples
  of the December run, B-lymphoblastic / acute myeloid / mixed phenotype:

  | bin (GRCh38, start in Mb) | log2 ratio |
  |---|---|
  | chr6 at 29, 30, 31, 32 | -2.1 to -2.6 / -2.7 to -3.4 / -1.2 to -2.5 |
  | chr8 at 1 | -1.16 / -1.14 / -1.11 |
  | chr14 at 93 | -1.00 / -0.98 / -1.04 |
  | chr15 at 29 | -1.00 / -0.99 / -1.03 |
  | chr15 at 31 | -0.99 / -1.04 / -1.04 |
  | chr19 at 54 | -2.44 / -2.28 / -2.32 |
  | chr7 at 142 | -0.76 / -1.48 / -1.02 |

- The reference of this pipeline (`Homo_sapiens_assembly38.fasta`) carries
  261 alternate and 525 HLA contigs. Reads that align to them are missing
  from the primary chromosomes at these places. This is the likely cause for
  the first six rows; it has not been proven bin by bin. The chr7 bin holds a
  T-cell receptor locus, its values differ between the samples (the acute
  myeloid sample has lost one chromosome 7), and a true loss there is
  possible; it is listed for completeness only.
- Effect on the output: the karyotype lines of all three samples carry
  "focal deletion at 8p23, 2 Mb, probably homozygous"; two of them "focal
  deletion at 14q31, 3 Mb, probably homozygous"; two "focal deletion at
  15q11, 3 Mb"; one "focal deletion at 19q13, 1 Mb, probably homozygous".
- The engine hides two windows after the fit
  (`POST_FIT_HIDDEN_ARTEFACT_WINDOWS_BP`, lines 173 to 182: chr6 at 28 to 34
  Mb and the last bin of 4q). They stay in the bias fit and the
  segmentation. This pipeline's exclusion list for ichorCNA
  (`assets/ichorcna_exclude_hg38.bed`, eight regions, among them chr8 at 0 to
  2 Mb and chr15 at 28 to 32 Mb) is not read.
- Asked: an option that takes a BED of regions to leave out before the bias
  fit and the segmentation. The port applies this pipeline's list before the
  fit, and lists bins that read equally low in every sample of a run as
  candidates for that list.

### 5. The enrichment term describes the tool's own targets

- The bias fit includes `log2(sparsh_target_bp + 1000)`, linear and squared
  (`ichorcna_ploidy.py`, docstring at line 494, code at line 529). The column
  comes from the tool's bin table and describes its own CpG targets. No
  option takes another BED, and this panel's enriched intervals are neither
  left out nor corrected.
- Measured on the tool's own ratios, autosomal bins grouped by the bases of
  this panel in the bin (median log2 ratio, B-lymphoblastic / acute myeloid /
  mixed phenotype):

  | panel bases in the bin | bins | median log2 ratio |
  |---|---|---|
  | none | 1,928 | +0.017 / +0.045 / +0.009 |
  | under 100 kb | 85 | +0.018 / +0.052 / +0.014 |
  | 100 to 500 kb | 309 | +0.018 / +0.045 / +0.014 |
  | 500 kb or more | 101 | +0.035 / +0.061 / +0.035 |

- The shift is about +0.02 in the 101 fullest bins. Counting each read once
  at its start already removes most of the enrichment. For scale, a loss of
  one copy in 20% of cells is -0.15.
- Asked: an option that takes a BED of enriched intervals and builds the
  covariate from it. The port uses this panel's bases per bin.

## SPARSH (the classifier, `patkarlab/sparsh`): wired on 25 Dec 2026

Until 25 Dec 2026 `--sparsh` stopped the run at the start: no clone of the
tool was on the server. The five things then asked for are answered by the
tool itself at tag v1.1.0 and are written above: the tag to pin and the
checkout (state on 25 Dec), the commands that classify one sample and the
pileup they read (items 5 and 6), the resources and their checksums (the
state on 25 Dec; `assets/sparsh_weights.tsv`), the file that holds the class
and the probabilities (item 7), and what the tool writes when it cannot
classify (item 7: the column `note`).

The multiome tool's slot for the classifier (`sparsh_panheme_slot`) is
filled through `--sparsh_predictions` (item 9).
