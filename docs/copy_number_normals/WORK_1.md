# Copy number read against normals, first part (written 31 December 2026)

Base: after `docs/normals/WORK_2.md`. Panel `HEME_v1_2` only; `AL_v2` keeps its method and its results.

**Why now.** A healthy sample shows 83 to 116 gene-level changes in its starting view, because each is read against two run mates. Whole chromosomes are clean. This part builds the method with N1 to N3 and
measures it. It is run again when the other normals are there. No number of this part is final.

## A. Counts, made once for each normal

1. Fixed target and background bins for the panel, on T2T. Target bins follow exons, with the introns and flanks between them; the ends of each region are trimmed by one read length. Background bins leave
   out a zone around each region wide enough for reads of 5 to 6 kilobases (say from the data how wide), the masked Y, gaps and repeats. A checksum of the bins stands in every file made with them.
2. Depth comes from the pipeline's own counting step, which does not give depth to a deletion inside a read, and is written in the format of CNVkit. Bases, GC, repeats and unique placing for each bin.
3. A normal is counted once. A new normal means one more count and a new pool, and no new alignment.

## B. Three readings, each with its own verdict for each gene and exon

4. **CNVkit** with a pooled reference from the count files. The correction for the edges of capture probes is off. X and Y are read against normals of the same sex; with one man among three, X in men is "not
   assessed" for now, and the report says so.
5. **DECoN / ExomeDepth** with our own counts by overlap, not its own counting. Neighbouring exons share reads, so its Bayes factor is too sure of itself: set the limit from the normals.
6. **B-allele fractions**, sites of a gene and of a chromosome arm read together, on the phased variants where there are any.
7. **The junction** at the edges of a segment is a further vote, which long reads give.

## C. One verdict

8. The scheme of nf-core-tspipe (`bin/cnv_consensus_multi.py`): each reading votes, a reading that fails its own quality check abstains, and the tier follows from the votes. CNVkit and any other reading of depth against
   the same reference count as one vote. Rules and limits stand in tables of the panel. Say what had to change for nanopore data.
9. In the report the verdict stands beside the present one at first. Every reading can be opened. The starting view changes only on the laboratory's word.

## D. What is measured

10. **False changes.** N1, N2 and N3, each against the other two: gene-level changes and exon-level changes in the starting view, before (116, 83, 110) and after, by size and by votes.
11. **True changes, made by hand.** From one normal, phased reads of one parent are taken out over a region: one exon, three exons, a whole gene, and a loss of both copies, each at 100, 50 and 30 per cent of cells, at
    20 genes spread over GC and depth. The same with reads doubled for gains. Report how many are found, by size and share of cells, and by which reading. The list of genes comes from the deletion targets and the
    oncogenes of the panel, and stays on gandalf.
12. The three leukaemia samples were read on another panel, so they are no proof for this method. Only the 16 known results on `AL_v2` have to stay.
13. For the next 18 normals: what one normal needs in disk, by kind (sequencer files, T2T alignment, GRCh38 alignment, counts, work folder), what has to be kept, and the sum for 18. PURPLE and PureCN, if they come, need the
    GRCh38 alignment.

**Stop after 13** and report in plain words. GATK, PURPLE, PureCN, SAVANA and the second Wakhan trial come after this.
