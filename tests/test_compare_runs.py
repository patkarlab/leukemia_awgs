#!/usr/bin/env python3
"""Two output folders made up here: what tools/compare_runs.py calls the same, what it names with its cause, and what it does not let pass."""
import gzip
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "bin"))
import software_record  # noqa: E402

KNOWN = """files\tcolumns\thow\tcause
calls/SAMPLE.vcf*\tINFO:RNAMES\twords\tgathered by several processes
calls/SAMPLE.fit.tsv\tdepth\tnumber:1e-6\ta sum in another order
calls/SAMPLE.events.tsv\tname\tevents\tnumbers in the order the processes end
logs/*\t*\tleft_out\tthe times of the run
"""


def write(folder, name, text):
    p = Path(folder) / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(gzip.compress(text.encode()) if name.endswith(".gz") else text.encode())


def made(folder, s, n):
    """An output folder; n = 0 or 1: what differs between two runs of the same sample."""
    write(folder, f"report/{s}/index.html", f"<p>{s}, made on 2027-01-0{n + 1} 10:00:0{n}</p>")
    rows = ["chr1\t5\t.\tA\tT\t.\tPASS\tAF=0.5;RNAMES=" + ("b,a" if n else "a,b"), "chr2\t7\t.\tA\tT\t.\tPASS\tAF=0.4;RNAMES=c"]
    write(folder, f"calls/{s}.vcf.gz", f"##date={n}\n#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO\n" + "\n".join(rows[::-1] if n else rows) + "\n")
    write(folder, f"calls/{s}.fit.tsv", f"bin\tdepth\na\t{1.5 + n * 1e-9}\nb\t2.0\n")
    write(folder, f"calls/{s}.events.tsv", f"# a note\nname\tplace\nID_{n + 7}\tchr1\n")
    write(folder, f"logs/{s}.txt", f"took {n + 3} min\n")


def run(a, b, *more):
    r = subprocess.run([sys.executable, str(REPO / "tools" / "compare_runs.py"), str(a), str(b), "--threads", "2", *map(str, more)], capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


def main():
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        (t / "known.tsv").write_text(KNOWN)
        (t / "names.tsv").write_text("first_name\tsecond_name\n")
        made(t / "a", "first_name", 0)
        made(t / "b", "second_name", 1)
        given = ("--known", t / "known.tsv", "--rename", t / "names.tsv")
        code, said = run(t / "a", t / "b", *given, "--table", t / "out.tsv")
        assert code == 0, said
        state = {r["file"]: (r["state"], r["what"]) for r in software_record.read_tsv(t / "out.tsv")}
        assert state["report/second_name/index.html"][0] == "the same", state
        assert state["calls/second_name.vcf.gz"] == ("known", "gathered by several processes (INFO:RNAMES)"), state
        assert state["calls/second_name.fit.tsv"] == ("known", "a sum in another order (depth)"), state
        assert state["calls/second_name.events.tsv"][0] == "known" and state["logs/second_name.txt"][0] == "known", state

        # without the table of causes each of them is a difference
        (t / "none.tsv").write_text(KNOWN.splitlines()[0] + "\n")
        code, said = run(t / "a", t / "b", "--known", t / "none.tsv", "--rename", t / "names.tsv")
        assert code == 1 and said.count("DIFFERENT") == 5, said

        # a known cause covers its own column alone; a number further away is a difference; a row too many and a file too many are named
        write(t / "b", "calls/second_name.fit.tsv", "bin\tdepth\na\t1.5\nc\t2.0\n")
        code, said = run(t / "a", t / "b", *given)
        assert code == 1 and "columns: bin" in said, said
        write(t / "b", "calls/second_name.fit.tsv", "bin\tdepth\na\t1.6\nb\t2.0\n")
        code, said = run(t / "a", t / "b", *given)
        assert code == 1 and "columns: depth" in said, said
        write(t / "b", "calls/second_name.fit.tsv", "bin\tdepth\na\t1.5\n")
        write(t / "b", "calls/more.tsv", "x\n")
        code, said = run(t / "a", t / "b", *given)
        assert code == 1 and "2 and 1 rows" in said and "ONE SIDE ALONE\tcalls/more.tsv\tin the second" in said, said

        # values that only changed their rows are seen
        write(t / "a", "calls/x.tsv", "p\tq\n1\ta\n2\tb\n")
        write(t / "b", "calls/x.tsv", "p\tq\n1\tb\n2\ta\n")
        code, said = run(t / "a", t / "b", *given)
        assert "the same values in other rows" in said, said
    rows = software_record.read_tsv(REPO / "assets" / "compare_known.tsv")
    assert all(r["cause"] and r["files"] for r in rows)
    print("compare_runs: the same, known causes, differences: all checks passed")


if __name__ == "__main__":
    main()
