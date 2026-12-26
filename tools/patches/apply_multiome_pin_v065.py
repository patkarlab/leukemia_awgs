#!/usr/bin/env python3
"""
The pin of the SPARSH multiome add-on moves to version 0.6.5 (laboratory,
26 Dec 2026, decision 3 after Stop 3).

assets/sparsh_multiome_pin.tsv: the commit row is now the newest commit
whose VERSION file reads 0.6.5 (the head of the branch
wip/hotspot-reads-25dec on 26 Dec 2026), in place of tag v0.5.9. The reason
is in the table's own note: the case report shows the tool's own page,
signature rows, marrow population view and single-read hotspot check of
that version. The commit carries no tag (request 3 of
docs/SPARSH_INTERFACE_REQUESTS.md stands).

nextflow.config: sparsh_multiome_dir and sparsh_multiome_weights name the
new checkout, made beside the old one, and the weights folder made again
for it by the tool's own set-up script. The checksum table of the weights
(assets/sparsh_multiome_weights.tsv) is written again by
bin/check_resource_files.py --write-table and is not part of this patch.
The step stops, as before, when the checkout is not the pinned commit or
the weights folder does not hold exactly the files of the table.

tests/test_copy_number_port_source.py: the port of the ploidy and allele
engine was made from tag v0.5.9, and its table names that commit. The test
now reads the source lines at that commit from the history of the
checkout, so it holds whatever commit the add-on is pinned to. The two
source files of the port are identical at the two commits.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patchlib  # noqa: E402

EDITS = {'assets/sparsh_multiome_pin.tsv': [("# The commit is the repository's tag v0.5.9 (20 Dec 2026). The checkout is a\n# separate clone made for this pipeline under the reference folder; the\n# maintainer's working clone on the same server changes by the hour and is\n# neither used nor touched. The model weights are not part of the repository:\n# they are checked against assets/sparsh_multiome_weights.tsv.\n", "# The commit is the newest one whose VERSION file reads 0.6.5: the head of\n# the branch wip/hotspot-reads-25dec on 26 Dec 2026. It carries no tag\n# (docs/SPARSH_INTERFACE_REQUESTS.md, request 3). The pin was moved to it on\n# 26 Dec 2026 from tag v0.5.9 (commit 785c7d7e), at the laboratory's request:\n# the case report shows the tool's own page, signature rows, marrow\n# population view and single-read hotspot check of version 0.6.5. The\n# checkout is a separate clone made for this pipeline under the reference\n# folder, beside the one of the earlier pin; the maintainer's working clone\n# on the same server changes by the hour and is neither used nor touched.\n# The model weights are not part of the repository: they are checked against\n# assets/sparsh_multiome_weights.tsv.\n"), ('commit\t.\t785c7d7e869034434199af582bc117e977107a2f\t.\ttag v0.5.9, 20 Dec 2026\n', 'commit\t.\t0617b884d5e6c2c871dd1a8df28408fa2c85c78d\t.\tVERSION 0.6.5, branch wip/hotspot-reads-25dec, 26 Dec 2026; no tag\n')], 'nextflow.config': [("    sparsh_multiome_dir       = '/goast/leukemia_awgs_refs/sparsh_multiome/v0.5.9'\n", "    sparsh_multiome_dir       = '/goast/leukemia_awgs_refs/sparsh_multiome/v0.6.5'\n"), ("    sparsh_multiome_weights   = '/goast/leukemia_awgs_refs/sparsh_multiome/weights_2026-12-22'\n", "    sparsh_multiome_weights   = '/goast/leukemia_awgs_refs/sparsh_multiome/weights_v0.6.5'\n")], 'tests/test_copy_number_port_source.py': [('     variable SPARSH_MULTIOME_DIR): the checkout is at the commit of the table,\n     and the lines of every row lie inside the source function named\n', '     variable SPARSH_MULTIOME_DIR): the checkout holds the commit of the table,\n     and the lines of every row lie inside the source function named, read at\n     that commit. The pin of the add-on may have moved on since the port: the\n     source is read from the history of the checkout, not from its files.\n'), ('    head = subprocess.run(["git", "-C", pinned, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()\n    check("the pinned checkout is at the commit of the table", head in commits, head)\n', '    def git(*words):\n        return subprocess.run(["git", "-C", pinned, *words], capture_output=True, text=True,\n                              env={**os.environ, "GIT_OPTIONAL_LOCKS": "0"})\n    commit = sorted(commits)[0] if commits else ""\n    held = git("cat-file", "-t", commit).stdout.strip() == "commit"\n    check("the pinned checkout holds the commit of the table", held, commit)\n'), ('        src = Path(pinned) / r["source_file"]\n', ''), ('            cache[r["source_file"]] = src.read_text().split("\\n") if src.is_file() else None\n', '            shown = git("show", f"{commit}:{r[\'source_file\']}") if held else None\n            cache[r["source_file"]] = shown.stdout.split("\\n") if shown is not None and shown.returncode == 0 else None\n')]}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "multiome_pin_v065", ".multiome_pin_v065.bak", EDITS))
