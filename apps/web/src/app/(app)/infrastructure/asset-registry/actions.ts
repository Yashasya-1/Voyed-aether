"use server";
import { revalidatePath } from "next/cache";
import { getSessionContext } from "@/lib/session";
import { createSupabaseServerClient } from "@/lib/supabase/server";

export interface AssetFormState { error?: string; ok?: string }

const WRITERS = ["super_admin", "org_admin", "analyst"];

function num(v: FormDataEntryValue | null): number | null {
  const s = String(v ?? "").trim();
  if (!s) return null;
  const n = Number(s);
  return Number.isFinite(n) ? n : NaN;
}

export async function createAsset(_: AssetFormState, form: FormData): Promise<AssetFormState> {
  const ctx = await getSessionContext();
  if (!ctx || !ctx.role || !WRITERS.includes(ctx.role)) return { error: "Your role cannot register assets." };
  const organisation_id = String(form.get("organisation_id") ?? ctx.activeOrgId ?? "");
  const name = String(form.get("name") ?? "").trim();
  const category = String(form.get("category") ?? "");
  const lat = num(form.get("latitude"));
  const lon = num(form.get("longitude"));
  const elevation = num(form.get("elevation_m"));
  const criticality = num(form.get("criticality"));
  if (!organisation_id) return { error: "Select an organisation." };
  if (!name || name.length > 200) return { error: "Name is required (max 200 characters)." };
  if (!category) return { error: "Select a category." };
  if ((lat === null) !== (lon === null)) return { error: "Provide both latitude and longitude, or neither." };
  if (lat !== null && (Number.isNaN(lat) || lat < -90 || lat > 90)) return { error: "Latitude must be between −90 and 90." };
  if (lon !== null && (Number.isNaN(lon) || lon < -180 || lon > 180)) return { error: "Longitude must be between −180 and 180." };
  if (elevation !== null && Number.isNaN(elevation)) return { error: "Elevation must be a number (metres)." };
  if (criticality !== null && (Number.isNaN(criticality) || criticality < 1 || criticality > 5 || !Number.isInteger(criticality))) return { error: "Criticality must be an integer from 1 to 5." };

  const supabase = (await createSupabaseServerClient())!;
  // RLS verifies that the user may write to this organisation; created_by must equal auth.uid().
  const { error } = await supabase.from("infrastructure_assets").insert({
    organisation_id, name, category, created_by: ctx.userId,
    location: lat !== null && lon !== null ? `SRID=4326;POINT(${lon} ${lat})` : null,
    elevation_m: elevation, criticality, description: String(form.get("description") ?? "").trim() || null,
  });
  if (error) return { error: error.code === "42501" ? "Permission denied for this organisation." : `Could not save asset: ${error.message}` };
  revalidatePath("/infrastructure/asset-registry");
  revalidatePath("/dashboard");
  return { ok: `Registered “${name}”.` };
}

export async function archiveAsset(form: FormData) {
  const ctx = await getSessionContext();
  if (!ctx || !ctx.role || !WRITERS.includes(ctx.role)) return;
  const supabase = (await createSupabaseServerClient())!;
  await supabase.from("infrastructure_assets").update({ status: "archived", archived_at: new Date().toISOString() }).eq("id", String(form.get("id")));
  revalidatePath("/infrastructure/asset-registry");
  revalidatePath("/dashboard");
}
