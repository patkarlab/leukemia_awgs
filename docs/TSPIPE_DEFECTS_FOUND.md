# Defects found in nf-core-tspipe

Written for the maintainers of `patkarlab/nf-core-tspipe`, so that the defects can be fixed
there. They were found while its variant path was read for the small-variant part of this
pipeline (laboratory, 26 Dec 2026: none is carried over; where its code and its documents
disagree, this pipeline follows the code).

- **Commit read:** `1199a60` (27 Nov 2026), in a reading clone, read-only. Every line number
  below is of that commit.
- **How found:** by reading the code, so each entry says what the code does by its text, not
  what a run was seen to do. Every entry of sections 1 and 2 was read again, line by line, on
  the day it was written. One script was run later, unchanged and on constructed rows only:
  `bin/variant_filter.py`, for the parity test of the port (`tests/filter_parity/`). Entries
  1.17 to 1.22 were found while the port was written; 1.17 and 1.20 were then seen in a run
  of that script on six constructed rows.
- **Not read:** the folder `references/blacklist_input/` (see section 4), and no sample sheet,
  log or result of the laboratory's working clone.
- **"Here"** says what this pipeline does, or will do when the part is built, in place of the
  defect. The small-variant part is being built step by step; an entry whose part is not
  built yet says what will be done.

## 1. The variant path

| # | File and line | What the code does | Consequence | Here |
|---|---|---|---|---|
| 1.1 | `bin/flt3_to_variants.py:177-180`; `bin/flt3_consensus.py:486, 546` | The row builder reads the column `vaf_mean` of the consensus table. The consensus writes `vaf_pct_mean`. The missing key is caught and gives an empty value. | `VAF_pct` is empty on every duplication row appended to the clinical table. Renaming alone would not mend it: the consensus value is already a percentage and the row builder multiplies by 100. | The allele fraction of a duplication row is supporting reads over spanning reads, named as a read ratio. |
| 1.2 | `bin/flt3_consensus.py:381-388`; `bin/flt3_to_variants.py:168-175` | `_median` returns a float when the number of records is even, also when the records agree, so the length and the position are written like "66.0". `int()` of that text fails and both become 0. | For every cluster with an even number of records: `Start` 0, `End` 0, and the consequence "inframe_insertion" (1.3). The position match against existing rows (`bin/flt3_to_variants.py:152-163`) finds nothing for such a row. | Position and length are whole numbers taken from the reads: the length most reads carry. |
| 1.3 | `bin/flt3_to_variants.py:182` | A duplication whose length is not a multiple of three, or is 0, is written "inframe_insertion". | A duplication that shifts the frame is reported as in frame. | In frame is a column of its own, worked out from the length; a row not in frame says so. |
| 1.4 | `bin/flt3_to_variants.py:283, 294-297` | One new row is appended for every consensus duplication, also when a row of the callers was already matched and tagged. | One event stands twice in the clinical table. | The row of the callers that lies inside the duplication is marked; it is one event with one duplication row. |
| 1.5 | `bin/annotate.py:944-946`; `bin/oncovi.py:89-95` | `gnomAD_exome_AF` reads the VEP field `gnomADe_AF` and `gnomAD_genome_AF` reads `gnomADg_AF`. The VEP 105 cache the pipeline uses holds one gnomAD set, under the names `gnomAD`, `gnomAD_AFR` and so on (its `info.txt`, line `variation_cols`, read on the server on 26 Dec 2026), so VEP 105 writes `gnomAD_AF`. The fallback of the second column is a multianno column named `gnomad211_exome`, which is the name of the ANNOVAR table, not of a column it writes (to be checked on a multianno header). | Both columns are always empty. OncoVI is handed empty gnomAD values. Filtering is not affected: it reads `Max_AF` only. | Frequencies are joined by exact allele from gnomAD v4.1 into columns of their own; `Max_AF` is VEP's maximum, as there. |
| 1.6 | `assets/myeloid_hotspots.tsv:15`; `bin/variant_filter.py:475-479` | The row of JAK2 with `Hotspot` "exon16_R683" and `Match_Type` "residue" does not match `^[A-Z]?(\d+)` and is dropped without a message. | Residue 683 of JAK2 is not a hotspot for the filter: a change there with one caller or few reads is not exempt. | The table is taken over as it stands; this row is listed as a proposed correction and is applied only when the laboratory marks it. A row that does not load is reported at every run. |
| 1.7 | `bin/variant_filter.py:475-479, 497-505` | A row with `Match_Type` "specific_aa" is read like a "residue" row: only the residue number is compared. | Any change at that residue counts as the hotspot, also one the table does not name. | The same reading, since the laboratory ruled to follow the code; the column's meaning says so. |
| 1.8 | `modules/local/somaticseq_postprocess.nf:78-79, 96-98`; `bin/annotate.py:72-73, 336-342` | Caller names are taken by position from a fixed list of eight. When a caller is left out for a sample, the consensus has fewer flags and the later names shift. | The column `Callers` can name a caller that did not run: with Pindel left out, the flag of DeepSomatic is labelled "Pindel". Nothing records which caller was left out. | Names come from the callers table by name, never by position. |
| 1.9 | `bin/annotate.py:321, 330-334` | `VariantCaller_Count` is the consensus tool's own count; nothing checks that it equals the number of names in `Callers`. | The two columns can disagree, and the rule on callers reads the count. | The count is the number of callers whose record is a call, from the same records as the names. |
| 1.10 | `bin/variant_filter.py:725-753` | Checks for two variants of one case, named in the code. They change no label. | Every other sample gets their warnings in its log. | Not taken over. No gene, variant or case is named in code. |
| 1.11 | `bin/variant_filter.py:643` | The exemption from the caller and read rules begins with a test for one gene, named in the code. | A change of the rule for that gene needs a change of code. | A column of the hotspot table. |
| 1.12 | `bin/variant_filter.py:594, 651` (0.01); `678` (2 callers); `685` (10 reads); `358, 376, 382` (10 bp, 2.0, 0.20) | The thresholds of the filter are literals in the code. `docs/sops/SOP-TSPIPE-001.md:663` says all calling and filtering thresholds are in `conf/modules.config`. | A threshold cannot be changed, or read, without the code. | Every threshold is a row of the rules table. |
| 1.13 | `bin/u2af1_rescue.py:301` | A rescue row carries the text "PILEUP_RESCUE" in `VariantCaller_Count`, a column of numbers. | A reader or a script that takes the column as a number fails or drops the row. | The count column holds numbers; the origin of a rescue row is in `Rescue_Note`. |
| 1.14 | `bin/annotate.py:881, 906` | The rows are the union of the keys of the VCF, VEP and ANNOVAR tables. A key that only ANNOVAR has gives a row without caller information. | Rows that no caller called can stand in the table, labelled NO_CALLER_INFO unless an earlier rule applies. | Rows come from the callers' records only. |
| 1.15 | `bin/annotate.py:939`; no line of `bin/variant_filter.py` | The verdict of the consensus tool is copied into a column and read by no rule. | A record the consensus tool marks REJECT can be PASS. | Stated for the maintainers' decision; here there is no consensus tool, and each caller's own verdict is a column. |
| 1.16 | `bin/mnv_merge.py:231-242` | For a run of three or more records that is not merged whole, every adjacent pair is tried, and two pairs that share a record can both be merged. The shared record's `MNV_PARENT` is written twice and keeps the second. | Two merged records stand for overlapping bases. The first of them is named by one component only, so the filter's inheritance for it (blacklist, common polymorphism) reads one component. | A record that is part of a joined record is not used again. A run is tried whole, then its parts from the longest to pairs, from the left. |
| 1.17 | `bin/variant_filter.py:351-357` | The overlap note compares the gene cell of two rows as text, and their positions. The chromosome is not compared. Rows without a gene all carry the same missing word, so they count as one gene. | Two rows on different chromosomes, or two rows outside any gene, whose positions lie within ten bases get the note "likely single event". | Rows are paired only within one gene on one chromosome. A row without a gene gets no note. |
| 1.18 | `bin/variant_filter.py:351` | For the overlap note every row is compared with every later row of the table. | The time grows with the square of the number of rows: not noticed on the rows of a targeted panel, about 4 x 10^10 comparisons on a table of 290,000 rows. | Rows are grouped by chromosome and gene and compared inside a window of positions. The pairs, and the order in which the note is written, are the same. |
| 1.19 | `bin/variant_filter.py:222` | Of several rows of one allele and gene the row with the highest score is kept. Among rows of equal score the choice is left to a sort that does not keep the order of the rows. | Which of two equally annotated rows stays is not defined by the code. | Among equals the first row of the table is kept. |
| 1.20 | `bin/variant_filter.py:630` | The gene-named exemption (1.11) tests whether the protein change contains one of four pieces of text: two residues, each in three-letter and one-letter form. A residue number that begins with the same digits contains the text too. | A change of that gene at a residue ten times higher (a third digit after the two, a fourth after the three) is exempt as if it were at the hotspot. | The residue number is read from the protein change and compared as a number, as for every other row of the hotspot table. |
| 1.21 | `tools/build_variant_pon_blacklist.py:56, 68`; `bin/variant_filter.py:475-479, 489-494` | The builder of blacklist rows and the filter read the hotspot table differently. The builder takes every row whose `Hotspot` begins with a number, whatever its `Match_Type`, and does not read a range that is written in `Match_Type`; its pattern for the protein change does not accept the bracketed form. | A residue the filter exempts as a hotspot can be blacklisted by the builder, and the reverse. | One reader of the hotspot table serves the filter and the builder. |
| 1.22 | `tools/build_variant_pon_blacklist.py:182` | The evidence text of a blacklist row takes the protein change, "or" the first consequence term. A missing protein change is the text "-1", which counts as present. | The evidence of a row without a protein change ends in "-1" and does not say what the allele is. | The consequence term is written when the protein change is missing. |

## 2. The report (dashboard builder)

Short names: `B` = `bin/dashboard_builder/build.py`; `JS` = `bin/dashboard_builder/assets/js/variant-browser.js`;
`T` = `bin/dashboard_builder/templates/sample_report.html.j2`; `GB`, `OK`, `CV`, `MD`, `IGV` =
`bin/dashboard_builder/parsers/genebe.py`, `oncokb.py`, `cancervar.py`, `mobidetails.py`, `igv.py`;
`NF` = `modules/local/dashboard.nf`; `CFG` = `nextflow.config`.

| # | File and line | What the code does | Consequence | Here |
|---|---|---|---|---|
| 2.1 | `NF:122-126`; `B:574-583` | The GeneBe account, the GeneBe key and the OncoKB token are put on the command line of the builder. | The values stand in the command script of the task in the work directory, and in the process list while the builder runs. | Read from the environment only; never a command line, a script, a log or a cache. |
| 2.2 | `GB:132-134, 172` | A variant whose `Start` is not a whole number is left out of the request but stays in the list the answers are paired with (`zip(chunk, variants_out)`). | From that variant on, every answer of the batch is stored under the key of the variant before it. | Each answer is matched to its variant by the coordinates sent and returned; a batch that cannot be matched is not stored. |
| 2.3 | `MD:76-87, 130-131, 200-211`; `JS:1374-1376` | When the second request for a variant fails, the entry is still cached, with `data` empty, and a cached key is never asked again. | The variant reads "Resolved in MobiDetails; full annotation not retrieved." at every later build, until the cache file is deleted. | A failed request is not cached as an answer. |
| 2.4 | `B:607-614`; `CFG:80-106`; `NF:118-130` | CancerVar is asked only with `--annotate-cancervar`. The pipeline has no parameter for it and never passes the flag. | CancerVar is never asked in a pipeline run, although the documents say it is on by default (section 3, second table, row 1). The tier it would pre-fill stays empty. | A switch for each service, each a parameter of the run. |
| 2.5 | `JS:776-780, 175-184`; `T:1701, 1403` | On Include, the Reporting table is drawn first; the tier taken from CancerVar is stored after, and storing it does not redraw. The comment at `JS:776-777` says "immediately". | The pre-filled tier shows only at the next redraw or reload. "Copy as TSV" already carries it. | The tier is shown when it is set. |
| 2.6 | `JS:1178-1204` | The block of a service is drawn only when the variant has an answer. | A missing block can mean the service was off, the request failed, or the service does not know the variant; the page does not say which. `docs/sops/SOP-TSPIPE-001.md:566-569` tells the reader that an empty section means a fault, but there is no empty section. | A service that was off, refused or not reachable reads "not assessed" with the reason, in its block. |
| 2.7 | `NF:94-111`; `workflows/tspipe.nf:543-554` | The task is not handed the caches of an earlier build. `docs/dashboard.md:360-364` says they are used again on a resumed run. | Every build asks every service again for every variant. | Caches lie outside the work directory, one per case and service, and are read first. |
| 2.8 | `JS:752` | The genomic form for the report is `row.VV_HGVSg`, or else `row.HGVSg`. The missing value of the tables is the text "-1", which counts as a value. | A variant without a VariantValidator answer gets "-1" as its genomic variant in the report, not the VEP form. | A missing value is ".", or "not assessed" with its reason, and is tested as missing. |

## 3. Documents that state a rule differently from the code

These are defects of the documents. Each row names the place in the document and the place in
the code.

### 3.1 The variant path

| # | Document says | Code does |
|---|---|---|
| 1 | docs/sops/variant_filter.md l.21-22: LOW_CALLERS and LOW_DEPTH, "U2AF1 hotspots exempt". | variant_filter.py l.643-648, l.678, l.685: U2AF1 hotspots and every hotspot residue of the table with a non-synonymous consequence. CHANGELOG.md l.80-82 and SOP-TSPIPE-001.md l.685 state the newer rule and say it has "No validation record". |
| 2 | docs/sops/variant_filter.md l.14-23 lists BLACKLIST, COMMON_POLYMORPHISM, LOW_IMPACT, CLINVAR_BENIGN, NON_REPORTABLE_CONSEQUENCE, LOW_CALLERS, LOW_DEPTH, PASS. The docstring at variant_filter.py l.551-562 lists the same. | The code also has MNV_COMPONENT (l.613-615), the two inheritances of a merged MNV row (l.616-624) and NO_CALLER_INFO (l.690-692). docs/sops/mnv_merge.md l.40-46 does describe the MNV rules. |
| 3 | modules/local/variant_filter.nf l.7-8: "BLACKLIST -> LowVAF / LowDepth / OffTarget / etc." | No label LowVAF or OffTarget exists; there is no allele-fraction rule (variant_filter.py l.574 parses `_vaf`, no rule reads it). |
| 4 | docs/sops/variant_filter.md l.25-40: cohort blacklist "VARIANT_PON_V1", coding and splice consequences only, tag `[auto:VARIANT_PON_V1]`, "Current build 2026-09-08: 259 rows (149 / 5 / 105)". | tools/build_variant_pon_blacklist.py l.52 `AUTO_TAG = "[auto:VARIANT_PON_V2]"`, every consequence counted (l.118), five dispositions (l.141-175); references/blacklist_file.tsv has 1,602 automatic rows dated 2026-09-09 (CHANGELOG.md l.142-143 agrees: "1,602 automatically derived entries across four tiers"). |
| 5 | tools/build_variant_pon_blacklist.py docstring: "Two tiers" (l.8), tag "[auto:VARIANT_PON_V1]" (l.30), usage `--lowvaf-max 20` (l.39). | Four blacklisting reasons (l.157-172), tag V2 (l.52), default `--lowvaf-max 25.0` (l.92). |
| 6 | docs/usage.md l.390, l.416-421: reason is one of ARTIFACT, POLYMORPHISM, RECURRENT_FP; l.367 and l.475 name the script `bin/14_variant_filter.py`. | The reason field is free text for the matcher (apply_blacklist.py l.92); the file holds ARTIFACT, POPULATION_POLYMORPHISM_LOCAL, RECURRENT_IN_NORMALS_LOWVAF, UBIQUITOUS_IN_NORMALS, UBIQUITOUS_SINGLE_CALLER; the script is `bin/variant_filter.py`. |
| 7 | docs/sops/variant_filter.md l.10-12: both tables "published to `clinical/`". | VARIANT_FILTER publishes to `<sample>/annotation/` (conf/modules.config l.248-254); `clinical/` receives the filtered table and the final clinical table through organize_output.py l.168-171. |
| 8 | modules/local/vep_annotate.nf l.4, l.19 and annotate.py l.30: "29-column flat TSV". | 41 columns (annotate.py l.78-94). |
| 9 | annotate.py l.27-29: missing ANNOVAR databases "are skipped with a warning rather than failing the whole step". | Fatal unless `--annovar-allow-missing-db` (annotate.py l.244-248); CHANGELOG.md l.153 agrees with the code. |
| 10 | docs/sops/mnv_merge.md l.38: "the Filter column moved from 35 to 36". | `Filter` is column 46 of the filtered table (12.3); ten CAVA and transcript columns follow `MNV_Note`. |
| 11 | bin/17_variant_validator.py l.5-10: input `.somaticseq.oncovi.tsv`, output `.somaticseq.validated.tsv`, "Replaces original HGVSc/HGVSp/HGVSg with validated versions". | Runs before OncoVI on the clinical table (annotation.nf l.42-44), writes `.somaticseq.clinical.validated.tsv` (l.605), adds columns and replaces none (l.495-499, l.536-540). |
| 12 | modules/local/variant_validator.nf l.6-12 and conf/modules.config l.413: the validator "needs localhost:5001". | Default `vv_url` is the public service (nextflow.config l.75); conf/modules.config l.429-430 itself says it "calls the public VariantValidator API". |
| 13 | bin/flt3_consensus.py l.5-8, l.14-16, l.20, l.443-446: "3-caller consensus", "PASS_HIGH -- all 3 callers agree", "Pindel parser dropped". | Four callers are read (l.527-531); PASS_HIGH needs any three of the four (l.451-452). CHANGELOG.md l.223 says "4-caller FLT3-ITD ensemble". |
| 14 | bin/flt3_to_variants.py l.20-22: the new row is "populated with ... the consensus VAF". | The row builder reads `vaf_mean` (l.177), a column the consensus does not write (flt3_consensus.py l.543-550); `VAF_pct` is empty. |
| 15 | CHANGELOG.md l.189-190: "FLT3_ITD_EXT does not write `final_FLT3_ITD.vcf`; its directory output is optional and the other three detectors carry the ensemble." | modules/local/flt3_itd_ext.nf l.37 declares that VCF as a required output and l.87-89 writes a header-only one when the tool produced none; flt3_consensus.py l.155-208 parses it. |
| 16 | docs/clinical_decisions.md l.25, l.164-175: DeepSomatic "GERMLINE-flagged calls are kept, not dropped" and vote in the ensemble. | modules/local/deepsomatic.nf l.92-96 passes PASS records only to SomaticSeq. |
| 17 | docs/clinical_decisions.md l.113: VarScan threshold via `conf/<yoursite>.config`. | conf/modules.config l.140-143 (CHANGELOG.md l.159 agrees with the code). |
| 18 | docs/sops/SOP-TSPIPE-001.md l.663: "All calling and filtering thresholds in `conf/modules.config`". | Only VarScan's `min_var_freq` is there. The other caller thresholds are in the module files (vardict.nf l.48-49, platypus.nf l.56-60, mutect2.nf l.73, varscan.nf l.40-44) and the filter thresholds are literals in variant_filter.py (0.01 at l.594 and l.651; 2 at l.678; 10 at l.685; 10 bp, 2.0 and 0.20 at l.358, l.376, l.382). |
| 19 | modules/local/pindel.nf l.10-13: BED of "479 regions on indel-prone myeloid genes: FLT3, CALR, CEBPA, KMT2A, ASXL1, TP53, RUNX1, TET2, UBTF, CBL, ETV6, IKZF1, CDKN2A/B". | `params.pindel_bed` is `references/pindel_targets_flt3_ubtf.bed`, 23 lines, FLT3 and UBTF (nextflow.config l.29). |
| 20 | modules/local/u2af1_rescue.nf l.9-12: three hotspots (S34F, S34Y, Q157P). | Four (u2af1_rescue.py l.71-140; Q157R added). |
| 21 | modules/local/somaticseq.nf l.103-105: "matching production's 8-caller setup"; workflows/tspipe.nf l.20-22: "port goes beyond production's 6-caller setup". | The two comments disagree with each other; the code passes eight (tspipe.nf l.218-226). |
| 22 | variant_filter.py comments l.676 and l.683: "U2AF1 hotspots exempt"; comment l.662-664 names 2b before 2a. | Exemption is `_hotspot_exempt` (l.678, l.685); CLINVAR_BENIGN (l.665) is tested before NON_REPORTABLE_CONSEQUENCE (l.669). |
| 23 | docs/output.md l.140-144: `<sample>/annotation/<sample>.somaticseq.clinical.final.tsv`. | In `annotation/` the files are `<id>.validated.tsv`, `<id>.oncovi.tsv`, `<id>.final.tsv` (variant_validator.nf l.27; oncovi.nf l.25; flt3_to_variants.nf l.25); the name `.somaticseq.clinical.final.tsv` is given in `clinical/` (organize_output.py l.168). |
| 24 | docs/sops/SOP-TSPIPE-001.md l.71-72: "annotates against VEP, ANNOVAR, VariantValidator, GeneBe, MobiDetails, CancerVar, OncoKB and OncoVI". | CAVA is also run (annotation.nf l.32) and is not in that sentence; GeneBe, MobiDetails, CancerVar and OncoKB are not in the annotation chain (section 6). |
| 25 | CHANGELOG.md l.112-113: "Card and report nomenclature preference is VariantValidator, then CAVA, then VEP." | The pipeline tables keep the three in separate columns and apply no preference; a preference can only be applied where the table is displayed (other review). |

### 3.2 The report

Short names as in section 2.

| # | Document says | Code says |
|---|---|---|
| 1 | `CHANGELOG.md:119-120`: "External annotators: GeneBe, MobiDetails and CancerVar on by default; OncoKB opt-in". The same sense in `README.md:87-88` and `289-290`; `docs/sops/SOP-TSPIPE-001.md:71-72`, `131` (CancerVar, used by DASHBOARD, required "Yes"), `632`, `974-975`; `conf/clinical23.config:16-17`; `conf/site_template.config:82`; `tools/launch_clinical23.sh:12-13` | CancerVar is off by default in the builder (`B:607-614`) and the pipeline cannot turn it on: no parameter (`CFG:80-106`), flag never passed (`NF:118-130`), `ext.args` holds the panel BED only (`conf/modules.config:79-81`). In keeping with the code, the work instruction's list of cache files names `_genebe_cache.json`, `_mobidetails_cache.json` and `_oncokb_cache.json` and no CancerVar cache (`docs/sops/WI-TSPIPE-002_running_an_analysis_clinical23.md:357-358`) |
| 2 | `docs/sops/SOP-TSPIPE-001.md:132`: OncoKB required "Yes"; `178-190`: the credentials file holds `oncokb_token` only, and "Without it … the reports carry no OncoKB annotation"; `633`: no OncoKB annotation means "Credentials absent or invalid" | OncoKB also needs `oncokb_enabled = true`, which is `false` in `CFG:105`; with the token alone the flag is not passed (`NF:125-126`). `docs/dashboard.md:327-337` does show both lines. (The SOP also points to "section 6.5" for the credentials at lines 132 and 305; they are in 6.6.) |
| 3 | `docs/dashboard.md:220-225`: GeneBe "is opt-in and requires credentials"; "per clinical variant" | On by default (`CFG:87`, `B:565`), works without credentials (`GB:115-117`), sent in batches of 100 (`GB:37`) |
| 4 | `docs/dashboard.md:55-58`: the IGV hash-router "relies on `window.postMessage`" | No `postMessage` anywhere; the parent sets the iframe's address to `…#row_<uid>` and a script inside the IGV report reacts to the fragment (`JS:1640-1685`, `IGV:46-139`) |
| 5 | `docs/dashboard.md:140-141`: re-runs "detect the sentinels and skip the patch"; `135`: the opening comment without "(idempotent)" | The earlier block is removed and the present one inserted at every build; the file is always rewritten (`IGV:164-190`); the opening comment reads `… hash-router (idempotent) -->` (`IGV:43`) |
| 6 | `docs/dashboard.md:31-33`: tabs Overview, QC, Variants — Clinical, Variants — All Filtered, FLT3, CNV, IGV, Reporting, Files | Also "Blacklisted" always and "Spike-in" when the panel has the asset (`T:20-38`) |
| 7 | `docs/dashboard.md:360-364`: the caches "are also re-used on `-resume` runs of the dashboard, so the API is only hit once per variant per sample" | The task is not given an earlier cache (`NF:94-111`, `workflows/tspipe.nf:543-554`); see the last point of section 2 |
| 8 | `docs/dashboard.md:97`: `requests` is imported "at module scope; required even when those annotators are not enabled" | Imported inside each `annotate()`; missing → a warning and no annotation (`GB:86-90`, `OK:89-96`, `CV:170-177`, `MD:100-107`) |
| 9 | `docs/dashboard.md:117`: default of `legacy_python_env` under a home directory; `15-18`: `assets/` has `webfonts/`; `27-29`: the cohort index has a "QC pill" | `CFG:69`: `/opt/envs/targeted-seq`; the assets hold `css/` and `js/` only; the cohort index shows a fixed "Pending" pill (`templates/cohort_index.html.j2:50`) |
| 10 | `docs/sops/SOP-TSPIPE-001.md:566-569, 1080-1083` and both work instructions (`WI-TSPIPE-002…:301`, `WI-TSPIPE-003…:298`): "empty GeneBe, MobiDetails or OncoKB sections indicate a network or credential fault, not an absence of findings" | There is no empty section: a variant without an entry has no block at all (`JS:1178-1204`). For MobiDetails a missing block also arises when the variant has no `VV_HGVSg` or is not in MobiDetails (`MD:125-136, 212-219, 250-272`); the page does not say which |
| 11 | `WI-TSPIPE-002…:296`, `WI-TSPIPE-003…:296`: "one OncoKB cache per sample" | A cache file is written only for a sample with at least one clinical row to ask (`B:390`; `OK:141-146`), and only with `oncokb_enabled` and a token |
| 12 | `CHANGELOG.md:113`: "Card and report nomenclature preference is VariantValidator, then CAVA, then VEP" | True for the protein and transcript forms (`JS:486-504`). The genomic form of the report is `VV_HGVSg`, else VEP `HGVSg`, without the missing-value test (`JS:752`) |
| 13 | `bin/dashboard_builder/CHANGELOG_v042.md:8-36`: Exon column removed, seven TSV columns. `CHANGELOG_v041.md:43-44`: tier field limited to 16 characters; `28-34`: "ticking a variant". `CHANGELOG_v043.md:84-94`: TSV in two blocks | Superseded: Exon is back (`T:899, 1315`), the TSV has eleven variant columns and three blocks (`T:1312-1318, 1536-1561`), the tier is a textarea without a limit (`T:1425-1427`), selection is by the Incl / Excl buttons (`JS:981-997`). `CHANGELOG_v051.md:18-19` records the tier change |
| 14 | In the page itself, `T:848-849`: "Variants ticked in the Clinical tab … appear here in selection order" | Buttons, not ticks; the order can be changed (`T:1653-1659`) |
| 15 | Comments inside the code: `GB:12` and `MD:16-17` "OPT-IN"; `B:78` MobiDetails cache "not surfaced in UI"; `JS:1112-1120` "We intentionally do NOT render an 'Open MobiDetails' button"; `JS:776-777` the pre-filled tier shows "immediately" | Both on by default (`B:565, 585`); the MobiDetails block and its button "Open in MobiDetails ↗" are drawn (`JS:1351-1387`); for the tier see section 4 |

Not found in `CHANGELOG.md` or in the procedure document: any description of the filter panel,
the sort menu, the triage states, the exclusion reason, the decisions file, the Reporting columns
or the layout of the copied table. For these the code is the only statement.

## 4. Identifiers in the tracked repository

For the maintainers' attention; nothing of it is reproduced here.

- `references/blacklist_input/` holds tracked tables that are derived from patients, with file
  names of the form of a sample accession. During the review the folder was listed once, by
  mistake; nothing of it was copied or kept, and it has not been read since. It is never read,
  listed or copied by this pipeline (laboratory, 26 Dec 2026).
- Strings of the form of a sample accession stand in the usage text of
  `bin/render_dashboard.py:14-17`, in `bin/dashboard_builder/CHANGELOG_v041.md:84` and in
  `bin/dashboard_builder/CHANGELOG_v051.md:23`.
- Example sample names stand in comments of `modules/local/getitd.nf`, `bin/flt3_consensus.py`,
  `bin/oncovi.py` and in `docs/clinical_decisions.md`.

## 5. Not defects, but different by decision

So that a later reader does not take these for oversights of the port.

| nf-core-tspipe | Here | Decided |
|---|---|---|
| LOW_DEPTH below 10 alternate reads | below 2 | laboratory, 26 Dec 2026 |
| LOW_CALLERS below 2 callers | below 1: a variant that one caller calls is not labelled for that | laboratory, 26 Dec 2026 (ruling on a variant only one caller calls): that pipeline has eight short-read callers at about 1,000 times coverage, this one three long-read callers, two of which rarely call insertions and deletions. The logic of the rule is unchanged; both thresholds are rows of the rules table |
| "-1" for a missing value | "." and "not assessed: reason" | D7 of the plan of item 10 |
| Neighbouring variants joined on a caller's own record or one caller's phase tag | joined on the reads themselves | D9 |
| VEP 105 with a cache of 2021 | VEP 113 with the present cache, the same options and the same choice of consequence | D4 |
| A cache of Ensembl transcripts only | The cache on the server is the merged one (Ensembl and RefSeq). VEP is kept to the Ensembl transcripts by its option `--transcript_filter`, and to the allele of the record by `--use_given_ref`; without the first, VEP's own pick, which decides among equally severe consequences, falls on a RefSeq transcript for part of the records | D4 ("among Ensembl transcripts") |
| Rows of the annotated table sorted as text (`bin/annotate.py:906`), so that position 1000 stands before 200 | in the order of the call file, so that the all-rows table can be indexed by position | laboratory, tool-outputs phase: the all-rows table is written compressed and indexed by position |
| An ANNOVAR row whose record cannot be found is keyed by ANNOVAR's own coordinates and becomes a row without callers (`bin/annotate.py:654-660`) | such a row stops the ANNOVAR step | this pipeline's rule that a gate fails rather than a table silently loses a join |
| ClinVar from the ANNOVAR table of March 2022 | from the NCBI file of 15 Dec 2026, ANNOVAR's value beside it | D2 |
| Paralogue rescue for reads of mapping quality 0 | in a long-read form: the listed alleles counted at the locus and at its copy in the reference | D11 |
| The clinical table sorted by gene, chromosome and position as text (`bin/variant_filter.py:855`) | in the order of the all-rows table, which is the order of the call file; the report sorts on request | as for the all-rows table |
| A line of the blacklist that cannot be read is skipped with a message (`bin/apply_blacklist.py:80, 98`) | stops the filter: the blacklist is an asset table, and a row that silently does nothing is a wrong table | this pipeline's rule that a gate fails |
| The blacklist has 11 columns | 12: `derived_from_assay` says which assay's samples a row was derived from. Every row taken over reads "short-read targeted panel (nf-core-tspipe)". The filter writes it beside the reason (`Blacklist_Assay`), and every run lists the rows with a blacklist reason and the label each would have without it | laboratory, 26 Dec 2026 |
| When two rows of one allele are compared, the filled cells of every column are counted | the filled cells of the targeted pipeline's columns only. The table here is wider than 100 columns, the weight the score gives to a caller count, so the cells of this pipeline's own columns would otherwise outweigh it | port; the order among the targeted pipeline's columns is unchanged |
| The builder of blacklist rows has a list of coding terms of its own, which lacks `transcript_ablation` (`tools/build_variant_pon_blacklist.py:54`) | the filter's list of reportable terms serves the builder too | one list for one meaning |
| The builder's thresholds are defaults of its command line; the rows it wrote are found again by a tag in their evidence | the thresholds and reasons are rows of the rules table; the rows are found again by their assay and reason. The builder is ported and tested and is not run on this assay | laboratory, 26 Dec 2026: not before this assay has enough normal samples |
