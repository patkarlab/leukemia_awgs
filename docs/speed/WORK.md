# Speed of the pipeline (written 29 December 2026)

Base: `develop/v0.3` after the move of the SPARSH multiome pin to 0.7.0. This file replaces the older timing prompt.
Baseline: the timed run of 27 December 2026, three samples, 234 tasks, **2 h 42 min 33 s**
(`docs/HANDOFF_2026-12-27_report_layout.md`, section 3).

The aim is less time with the same results. No caller, option, threshold, reference, index or version changes.

## The rule above all others

The normals of the pan-heme panel were aligned with MERGE_MINKNOW and REALIGN_T2T as they stood on 29 December 2026. Patients must be
aligned in the same way. So in REALIGN_T2T the version of minimap2, the index, its options and its number of threads stay as they
are. Only the programs before and after it may get more threads or memory.

"Identical" means, for an alignment: the same records, with all their tags, in the same order. The header may differ only in the lines
that record a command (`@PG`). Compare the checksum of `samtools view` without the header, on the file as it is. If only the order of
records at one position differs, that is not identical: stop and show it.

## A. Look first, change nothing

1. From the trace of the timed run draw the critical path: the chain of steps that decides the total time, with the time each one
   ran and waited. Say which steps would shorten the run if they were faster and which would not. If an item below is not on the
   path and frees no processors that the path waits for, say so and leave it out.
2. Say what other sessions run on the machine now.

## B. The alignments

3. REALIGN_HG38. The aligner has 48 processors and uses 15, because the steps around it run on one thread.
   - threads for `samtools fastq -T '*'`;
   - threads for the two counts of primary reads, or the first count taken over from MERGE_MINKNOW, if it is counted there in the same way
     (`-F 0x900`; the count there today has no filter);
   - memory for each thread of the sort, as in REALIGN_T2T, so that fewer temporary files are written.
4. REALIGN_T2T. Only the check for old names in the SA tags after the alignment: it reads the whole file on one thread. Give it threads. The
   result of the check stays the same.
5. MERGE_MINKNOW. `samtools cat` stays, because it copies blocks. The count of the reads afterwards gets threads. Say how much of the
   6 to 13 minutes is copying and how much is counting.
6. SPARSH_PILEUP waits for the hg38 alignment, turns it back into reads and aligns them to GRCh37. Test whether it can take its
   reads from the merged sequencer file instead, so that it starts at the same time as the other alignments. The gate for methylation
   tags would then read the same file. Allowed only if on one sample the pileup is identical, the records of the GRCh37 alignment are the same
   as a set, and every result of SPARSH and SPARSH multiome is the same by value. If not, keep the present input and only add threads
   to the first `samtools view` and to `samtools reset`, where they take them.
7. Decompressing the sequencer file once for all alignments: do not build it. Say in two sentences what it would save after items 3 to 6.

## C. The gene-level step

8. GENE_CNV counts the depth of every other sample of the run again for each sample, so the work grows with the square of the number
   of samples. Make a step of its own that counts the depth of one alignment once (`sample_bins` of `bin/call_gene_cnv.py`, same
   bins, same mapping quality) and writes it without rounding. GENE_CNV reads these files. The same files will later hold the normals, so the file
   names in its head the panel file by checksum, the bin size and the mapping quality, and GENE_CNV stops if they differ between files.
   The counting step takes its bins from a file and does not make them itself. The same step will later count the target and background bins of
   CNVkit. CNVkit's own count (`samtools bedcov` without `-j`) gives full depth to a deletion that lies inside a read, which
   `bin_depth` avoids on purpose, so its count will not be used. Nothing of CNVkit is built in this round.
9. Proof: all tables of GENE_CNV identical on the three samples, byte for byte. State the time for 3 samples before and after, and
   the time expected for 21 from the time of one count.

## D. Reservations

10. Set processors and memory for each step from the measured use with room to spare, in the configuration and not in the modules. Steps that
    reserve 16 and use about 1: MERGE_MINKNOW, ICHORCNA and every other such step in the trace. cuteSV gets more memory than its peak of
    39 GB. Give a table of old and new values for every step that changes.
11. A changed number of processors must not change a result. Where a step hands its number to a tool that may depend on it
    (nanomonsv, ClairS-TO, DeepSomatic, Clair3, SAVANA, Severus), leave it, or prove the output identical.
12. ClairS-TO, DeepSomatic, Clair3 and CAVA run in containers and were never measured. Measure their processors and memory in the
    final run (`docker stats` at intervals, or the control group of the container). No change to them now.

## E. Copies on the disk

13. The alignments are published as copies, tens of gigabytes for each sample. Say how much time and space this takes. Say whether
    a hard link would do, when both folders are on the same file system, and what would go wrong with it. Propose, do not build.

## F. The multiome step

14. SPARSH multiome takes 15 to 22 minutes for each sample. The tool is pinned and stays untouched. From its own log give the time of
    each of its phases at 0.7.0. Name the options it already has that would skip work we do not use. Its rearrangement screen repeats what the
    pipeline does; if there is no option to skip it, write the request into `docs/SPARSH_INTERFACE_REQUESTS.md`.

## G. Proof

15. Work on one leukaemia sample first, at most 48 processors, at least 300 GB free. Show each alignment identical as defined above.
16. Then one of the three normals: run the changed MERGE_MINKNOW and REALIGN_T2T from its sequencer files and compare with
    the alignment kept in `/goast/leukemia_awgs_runs/2026-12_heme_normals`. It must be identical. The kept alignment is only read.
    Name the normal N1, N2 or N3 and write no sample number or barcode anywhere.
17. Legacy AML and ALL panels: tables identical by replay. The 16 known results of the three samples hold.
18. **Stop here** and report before the final run. State: which items were built, the proof for each, the free space, whether another session
    is running, and how much time the critical path should lose.

## H. The final run, only after the word of the laboratory

Decided on 30 December 2026 on the questions of `docs/HANDOFF_2026-12-30_speed.md`: the pileup keeps its present input, because another one
changes every sample a little. REALIGN_T2T stays as it is, because the normals were aligned with it.

19. One timed run on the three samples from the sequencer files, without resume, both classifiers on, with the same limit of 160 reserved processors
    as the baseline, so that the two can be compared. It needs about 584 GB on top of the 300 GB that stay free. The work folder of the baseline (554 GB) is
    removed only when the laboratory says so.
20. Report: total time beside 2 h 42 min 33 s; the same table of steps as in the baseline; the new critical path; every published table
    compared by value with the reports in use. A difference: stop and show it.

## Rules that hold

General rules only: no gene, sample or case in code. No identifiers in a commit, message or file. No force push, nothing to `main`,
no job or file of the SPARSH session touched. No report of a patient leaves the server. The panel files of the pan-heme panel stay out of
this repository. One commit for each item that is proven, on `develop/v0.3`, with a handoff `docs/HANDOFF_<date>_speed.md`.
