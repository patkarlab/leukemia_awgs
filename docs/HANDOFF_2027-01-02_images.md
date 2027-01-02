# The software fixed, every environment as an image, and the proof

State of 2 January 2027. The order is `docs/containers/WORK.md` on `design/report-layout` (1d467b5), points 1 to 14, all done. **This is regression only; which calls are true is the
laboratory's to judge.** Samples are named by their lesion, normals as N1 to N3.

**Fixed rule of the laboratory: the sequencer's BAM files in `/goast/leukemia_awgs/sequences` are never changed, and none is deleted without a proven backup.** All 522 are in place and
agree with the archive table in name and size, checked before and after each deletion of this day.

## 1. What there is now

| Commit | What |
|---|---|
| 4ddea1e | the images fixed by digest, the software written down (`docs/SOFTWARE.md`), a new normal refused where the software is another |
| 7fac700 | many stretches with one allele are said once |
| ccdc342 | every step can run from an image, the places stand under roots, the tables of files and licences |
| a3c4ec0 | the proof with the three samples, `--read-only` for Clair3, `tools/images.py moved` |
| e28def0 | the software table names CNVkit and ExomeDepth, or the next normal would have been refused |
| this commit | the proof with a normal, this note |

All 180 test files passed, four replays identical, stub run exit 0 with 381 steps.

`docs/IMAGES.md` has all of it: the images, the eleven things found, the proof, the places, what is missing for another computer, what could differ on another processor, the licences.
**The usual way (`-profile conda,docker,gandalf`) stays the default until the laboratory has read the proof.**

## 2. The proof

- **Three leukaemia samples, whole, from the images.** Alignments equal byte for byte, every result table equal or its difference explained, the 16 known results hold.
- **One real difference, found and removed.** Clair3 rounds the quality of sites without a variant otherwise where it may write beside its own code. No verdict, star allele or phenotype was touched by it.
  After the repair the step was repeated for all three samples and agrees; the whole run was not repeated.
- **N3, whole, from the images with the repair.** Its record is equal to the one in use, read for read, in 1 h 48 min. At two of 920 junctions nanomonsv counts one to three reads more; it does so in every repeat, in both ways.
- **Time**: the steps take as long as before (10.1 and 10.8 hours together for the same 250). With 48 processors the three samples take 5 hours.

## 3. Folders

| Folder | |
|---|---|
| `/goast/leukemia_awgs_runs/2027-01_images_run` | the run from the images; its work folder is kept by order |
| `/goast/leukemia_awgs_runs/2027-01_images_normal` | N3 from the images, with its record; holds the variants of a healthy person, like the records |
| `/goast/leukemia_awgs_refs/images` | the images (podman's storage), some 80 GB used and some 40 GB of earlier builds |
| `/goast/leukemia_awgs_panel/reference_files_HEME_v1_2.tsv` | the second table of files, beside the panel |

**Deleted on the laboratory's word, each after its checks:** two scratch folders of this work (52 and 71 GB), the public set of the second Wakhan trial (33 GB; the table of common sites is kept), and
`2026-12_final_run/work` (395 GB). **The permissions are used up.** The final run's reports can therefore no longer be rebuilt with `-resume` in that folder; its results and every `out_before_*` stay.

## 4. To know

- Start a real run through `bin/with_service_credentials.py`. The proof run was started without, so OncoKB was not asked in it.
- Never copy the repository's folder as a whole: the sequencer's files lie in it. One copy of this kind was made by mistake (only read, later deleted): that was the 52 GB.
- A sample whose sequencer files have no `.bai` stops at QC_FIGURES (two inputs with one name). Not changed.

## 5. Open points, for the laboratory

1. Shall the images become the usual way?
2. The licences: may reports for patients be made with the tools that are free for academic use alone (`assets/licences.tsv`)?
3. The list of large folders, given with the report of this day: nothing on it was deleted. `2026-12_timed_run/out` and `2026-12_tool_outputs/out` each hold their own copy of the six
   alignments of the final run (250 GB each; the same but for the first lines of three files).
4. Part B of `docs/normals/WORK_3.md`: the new normals, when they are ready.
