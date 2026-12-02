import { redirect } from "next/navigation";

/** Phase 1 route kept for bookmarks: the registry moved to /infrastructure/terrestrial in Phase 3. */
export default function AssetRegistryRedirect() {
  redirect("/infrastructure/terrestrial");
}
