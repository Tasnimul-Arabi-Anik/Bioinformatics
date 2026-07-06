#!/usr/bin/env python3
"""Assert paper-reproduction outputs against selected truth sets."""

from __future__ import annotations

import argparse
import csv
import json
import sys
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTDIR = ROOT / "08_reports" / "paper_reproduction"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Assert paper reproduction outputs against truth files.")
    parser.add_argument("--id", required=True, choices=["dada2_mock12", "kozich_mock17", "gohl_mock20"], help="Reproduction ID to assert.")
    parser.add_argument("--result-dir", type=Path, help="Pipeline result directory.")
    parser.add_argument("--truth-dir", type=Path, help="Truth directory.")
    parser.add_argument("--outdir", default=DEFAULT_OUTDIR, type=Path, help="Report output directory.")
    parser.add_argument("--json", action="store_true", help="Print JSON result to stdout.")
    return parser.parse_args()


def read_fasta(path: Path) -> list[tuple[str, str]]:
    records: list[tuple[str, str]] = []
    header = None
    seq: list[str] = []
    with path.open() as handle:
        for line in handle:
            line = line.strip()
            if not line:
                continue
            if line.startswith(">"):
                if header is not None:
                    records.append((header, "".join(seq).upper()))
                header = line[1:]
                seq = []
            else:
                seq.append(line)
    if header is not None:
        records.append((header, "".join(seq).upper()))
    return records


def parse_asv_table(path: Path) -> tuple[int, int, int]:
    rows = list(csv.reader(path.open(), delimiter="\t"))
    if len(rows) < 2:
        return 0, 0, 0
    total = 0
    nonzero = 0
    max_count = 0
    for row in rows[1:]:
        try:
            count = int(float(row[1]))
        except (IndexError, ValueError):
            count = 0
        total += count
        max_count = max(max_count, count)
        if count > 0:
            nonzero += 1
    return len(rows) - 1, total, nonzero


def read_expected_taxa(path: Path) -> set[str]:
    taxa: set[str] = set()
    with path.open() as handle:
        next(handle, None)
        for line in handle:
            label = line.split("\t")[0].strip()
            words = label.split()
            if len(words) >= 2:
                taxa.add(" ".join(words[:2]))
    return taxa


def read_observed_species(path: Path) -> set[str]:
    observed: set[str] = set()
    with path.open() as handle:
        header = next(handle).rstrip("\n").split("\t")
        genus_idx = header.index("Genus")
        species_idx = header.index("Species")
        for line in handle:
            fields = line.rstrip("\n").split("\t")
            if len(fields) > max(genus_idx, species_idx) and fields[genus_idx] and fields[species_idx]:
                observed.add(fields[genus_idx] + " " + fields[species_idx])
    return observed


def assert_dada2_mock12(result_dir: Path, truth_dir: Path) -> dict[str, object]:
    key_files = {
        "asv_fasta": result_dir / "dada2" / "ASV_seqs.fasta",
        "asv_table": result_dir / "dada2" / "ASV_table.tsv",
        "dada2_stats": result_dir / "dada2" / "DADA2_stats.tsv",
        "taxonomy": result_dir / "dada2" / "ASV_tax_species.silva_138_2.tsv",
        "multiqc": result_dir / "multiqc" / "multiqc_report.html",
        "summary_report": result_dir / "summary_report" / "summary_report.html",
        "expected_sequences": truth_dir / "expected-sequences.fasta",
        "expected_taxonomy": truth_dir / "taxonomy.tsv",
    }
    issues: list[str] = []
    for name, path in key_files.items():
        if not path.exists() or path.stat().st_size == 0:
            issues.append(f"missing or empty {name}: {path}")

    if issues:
        return {"status": "FAIL", "issues": issues, "key_files": {k: str(v) for k, v in key_files.items()}}

    truth_records = read_fasta(key_files["expected_sequences"])
    asv_records = read_fasta(key_files["asv_fasta"])
    asv_count, total_counts, nonzero_asvs = parse_asv_table(key_files["asv_table"])
    matched_pairs = []
    matched_truth = set()
    for asv_id, asv_seq in asv_records:
        hits = [truth_id for truth_id, truth_seq in truth_records if asv_seq in truth_seq or truth_seq in asv_seq]
        if hits:
            matched_pairs.append((asv_id, hits))
            matched_truth.update(hits)

    expected_taxa = read_expected_taxa(key_files["expected_taxonomy"])
    observed_species = read_observed_species(key_files["taxonomy"])
    exact_species_recovered = sorted(expected_taxa & observed_species)
    missing_exact_species = sorted(expected_taxa - observed_species)

    status = "PASS_WITH_LIMITATIONS"
    if asv_count == 0 or total_counts == 0 or len(matched_pairs) < 20:
        status = "FAIL"
        issues.append("ASV recovery below selected threshold: require nonzero table and at least 20 ASVs matching expected mock sequences")

    return {
        "status": status,
        "timestamp_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "reproduction_id": "dada2_mock12",
        "paper": "Callahan et al. 2016, DADA2: High-resolution sample inference from Illumina amplicon data",
        "doi": "10.1038/nmeth.3869",
        "result_dir": str(result_dir),
        "truth_dir": str(truth_dir),
        "asv_count": asv_count,
        "nonzero_asvs": nonzero_asvs,
        "total_nonchim_counts": total_counts,
        "expected_sequence_records": len(truth_records),
        "asvs_matching_expected_sequences": len(matched_pairs),
        "expected_headers_matched": len(matched_truth),
        "expected_species_like_labels": len(expected_taxa),
        "observed_species_labels": len(observed_species),
        "exact_species_labels_recovered": len(exact_species_recovered),
        "missing_exact_species_labels": missing_exact_species,
        "issues": issues,
        "limitations": [
            "Expected-sequences FASTA contains multiple 16S copies per strain, so ASV count is not expected to equal strain count exactly.",
            "SILVA species labels do not perfectly match mockrobiota strain labels; sequence containment is stronger evidence than exact species-name matching.",
            "QIIME2 downstream diversity was skipped because one-sample ordination is not biologically meaningful for this paper claim.",
        ],
        "key_files": {k: str(v) for k, v in key_files.items()},
        "matched_asv_examples": [
            {"asv": asv_id, "expected_headers": hits[:5]} for asv_id, hits in matched_pairs[:10]
        ],
    }


MOCK17_ALIASES = {
    "Actinomyces odontolyticus": ["Actinomyces odontolyticus", "Schaalia odontolytica"],
    "Bacillus cereus": [
        "Bacillus cereus",
        "Bacillus pacificus",
        "Bacillus anthracis",
        "Bacillus thuringiensis",
        "Bacillus paranthracis",
    ],
    "Bacteroides vulgatus": ["Bacteroides vulgatus", "Phocaeicola vulgatus"],
    "Propionibacterium acnes": ["Propionibacterium acnes", "Cutibacterium acnes"],
    "Rhodobacter sphaeroides": ["Rhodobacter sphaeroides", "Cereibacter sphaeroides"],
}


def find_one(base: Path, pattern: str) -> Path | None:
    matches = sorted(base.rglob(pattern)) if base.exists() else []
    return matches[0] if matches else None


def read_mock17_expected_taxa(path: Path) -> list[str]:
    taxa: list[str] = []
    with path.open() as handle:
        next(handle, None)
        for line in handle:
            if not line.strip():
                continue
            label = line.split("\t", 1)[0].split(";")[-1].replace("_", " ")
            words = label.split()
            if len(words) >= 2:
                taxa.append(" ".join(words[:2]))
    return taxa


def read_bracken_species(path: Path) -> dict[str, dict[str, float]]:
    species: dict[str, dict[str, float]] = {}
    with path.open() as handle:
        reader = csv.DictReader(handle, delimiter="\t")
        for row in reader:
            try:
                reads = float(row.get("new_est_reads", "0") or 0)
                fraction = float(row.get("fraction_total_reads", "0") or 0)
            except ValueError:
                reads = 0.0
                fraction = 0.0
            species[row.get("name", "")] = {"reads": reads, "fraction": fraction}
    return species


def read_kraken_unclassified(path: Path) -> tuple[float, int]:
    with path.open() as handle:
        for line in handle:
            fields = line.strip().split("\t")
            if len(fields) >= 5 and fields[3] == "U":
                try:
                    return float(fields[0]) / 100.0, int(fields[1])
                except ValueError:
                    return 0.0, 0
    return 0.0, 0


def assert_kozich_mock17(result_dir: Path, truth_dir: Path) -> dict[str, object]:
    bracken_tsv = find_one(result_dir / "bracken", "*.bracken.tsv")
    kraken_report = find_one(result_dir / "kraken2", "*.report.txt")
    params_json = find_one(result_dir / "pipeline_info", "params_*.json")
    key_files = {
        "bracken_tsv": bracken_tsv,
        "kraken_report": kraken_report,
        "multiqc": result_dir / "multiqc" / "multiqc_report.html",
        "pipeline_versions": result_dir / "pipeline_info" / "nf_core_taxprofiler_software_mqc_versions.yml",
        "params_json": params_json,
        "expected_taxonomy": truth_dir / "taxonomy.tsv",
        "expected_sequences": truth_dir / "full-length-16S-expected-sequences.fasta",
        "input_checksums": result_dir.parent / "input_sha256.tsv",
        "truth_checksums": truth_dir / "truth_sha256.tsv",
    }
    issues: list[str] = []
    for name, maybe_path in key_files.items():
        if maybe_path is None or not maybe_path.exists() or maybe_path.stat().st_size == 0:
            issues.append(f"missing or empty {name}: {maybe_path}")

    if issues:
        return {
            "status": "FAIL",
            "timestamp_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "reproduction_id": "kozich_mock17",
            "issues": issues,
            "result_dir": str(result_dir),
            "truth_dir": str(truth_dir),
            "key_files": {k: str(v) for k, v in key_files.items()},
        }

    expected_taxa = read_mock17_expected_taxa(key_files["expected_taxonomy"])
    observed = read_bracken_species(key_files["bracken_tsv"])
    recovered: list[dict[str, object]] = []
    missing: list[str] = []
    accepted_observed_names: set[str] = set()
    for expected in expected_taxa:
        acceptable = MOCK17_ALIASES.get(expected, [expected])
        hits = [name for name in acceptable if observed.get(name, {}).get("reads", 0) >= 100]
        for name in acceptable:
            accepted_observed_names.add(name)
        if hits:
            recovered.append(
                {
                    "expected": expected,
                    "observed_names": hits,
                    "estimated_reads": int(sum(observed.get(name, {}).get("reads", 0) for name in acceptable)),
                    "estimated_fraction": round(sum(observed.get(name, {}).get("fraction", 0) for name in acceptable), 6),
                }
            )
        else:
            missing.append(expected)

    false_positive_species = [
        {"name": name, "estimated_reads": int(values["reads"]), "estimated_fraction": round(values["fraction"], 6)}
        for name, values in sorted(observed.items(), key=lambda item: item[1]["fraction"], reverse=True)
        if values["fraction"] >= 0.01 and name not in accepted_observed_names
    ]
    unclassified_fraction, unclassified_reads = read_kraken_unclassified(key_files["kraken_report"])
    bracken_total_reads = int(sum(values["reads"] for values in observed.values()))

    status = "PASS_WITH_LIMITATIONS"
    if len(recovered) < 19 or bracken_total_reads == 0:
        status = "FAIL"
        issues.append("Expected taxon recovery below selected threshold: require at least 19 of 21 expected taxa and nonzero Bracken reads")

    return {
        "status": status,
        "timestamp_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "reproduction_id": "kozich_mock17",
        "paper": "Kozich et al. 2013, Development of a dual-index sequencing strategy and curation pipeline for MiSeq amplicon data",
        "doi": "10.1128/AEM.01043-13",
        "result_dir": str(result_dir),
        "truth_dir": str(truth_dir),
        "workflow": "nf-core/taxprofiler 2.0.0 compatibility pin with Kraken2/Bracken and PlusPF-16 database",
        "expected_taxa": len(expected_taxa),
        "expected_taxa_recovered": len(recovered),
        "missing_expected_taxa": missing,
        "recovered_taxa": recovered,
        "bracken_species_rows": len(observed),
        "bracken_total_estimated_reads": bracken_total_reads,
        "kraken_unclassified_reads": unclassified_reads,
        "kraken_unclassified_fraction": round(unclassified_fraction, 6),
        "top_false_positive_species_over_1pct": false_positive_species,
        "issues": issues,
        "limitations": [
            "This reproduces the known-composition shotgun mock-community taxonomic signal, not the full amplicon-method analysis from the Kozich paper.",
            "Several expected names have changed in modern taxonomy, so documented aliases are used for recovery scoring.",
            "The PlusPF-16 database is a bounded first-pass database; absence of Methanobrevibacter smithii and false-positive species should be reviewed before publication-scale claims.",
            "Even-composition DNA input does not imply equal read fractions after sequencing, classification, and database-specific reassignment.",
        ],
        "key_files": {k: str(v) for k, v in key_files.items()},
    }


def taxa_from_mockrobiota_taxonomy(path: Path) -> set[str]:
    taxa: set[str] = set()
    with path.open() as handle:
        next(handle, None)
        for line in handle:
            if not line.strip():
                continue
            label = line.split("\t", 1)[0].split(";")[-1].replace("_", " ")
            words = label.split()
            if len(words) >= 2:
                taxa.add(" ".join(words[:2]))
    return taxa


def taxa_from_truth_headers(headers: set[str]) -> set[str]:
    taxa: set[str] = set()
    for header in headers:
        label = header.replace("_", " ")
        words = label.split()
        if len(words) >= 2:
            taxa.add(" ".join(words[:2]))
    return taxa


def observed_species_with_aliases(path: Path, aliases: dict[str, list[str]]) -> tuple[set[str], set[str]]:
    observed = read_observed_species(path)
    expanded = set(observed)
    for expected, names in aliases.items():
        if any(name in observed for name in names):
            expanded.add(expected)
    return observed, expanded


def assert_gohl_mock20(result_dir: Path, truth_dir: Path) -> dict[str, object]:
    key_files = {
        "asv_fasta": result_dir / "dada2" / "ASV_seqs.fasta",
        "asv_table": result_dir / "dada2" / "ASV_table.tsv",
        "dada2_stats": result_dir / "dada2" / "DADA2_stats.tsv",
        "taxonomy": result_dir / "dada2" / "ASV_tax_species.silva_138_2.tsv",
        "multiqc": result_dir / "multiqc" / "multiqc_report.html",
        "summary_report": result_dir / "summary_report" / "summary_report.html",
        "expected_sequences": truth_dir / "expected-sequences.fasta",
        "expected_taxonomy": truth_dir / "taxonomy.tsv",
        "input_checksums": result_dir.parent / "input_sha256.tsv",
        "truth_checksums": truth_dir / "truth_sha256.tsv",
    }
    issues: list[str] = []
    for name, path in key_files.items():
        if not path.exists() or path.stat().st_size == 0:
            issues.append(f"missing or empty {name}: {path}")

    if issues:
        return {
            "status": "FAIL",
            "timestamp_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "reproduction_id": "gohl_mock20",
            "issues": issues,
            "result_dir": str(result_dir),
            "truth_dir": str(truth_dir),
            "key_files": {k: str(v) for k, v in key_files.items()},
        }

    truth_records = read_fasta(key_files["expected_sequences"])
    asv_records = read_fasta(key_files["asv_fasta"])
    asv_count, total_counts, nonzero_asvs = parse_asv_table(key_files["asv_table"])
    matched_pairs = []
    matched_truth = set()
    for asv_id, asv_seq in asv_records:
        hits = [truth_id for truth_id, truth_seq in truth_records if asv_seq in truth_seq or truth_seq in asv_seq]
        if hits:
            matched_pairs.append((asv_id, hits))
            matched_truth.update(hits)

    expected_taxa = taxa_from_mockrobiota_taxonomy(key_files["expected_taxonomy"])
    sequence_matched_taxa = taxa_from_truth_headers(matched_truth)
    taxonomy_aliases = {
        "Actinomyces odontolyticus": ["Schaalia odontolytica"],
        "Propionibacterium acnes": ["Cutibacterium acnes"],
        "Rhodobacter sphaeroides": ["Cereibacter sphaeroides"],
        "Escherichia coli": ["Escherichia-Shigella coli"],
    }
    observed_species, observed_with_aliases = observed_species_with_aliases(key_files["taxonomy"], taxonomy_aliases)
    exact_or_alias_species = sorted(expected_taxa & observed_with_aliases)
    missing_species_labels = sorted(expected_taxa - observed_with_aliases)
    missing_sequence_taxa = sorted(expected_taxa - sequence_matched_taxa)

    status = "PASS_WITH_LIMITATIONS"
    if asv_count == 0 or total_counts == 0 or len(matched_pairs) < asv_count or missing_sequence_taxa:
        status = "FAIL"
        issues.append("ASV sequence recovery failed: require nonzero table, every ASV matching expected mock sequences, and all expected taxa represented by matched truth headers")

    return {
        "status": status,
        "timestamp_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "reproduction_id": "gohl_mock20",
        "paper": "Gohl et al. 2016, Systematic improvement of amplicon marker gene methods for increased accuracy in microbiome studies",
        "doi": "10.1038/nbt.3601",
        "result_dir": str(result_dir),
        "truth_dir": str(truth_dir),
        "workflow": "nf-core/ampliseq 2.17.0 compatibility pin, ASV/taxonomy-focused mock-community validation",
        "asv_count": asv_count,
        "nonzero_asvs": nonzero_asvs,
        "total_nonchim_counts": total_counts,
        "expected_sequence_records": len(truth_records),
        "asvs_matching_expected_sequences": len(matched_pairs),
        "expected_headers_matched": len(matched_truth),
        "expected_taxa": len(expected_taxa),
        "expected_taxa_sequence_recovered": len(expected_taxa - set(missing_sequence_taxa)),
        "missing_expected_taxa_by_sequence": missing_sequence_taxa,
        "observed_species_labels": len(observed_species),
        "exact_or_alias_species_labels_recovered": len(exact_or_alias_species),
        "missing_expected_species_labels": missing_species_labels,
        "issues": issues,
        "limitations": [
            "Sequence containment against mockrobiota expected sequences is the primary evidence; SILVA species labels are secondary and can differ by taxonomy version or limited species resolution.",
            "Several expected taxa are only genus-level or differently named in SILVA output, so exact species-label recovery is lower than sequence-based recovery.",
            "Cutadapt was skipped because staged reads were 301 bp and the listed forward primer was not found in the first-read check; this run validates ASV recovery, not primer-trimming performance.",
            "QIIME2 diversity and rarefaction were skipped because one-sample diversity ordination is not biologically meaningful for this claim.",
        ],
        "key_files": {k: str(v) for k, v in key_files.items()},
        "matched_asv_examples": [
            {"asv": asv_id, "expected_headers": hits[:5]} for asv_id, hits in matched_pairs[:10]
        ],
    }


def write_reports(result: dict[str, object], outdir: Path) -> None:
    outdir.mkdir(parents=True, exist_ok=True)
    rid = str(result["reproduction_id"])
    json_path = outdir / f"{rid}_assertions.json"
    md_path = outdir / f"{rid}_summary.md"
    tsv_path = outdir / f"{rid}_summary.tsv"
    json_path.write_text(json.dumps(result, indent=2) + "\n")

    if rid == "dada2_mock12":
        with tsv_path.open("w") as handle:
            handle.write("reproduction_id\tstatus\tasv_count\tasvs_matching_expected_sequences\texpected_sequence_records\texact_species_labels_recovered\texpected_species_like_labels\ttotal_nonchim_counts\n")
            handle.write(
                f"{rid}\t{result['status']}\t{result['asv_count']}\t{result['asvs_matching_expected_sequences']}\t"
                f"{result['expected_sequence_records']}\t{result['exact_species_labels_recovered']}\t"
                f"{result['expected_species_like_labels']}\t{result['total_nonchim_counts']}\n"
            )
        with md_path.open("w") as handle:
            handle.write(f"# {rid} Paper Reproduction Summary\n\n")
            handle.write(f"Status: `{result['status']}`\n\n")
            handle.write(f"Paper: {result['paper']} ({result['doi']})\n\n")
            handle.write("## Assertion Summary\n\n")
            handle.write(f"- ASVs inferred: `{result['asv_count']}`\n")
            handle.write(f"- Non-chimeric read counts retained: `{result['total_nonchim_counts']}`\n")
            handle.write(f"- ASVs matching expected mock sequences: `{result['asvs_matching_expected_sequences']}`\n")
            handle.write(f"- Expected sequence records matched: `{result['expected_headers_matched']} / {result['expected_sequence_records']}`\n")
            handle.write(f"- Exact species-label matches: `{result['exact_species_labels_recovered']} / {result['expected_species_like_labels']}`\n\n")
            handle.write("## Limitations\n\n")
            for item in result["limitations"]:
                handle.write(f"- {item}\n")
            if result["issues"]:
                handle.write("\n## Issues\n\n")
                for item in result["issues"]:
                    handle.write(f"- {item}\n")
        return

    if rid == "kozich_mock17":
        with tsv_path.open("w") as handle:
            handle.write("reproduction_id\tstatus\texpected_taxa\texpected_taxa_recovered\tmissing_expected_taxa\tkraken_unclassified_fraction\tbracken_total_estimated_reads\ttop_false_positive_species_over_1pct\n")
            handle.write(
                f"{rid}\t{result['status']}\t{result.get('expected_taxa', '')}\t{result.get('expected_taxa_recovered', '')}\t"
                f"{';'.join(result.get('missing_expected_taxa', []))}\t{result.get('kraken_unclassified_fraction', '')}\t"
                f"{result.get('bracken_total_estimated_reads', '')}\t"
                f"{';'.join(item['name'] for item in result.get('top_false_positive_species_over_1pct', []))}\n"
            )
        with md_path.open("w") as handle:
            handle.write(f"# {rid} Paper Reproduction Summary\n\n")
            handle.write(f"Status: `{result['status']}`\n\n")
            handle.write(f"Paper: {result['paper']} ({result['doi']})\n\n")
            handle.write(f"Workflow: {result['workflow']}\n\n")
            handle.write("## Assertion Summary\n\n")
            handle.write(f"- Expected taxa recovered: `{result['expected_taxa_recovered']} / {result['expected_taxa']}`\n")
            handle.write(f"- Bracken total estimated reads: `{result['bracken_total_estimated_reads']}`\n")
            handle.write(f"- Kraken2 unclassified fraction: `{result['kraken_unclassified_fraction']}`\n")
            if result["missing_expected_taxa"]:
                handle.write(f"- Missing expected taxa: `{'; '.join(result['missing_expected_taxa'])}`\n")
            if result["top_false_positive_species_over_1pct"]:
                names = "; ".join(item["name"] for item in result["top_false_positive_species_over_1pct"])
                handle.write(f"- Species above 1% not in expected alias set: `{names}`\n")
            handle.write("\n## Limitations\n\n")
            for item in result["limitations"]:
                handle.write(f"- {item}\n")
            if result["issues"]:
                handle.write("\n## Issues\n\n")
                for item in result["issues"]:
                    handle.write(f"- {item}\n")
        return


    if rid == "gohl_mock20":
        with tsv_path.open("w") as handle:
            handle.write("reproduction_id\tstatus\tasv_count\tasvs_matching_expected_sequences\texpected_taxa\texpected_taxa_sequence_recovered\texact_or_alias_species_labels_recovered\ttotal_nonchim_counts\n")
            handle.write(
                f"{rid}\t{result['status']}\t{result['asv_count']}\t{result['asvs_matching_expected_sequences']}\t"
                f"{result['expected_taxa']}\t{result['expected_taxa_sequence_recovered']}\t"
                f"{result['exact_or_alias_species_labels_recovered']}\t{result['total_nonchim_counts']}\n"
            )
        with md_path.open("w") as handle:
            handle.write(f"# {rid} Paper Reproduction Summary\n\n")
            handle.write(f"Status: `{result['status']}`\n\n")
            handle.write(f"Paper: {result['paper']} ({result['doi']})\n\n")
            handle.write(f"Workflow: {result['workflow']}\n\n")
            handle.write("## Assertion Summary\n\n")
            handle.write(f"- ASVs inferred: `{result['asv_count']}`\n")
            handle.write(f"- Non-chimeric read counts retained: `{result['total_nonchim_counts']}`\n")
            handle.write(f"- ASVs matching expected mock sequences: `{result['asvs_matching_expected_sequences']} / {result['asv_count']}`\n")
            handle.write(f"- Expected taxa recovered by sequence: `{result['expected_taxa_sequence_recovered']} / {result['expected_taxa']}`\n")
            handle.write(f"- Exact or alias species-label matches: `{result['exact_or_alias_species_labels_recovered']} / {result['expected_taxa']}`\n")
            if result["missing_expected_species_labels"]:
                handle.write(f"- Missing expected species labels: `{'; '.join(result['missing_expected_species_labels'])}`\n")
            handle.write("\n## Limitations\n\n")
            for item in result["limitations"]:
                handle.write(f"- {item}\n")
            if result["issues"]:
                handle.write("\n## Issues\n\n")
                for item in result["issues"]:
                    handle.write(f"- {item}\n")
        return

    raise ValueError(f"Unsupported reproduction id for reports: {rid}")


def main() -> int:
    args = parse_args()
    if args.id == "dada2_mock12":
        result_dir = args.result_dir or ROOT / "07_results" / "_paper_reproduction" / "dada2_mock12" / "ampliseq_asv_taxonomy_trunc240_160"
        truth_dir = args.truth_dir or ROOT / "07_results" / "_paper_reproduction" / "dada2_mock12" / "truth"
        result = assert_dada2_mock12(result_dir, truth_dir)
    elif args.id == "kozich_mock17":
        result_dir = args.result_dir or ROOT / "07_results" / "_paper_reproduction" / "kozich_mock17" / "taxprofiler"
        truth_dir = args.truth_dir or ROOT / "07_results" / "_paper_reproduction" / "kozich_mock17" / "truth"
        result = assert_kozich_mock17(result_dir, truth_dir)
    elif args.id == "gohl_mock20":
        result_dir = args.result_dir or ROOT / "07_results" / "_paper_reproduction" / "gohl_mock20" / "ampliseq_asv_taxonomy_trunc240_160"
        truth_dir = args.truth_dir or ROOT / "07_results" / "_paper_reproduction" / "gohl_mock20" / "truth"
        result = assert_gohl_mock20(result_dir, truth_dir)
    else:
        raise SystemExit(f"Unsupported reproduction id: {args.id}")
    write_reports(result, args.outdir)
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(f"Status: {result['status']}")
        if args.id == "dada2_mock12":
            print(f"ASVs: {result['asv_count']}")
            print(f"ASVs matching expected sequences: {result['asvs_matching_expected_sequences']}")
        elif args.id == "kozich_mock17":
            print(f"Expected taxa recovered: {result.get('expected_taxa_recovered')} / {result.get('expected_taxa')}")
            print(f"Kraken2 unclassified fraction: {result.get('kraken_unclassified_fraction')}")
        print(f"Report: {args.outdir / (args.id + '_summary.md')}")
    return 1 if result["status"] == "FAIL" else 0


if __name__ == "__main__":
    sys.exit(main())
