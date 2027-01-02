# The environments as images, and the places of the server

Result of docs/containers/WORK.md (branch `design/report-layout`), parts C and D. January 2027. What the samples are read with stands in
`docs/SOFTWARE.md`; this note says how the same software runs from images, and what has to be taken along to another computer.

**No tool got another version, no setting changed. Since 2 January 2027 the images are the usual way**, for patients and for normals:

    nextflow run main.nf -profile gandalf,images --image_processors 0-47 ...

The former way, `-profile conda,docker,gandalf`, stays and can be asked for. Below, "the former way" is that one. It gave the same results (see The proof).

## The images

16 images (`assets/images.tsv`), 15 of them used by steps. They lie in podman's own storage on gandalf (`root_references`/images) and in **no
registry**, public or private. podman needs neither root rights nor a running service. Docker was not used for them, for its storage
lies on a disk with too little room.

| image | made from | steps |
|---|---|---|
| base | the files of Rocky Linux programs as they are installed on gandalf: shell, coreutils, awk, git, perl, fonts | none of its own |
| awgs_sv | base + environment `awgs_sv` | 83 |
| nanomonsv, savana, oncovi, cnvkit, exome_depth, ichorcna | base + the environment of that tool | 1 each |
| sparsh, sparsh_multiome | awgs_sv + their environments (and modkit) | 2 and 1 |
| clairs-to, deepsomatic | the image of the tool, as it is | 1 each |
| clair3, vep, cava, pharmcat | the image of the tool + `awgs_sv` beside it, for the step's own commands | 2, 2, 1, 2 |

`assets/step_software.tsv` is the list of all 99 steps: the environment each uses today, the image its script starts today, programs at a
fixed place, and the image it runs in. `tests/test_images.py` fails when a step is added and the list is not.

- **An environment is copied, not solved anew**, and to the same path, so that no file in it had to be rewritten. Checked for every image: the
  checksum of every file and the target of every link, outside and inside. No difference in any of them (`tools/images.py verify`).
- **The six images of the tools are the same images**: taken from Docker's storage on gandalf, with the same id. Of ClairS-TO some folders belong to
  an owner number a user without root rights cannot give; there the owner was left out, the contents are the same.
- **A step no longer starts an image from inside its script.** With the profile, Nextflow runs the whole step in the image, and the script calls the
  tool by `/opt/leukemia_awgs/tool`, which gives it the surroundings its image was made with. Without the profile the script runs `docker run` as before.
- `images/` holds the recipe of each image, and for each environment the lists from which it can be made again from the same package files:
  `.conda.txt`, `.pip.txt`, `.r.txt`.
- Nothing is fetched: a step whose image is missing stops.

## What was found on the way

1. **Four steps had no environment of their own**: CODE_SYMBOLS, COPY_STATE, DUPLICATION_EVIDENCE and JUNCTION_CARRIERS ran with the Python and bcftools of
   the shell that started the run. DEEPSOMATIC used that shell's programs for its own commands too. They now use `awgs_sv`.
2. **modkit**: the add-on SPARSH multiome uses modkit 0.6.4, SPARSH 0.6.1. `assets/software.tsv` said 0.6.1 for both. The table is corrected, the
   program is the same as before. The step of the add-on still does not say the version itself.
3. **ichorCNA**: the script that starts it is that of 0.4.0, the package in the environment is 0.3.4. It was so for all samples.
4. `hg38_mmi` names an index that is not there. The step sees that and makes the index from the genome each time.
5. nanomonsv can see one package (plotly) in the user's own folder, outside its environment. It does not use it. In the image it is not there.
6. podman gives a step all processors of the computer, whatever `taskset` the run was started with. `--image_processors 0-47` sets them, and
   `tools/normals.py add` gives it by itself from its `--threads`.
7. Nextflow looks for its containers in podman's usual storage and not in this one. So it left each finished container behind (0.6 GB in all), which `--rm` now
   prevents. And where a run is broken off, a step can go on in its container: `podman --root FOLDER/storage ps` shows it.
8. The environment `targeted-seq` holds 32 GB of annotation of AnnotSV, which no step reads. It is left out of the image cnvkit.

9. **The environments are not complete in themselves.** They take some libraries from the system: the Perl of `awgs_sv` and a library of `targeted-seq` need `libcrypt.so.1`. Six
   packages with such libraries are in the base for that reason. `tools/images.py verify` names every library an environment finds outside and not inside.
   Who makes the environments again on another system needs them there too.
10. **Clair3 gives two slightly different answers for sites without a variant, and does not say which.** With `--gvcf` it makes a small helper in C while it
    runs, for which it must be allowed to write beside its own code. Where it may not, it takes its formula in Python, which rounds otherwise. In the
    former way the step runs as an ordinary user, who may not. In the image it ran as root of the container, who may. The proof found it; see there. With
    `--read-only` for the two steps of Clair3 the image gives the usual result. Whoever runs the pipeline in another way has to see to the same.
11. No matter of the images, and repaired on 2 January 2027: a sample whose sequencer files have no index (`.bai`) stopped at QC_FIGURES, where two inputs then
    had the same file name. All samples so far have the index.

Programs outside the environments or put in by hand: modkit 0.6.4 (one file of an older environment), `runIchorCNA.R` 0.4.0, and
the checked-out repositories OncoVI, SPARSH and SPARSH multiome. The first two are in the images. OncoVI, SPARSH and SPARSH multiome are not: they
are read from their places like reference files. Packages put in by pip or by R beside conda stand in the lists above, with the commit
where they came from GitHub.

**On gandalf a step sees `/goast` of the server, which covers what an image holds under `/goast`**: the environments `oncovi` and `sparsh`, the R environment of
the add-on, and `runIchorCNA.R`. In the proof these were therefore read from the server's disk and not from the image. They are the same files by their
checksums. On a computer with another `root_mount` the image's own are used.

## The proof

**The three leukaemia samples, whole, from the images** (2 January 2027, commit ccdc342, in a folder of its own, 277 steps, all completed), against the final run in
the former way. Regression only: it shows that the results are the same, not which calls are true.

- The six alignments are equal byte for byte. The calls of small variants, the copy number, the classifiers' results, the star alleles and their
  phenotypes are equal. **The 16 known results hold.**
- **One real difference, found and removed** (point 10 above): in the gVCF of CLAIR3_REFERENCE_CALLS the quality of sites without a variant, and with it how sites are put together
  into blocks. It reached `pgx_positions.tsv` (depth by up to 8 reads, quality) and no verdict, star allele or phenotype. Shown by experiment: three runs of this step in
  the former way give one result and three in the image the other, whatever the processors; with `--read-only` the image gives the usual result for all three
  samples, and the tables made from it are equal too. The whole run was not repeated for it.
- Everything else that differs has a cause that is no matter of the images:

| what | cause |
|---|---|
| names of SAVANA's events (`ID_...`) and the pages named after them; order of read names (Sniffles) and of filter words (nanomonsv) | given anew in each run; two runs in the former way differ in the same way. Without number and order every table is equal |
| ichorCNA: depth and segments by less than 1 in 5 million, one printed precision 30 and 31 | sums in another order; four runs give 30.524 to 30.529, and the new one lies within |
| the picture of one classifier (ALLCatchR2) | drawn anew in each run, also in the former way |
| OncoKB not asked | the run was started without the keys of the services; the other services gave the same answers, with new dates |
| column `several` of the stretches with one allele, versions with digests, dates, logs | commits between the two runs |

**Time.** 5 h 4 min, for this run was held to 48 processors and the final run (1 h 58 min) used up to 160. The times of the steps can be compared: the same 250 steps took 10.1 hours
together in the images and 10.8 in the former way. The images cost no time. At least 300 GB stayed free.

**One normal, N3, whole, from the images with `--read-only`** (1 h 48 min), taken by `tools/normals.py add` as if it were not there, its record compared with the one in use (`bin/normal_record.py --same`):

- **Read for read the record is equal**: both alignments, the split reads, the bins of the copy number and of the gene-level step, the genotypes. Depth, sex and person pass.
- Of the tables beside it the segments, the coverage, the junctions on GRCh38 and all 383,150 small variants are equal. What differs: words and marks that later commits brought, the sex that was
  given on the sheet this time, versions with digests, and nanomonsv's count of reads at two of 920 junctions (211 and 214, 36 and 37).
- That count changes in every run: the step was repeated on the same alignment in both ways, and the same two junctions differ between two runs in the image as between two in the former way.
- The run found a gap in `assets/software.tsv` (no row for CNVkit), for which every new normal would have been refused. Repaired.

## The places

Every fixed place in the configuration stands under one of nine roots in `nextflow.config` (`root_references`, `root_genomes`, `root_t2t`, `root_panel`,
`root_normals`, `root_software`, `root_environments`, `root_work`, and `root_mount`, which the containers see). On gandalf every value is the same as before:
compared for all parameters of the configuration. On another computer the roots are given anew, by `--root_references PLACE` and so on, or in one
file with `-params-file`. `tests/test_places.py` fails when a place stands anywhere else.

`assets/reference_files.tsv` lists every reference file a run reads: 24 rows, 70 GB, with version, size, checksum, source and licence. The locked panel and
the normals are not in it. They stand in a second table beside the panel on gandalf, of the same form, which is in no repository.

    python3 bin/check_places.py check --table assets/reference_files.tsv --sums

says for every row whether it is the same, different, or not there.

**What a run fetches from the internet.** One step: REPORT_VARIANT_SERVICES asks the outside services on small variants (`assets/small_variant_services.tsv`),
with position, alleles and HGVS alone, and keeps every answer. `--variant_services_offline true` uses the kept answers only. It also asks the
VariantValidator that runs on gandalf itself. No other step fetches anything; no reference file, model or image is fetched by a run.

## On another computer

**Tried on gandalf as if it were another computer** (2 January 2027). A folder got real copies of everything another computer would get: the files of both tables, the
images loaded from their saved files into a storage of its own, the repository from git, and the sequencer's files of the B-lymphoblastic sample under a name by lesion.
The run was started in a name space of its own, in which `/goast` held this folder and nothing else, and the environments in the home folder were not there. Neither Nextflow nor a step could
see anything of the usual places; the 94 steps were given this folder alone. The processor was the same, so nothing was learned on other processors.

**It ran to its end and the results are those of the usual places**, compared with a run of the same sample alone (`tools/compare_runs.py`, file by file). Both alignments hold the same
records, in every field and tag (52.4 million in each). The commit as it was pushed was run there once more, by `tools/fresh_server.sh run`, and it names its commit. All calls, the copy number, the classifiers and the star alleles are equal. What differs has these causes:

| what | cause |
|---|---|
| the protein names VariantValidator gives, in the tables (`VV_...`) and on the pages of the variants | it runs on gandalf alone. The pages say "not assessed: the step VariantValidator did not run" in their place |
| the answers of the outside services | they were not asked; on a new computer there are no kept answers either, until the services are set up |
| `stored_patients_...`, how many earlier patients have a junction too | the laboratory's stored junctions are in no table of files and were not given. Without them the run says so and goes on |
| the name of the sample, in tables, file names and pictures | it is another name |
| what differs between any two runs (below, and `assets/compare_known.tsv`) | not a matter of the computer |

**What was missing, and stopped the run or would have.** None of it shows on gandalf, where the files are always there. All repaired:

1. `runIchorCNA.R` reads a small file with the chromosomes' lengths from a fixed place. It is a parameter now (`ichorcna_seqinfo`) and stands in the table of files.
2. gnomAD and ClinVar need the file `VERSION.tsv` beside them, gnomAD the list of its regions too.
3. The table of the normals names their small records by gandalf's places. Where such a place is not there, the same place beside the table is taken. The small records had to go into the second table of files.
4. SPARSH, SPARSH multiome and OncoVI are known by their git folder, which a copy of the listed files leaves out. `bin/check_places.py copy` takes it along.
5. The digests of the other computer were written into files of the repository, and the run could then no longer name its commit. They go into a file of their own (`tools/images.py moved --config FILE`).

### How it is done

    python3 bin/check_places.py copy --table assets/reference_files.tsv --root root_references=FOLDER/refs ...    # on gandalf: what has to be taken along
    tools/fresh_server.sh look --place FOLDER                                                                     # on the other computer; its head says what has to lie in FOLDER
    sudo tools/fresh_server.sh install --place FOLDER
    tools/fresh_server.sh all --place FOLDER                                                                      # fetch, images, files, run, compare

`tools/fresh_server.sh` is made for Rocky Linux 9 and installs podman 5.4.0, Java 21.0.8 and Nextflow 25.10.0, as gandalf has them. It rents nothing, and holds no key, no name of a project and no price.
Its words `run` and `compare` were tried in the folder described above, `images` and `files` by their commands, and the packages of `install` into an empty root. **It has not been run on a new server.** A run takes hours: start it
in `tmux` or with `nohup`. Called again, `run` goes on where it stopped.

- The folder lies neither under `/goast` nor under `/home`: the images hold files of their own there.
- Every step has to see one file system. This fits a server or a cluster with a common disk. For a service with object storage (AWS Batch, Google Batch) the folder has to be a mounted disk.
- `podman save` and `load` keep the id of an image, and its digest changes. The ids are compared with the table before the new digests are written.
- **A change of a container's options does not redo a step with `-resume`**: Nextflow does not count them. So a step taken from before the repair of Clair3 (`--read-only`) kept the former result until
  its work folder was put aside. The comparison found it: the other computer had the result of the final run, and the run it was compared with had not.

### What a machine needs

For one whole sample (62 million records, 92 GB of sequencer's files; measured on gandalf, AMD EPYC 9654):

| | |
|---|---|
| to be uploaded | reference files 70 GB, panel and normals 6 GB, git folders 0.3 GB, images 32 GB (packed), the sample 98 GB: **some 206 GB** |
| disk | the uploaded files (206 GB), 77 GB for the unpacked images, 176 GB of work folder and 110 GB of results: some 570 GB at the end. **700 GB for one sample**, 385 GB more for each further one with its sequencer's files |
| memory | 82 GB at the highest by the steps' own figures, 68 GB by the computer's. **128 GB is enough, 192 GB leaves room**. A step that reserves more than the machine has is given what there is |
| processors | 48 were kept busy in the large steps. The network is not used |

| processors | time for this sample |
|---|---|
| 48 | 2 h 25 min (as run, in three stretches, and as planned) |
| 32 | 2 h 40 min (planned) |
| 64 | 1 h 52 min (planned) |
| 96 | 1 h 18 min (planned) |
| 16 | 4 h 20 min (planned) |

"Planned": the steps of this run with their processor time put one after another as their processors allow, where a step that gets fewer processors takes longer by what it kept busy. It is an estimate. The longest chain of steps
alone takes 74 min; more processors do not help beyond that.

**What runs slower on a rented machine**: the alignments (25 min each on 48 processors), SPARSH's reading of the methylation (27 min, 22 processors and much reading), DeepSomatic (31 processors) and
Clair3 do most of the work. **gandalf's 48 processors are 48 whole cores; a rented "virtual" processor is as a rule half a core** (one of two threads), so 48 of them do less than 48 here, and the times above
are those of about twice the number of rented ones, unless the machine is taken with one thread for each core. Steps that read whole alignments (the pileup, the quality figures, nanomonsv) wait for the
disk: a network disk of few hundred MB a second would hold them up, a local or fast one would not. Without AVX-512 the neural networks (ClairS-TO, Clair3, DeepSomatic) take longer; by how much was not measured.

### Still to decide

1. **Renting a machine and uploading anything needs the laboratory's word.** A read identifies its person.
2. May the small records of the normals N1 to N3 go there? They hold reads of healthy people. Without them (`normals_hg38` null) the places of the small variants and hotspots are not read in the normals, and the report says so.
3. The stored junctions of the laboratory: taken along, or left out.
4. VariantValidator with its database is neither among the images nor among the files. Without it the protein names come from VEP alone.
5. The keys of the outside services (`bin/with_service_credentials.py`) have to be set up there; none goes with the images. COSMIC and OncoKB have to be got under an own licence.
6. The normals and the stored junctions belong to the laboratory's reads, kit and basecaller. Elsewhere the marks they give hold only for samples made in the same way.
7. A test sample that may leave gandalf, with known results, does not exist.
8. Linux on an x86-64 processor with AVX2. The programs are not built for ARM.

### Which results could differ on another processor, and why

These differ already between two runs on gandalf, with or without images:

| result | what differs | why |
|---|---|---|
| Sniffles | the order of the read names in a row | they are gathered by several processes |
| ichorCNA | depth and segments by less than 1 in 5 million, its fitted precision by 1 in 5,000 | sums made by several threads in another order |
| SAVANA | the numbers in the names of its events | given in the order the processes end |
| nanomonsv | the order of the words in its filter column; at single junctions the count of reads by 1 to 4 | a set without an order; the count changes between runs on the same alignment, why was not looked into |
| ALLCatchR2 | the picture of the sample among others | drawn anew with chance in it |

And one depends on who runs it: Clair3's quality for sites without a variant (point 10 above). Without `--read-only`, a container whose user may write beside Clair3's code
gives the other result.

On another processor these can differ as well. They were not measured, for there is no second computer:

| result | why | what can come of it |
|---|---|---|
| ClairS-TO, Clair3, DeepSomatic | neural networks (PyTorch, TensorFlow). gandalf's processor (AMD EPYC 9654) has AVX-512, and the libraries choose other routines where it is missing. A graphics card does so too | last decimals of a quality; a call exactly at a limit could change its side |
| SPARSH and the classifiers of SPARSH multiome | the same | last decimals of a score; the class only where two are nearly equal |
| copy number (fit, segments of CNVkit, ichorCNA) | sums in the libraries for linear algebra, chosen by the processor | last decimals; the border of a segment in rare cases |
| alignments | minimap2 gives the same by its design. The order of reads with the same start can depend on threads and memory of the sorting | no count changes |
| pictures | fonts and drawing library come with the image | none expected |
| outside services | the answers of the day they are asked | not a matter of the processor; the kept answers are the same |

Before a second computer is used for patients, the three leukaemia samples and one normal should be run there and compared, as it was done here.

## The licences

`assets/licences.tsv` has a row for each. A reading by the maintainer and no legal advice. In short:

| | |
|---|---|
| may be given on, with its licence | the base, conda-forge and bioconda packages, minimap2, samtools, Severus, Sniffles, cuteSV, nanomonsv, SAVANA, CNVkit, ExomeDepth, ichorCNA, ClairS-TO, Clair3, DeepSomatic, VEP, PharmCAT, CAVA, OncoVI's program, gnomAD, ClinVar, the genomes |
| **the other side has to get it for itself** | **COSMIC** (in OncoVI's lists), **OncoKB** (OncoVI's lists), **modkit** (research use alone), PEAR (used by no step) |
| not to be given on | SPARSH, SPARSH multiome and their models, the panel, the normals (the laboratory decides); MDALL and AMLmapR, whose makers wrote down no licence |
| to be asked | ALLCatchR2, the model of Clair3, the tables of UCSC, Illumina's list of sites |

**For academic use alone: COSMIC, OncoKB, modkit, PEAR.** ANNOVAR is not used since 2 January 2027. Whether reports for patients fall under it is a question for the makers, on gandalf as
in a cloud. So the images sparsh, sparsh_multiome and cnvkit cannot go to a public registry as they are.

## To make them again

    python3 tools/images.py build  --store FOLDER      # on gandalf: from the environments and from Docker's storage
    python3 tools/images.py verify --store FOLDER
    python3 tools/images.py recipes ; python3 tools/images.py steps

After a change of an environment: the lists of `docs/SOFTWARE.md` first, then the image. An image built twice from the same files has another digest, for
it holds the time it was built.
