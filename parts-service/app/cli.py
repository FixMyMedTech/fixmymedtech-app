# cli.py — python -m app.cli "Workshop name"   → creates a workspace, prints its key.
import sys

from app import auth
from app.db import Session, init_db

if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit('usage: python -m app.cli "Workspace name"')
    init_db()
    with Session() as db:
        _, key = auth.create_workspace(db, sys.argv[1])
    print(key)
