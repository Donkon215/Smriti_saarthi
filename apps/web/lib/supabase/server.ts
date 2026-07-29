import { cookies } from "next/headers";
import type { Database } from "@/types/supabase";

export function createServiceClient() {
  return {
    from: (table: string) => ({
      select: (fields: string) => ({
        eq: (field: string, value: string) => ({
          single: async () => {
             return { data: { onboarding_completed: true } };
          }
        })
      })
    })
  } as any;
}

export async function createClient() {
  const cookieStore = await cookies();
  return {} as any;
}

