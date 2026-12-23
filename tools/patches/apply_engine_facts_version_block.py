#!/usr/bin/env python3
"""
Engine facts: the version file ends where its block ends.

The step that reads the star-allele engine's facts writes a helper script
into its task text. The lines of that script stood at the left margin of the
module. A task's text loses the indentation that all of its lines share; with
lines at the left margin nothing was taken off, the end line of the version
block kept its four spaces, and the block ran to the end of the task text.
The version file of every run of this step held the line "END_VERSIONS" and
its entries indented, and the shell wrote "here-document ... delimited by
end-of-file" into the task's log. The values in the file were right.

The helper script now stands at the indentation of the task text. What the
task writes into the helper script is, line for line, what it wrote before.

No other module has the fault: tests/test_version_block_ends.py reads every
task text of every module (53 with a version block) and fails on a line that
stands left of the end of the block. On the tree before this change it fails
for this module alone.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patchlib  # noqa: E402

EDITS = {'modules/local/pgx_engine_facts.nf': [("    #   pgx_prepare_calls.py sex_table.py\n    cat > engine_facts.sh <<'EOS'\n", "    #   pgx_prepare_calls.py sex_table.py\n    # The lines of the helper script stand at the indentation of this block.\n    # The task's text loses the indentation that all of its lines share: a\n    # line at the left margin would leave every other line indented, and the\n    # version block below would not find its end.\n    cat > engine_facts.sh <<'EOS'\n"), ('set -eu\njava -jar /pharmcat/pharmcat.jar --version > /work/engine_version.txt\ncp /pharmcat/pharmcat_positions.vcf.bgz /work/engine_positions.vcf.gz\nprintf \'gene\\\\tallele_definition_date\\\\n\' > /work/engine_definitions.tsv\nfor f in \\$(unzip -Z1 /pharmcat/pharmcat.jar | grep \'definition/alleles/.*_translation.json\\$\'); do\n    g=\\$(basename "\\$f" _translation.json)\n    d=\\$(unzip -p /pharmcat/pharmcat.jar "\\$f" | grep -o \'"modificationDate" *: *"[^"]*"\' | head -1 | sed \'s/.*: *"//; s/"\\$//\')\n    [ -n "\\$d" ] && printf \'%s\\\\t%s\\\\n\' "\\$g" "\\$d" >> /work/engine_definitions.tsv\ndone\nEOS\n', '    set -eu\n    java -jar /pharmcat/pharmcat.jar --version > /work/engine_version.txt\n    cp /pharmcat/pharmcat_positions.vcf.bgz /work/engine_positions.vcf.gz\n    printf \'gene\\\\tallele_definition_date\\\\n\' > /work/engine_definitions.tsv\n    for f in \\$(unzip -Z1 /pharmcat/pharmcat.jar | grep \'definition/alleles/.*_translation.json\\$\'); do\n        g=\\$(basename "\\$f" _translation.json)\n        d=\\$(unzip -p /pharmcat/pharmcat.jar "\\$f" | grep -o \'"modificationDate" *: *"[^"]*"\' | head -1 | sed \'s/.*: *"//; s/"\\$//\')\n        [ -n "\\$d" ] && printf \'%s\\\\t%s\\\\n\' "\\$g" "\\$d" >> /work/engine_definitions.tsv\n    done\n    EOS\n')]}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "engine_facts_version_block_v1", ".verblock.bak", EDITS))
