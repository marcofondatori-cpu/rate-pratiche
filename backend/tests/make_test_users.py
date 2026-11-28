"""Crea utenti di test Clerk (dev) e scrive token/ticket in /tmp. Non stampa segreti."""
import asyncio, json, os, sys, urllib.error, urllib.request
sys.path.insert(0, "/app/backend")
from dotenv import load_dotenv
load_dotenv("/app/backend/.env")
from lib.db import raw_db as db

SK = os.environ["CLERK_SECRET_KEY"]


def bapi(path, body=None, method="POST"):
    req = urllib.request.Request("https://api.clerk.com/v1" + path, data=json.dumps(body).encode() if body is not None else None,
                                 method=method, headers={"Authorization": "Bearer " + SK, "Content-Type": "application/json", "User-Agent": "emergent-test"})
    return json.load(urllib.request.urlopen(req))


def get_or_create(email):
    found = bapi(f"/users?email_address={urllib.request.quote(email)}", method="GET")
    if found:
        return found[0]
    return bapi("/users", {"email_address": [email], "password": "Test-pass-12345!", "skip_password_checks": True})


async def main():
    out = {}
    from datetime import datetime, timezone
    await db.studi.update_one({"id": "test-studio-b"}, {"$setOnInsert": {"id": "test-studio-b", "nome": "TEST_Studio B", "stato": "attivo",
                              "gratuito": False, "created_at": datetime.now(timezone.utc)}}, upsert=True)
    for key, email, role, studio in [("admin", "admin+clerk_test@studio.it", "admin", "atena"),
                             ("collab", "collab+clerk_test@studio.it", "collaboratore", "atena"),
                             ("pending", "pending+clerk_test@studio.it", "in_attesa", "atena"),
                             ("consult", "consult+clerk_test@studio.it", "consultazione", "atena"),
                             ("limitato", "limitato+clerk_test@studio.it", "collaboratore_limitato", "atena"),
                             ("studiob", "studiob+clerk_test@studio.it", "admin", "test-studio-b"),
                             ("nuovo", "nuovo+clerk_test@studio.it", None, None)]:
        u = get_or_create(email)
        await db.users.update_one({"user_id": u["id"]}, {"$set": {"user_id": u["id"], "email": email, "role": role, "studio_id": studio, "env": "preview"}}, upsert=True)
        s = bapi("/sessions", {"user_id": u["id"]})
        tok = bapi(f"/sessions/{s['id']}/tokens", {"expires_in_seconds": 3600})["jwt"]
        ticket = bapi("/sign_in_tokens", {"user_id": u["id"], "expires_in_seconds": 3600})["token"]
        out[key] = {"user_id": u["id"], "token": tok, "ticket": ticket}
    json.dump(out, open("/tmp/clerk_test.json", "w"))
    print("ok", {k: v["user_id"] for k, v in out.items()})

asyncio.run(main())
