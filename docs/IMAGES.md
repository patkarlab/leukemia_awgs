# The environments as images, and the places of the server

Result of docs/containers/WORK.md (branch `design/report-layout`), parts C and D. January 2027. What the samples are read with stands in
`docs/SOFTWARE.md`; this note says how the same software runs from images, and what has to be taken along to another computer.

**No tool got another version, no setting changed.** The usual way stays the default. The images are used with

    nextflow run main.nf -profile gandalf,images ...        (instead of -profile conda,docker,gandalf)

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

`assets/step_software.tsv` is the list of all 101 steps: the environment each uses today, the image its script starts today, programs at a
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
6. podman gives a step all processors of the computer, whatever `taskset` the run was started with. `--image_processors 0-47` sets them.
7. The environment `targeted-seq` holds 32 GB of annotation of AnnotSV, which no step reads. It is left out of the image cnvkit.

8. **The environments are not complete in themselves.** They take some libraries from the system: the Perl that runs ANNOVAR needs `libcrypt.so.1`. Six
   packages with such libraries are in the base for that reason. `tools/images.py verify` names every library an environment finds outside and not inside.
   Who makes the environments again on another system needs them there too.

Programs outside the environments or put in by hand: modkit 0.6.4 (one file of an older environment), `runIchorCNA.R` 0.4.0, the scripts of ANNOVAR, and
the checked-out repositories OncoVI, SPARSH and SPARSH multiome. The first two are in the images. ANNOVAR, OncoVI, SPARSH and SPARSH multiome are not: they
are read from their places like reference files. Packages put in by pip or by R beside conda stand in the lists above, with the commit
where they came from GitHub.

On gandalf a step sees `/goast` of the server, which covers what an image holds under `/goast`: the R environment of the add-on and
`runIchorCNA.R`. They are the same files by their checksums, and on a computer with another `root_mount` the image's own are used.

## The places

Every fixed place in the configuration stands under one of nine roots in `nextflow.config` (`root_references`, `root_genomes`, `root_t2t`, `root_panel`,
`root_normals`, `root_software`, `root_environments`, `root_work`, and `root_mount`, which the containers see). On gandalf every value is the same as before:
compared for all parameters of the configuration. On another computer the roots are given anew, by `--root_references PLACE` and so on, or in one
file with `-params-file`. `tests/test_places.py` fails when a place stands anywhere else.

`assets/reference_files.tsv` lists every reference file a run reads: 24 rows, 99 GB, with version, size, checksum, source and licence. The locked panel and
the normals are not in it. They stand in a second table beside the panel on gandalf, of the same form, which is in no repository.

    python3 bin/check_places.py check --table assets/reference_files.tsv --sums

says for every row whether it is the same, different, or not there.

**What a run fetches from the internet.** One step: REPORT_VARIANT_SERVICES asks the outside services on small variants (`assets/small_variant_services.tsv`),
with position, alleles and HGVS alone, and keeps every answer. `--variant_services_offline true` uses the kept answers only. It also asks the
VariantValidator that runs on gandalf itself. No other step fetches anything; no reference file, model or image is fetched by a run.

## The licences

`assets/licences.tsv` has a row for each. A reading by the maintainer and no legal advice. In short:

| | |
|---|---|
| may be given on, with its licence | the base, conda-forge and bioconda packages, minimap2, samtools, Severus, Sniffles, cuteSV, nanomonsv, SAVANA, CNVkit, ExomeDepth, ichorCNA, ClairS-TO, Clair3, DeepSomatic, VEP, PharmCAT, CAVA, OncoVI's program, gnomAD, ClinVar, the genomes |
| **the other side has to get it for itself** | **ANNOVAR** (not to be given on, not even to another group), **COSMIC** (in ANNOVAR's tables and OncoVI's lists), **OncoKB** (OncoVI's lists), **modkit** (research use alone), PEAR (used by no step) |
| not to be given on | SPARSH, SPARSH multiome and their models, the panel, the normals (the laboratory decides); MDALL and AMLmapR, whose makers wrote down no licence |
| to be asked | ALLCatchR2, the model of Clair3, the tables of UCSC, Illumina's list of sites |

**For academic use alone: ANNOVAR, COSMIC, OncoKB, modkit, PEAR.** Whether reports for patients fall under it is a question for the makers, on gandalf as
in a cloud. So the images sparsh, sparsh_multiome and cnvkit cannot go to a public registry as they are.

## To make them again

    python3 tools/images.py build  --store FOLDER      # on gandalf: from the environments and from Docker's storage
    python3 tools/images.py verify --store FOLDER
    python3 tools/images.py recipes ; python3 tools/images.py steps

After a change of an environment: the lists of `docs/SOFTWARE.md` first, then the image. An image built twice from the same files has another digest, for
it holds the time it was built.
