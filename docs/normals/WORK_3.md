# The next normals (written 1 January 2027)

They are being sequenced now and are probably women (Nikhil, 1 January 2027, 10:39). There are no signal files: the sequencer writes aligned BAM files only. So a sample cannot be basecalled again, and its BAM files
are the one original. That makes the proven copy on Google Drive matter more, and the basecalling model as well.

## A. One more check before a normal is taken: `tools/normals.py add`

1. From the heads of the sequencer's BAM files: basecalling model with its version, model for the modified bases, software version, kit, flow cell type, and the reference and target file if they are named. The same for N1 to N3
   and for the three leukaemia samples, as one table on gandalf without a sample number.
2. Another model for the bases or the modified bases than that of N1 to N3: the normal is not taken, and the report says what differs. Another software version alone: it is taken, and said. The rule stands in
   `assets/normal_admission_rules.tsv`.
3. The same comparison for every patient sample against the normals it is read with, as one line in the tab Quality: "basecalled as the normals were", or what differs. The errors at methylated CpG and the background at
   the hotspots depend on the model. No filter, no call.

## B. Taking them in

4. One at a time or in twos, once Nikhil says where the files are, and after points 1 to 3 of `docs/containers/WORK.md` (the software is the one N1 to N3 were read with). Sex from the reads, against what the laboratory says. Women are welcome: they sharpen chromosomes 1 to 22 and X in women. X and Y in men stay "not assessed" until a second man is there.
5. Upload of the BAM files to the archive, proof, and only then the question to Nikhil whether they may leave gandalf.
6. After the two: version 2 of the pool, the limits and the lists, each normal read against the others. Report the false changes of each (2, 1 and 1 with three normals), the made-up changes once more, and whether ExomeDepth now adds anything.
