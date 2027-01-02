"""
panel_blocks.py

The blocks of conf/panels.config, for the tests that hold the wiring of a step to them: which
panels name a key, what file it is, and which checksum the block states for it. A panel of the
present has the report of a case (case_report); the legacy panels have not. The files of a panel
may lie in a folder that is not on every machine (key folder): `here` says whether they are.
"""

import hashlib
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "bin"))
import software_record  # noqa: E402

TEXT = (REPO / "conf" / "panels.config").read_text()
BLOCKS = {m.group(1): m.group(2) for m in re.finditer(r"^        (\w+) \{\n(.*?)^        \}\n", TEXT, re.M | re.S)}
FOLDERS = software_record.parameters(REPO / "nextflow.config", REPO / "conf" / "panels.config")


def value(panel, key):
    """The value of a key of a block as it is written, or None."""
    found = re.search(rf"^            {key}\s*=\s*(.+?)\s*$", BLOCKS[panel], re.M)
    return found.group(1) if found else None


def having(key):
    return [name for name in BLOCKS if value(name, key) is not None]


def present():
    return [name for name in BLOCKS if value(name, "case_report") == "true"]


def legacy():
    return [name for name in BLOCKS if name not in present()]


def path(panel, key):
    """The file a key names, wherever it lies, or None."""
    said = value(panel, key)
    if said is None:
        return None
    said = said.strip('"').replace("${projectDir}", str(REPO))
    return Path(re.sub(r"\$\{params\.(\w+)\}", lambda m: FOLDERS[m.group(1)], said))


def here(panel):
    """Whether the files of a panel are on this machine."""
    said = value(panel, "folder")
    return said is None or Path(FOLDERS[said.replace("params.", "")]).is_dir()


def stated(panel, key):
    """The first eight characters of the MD5 the block states for the file of a key."""
    found = re.search(rf"^                {key}\s*:\s*'([0-9a-f]{{8}})'", BLOCKS[panel].split("md5 = [", 1)[-1], re.M)
    return found.group(1) if found else None


def checksum_holds(panel, key):
    """Whether the file is there with that checksum; True for a panel that is not on this machine."""
    if not here(panel):
        return stated(panel, key) is not None
    file = path(panel, key)
    return file.is_file() and hashlib.md5(file.read_bytes()).hexdigest()[:8] == stated(panel, key)


def named_by_present(key):
    """Every panel of the present names the key, and no legacy panel does."""
    return bool(present()) and having(key) == present()
