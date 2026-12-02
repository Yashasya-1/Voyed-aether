"""Administrative actions that require the service-role key.

Public sign-up is disabled in Supabase; users join only by invitation from a
super administrator or an organisation administrator (for their own org).
"""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, EmailStr, Field

from ..config import Settings, get_settings
from ..errors import forbidden
from ..security import CurrentUser, get_current_user
from ..supabase_rest import SupabaseRest

router = APIRouter(prefix="/v1/admin", tags=["admin"])


class InvitationIn(BaseModel):
    email: EmailStr
    organisation_id: str = Field(pattern=r"^[0-9a-fA-F-]{36}$")
    role: Literal["org_admin", "analyst", "viewer"] = "viewer"
    full_name: str | None = Field(None, max_length=160)


@router.post("/invitations", status_code=201)
async def invite_user(body: InvitationIn, user: CurrentUser = Depends(get_current_user),
                      settings: Settings = Depends(get_settings)):
    # Server-side authorisation (the database enforces the same rule via RLS).
    if not (user.is_super_admin or user.org_role(body.organisation_id) == "org_admin"):
        raise forbidden("Only a super administrator or an administrator of this organisation can invite members.")
    rest = SupabaseRest(settings)
    invited = await rest.admin_invite(body.email, f"{settings.public_site_url.rstrip('/')}/auth/confirm?next=/update-password",
                                      {"full_name": body.full_name} if body.full_name else {})
    new_user_id = invited.get("id") or (invited.get("user") or {}).get("id")
    await rest.admin_insert("organisation_memberships",
                            {"organisation_id": body.organisation_id, "user_id": new_user_id, "role": body.role, "invited_by": user.id},
                            upsert=True)
    await rest.admin_insert("audit_logs", {"organisation_id": body.organisation_id, "actor_id": user.id,
                                           "action": "member.invite", "target_table": "organisation_memberships",
                                           "target_id": new_user_id, "details": {"role": body.role}})
    return {"user_id": new_user_id, "email": body.email, "organisation_id": body.organisation_id, "role": body.role}
