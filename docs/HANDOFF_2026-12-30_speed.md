# Handoff: less time with the same results, 30 Dec 2026

It closes points 1 to 20 of `docs/speed/WORK.md` (branch `design/report-layout`, 3fbdcdf). `docs/HANDOFF_2026-12-29_multiome_070.md`
holds the state before it. The rules, the user's decisions, the working procedure and the paths are in
`docs/HANDOFF_2026-12-27_report_phase.md`, sections 2 to 5, and stay in force; the known results that must hold are in
`docs/HANDOFF_2026-12-27_report_phase_end.md`, section 2.

**The final timed run (points 19 and 20) is done: 1 h 57 min 48 s, section 12.** The second trial of Wakhan waits for the user's word.

Limit of everything reported here: **regression only**. Which calls are true is for the user to judge. No validation sample sheet was
asked for.

The baseline is the timed run of 27 Dec 2026: three samples, 234 tasks, 2 h 42 min 33 s, 160 processors to reserve, 48 at most for a step.
"The largest" is the largest of its three samples: 97.7 GB from the sequencer, 52,253,721 primary records.

## 1. What was built

| Point | Commit | What | Proof |
|---|---|---|---|
| 8, 9 | 21103c2 | the depth of a sample is counted once (PANEL_BINS, PANEL_DEPTH), GENE_CNV reads the counts | all 476 files of each of the three samples the same byte for byte, by a run of the changed modules |
| 3, 5 | 9fd5bbb | the merge counts on the sequencer's own files and hands the number on; hg38: threads, a buffer before the aligner, a faster sort | hg38 alignment of the largest sample identical |
| 6 | c0402c7 | SPARSH_PILEUP keeps its input; threads for `samtools view`, `samtools reset` and the counts | alignment on GRCh37 identical, pileup the same byte for byte, results of the classifier the same |
| 4 | 65008fc | T2T: threads for the check of the SA tags | alignment identical on the largest sample and on the normal N3 |
| 10, 11 | 65a95c7 | reservations from measured use, `conf/resources.config` | no tool is told another number (`tests/test_resources.py`) |
| 14 | this commit | the phases of the multiome tool measured, requests 9 and 23 in `docs/SPARSH_INTERFACE_REQUESTS.md` | |

**Identical** means for an alignment: the same checksum of `samtools view` without the header, so the same records with all tags in the
same order. The headers differ in `@PG` lines only. Each commit: all test files pass, both stored replays of the legacy panels identical, stub run
and lint without an error, scan zero. The 16 known results hold in the reports in use; no report was built again.

No caller, option, threshold, reference, index or version was changed.

## 2. The critical path of the timed run

The largest sample decided the time. Of 2:42 its own chain worked 1:58; about 44 minutes it waited, nearly all of it for processors that
other steps had reserved.

| Step | ran | waited before it |
|---|---|---|
| MERGE_MINKNOW | 0:13 | 0:02:30 |
| REALIGN_HG38 | 0:49 | 0:15:38, for processors |
| SPARSH_PILEUP | 0:30 | 0:25:37, for processors |
| SPARSH | 0:04 | |
| SPARSH_MULTIOME | 0:20 | |
| checks, versions, REPORT_CASE, index | 0:02 | |

- Faster would shorten the run: these steps.
- Not on the path, but they held processors it waited for: REALIGN_T2T, GENE_CNV, ICHORCNA, ANNOVAR, CLAIR3_PHASED, DEEPSOMATIC, SAVANA. So no point of the work was left
  out: T2T, the depth and the reservations free processors.
- Would not shorten it: every step of small variants, junctions, copy number, pharmacogenomics and pages by itself. After 1:55 about half of the
  processors or fewer were reserved.
- **The pipeline of today is slower than the baseline on that path**: since then the reads outside the targets are chosen in a step of its own
  (OFF_TARGET_READS, 416 s for the largest), and the multiome tool 0.7.0 takes 23 minutes instead of 20.

## 3. The alignments

**Merge.** Of its time 317 / 156 / 292 s were copying and 462 / 220 / 389 s counting. The count is now made beside the copy, on the sequencer's files.
This departs from the wording of point 5 (threads for the count afterwards): on the merged file 16 threads still take 235 s, on the 78 input files side by side it takes 71 s,
with the same number.

**hg38.** Threads for `samtools fastq` and memory for the sort alone did nothing for the aligner: 1,503 s against 1,496 s. minimap2 reads its next portion only when it has written
the last, and `samtools fastq -T '*'`, bound to one thread for the text it writes (750 s by itself), stood still meanwhile. **Two things go beyond the list of point 3**
and serve its aim: a buffer of 8 GB between the two (`bin/pipe_buffer.py`, hands on every byte in its order), and 24 threads for the sort,
whose last merge took 10 minutes and takes 4.

| Largest sample | timed run, beside others | trial, machine idle |
|---|---|---|
| MERGE_MINKNOW | 778 s | 130 to 158 s, files in memory |
| REALIGN_HG38 | 2,956 s | 1,634 s (2,187 s without the buffer and the sort threads) |
| REALIGN_T2T | 1,633 s | 1,497 s |
| SPARSH_PILEUP | 1,819 s | 1,533 s |

**T2T.** Only the check at the end has threads. The commands of the alignment are held as text by `tests/test_alignment_steps.py`. Proof on
the normal N3 (96 files, 39,207,267 primary records): the checksum of its new alignment is that of the kept one, and the check gives 0 as before.
The kept one was made with 40 threads of minimap2 and this one with 48, so the number of threads changes nothing either.

**Pileup from the sequencer's file: not allowed by its own condition.** The records on GRCh37 are the same as a set (68,859,527), but the pileup is not: 463,426 of
53,793,155 rows hold other counts and 15,337 rows are new. modkit takes its threshold from about 10,000 sampled reads, and which reads those are depends on the order
of the records (0.6895 against 0.6914). The same alignment piled up twice gives the same file. (That trial read and
sorted with samtools 1.23.1 of the pipeline instead of 1.25 of the classifier's environment; the pileup was made again with the classifier's own modkit and was the same as in the trial.) The call of the classifier was the same and its probabilities
differed in the fifth decimal; the multiome tool was not run on it, because the pileup had decided. The input stays the hg38 alignment.

**Decompressing once for all alignments** (point 7): after these changes three steps still unpack the merged file or its reads, about 400 processor-seconds each, on side threads that
no aligner waits for. It would save nothing on the path and would need several hundred GB of unpacked reads for each sample.

## 4. The gene-level step

One count takes 38 to 70 s with two threads; GENE_CNV takes 66 s where it took 352 s with 16 processors reserved. For 21 samples each step would have counted 21 alignments, about 35 minutes with 16 processors
reserved, 21 times; now there are 21 counts of about a minute and 21 steps of about a minute, with 2 processors each. The time of 21 samples is worked out, not
measured. Nothing of CNVkit was built; the counting step takes any file of bins.

## 5. Reservations

Processors and memory reserved; used is the mean number of processors and the highest memory over the three samples.

| Step | before | now | used |
|---|---|---|---|
| MERGE_MINKNOW | 16, 32 GB | 8, 8 GB | 0.7 before; 4 with the count beside the copy |
| GENE_CNV | 16, 32 GB | 2, 8 GB | 1.0, 0.5 GB |
| ICHORCNA | 16, 32 GB | 2, 8 GB | 1.1, 0.4 GB |
| ANNOVAR_SMALL_VARIANTS | 16, 32 GB | 2, 8 GB | 1.0, 0.7 GB |
| IGV_VARIANT_PAGES, IGV_DUPLICATION_PAGES, IGV_SNAPSHOTS | 16, 32 GB | 2, 8 GB | 1.0, 0.1 GB |
| SPARSH | 16, 32 GB | 4, 16 GB | 2.5, 8.8 GB |
| SEVERUS | 16, 32 GB | 8, 32 GB | 3.3, 13 GB; the tool keeps its 16 threads |
| CUTESV | 16, 32 GB | 16, 64 GB | 10, **39.3 GB** |

Left as they are: NANOMONSV (uses 5 of 16) and SAVANA (11 of 32), which hand their number to the tool; ONCOVI (5 of 16, half a minute); VEP, ClairS-TO, DeepSomatic,
Clair3 and CAVA, which run in containers the trace does not see (point 12: to be measured in the final run).

## 6. Copies on the disk (point 13): nothing to build

The two alignments are published as copies: 237 GiB for three samples (148 hg38, 89 T2T), a second time what the work folder holds, as `du` counts it. **On this server they cost
neither time nor space.** The file system (XFS with reflink) lets a copy share the blocks of the original until one of the two is changed, and Nextflow with
its present Java copies that way. Tried with an alignment of 32 GB, published by a small Nextflow run with `mode: 'copy'`: the whole run took 3 s and the free space did not change.

A hard link would do as well, when both folders are on one file system, but gains nothing here, and three things would go wrong with it:
- on two file systems the link fails, and the step with it;
- both names are one file: whoever changes the published file in place changes the cached result of the task, and a resumed run would not notice. A copy that shares its blocks does not have this;
- as with shared blocks, the space comes back only when both are deleted.

Proposed: leave the copies as they are. Two cautions: an output folder on another file system costs the full time and space; and `du` over the work folder and the output
together shows more than the disk has lost, so the free space is read from `df`.

## 7. The multiome tool, 0.7.0 (point 14)

| Phase, seconds | largest | smallest | third |
|---|---|---|---|
| extraction of all reads (second input) | 157 | 123 | 146 |
| extraction of the main input | 153 | 113 | 148 |
| expression | 21 | 28 | 22 |
| **rearrangement screen** (with the hot spot reads, under 1 s) | **332** | **166** | **273** |
| marrow population view | 253 | 197 | 221 |
| marrow panel | 345 | 173 | 284 |
| outside classifiers | 117 | 125 | 121 |
| pages and tables | 12 | 13 | 12 |
| whole | 1,390 | 939 | 1,226 |

The log names four phases only; the others are read from the times of the files the tool writes.

Options it has: `--no_ichorcna`, in use. `--skip_r_plots` would leave out the drawings of the outside classifiers, about a minute; they stand on the tool's own page, which is
published, so this is the laboratory's to say. **There is none to skip the rearrangement screen**: request 9 now carries these times, and request 23 asks for the three readings
of the same alignment side by side. Both together would bring the largest sample from 23 to about 13 minutes, at the end of the path.

## 8. What the path should lose

The schedule of the timed run was worked out again from its trace, with the queue of Nextflow as it is; that gives 2:34 for the 2:42 measured. Then with the new steps and times:

| | whole run |
|---|---|
| the pipeline of yesterday (off-target step, 0.7.0) | 2:41 |
| the pipeline now | 2:09, between 2:03 and 2:19 |
| the same if the pileup could start with the other alignments | 1:48, between 1:45 and 1:54 |
| without any waiting, however many processors | 2:05 yesterday, 1:33 now |

**So about half an hour less.** The range is that of the times of merge, alignment and pileup beside other steps. The order in which large steps find room moves the end by several minutes either way.

What decides now: the largest sample still waits about half an hour in all for room for its hg38 alignment and its pileup.

## 9. Proposals, none built

1. **The pileup from the sequencer's file**, about 20 minutes. It needs a decision on the threshold of modkit: a fixed one, or one estimated from reads in a stated order. Either changes the
   pileup a little, once, for every sample; the classifier's results would have to be compared on all three.
2. **The buffer for REALIGN_T2T and more threads for its sort**, some minutes of 48 processors. The records would be the same by the same proof. It was left out because point 4 allows the check alone.
3. **The containers.** CLAIR3_PHASED reserves 48 and DEEPSOMATIC 32; what they use will be known after the final run.

## 10. State of the server

- Cleaned before the work, at the user's word and after checking that nothing used them: the clone of the multiome tool 0.6.8 (431 MB), its weights (2.5 GB),
  `addons_sparsh_multiome_before_v10/` (140 MB) and `report_before_v10/` (1.4 GB). The pinned clone of 0.7.0 and its weights were checked by checksum before and after.
- The work folder of the timed run (554 GB), the alignments of the normals and every folder of the SPARSH session stand as they were. The kept alignment of N3 was only read.
- The large files of the trials are deleted; the logs and checksums stay in the scratch folder. Free now: 1,075 GB.
- No other session ran a program on the machine during the work.
- Nothing was uploaded.

## 11. Open

1. The final timed run is done: section 12. The speed work is accepted and finished. The work folders of the baseline and of the final run stay until the laboratory says otherwise.
2. The proposals of section 9.
3. The second trial of Wakhan (`docs/copy_number_trials/WAKHAN_TRIAL_2.md`), after this work, on the user's word.

## 12. The final timed run (points 19 and 20)

30 December 2026, commit f8a6676, the three samples from the sequencer's files, without resume, both classifiers on, 160 reserved processors.
250 steps, all finished, none failed, none repeated.

**1 h 57 min 48 s, against 2 h 42 min 33 s: about 45 minutes less.** The reckoning of section 8 had said 2:09, between 2:03 and 2:19. The lowest free space was 438 GB.

### The critical path

| Step | sample | ran | waited before it |
|---|---|---|---|
| MERGE_MINKNOW | acute myeloid | 0:02 | 0:02 |
| REALIGN_HG38 | acute myeloid | 0:11 | |
| REALIGN_T2T | mixed phenotype | 0:19 | 0:08, for processors |
| DEEPSOMATIC | acute myeloid | 0:09 | 0:19, for processors |
| SPARSH_PILEUP | acute myeloid | 0:16 | 0:28, for processors |
| SPARSH_PILEUP | B-lymphoblastic, the largest | 0:29 | 0:21, for processors |
| OFF_TARGET_READS | the same | 0:06 | |
| SPARSH_MULTIOME | the same | 0:22 | |
| checks, versions, REPORT_CASE, index | the same | 0:02 | |

A wait is the time from the last input of the step to its start; the steps above it in the table fill that time. The largest sample alone, without any waiting, would need 1:26.
From 0:25 to 1:00 all 160 processors were reserved; after 1:30 fewer than 60.

| Step, largest sample | baseline | final run |
|---|---|---|
| MERGE_MINKNOW | 0:13 | 0:05 |
| REALIGN_HG38 | 0:49 | 0:22 |
| SPARSH_PILEUP | 0:30 | 0:29 |
| OFF_TARGET_READS | in the tool's own step | 0:06 |
| SPARSH_MULTIOME | 0:20, an older version | 0:22, 0.7.0 |

### What the steps used

| Step | reserved | used, mean | most memory |
|---|---|---|---|
| REALIGN_T2T | 48 | 28 to 29 | 23 GB |
| REALIGN_HG38 | 48 | 34 to 35 | 82 GB |
| SPARSH_PILEUP | 32 | 22 | 31 GB |
| SPARSH_MULTIOME | 16 | 24 to 31 | 13 GB |
| NANOMONSV | 16 | 5 | 10 GB |
| SAVANA | 32 | 10 to 11 | 21 GB |
| COPY_NUMBER_ALLELES | 16 | 9 | 2 GB |

The steps in containers, which the trace of Nextflow cannot see, read once a second from the machine:

| Step | reserved | used, mean | the busiest 10 seconds | most memory, without the file cache |
|---|---|---|---|---|
| DEEPSOMATIC | 32 | 49 to 56 | 117 | 29 GB |
| CLAIR3_PHASED | 48 | 21 to 22 | 35 | 55 GB |
| CLAIRS_TO | 16 | 14 to 15 | 56 | 9 GB |
| VEP_SMALL_VARIANTS | 16 | 9 to 10 | 15 | 2 GB |
| CLAIR3_REFERENCE_CALLS | 16 | 7 | 11 | 7 GB |
| CAVA_SMALL_VARIANTS | 2 | 1 | 1 | 1 GB |

DeepSomatic uses more than it reserves, CLAIR3_PHASED less than half. No reservation was changed for it.

### The comparison with the reports in use

Every published file of the three samples was compared by value, 10,896 in each run, and the six alignments record for record.

- The six alignments are identical, every record with all its tags in the same order.
- No result differs in any table of the pipeline. The 16 known results hold.
- Different and accepted, because they are no results: the running numbers of SAVANA's records and the cells that quote them (each record has its twin, and one list of old and new
  numbers explains every change); the order of words in nanomonsv's filter column and of read names in Sniffles; values of ichorCNA's tables by at most 6e-10; run times, dates, versions,
  command lines, log lines and counts of questions asked outside. The file list of a report has two rows fewer (the run's own report and time line, not yet written then), the table of versions three more (programs of this work).

**Three differences went beyond that. The laboratory accepted them on 30 December 2026:**

1. **The line `spliceai2Summary` of MobiDetails.** The service no longer gives this field. The answers of the baseline are of 26 December, those of this run of 30 December. All 58 records with
   that field lack it now (18 B-lymphoblastic, 16 acute myeloid, 24 mixed phenotype). In the report the folded list "Every field of the record" is one line shorter in 55 of them; the other three held
   "None", which was never drawn. No other field of any answer differs. Asked again for two of the variants, the service does not give the line. The column SpliceAI of the report comes from GeneBe, whose answers are
   the same in both runs.
2. **Fitting values in ichorCNA's working file** (`.RData`): up to 0.098 in a parameter of the fit (lambda). The fit ends where rounding lets it; its tables are equal to 6e-10 and its parameter files are the same byte for byte. The report does not read the file.
3. **The drawing of the T-ALL map of SPARSH multiome** (ALLCatchR2): a small area of the picture differs in each sample, most likely where the label of the sample is put. The table of the coordinates is identical.

This is a regression test only: that two runs agree does not say which calls are true. That is the laboratory's to judge.
