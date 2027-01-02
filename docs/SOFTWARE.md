# With what the samples are read

Result of docs/containers/WORK.md (branch `design/report-layout`), part A. 2 January 2027.

## The images are fixed by their digest

ClairS-TO was named `latest`, DeepSomatic and VEP by a version name that a registry can move. All six images are now named by digest, CAVA,
which was built here, by its id. Nothing was fetched for it. `tests/test_images_fixed.py` fails when an image in the configuration or in a
step is not fixed.

| image | version | digest | newest file in it |
|---|---|---|---|
| ClairS-TO | 0.4.4 | `4587ee630757` | 14 July 2026 |
| DeepSomatic | 1.10.0 | `6cd98c41781c` | 13 May 2026 |
| VEP | 113.0 | `c6631c029cf8` | 23 May 2026 |
| Clair3 | 2.0.2 | `14796ed1c933` | 14 July 2026 |
| PharmCAT | 3.4.0 | `bc498d55c330` | 18 November 2026 |
| CAVA | 2.0.15 | id `1a143a66f9ba` | 8 September 2026 |

**These are the images that read the three leukaemia samples and N1 to N3.** The three samples were read on 30 December 2026, the normals on
31 December. The last column is the newest date at which a file of the image was written to the disk of gandalf. It is taken from the disk
and not from the date inside the image, so an image fetched later would show a later day. Beside it:

- of ClairS-TO, DeepSomatic and VEP there is one image each on gandalf, and no image that lost its name to a newer one;
- the handoff of 22 December 2026 wrote down the digest of `clairs-to:latest` in those days: the same `4587ee63…`;
- the headers of the published calls of all six samples name ClairS-TO 0.4.4 and DeepVariant 1.10.0; the images say the same today.

The published files of the six samples do not name the digest itself: that is what was missing, and what the steps write from now on.

## The list

`assets/software.tsv` holds what the six samples were read with: 6 images, 11 environments, 2 programs outside them, 3 checked-out repositories and
the versions the steps said. The package list of each environment stands in `assets/software/`; its checksum is the identity of the
environment. `bin/software_record.py compare` holds a computer, and the version table of a run, against it.

The environments: no file of them was changed after 27 December 2026, apart from Python's compiled copies (`.pyc`) and two small text files that R writes anew each time it is started
(`lib/R/etc/Makeconf`, `ldpaths`) in two environments. Found on 2 January 2027; the package lists were made on that day.

ANNOVAR stood in the list until 2 January 2027 and is not used any more (laboratory). The three leukaemia samples and N1 to N3 were read with it. Without it
the 2,039,325 small variants of the six have the same rows, labels and COSMIC identifiers; the dbSNP identifier is VEP's. So the normals are not read again for it.

## A new normal is compared with it

`tools/normals.py add` compares before the run what lies on the computer, and after the run what its steps said. With another image,
environment, program, repository or tool the sample is not taken, and the message says what differs: the rows `other_image` to `other_tool` of
`assets/normal_admission_rules.tsv`. A tool the run did not use (the methylation classifiers, for example) is only said. The scripts of this
repository are not compared; they carry the commit of the pipeline.

A run made before this change wrote the name of the image where its version stands now. `add --results` refuses it for that reason, and
says so.
