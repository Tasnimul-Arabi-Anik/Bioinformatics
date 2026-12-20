#!/bin/sh
set -eu
umask 077
export PGHOST=/var/run/postgresql PGUSER=bioresearch PGDATABASE=bioresearch
snapshot() {
  stamp=$(date -u +%Y%m%dT%H%M%SZ)
  stage="/backups/.$stamp"
  mkdir "$stage"
  pg_dump -Fc -f "$stage/workspace.dump"
  pg_restore -l "$stage/workspace.dump" > /dev/null
  psql -v ON_ERROR_STOP=1 -Atc "SELECT id FROM accounts WHERE id ~ '^user_[a-f0-9]{32}$'" > "$stage/owners"
  if [ -s "$stage/owners" ]; then
    tar -C /projects -cf "$stage/files.tar" -T "$stage/owners"
  else
    # Two zero blocks encode an empty tar archive before the first sign-in.
    dd if=/dev/zero of="$stage/files.tar" bs=512 count=2 2>/dev/null
  fi
  (cd "$stage" && sha256sum workspace.dump files.tar > SHA256SUMS)
  mv "$stage" "/backups/$stamp"
  echo "Completed snapshot $stamp"
}
until [ "$(psql -Atc "select to_regclass('accounts') is not null")" = t ]; do sleep 5; done
snapshot
[ "${1:-}" = "--once" ] && exit 0
while sleep 86400; do snapshot; done
