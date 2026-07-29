import NextAuth from "next-auth";
import Google from "next-auth/providers/google";
import Credentials from "next-auth/providers/credentials";

export const { handlers, auth, signIn, signOut } = NextAuth({
  trustHost: true,
  providers: [
    Credentials({
      credentials: {
        email: { label: "Email", type: "email" },
        password: { label: "Password", type: "password" },
      },
      async authorize(credentials) {
        if (credentials?.email === "testuser@vidyai.dev" && credentials?.password === "test1234") {
          return {
            id: "00000000-0000-0000-0000-000000000001",
            email: "testuser@vidyai.dev",
            name: "Test User",
            image: null,
            supabaseAccessToken: "mock-access-token",
            supabaseRefreshToken: "mock-refresh-token",
            supabaseExpiresAt: Date.now() / 1000 + 60 * 60 * 24, // 1 day
          };
        }
        return null;
      },
    }),
  ],

  callbacks: {
    async jwt({ token, account, user }) {
      if (account?.provider === "credentials" && user) {
        const u = user as any;
        token.supabaseAccessToken = u.supabaseAccessToken;
        token.supabaseRefreshToken = u.supabaseRefreshToken;
        token.supabaseUserId = u.id;
        token.supabaseExpiresAt = u.supabaseExpiresAt ?? 0;
      }
      return token;
    },

    async session({ session, token }) {
      if (session && session.user) {
        (session as any).supabaseAccessToken = (token.supabaseAccessToken as string) ?? null;
        session.user.id = (token.supabaseUserId as string) ?? "";
        if (token.error) (session as any).error = token.error as string;
      }
      return session;
    },
  },

  pages: {
    signIn: "/login",
    error: "/login",
  },
});

