import NextAuth from "next-auth";
import Credentials from "next-auth/providers/credentials";
import Google from "next-auth/providers/google";
import { createClient } from "@supabase/supabase-js";

function getSupabaseAuthClient() {
  const url = process.env.NEXT_PUBLIC_SUPABASE_URL;
  const anonKey = process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY;
  if (!url || !anonKey) {
    throw new Error(
      "NEXT_PUBLIC_SUPABASE_URL and NEXT_PUBLIC_SUPABASE_ANON_KEY are required"
    );
  }
  return createClient(url, anonKey, { auth: { persistSession: false } });
}

const googleEnabled = Boolean(
  process.env.GOOGLE_CLIENT_ID && process.env.GOOGLE_CLIENT_SECRET
);

export const { handlers, auth, signIn, signOut } = NextAuth({
  trustHost: true,
  providers: [
    Credentials({
      credentials: {
        email: { label: "Email", type: "email" },
        password: { label: "Password", type: "password" },
      },
      async authorize(credentials) {
        if (!credentials?.email || !credentials?.password) return null;
        const supabase = getSupabaseAuthClient();
        const { data, error } = await supabase.auth.signInWithPassword({
          email: credentials.email as string,
          password: credentials.password as string,
        });
        if (error || !data.session) return null;
        return {
          id: data.session.user.id,
          email: data.session.user.email,
          name: data.session.user.user_metadata?.full_name ?? null,
          image: data.session.user.user_metadata?.avatar_url ?? null,
          supabaseAccessToken: data.session.access_token,
          supabaseRefreshToken: data.session.refresh_token,
          supabaseExpiresAt: data.session.expires_at ?? 0,
        };
      },
    }),
    ...(googleEnabled
      ? [
          Google({
            clientId: process.env.GOOGLE_CLIENT_ID!,
            clientSecret: process.env.GOOGLE_CLIENT_SECRET!,
            authorization: {
              params: {
                prompt: "select_account",
                access_type: "offline",
                response_type: "code",
              },
            },
          }),
        ]
      : []),
  ],

  callbacks: {
    async jwt({ token, account, user }) {
      if (account?.provider === "credentials" && user) {
        const authUser = user as typeof user & {
          supabaseAccessToken?: string;
          supabaseRefreshToken?: string;
          supabaseExpiresAt?: number;
        };
        token.supabaseAccessToken = authUser.supabaseAccessToken;
        token.supabaseRefreshToken = authUser.supabaseRefreshToken;
        token.supabaseUserId = authUser.id;
        token.supabaseExpiresAt = authUser.supabaseExpiresAt ?? 0;
        return token;
      }

      if (account?.provider === "google" && account.id_token) {
        const supabase = getSupabaseAuthClient();
        const { data, error } = await supabase.auth.signInWithIdToken({
          provider: "google",
          token: account.id_token,
        });
        if (error || !data.session) {
          throw new Error(`Supabase sign-in failed: ${error?.message}`);
        }
        token.supabaseAccessToken = data.session.access_token;
        token.supabaseRefreshToken = data.session.refresh_token;
        token.supabaseUserId = data.session.user.id;
        token.supabaseExpiresAt = data.session.expires_at ?? 0;
        return token;
      }

      const expiresAt = token.supabaseExpiresAt ?? 0;
      if (Date.now() / 1000 < expiresAt - 60) return token;

      if (token.supabaseRefreshToken) {
        const supabase = getSupabaseAuthClient();
        const { data, error } = await supabase.auth.refreshSession({
          refresh_token: token.supabaseRefreshToken,
        });
        if (!error && data.session) {
          token.supabaseAccessToken = data.session.access_token;
          token.supabaseRefreshToken = data.session.refresh_token;
          token.supabaseExpiresAt = data.session.expires_at ?? 0;
          token.error = undefined;
        } else {
          token.supabaseAccessToken = undefined;
          token.error = "RefreshTokenError";
        }
      }
      return token;
    },

    async session({ session, token }) {
      session.supabaseAccessToken = token.supabaseAccessToken ?? null;
      session.user.id = token.supabaseUserId ?? "";
      if (token.error) session.error = token.error;
      return session;
    },
  },

  pages: {
    signIn: "/login",
    error: "/login",
  },
});
