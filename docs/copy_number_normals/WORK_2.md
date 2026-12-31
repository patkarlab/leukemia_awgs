# Copy number against the normals, second part (written 31 December 2026)

Base: `develop/v0.3` at 1dbcf3e or later. The answers of the laboratory to section 8 of `docs/HANDOFF_2026-12-31_copy_number_normals.md`, and what follows from them.

## A. A gene lost in both copies must be seen first (both panels)

1. Today such a loss, in every cell and without a junction at both edges, stays outside the starting view (0 of 60 trials), because a bin without a read holds the segment back
   (`default_view_min_covered_share`). A complete loss of CDKN2A, for one, may be missed by a reader who looks at the opening view. The rule was made for bins that nobody can read, so it asks now: does the bin have reads in the
   run mates or in the normals? If they have the usual depth there and the sample has none or almost none, this is a finding and enters the starting view as "no reads: both copies lost?". If they have none either, the
   segment stays held back, as today.
2. This changes the starting view of `AL_v2`, by Nikhil's word. List every row that enters in the three leukaemia samples and in N1 to N3, with its reads. No row may leave. The 16 known results hold. Repeat the 60 trials.

## B. The starting view of `HEME_v1_2`

3. The new verdict makes the starting view: tiers 1 and 2 for every gene. For the deletion targets (losses) and the genes marked for gain (gains) of the panel's own tables tier 3 as well, with the word "weak". The
   reason: without a junction three exons lost in half of the cells were found in 3 of 60 trials, against 12 before.
4. The rows of the present method stay in the table under a filter of their own, with their count beside the view: "present method only: 97". Nothing is deleted.
5. Give for N1 to N3 the rows of the new starting view, and for the made-up changes the table of section 4 once more for the marked genes. If more than three false rows come into a normal through tier 3, say so
   and leave tier 3 out until there are more normals.
6. ExomeDepth no longer votes and is switched off, but not removed. It is measured again with 21 normals. The limit of one false piece for each size and direction stays, as provisional.

## C. How often is a junction really found?

7. "With the junction" is the best case, and the junction is what finds a single exon. So make true reads for it: for ten of the genes, one exon and three exons lost, in 100, 50 and 30 per cent of the cells, cut the piece out of
   the reads of one parent that cross it, align them again, and let the callers of the pipeline run on that region. Report how many of the junctions the callers find, by caller and by number of molecules.

## D. Ready for the next normals

8. One command that takes a normal from the sequencer's files to its count, its row in the pool, its reads for the lists and its cut alignment, with a check of depth, sex and identity against the other normals (no two may be
   the same person). One command that makes the next version of the pool, the limits and the lists, and says what changed.
9. Order: men first, because one man alone leaves X and Y unread in men. Two normals at a time. The whole GRCh38 alignment is not kept: PURPLE and PureCN are not planned now, and it can be made again from the archive.
10. The work folder of the final run (412 GB) is the reserve for the last of them. It goes only on Nikhil's word.

## E. The upload, beside this

11. The upload to Google Drive stands almost still, because all users of rclone share one access key. Every chunk of a file is a request of its own, and a chunk has 8 MB by default. Try larger chunks (256 or 512 MB, as the memory
    allows), two files at a time and a limit on requests per second. Say what it brings. If it does not help, leave it running slowly and wait for Nikhil's own login.

## Proof

12. All tests and replays; the 16 known results; the reports of N1 to N3 and of the three leukaemia samples built again.
