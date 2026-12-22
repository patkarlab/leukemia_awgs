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

## What the pipeline relies on (please keep stable, or tell us before it changes)

1. `run_bam.py --sample --bam --bam_build hg38 --reference --weights_root
   --modkit_bin --samtools_bin --threads --device cpu --out_dir`.
2. `<out_dir>/<sample>.summary.json` with `qc.qc_gate.passed` (true or false)
   and `qc.qc_gate.message`. The pipeline's status row is "assessed" or
   "not assessed: <that message>".
3. Exit code 0 when the methylation check fails (the pipeline does not pass
   `--strict_qc`: a sample that cannot be assessed is not a failed run).
4. Nothing is written into the tool's own folder during a run (the pin check
   refuses a checkout with an added or changed file). Bytecode is switched
   off by the pipeline (`PYTHONDONTWRITEBYTECODE=1`).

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
3. **A tag for every released state.** The pin is a tag. On 22 Dec 2026 the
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
6. **Empty `bam_staging` folder** is left in the output folder; the pipeline
   removes it. Not needed when the input is one indexed file.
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

## SPARSH (the classifier, `patkarlab/sparsh`): not wired

No clone of `patkarlab/sparsh` is on the server (an environment named
`sparsh` is, built from an `envs/sparsh.yml`), and this pipeline's account
cannot read the repository. `--sparsh` therefore stops the run at the start
with a message instead of doing nothing. Needed to wire it:

1. the repository on the server (or readable), and the tag to pin;
2. the command that classifies one sample, and whether it reads the
   multiome tool's `<sample>.sparsh_ont_binary.csv` (written in the trial)
   or its own modkit pileup on GRCh37;
3. the weights folder and a checksum list;
4. the file that holds the class and the probabilities, with its fields;
5. what it writes when it cannot classify.

The multiome tool's summary already has a slot for it
(`sparsh_panheme_slot`, status "not_loaded" in the trial: its weights are not
attached) and takes ready predictions through `--sparsh_predictions`.
