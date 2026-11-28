import re

from fastapi import APIRouter, Depends, HTTPException

from lib.auth import IN_ENV, RANK, ROLES, current_member, effective_role, require_role
from lib.db import db
from models.schemas import Me, RoleIn, UtenteOut, UtentiOut

router = APIRouter()


@router.get("/me", response_model=Me)
async def me(member: dict = Depends(current_member)):
    ref = None
    if member.get("email"):
        r = await db.referenti.find_one({"email": {"$regex": f"^{re.escape(member['email'])}$", "$options": "i"}}, {"_id": 0, "nome": 1})
        ref = (r or {}).get("nome")
    return Me(**{k: v for k, v in member.items() if k in Me.model_fields}, referente=ref)


@router.get("/users", response_model=UtentiOut)
async def list_users(admin: dict = Depends(require_role("admin"))):
    people = await db.users.find(IN_ENV, {"_id": 0}).sort("email", 1).to_list(1000)
    return UtentiOut(
        roles=[r for r in ROLES if RANK[r] <= RANK[admin["role"]]],
        users=[UtenteOut(user_id=p["user_id"], email=p.get("email"), name=p.get("name"),
                         role=effective_role(p.get("role"))) for p in people],
    )


@router.patch("/users/{user_id}/role", response_model=UtenteOut)
async def set_role(user_id: str, body: RoleIn, admin: dict = Depends(require_role("admin"))):
    if body.role not in ROLES or RANK[body.role] > RANK[admin["role"]]:
        raise HTTPException(status_code=403, detail="Non autorizzato")
    target = await db.users.find_one({"user_id": user_id, **IN_ENV}, {"_id": 0})
    if target is None:
        raise HTTPException(status_code=404, detail="Utente non trovato")
    if (effective_role(target.get("role")) == "admin" and body.role != "admin"
            and await db.users.count_documents({"role": "admin", **IN_ENV}) <= 1):
        raise HTTPException(status_code=409, detail="Deve restare almeno un amministratore")
    await db.users.update_one({"user_id": user_id}, {"$set": {"role": body.role}})
    return UtenteOut(user_id=user_id, email=target.get("email"), name=target.get("name"), role=body.role)
