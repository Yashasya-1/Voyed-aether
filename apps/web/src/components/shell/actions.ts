"use server";
import { cookies } from "next/headers";
import { revalidatePath } from "next/cache";
import { getSessionContext } from "@/lib/session";
import { ACTIVE_ORG_COOKIE } from "@/lib/supabase/cookies";

export async function setActiveOrganisation(form: FormData) {
  const ctx = await getSessionContext();
  const id = String(form.get("organisation_id") ?? "");
  if (!ctx || !ctx.memberships.some((m) => m.organisation_id === id)) return; // only orgs the user belongs to
  (await cookies()).set(ACTIVE_ORG_COOKIE, id, { httpOnly: true, sameSite: "lax", path: "/", secure: process.env.NODE_ENV === "production" });
  revalidatePath("/", "layout");
}
