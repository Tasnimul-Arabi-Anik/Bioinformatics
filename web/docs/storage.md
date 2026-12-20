# Storage

Originals use generated IDs under the private owner and project folders on the configured disk. The browser sends 8 MiB chunks. Transfers reserve quota until finalized or discarded. Reselect the same file after a disconnect. The browser compares the saved prefix with local hashes. The server rechecks stored chunks and the complete file digest. Discard stale transfers manually.

Limits are 20 decimal GB per sequence file within quota, 40 GiB of expanded sequence text, 16 MiB per line and 32 MiB per table or document. Validation scans the entire input and may take time. Gzip is supported for sequence files only. Approved imports are administrator-staged copies. Identical bytes reuse the existing input within a project.

The database stores file versions, labels, checksums, job states, report drafts and figure specifications. Exports render from stable records. Snapshots include the database and registered private account directories. Read [operations](../README.md) before restoring or changing mounts.
