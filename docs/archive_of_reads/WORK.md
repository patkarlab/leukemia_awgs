# The archive of the sequencer's BAM files on Google Drive (written 31 December 2026)

**The rule, in Nikhil's words of 31 December 2026, 17:44: do not delete without a backup.** It replaces "never deleted, moved or changed" of 13:09. The sequencer's BAM files in
`/goast/leukemia_awgs/sequences` may be moved to a folder of their own on his Google Drive. They are never changed. No file goes from gandalf before its copy has been proven.

## A. Checks first, nothing is uploaded

1. Is rclone there, or can it be installed without administrator rights? Encrypted remotes and checksum checks have to work.
2. How the present upload to From_Gandalf works, and whether it can carry single files of 70 GB.
3. The upload speed, with one file of 2 GB of random data, deleted afterwards on both sides. Not beside a timed run.
4. For N1 to N3 and the three leukaemia samples the size of: the sequencer's BAM files, the T2T alignment, the GRCh38 alignment, the counts.
5. Which steps still read the alignments of the normals for a new patient (the strand line, the reads at the hotspots, the known places). What has to be stored in their place.

## B. The upload

6. Nikhil makes the login to Google himself. No password, token or key goes into a chat, a prompt, a log, the repository or a memory file.
7. The folder is `Gandalf_BAM_archive`, beside From_Gandalf and private. The files are encrypted before they leave gandalf, names included, because folder and file names hold sample labels. Nikhil sets the key and keeps it in two
   places. Without the key the archive cannot be read.
8. At most 700 GB in a day. Normal priority of the disk for the pipeline: the upload gives way to a run.
9. A table on gandalf, not in the repository: file, size, checksum before the upload, checksum of the copy, date.

## C. The proof of a copy

10. For every file size and checksum of the copy are compared with the original, through the encryption (`rclone cryptcheck` or its like). Then one whole sample is brought back to a new folder and compared byte for
    byte, and its reads are counted. Only then does a copy count as a backup.

## D. What may leave gandalf

11. A sample's BAM files may be deleted on gandalf when its copy has passed point 10, its results are complete, and no run that is planned needs them. The first time, list the files and ask Nikhil.
12. The three leukaemia samples and N1 to N3 are uploaded first, as a backup. They stay on gandalf as well, for they are used again and again.
13. The normals that come later: processed in twos or threes, uploaded, proven, and then moved.
14. Alignments can be made again from these files. They are uploaded only if there is room and time.
