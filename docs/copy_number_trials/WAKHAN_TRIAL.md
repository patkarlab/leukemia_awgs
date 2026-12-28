# Trial of Wakhan on the three samples (28 December 2026)

A trial beside the pipeline. Nothing is wired into the pipeline or the report, no table of the pipeline changes. It starts only when
the report work (`docs/layout_drawing/v3/WORK.md`) is finished and the reports are uploaded. The usual rules hold: samples by lesion,
no identifiers, new branch commits only on `overhaul/v0.2`, 48 processors at most, 200 GB free, no job or file of another session
touched.

## Why it cannot simply be run

Read in the code of Wakhan 0.5.0 (KolmogorovLab/Wakhan):

- It throws away reads with less than 1,000 aligned bases (`MIN_ALIGNED_LENGTH`). The rejected reads of adaptive sampling have 400 to
  600. By default it would see almost nothing between the targets. The option `--min-aligned-length` exists but is hidden.
- It has one coverage for the whole genome and no term for a panel or for normals. The enriched windows would look like gains.
- Copies of each parent need phase blocks of 300 kb and more by default (`--min-phaseblock`). Our phased variants are called on
  the panel only.
- It has a mode without phasing (`--without-phasing`), a T2T annotation, and change point detection for use without breakpoints.

So background and panel are read separately.

## What to do

1. Install Wakhan at tag 0.5.0 in an environment of its own. Record the commit. Change nothing in its code.
2. Measure first, from files that exist, for each sample: length of the phase sets in the phased Clair3 file on GRCh38 (median, N50, the
   share of the panel in blocks of 100 kb and of 300 kb or more); aligned length of the reads outside the panel (median, share below
   1,000); mean depth outside the panel. If less than one tenth of the panel lies in blocks of 100 kb or more, leave arm B out and
   say so.
3. Arm A, chromosomes, from the background: the GRCh38 alignment without every read that touches the panel, with the margin that
   the step for SPARSH multiome uses (commit fa10fca; take that file where it exists). `--without-phasing`, `--min-aligned-length 200`,
   change point detection, bins of 500 kb and of 1 Mb, purity from 0.1. Then check that a bin which the panel empties is not
   read as a loss. If it is, report it and leave those bins out of the comparison; do not edit the tool.
4. Arm B, copies of each parent, inside the panel windows of 300 kb and more: only reads that touch them, phased, minimum block 300 kb
   and once 100 kb. The breakpoints of Severus are on T2T and the phased variants on GRCh38, so use change point detection and not
   those breakpoints.
5. One run with the defaults on the whole alignment of one sample, as the control that shows what the two arms avoid.
6. Compare with the hypothesis the pipeline selected and with its other hypotheses: copies of every arm, purity, ploidy, regions from
   one parent, and for arm B the genes inside the windows. State agreement and each difference with the evidence for both sides. The
   loss of a whole chromosome 7 in the acute myeloid sample is the first thing to look for. Do not call either side right.
7. Report: the measurements of item 2, the comparison as one table, run time and memory, the rank of the solution that agrees best, and
   whether it adds anything the pipeline does not have. Write it to `docs/copy_number_trials/WAKHAN_RESULT.md`, push, and stop.

Later, on the normals of the pan-heme panel: the same arm A on every normal. Each change it calls there is a false call.
