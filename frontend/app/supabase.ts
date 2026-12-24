import { createClient, type SupabaseClient } from "@supabase/supabase-js";

let client: SupabaseClient | undefined;

const url = process.env.NEXT_PUBLIC_SUPABASE_URL;
const key = process.env.NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY;
export const signInConfigured = Boolean(url && key);

export function browserSupabase() {
  if (!url || !key) throw new Error("Supabase sign-in is not configured.");
  return client ??= createClient(url, key);
}

// Only register when Supabase will create the session without sending a confirmation email.
export async function passwordSignupEnabled() {
  if (!url || !key) throw new Error("Supabase is not configured.");
  const response = await fetch(new URL("/auth/v1/settings", url), {
    headers: { apikey: key },
    cache: "no-store",
  });
  if (!response.ok) throw new Error("Could not check Supabase Auth settings.");
  const settings = await response.json();
  return settings.mailer_autoconfirm === true;
}

export async function preferenceHeaders(userId: string) {
  const { data: { session }, error } = await browserSupabase().auth.getSession();
  if (error || !session || session.user.id !== userId) {
    throw new Error("Sign in again to access your preferences.");
  }
  return { Authorization: `Bearer ${session.access_token}`, "Content-Type": "application/json" };
}
