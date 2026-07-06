# Accessory CRISPR MinCED Validation

Status: `TECHNICAL_PASS_WITH_LIMITATIONS`
Checked UTC: `2026-07-06T16:00:06+00:00`

## Sample Counts

| Sample | Repeat regions | Spacer records |
| --- | ---: | ---: |
| `synthetic_crispr_positive` | `1` | `3` |
| `SRR2838702_bactopia` | `0` | `0` |

## Checks

- `provenance`: `True`
- `checksums`: `True`
- `synthetic_crispr_positive_txt_exists`: `True`
- `synthetic_crispr_positive_gff_exists`: `True`
- `synthetic_crispr_positive_spacers_exists`: `True`
- `SRR2838702_bactopia_txt_exists`: `True`
- `SRR2838702_bactopia_gff_exists`: `True`
- `SRR2838702_bactopia_spacers_exists`: `True`
- `positive_control_repeat_region_count`: `True`
- `positive_control_spacer_count`: `True`

## Limitations

- Technical route validation only; MinCED array/spacer detection does not assign spacer targets, CRISPR-Cas functionality, immunity, or biological phenotype.
