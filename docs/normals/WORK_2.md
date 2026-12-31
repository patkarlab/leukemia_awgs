# After the three normals: small corrections (written 31 December 2026)

Base: `develop/v0.3` at 2be3eb9 or later. The rule on the sequencer's BAM files holds. Nothing is hidden and no caller changes.

1. **The risk card and a listed place.** Point 18 of `LIST_FROM_NORMALS.md` was too broad. It made every junction that is whole on GRCh38 "not read", also at a place of the table. The
   t(14;16) place is in all three normals, so a myeloma patient who inherited it could never be given SR. So:
   - tier "not an event" (a listed place with `event` = no **and** every read whole on GRCh38): the lesion is **absent**, unless another junction of the same pair stands. The card says beside it:
     "a known inherited difference, not a t(14;16)", in words made from the pair;
   - whole on GRCh38 at a place that is not listed: "not read", as now;
   - one read or more split on GRCh38: found, as now.
   Tests for the three, and for a listed place beside a true junction of the same pair (found).
2. **The mobile element at chr8:129,949,850-129,952,720.** A new kind of row, `mobile_element`: a source interval, whatever the partner. A break of a true MYC rearrangement can fall in this piece as well, so
   the source alone never says "not an event". It says it only if both edges of the element are joined to one place, not more than 50 bases apart there, with the element between them, and the
   partner is no immunoglobulin or T-cell receptor locus. Otherwise the tier stays, with the words: "One end lies in a mobile element that copies itself to other places. Look whether the whole piece was inserted."
   Tests: the junctions of N1 and N3; one edge alone; a partner in a receptor locus.
3. **Two more PAR1 deletions** (chrX:583,281-1,347,990 and chrX:820,181-1,219,472): rows with both ends, `event` = no. The reads on GRCh38 decide as for the others.
4. **Regions that read as lost in 3 of 3 normals** (CORO1A, PMS2, RECQL4, the DUX4 array on 10q26, the DUX4-like region on 22q): words beside the row and in the tab Quality: "Reads low in every normal: a loss
   cannot be told from depth here." Taken from a table made from the normals, not by name.
5. **Hotspots that are stretches.** Pieces of 1 or 2 bases and pieces of 3 bases or more are counted on separate lines, each against the normals. Both are shown, because a true frameshift in CEBPA or
   ASXL1 can be one base long. Give the background of both lines for CALR, NPM1, CEBPA, FLT3 exons 14 and 15, JAK2 exon 12 and ASXL1 G646.
6. **The blacklist rows** (723 that no normal shows) stay until there are more normals. The provisional limits stay as well.
7. The place of the t(14;16) says "2 of 3" in the table, while the note says all three have it. Say in the head of the table from how many reads on a normal counts, and give both numbers where they differ.

Proof: all tests and replays, the 16 known results, the starting views. The reports of N1 to N3 and of the three leukaemia samples built again.
