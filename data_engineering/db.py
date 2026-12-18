"""Local authenticated MongoDB. Bootstrap only on a fresh isolated instance."""

import os
from pathlib import Path
from secrets import token_urlsafe

from dotenv import dotenv_values
from pymongo import MongoClient

ROOT = Path(__file__).resolve().parents[1]
ENV = ROOT / ".env"
NAME = "procurely"
LINES = "purchase_order_lines"
PORT = int(
    os.getenv("PROCURELY_PORT") or dotenv_values(ENV).get("PROCURELY_PORT", "27028")
)


def connect(role="reader"):
    if role not in ("reader", "loader"):
        raise ValueError("Unknown account")
    key = f"PROCURELY_{role.upper()}_PASSWORD"
    password = os.environ.get(key) or dotenv_values(ENV).get(key)
    if not password:
        raise RuntimeError(f"Missing {key}")
    return MongoClient(
        "127.0.0.1",
        PORT,
        username=role,
        password=password,
        authSource=NAME,
        serverSelectionTimeoutMS=5000,
    )


def bootstrap():
    if ENV.exists() or (ROOT / ".env.admin").exists():
        raise RuntimeError("Local credential files already exist")
    admin = token_urlsafe(32)
    passwords = {role: token_urlsafe(32) for role in ("reader", "loader")}
    with MongoClient("127.0.0.1", PORT, serverSelectionTimeoutMS=5000) as local:
        local.admin.command("ping")
        with (ROOT / ".env.admin").open("x") as out:
            print("PROCURELY_ADMIN_PASSWORD=" + admin, file=out)
        with ENV.open("x") as out:
            print(f"PROCURELY_PORT={PORT}", file=out)
            for role, password in passwords.items():
                print(f"PROCURELY_{role.upper()}_PASSWORD={password}", file=out)
        local.admin.command(
            "createUser", "setup", pwd=admin, roles=["userAdminAnyDatabase"]
        )
    with MongoClient(
        "127.0.0.1", PORT, username="setup", password=admin, authSource="admin"
    ) as client:
        for role, grant in [("loader", "readWrite"), ("reader", "read")]:
            client[NAME].command("createUser", role, pwd=passwords[role], roles=[grant])


if __name__ == "__main__":
    bootstrap()
