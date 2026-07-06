# Static Lint Environment Provenance

Generated: `2026-07-01`

## Purpose

This environment provides workspace-local ShellCheck for Bash linting during smoke and static checks. It is not a biological-analysis database, does not add pipeline functionality, and does not replace the nf-core/Nextflow/Docker wrappers.

## Install Location

```text
04_workflows/static_lint_env
```

Environment export:

```text
04_workflows/static_lint_env_environment.yml
```

## Install Command

```bash
CONDA_PKGS_DIRS=04_workflows/conda_pkgs mamba create -y -p 04_workflows/static_lint_env --override-channels -c conda-forge shellcheck=0.11.0
```

## Key Package

| Package | Version | Source | Build | License | SHA256 |
| --- | --- | --- | --- | --- | --- |
| `shellcheck` | `0.11.0` | `conda-forge` | `ha770c72_1` | `GPL-3.0-only` | `09335c4ce927c3c47ffbe4f13c18b21cc0bf7b661dba8f7caba699f9e9f26bf3` |

## Verification

```bash
04_workflows/static_lint_env/bin/shellcheck --version
04_workflows/static_lint_env/bin/shellcheck 09_scripts/*.sh smoke_test.sh
```

Observed:

```text
ShellCheck version 0.11.0
ShellCheck completed with exit code 0 after targeted suppressions for intentional Bash nameref and Markdown table formatting in validate_nfcore_examples.sh.
```

## Disk Impact

At installation time:

```text
04_workflows/static_lint_env: 16M
04_workflows/conda_pkgs: shared Conda package cache
```

This is a lightweight static-analysis tool. It does not consume `/mnt/storage/db` space and does not change biological interpretation gates.

## Usage Notes

`smoke_test.sh` and `09_scripts/00_check_system.sh` detect this path automatically when a global `shellcheck` is absent. A different executable can be selected with `METAGENOME_SHELLCHECK=/path/to/shellcheck`.
