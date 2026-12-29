# Handoff, 27 Dec 2026: the report phase, stopped at Stop 4

**The reply to Stop 4 came and its work is done.** Sections 1, 6, 7 and 8 are replaced by
`docs/HANDOFF_2026-12-27_report_phase_end.md`; sections 2 to 5 stay in force.

Written for a reader who has only this repository and the disks of the server (gandalf, user hemat).
Read this file whole, then `docs/OVERHAUL_BRIEF.md` (untracked, on the server only) and the earlier
handoff notes in `docs/` for the phases before this one.

**Do not start any work before the laboratory head (the user) has replied to Stop 4.** What comes
after the reply is in section 7.

Samples are never named. The three validation samples are called by lesion, always in this order:
**B-lymphoblastic / acute myeloid / mixed phenotype**. A triple "a / b / c" in this file is in that
order.

Limit of everything reported here: **regression only**. Result sets already on the server are
replayed before and after each change and every call gained or lost is reported. Which calls are
true is for the user to judge. Say so in every handoff.

---

## 1. State

- Branch `overhaul/v0.2`. **Origin holds the commit that adds this file; before it, eef84b5.**
  `main` on origin is untouched at d819ba6 and has never been pushed to, merged or rebased onto.
- Working tree clean but for three untracked items that are never committed:
  `docs/OVERHAUL_BRIEF.md`, `docs/design/`, `nextflow.config.bak_pre_parmask_v2`. Ignored `*.bak`
  files are left alone.
- At eef84b5: 105 of 105 test files pass, lint 92 files without error, stub run 323 tasks, both stored
  replays identical to the commit before, panel gates 0 open findings (23 accepted exceptions), code
  symbols 6 hits against a ceiling of 6.

### What the report phase has delivered

The approved plan of the phase is kept at
`/goast/leukemia_awgs_refs/handoff_2026-12-27/plans/plan_report_phase_2026-12-24.md`; the plan of the
small-variant build at `.../plans/plan_item10_small_variants.md`. The binding list at the top of each
wins over its sections.

| Part or stop | Delivered | Commits (first to last) |
|---|---|---|
| Part 0, Stop 1 | Junction id and exchange id columns (two grouping rows); merged translocation table unchanged; versions table; table of published files and report inputs; named-junction rule | c24075b to 739544b |
| After Stop 1 | Named-junction rule revised (molecule condition kept, caller condition waived); type check; run-mate and stored-set fact columns; a run names its commit | 38055a1 to 74a8dcb |
| Part A, Stop 2 | Table engine, builder, page with one selection, check of a built report, report step with inputs through channels, IGV pages of duplications, the constructed example and its pictures | 31403cc to 6e59dac |
| Stop 2b | Rearrangements tab redone in the form of the myeloma report on the new engine; dictionary types; duplication pages; IGV flank and header strip | a60b0d1 to 7c50591 |
| After Stop 2b | Defining card, three nanomonsv states, duplication starting view by gene and reads | 4f12647 to 643e67d |
| Part B | Loss of heterozygosity inside an arm; two-read level per stretch from the 1000 Genomes sites; three tracks; tabs "Copy number and karyotype" and "Gene-level copy number"; copy-state columns follow the chosen hypothesis | d9e2e22 to a13dec9 |
| Part C, Stop 3 | Tabs Variants (PASS), Variants (all rows), Germline candidates, Pharmacogenomics; both methylation classifiers as add-ons; first Methylation tab | 76e3d63 to 0b0d268 |
| After Stop 3, items 1 to 9 | Commonest length of a tandem call; multiome pin at 0.6.5 with option A; server paths struck from published add-on files; Methylation tab around the tool's own page; one picture per tab | c0595cf to 352a7a1 |
| Item 20 | Exon-overlap rule of the duplication starting view, with fact columns | 126630b |
| Defects document | `docs/TSPIPE_DEFECTS_FOUND.md` | 9fbe82d |
| Small variants, steps 1 to 11 | The path after nf-core-tspipe: asset tables, joining neighbours on reads, ANNOVAR and CAVA, VEP options and pick, the filter, VariantValidator and OncoVI names, duplication rows and the rescue, own facts after tspipe's columns, the four services at report build, variant IGV pages, the variant browser on both tabs, example and pictures | 46e2a02 to eef84b5 |
| Item 19 | One run on the three samples at eef84b5 and the report by lesion (section 6) | no commit |
| Stop 4 | Reported on 27 Dec 2026. **Waiting for the reply.** | |

### Not started

- Item 21 (predicted allele fraction of a variant of the leukaemia) and item 23 (run-mate fact column
  on the stretch and arm tables for regions of one parent). Item 22 is done (0a7ddd8).
- Part D, items 24 to 33 (section 7).
- The handoff note the brief asks for at the end of the phase. This file is an interim handoff, not
  that note.

---

## 2. Standing rules, in full

The brief's ten ground rules stand unless a later rule below replaces one. All of the following are
in force.

**General rules only.** No gene, sample or case in code. No gene-specific or case-specific Python
file: "This is a general pipeline; every rule and every file must apply to all cases." Genes,
coordinates, partner pairs, thresholds and wording that carry clinical meaning are rows of TSV or BED
files under `assets/`. Real gene names are fine in asset tables, documents and chat; never in `bin/`,
`modules/`, `subworkflows/`, `workflows/`, `tests/` or `tools/`. The code-symbol gate
(`bin/check_code_symbols.py`, run by `tools/run_panel_gates.sh`) enforces it; its count of accepted
exceptions is 6 and "may only go down". The words for the month of the validation run, "the <word>
case", "validation case" and "FISH-confirmed" also trip the gate in code and tests.

**Evidence describes, the reader filters** (22 Dec). No pipeline evidence gate. Support values set
the default view of the report only. Fact columns "feed no rule, no filter and no label" where the
user said so.

**Legacy output identical.** The legacy panels and the legacy path are left untouched; identity is
shown by both stored replays at every commit. New behaviour is for the new panel only.

**Identifiers.** No sample accession number or patient identifier in a commit message, code,
comment or any tracked file. The commit-msg hook blocks the accession form; leave the hook as it is
and never work around it. Validation cases are named by lesion. Scratch labels of the run, barcode
labels and flow-cell ids are treated the same way. Never write a stated blast percentage or an age
to a commit, a log line or a file name.

**Tool output is masked by value, nested fields included.** Paths on the server can hold accession
numbers. Every listing or print of scratch output goes through the mask (section 4.9), every `ls` of
a scratch folder included, and a path variable is checked not to be empty before `ls`. Tables of the
multiome tool carry the sample label and stated values in several columns; small-variant tables
carry the label in the column `Sample`; none is printed unmasked.

**Credentials through the environment only.** The laboratory's GeneBe account and OncoKB token are
read from `~/.config/nf-core-tspipe/credentials.config` by `bin/with_service_credentials.py --
<command>`. Never on a command line, in a task script, a log or a cache file. Never read the values
into output.

**What may leave the server.** Only chromosome, position, reference allele, alternate allele and
HGVS. Never a sample label. Every outside answer is cached so that a rerun needs no network. A
service that cannot be reached reads "not assessed" with the reason, never empty. Requests to
outside services carry a generic client name and nothing about the user or the project.

**VariantValidator.** Do not restart the local container; it belongs to the targeted pipeline. Use
the public service through the shared cache at a polite rate; the endpoint is a parameter.
**OncoVI.** The clone on the server as a pinned dependency; change nothing in the clone.

**Push rule** (24 Dec, the user's words): "after each commit on overhaul/v0.2 has passed its checks
and its scan is zero on the strict accession pattern, the scratch labels and the flow-cell ids, push
it to the branch on origin without asking. Never push to main, never merge, never rewrite. Tell me in
each report which commit origin holds." No fetch, no rebase, no force. Hits that are alignment
strings in constructed tests, two-digit barcode labels of the sample sheet template, or chance byte
runs inside compressed pictures do not block; list them by kind. A refused push: show the message,
change nothing. No pull request unless asked. Other repositories are pushed only on an explicit word.

**No patient report leaves gandalf.** Never publish, upload or attach a report built from a patient,
or a picture of one. **Pictures are taken of the constructed example only.** The test browser lives
in its own environment and is never part of a pipeline run.

**Never ask for a validation sample sheet.** The user will not supply one and owns the truth set. Do
not block on it.

**No empty cell** in a new pipeline table: "." for no value, "not assessed: reason" where a tool
could not answer.

**Pinned tools stay pinned and unedited.** Never edit `patkarlab/sparsh` or
`patkarlab/sparsh_multiome_dev`; interface wishes go to `docs/SPARSH_INTERFACE_REQUESTS.md`. "Change
no pin without asking me." "Port nothing without asking me." `/goast/mm-awgs-nextflow` is read-only.
The panel bundle is not edited. Older bundles (rev5.2, rev5.2.1) are not read.

**Folders never read.** `references/blacklist_input/` of nf-core-tspipe is never read, listed or
copied, in any clone. `/goast/hemat_data/nf-core-tspipe` is the laboratory's working clone: do not
read its sample sheets, logs or results and do not modify it. `/goast/gulnaz` is not listed. Names
of the stored legacy tables under `/goast/rebuild/` are never printed.

**The server.** `conda run` does not forward stdin; call tools by absolute path. `/home/hemat` is
nearly full; work directories go under `/goast`. Stop only programs you started, by process id;
other programs run under the same user (never `pkill` by a pattern that could match them). Never
touch the separate transcriptome pipeline. "Stop and ask before any step that would need more than
300 GB of new disk." If a step needs internet access the server lacks, or administrator rights, stop
and say so. Leftover temporary files in a work directory are removed only on the user's word.

**Way of working.** One phase at a time, plan first, begin only on approval, stop where the user
said to stop. Where the brief and `docs/design/` disagree, ask. Atomic commits with detailed
messages. Prefer gates to manual checks. A new tool is tried in its own environment first. When
`main` is next brought into the branch, take main's wording (TEST_SAMPLE) for line 84 of
`bin/dashboard_builder/CHANGELOG_v041.md`; no fetch or rebase in the middle of a step.

**Reports to the user.** Plain words, short sentences, counts per patient by lesion, read support
beside every anchor-only junction, the commit origin holds, the regression-only limit, and every
slip.

---

## 3. Decisions of the user since 24 Dec 2026

Dates are those of the user's messages. The full wording of each message is in
`/goast/leukemia_awgs_refs/handoff_2026-12-27/memory/` (one file per message; `MEMORY.md` is the
index).

### 24 Dec: plan of the report phase

- One report per case, built like the myeloma report, twelve tabs: Overview, Quality control,
  Rearrangements, Copy number and karyotype, Gene-level copy number, Variants (PASS), Variants (all
  rows), Germline candidates, Pharmacogenomics, Methylation add-on, IGV, Files. Every table sortable
  and filterable, the default view as the starting state, a reset. An Include control on every row.
- **Grouping distances.** Two rows of the rules table, "no constant anywhere else". Junction distance
  200 bp: the id for "same junction", molecule counts and evidence. Exchange pairing 5,000 bp (the
  myeloma pairing, with its spread cap and partner tolerance): its own row and its own column. "The
  report does no grouping of its own." The merged translocation table of the new panel must not
  change. *Replaced my proposal of one 200 bp distance.*
- Duplications: a second table inside Rearrangements with its own default view.
- Final report: header button, selection file, command-line renderer (`bin/render_final_report.py`).
- Pipeline checks under Quality control in this phase; WHO, ICC and ELN classification and the
  methylation concordance check in a later phase.
- Copy-state columns for every hypothesis at build time; for the selected hypothesis they equal the
  pipeline's tables cell for cell.
- Report inputs through channels. The Clair3-only path stops on the new panel (owed, item 30).
- IGV viewer: one copy in the repository with version, licence and checksum; copied once per case.
- Changes A to G: named junction measured by its own window, else a 100 kb fallback row; IGV pages for
  duplications; the per-column store for 290,000 rows; the constructed example as one zip, refreshed
  and pushed at each stop; a run index page with links only; known results in the verification;
  Germline candidates and Pharmacogenomics each follow their own switch and "When a switch is off the
  tab says so, with the reason".

### 24 Dec: reply to Stop 1

- "My instruction for change A reversed the ruling of 21 Dec; that ruling stands": an anchor window
  does not exempt a junction from the molecule condition.
- **Named-junction rule** (replaces the first form built at Stop 1): "A named junction near its gene
  enters the default view when it meets the molecule condition of the default view, whatever its
  caller count. It waives the caller condition only." Both conditions are rules rows; the reason
  column says which was waived. A partner matched by band counts as matched.
- Dictionary entries without a type: proposed as rows, applied only after the user's mark (applied
  later as M01 to M05).
- Two fact columns per junction: run-mates carrying it and the stored set carrying it.
- A run records the commit of its pipeline copy; "A run whose pipeline commit cannot be found says so
  in the Overview and fails the checks" (the Overview half is owed in Part D).

### 24 Dec: reply to Stop 2

- **The myeloma report is the standard of form.** The Rearrangements tab was redone after
  `rearrangements_tab.html.j2` of `/goast/mm-awgs-nextflow`, on the new engine. Before building any
  tab, check the matching myeloma tab, start from it, say what changed and why.
- Duplication pages: option 3 (starting view plus rows inside the gene the label names).
- M01 as DEL for the new panel only; M02 to M04 DUP; M05 INV,DEL.
- IGV pages open on a flank from a rules row (1,000 bp each side), soft-clipped bases shown; alignment
  headers carry no program line and no path; the gate fails a page holding a server path.
- No empty hotspot cell in the tandem table of the new panel.

### 25 Dec: reply to Stop 2b

- Defining card names the defining events and counts those below the default view.
- Final report order is the order of the tab: defining first, then tier, then molecules.
- nanomonsv badge in three states: confirmed, seen and rejected, not reported.
- **Duplication starting view** (replaces "confidence high"): inside its named gene and reads meeting
  the read condition of the default view. Confidence stays a column and a Show button. *Extended on
  26 Dec by item 20: the row must also overlap coding exon sequence of the MANE Select transcript.*
- Filter rows of every table follow the Rearrangements tab: Show buttons, typed boxes with quick
  buttons that only fill the box, values in force always shown and printed in the final report.
- **Include and exclude.** "A row is in the final report only if its box is ticked. Unticking removes
  it. Nothing enters the final report by itself." "Include all shown" and "Clear included" on every
  table. The chosen copy number hypothesis is recorded in the selection with both ISCN lines. The
  browser test ticks and unticks one row in every table of every tab.

### 25 Dec: allele evidence (during Part B)

Allele evidence is first-class in the copy number tab: three tracks on one axis; an allelic table
per segment and arm; loss of heterozygosity inside an arm by a general rule; the two-read level from
the 1000 Genomes sites file; the selector changes states, predictions, agreement and both ISCN
lines; other tabs follow the chosen hypothesis. A region of one parent at unchanged copy number is
worded "acquired or constitutional".

### 25 Dec: the two methylation classifiers

SPARSH and SPARSH multiome run on every sample as add-ons with their own switches. "Neither
recalculates copy number": the multiome tool runs with its own option `--no_ichorcna`. Wording
"research use only: this result does not feed the classification". SPARSH predictions are handed to
the multiome step.

### 26 Dec: reply to Stop 3 (33 items)

- **Methylation pins.** SPARSH stays at tag v1.1.0. The multiome tool moves from 0.5.9 to the newest
  commit whose VERSION reads 0.6.5 (0617b88). The Methylation tab shows the tool's own page whole and
  unedited; "Rebuild nothing the tool's page already shows." *Replaced the side-by-side tab of Stop 3.*
- **Small variants follow `patkarlab/nf-core-tspipe`** (read at 1199a60). *This replaced the ruling of
  22 Dec (two rules only, no hotspot table) and reversed "No ANNOVAR".*
- **Filter rules**, first that applies wins, as `variant_filter.py`: BLACKLIST; MNV_COMPONENT (a
  joined record inherits BLACKLIST from any component and COMMON_POLYMORPHISM when every component is
  common); COMMON_POLYMORPHISM (highest population frequency above 0.01); LOW_IMPACT; CLINVAR_BENIGN
  unless at a hotspot residue; NON_REPORTABLE_CONSEQUENCE with its exceptions; LOW_CALLERS; LOW_DEPTH;
  NO_CALLER_INFO; PASS. "Every threshold is a row of the rules table, not a constant in code."
- **The two thresholds that differ from tspipe.** LOW_DEPTH: alternate reads fewer than 2 (tspipe 10).
  LOW_CALLERS: see the caller floor below. Each row carries a note saying why.
- **Outside services** at report build, clinical rows only, each behind its own switch: GeneBe,
  OncoKB, CancerVar (pre-fills the editable tier), MobiDetails. One cache file per case and service,
  negative answers kept, listed on the Files tab. No retry, the report never fails. *Replaced the
  pipeline step that asked them inside the path with one shared cache.*
- Both variant tabs use the tspipe variant browser; triage in three states (include, exclude with a
  reason, neutral); editable tier; the final report in its Reporting form.
- Items 20 to 23 and Part D (section 7).

### 26 Dec, second reply: the plan of item 10

- **Option A for the multiome add-on.** The step makes its own extraction from the GRCh37 reads the
  classifier's step keeps; the alignment stays shared, the pileup is the tool's own. *Replaced the
  shared pileup, which at 0.6.5 cost every signature reading.* Request 15 stays open.
- The tool's screen and hotspot check run until it has options. An optional `age_years` column; a
  one-row sheet written inside the task; stated values through the environment; the log is masked;
  the tool's page shows the stated value unedited. The blast percentage reaches the copy number fit
  through the environment and its results did not change. Outside classifiers of the tool stay off.
- **D1 to D15, the recommendations taken:**

  | | Decision |
  |---|---|
  | D1 | A caller counts when its record is a call, whatever its own germline or somatic verdict |
  | D2 | ClinVar rules read the NCBI file of 15 Dec 2026 joined by exact allele; ANNOVAR's value beside it |
  | D3 | `Max_AF` is VEP's maximum, as tspipe; the exact-allele gnomAD v4.1 columns stay as own columns |
  | D4 | VEP 113 with the merged cache, tspipe's options and pick, among Ensembl transcripts |
  | D5 | Read counts and fraction from the calling caller with most alternate reads; rows where callers differ by more than a rules-row margin (5) are reported |
  | D6 | `Caller_Verdicts` in place of the SomaticSeq verdict; no rule reads it |
  | D7 | "." and "not assessed: reason", not "-1" |
  | D8 | Blacklist taken over whole, with a column for the assay each row came from; every run reports hits that would otherwise be PASS; the builder from normals is not run until the user says so |
  | D9 | Neighbours joined on the reads: at least 2 reads with all alternate bases, share 0.9, as rules rows |
  | D10 | Duplication rows from the starting view of the duplications table; column `Confirmed_by_duplication_caller` |
  | D11 | Rescue for listed alleles at a locus with a copy in the reference, in a long-read form |
  | D12 | tspipe's five ANNOVAR tables, read where they lie |
  | D13 | The three triage states on both variant tabs |
  | D14 | tspipe's order of questions to VariantValidator |
  | D15 | Per-case caches under `<outdir>/annotation_cache/<id>/` |

- The hotspot table is taken over as it stands; rows that do not load and the lymphoid rows are
  proposed, none applied. Defects of tspipe are carried over nowhere and written to
  `docs/TSPIPE_DEFECTS_FOUND.md`; follow its code where code and documents disagree.

### 26 Dec, third reply: a variant only one caller calls

- **Caller floor 1 for this assay** (option C). LOW_CALLERS keeps the logic of `variant_filter.py`;
  only its threshold differs. *Replaced the floor of 2 taken from tspipe, under which one known
  frameshift left PASS.* Reason, to stand in the note of the row: tspipe has eight short-read callers
  at about 1,000 times coverage; this assay has three long-read callers, two of which rarely call
  insertions and deletions.
- Parity test: with the rows at 10 and 2 the port gives tspipe's label on every row of the
  constructed table; with this assay's values only rows that were LOW_CALLERS or LOW_DEPTH differ.
- Filter panel: callers any, 2, 3 and a typed box; alternate reads any, 2, 3, 5, 10 and a typed box;
  the clinical tab starts with both at "any".
- Two fact columns: number of calling callers on the card; whether the position lies in a duplicated
  region of the reference (`in_duplicated_region`).
- The gene-level hotspot rows stay proposed. Accepted: the exon rule (126630b), the coding-exon
  tables, the two simple-repeat files as run parameters, the defects document, the pin with option A,
  the removal of server paths, the pictures.
- Order: steps 1 to 11, the run and item 19, then Stop 4. "Do not start Part D before I reply."

---

## 4. Working procedure

Use these in every command: `cd /goast/leukemia_awgs &&` and
`PY=/home/hemat/anaconda3/envs/awgs_sv/bin/python3`. Foreground commands time out after two minutes
unless a longer limit is set; long work runs as a background task, never with `&`. `rm` with shell
variables is blocked; remove scratch folders with a few lines of Python.

Copies of the helper scripts named below are in
`/goast/leukemia_awgs_refs/handoff_2026-12-27/procedure/`. They hold fixed paths under
`/goast/tmp/claude_phase1/`; if that tree is gone, change the paths at their heads.

### 4.1 How files are changed

- Existing code, tests and fixtures: through a small Python patch script in `tools/patches/` that
  asserts the text it expects and fails loudly, with `--revert`. To change an applied, uncommitted
  patch: `--revert`, edit, apply again. Unlink the patch's own new `.bak` files before staging.
  Generators for the larger patches are kept in `.../scripts/patch_generators/` (`genlib.py` has
  `write_patch(name, doc, sentinel, suffix, edits)`).
- Rows of review tables into asset tables: `tools/apply_review_rows.py` (it runs the gates itself).
- Rows or headers of other asset tables: a few lines of Python with asserts.
- New files and documents: written directly.
- Checksum tables: `bin/check_resource_files.py --write-table`. Pins and declared checksums of
  `conf/panels.config`: through a patch script.
- The regenerated example zip and the pictures are committed directly.
- Never change an asset table or a `bin/` script that a running scratch Nextflow task reads.

### 4.2 Before a commit

1. `PYTHON=$PY bash tools/run_panel_gates.sh | tail -2` must say 0 open findings and 6 open
   exceptions against the ceiling of 6.
2. `git add` the named files only.
3. `bash procedure/scan_staged.sh <message file>`: counts of the five patterns in the message, the
   file names, the added lines and the staged blobs. Strict accession, scratch labels, barcodes and
   flow-cell ids must be zero; broad hits are listed by kind.
4. `bash procedure/check_staged.sh <label> tests/<the tests of the change> tests/test_task_hash_names_helpers.py`:
   the staged tree in a clean copy under `/goast/tmp/claude_phase1/rep/commit_check/<label>`.
5. One background task from that clean copy, with `awgs_sv/bin` first on the path:
   - both stored replays: `tests/regression/replay_annotations.py --label <label>pre --config AL_v2
     --lesion-targets --excluded --evidence --outdir <replay folder>` and `--config as_run
     --lesion-targets --excluded`; `cmp` each result and its excluded table with those of the label
     before. Replay folder: `/goast/tmp/claude_phase1/marks4/replay` (the last labels are `m99pre` and
     `m99`, made for the commit that adds this file);
   - `nextflow lint . | tail -2`;
   - the stub run: `nextflow run main.nf -profile stub -stub-run -w <scratch>/work --outdir
     <scratch>/out -ansi-log false`, exit 0 and the task count;
   - `bash procedure/alltests.sh <clean copy> | tail -6`: every `tests/test_*.py`.
6. `git commit -q -F <message file>`. Messages end with the attribution line the session is told to
   use and name no model.

### 4.3 After a commit

1. `bash procedure/postcommit_head.sh <label> <label before>`: lint, stub run and both replays on a
   clean copy of HEAD.
2. `bash procedure/scan/scan_branch.sh /goast/leukemia_awgs <commit before>..HEAD | tail -8`.
3. `git push origin overhaul/v0.2` (mask the remote address in the output), then
   `git ls-remote --heads origin` and name the commit origin holds.

### 4.4 The test browser

`PLAYWRIGHT_BROWSERS_PATH=/goast/leukemia_awgs_refs/envs/report_test/browsers
/goast/leukemia_awgs_refs/envs/report_test/bin/python <script>`. Node is in the same environment.
The imaging library is in `awgs_sv`, not there. `docs/REPORT_TESTS.md` lists the report tests.

### 4.5 A real run of a new step

My own rule: one real Nextflow run of a new step before its scratch results are reported.

Run folder `R=/goast/leukemia_awgs_runs/2026-12_tool_outputs`. Its work directory is that of the
phase 1 rerun, so alignments come from the cache.

1. **Look first.** `git diff --stat <commit of the last slice>..HEAD -- assets bin modules
   subworkflows workflows conf nextflow.config` and decide which steps will run again.
2. **Record the pipeline copy, by itself:** `$PY bin/pipeline_commit.py record --checkout
   /goast/leukemia_awgs --copy $R/pipeline --remove-stray`. Read its exit status. Only after "N files:
   ... written" append the line `<commit>  slice <label> (<what it is for>)` to
   `$R/pipeline_commit.txt`.
3. **Launch** in the background: `ALLOWED_STEPS='A|B|...' bash $R/launch_m.sh <label> <minutes>
   --skip_report --sparsh --sparsh_multiome --stored_junctions $R/stored_junctions.tsv`.
4. **The guard** inside the launcher stops the run when a task whose name is not on the list is
   submitted instead of taken from the cache, when `/goast` falls below 200 GB free, or at the time
   limit. A stop is a reason to look, not to widen the list blindly.
5. **The expected list.** For the small-variant path, services, pages and reports:
   `COLLECT_VERSIONS|PANEL_GATE|CODE_SYMBOLS|JOIN_ADJACENT_VARIANTS|VEP_SMALL_VARIANTS|CHECK_ANNOVAR_FILES|ANNOVAR_SMALL_VARIANTS|CAVA_SMALL_VARIANTS|MERGE_VARIANT_ANNOTATIONS|FILTER_SMALL_VARIANTS|RESCUE_SMALL_VARIANTS|VARIANTVALIDATOR_SMALL_VARIANTS|ONCOVI_SMALL_VARIANTS|DUPLICATION_ROWS_SMALL_VARIANTS|FACTS_SMALL_VARIANTS|GERMLINE_CANDIDATES|REPORT_CASE|IGV_DUPLICATION_PAGES|IGV_SNAPSHOTS|GERMLINE_GENE_SV|REPORT_VARIANT_SERVICES|IGV_VARIANT_PAGES`.
   Any change to `assets/al_evidence_rules.tsv` (a row or only a comment) or to
   `bin/evidence_rules.py` also runs these again:
   `ANNOTATE_AL_FUSIONS|AUGMENT_SV_SUPPORT|COPY_STATE_GENE_CNV|GENE_CNV_JUNCTIONS|GENE_CNV_RUN|INTRAGENIC_DUP_EVIDENCE|JUNCTION_CARRIERS|JUNCTION_EVIDENCE|MERGE_TRANSLOCATIONS|PGX_DEPTH_FACTS|TANDEM_DUP_EVIDENCE`.
   The add-on steps are `SPARSH_PILEUP|SPARSH|SPARSH_MULTIOME`.
6. **Checksums before and after.** `cd $R/out && find . -type f ! -name '*.bam' -print0 | sort -z |
   xargs -0 md5sum > <list>`, compared with the list of the slice before. The latest list is
   `checksums/md5.after_s17c.txt` in the kept folder (10,424 files). Count changed, new and gone files
   by kind and show that tables of steps that only ran again are identical.
7. **Report check.** `$R/out/report/<sample>.report_check.txt` must say "passed".
8. `--variant_services_ask_again <any text>` runs the service step again; it reads its caches first
   and asks only what they do not hold.

### 4.6 The constructed example

`tools/make_report_example.py` (see its head comment; `--work <folder>` and `--zip`) makes
`tests/constructed_case/constructed_case.zip` from a fixed seed. `tools/report_pictures.py` takes the
pictures into `tests/constructed_case/pictures/`; `--check` compares only. Refresh and push both at
each stop. To look at it: unzip and open `constructed_case/report/index.html`.

### 4.7 Scan patterns

Five patterns, defined at the head of `procedure/scan_staged.sh`: the hook's strict accession form;
a broad form (two digits, one to five capitals, three or more digits); the scratch labels; barcode
labels; flow-cell ids. The first, third and fifth must be zero to push.

### 4.8 Memory of the session

The session that wrote this kept one note per user message under
`/home/hemat/.claude/projects/-goast-leukemia-awgs/memory/`; a copy is in the kept folder.

### 4.9 The mask

Every print of scratch output is piped through a `sed -E` that replaces three things: the broad
accession form and what follows it up to a space, comma, slash or quote; the scratch labels of the
three samples; and barcode labels. The exact command is at the top of
`/goast/leukemia_awgs_refs/handoff_2026-12-27/notes/MASK.txt`.

---

## 5. Paths

### Kept for the next session

`/goast/leukemia_awgs_refs/handoff_2026-12-27/` (outside the repository; some files hold results of
patients by lesion and scratch labels, so nothing from it is committed):

| Folder | Holds |
|---|---|
| `notes/` | `item19_notes.md`, `item19_tables_s17.txt`, `item19_times_s17b.txt`, `item19_browser_times.txt` and `.json`, `stop3_notes.md`, `stop3b_notes.md` (both classifiers at both pins, what the outside classifiers leave empty), `stop2b_figures.txt`, `trace.s17b.txt`, `MASK.txt` |
| `checksums/` | the lists after the last three slices |
| `procedure/` | `scan_staged.sh`, `check_staged.sh`, `alltests.sh`, `prestage.sh`, `postcommit_head.sh`, `scan/scan_branch.sh` |
| `scripts/item19/` | `analyse.py` (every count of item 19), `known.py` (known variants and service answers; run through the credentials wrapper), `times.py`, `time_reports.py` (browser times on real reports, counts only), `sides.py`, `lowdepth.py` |
| `scripts/patch_generators/` | `genlib.py` and the generators of the variant-browser and pictures patches |
| `scripts/p10/`, `scripts/services/` | dry labels, single-caller facts, the first look at the service step |
| `tspipe_review/` | the three review files of nf-core-tspipe's variant path, dashboard and inventory |
| `plans/` | the two approved plans |
| `memory/` | one note per user message |

The originals are still under `/goast/tmp/claude_phase1/` (bulky scratch, may be cleared). The
small-variant and germline tables from before the build are at
`/goast/tmp/claude_phase1/closing/before_s4/` (2.8 GB, not copied).

### Runs

| What | Path |
|---|---|
| Run folder of the validation run | `/goast/leukemia_awgs_runs/2026-12_tool_outputs` (`pipeline/` the recorded copy, `pipeline_commit.txt`, `launch_m.sh`, `run.config`, sample sheets, `logs/`, `out/`) |
| Its work directory | `/goast/leukemia_awgs_runs/2026-12_rerun_phase1/work` |
| The three reports | `out/report/<sample>/index.html` under the run folder; never leave the server |
| Small-variant tables | `out/hg38/calls/small_variants/<sample>/<sample>.small_variants.{all.tsv.gz,pass.tsv,filter_counts.tsv,filter_stages.tsv,blacklist_hits.tsv,rescue_counts.tsv,duplication_rows.tsv}` and `<sample>.small_variant_joined.runs.tsv` |
| Germline candidates | `out/hg38/calls/germline/<sample>/` |
| Service caches | `out/annotation_cache/<sample>/` |
| IGV pages | `out/igv_pages/<sample>/{duplications,variants}/` |
| Trace | `out/pipeline_info/trace.txt` |
| Stored legacy result sets for the replays | `/goast/rebuild/` (never print names) |

Sorted by their scratch label the three samples come in the lesion order of this file.

### References, pins, environments

| What | Path |
|---|---|
| Panel bundle | `/goast/leukemia_awgs_panel/AL_aWGS_panel_rev5.3` |
| References of this pipeline | `/goast/leukemia_awgs_refs/` (`clinvar`, `gnomad`, `segmental_duplications`, `1000genomes_phase3_sites_20130502`, `copy_number`, `copy_number_two_read_level`, `service_cache`) |
| SPARSH, pinned | `/goast/leukemia_awgs_refs/sparsh/v1.1.0`, resources `.../sparsh/resources_2026-12-25`; pin table `assets/sparsh_pin.tsv` |
| SPARSH multiome, pinned | `/goast/leukemia_awgs_refs/sparsh_multiome/v0.6.5`, weights `.../weights_v0.6.5`; pin table `assets/sparsh_multiome_pin.tsv`; the 0.5.9 clone and weights stay beside it |
| OncoVI, pinned | `/goast/hemat_data/targeted-seq-pipeline/software/oncovi`; `assets/oncovi_pin.tsv` |
| ANNOVAR | `/goast/hemat_data/targeted-seq-pipeline/software/annovar`; files in `assets/annovar_files.tsv` |
| CAVA | container image `local/cava:v2.0.15`, pinned by id in `nextflow.config`; catalogue in `assets/cava/` |
| VEP | image `ensemblorg/ensembl-vep:release_113.0`, cache `/goast/hemat_data/.vep` |
| Environments | `/home/hemat/anaconda3/envs/awgs_sv` (pipeline and tests), `.../envs/sparsh_multiome`; `/goast/leukemia_awgs_refs/envs/{oncovi,report_test,sparsh_v1.1.0}`; `pyflakes` at `/home/hemat/anaconda3/bin/pyflakes` |
| Reading clone of nf-core-tspipe at 1199a60 | `/goast/tmp/claude_phase1/tspipe_read/nf-core-tspipe` (read-only; never its `references/blacklist_input/`) |
| Myeloma pipeline, the standard of form | `/goast/mm-awgs-nextflow` (read-only) |
| Credentials | `~/.config/nf-core-tspipe/credentials.config`, only through `bin/with_service_credentials.py` |

---

## 6. Known results that must hold

Judge every change against these. If one leaves the default view or leaves PASS, **stop and show it
before going on**.

| Sample | Result | Where it is read |
|---|---|---|
| B-lymphoblastic | The deletion of the known gene (IKZF1) with its four-caller junction | Rearrangements tab, starting view; gene-level copy number |
| B-lymphoblastic | The ZNF362 junction of the t(1;9) | Rearrangements tab, starting view, named |
| B-lymphoblastic | Classifier call ZNF384-rearranged B-ALL | Methylation tab, both classifiers |
| acute myeloid | The FISH-confirmed MECOM rearrangement: reported, named, shown first | Rearrangements tab, starting view |
| acute myeloid | Monosomy 7 | Copy number and karyotype tab, both ISCN lines |
| acute myeloid | NRAS p.Gln61His (3 callers, 18 alternate reads of 46) | Clinical variant table, Filter PASS |
| acute myeloid | PAX5 p.Ile289Phe, FLT3 p.Ala352Pro, KDM6B p.Ser271Gly, SETBP1 p.Glu1403Asp (3 callers each) | Clinical variant table, Filter PASS |
| mixed phenotype | The BCL11B rearrangement the classifier reports: named, in the starting view | Rearrangements tab |
| mixed phenotype | Eleven FISH-negative lesions: zero rows | Rearrangements tab, starting view |
| mixed phenotype | FLT3 p.Asp835Glu (3 callers, 14 of 41) | Clinical variant table, Filter PASS |
| mixed phenotype | WT1 p.Thr382ArgfsTer9 (one caller, 14 of 59) | Clinical variant table, Filter PASS; the reason for the caller floor of 1 |

The run at eef84b5 has all seven small variants at PASS, on panel, none in a duplicated region.
`scripts/item19/known.py` prints them with the answers of the four services. The rearrangement and
copy number results were last confirmed at Stop 3 and their tables are byte-identical since (the
checksum lists show it); item 32 owes reading them from the built reports. Held from earlier phases:
row A13 stays at review.

### Figures of the run at eef84b5 (item 19)

- Rows by Filter: PASS 126 / 153 / 136 (before the build 171 / 282 / 178); LOW_DEPTH 13 / 94 / 9, all
  one caller with one alternate read; LOW_CALLERS 0; BLACKLIST 103 / 88 / 87, none otherwise PASS;
  CLINVAR_BENIGN 11 / 18 / 21; all rows 291,225 / 294,350 / 291,167.
- PASS rows by callers: one 54 / 54 / 58, two 8 / 20 / 5, three 64 / 79 / 73. Off panel 104 / 125 / 100.
  In a duplicated region 55 / 84 / 48.
- Joined records 3,977 / 3,914 / 4,011; in the clinical table 1 / 7 / 2.
- Germline candidates 6 / 6 / 7 before, 4 / 3 / 2 after.
- Services: GeneBe and OncoKB answer every row; CancerVar has no record for any insertion or
  deletion; MobiDetails does not assess a row without a VariantValidator genomic description.
- After the callers the path takes about 34 / 30 / 34 minutes of task time.
- Browser on the real reports: page open about 1 s, a filter under 0.1 s and a sort about 0.1 s on
  the all-rows table, a row opened in 0.15 s, no page error, no outside request.
- Reports pass their check: 37 tables, none "not run".

All counts are in `notes/item19_tables_s17.txt`.

---

## 7. Open points and what is owed

### Waiting for the user's word (asked at Stop 4)

1. A failed service request is not tried again (as tspipe). Two of about 1,660 failed and a second
   run filled them. Keep, or one retry?
2. The rules row `igv_variant_open_flank_bp` sits in `assets/al_evidence_rules.tsv`, so a change to it
   runs the rearrangement steps again. Proposed: move it to the small-variant rules table in Part D.
3. The Reporting form of the final report prints no copy-state cell. Wanted?
4. A tier the reader wrote is kept when the row is unticked; "Clear included" leaves excluded rows
   and tiers. Otherwise wanted?
5. Whether the clinical tab should keep starting with every PASS row, most of them off panel. Built
   as ruled (both controls at "any", on-panel rows first); stated as a fact, not asked as a change.

### Proposed rows, none applied until marked

- `docs/SMALL_VARIANT_PROPOSED_HOTSPOT_ROWS.tsv`: hotspot rows of tspipe that do not load, the
  gene-level rows (one gene "any change", six genes "loss of function"), and the lymphoid rows.
- `docs/PHASE1_PROPOSED_FUSION_ROWS.tsv` and `docs/COPY_NUMBER_REVIEW_ROWS.tsv`: rows without a mark
  stay unapplied.
- The blacklist builder from normal samples (`tools/blacklist_rows_from_normals.py`) is ported and
  **not run** until the user says this assay has enough normals.
- Requests to the maintainer of the multiome tool: `docs/SPARSH_INTERFACE_REQUESTS.md` (request 15,
  signature readings from a verified pileup file, is open; with it the shared pileup can return).

### Provisional values

- The alternate-read floor of 2, the caller floor of 1, the read-count margin of 5, the joining
  rules (2 reads, share 0.9), the flank of variant pages (50 bp, parameter 400): rows of
  `assets/small_variant_rules.tsv` and `assets/al_evidence_rules.tsv`, for the user to judge.
- Provisional limits of the copy number phase "stand as provisional"
  (`docs/HANDOFF_2026-12-23_copy_number.md`). The X-linked region that reads low in every sample is
  on the list of regions that need normal samples.
- `germline_disclosure` keeps its default until the user decides.
- The mixed phenotype sample places about half the reads of one locus on its copy on 21p; the rescue
  wrote no row.

### Owed after the reply to Stop 4, in this order

- **Item 21**: beside the predicted fractions of a heterozygous variant of the normal cells, the
  fraction a variant present in all leukaemia cells would read under the chosen hypothesis, on one
  copy and on every copy of the major allele. Facts only.
- **Item 23**: the run-mate fact column on the stretch and arm tables for regions of one parent.
- **Part D**:
  - 24 Overview on one screen, every figure linking to its tab;
  - 25 Quality control with the pipeline checks; a run whose commit cannot be found says so in the
    Overview and fails the checks;
  - 26 IGV tab index; Files tab including the annotation caches;
  - 27 run index page, links only;
  - 28 final report complete in the Reporting form, with "the statement that the report proposes and
    never signs off"; say what differs from tspipe and from the myeloma report;
  - 29 every finding of every tab can be included or excluded; the browser test covers every table
    and the variant browser;
  - 30 retire the Clair3-only path on the new panel (`VEP_ANNOTATE_CLAIR3`, `FILTER_AL_REPORT`, and
    the variant page of `IGV_SNAPSHOTS`); legacy identical;
  - 31 one uninterrupted timed run from the sequencer files with both classifier switches on: total
    time and the ten slowest steps; "Change nothing for speed";
  - 32 the known results read from the built reports, by lesion;
  - 33 refresh and push the example and pictures; the handoff note of the phase. It must record: the
    regression-only limit; for D11 that the cause is a copy of the locus in the reference and that
    masking it would change the alignment; evidence for normal samples; the differences from tspipe
    (section 5 of `docs/TSPIPE_DEFECTS_FOUND.md`).
- Then stop at the end of the phase.

### Smaller things to say when asked

- The counter reads "showing N of M rows; K included", not the plan's wording. A typed box means "at
  least" and keeps rows without a number unless asked; tspipe means "greater than".
- The germline candidates section makes the final report very wide.
- Variant pages take 71 to 109 MB per case, and the report folder holds a copy; the all-rows tab adds
  about 1,100 column files per report.
- No tandem duplication is in the starting view of the three samples since the exon rule, so the
  clinical tables hold no duplication row.
- Rows labelled common by VEP's maximum whose exact allele is not above 0.01 in gnomAD v4.1:
  869 / 812 / 880, of which 8 / 4 / 6 with impact MODERATE.

---

## 8. Slips so far, and the habit that prevents each

None reached a file, a log or a commit.

| Slip | Habit |
|---|---|
| A scratch label printed in my own tool output: plain listings of scratch folders, the header of a call file, a line of a tool's log, a summary of changed files, the tail of the run's guard log | Pipe every print of anything outside the repository through the mask, `ls` and `tail` of logs included; in Python, print counts and replace the label before printing a name |
| A listing with an empty path variable listed another folder | Test the variable before `ls` |
| A stated blast value shown from a nested field of a summary, from a page header, from a count of a column, from a tool's log line | Mask by value, nested fields included; never count or print the columns that hold stated values |
| A review agent listed the forbidden blacklist-input folder | Give every helper the list of folders never read, in its first lines |
| The slice was noted before the record of the pipeline copy had succeeded | Record by itself, read the exit status, note after |
| A launch stopped by the guard twice for steps that were bound to run again | Diff the pipeline files against the last slice and put the steps that read a changed file on the list |
| A running check of my own stopped by mistake | Stop by task or process id only, after reading what the id is |
| A launch command echoed whole when a task was stopped | Keep credentials and labels out of command lines; they are not there now |
| A defect of tspipe first carried over, then fixed | Read `docs/TSPIPE_DEFECTS_FOUND.md` before porting any part of tspipe |
| Dumps far too long | `tail`, `cut -c` and counts; never a bare listing of a large folder |
| A made-up panel name in a test read as a scratch label by the scan | Choose made-up names that match none of the five patterns |
