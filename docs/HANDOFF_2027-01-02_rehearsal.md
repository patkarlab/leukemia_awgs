# The images in use, ANNOVAR out, and a rehearsal for another computer

State of 2 January 2027, night. The order is `docs/containers/WORK_2.md` on `design/report-layout` (07ad2c5), points 1 to 13, all done. **This is regression only; which calls are true is the
laboratory's to judge.** Samples are named by their lesion, normals as N1 to N3.

**Fixed rule of the laboratory: the sequencer's BAM files in `/goast/leukemia_awgs/sequences` are never changed, and none is deleted without a proven backup.** All 522 are in place and agree with
the archive table in name and size, checked before and after the deletions.

## 1. What there is now

| Commit | What |
|---|---|
| 7182321 | a sample whose sequencer files have no index no longer stops at QC_FIGURES |
| f4efecd | the images are the usual way: `-profile gandalf,images --image_processors 0-47` |
| 3b1ae42 | ANNOVAR is not used any more |
| 5977d12 | what another computer needs: the gaps closed, `check_places.py copy`, `compare_runs.py`, `fresh_server.sh` |
| this commit | the digests of another computer in a file that can be read, the documents, this note |

All 181 test files passed, four replays identical, stub run exit 0 with 380 steps.

## 2. Results

- **The 16 images are saved** and lie encrypted in the archive (`images_2027-01-02`, 53 files), brought back once and equal byte for byte.
- **Without ANNOVAR** no label, no class and no point of OncoVI changes in the six samples. Three rows leave the reports (2, 1 and 0 in the three leukaemia samples), which only the ClinVar table of March 2022 had kept. The 16 known results hold.
- **The rehearsal**: the B-lymphoblastic sample ran from a folder with copies alone, where neither a step nor Nextflow could see anything else of `/goast` or the environments of the home folder. 2 h 25 min with 48 processors.
  Of 1,552 files 850 are equal and 624 differ only by what changes between any two runs; the other 56 have a named cause: VariantValidator and the services not asked, no stored junctions given, another name of the sample, times. No call,
  copy number, class or star allele differs. `docs/IMAGES.md`, "On another computer", has the gaps found, what a machine needs, and what would run slower.
- **The rehearsal corrected the run it was compared with.** That run had taken one step of Clair3 from before its repair, for `-resume` does not notice a changed container option. The step was done again and the two agree.
  `2027-01_images_run/out`, the three samples together, still has the former depth of the pharmacogenomic sites (by up to 8 reads; no verdict, star allele or phenotype). The final run has the right one.

## 3. Folders

| Folder | |
|---|---|
| `/goast/leukemia_awgs_runs/2027-01_images_run` | `out` three samples, `out_alone` the one sample, `out_with_annovar`, logs. Its work folder is deleted |
| `/goast/leukemia_awgs_runs/2027-01_other_computer` | the rehearsal: some 540 GB, of them 98 GB copies of sequencer's files. `reference_run` is `out_alone` under hard links. Kept, for the order names no deletion of it |
| `/goast/leukemia_awgs_runs/images_saved` | the saved images, 32 GB, for a later upload |
| `/goast/leukemia_awgs_panel/reference_files_HEME_v1_2.tsv` | the second table of files: 8 rows, 6 GB, now with the small records of the normals |

**Deleted on the laboratory's word, each after its checks**: the run of N3 from the images without its record, logs and comparison; the alignments in the `out` of the timed run and of the tool outputs; `/goast/parmask_test`; old trials of the scratch folder;
the outdated builds of the images; the work folder of `2027-01_images_run`. **The permissions are used up.** Without the work folder no report of that run can be made again with `-resume`.

## 4. To know

- After a change of a container's options, put the work folder of the step aside before `-resume`.
- A file given with `-c` does not see the parameters of the configuration. `images.py moved --config` therefore writes the images alone.
- `tools/fresh_server.sh` has not been run on a new server. Its words `run` and `compare` were.
- The copies of the sequencer's files in the rehearsal have other heads (sample, library, flow cell, device), but the same reads. They are still a patient's reads.

## 5. Open points, for the laboratory

1. Renting a machine and uploading anything needs the laboratory's word.
2. May the small records of N1 to N3, which hold reads of healthy people, go to a rented machine?
3. Shall the stored junctions go along?
4. Without VariantValidator the pages say "not assessed" where its protein names stand. Is that enough there?
5. The licences: may reports for patients be made with the tools that are free for academic use alone (`assets/licences.tsv`)?
6. May the folder of the rehearsal go, and when?
7. Part B of `docs/normals/WORK_3.md`: the new normals, when they are ready. They come first.
