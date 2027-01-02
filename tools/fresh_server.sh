#!/usr/bin/env bash
# fresh_server.sh WORD --place FOLDER [...] : the pipeline on a Linux server that has never seen it (docs/IMAGES.md, "On another computer").
#
# It rents nothing, fetches no read and no reference file, and holds no key, no name of a project and no price. What has to lie on the server
# already, all on one disk, mounted so that every step sees it under FOLDER (not under /goast and not under /home: the images hold files there):
#
#   FOLDER/refs genomes t2t software     the files of assets/reference_files.tsv      (bin/check_places.py copy makes these folders)
#   FOLDER/panel, panel/normals          the files of the panel's own table, and the table itself as FOLDER/panel_files.tsv
#   FOLDER/images_saved                  the saved images with SHA256SUMS
#   FOLDER/samples/NAME                  the sequencer's files of a sample, NAME without any number of the laboratory
#   FOLDER/sheet.csv                     the sample sheet, its minknow_bam being FOLDER/samples/NAME
#   FOLDER/reference_run                 the output folder to compare with, its sample called NAME as well
#
# WORD
#   look      is this computer fit: processor, memory, disk. Changes nothing
#   install   podman, Java and Nextflow in the versions named below. As root, on Rocky Linux 9
#   fetch     the repository from git, at --commit (default: develop/v0.3 as it is), into FOLDER/pipeline
#   images    checks the sums of the saved images, loads them into FOLDER/refs/images/storage and writes this computer's digests down
#   files     bin/check_places.py with both tables and every checksum
#   run       the samples of FOLDER/sheet.csv into FOLDER/out; called again it goes on where it stopped. --processors N, --memory GB
#   compare   FOLDER/out with FOLDER/reference_run, by tools/compare_runs.py; the whole list goes to FOLDER/compared.tsv
#   all       look, fetch, images, files, run, compare, and stops at the first that fails. install comes before it, once, as root
set -euo pipefail

# The versions gandalf has. Rocky keeps the packages of a closed release in its vault.
PACKAGES=(podman-5.4.0-12.el9_6 crun-1.21-1.el9_6 conmon-2.1.12-1.el9 netavark-1.14.1-1.el9_6 aardvark-dns-1.14.0-1.el9 java-21-openjdk-headless-21.0.8.0.9-1.el9 zstd-1.5.5-1.el9 git python3 which)
VAULT=https://dl.rockylinux.org/vault/rocky/9.6
KEY=/etc/pki/rpm-gpg/RPM-GPG-KEY-Rocky-9          # the packages are signed with it; it comes with the system
NEXTFLOW=25.10.0
NEXTFLOW_SUM=e8f4f6234a54cfdf2f35a87a29176cb19b0a1e273174e627f9962bfc7f31a392
ORIGIN=https://github.com/patkarlab/leukemia_awgs.git

word=${1:-}; [ $# -gt 0 ] && shift
place="" commit=develop/v0.3 processors=$(nproc) memory=$(awk '/MemTotal/{print int($2 / 1048576 * 0.9)}' /proc/meminfo) least_free=100
[ "$processors" -gt 48 ] && processors=48
while [ $# -gt 0 ]; do
    case "$1" in
        --place) place=$2 ;; --commit) commit=$2 ;; --processors) processors=$2 ;; --memory) memory=$2 ;; --least-free) least_free=$2 ;;
        *) echo "ERROR: $1 is not known" >&2; exit 2 ;;
    esac; shift 2
done
stop() { echo "ERROR: $*" >&2; exit 1; }
case "$word" in look|install|fetch|images|files|run|compare|all) ;; *) sed -n '2,/^set /p' "$0" | sed 's/^# \{0,1\}//;$d'; exit 2 ;; esac
[ -n "$place" ] && [ -d "$place" ] || stop "--place FOLDER is needed, and the folder has to be there"
place=$(cd "$place" && pwd -P); P=$place/pipeline; STORE=$place/refs/images
case "$place/" in /home/*) stop "FOLDER lies under /home, where the images hold files of their own" ;; esac
ROOTS=(root_references=$place/refs root_genomes=$place/genomes root_t2t=$place/t2t root_panel=$place/panel root_normals=$place/panel/normals root_software=$place/software)
free() { df -BG --output=avail "$place" | tail -1 | tr -dc 0-9; }

look() {
    local bad=0
    [ "$(uname -m)" = x86_64 ] || { echo "not an x86-64 processor: the programs in the images do not run here"; bad=1; }
    grep -qw avx2 /proc/cpuinfo || { echo "the processor has no AVX2"; bad=1; }
    echo "processor: $(grep -m1 'model name' /proc/cpuinfo | cut -d: -f2-), $(nproc) threads, AVX-512: $(grep -qw avx512f /proc/cpuinfo && echo yes || echo no)"
    echo "memory: $(awk '/MemTotal/{print int($2 / 1048576)}' /proc/meminfo) GB; free on the disk of FOLDER: $(free) GB"
    [ "$(id -u)" = 0 ] || grep -q "^$(id -un):" /etc/subuid || { echo "this user has no range in /etc/subuid, which podman needs (usermod --add-subuids)"; bad=1; }
    return $bad
}

install() {
    [ "$(id -u)" = 0 ] || stop "install is for root"
    command -v dnf > /dev/null && [ -s "$KEY" ] || stop "this is no Rocky Linux 9; elsewhere take podman 5, Java 21 and Nextflow $NEXTFLOW by hand"
    dnf -y --repofrompath "vault_base,$VAULT/BaseOS/x86_64/os" --repofrompath "vault_app,$VAULT/AppStream/x86_64/os" \
        --setopt=vault_base.gpgcheck=1 --setopt=vault_base.gpgkey="file://$KEY" \
        --setopt=vault_app.gpgcheck=1 --setopt=vault_app.gpgkey="file://$KEY" --allowerasing install "${PACKAGES[@]}"
    local t; t=$(mktemp)
    curl -sS -fL -o "$t" "https://www.nextflow.io/releases/v$NEXTFLOW/nextflow-$NEXTFLOW-dist"
    echo "$NEXTFLOW_SUM  $t" | sha256sum -c --quiet || stop "Nextflow is not the file that was tried"
    command install -m 755 "$t" /usr/local/bin/nextflow; rm -f "$t"
    podman --version; java -version 2>&1 | head -1; nextflow -version | grep version
}

fetch() {
    if [ -d "$P/.git" ]; then git -C "$P" fetch -q origin; else git clone -q "$ORIGIN" "$P"; fi
    git -C "$P" checkout -q "$(git -C "$P" rev-parse --verify -q "origin/$commit" || echo "$commit")"
    echo "pipeline: $(git -C "$P" log -1 --format='%H, %s')"
}

images() {
    (cd "$place/images_saved" && sha256sum -c --quiet SHA256SUMS) || stop "a saved image is not as SHA256SUMS says"
    mkdir -p "$STORE/storage" "$STORE/tmp"; export TMPDIR=$STORE/tmp
    local f n
    while read -r _ f; do
        n=${f%.tar.zst}
        podman --root "$STORE/storage" image exists "localhost/leukemia_awgs/$n:1" && continue
        zstd -dc "$place/images_saved/$f" | podman --root "$STORE/storage" --storage-opt ignore_chown_errors=true load -q
    done < "$place/images_saved/SHA256SUMS"
    python3 "$P/tools/images.py" moved --store "$STORE" --config "$place/images.config"       # the repository stays as its commit has it
}

files() {
    local t r roots=()
    for r in "${ROOTS[@]}"; do roots+=(--root "$r"); done
    for t in "$P/assets/reference_files.tsv" "$place/panel_files.tsv"; do
        python3 "$P/bin/check_places.py" check --sums --table "$t" "${roots[@]}"
    done
}

run() {
    command -v nextflow > /dev/null || stop "Nextflow is not here: install first"
    mkdir -p "$place/logs"; local n pid code; n=$(find "$place/logs" -name 'stdout.*.log' | wc -l)
    # podman on a system with SELinux: without this a step may not read the folders it is given
    export CONTAINERS_CONF_OVERRIDE=$place/logs/containers.conf; printf '[containers]\nlabel = false\n' > "$CONTAINERS_CONF_OVERRIDE"
    # two places lie inside the images, where gandalf has them; the kept answers of the outside services are used, and there are none on a new server
    python3 - "$place" "${ROOTS[@]}" > "$place/places.json" <<'PY'
import json, sys
place, roots = sys.argv[1], dict(r.split("=", 1) for r in sys.argv[2:])
print(json.dumps({"root_mount": place, **roots, "root_work": place, "skip_variantvalidator": True, "variant_services_offline": True,
                  "sparsh_multiome_rscript": "/goast/leukemia_awgs_refs/envs/multiome_classifiers_r/bin/Rscript",
                  "ichorcna_run_script": "/goast/hemat_data/programs/ichorCNA-0.4.0/scripts/runIchorCNA.R"}, indent=2))
PY
    cat > "$place/run.config" <<CFG
params { max_cpus = $processors; max_memory = '${memory}.GB' }
executor { cpus = $processors; memory = '${memory}.GB' }
process {
    withName: REALIGN_T2T  { publishDir = [ path: { "\${params.outdir}/t2t/bams" },  mode: 'link', pattern: '*.{t2t.bam,t2t.bam.bai}' ] }
    withName: REALIGN_HG38 { publishDir = [ path: { "\${params.outdir}/hg38/bams" }, mode: 'link', pattern: '*.{hg38.bam,hg38.bam.bai}' ] }
}
trace { raw = true; fields = 'task_id,hash,process,name,status,exit,submit,start,complete,duration,realtime,cpus,memory,%cpu,peak_rss,rchar,wchar,read_bytes,write_bytes' }
CFG
    (cd "$place" && exec env NXF_OFFLINE=true nextflow -log "$place/logs/nextflow.$n.log" run "$P/main.nf" -profile gandalf,images --image_processors "0-$((processors - 1))" \
        -params-file "$place/places.json" -c "$place/images.config" -c "$place/run.config" --sample_sheet "$place/sheet.csv" --outdir "$place/out" -w "$place/work" \
        -ansi-log false -with-trace "$place/logs/trace.$n.txt" --skip_report --sparsh --sparsh_multiome -resume) > "$place/logs/stdout.$n.log" 2>&1 &
    pid=$!; echo "started; $place/logs/stdout.$n.log"
    while kill -0 "$pid" 2> /dev/null; do
        printf '%s\t%s\t%s\t%s\n' "$(date '+%F %T')" "$(free)" "$(cut -d' ' -f1 /proc/loadavg)" "$(awk '/MemTotal/{t=$2} /MemAvailable/{print int((t - $2) / 1048576)}' /proc/meminfo)" >> "$place/logs/use.tsv"
        [ "$(free)" -ge "$least_free" ] || { echo "less than $least_free GB free: the run is stopped"; kill "$pid"; break; }
        sleep 20
    done
    code=0; wait "$pid" || code=$?
    echo "the run ended with $code"; return $code
}

compare() {
    local image names=(); [ -s "$place/rename.tsv" ] && names=(--rename "$place/rename.tsv"); image=$(grep -o 'localhost/leukemia_awgs/awgs_sv@sha256:[0-9a-f]*' "$place/images.config" | head -1)
    podman --root "$STORE/storage" run --rm --pull=never --user 0:0 --security-opt label=disable --cgroups=disabled -v "$place:$place" "$image" \
        python "$P/tools/compare_runs.py" "$place/reference_run" "$place/out" --threads "$processors" --table "$place/compared.tsv" "${names[@]}"
}

if [ "$word" = all ]; then for w in look fetch images files run compare; do echo "== $w"; $w; done; else $word; fi
