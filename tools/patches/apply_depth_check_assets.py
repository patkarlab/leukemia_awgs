#!/usr/bin/env python3
"""
apply_depth_check_assets.py

Have bin/derive_enrichment_assets.py also bring the two reference tables the
depth cross-check needs into assets/.

Why
---
bin/check_enrichment_depth.py measures the depth rejected reads leave behind
in windows far from the panel, and avoids centromeric satellite when it
picks them, because depth there is not representative of the genome. It
also reads BAMs written by MinKNOW, which are aligned to the NC-named
reference while the pipeline's BEDs are chr-named. Both tables it needs are
in the panel bundle with checksums in its MANIFEST.md:

  scripts/censat.bed      -> assets/chm13v2.0_censat.bed     (23b2084d)
  reference/chr2nc.tsv    -> assets/chm13v2.0_chr2nc.tsv     (f5bfa36c)

Change
------
  bin/derive_enrichment_assets.py
      The two files join the released files it reads, are checked against
      the manifest's checksums like the BEDs, and are written to assets/.
      The contig map used inside the script is now read through the same
      checked route.

Usage
-----
    python3 tools/patches/apply_depth_check_assets.py --check
    python3 tools/patches/apply_depth_check_assets.py
    python3 tools/patches/apply_depth_check_assets.py --revert
then
    python3 bin/derive_enrichment_assets.py --bundle <bundle>

Backup: bin/derive_enrichment_assets.py.depthassets.bak
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patchlib  # noqa: E402

EDITS = {"bin/derive_enrichment_assets.py": [
    ('''  aWGS_AL_v2_rev52_added_pgx.tsv
      The entries of PGX_ADD in the bundle's pgx_definitions_rev52.py, each
''',
     '''  chm13v2.0_censat.bed
  chm13v2.0_chr2nc.tsv
      Copies of the bundle's scripts/censat.bed (centromeric satellite
      annotation of T2T-CHM13v2.0) and reference/chr2nc.tsv (chr name to
      NC accession). Read by bin/check_enrichment_depth.py. Checked against
      the MD5s in the bundle's MANIFEST.md.
  aWGS_AL_v2_rev52_added_pgx.tsv
      The entries of PGX_ADD in the bundle's pgx_definitions_rev52.py, each
'''),
    ('''    "legacy_rev51/aWGS_AL_v2_t2t_NC_forMaskedY.bed": "4297f09f",
}
''',
     '''    "legacy_rev51/aWGS_AL_v2_t2t_NC_forMaskedY.bed": "4297f09f",
    "scripts/censat.bed": "23b2084d",
    "reference/chr2nc.tsv": "f5bfa36c",
}
'''),
    ('''    for line in (bundle / "reference" / "chr2nc.tsv").read_text().splitlines():
''',
     '''    chr2nc_bytes = read_released(bundle, "reference/chr2nc.tsv")
    censat_bytes = read_released(bundle, "scripts/censat.bed")
    for line in chr2nc_bytes.decode().splitlines():
'''),
    ('''        "aWGS_AL_v2_rev52_added_pgx.tsv": "".join(lines).encode(),
    }
''',
     '''        "aWGS_AL_v2_rev52_added_pgx.tsv": "".join(lines).encode(),
        "chm13v2.0_censat.bed": censat_bytes,
        "chm13v2.0_chr2nc.tsv": chr2nc_bytes,
    }
'''),
]}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "depth_check_assets_v1", ".depthassets.bak",
                          EDITS))
