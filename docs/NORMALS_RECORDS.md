# The small record of a normal

A normal lies on the server while it is processed. What stays is its record, a folder of about 1.7 GB in place of about 90 GB of alignments, made once by
`tools/normals.py add` (for a normal that is there already by `tools/normals.py record`) from `bin/normal_record.py`. Every later version of the lists, the
limits and the pool, every patient's report, and the comparison of persons read the records. The head of `bin/normal_record.py` says which
file holds what; what a record holds are rows of `assets/normal_record_rules.tsv`.

A record holds the variants of a healthy person. It is kept like the sequencer's files: on gandalf and, encrypted, in the archive. It is never
put into this repository or any other, and no list made from it either.

## Life of a normal

1. Bring in the BAM files of the sequencer.
2. `tools/normals.py add --number N --sex ... --reads FOLDER`: the basecalling is compared, the pipeline runs, depth, sex and person are checked, the record is made.
   The pipeline runs in the images, the usual way since 2 January 2027: `settings.tsv` says `-profile gandalf,images` in its row `run_arguments`, and the tool names the
   processors itself. N1 to N3 were read in the former way (`-profile conda,docker,gandalf`), which stays; N3 was read in both, and they agree (`docs/IMAGES.md`).
3. Upload the BAM files to the archive and prove the copy (`docs/archive_of_reads/WORK.md`).
4. Ask the head of the laboratory. Only then the BAM files, the alignments and the work folder of this one normal are deleted.
5. Take the next one. `tools/normals.py version --add N` makes the next version from the records alone, whenever it is wanted. It makes the
   table of the stretches with one allele as well (`docs/ONE_ALLELE.md`), where `settings.tsv` names the sites.

## What a record cannot answer

- **A new caller, or another version of one.** A caller reads the alignments. The record holds what the callers of its run found, and counts at any
  place, but no caller can run on it: it has no qualities beyond "below the limit or not", no clipped bases and, on T2T, no bases at all.
- **Another aligner, or another reference.** The places would be others.
- **Another limit of the base quality** (`base_min_quality`), or limits below those of the record for insertions on T2T (30 bp), gaps (50 bp) and clipped
  ends (100 bp). Other limits of mapping quality, share, window or length above these are free.
- **The bases of an insertion on T2T, or of a clipped end.** Where the piece lies on GRCh38 in one read, its bases are there.
- **Methylation**, and the signal and quality of single bases.
- **Reads that were not placed**, and those marked as failed or as duplicates.

Other bins of the copy number or of the gene-level step are no reason to fetch a normal back: `bin/cnv_count.py` and `bin/panel_depth.py` read `t2t.cram` as they
read an alignment (`--bam`), and count the same. The bins of the record itself are those of its head, so a version with other bins asks for
new records; the files of reads in them stay as they are.

No place is left out for lying outside the panel: both files hold the whole genome, outside the regions at the depth of the background.

For any of these a normal is brought back from the archive, one at a time, and its record is made again.

## A record made on another server

It is as good as one made here if the records are equal. What that server needs:

- this pipeline at the same version and commit, with its containers and environments, minimap2, samtools and the callers of the same versions;
- the same two references (GRCh38 as of the Broad Institute, T2T-CHM13 with the masked pseudoautosomal regions), with their minimap2 index, the gene models and
  the annotation files of the pipeline, and the table of common variants for the comparison of persons;
- the files of the panel, the folder of the normals with `settings.tsv`, the bins and the records there are, all outside the repository;
- the same basecalling model at the sequencer; the heads of the files are compared before anything is run;
- 48 processors or as many as the run is to be quick, and free disk of 2.2 times the size of the sequencer's files of one sample (`disk_factor` in `assets/normal_admission_rules.tsv`);
- encrypted disks and the same rules for the data of persons.

The check: one normal made on both servers, then

    bin/normal_record.py --same RECORD_HERE RECORD_THERE --reference-hg38 hg38.fa

It compares the heads (all values but the day and the commit), every read of the three files and every table, and says "equal" or what differs. Callers that
work side by side can write their rows in another order or differ in a few reads; such a difference has to be looked at before a record from there is used. Nothing of
this is set up now.
