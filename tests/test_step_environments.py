#!/usr/bin/env python3
"""A step whose scripts import a package beyond the standard library names the environment it runs in.

Without one it runs with the Python of the shell the run was started from: it works on one day and stops on another.
Read from the text of the modules, the configuration and bin/; nothing is run.
"""
import re
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
PACKAGES = re.compile(r"^\s*(?:import|from) (?:pysam|numpy|pandas|scipy|matplotlib)\b", re.M)


def imports_a_package(folder, script, seen=None):
    """Whether the script, or a script beside it that it imports, imports one of the packages."""
    seen = set() if seen is None else seen
    if script in seen or not (folder / script).is_file():
        return False
    seen.add(script)
    text = (folder / script).read_text(encoding="utf-8", errors="replace")
    return bool(PACKAGES.search(text)) or any(imports_a_package(folder, f"{name}.py", seen)
                                              for name in re.findall(r"^\s*(?:import|from) (\w+)", text, re.M))


def without_environment(repo):
    """[(process, its scripts that need a package)] of every process that names no environment."""
    config = "".join((repo / "conf" / name).read_text(encoding="utf-8") for name in ("envs.config", "modules.config"))
    named = [one.strip().strip("'") for one in re.findall(r"withName:\s*([^{]+?)\s*\{[^{}]*?\bconda\s*=", config)]
    found = []
    for module in sorted((repo / "modules" / "local").glob("*.nf")):
        for name, body in re.findall(r"^process (\w+) \{(.*?)(?=^process |\Z)", module.read_text(encoding="utf-8"), re.M | re.S):
            head = body.split("script:")[0]
            if re.search(r"^\s*(?:conda|container)\b", head, re.M) or any(re.fullmatch(one, name) for one in named):
                continue
            scripts = [s for s in sorted(set(re.findall(r"\b(\w+\.py)\b", body))) if imports_a_package(repo / "bin", s)]
            if scripts:
                found.append((name, scripts))
    return found


results = []


def check(what, ok, seen=""):
    results.append(bool(ok))
    print(("ok  " if ok else "FAIL: ") + what + ("" if ok else f"  {seen}"))


open_steps = without_environment(REPO)
check("every step whose scripts need a package names its environment", not open_steps, open_steps)

with tempfile.TemporaryDirectory() as folder:
    made = Path(folder)
    for name in ("conf", "bin", "modules/local"):
        (made / name).mkdir(parents=True)
    (made / "bin" / "reads.py").write_text("import helper\n")
    (made / "bin" / "helper.py").write_text("def f():\n    import pysam\n")
    (made / "bin" / "plain.py").write_text("import json\n")
    (made / "conf" / "modules.config").write_text("process { withName: NAMED { publishDir = [path: 'x'] } }\n")
    step = "process %s {\n    label 'x'\n%s\n    script:\n    \"\"\"\n    %s --x\n    \"\"\"\n}\n"
    (made / "modules" / "local" / "a.nf").write_text(
        step % ("NAMED", "", "reads.py") + step % ("DECLARES", "    conda params.one", "reads.py") + step % ("PLAIN", "", "plain.py"))
    (made / "conf" / "envs.config").write_text("process {\n    withName: 'NAMED|OTHER' { conda = params.one }\n}\n")
    check("a step named in the configuration, one that declares it, one that needs none", without_environment(made) == [], without_environment(made))
    (made / "conf" / "envs.config").write_text("process { }\n")
    check("a step without one is found through the script it imports", without_environment(made) == [("NAMED", ["reads.py"])],
          without_environment(made))

print(f"{sum(results)} passed, {len(results) - sum(results)} failed")
sys.exit(0 if all(results) else 1)
