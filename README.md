# leukemia_awgs

**Adaptive whole-genome sequencing (Oxford Nanopore) for acute leukaemia: one panel, two references, one
report per case.** AML, B-ALL and T-ALL, from the reads of the sequencer to a page the reader signs.

Version `0.2.0`. **Proof of concept on three samples. Not validated for clinical use.**

What the pipeline writes is evidence for a reader. It describes; the reader filters, decides and signs. What
was tested is that a change of the code does not change stored results without being seen (regression). Which
calls are true has not been measured. See [Known limitations](#known-limitations).

It began as a port of [patkarlab/mm-awgs-nextflow](https://github.com/patkarlab/mm-awgs-nextflow). What is new
in this version is on one page in [`CHANGELOG.md`](CHANGELOG.md).

## What it does

```
sample sheet
    │
    ├── gates ───────► panel files and checksums, panel against tables, target file of the sequencer against depth
    │
    ├── T2T-CHM13 ──┬► structural variants, five callers ► names, anchors, support ► junctions and events
    │               ├► copy number of every panel gene, exon by exon
    │               ├► duplications inside a gene (partial tandem duplications)
    │               └► depth, read length and quality on target; sex from depth
    │
    ├── GRCh38 ─────┬► copy number of the whole genome: ploidy, purity and allele state, as hypotheses
    │               ├► small variants, three callers ► annotation ► rules ► PASS or a reason
    │               ├► internal tandem duplications
    │               └► germline candidates; pharmacogenomics
    │
    ├── add-ons ────► SPARSH and SPARSH multiome: classes from the methylation of the same reads
    │
    └── report ─────► one page per case, IGV pages, the final report the reader makes from it
```

| Part | How |
|---|---|
| **Structural variants** | Sniffles2, cuteSV, Severus and SAVANA, merged with SURVIVOR; nanomonsv confirms and gates nothing. Named pairs come from a dictionary, promiscuous genes from a table of anchors that are reported whatever the partner is, deletions of single genes from a table of their own. An anchor of an enhancer also fires in a window outside the gene. Every junction keeps its reads, its molecules and its callers. |
| **Copy number and ploidy** | A fit of ploidy, purity and allele state over the whole genome. It gives a set of hypotheses, each a complete result with its own karyotype line in ISCN form, and a rule picks the one to start from; the reader can name another. Beside it: every gene and exon of the panel from depth on target, and ichorCNA as a second opinion at a ploidy of 2. |
| **Small variants** | The union of ClairS-TO, DeepSomatic and Clair3. Listed positions with a copy elsewhere in the reference are counted in both places, because part of their reads lies on the copy. VEP, CAVA, gnomAD and ClinVar annotate them; VariantValidator writes the names; OncoVI counts points of oncogenicity. The rules follow the laboratory's targeted pipeline. When the report is built, GeneBe, CancerVar, OncoKB and MobiDetails can be asked. |
| **Germline** | Clair3 with phasing. Candidates in the germline genes of the panel, with the copy state of the place in the leukaemia beside them. A switch turns the table off (`--germline_disclosure false`). |
| **Pharmacogenomics** | 42 entries of the panel. PharmCAT reads the genes that have star alleles; the other entries are read position by position. Each result says what it means, for which genotype and from which source. A position without enough reads says "not assessed" and is never taken as normal. |
| **Methylation classifiers** | SPARSH 1.1.0 and SPARSH multiome 0.7.1, both off by default (`--sparsh`, `--sparsh_multiome`). Both are pinned to a commit and their weights to checksums. With the second come predicted expression, signatures and three outside classifiers (AMLmapR, ALLCatchR2, MD-ALL). Research use only: no other step reads them. |
| **Report** | One folder per case that opens without a network: Case, Genes, Rearrangements, Copy number, Variants, Germline, Pharmacogenomics, Methylation, Quality, Files. The reader includes rows and writes the diagnosis; the final report is made from that, on A4, in the browser or on the command line. |

### Why two references

| Reference | Used for | Why |
|---|---|---|
| **T2T-CHM13v2.0** | adaptive sampling, structural variants, gene-level copy number, duplications inside a gene, quality on target | Many fusion partners lie in regions GRCh38 represents poorly. The immunoglobulin and T-cell receptor loci are complete in T2T and in pieces in GRCh38. |
| **GRCh38** | small variants, whole-genome copy number, germline, pharmacogenomics, internal tandem duplications | The callers, the population data and the annotation are made for it. |

Both start from the same reads. They are not equal: the sequencer selects by the T2T target file, so that
file decides which reads exist. A region on T2T but not on GRCh38 was sequenced and can be analysed later; a
region on GRCh38 but not on T2T was never enriched. `bin/check_panel_consistency.py` reports both.

## The panel

New runs use `AL_v2` (aWGS_AL_v2, target files as released at rev 5.2): one panel for AML and ALL. The first
two panels stay as `AML` and `ALL`, so that runs sequenced on them can be analysed again with the same result.
They are not for new runs, and the newer parts (the case report, the small-variant rules, ploidy,
pharmacogenomics) do not run on them.

`HEME_v1_2` (aWGS_HEME v1.2) is the panel for every blood cancer. Its files are not in this repository: they lie
in a folder of the server (`params.heme_panel_dir`), and the block holds their names and checksums. Without the
folder all other panels run as before.

| | AL_v2 | AML (legacy) | ALL (legacy) |
|---|---|---|---|
| T2T intervals / bases | 472 / 177.77 Mb | 117 / 31.83 Mb | 129 / 41.60 Mb |
| GRCh38 intervals / bases | 455 / 176.27 Mb | 117 / 31.32 Mb | 128 / 40.59 Mb |
| Share of T2T-CHM13v2.0 | 5.70% | 1.02% | 1.33% |

The panel is chosen per sample in the sample sheet; one run can hold samples of several panels. The files, the
checksums and the gates are described in [`assets/PANEL_README.md`](assets/PANEL_README.md). A new panel is a
new block in `conf/panels.config` and its files in `assets/`, or in a folder the block names.

## How to run it

Needed: Nextflow 25.04 or later (developed with 25.10), podman with the 16 images of [`docs/IMAGES.md`](docs/IMAGES.md), and the
references of [Settings](#settings).

```bash
git clone https://github.com/patkarlab/leukemia_awgs
cd leukemia_awgs

# The whole workflow without data: every step replaced by its stub
nextflow run main.nf -profile stub -stub-run

# A real run
cp assets/sample_sheet_template.csv my_samples.csv      # one row per sample; then fill it in
nextflow run main.nf -profile gandalf,images --image_processors 0-47 \
    --sample_sheet my_samples.csv --outdir results/ \
    --sparsh --sparsh_multiome
```

- **Every step runs in an image** that holds its environment (`-profile gandalf,images`, the usual way for patients and normals since
  2 January 2027). `--image_processors` names the processors the steps may use; without it podman gives them all of the computer.
  The former way, conda environments and docker, can still be asked for with `-profile conda,docker,gandalf` and gives the same results.

- **The sample sheet** needs `sample_id`, `minknow_bam` (the folder of the sequencer's BAM files) and, for
  `AL_v2` and `HEME_v1_2`, `enrichment_bed_md5`: the first eight characters of the MD5 of the target file that was loaded in
  the sequencer. The run stops where that value is not one of the panel, or where the depth contradicts it.
  `tumour_percent` is optional: the share of tumour cells measured after sorting. The card of a risk group takes it where the copy number states none.
  `disease_group` is optional: one of the virtual panels of the panel, on which the report then opens. Everything
  else stays one click away, and what lies outside it is counted beside the buttons.
  The other columns are optional and described in `subworkflows/local/prepare_input.nf`. Use a sequencing
  identifier, never a patient's.
- **The methylation classifiers** are the two switches at the end. SPARSH multiome is given the reads outside
  the targets, which needs `--sparsh` as well; `--sparsh_multiome_off_target false` gives it all reads.
- **The outside services** of the report need the laboratory's credentials, which come from the environment
  only: `bin/with_service_credentials.py -- nextflow run ...`. Only chromosome, position, alleles and HGVS
  names are sent. `--variant_services_offline true` sends nothing; a service that is off or does not answer
  reads "not assessed".
- **All options:** `nextflow run main.nf --help`.
- **Room:** a run of three samples took 2 h 42 min on the laboratory's server and kept a work folder of about
  550 GB.

The report of a case is `results/report/<sample>/index.html`; `results/report/index.html` lists the cases of
the run. The final report of a saved selection can also be printed on the command line with
`bin/render_final_report.py`. An example of a case that no patient ever was lies in
[`tests/constructed_case/`](tests/constructed_case/): unpack the zip and open `constructed_case/report/index.html`.

A run writes the commit it was made with into `pipeline_info/software_versions.tsv`. From a plain copy of the
pipeline it can do so only when the copy was made with `bin/pipeline_commit.py record`.

## Settings

| Where | What |
|---|---|
| `nextflow.config` | every parameter with its reason: references, tools, thresholds of the callers, switches |
| `conf/panels.config` | the panels: files, checksums, and which steps a panel has |
| `conf/envs.config` | the environment of every step |
| `conf/gandalf.config` | the laboratory's server: processors, memory, work folder |
| `assets/*.tsv` | everything clinical: genes, pairs, coordinates, thresholds, wording, the tabs and columns of the report |

**The absolute paths in these files (`/goast/...`, `/home/hemat/...`) are settings of this laboratory's
server.** They lead to nothing elsewhere. On another machine, give each reference and tool its own path with
`--<name> <value>` or in a configuration file of your own (`-c my.config`). The large resources (genomes, model
weights, gnomAD, ClinVar, the VEP cache) are not part of this repository, and some have licences of
their own.

**Nothing clinical is in the code.** No gene, coordinate or known mutation stands in a script; a gate
(`bin/check_code_symbols.py`) looks for them at the start of every run, and the few accepted places are listed in
`assets/code_symbol_exceptions.tsv`. To change what is reported, change a
row of a table:

| Table | What it decides |
|---|---|
| `al_fusion_dictionary.tsv`, `al_fusion_anchors.tsv` | which pairs have a name, which genes are reported with any partner ([notes](assets/al_fusion_dictionary.README)) |
| `al_lesion_targets.tsv`, `focal_duplication_targets.tsv` | deletions and duplications of single genes that are findings |
| `small_variant_rules.tsv`, `small_variant_hotspots.tsv`, `small_variant_blacklist.tsv` | the rules of the small variants |
| `normal_read_rules.tsv`, `hotspot_regions.tsv` | how the reads at a place are compared with the normals, and the residues of the regions named by a word |
| `normal_list_rules.tsv` | how the lists of what the normals carry are made and read: when two places are one, the classes, the words beside a row. The lists lie in the folder of the panel, not here |
| `copy_number_rules.tsv`, `gene_cnv_rules.tsv` | every number that decides a copy number result, with its basis |
| `pgx_*.tsv` | the entries of pharmacogenomics, their sources and sentences |
| `report_*.tsv` | the tabs, tables, columns, filters and words of the report |

## Known limitations

1. **Three samples, one run.** The current panel has been run on three samples of one sequencing run. There is
   no measured sensitivity, specificity or limit of detection. Any finding needs an established test before
   it is used.
2. **No panel of normals.** Copy number of genes is read against the other samples of the run, so a change in
   one sample can look like the opposite change in another, and a sample alone in its run has no reference.
   Recurrent artefacts of the small-variant and structural callers are known only as far as three samples show
   them.
3. **No matched normal.** A small variant of the leukaemia and an inherited one cannot be told apart with
   certainty. The table of germline candidates is a list to check, not a germline result.
4. **Many thresholds are provisional.** Those taken over from the myeloma and the targeted pipeline (such as
   the depth for quality, 15, and the support of the structural callers, 2 reads) were not derived again. The
   rules tables mark provisional values. The check of the target file rests on three samples; no sample
   enriched with the rev 5.1 file has been measured.
5. **Several hypotheses of ploidy can fit the same data.** The report shows them all. The one it starts from
   is chosen by a rule, not by a diagnosis.
6. **The duplication callers** were tested on constructed reads. The allelic ratio they give is a ratio of
   reads and not the mutant to wild-type ratio of a fragment analysis.
7. **Pharmacogenomics has gaps.** CYP2D6, HLA types and several structural and repeat alleles are not called
   and say so. A sentence on a drug is not a dosing instruction.
8. **The methylation classifiers** are research tools with training data of their own, and see only what their
   training holds.
9. **Four rows of the fusion dictionary** (`panel:` in the column of references) rest on the design of the
   panel and not on a citation.
10. **Not in it:** risk groups (ELN 2022), intrachromosomal amplification of chromosome 21 as a named finding,
    a summary over a cohort.
11. **Tried on one computer.** Every tool is fixed by digest or checksum ([`docs/SOFTWARE.md`](docs/SOFTWARE.md)). That another
    computer has all it needs was tried on the same server ([`docs/IMAGES.md`](docs/IMAGES.md)); on another processor nothing was run.

The limitations of the legacy panels are in [`assets/PANEL_README.md`](assets/PANEL_README.md).

## Tests

```bash
for t in tests/test_*.py; do python3 "$t" || break; done     # constructed data only
bash tools/run_panel_gates.sh                                # the gates of the panel and of the code
nextflow lint .
```

They need `pysam`, `pandas`, `scipy`, `matplotlib`, `jinja2`, `beautifulsoup4`, node, samtools, bcftools,
tabix and mosdepth. The tests of the report also need a browser: how that environment is made is in
[`docs/REPORT_TESTS.md`](docs/REPORT_TESTS.md).

## Documentation

- [`CHANGELOG.md`](CHANGELOG.md): what each version brings
- [`assets/PANEL_README.md`](assets/PANEL_README.md): the panels, their files and the gates
- [`docs/IMAGES.md`](docs/IMAGES.md): the images, the places of the server, and what another computer needs
- [`docs/SOFTWARE.md`](docs/SOFTWARE.md): the software and how it is fixed
- [`docs/REPORT_TESTS.md`](docs/REPORT_TESTS.md): how the report is tested, and the constructed example
- `docs/HANDOFF_*.md`: the working notes of the development, the newest last

## Licence

MIT for the code of this repository, see [LICENSE](LICENSE). The files under `assets/vendor/` keep their own
licences, listed beside them. The tools and databases the pipeline calls have theirs.
