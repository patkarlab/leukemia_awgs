#!/usr/bin/env python3
"""
apply_stubs_and_lint.py

Every module has a stub block, and `nextflow lint` passes.

The fault
---------
Two things stood between this repository and a stub run and a lint that
can gate a pull request.

  modules/local/augment_sv_support.nf, merge_translocations.nf
      The only two modules without a stub block. In a stub run Nextflow
      then executes the real script, so those two steps ran their Python on
      the empty tables the stubs upstream had written. That happened to
      work wherever the scripts' own dependencies were installed, and it
      meant a stub run was not a dry run of the wiring alone.

  conf/modules.config
      The CLAIRS_TO publish rule strips the directory from a file name with
      file(fn).name. `file` is not defined in a configuration file as far
      as `nextflow lint` is concerned, and that one error made the lint
      exit non-zero on every run, so it could not be made binding.

Change
------
  modules/local/augment_sv_support.nf, merge_translocations.nf
      stub blocks, as in mm-awgs-nextflow: the declared outputs, empty.
  conf/modules.config
      fn.tokenize('/').last() in place of file(fn).name. Same result, the
      last element of the path, without a call the linter does not know.

New files, written directly: .github/workflows/lint.yml and
.github/workflows/stub-run.yml.

No call changes.

Usage
-----
    python3 tools/patches/apply_stubs_and_lint.py --check
    python3 tools/patches/apply_stubs_and_lint.py
    python3 tools/patches/apply_stubs_and_lint.py --revert

Backup: <file>.stublint.bak beside each patched file.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patchlib  # noqa: E402

AUGMENT = [
    ('''        --output    ${meta.id}.leukemia_annotated.tsv \\\\
        --tol       ${params.support_tol}

    cat <<-END_VERSIONS > versions.yml
    "${task.process}":
        python: \\$(python3 --version 2>&1 | sed 's/Python //')
    END_VERSIONS
    """
}
''',
     '''        --output    ${meta.id}.leukemia_annotated.tsv \\\\
        --tol       ${params.support_tol}

    cat <<-END_VERSIONS > versions.yml
    "${task.process}":
        python: \\$(python3 --version 2>&1 | sed 's/Python //')
    END_VERSIONS
    """

    stub:
    """
    touch ${meta.id}.leukemia_annotated.tsv
    echo '"${task.process}": stub' > versions.yml
    """
}
'''),
]

MERGE = [
    ('''        --outdir   . \\\\
        --max-dist ${params.tra_max_dist}

    cat <<-END_VERSIONS > versions.yml
    "${task.process}":
        python: \\$(python3 --version 2>&1 | sed 's/Python //')
    END_VERSIONS
    """
}
''',
     '''        --outdir   . \\\\
        --max-dist ${params.tra_max_dist}

    cat <<-END_VERSIONS > versions.yml
    "${task.process}":
        python: \\$(python3 --version 2>&1 | sed 's/Python //')
    END_VERSIONS
    """

    stub:
    """
    touch ${meta.id}.translocations.tsv
    echo '"${task.process}": stub' > versions.yml
    """
}
'''),
]

MODULES_CONFIG = [
    ('''                       saveAs: { fn -> file(fn).name } ]
''',
     '''                       saveAs: { fn -> fn.tokenize('/').last() } ]
'''),
]

EDITS = {
    "modules/local/augment_sv_support.nf": AUGMENT,
    "modules/local/merge_translocations.nf": MERGE,
    "conf/modules.config": MODULES_CONFIG,
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "stubs_and_lint_v1", ".stublint.bak",
                          EDITS))
