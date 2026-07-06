#!/usr/bin/env bash
set -euo pipefail

usage() {
    cat <<'USAGE'
Usage:
  bash 09_scripts/validate_nfcore_examples.sh [--plan]
  bash 09_scripts/validate_nfcore_examples.sh --run taxprofiler [--resume]
  bash 09_scripts/validate_nfcore_examples.sh --run funcscan [--resume]
  bash 09_scripts/validate_nfcore_examples.sh --run ampliseq [--resume]
  bash 09_scripts/validate_nfcore_examples.sh --run mag [--resume]
  bash 09_scripts/validate_nfcore_examples.sh --run all [--resume]
  bash 09_scripts/validate_nfcore_examples.sh --run all --parallel --jobs 2
  bash 09_scripts/validate_nfcore_examples.sh --run all --compatibility

Runs operationally pinned official nf-core test profiles with Docker and records commands,
logs, provenance, output assertions, and resume behavior. Default mode is --plan.
Use --parallel with a modest --jobs value for controlled concurrent validation.
Use --compatibility only for documented bounded tests when a candidate release is
blocked by upstream plugin packaging or live test-resource problems.
USAGE
}

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
VERSIONS_FILE="$ROOT_DIR/05_configs/pipeline_versions.env"
COMPAT_VERSIONS_FILE="$ROOT_DIR/05_configs/validation_compatibility_versions.env"
CONFIG="$ROOT_DIR/05_configs/local_docker.config"
RESULT_BASE="$ROOT_DIR/07_results/_validation"
LOG_DIR="$ROOT_DIR/10_logs/validation"
REPORT_DIR="$ROOT_DIR/08_reports/validation"
RUN_BASE="$ROOT_DIR/06_runs/_validation"
NXF_HOME_DEFAULT="$ROOT_DIR/04_workflows/nextflow_home"
MAX_WORKSPACE_GB="${METAGENOME_MAX_WORKSPACE_GB:-500}"
USER_NXF_VER="${NXF_VER:-}"
MODE="plan"
RUN_TARGET=""
RESUME_REQUESTED=false
PARALLEL=false
JOBS=2
COMPATIBILITY=false

# Avoid interactive network prompts. We do not add custom retry loops.
export GIT_TERMINAL_PROMPT=0
export NXF_ANSI_LOG=false

select_java_runtime() {
    if [[ -x /usr/lib/jvm/java-21-openjdk-amd64/bin/java ]]; then
        export JAVA_HOME=/usr/lib/jvm/java-21-openjdk-amd64
        export PATH="$JAVA_HOME/bin:$PATH"
    elif [[ -x /usr/lib/jvm/java-17-openjdk-amd64/bin/java ]]; then
        export JAVA_HOME=/usr/lib/jvm/java-17-openjdk-amd64
        export PATH="$JAVA_HOME/bin:$PATH"
    fi
}

select_java_runtime

if [[ ! -f "$VERSIONS_FILE" ]]; then
    echo "ERROR: Missing operational version file: $VERSIONS_FILE" >&2
    exit 1
fi
# shellcheck disable=SC1090
. "$VERSIONS_FILE"
if [[ -f "$COMPAT_VERSIONS_FILE" ]]; then
    # shellcheck disable=SC1090
    . "$COMPAT_VERSIONS_FILE"
fi

PIPELINE_ORDER=(taxprofiler funcscan ampliseq mag)

pipeline_version() {
    if [[ "$COMPATIBILITY" == true ]]; then
        case "$1" in
            taxprofiler) printf '%s\n' "${TAXPROFILER_COMPAT_VERSION:-$TAXPROFILER_VERSION}" ;;
            mag) printf '%s\n' "${MAG_COMPAT_VERSION:-$MAG_VERSION}" ;;
            ampliseq) printf '%s\n' "${AMPLISEQ_COMPAT_VERSION:-$AMPLISEQ_VERSION}" ;;
            funcscan) printf '%s\n' "${FUNCSCAN_COMPAT_VERSION:-$FUNCSCAN_VERSION}" ;;
            *) return 1 ;;
        esac
    else
        case "$1" in
            taxprofiler) printf '%s\n' "$TAXPROFILER_VERSION" ;;
            mag) printf '%s\n' "$MAG_VERSION" ;;
            ampliseq) printf '%s\n' "$AMPLISEQ_VERSION" ;;
            funcscan) printf '%s\n' "$FUNCSCAN_VERSION" ;;
            *) return 1 ;;
        esac
    fi
}

pipeline_profile() {
    if [[ "$COMPATIBILITY" == true && "$1" == "funcscan" ]]; then
        printf '%s\n' "test_minimal,docker"
        return 0
    fi
    case "$1" in
        taxprofiler) printf '%s\n' "test_minimal,docker" ;;
        mag|ampliseq|funcscan) printf '%s\n' "test,docker" ;;
        *) return 1 ;;
    esac
}

pipeline_repo() {
    printf 'https://github.com/nf-core/%s.git\n' "$1"
}

now_utc() {
    date -u +%Y-%m-%dT%H:%M:%SZ
}

workspace_gb() {
    du -s -BG "$ROOT_DIR" | awk '{ gsub(/G/, "", $1); print $1 }'
}

free_disk_gb() {
    df -BG --output=avail "$ROOT_DIR" | tail -n 1 | tr -dc '0-9'
}

size_human() {
    du -sh "$ROOT_DIR" | awk '{print $1}'
}

write_headers() {
    mkdir -p "$REPORT_DIR" "$LOG_DIR" "$RESULT_BASE" "$RUN_BASE" "$ROOT_DIR/work" "$NXF_HOME_DEFAULT"
    if [[ ! -f "$REPORT_DIR/validation_summary.tsv" ]]; then
        printf 'pipeline\tversion\tprofile\tstart_time\tend_time\texit_code\tvalidation_status\toutput_assertion\tresume_status\tresult_directory\tlog_path\tworkspace_size_before\tworkspace_size_after\tnotes\n' > "$REPORT_DIR/validation_summary.tsv"
    fi
    if [[ ! -f "$REPORT_DIR/provenance.tsv" ]]; then
        printf 'pipeline\tversion\tprofile\tretrieval_time\tpipeline_repo\tpipeline_revision\ttest_datasets_repo\ttest_datasets_default_branch\ttest_datasets_commit\tinput_sources\tnextflow_version\tjava_version\tdocker_version\tdocker_system_df_path\tcontainer_inventory_path\tcommand\n' > "$REPORT_DIR/provenance.tsv"
    fi
    if [[ ! -f "$REPORT_DIR/validation_summary.md" ]]; then
        printf '# nf-core Validation Summary\n\n| Pipeline | Version | Profile | Status | Output assertion | Resume | Result directory | Log | Notes |\n|---|---:|---|---|---|---|---|---|---|\n' > "$REPORT_DIR/validation_summary.md"
    fi
}

require_writable_dir() {
    local dir="$1"
    mkdir -p "$dir"
    local test_file="$dir/.write_test.$$"
    if ! : > "$test_file"; then
        echo "ERROR: Directory is not writable: $dir" >&2
        exit 1
    fi
    rm -f "$test_file"
}

safety_checks() {
    local target="$1"
    command -v nextflow >/dev/null 2>&1 || { echo "ERROR: nextflow not found" >&2; exit 1; }
    command -v docker >/dev/null 2>&1 || { echo "ERROR: docker not found" >&2; exit 1; }
    command -v python3 >/dev/null 2>&1 || { echo "ERROR: python3 not found" >&2; exit 1; }
    timeout 20 docker info >/dev/null 2>&1 || { echo "ERROR: Docker daemon is not reachable" >&2; exit 1; }
    timeout 20 nextflow -version >/dev/null 2>&1 || { echo "ERROR: Nextflow is not usable" >&2; exit 1; }

    export NXF_HOME="${NXF_HOME:-$NXF_HOME_DEFAULT}"
    require_writable_dir "$NXF_HOME"
    require_writable_dir "$RESULT_BASE"
    require_writable_dir "$LOG_DIR"
    require_writable_dir "$REPORT_DIR"
    require_writable_dir "$RUN_BASE"
    require_writable_dir "$ROOT_DIR/work"

    local used_gb free_gb
    used_gb="$(workspace_gb)"
    free_gb="$(free_disk_gb)"
    if [[ "$used_gb" =~ ^[0-9]+$ ]] && (( used_gb >= MAX_WORKSPACE_GB )); then
        echo "ERROR: Workspace is ${used_gb} GB, at or above ${MAX_WORKSPACE_GB} GB cap" >&2
        exit 1
    fi
    if [[ "$target" == "all" ]] && [[ "$free_gb" =~ ^[0-9]+$ ]] && (( free_gb < 50 )); then
        echo "ERROR: --run all requires at least 50 GB free disk; only ${free_gb} GB available" >&2
        exit 1
    fi

    docker system df > "$LOG_DIR/docker_system_df_$(date +%Y%m%d_%H%M%S).txt" 2>&1 || true
}

command_for_pipeline() {
    local pipeline="$1"
    local version="$2"
    local profile="$3"
    local outdir="$4"
    # shellcheck disable=SC2178 # Bash nameref intentionally points to an array variable.
    local -n cmd_ref="$5"

    cmd_ref=(nextflow run "nf-core/$pipeline" -r "$version" -profile "$profile" -c "$CONFIG" --outdir "$outdir" -resume)
    if [[ "$pipeline" == "taxprofiler" ]]; then
        cmd_ref+=(--run_kraken2)
    fi
    if [[ "$COMPATIBILITY" == true && "$pipeline" == "funcscan" ]]; then
        cmd_ref+=(
            --run_arg_screening true
            --arg_skip_fargene false
            --arg_skip_deeparg true
            --arg_skip_rgi true
            --arg_skip_amrfinderplus true
            --arg_skip_abricate true
            --arg_skip_argnorm true
            --run_amp_screening false
            --run_bgc_screening false
        )
    fi
    if [[ "$COMPATIBILITY" == true && "$pipeline" == "mag" ]]; then
        cmd_ref+=(--skip_maxbin2 true)
    fi
}

print_command() {
    # shellcheck disable=SC2178 # Bash nameref intentionally points to an array variable.
    local -n cmd_ref="$1"
    printf '%q ' "${cmd_ref[@]}"
    printf '\n'
}

resolve_git_ref() {
    local repo="$1"
    local ref="$2"
    local output=""
    output="$(timeout 30 git ls-remote "$repo" "$ref^{}" "$ref" 2>/dev/null || true)"
    if [[ -z "$output" ]]; then
        printf 'unavailable'
        return 0
    fi
    awk 'END {print $1}' <<< "$output"
}

resolve_test_datasets() {
    local symref default_branch commit
    symref="$(timeout 30 git ls-remote --symref https://github.com/nf-core/test-datasets.git HEAD 2>/dev/null || true)"
    default_branch="$(awk '/^ref:/ { sub("refs/heads/", "", $2); print $2; exit }' <<< "$symref")"
    commit="$(awk '$2 == "HEAD" && $1 ~ /^[0-9a-f]{40}$/ { print $1; exit }' <<< "$symref")"
    [[ -n "$default_branch" ]] || default_branch="unavailable"
    [[ -n "$commit" ]] || commit="unavailable"
    printf '%s\t%s\n' "$default_branch" "$commit"
}

input_sources_for_pipeline() {
    local pipeline="$1"
    local branch="$2"
    local base="https://raw.githubusercontent.com/nf-core/test-datasets/${branch}"
    case "$pipeline" in
        taxprofiler)
            printf '%s' "$base/taxprofiler/samplesheet.csv;$base/taxprofiler/database_v2.1.csv"
            ;;
        mag|ampliseq|funcscan)
            printf 'official pinned nf-core/%s test profile inputs; inspect cached release under 04_workflows/nextflow_home after fetch' "$pipeline"
            ;;
        *) printf 'unknown' ;;
    esac
}

classify_failure() {
    local log="$1"
    if grep -Eiq 'network|connection timed out|temporary failure|could not resolve|unknownhost|failed to pull|toomanyrequests|429|403|SSLHandshake|Connection refused|No such image|docker pull|Plugin nf-schema.*does not exist|compiled by a more recent version of the Java Runtime|class file version|requires Nextflow version' "$log"; then
        printf 'BLOCKED'
    else
        printf 'FAIL'
    fi
}

json_value() {
    local json_file="$1" field="$2"
    python3 - "$json_file" "$field" <<'PYJSON'
import json
import sys
from pathlib import Path
path = Path(sys.argv[1])
field = sys.argv[2]
try:
    print(json.loads(path.read_text()).get(field, ""))
except Exception:
    sys.exit(1)
PYJSON
}

write_manual_json() {
    local pipeline="$1" version="$2" status="$3" result_dir="$4" output_json="$5" note="$6"
    python3 - "$pipeline" "$version" "$status" "$result_dir" "$output_json" "$note" <<'PY'
import json
import sys
from pathlib import Path
pipeline, version, status, result_dir, output_json, note = sys.argv[1:]
payload = {
    "pipeline": pipeline,
    "version": version,
    "result_directory": result_dir,
    "status": status,
    "output_assertion": status,
    "issues": [note] if note else [],
    "biological_outputs": [],
    "pipeline_info_files": [],
}
Path(output_json).parent.mkdir(parents=True, exist_ok=True)
Path(output_json).write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")
print(json.dumps(payload, indent=2, sort_keys=True))
PY
}

append_summary() {
    local pipeline="$1" version="$2" profile="$3" start_time="$4" end_time="$5" exit_code="$6" status="$7" assertion="$8" resume_status="$9" result_dir="${10}" log_path="${11}" before="${12}" after="${13}" notes="${14}"
    printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\n' \
        "$pipeline" "$version" "$profile" "$start_time" "$end_time" "$exit_code" "$status" "$assertion" "$resume_status" "$result_dir" "$log_path" "$before" "$after" "$notes" >> "$REPORT_DIR/validation_summary.tsv"
    # shellcheck disable=SC2016 # Markdown backticks are literal table formatting, not shell expansion.
    printf '| %s | %s | %s | %s | %s | %s | `%s` | `%s` | %s |\n' \
        "$pipeline" "$version" "$profile" "$status" "$assertion" "$resume_status" "$result_dir" "$log_path" "$notes" >> "$REPORT_DIR/validation_summary.md"
}

append_provenance() {
    local pipeline="$1" version="$2" profile="$3" command_text="$4" docker_df_path="$5" container_inventory="$6"
    local repo revision datasets_branch datasets_commit input_sources nf_ver java_ver docker_ver retrieval
    repo="$(pipeline_repo "$pipeline")"
    revision="$(resolve_git_ref "$repo" "refs/tags/$version")"
    read -r datasets_branch datasets_commit < <(resolve_test_datasets)
    input_sources="$(input_sources_for_pipeline "$pipeline" "$datasets_branch")"
    nf_ver="$(nextflow -version 2>&1 | tr '\n' ' ' | sed 's/[[:space:]][[:space:]]*/ /g')"
    java_ver="$(java -version 2>&1 | head -n 1 | sed 's/\t/ /g')"
    docker_ver="$(docker --version 2>&1 | sed 's/\t/ /g')"
    retrieval="$(now_utc)"
    printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\n' \
        "$pipeline" "$version" "$profile" "$retrieval" "$repo" "$revision" "https://github.com/nf-core/test-datasets" "$datasets_branch" "$datasets_commit" "$input_sources" "$nf_ver" "$java_ver" "$docker_ver" "$docker_df_path" "$container_inventory" "$command_text" >> "$REPORT_DIR/provenance.tsv"
}

run_nextflow_command() {
    local log="$1"
    local launch_dir="$2"
    shift 2
    local -a cmd=("$@")
    mkdir -p "$launch_dir"
    set +e
    (cd "$launch_dir" && "${cmd[@]}") 2>&1 | tee -a "$log"
    local exit_code=${PIPESTATUS[0]}
    set -e
    return "$exit_code"
}

check_resume_log() {
    local log="$1"
    if grep -Eiq 'cached:[[:space:]]*[1-9]|\bcached\b' "$log"; then
        printf 'PASS'
    else
        printf 'FAIL_NO_CACHED_TASKS_DETECTED'
    fi
}

run_one_pipeline() {
    local pipeline="$1"
    local version profile outdir launch_dir start_time end_time before after timestamp prefix wrapper_log nf_log trace_file json_file command_text docker_df_path container_inventory suffix
    version="$(pipeline_version "$pipeline")"
    profile="$(pipeline_profile "$pipeline")"
    suffix=""
    if [[ "$COMPATIBILITY" == true ]]; then
        suffix="-compat"
    fi
    outdir="$RESULT_BASE/${pipeline}-${version}${suffix}"
    launch_dir="$RUN_BASE/${pipeline}-${version}${suffix}"
    timestamp="$(date +%Y%m%d_%H%M%S)"
    prefix="validation_${pipeline}_${version}${suffix}_${timestamp}"
    wrapper_log="$LOG_DIR/${prefix}.wrapper.log"
    nf_log="$LOG_DIR/${prefix}.nextflow.log"
    trace_file="$ROOT_DIR/10_logs/${prefix}.trace.txt"
    json_file="$REPORT_DIR/${pipeline}-${version}${suffix}.json"
    docker_df_path="$LOG_DIR/${prefix}.docker_system_df.txt"
    container_inventory="$LOG_DIR/${prefix}.docker_images.tsv"

    mkdir -p "$outdir" "$launch_dir" "$LOG_DIR" "$REPORT_DIR"
    docker system df > "$docker_df_path" 2>&1 || true

    local -a cmd
    command_for_pipeline "$pipeline" "$version" "$profile" "$outdir" cmd
    cmd=(nextflow -log "$nf_log" "${cmd[@]:1}")
    export METAGENOME_WORKSPACE="$ROOT_DIR"
    export METAGENOME_NF_LOG_PREFIX="$prefix"
    export NXF_HOME="${NXF_HOME:-$NXF_HOME_DEFAULT}"

    command_text="$(print_command cmd)"
    append_provenance "$pipeline" "$version" "$profile" "$command_text" "$docker_df_path" "$container_inventory"

    start_time="$(now_utc)"
    before="$(size_human)"
    {
        echo "Pipeline: $pipeline"
        echo "Version: $version"
        echo "Profile: $profile"
        echo "Start: $start_time"
        echo "Workspace before: $before"
        echo "NXF_HOME: $NXF_HOME"
        echo "Result directory: $outdir"
        echo "Launch directory: $launch_dir"
        echo "Command: cd $launch_dir && $command_text"
        echo "Resume requested: $RESUME_REQUESTED"
        echo "Compatibility mode: $COMPATIBILITY"
        echo
    } | tee "$wrapper_log"

    local exit_code validation_status assertion_status resume_status notes assertion_rc
    if run_nextflow_command "$wrapper_log" "$launch_dir" "${cmd[@]}"; then
        exit_code=0
        set +e
        python3 "$ROOT_DIR/09_scripts/check_validation_outputs.py" \
            --pipeline "$pipeline" \
            --version "$version" \
            --result-dir "$outdir" \
            --trace-file "$trace_file" \
            --log-file "$wrapper_log" \
            --json-output "$json_file" | tee -a "$wrapper_log"
        assertion_rc=${PIPESTATUS[0]}
        set -e
        assertion_status="$(json_value "$json_file" output_assertion || printf 'FAIL')"
        validation_status="$(json_value "$json_file" status || printf 'FAIL')"
        if [[ "$validation_status" == "PASS" ]]; then
            notes="initial run passed output assertions and trace checks"
        elif [[ "$assertion_status" == "PASS" ]]; then
            notes="pipeline produced expected outputs, but validation failed trace or execution checks"
        else
            notes="output assertion failed with exit code ${assertion_rc}"
        fi
    else
        exit_code=$?
        validation_status="$(classify_failure "$wrapper_log")"
        assertion_status="$validation_status"
        notes="nextflow exited ${exit_code}"
        write_manual_json "$pipeline" "$version" "$validation_status" "$outdir" "$json_file" "$notes" | tee -a "$wrapper_log" || true
    fi

    resume_status="NOT_RUN"
    if [[ "$validation_status" == "PASS" ]]; then
        local resume_prefix resume_log resume_nf_log resume_trace resume_exit resume_assertion_rc
        resume_prefix="validation_${pipeline}_${version}${suffix}_${timestamp}_resume"
        resume_log="$LOG_DIR/${resume_prefix}.wrapper.log"
        resume_nf_log="$LOG_DIR/${resume_prefix}.nextflow.log"
        resume_trace="$ROOT_DIR/10_logs/${resume_prefix}.trace.txt"
        export METAGENOME_NF_LOG_PREFIX="$resume_prefix"
        local -a resume_cmd
        command_for_pipeline "$pipeline" "$version" "$profile" "$outdir" resume_cmd
        resume_cmd=(nextflow -log "$resume_nf_log" "${resume_cmd[@]:1}")
        {
            echo "Resume validation for $pipeline $version"
            printf 'Command:'
            printf ' %q' "${resume_cmd[@]}"
            printf '\n'
        } | tee "$resume_log"
        if run_nextflow_command "$resume_log" "$launch_dir" "${resume_cmd[@]}"; then
            resume_status="$(check_resume_log "$resume_log")"
            if [[ "$resume_status" != "PASS" ]]; then
                validation_status="FAIL"
                notes="resume rerun completed but cached tasks were not detected"
            else
                set +e
                python3 "$ROOT_DIR/09_scripts/check_validation_outputs.py" \
                    --pipeline "$pipeline" \
                    --version "$version" \
                    --result-dir "$outdir" \
                    --trace-file "$trace_file" \
                    --trace-file "$resume_trace" \
                    --log-file "$wrapper_log" \
                    --log-file "$resume_log" \
                    --json-output "$json_file" | tee -a "$resume_log" >/dev/null
                resume_assertion_rc=${PIPESTATUS[0]}
                set -e
                assertion_status="$(json_value "$json_file" output_assertion || printf 'FAIL')"
                validation_status="$(json_value "$json_file" status || printf 'FAIL')"
                if [[ "$resume_assertion_rc" -ne 0 ]]; then
                    notes="resume rerun completed, but validation checks did not fully pass"
                fi
            fi
        else
            resume_exit=$?
            resume_status="FAIL_EXIT_${resume_exit}"
            validation_status="FAIL"
            notes="resume rerun failed"
        fi
    fi

    docker images --format '{{.Repository}}:{{.Tag}}\t{{.ID}}\t{{.Digest}}\t{{.Size}}' > "$container_inventory" 2>/dev/null || true
    end_time="$(now_utc)"
    after="$(size_human)"
    append_summary "$pipeline" "$version" "$profile" "$start_time" "$end_time" "$exit_code" "$validation_status" "$assertion_status" "$resume_status" "$outdir" "$wrapper_log" "$before" "$after" "$notes"

    echo "[$pipeline] status=$validation_status assertion=$assertion_status resume=$resume_status log=$wrapper_log"
}

plan() {
    echo "Workspace: $ROOT_DIR"
    echo "Config: $CONFIG"
    echo "NXF_HOME: ${NXF_HOME:-$NXF_HOME_DEFAULT}"
    echo "NXF_VER: ${NXF_VER:-unset}"
    echo "Compatibility: $COMPATIBILITY"
    echo "Parallel: $PARALLEL"
    echo "Jobs: $JOBS"
    echo "Results: $RESULT_BASE"
    echo "Launch directories: $RUN_BASE"
    echo "Logs: $LOG_DIR"
    echo "Reports: $REPORT_DIR"
    if [[ "$COMPATIBILITY" == true ]]; then
        echo "Compatibility-mode commands:"
    else
        echo "Operational pinned commands:"
    fi
    for pipeline in "${PIPELINE_ORDER[@]}"; do
        local version profile outdir suffix
        local -a cmd
        version="$(pipeline_version "$pipeline")"
        profile="$(pipeline_profile "$pipeline")"
        suffix=""
        if [[ "$COMPATIBILITY" == true ]]; then
            suffix="-compat"
        fi
        outdir="$RESULT_BASE/${pipeline}-${version}${suffix}"
        command_for_pipeline "$pipeline" "$version" "$profile" "$outdir" cmd
        printf '  %s: ' "$pipeline"
        print_command cmd
    done
}

while [[ $# -gt 0 ]]; do
    case "$1" in
        --plan)
            MODE="plan"
            shift
            ;;
        --run)
            MODE="run"
            RUN_TARGET="$2"
            shift 2
            ;;
        --resume)
            RESUME_REQUESTED=true
            shift
            ;;
        --parallel)
            PARALLEL=true
            shift
            ;;
        --compatibility)
            COMPATIBILITY=true
            shift
            ;;
        --jobs)
            JOBS="$2"
            shift 2
            ;;
        -h|--help)
            usage
            exit 0
            ;;
        *)
            echo "ERROR: Unknown argument: $1" >&2
            usage >&2
            exit 2
            ;;
    esac
done

if [[ -n "$USER_NXF_VER" ]]; then
    export NXF_VER="$USER_NXF_VER"
elif [[ "$COMPATIBILITY" == true ]]; then
    export NXF_VER="${NEXTFLOW_COMPAT_VERSION:-${NEXTFLOW_VERSION:-25.04.8}}"
else
    export NXF_VER="${NEXTFLOW_VERSION:-25.04.8}"
fi

case "$MODE" in
    plan)
        plan
        exit 0
        ;;
    run)
        ;;
    *)
        echo "ERROR: Invalid mode: $MODE" >&2
        exit 2
        ;;
esac

if [[ -z "$RUN_TARGET" ]]; then
    echo "ERROR: --run requires a pipeline or all" >&2
    exit 2
fi

case "$RUN_TARGET" in
    taxprofiler|funcscan|ampliseq|mag|all) ;;
    *) echo "ERROR: Unknown --run target: $RUN_TARGET" >&2; exit 2 ;;
esac

if ! [[ "$JOBS" =~ ^[0-9]+$ ]] || (( JOBS < 1 )); then
    echo "ERROR: --jobs must be a positive integer" >&2
    exit 2
fi
if (( JOBS > 4 )); then
    echo "ERROR: Refusing --jobs > 4 for validation runs; use a lower value to avoid cache and disk contention" >&2
    exit 2
fi
if [[ "$PARALLEL" == true && "$RUN_TARGET" != "all" ]]; then
    echo "WARNING: --parallel only changes behavior with --run all" >&2
fi

write_headers
safety_checks "$RUN_TARGET"

if [[ "$RUN_TARGET" == "all" ]]; then
    if [[ "$PARALLEL" == true ]]; then
        echo "Running validation in controlled parallel mode with jobs=$JOBS"
        active=0
        pids=()
        for pipeline in "${PIPELINE_ORDER[@]}"; do
            run_one_pipeline "$pipeline" &
            pids+=("$!")
            active=$((active + 1))
            if (( active >= JOBS )); then
                wait -n || true
                active=$((active - 1))
            fi
        done
        for pid in "${pids[@]}"; do
            wait "$pid" || true
        done
    else
        for pipeline in "${PIPELINE_ORDER[@]}"; do
            run_one_pipeline "$pipeline"
        done
    fi
else
    run_one_pipeline "$RUN_TARGET"
fi

printf '\nValidation summary: %s\n' "$REPORT_DIR/validation_summary.tsv"
printf 'Validation report: %s\n' "$REPORT_DIR/validation_summary.md"
