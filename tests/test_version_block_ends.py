#!/usr/bin/env python3
"""
test_version_block_ends.py

Every step writes its version file from a block of its task text:

    cat <<-END_VERSIONS > versions.yml
    "the step":
        tool: its version
    END_VERSIONS

The block ends at a line that holds END_VERSIONS and nothing before it but
tabs. A task's text loses the indentation that all of its lines share, so the
end line reaches the task at the left margin, as long as no line of the text
stands further left than the block. Where one does (a helper script written
into the task text at the left margin), nothing is taken off, the end line
keeps its spaces, and the block runs to the end of the task text: the version
file then holds the words END_VERSIONS and indented lines, and the shell
warns that the block was "delimited by end-of-file".

  1. in every module, every task text with a version block has no line to the
     left of the block's end line
  2. the same reading finds the fault in a constructed module, and passes a
     correct one, so that check 1 is known to see it
  3. the text the engine-facts step writes into its helper script is, after
     the shared indentation is taken off, what it was: it starts at the left
     margin and ends at a line that holds only the end word
"""
import re
import sys
import textwrap
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
passed = failed = 0


def check(name, condition, detail=""):
    global passed, failed
    if condition:
        passed += 1
    else:
        failed += 1
        print(f"FAIL  {name}  {detail}")


def task_texts(module_text):
    """The texts between triple double quotes of a module."""
    return re.findall(r'"""\n(.*?)\n[ \t]*"""', module_text, re.S)


def left_of_end(text):
    """Lines of a task text that stand left of the end line of its version block; None without a block."""
    lines = [ln for ln in text.split("\n") if ln.strip()]
    ends = [ln for ln in lines if ln.strip() == "END_VERSIONS"]
    if not ends:
        return None
    at = min(len(ln) - len(ln.lstrip(" ")) for ln in ends)
    return [ln for ln in lines if len(ln) - len(ln.lstrip(" ")) < at]


# ---- 1. every module
modules = sorted((REPO / "modules" / "local").glob("*.nf"))
with_block = 0
for path in modules:
    for text in task_texts(path.read_text()):
        left = left_of_end(text)
        if left is None:
            continue
        with_block += 1
        check(f"{path.name}: no line of the task text stands left of the end of its version block", not left,
              f"{len(left)} line(s), the first: {left[0][:60]!r}" if left else "")
check("modules with a version block were read", with_block >= 40 and len(modules) >= 40, f"{with_block} of {len(modules)}")

# ---- 2. the reading sees the fault
BAD = '''process X {
    script:
    """
    cat > helper.sh <<'EOS'
set -eu
EOS
    cat <<-END_VERSIONS > versions.yml
    "x": 1
    END_VERSIONS
    """
}
'''
GOOD = BAD.replace("\nset -eu\nEOS\n", "\n    set -eu\n    EOS\n")
bad, good = (left_of_end(task_texts(t)[0]) for t in (BAD, GOOD))
check("a constructed module with a helper script at the left margin is found", bad == ["set -eu", "EOS"], bad)
check("the same module with the helper script at the block's indentation passes", good == [], good)
check("a task text without a version block is not judged", left_of_end("    echo done") is None)

# ---- 3. the helper script of the engine-facts step
text = [t for t in task_texts((REPO / "modules" / "local" / "pgx_engine_facts.nf").read_text()) if "engine_facts.sh" in t]
check("the engine-facts step writes one helper script", len(text) == 1, len(text))
if text:
    task = textwrap.dedent(text[0]).split("\n")
    first = task.index("cat > engine_facts.sh <<'EOS'") if "cat > engine_facts.sh <<'EOS'" in task else -1
    check("the helper script opens with a quoted end word", first >= 0)
    if first >= 0:
        body = task[first + 1:]
        end = body.index("EOS") if "EOS" in body else -1
        check("its end word stands alone at the left margin of the task", end > 0, end)
        check("its first line stands at the left margin", end > 0 and body[0] == "set -eu", body[0] if body else "")
        check("the lines of its loop keep four spaces", end > 0 and
              [ln[:4] == "    " and ln[4] != " " for ln in body[:end] if ln.startswith(" ")] == [True, True, True],
              [ln[:12] for ln in body[:end] if ln.startswith(" ")])
        check("the version block of the task ends at the left margin", "END_VERSIONS" in task)

print(f"{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
