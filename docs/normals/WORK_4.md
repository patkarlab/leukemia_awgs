# A normal leaves small files behind, and nothing large is read again (written 1 January 2027)

Asked by Nikhil on 1 January 2027, 13:39: the normals cannot all lie on the server at once. One is processed, its small files are kept, and the panel of normals is made from those.

**As it is at 2d58df8.** The copy number needs the counts of a normal only (about 2 MB). The lists do not work that way: `derive_normal_lists.py` and the strand line read the alignments of all normals (about 33 GB on T2T and 17 GB cut on
GRCh38 for each), because a place found in a new normal has to be looked up in the old ones. For 21 normals this is about 1 TB.

1. **One small record for each normal**, made once from its alignments by `tools/normals.py add`, over the regions of the panel and everything else the lists look at:
   - for each position and strand the reads with A, C, G, T, a deletion and an insertion, on GRCh38, by the same limits of base and mapping quality as the hotspot step and the strand line, and the reads below those limits beside them;
   - inserted and deleted pieces: position, length, sequence where it is short, reads on each strand;
   - every read that is split or clipped by more than the limit of the junction rules, on T2T, with its parts, strands, qualities and a number in place of its name; the two strands of one molecule stay recognisable;
   - whether such a read runs through in one piece on GRCh38, or what is needed to say so later;
   - the depth in the bins, the genotypes of the identity check, sex, basecalling.
   Head of each file: version of the record, panel and bins with checksum, versions of the aligner and the pipeline, references, limits. A record with other values is refused.
2. `normals.py version`, `derive_normal_lists.py`, the strand line, the reads at the hotspots and the known places read the records in place of the alignments. An old alignment is never needed for a new version.
3. **Proof.** From N1 to N3: version 1 of the lists, of the limits and of the pool, once from the alignments and once from the records. Every row the same. The reports of N1 to N3 and of the three leukaemia samples the same by value. List each difference.
   Then N3 as a newcomer to N1 and N2, with their alignments out of reach (renamed for the test and named back).
4. The size of a record, and the time to make one. Target: at most 2 GB. If it is larger, say which part makes it so.
5. What can no longer be answered from records, in plain words: for example a new caller, other bins, another aligner or reference, a place outside the regions. For those a normal is brought back from the archive, one at a time.
6. **Another server.** A record may be made elsewhere, if the same pipeline version, references and tools run there. The check is one normal made on both: the records have to be equal. Write down what such a server needs. Nothing is set up now.
7. After that the life of a normal is: bring in its BAM files, run, make the record, upload the BAM files, prove the copy, ask Nikhil, then delete the BAM files, the alignments and the work folder of this one normal, and take the next.
   The whole alignments of N1 to N3 stay until point 3 has passed and Nikhil has said so.

No sequence of a read, no record and no list lies in the repository. A record holds the variants of a healthy person, so it is treated like the BAM files: on gandalf and, encrypted, in the archive.
