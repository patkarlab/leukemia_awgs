# Fixed software, for the freeze and for the cloud (written 2 January 2027)

Base: `develop/v0.3` at 02dd518 or later. The aim: the pipeline gives the same results on gandalf today, on gandalf in two years, and on another computer. **No tool gets another version, no setting changes, no result changes.**

The new normals come first. When Nikhil says where their files are, stop at a clean point and do part B of `docs/normals/WORK_3.md`, with the software as it is then in `develop/v0.3`.

## A. First, before the next normal is run

1. `clairs_to_image` is `hkubal/clairs-to:latest`. That name can mean another program tomorrow. `deepsomatic_image` and `vep_image` are tags and not fixed either. Set all three to the digest of the image that lies on gandalf now, as Clair3 and PharmCAT have it.
   **Nothing is pulled.** Show that the image on gandalf is the one that read the three leukaemia samples and N1 to N3 (date of the image against the dates of the runs). If one was changed in between, say so and stop.
2. A test that fails when an image in the configuration is not fixed by digest or by its id.
3. A list of what the six samples were read with: every tool, version, image digest and environment, with the checksum of its package list. A new normal is compared with it in `tools/normals.py add`, as the basecalling model is; if it differs, the normal is not taken and the report says what differs.

## B. One small addition to the table "Stretches with one allele"

4. Some people inherit many such stretches, because both parents passed on the same piece. Their reports would then list many, and a homozygous variant in one of them is no sign of a change in the tumour. Where stretches of the new kind lie on several chromosomes
   and no rest of the second allele is seen in them, the table and the card say so once: "several such stretches on different chromosomes, without a rest of the second allele: most likely inherited". Nothing is said about the parents. From three chromosomes on, as a proposal; a row
   of the rules, provisional. No stretch is left out. Show it on a made-up case.

## C. The environments as images

5. A list of all steps: what each uses today (environment, image started from inside the script, program at a fixed place), and which image it will use. Steps that start an image from inside their script get that image by Nextflow's own `container` instead, since a container inside a container does not work in the cloud.
6. Each environment becomes an image with the same files: packed from the environment as it is, not solved anew. Beside it the recipe and the exact package list, so that it can be built again. Compare the checksums of the installed programs and libraries, inside and outside.
   Programs edited by hand or installed outside the environments: name each one.
7. The images stay on gandalf. **None is pushed to a public or private registry**: some hold programs with their own licence or private code (ANNOVAR, SPARSH, SPARSH multiome). A table of the licences: which may be passed on, which the cloud account has to have for itself, which are free for academic use only.
8. A profile of its own (`-profile gandalf,images`). The present way stays the default until Nikhil has accepted the proof.

## D. The places

9. All fixed places of gandalf in the configuration and the programs stand under a few roots (references, panel, normals, software, work), each one parameter. On gandalf the values are the same as now.
10. One table of every reference file: what it is, version, size, checksum, where it came from, licence, and whether a run fetches anything from the internet. A program checks a folder against it. This is what would be copied to another computer.
    The table in the repository names no file of the locked panel and no normal; those stand in a second table beside the panel.

## E. Proof

11. All tests, the four replays, the stub run in both ways.
12. One full run of the three leukaemia samples with the images, in a folder of its own, with an empty work folder. Every published table against the final run: equal, or the difference named with its cause. The 16 known results hold. Time against 1 hour 58 minutes. At least 300 GB stay free; if the work folder would go below that, run one sample at a time.
13. One normal through the same way: its record is equal to the one in use (`bin/normal_record.py --same`).
14. What is still missing for a run on another computer, as a list. Say which results could differ on another processor and why.

From_Gandalf: use the laboratory's own login from now on. The old entry stays until Nikhil says otherwise.

**Stop after point 3 with a short report, then go on with B to E without waiting, unless point 1 found a changed image. Stop after 14.** Delete nothing.
