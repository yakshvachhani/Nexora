"""Grant or revoke administrator rights, or set a new password.

Run from unified-gateway/ with .env.gateway filled in:
    python scripts/manage_admin.py list
    python scripts/manage_admin.py grant  person@example.com
    python scripts/manage_admin.py revoke person@example.com
    python scripts/manage_admin.py set-password person@example.com
"""

import argparse
import getpass
import os
import sys
from pathlib import Path

import httpx
from dotenv import load_dotenv

ADMIN_ROLES = ["admin", "staff", "user", "learner"]
USER_ROLES = ["user", "learner"]


def all_users(client):
    page = 1
    while True:
        resp = client.get("/auth/v1/admin/users", params={"page": page, "per_page": 100})
        resp.raise_for_status()
        users = resp.json().get("users", [])
        yield from users
        if len(users) < 100:
            return
        page += 1


def roles_of(user):
    meta = user.get("app_metadata") or {}
    return meta.get("roles") or ([meta["role"]] if meta.get("role") else [])


def run(client, action, email=None, password=None):
    if action == "list":
        for user in all_users(client):
            claimed = (user.get("user_metadata") or {}).get("roles") or []
            if "admin" in roles_of(user):
                print(f"admin        {user.get('email')}")
            elif "admin" in claimed:
                print(f"UNTRUSTED    {user.get('email')}  (claims admin in user_metadata only; has no rights)")
        return

    target = next((u for u in all_users(client) if (u.get("email") or "").lower() == email.lower()), None)
    if target is None:
        sys.exit(f"No account found for {email}")
    if action == "set-password":
        body = {"password": password}
    else:
        body = {"app_metadata": {"roles": ADMIN_ROLES if action == "grant" else USER_ROLES, "role": None}}
    client.put(f"/auth/v1/admin/users/{target['id']}", json=body).raise_for_status()
    print(f"Done: {action} {email}")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("action", choices=["list", "grant", "revoke", "set-password"])
    parser.add_argument("email", nargs="?")
    args = parser.parse_args()
    if args.action != "list" and not args.email:
        parser.error("email is required")

    load_dotenv(Path(__file__).resolve().parents[1] / ".env.gateway")
    url, key = os.environ.get("SUPABASE_URL", "").rstrip("/"), os.environ.get("SUPABASE_SECRET_KEY", "")
    if not (url and key):
        sys.exit("Set SUPABASE_URL and SUPABASE_SECRET_KEY.")

    password = None
    if args.action == "set-password":
        password = getpass.getpass("New password (12+ characters): ")
        if len(password) < 12 or password != getpass.getpass("Repeat it: "):
            sys.exit("Passwords must match and have at least 12 characters.")

    headers = {"apikey": key, "Authorization": f"Bearer {key}"}
    with httpx.Client(base_url=url, headers=headers, timeout=15.0) as client:
        run(client, args.action, args.email, password)


if __name__ == "__main__":
    main()
