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

6. **The present connection is used.** Nikhil is at home and cannot sit at gandalf (31 December 2026, 18:01). The connection that carries the files to From_Gandalf works today, so the upload starts with it. A login of
   his own follows when he is at gandalf, because the shared access of rclone is being withdrawn. That later login has to be able to see the files uploaded now: a login that sees only files it made itself would not. Test
   this with one file before the old connection is given up.
7. The folder is `Gandalf_BAM_archive`, beside From_Gandalf and private. The files are encrypted before they leave gandalf, names included, because folder and file names hold sample labels.
   The key is made on gandalf by a random generator, at least 32 characters for the password and for the salt, and stands only in the configuration of rclone and in one file that only `hemat` can read. It is never
   printed: not in a chat, a tool output, a log, a memory file or the repository. No password, token or key goes there.
7a. **Until Nikhil has read the key at gandalf's own screen, written it down in two safe places, and typed it once as a test, the archive is no backup.** If gandalf fell out before that, nobody could open it.
    So until then nothing is deleted, whatever the checksums say. Prepare one command for him that shows the key on that screen and one that tests what he typed.
7b. **gandalf has no screen of its own** (Nikhil, 1 January 2027, 10:21). Where points 6 and 7a say "at gandalf's own screen", read: in his own SSH window as `hemat`, from his Windows computer, after a warning that he answers
    with YES. He accepts that the key appears there once. It goes on a page that disappears, and nothing of it stays in the scrollback, the shell history or a log. The login goes through port 53682, forwarded to gandalf.
8. At most 700 GB in a day. Normal priority of the disk for the pipeline: the upload gives way to a run.
9. A table on gandalf, not in the repository: file, size, checksum before the upload, checksum of the copy, date.

## C. The proof of a copy

10. For every file size and checksum of the copy are compared with the original, through the encryption (`rclone cryptcheck` or its like). Then one whole sample is brought back to a new folder and compared byte for
    byte, and its reads are counted. Only then, and after point 7a, does a copy count as a backup.

## D. What may leave gandalf

11. A sample's BAM files may be deleted on gandalf when its copy has passed point 10, its results are complete, and no run that is planned needs them. The first time, list the files and ask Nikhil.
12. The three leukaemia samples and N1 to N3 are uploaded first, as a backup. They stay on gandalf as well, for they are used again and again.
13. The normals that come later: processed in twos or threes, uploaded, proven, and then moved.
14. Alignments can be made again from these files. They are uploaded only if there is room and time.
15. Of the alignments of a normal only the reads in the regions of the panel have to stay on gandalf for the strand line and the reads at the hotspots: 16.8 GB in place of 54.5 GB for N1, with the same results
    (178 variants and all hotspots, 31 December 2026). The normals that come later keep this cut-out. The whole alignments of N1 to N3 stay for now.
