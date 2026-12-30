# SPARSH multiome 0.7.1: the proofs on gandalf (written 30 December 2026)

The session that wrote 0.7.1 works on a machine without a way to gandalf. So the aWGS session runs these proofs. It judges code that it did not write.

Under test: branch `wip/sv-switch-parallel-marrow-v071` of `patkarlab/sparsh_multiome_dev`, commit a34157085de3150e9fe0df444768e59c75ac53dd. No tag is set.
Compared with: tag v0.7.0, 90ce33c7c99aa7da1802c3a0d974cf02a18d4618, the version the pipeline is pinned to.

What 0.7.1 changes:
- a new option `--no_sv_screen`, off by default. With it the tool leaves out its own rearrangement screen, and says "rearrangement screen not run";
- the marrow population view and the reading of the marrow panel run side by side, as two processes within `--threads`.

The pipeline will use `--no_sv_screen` for aWGS. Routine low-pass whole genome samples keep the screen, so the default has to be unchanged.

## Rules

1. This is a trial beside the pipeline. The pin, the pinned clone, its weights and `nextflow.config` are not changed. Nothing is pushed or tagged in the repository of the tool.
2. A new clone of a341570 in a new folder, with one new folder for all output. If the branch cannot be fetched from gandalf, stop and say so.
   The weights are those of 0.7.0, read only. The manifest of the two versions differs in the version word alone.
3. The folders of the final timed run and of the SPARSH session are only read. No job of anybody is stopped.
4. No other work of this session runs beside a timed run. If a job of the SPARSH session runs, wait for its end, or say in the report that the times were taken beside it.
5. At most 48 processors, and at least 300 GB free. Samples are named by their lesion. No upload.

## Proof 1: the tests

6. The whole test suite of the tool on both versions, each in a working copy of its own with the weights at `weights/`. On the machine without weights 0.7.1 gave 534 passed,
   20 failed and 3 skipped; the same 20 failed on 0.7.0. Four of the 20 need the folder `weights/sparsh_expr_v043_pan_leukemia`. They have to pass here on both versions.
   Name every test that fails on 0.7.1 and passes on 0.7.0. There should be none.

## Proof 2: the three leukaemia samples

7. The command is the one of the step SPARSH_MULTIOME of the final timed run (`.command.sh` of its three tasks): the same input files, second alignment, predictions of the classifier,
   options, environment and threads. Only the clone and the output folder change, and `--no_sv_screen` for 0.7.1.
8. Three runs for each sample, one at a time: 0.7.0, 0.7.1 without the switch, 0.7.1 with it. Before the first run of a sample each input file is read once, so that the first run
   is not slower for want of the disk cache.
9. 0.7.0 is also compared with the published result of the final timed run. What differs there is the noise of a repeat.
10. Compared by value: every file, every field of `summary.json` and `figures.json`, and the data inside the page. Expected with the switch:
    - no `structural_sv.json`; `structural_sv` says "not_run" with the reason "--no_sv_screen"; `outputs.structural_sv_json` is empty;
    - the fields `class_defining_fusion_offered` and `has_called_class_defining_fusion`, the fusion part of the page, versions, times and paths.
    Everything else is the same: class, probability, expression, signatures, markers, hot spot reads, marrow populations with their intervals, marrow panel, outside classifiers.
    List each field that differs and is not in this list.
11. For each sample `clinical_signatures.consensus_diagnosis`: `consensus_call`, `consensus_confidence` and `concordance_tier`, in all three runs. A tier that rested on the tool's own fusion may fall
    with the switch. That is no error, but the laboratory has to see it.
12. Does any table or page of the pipeline's report take something from the fields that go away? Read the code and `assets/`, and name each place. A place that would then stop the
    builder, or say that no rearrangement was found, is named with its remedy. Nothing is changed yet.

## Proof 3: one routine low-pass sample

13. One routine low-pass whole genome sample of leukaemia in which the screen of the tool found a known fusion. Look in the results of earlier runs on gandalf for a `summary.json` with
    `structural_sv.status` "ok" and `n_qualifying_fusions` of 1 or more whose alignment still exists. Prefer one whose tier rests on that fusion. If there is none, stop this
    proof, go on with the others, and say so.
14. 0.7.0 and 0.7.1, both without the switch, with the options that the earlier run of that sample had. The fusion, its reads, the tier, the consensus and all other values have to be the same.
    Report the fusion and its reads before and after.

## Proof 4: the times

15. From the runs of point 8, for each sample: extraction (both inputs), expression, rearrangement screen, marrow population view, marrow panel, outside classifiers, pages, whole. Taken as in
    point 14 of the speed work, from the log and the times of the files.
16. What the two changes save, apart from each other: the switch (0.7.1 with against without) and the side-by-side running (0.7.1 without the switch against 0.7.0). In 0.7.0 the two marrow
    steps took 253 and 345 seconds in the largest sample.
17. The highest memory of all processes of the run together, in both versions, because two processes now read at once. Does the label of the step still hold it?

## Report

18. A note `docs/HANDOFF_<date>_multiome_071.md` on `develop/v0.3`, and a short report in plain words: passed or not for each proof, every unexpected difference, every tier or
    consensus that changed, the fusion before and after, and the times. The clone and the outputs of the trial stay until the laboratory has accepted 0.7.1. After that the tool's own session sets the tag, and the pin moves.

## After the proofs: the old work folder

19. Nikhil allowed on 30 December 2026, 22:13, that the work folder of the first timed run (the baseline, about 554 GB) is deleted. Only this folder. It is done after the last timed run,
    because it loads the disk. Before it, prove and write down: the full path and size; that it is not the work folder of the final timed run, whose resume still
    needs its own; that no published result, stored replay, test, configuration or link points into it; that no process has a file open in it. If one of these fails, delete nothing and
    say so. The published results of the first timed run stay. Free space before and after from `df`.
