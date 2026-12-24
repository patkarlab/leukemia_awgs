# Testing the case report

The report of a case is a page with tables a reader sorts, filters and ticks.
Four kinds of test cover it. None of them is part of a pipeline run.

| what | how | needs |
|---|---|---|
| the logic of the tables (sort, filter, row keys, the selection, the final report) | `tests/test_report_engine.py` runs `report_engine.js` under node and the same rules in Python, on constructed tables | node |
| the builder (rows equal the source, every column reachable, starting view as the asset tables say, pages that open without a network) | `tests/test_report_builder.py` builds a constructed case, and holds the final report of the command line to the engine's | Python, node |
| the step of the pipeline (it builds, moves the folder, then checks it; a report that fails the check fails the step) | `tests/test_report_case_step.py` runs the script of the module outside Nextflow on a constructed case | Python only |
| the pages of a table (which rows get a page, which rows share one, each kind of file on its own reads, the index the builder reads) | `tests/test_igv_table_pages.py` runs `bin/igv_table_pages.py` and the script of its module on constructed tables, with a made-up tool in place of igv-reports, and builds a report from what comes out | Python only |
| the page itself (a click sorts, a tick includes, a saved selection loads, no page contacts a host) | `tests/test_report_browser.py` opens a constructed case in a browser without a screen | the test environment |

A test that cannot find what it needs **fails and says what is missing**. It
does not pass in silence: a control that no test clicks looks exactly like one
that works.

## The test environment

A conda environment of its own, used by the tests and by nothing else. It is
not `awgs_sv`, no step of the pipeline runs in it, and no report of a patient
is opened in it: the pictures and the clicks are of constructed cases only.

It holds:

| | version (24 Dec 2026) |
|---|---|
| Python | 3.12 |
| node | 22 |
| Playwright (Python) | 1.66.1 |
| Chromium, headless shell | the build Playwright 1.66.1 names |

How it was made (needs the internet once: conda-forge, PyPI and Playwright's
browser download):

```bash
ENV=/goast/leukemia_awgs_refs/envs/report_test
micromamba create -y -p "$ENV" -c conda-forge --override-channels python=3.12 nodejs=22 pip
"$ENV/bin/pip" install playwright==1.66.1
PLAYWRIGHT_BROWSERS_PATH="$ENV/browsers" "$ENV/bin/playwright" install --only-shell chromium
```

The browser is kept inside the environment (`$ENV/browsers`), not in a home
directory, so the environment is one folder (about 830 MB).

How the tests find it: the variable `REPORT_TEST_ENV` names the folder. When
it is not set the tests look in `/goast/leukemia_awgs_refs/envs/report_test`,
its place on the laboratory's server.

```bash
REPORT_TEST_ENV=/path/to/report_test python3 tests/test_report_browser.py
```

## Files of other projects

The report carries two files it did not write: the IGV viewer and the
Bootstrap stylesheet. They are kept once, under `assets/vendor/`, each with its
version, licence, source and checksum in `assets/vendor/VENDORED.tsv`. The
builder checks each against its checksum before copying it into a report, the
check of a built report checks the copy, and `tests/test_vendored_files.py`
checks the repository's copies.

To take a new version of one: fetch the package from the registry, verify the
download against the registry's own checksum, replace the file and its row of
`VENDORED.tsv` in one commit.

They are under `assets/` and not beside the builder because they are not code
of the pipeline. The gate that reads the pipeline's code for gene names and
sample labels does not read `assets/`; the viewer file would otherwise trip
it on drawing instructions that happen to have the form of a label.
