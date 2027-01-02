#!/usr/bin/env python3
"""
images.py

The environments of the pipeline as images (assets/images.tsv), for the maintainer. No step runs it, nothing is fetched and nothing is sent.

  images.py build  --store FOLDER [--only NAME ...]
      makes the images with podman, in the folder's own storage. An environment is copied as it is, to the same place: it is not solved
      anew, and no file of it is rewritten. The system programs of the base come from the packages installed on this computer
      (images/base.packages.tsv). An image of somebody else is taken from Docker's storage on this computer and has the same id.
      The recipe of each image is written into images/, and its id and digest into the table and into conf/images.config.
  images.py verify --store FOLDER [--only NAME ...]
      compares the checksum of every file of every environment outside and inside, and the target of every link, and names the libraries of the
      system an environment finds outside and not inside.
  images.py moved  --store FOLDER [--only NAME ...] [--config FILE]
      on another computer, after the images were loaded there (podman save and load): an image keeps its id and gets another digest. Each
      id is compared with the table, and the digests of that computer are written into the table and the configuration. With --config they go
      into FILE alone, which is given to a run with -c: the repository stays as its commit has it, and the run can name the commit.
  images.py recipes
      writes for each environment the list with which conda makes it again from the same package files: images/<environment>.conda.txt, and
      what came by pip as images/<environment>.pip.txt, and R packages put in by hand as images/<environment>.r.txt.
  images.py steps
      writes assets/step_software.tsv: every step, what it uses without images, and the image it runs in with -profile images.

An image made from a tool's own image keeps the files of that image. The step's own commands run in the environment beside it, as they do
without images; the tool is started by /opt/leukemia_awgs/tool, which gives it the surroundings its image was made with and no other.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shlex
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "bin"))
import software_record  # noqa: E402

TABLE, CONFIG, RECIPES = REPO / "assets/images.tsv", REPO / "conf/images.config", REPO / "images"
PREFIX = "localhost/leukemia_awgs/"
LAUNCHER = "/opt/leukemia_awgs/tool"
SYSTEM_PATH = "/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"
# the system programs the scripts of the steps call, and what these need; the fonts, for a picture is drawn with the fonts it finds
SYSTEM = ("bash coreutils gawk sed grep findutils gzip bzip2 xz tar procps-ng git-core perl-interpreter perl-File-Basename perl-Getopt-Long perl-Pod-Usage perl-PathTools perl-Digest-MD5 "
          "diffutils which hostname util-linux glibc glibc-common glibc-langpack-en glibc-gconv-extra tzdata ca-certificates fontconfig rocky-release "
          "libxcrypt-compat libX11 libibverbs librdmacm libquadmath hwloc-libs").split()          # the second part: libraries the environments take from the system
NOT_TAKEN = {"systemd", "systemd-udev", "systemd-pam", "pam", "dbus", "dbus-broker", "dbus-common", "openssh", "openssh-clients", "kmod", "cryptsetup-libs", "device-mapper",
             "device-mapper-libs", "audit-libs"}
NOT_COPIED = re.compile(r"^/usr/share/(doc|man|info|locale)/|^/usr/lib/\.build-id|^/(boot|proc|sys|dev|run|root|home|tmp)\b|^/etc/(g?shadow|passwd|group|sudoers|ssh|hosts|fstab|motd)\b|/etc/pki/(entitlement|consumer|rpm-gpg)|^/var/cache")
# files that are written anew when an environment is used
MADE_BY_USE = re.compile(r"\.pyc$|/__pycache__$|/lib/R/etc/(Makeconf|ldpaths)$")


class ImageError(Exception):
    pass


def run(command, **more):
    done = subprocess.run([str(c) for c in command], text=True, capture_output=True, **more)
    if done.returncode:
        raise ImageError(f"{command[0]} {command[1]} ended with {done.returncode}: " + (done.stderr.strip().splitlines() or ["no message"])[-1][:400])
    return done.stdout


class Store:
    """podman with its storage in one folder; what it needs beside it goes there too, for /home and /tmp are small."""
    def __init__(self, folder):
        self.folder = Path(folder).resolve()
        self.env = dict(os.environ, TMPDIR=str(self.folder / "tmp"))
        (self.folder / "tmp").mkdir(parents=True, exist_ok=True)

    def podman(self, *args, **more):
        return run(["podman", "--root", self.folder / "storage", *args], env=self.env, **more)

    def seen(self, name):
        text = self.podman("image", "inspect", "--format", "{{.Id}} {{.Digest}}", name).split()
        return "sha256:" + text[0], text[1]


def table():
    rows = software_record.read_tsv(TABLE)
    names = [r["name"] for r in rows]
    known = {"host", *names} | {f"image:{r['name']}" for r in software_record.read_table(REPO / "assets/software.tsv") if r["kind"] == "image"}
    for r in rows:
        if r["from"] not in known:
            raise ImageError(f"{TABLE.name}: {r['name']} is from {r['from']}, which is not there")
    return rows


def places():
    """{name: (kind, place)} of the environments, programs and images of assets/software.tsv."""
    given = software_record.parameters(REPO / "nextflow.config")
    out = {}
    for r in software_record.read_table(REPO / "assets/software.tsv"):
        if r["kind"] in ("environment", "program"):
            out[r["name"]] = (r["kind"], str(software_record.prefix_of(given[r["parameter"]]) if r["kind"] == "environment" else given[r["parameter"]]))
        elif r["kind"] == "image":
            out["image:" + r["name"]] = (r["kind"], given[r["parameter"]])
    return out


def parts(row):
    return [] if row["holds"] == "none" else row["holds"].split("|")


def activation(prefix):
    """What conda changes when the environment is activated, as {name: text}; the names conda keeps for itself are left out."""
    conda = Path(subprocess.run(["bash", "-c", "command -v conda"], text=True, capture_output=True).stdout.strip() or "/nowhere/bin/conda").resolve().parent
    if not (conda / "activate").is_file():
        raise ImageError("conda is not in the search path")
    start = ["env", "-i", "HOME=/nowhere", f"PATH={SYSTEM_PATH}", "LANG=C.UTF-8", "bash", "-c"]
    read = lambda text: dict(x.partition("=")[::2] for x in text.split("\0") if "=" in x)          # noqa: E731
    before, after = read(run([*start, "env -0"])), read(run([*start, f"source {shlex.quote(str(conda))}/activate {shlex.quote(prefix)} && env -0"]))
    made = {k: v for k, v in after.items() if before.get(k) != v and v and not k.startswith(("_", "CONDA_EXE", "CONDA_PYTHON", "CONDA_PROMPT", "CONDA_SHLVL")) and not k.endswith("_BACKUP")}
    made["PATH"] = f"{prefix}/bin:{SYSTEM_PATH}"
    return made


def system_packages():
    """The installed packages SYSTEM names with all they need, and every font package."""
    ask = lambda *a: [x for x in subprocess.run(["rpm", "-q", *a], text=True, capture_output=True).stdout.splitlines() if " " not in x.strip()]          # noqa: E731
    seen, todo = [], [f"{n}" for n in SYSTEM]
    while todo:
        name = todo.pop(0)
        if name in seen:
            continue
        seen.append(name)
        for need in {x.split(" ")[0] for x in subprocess.run(["rpm", "-q", "--requires", name], text=True, capture_output=True).stdout.splitlines()}:
            if need.startswith(("rpmlib", "config(", "(", "/usr/sbin/ldconfig", "/sbin/", "/usr/sbin/alternatives", "/usr/sbin/update-alternatives")):
                continue
            by = sorted(set(ask("--whatprovides", "--qf", "%{NAME}\n", need)))
            if by and not any(x in seen or x in todo for x in by):
                todo += [x for x in by if x not in NOT_TAKEN][:1]
    fonts = [n for n in ask("-a", "--qf", "%{NAME}\n") if re.search(r"-fonts(-|$)|^fonts-", n)]
    return sorted(set(seen) | set(fonts))


def make_base(at):
    names = system_packages()
    form = "%{NAME}\t%{VERSION}-%{RELEASE}\t%{ARCH}\t%{LICENSE}\n"
    rows = sorted({tuple(x.split("\t")) for x in run(["rpm", "-q", "--qf", form, *names]).splitlines() if x.split("\t")[2] != "i686"})
    software_record.write_tsv(REPO / "images/base.packages.tsv", ("name", "version", "architecture", "licence"), rows,
                              "# The system programs of the image base: packages installed on the server, whose files were copied (tools/images.py)\n")
    files = {f for f in run(["rpm", "-ql", *names]).splitlines() if f.startswith("/") and not NOT_COPIED.search(f) and (os.path.islink(f) or os.access(f, os.R_OK))}
    files = {f"{os.path.realpath(os.path.dirname(f)).rstrip('/')}/{os.path.basename(f)}" for f in files}          # /lib64 is a link to /usr/lib64
    files |= {"/bin", "/sbin", "/lib", "/lib64", "/etc/ld.so.cache"}
    listed = at / "files.txt"
    listed.write_text("".join(f.lstrip("/") + "\n" for f in sorted(files)), encoding="utf-8")
    run(["tar", "-C", "/", "--no-recursion", "--owner=0", "--group=0", "--numeric-owner", "-cf", at / "base.tar", "-T", listed])
    return """FROM scratch
# base.tar: the files of the packages of images/base.packages.tsv, as they are installed on the server
ADD base.tar /
RUN mkdir -p /root /tmp /var/tmp /home /goast && chmod 1777 /tmp /var/tmp \\
 && printf 'root:x:0:0:root:/root:/bin/bash\\nnobody:x:65534:65534:nobody:/:/sbin/nologin\\n' > /etc/passwd \\
 && printf 'root:x:0:\\nnobody:x:65534:\\n' > /etc/group && fc-cache -f
ENV PATH=%s HOME=/root LANG=en_IN.UTF-8
CMD ["/bin/bash"]
""" % SYSTEM_PATH


def quoted(env):
    return "".join(f"ENV {k}={json.dumps(v)}\n" for k, v in sorted(env.items()))


def recipe(row, at, store):
    """The text of the Containerfile; the files it copies are named from the root of this computer."""
    known = places()
    if row["from"] == "host":
        return make_base(at)
    tool = row["from"].startswith("image:")
    text = [f"FROM {PREFIX}{('from_' + row['from'][6:]) if tool else row['from']}:1", "USER 0:0"]
    for name in parts(row):
        _kind, place = known[name]
        text.append(f"# {name}: {'its packages stand in assets/software/' + name + '.packages.tsv' if _kind == 'environment' else 'one file'}\nCOPY {json.dumps([place, place + ('/' if _kind == 'environment' else '')])}")
    if tool and parts(row):
        own = json.loads(store.podman("image", "inspect", "--format", "{{json .Config.Env}}", f"{PREFIX}from_{row['from'][6:]}:1")) or []
        start = "#!/bin/sh\n# the tool, in the surroundings its own image was made with\nexec /usr/bin/env -i HOME=/ " + " ".join(shlex.quote(x) for x in own) + ' "$@"\n'
        (at / "tool").write_text(start, encoding="utf-8")
        text += [f"COPY --from=made --chmod=0755 tool {LAUNCHER}", "ENTRYPOINT []"]
    if row["entry"] != "none":
        env = activation(known[row["entry"]][1])
        text.append(quoted(env | ({"HOME": "/root", "LANG": "C.UTF-8", "LC_ALL": "C.UTF-8"} if tool else {})).rstrip())
    return "\n".join([*text, 'CMD ["/bin/bash"]']) + "\n"


def build(rows, store):
    known = places()
    for row in rows:
        name, at = row["name"], store.folder / "build" / row["name"]
        at.mkdir(parents=True, exist_ok=True)
        tag = f"{PREFIX}{name}:1"
        if row["from"].startswith("image:"):
            asked = known[row["from"]][1]
            own = run(["docker", "image", "inspect", "--format", "{{.Id}}", asked]).strip()
            if subprocess.run(["podman", "--root", str(store.folder / "storage"), "image", "exists", own[7:]], env=store.env).returncode:
                with subprocess.Popen(["docker", "save", own], stdout=subprocess.PIPE) as out:
                    store.podman("--storage-opt", "ignore_chown_errors=true", "load", stdin=out.stdout)          # owners beyond those a user without root rights has
            store.podman("tag", own[7:], f"{PREFIX}from_{row['from'][6:]}:1")
            if store.seen(f"{PREFIX}from_{row['from'][6:]}:1")[0] != own:
                raise ImageError(f"{name}: the copy has another id than the image in Docker's storage")
            if not parts(row):
                store.podman("tag", own[7:], tag)
        if row["from"] == "host" or parts(row):
            text = recipe(row, at, store)
            RECIPES.mkdir(exist_ok=True)
            (RECIPES / f"{name}.Containerfile").write_text(text, encoding="utf-8")
            ignore = at / "ignore"
            ignore.write_text("".join(f"{known[p][1].lstrip('/')}/{x}\n" for p in parts(row) if known[p][0] == "environment" for x in ([] if row["left_out"] == "none" else row["left_out"].split("|"))) + "**/*.pyc.*\n", encoding="utf-8")
            context = at if row["from"] == "host" else "/"
            store.podman("build", "--pull=never", "--layers=false", "--format", "oci", "--ignorefile", ignore, "--build-context", f"made={at}", "-t", tag, "-f", RECIPES / f"{name}.Containerfile", context)
        row["id"], row["digest"] = store.seen(tag)
        print(f"{name}: {row['id'][:19]}", flush=True)


def with_digests(text, every):
    """A configuration with the digests of the table."""
    for r in every:
        text = re.sub(rf"({re.escape(PREFIX + r['name'])})@(?:-|sha256:[0-9a-f]+)", lambda m, r=r: f"{m[1]}@{r['digest']}", text)
    return text


def digests_alone(text, every):
    """The images alone, for -c beside the repository's configuration: a file given so does not see the parameters the rest of it is made with."""
    lines = [ln.strip() for ln in with_digests(text, every).splitlines()]
    return ("// The digests of the images on this computer (tools/images.py moved). Read after conf/images.config, with -c\nprocess {\n"
            + "".join(f"    {ln}\n" for ln in lines if PREFIX in ln) + "}\n")


def write_back(every):
    head = "".join(ln for ln in open(TABLE, encoding="utf-8") if ln.startswith("#"))
    software_record.write_tsv(TABLE, list(every[0]), [list(r.values()) for r in every], head)
    if CONFIG.is_file():
        CONFIG.write_text(with_digests(CONFIG.read_text(encoding="utf-8"), every), encoding="utf-8")


SUMS = r"""cd "$1" && shift && { find . -type f -print0 | xargs -0 -r -P 12 -n 200 sha256sum; find . -type l -printf 'link %l  %p\n'; }"""


def sums(text):
    out = {}
    for line in text.splitlines():
        value, _gap, name = line.partition("  ")
        name = name.replace("\\n", "\n") if line.startswith("\\") else name
        out[name] = value.lstrip("\\")
    return out


NOT_FOUND = r"""cd "$1" && find . -type f \( -perm -u+x -o -name "*.so*" \) ! -name "*.py" ! -name "*.pyc" -print0 | xargs -0 -P 12 -n 50 sh -c '
for f; do [ "$(head -c4 "$f" | tail -c3)" = ELF ] && ldd "$f" 2>/dev/null | grep "not found" | sed "s#^#$f #"; done; true' x"""


def libraries(text):
    return {(ln.split()[0], ln.split()[1]) for ln in text.splitlines()}


def verify(rows, store):
    """Every file and every link of what was copied. Ends with the number of differences; those of files that are made by use are counted apart.
    Then the libraries the loader finds outside and not inside, for an environment takes some from the system; said and not counted, for R names
    its own library itself when it starts, and parts nobody calls ask for others."""
    known, wrong = places(), 0
    for row in rows:
        for name in parts(row):
            kind, place = known[name]
            folder = place if kind == "environment" else str(Path(place).parent)
            one = [] if kind == "environment" else [Path(place).name]
            inside = sums(store.podman("run", "--rm", "--pull=never", "--network=none", "--entrypoint", "", f"{PREFIX}{row['name']}:1", "bash", "-c", SUMS, "sums", folder))
            outside = sums(run(["bash", "-c", SUMS, "sums", folder])) if not one else {f"./{one[0]}": software_record.sha256(place)}
            left = tuple(f"./{x}/" for x in row["left_out"].split("|"))
            outside = {k: v for k, v in outside.items() if not k.startswith(left)}
            other = {k for k in inside.keys() | outside.keys() if inside.get(k) != outside.get(k)}
            used = {k for k in other if MADE_BY_USE.search("/" + k.lstrip("./"))}
            wrong += len(other - used)
            print(f"{row['name']}: {name}: {len(outside)} files and links, {len(other - used)} different, {len(used)} made anew by use" + "".join(f"\n    {k}" for k in sorted(other - used)[:8]), flush=True)
            if kind == "environment":
                lost = libraries(store.podman("run", "--rm", "--pull=never", "--network=none", "--entrypoint", "", f"{PREFIX}{row['name']}:1", "bash", "-c", NOT_FOUND, "x", folder)) - libraries(run(["bash", "-c", NOT_FOUND, "x", folder]))
                print("    libraries found outside and not inside: " + (", ".join(f"{lib} ({sum(x == lib for _f, x in lost)})" for lib in sorted({x for _f, x in lost})) or "none"), flush=True)
    return wrong


def recipes():
    for name, (kind, place) in places().items():
        if kind != "environment":
            continue
        notes = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(Path(place).glob("conda-meta/*.json"))]
        (RECIPES / f"{name}.conda.txt").write_text("# conda create --prefix PLACE --file THIS: the same package files, without solving\n@EXPLICIT\n"
                                                   + "".join(f"{d['url']}#{d['md5']}\n" if d.get("md5") else f"{d['url']}\n" for d in sorted(notes, key=lambda d: d["name"])), encoding="utf-8")
        by_pip = [r for r in software_record.packages(place) if r[3] == "pypi"]
        if by_pip:
            (RECIPES / f"{name}.pip.txt").write_text("# pip install --no-deps -r THIS, after the list of conda\n" + "".join(f"{r[0]}=={r[1]}\n" for r in by_pip), encoding="utf-8")
        by_r = [r[0] for r in software_record.packages(place) if r[3] == "R"]
        if by_r:
            rows = []
            for package in by_r:
                said = dict(re.findall(r"^(\w+): *(.*)$", (Path(place) / "lib/R/library" / package / "DESCRIPTION").read_text(encoding="utf-8", errors="replace"), re.M))
                at = "/".join(said[k] for k in ("RemoteUsername", "RemoteRepo") if said.get(k)) if said.get("RemoteRepo") else ""
                rows.append((package, said.get("Version", "-"), at or said.get("Repository") or ("Bioconductor" if said.get("biocViews") else "not written down"), said.get("RemoteSha") if at else "-"))
            (RECIPES / f"{name}.r.txt").write_text("# R packages put in beside conda: name, version, where from, commit. Install them in the order their needs ask for, without updates\n"
                                                   + "".join("\t".join(r) + "\n" for r in rows), encoding="utf-8")


def steps():
    """[(step, environment, image its script starts, programs at a fixed place, its image with -profile images)] of every process of the modules."""
    named = lambda text, what: {n: v for names, v in re.findall(rf"withName:\s*'?([A-Z0-9_|]+)'?\s*\{{\s*{what}\s*=\s*(\S+)", text) for n in names.split("|")}          # noqa: E731
    given = named((REPO / "conf/envs.config").read_text(encoding="utf-8"), "conda")
    config = CONFIG.read_text(encoding="utf-8")
    inside, usual = named(config, "container"), re.search(r"^    container = (\S+)", config, re.M)[1]
    table_rows = software_record.read_table(REPO / "assets/software.tsv")
    env = {r["parameter"]: r["name"] for r in table_rows if r["kind"] == "environment"}
    fixed = {r["parameter"] for r in table_rows if r["kind"] in ("environment", "program", "clone")}
    rows = []
    for path in sorted((REPO / "modules").rglob("*.nf")):
        for name, body in re.findall(r"^process (\w+) *\{(.*?)(?=^process |\Z)", path.read_text(encoding="utf-8"), re.S | re.M):
            own = re.search(r"^\s*conda\s+params\.(\w+)", body, re.M)
            own = given[name].removeprefix("params.") if name in given else own[1] if own else None
            script = body[body.index("script:"):] if "script:" in body else body
            code = "\n".join(ln for ln in script.splitlines() if not ln.strip().startswith(("//", "#")))
            image = re.findall(r"docker run[^\n]*\$\{params\.(\w+)_image\}", code)
            places_used = sorted({p for p in re.findall(r"params\.(\w+)", code) if p in fixed and p != own})
            container = inside.get(name, usual).strip("'").removeprefix(PREFIX).partition("@")[0]
            rows.append((name, env[own] if own else "none", image[0].replace("_", "-") if image else "none", ", ".join(places_used) or "none", container))
    return sorted(rows)


STEPS = REPO / "assets/step_software.tsv"
STEPS_HEAD = """# step_software.tsv
#
# What each step runs with (tools/images.py steps; docs/IMAGES.md). environment: the one of assets/software.tsv it is given today. own_image: the image
# its script starts today. fixed_places: parameters of nextflow.config that name a program, an environment or a repository the script reads
# beside that. image: the row of assets/images.tsv it runs in with -profile images.
"""


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices=("build", "verify", "moved", "recipes", "steps"))
    ap.add_argument("--store", type=Path, help="the folder of podman's storage and of the files for the build")
    ap.add_argument("--only", nargs="+", default=[], metavar="NAME")
    ap.add_argument("--config", type=Path, help="with moved: the file the digests of this computer go into")
    a = ap.parse_args(argv)
    if a.what == "recipes":
        recipes()
        return 0
    if a.what == "steps":
        software_record.write_tsv(STEPS, ("step", "environment", "own_image", "fixed_places", "image"), steps(), STEPS_HEAD)
        return 0
    if not a.store:
        raise ImageError("--store is needed")
    store, every = Store(a.store), table()
    rows = [r for r in every if not a.only or r["name"] in a.only]
    if a.what == "verify":
        return 1 if verify(rows, store) else 0
    if a.what == "moved":
        for row in rows:
            found, digest = store.seen(f"{PREFIX}{row['name']}:1")
            if found != row["id"]:
                raise ImageError(f"{row['name']} has the id {found[:19]} here and {row['id'][:19]} in the table: it is another image")
            row["digest"] = digest
        if a.config:
            a.config.write_text(digests_alone(CONFIG.read_text(encoding="utf-8"), every), encoding="utf-8")
        else:
            write_back(every)
        print(f"{len(rows)} images are those of the table; their digests here are written down")
        return 0
    for row in rows:
        build([row], store)
        write_back(every)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ImageError, software_record.SoftwareError, OSError) as exc:
        sys.exit(f"ERROR: {exc}")
