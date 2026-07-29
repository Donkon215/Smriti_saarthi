"use client";
import { useEffect, useState } from "react";
import { usePathname, useRouter } from "next/navigation";
import Link from "next/link";
import { signOut, useSession } from "next-auth/react";
import { LayoutDashboard, Key, BarChart2, Users, BookOpen, Settings, LogOut, Zap, Menu } from "lucide-react";
import { cn } from "@/lib/utils";
import { partnerApi } from "@/lib/api/partner-client";
import { Separator } from "@/components/ui/separator";
import { Button } from "@/components/ui/button";
import { Sheet, SheetContent, SheetTitle } from "@/components/ui/sheet";
import { BRAND } from "@/lib/brand";

const NAV = [
  { href: "/dashboard", label: "Dashboard",  icon: LayoutDashboard },
  { href: "/keys",      label: "API Keys",    icon: Key },
  { href: "/usage",     label: "Usage",       icon: BarChart2 },
  { href: "/students",  label: "Students",    icon: Users },
  { href: "/docs",      label: "Docs & SDK",  icon: BookOpen },
  { href: "/settings",  label: "Settings",    icon: Settings },
];

function SidebarContent({ pathname, onSignOut, onNavigate }: {
  pathname: string; onSignOut: () => void; onNavigate?: () => void;
}) {
  return (
    <>
      <div className="flex items-center gap-2 px-6 py-5">
        <Zap className="h-5 w-5 text-primary" />
        <span className="text-lg font-bold tracking-tight">{BRAND.publicName}</span>
        <span className="rounded-full bg-primary/10 px-2 py-0.5 text-[10px] font-semibold text-primary">
          Partners
        </span>
      </div>
      <nav className="flex-1 space-y-0.5 px-3">
        {NAV.map(({ href, label, icon: Icon }) => {
          const active = pathname === href || pathname.startsWith(href + "/");
          return (
            <Link key={href} href={href} onClick={onNavigate} className={cn(
              "flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors",
              active
                ? "bg-primary text-primary-foreground"
                : "text-muted-foreground hover:bg-accent hover:text-foreground",
            )}>
              <Icon className="h-4 w-4" />
              {label}
            </Link>
          );
        })}
      </nav>
      <div className="px-3 pb-4">
        <Separator className="mb-3" />
        <button onClick={onSignOut} className="flex w-full items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium text-muted-foreground hover:bg-accent hover:text-foreground">
          <LogOut className="h-4 w-4" />
          Sign out
        </button>
      </div>
    </>
  );
}

export default function PortalLayout({ children }: { children: React.ReactNode }) {
  const router   = useRouter();
  const pathname = usePathname();
  const { data: session, status } = useSession();
  const [ready, setReady]         = useState(false);
  const [validated, setValidated] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);

  useEffect(() => {
    if (status === "loading") return;
    if (!session) {
      router.replace("/login");
      return;
    }
    if (validated) {
      setReady(true);
      return;
    }
    partnerApi.validate()
      .then(() => {
        setValidated(true);
        setReady(true);
      })
      .catch(() => router.replace("/onboarding"));
  }, [pathname, router, session, status, validated]);

  async function handleSignOut() {
    await signOut({ callbackUrl: "/login" });
  }

  if (!ready) return null;

  return (
    <div className="flex h-screen overflow-hidden bg-background">
      {/* Desktop sidebar */}
      <aside className="hidden md:flex h-full w-60 flex-col border-r bg-card">
        <SidebarContent pathname={pathname} onSignOut={handleSignOut} />
      </aside>

      <div className="flex-1 flex flex-col overflow-hidden">
        {/* Mobile header */}
        <header className="md:hidden flex items-center justify-between border-b bg-card px-4 py-3">
          <div className="flex items-center gap-2">
            <Zap className="h-5 w-5 text-primary" />
            <span className="text-lg font-bold tracking-tight">{BRAND.publicName}</span>
            <span className="rounded-full bg-primary/10 px-2 py-0.5 text-[10px] font-semibold text-primary">
              Partners
            </span>
          </div>
          <Button variant="ghost" size="icon" onClick={() => setMobileOpen(true)} className="h-9 w-9">
            <Menu className="h-5 w-5" />
          </Button>
        </header>

        <Sheet open={mobileOpen} onOpenChange={setMobileOpen}>
          <SheetContent side="left" className="w-60 p-0 flex flex-col">
            <SheetTitle className="sr-only">Navigation</SheetTitle>
            <SidebarContent pathname={pathname} onSignOut={handleSignOut} onNavigate={() => setMobileOpen(false)} />
          </SheetContent>
        </Sheet>

        <main className="flex-1 overflow-y-auto bg-slate-50/70">{children}</main>
      </div>
    </div>
  );
}
