# After the proof: the images in use, ANNOVAR out, and a rehearsal for the cloud (written 2 January 2027)

Base: `develop/v0.3` at 50f792e or later. The proof of `docs/containers/WORK.md` is accepted once Nikhil has pasted the prompt for this order.

The new normals come first. When Nikhil says where their files are, stop at a clean point and do part B of `docs/normals/WORK_3.md`.

## A. The images are the usual way

1. New runs, patients and normals, use `-profile gandalf,images`. The former way stays and can still be asked for. Say it in the README, in `docs/NORMALS_RECORDS.md` and where `tools/normals.py` starts a run.
2. A sample whose sequencer files have no `.bai` must not stop at QC_FIGURES. Repair it, with a test.
3. The images exist once, on gandalf. Save the 16 as files with their checksums, load one again into an empty store as a test, and take them encrypted to `Gandalf_BAM_archive`, into a folder of their own, with `assets/images.tsv` and the recipes.
   Prove the copies as it was done with the reads. Then the local files of this saving may go; the store in use stays.

## B. ANNOVAR goes out

Nikhil decided it on 2 January 2027. VEP gives gene, effect and dbSNP number; the newer files give population frequency and ClinVar. What is really lost are the tumour counts of COSMIC in the column COSMIC_ANNOVAR.

4. Take out CHECK_ANNOVAR_FILES and ANNOVAR_SMALL_VARIANTS, the columns ClinVar_ANNOVAR and COSMIC_ANNOVAR, their rows in the rules, column, form, reference file, software, licence and step tables, and what only they need in the images' base.
   COSMIC_ID and rsID come from VEP's existing variation: only names that begin with COSV, COSM or COSN for the one, and with rs for the other.
5. How many records have no consequence from VEP at all? For those ANNOVAR gave the gene. List them for the six samples by kind and place, without a sample number. If one lies in a gene of a panel, say so before going on.
6. Compare the six samples with and without ANNOVAR. The three leukaemia samples by `-resume` in the work folder of the run from the images; N1 to N3 from their kept tables. Show every row that
   - changes its label, its class or its points of OncoVI (expected: none),
   - leaves the report, because only the ClinVar table of March 2022 had kept it, with today's classification beside it,
   - has another rsID or COSMIC_ID.
   The 16 known results hold. **If a label, a class or a point of OncoVI changes, stop and report.**
7. ANNOVAR's own folder on gandalf belongs to other pipelines of the laboratory and is not touched.

## C. Rehearsal on gandalf: as if it were another computer

8. The B-lymphoblastic sample alone, in the images, with the usual places (`-resume` from the same work folder). On this panel the gene-level copy number reads a sample against the others of its run, so a single sample has other values than in the run of three. This run is what the cloud is compared with.
9. A folder of its own with copies (not links) of everything that another computer would get: the files of both tables, the images loaded from the files of point 3 into a store of its own, the repository from git, the sample's sequencer files under a name by lesion.
   The heads of the BAM files and the file names hold no laboratory number: list which fields were changed. The reads themselves stay as they are, shown by a checksum over names, bases, qualities and tags.
   `bin/check_places.py check --sums` passes.
10. Run the sample from there. All roots point into that folder, and **no step sees anything else of `/goast` or of the environments in the home folder**. VariantValidator of the server is not asked. This tries points 1 to 5 of "On another computer" in `docs/IMAGES.md`. Compare with point 8: every table equal, or the cause named.
11. Write down for the rental of a machine: size of all that has to be uploaded, highest use of memory, disk and processors, time with 48 and, if it can be had from the trace, with 32 processors; what would run slower.
12. A script for a fresh Linux server (Google Cloud, Mumbai; a machine with AMD processors, AVX2 or better, one disk mounted at the root): installs podman, Java and Nextflow in fixed versions, loads the images, checks the files, runs the sample, compares the tables. It holds no key, no project name and no price, and it rents nothing.
    Nothing is uploaded and nothing is rented. That needs Nikhil's word.

## D. Folders

13. Only what the prompt names is deleted, each after the usual checks.

**Report after B, then go on with C without waiting, unless point 6 stopped. Stop after 13.** Rules as before: at most 48 processors, at least 300 GB free, `main` closed, no force push, no tool gets another version, no registry.
