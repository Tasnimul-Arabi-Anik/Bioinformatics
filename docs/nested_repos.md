# Nested Repositories

The Bioinformatics control repo intentionally does not vendor nested repos.

| Local path | Role | Current policy |
| --- | --- | --- |
| `phagegenomics/PhageFlow` | Phage analysis application/pipeline repo | Keep independent; ignored by parent control repo |
| `wgs/04_workflows/PanResistome` | External workflow cached inside WGS workspace | Keep independent; ignored by parent control repo |

## Future Submodule Policy

Convert a nested repo to a submodule only when:

- The target remote is known and public-safe or intentionally private.
- Its own `git status --short` is clean or reviewed.
- The parent repo should expose that dependency explicitly.
- Large generated files are not present in the nested repo history.

Until then, document the nested repo path and use its own git history separately.
