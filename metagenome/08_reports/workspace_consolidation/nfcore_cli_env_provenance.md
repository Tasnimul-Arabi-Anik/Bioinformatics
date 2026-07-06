# nf-core CLI Environment Provenance

Generated: `2026-07-01`

## Purpose

This environment provides the optional `nf-core` CLI for pipeline listing, linting, launch-file inspection, and reviewer-facing route checks. It is not a biological-analysis database and it does not replace the workspace wrappers, which still run pinned nf-core pipelines through Nextflow and Docker.

## Install Location

```text
04_workflows/nfcore_cli_env
```

Environment export:

```text
04_workflows/nfcore_cli_env_environment.yml
```

## Install Command

```bash
CONDA_PKGS_DIRS=04_workflows/conda_pkgs mamba create -y -p 04_workflows/nfcore_cli_env -c conda-forge -c bioconda nf-core=4.0.2 python=3.12 nextflow=25.04.8
```

## Key Packages

| Package | Version | Source | Build | SHA256 |
| --- | --- | --- | --- | --- |
| `nf-core` | `4.0.2` | `bioconda` | `pyhdfd78af_1` | `a62019fbb74ba3bcb39ef037fb47b2e00a5bc1293b577468f1102137175e44cc` |
| `nextflow` | `25.04.8` | `bioconda` | `h2a3209d_0` | `8a170f3274088c745ae2032e142aec4c2566b43916c0c13cca8e7785a5393d12` |
| `python` | `3.12.13` | `conda-forge` | `hd63d673_0_cpython` | `a44655c1c3e1d43ed8704890a91e12afd68130414ea2c0872e154e5633a13d7e` |

## Verification

```bash
04_workflows/nfcore_cli_env/bin/nf-core --version
JAVA_HOME=$PWD/04_workflows/nfcore_cli_env PATH=$PWD/04_workflows/nfcore_cli_env/bin:$PATH 04_workflows/nfcore_cli_env/bin/nextflow -version
```

Observed:

```text
nf-core/tools version 4.0.2
nf-core, version 4.0.2
Nextflow version 25.04.8 build 5956
```

## Disk Impact

At installation time:

```text
04_workflows/nfcore_cli_env: 1.3G
04_workflows/conda_pkgs: 3.2G shared Conda package cache
```

This does not add metagenomic reference databases. It is small compared with the 500 GB workspace cap and supports reproducible tool readiness checks.

## Usage Notes

Use the direct CLI path unless you intentionally activate the environment:

```bash
04_workflows/nfcore_cli_env/bin/nf-core --version
```

The environment-bundled `nextflow` can be affected by an inherited base Conda `JAVA_HOME`. If it is used directly, set `JAVA_HOME` and `PATH` to the environment first as shown in the verification command. The normal analysis wrappers already select the workspace-pinned Nextflow runtime and Java 21 path, so they should remain the preferred execution path.
