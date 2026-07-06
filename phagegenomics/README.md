# Phage Genomics Workspace

This directory holds phage-analysis infrastructure beside the metagenome and WGS
workspaces.

The main application/pipeline code currently lives in the nested git repository:

```text
phagegenomics/PhageFlow
```

Large phage tool environments, logs, and databases are intentionally excluded
from the top-level Bioinformatics control repo. Shared phage databases should be
registered under `/mnt/storage/db` and referenced from runbooks or manifests
rather than copied into git.

Future work should add only lightweight control documents here: tool/database
registries, route-readiness summaries, command indexes, and public-safe runbooks.
