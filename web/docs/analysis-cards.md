# Study cards

Each card identifies an operation in source and a version of its presentation in PostgreSQL. The server checks format, number of files, distinct fields and project access. It saves the input versions and checksums with the plan. A published card stays fixed for that plan. Administrators can propose a new version or create a separately reviewed copy. Citation changes require checking a registry entry.

| Input | Supported calculations |
| --- | --- |
| FASTA | Structural record and length summaries, line layout, line endings and storage size |
| Four-line FASTQ | Structural record and length summaries, mean encoded Phred+33 score and storage size |
| Multiple sequence files | Compare file counts and lengths with no sequence matching |
| One completed table | Summary, distribution, grouped statistics, paired correlation, heatmap, expected versus observed measurements |
| Multiple completed tables | Compare a common numeric column across files |
| PDF and images | Supporting documents only |

Research area labels organize these calculations. Presence in a host inventory does not enable a method. Only cards implemented in the worker can run. Examples and publication-inspired displays are illustrative. No external biological database is queried.

POST /analysis/plans/{task} creates a proposal. POST /runs/{task}/{id}/approve queues that exact proposal once. GET /runs/{task} lists the history. Cancellation takes effect at worker checkpoints. A transaction saves tables, figures and an evidence summary together. Failed runs retain the error and never publish partial evidence.
