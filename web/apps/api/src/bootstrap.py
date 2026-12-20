"""Run only through the host's administration console. Never log the output."""

from accounts import issue
from core import connect

with connect() as db:
    db.execute("lock table accounts in exclusive mode")
    if db.execute("select 1 from accounts where role='administrator'").fetchone():
        raise SystemExit("Administrator already registered")
    db.execute(
        "update invitations set expires=now() where issuer is null and redeemed is null"
    )
    code = issue(db, None, "administrator", None)
print(code)
