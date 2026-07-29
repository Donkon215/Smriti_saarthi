"use client";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { partnerApi } from "@/lib/api/partner-client";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { Badge } from "@/components/ui/badge";
import {
  BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid,
} from "recharts";
import { Activity, AlertCircle, BookOpen, KeyRound, RefreshCw, TrendingUp, Users, Zap } from "lucide-react";

export default function PartnerDashboard() {
  const usageQuery = useQuery({
    queryKey: ["partner-usage"],
    queryFn: () => partnerApi.usage(),
  });

  const studentsQuery = useQuery({
    queryKey: ["partner-students", 1],
    queryFn: () => partnerApi.students(1, 0),
  });

  const keysQuery = useQuery({
    queryKey: ["partner-keys"],
    queryFn: () => partnerApi.keys.list(),
  });

  const isLoading = usageQuery.isLoading || studentsQuery.isLoading || keysQuery.isLoading;
  const hasError = usageQuery.isError || studentsQuery.isError || keysQuery.isError;
  const usage = usageQuery.data;
  const students = studentsQuery.data;
  const keys = keysQuery.data;

  const topTool = [...(usage?.by_tool ?? [])].sort((a, b) => b.count - a.count)[0];
  const todayUtc = new Date().toISOString().slice(0, 10);
  const todayCalls = usage?.by_day?.find(({ date }) => date === todayUtc)?.count ?? 0;
  const activeKeyCount = keys?.keys?.filter((key) => key.is_active).length ?? 0;

  if (isLoading) {
    return (
      <div className="p-4 sm:p-6 lg:p-8 space-y-6">
        <Skeleton className="h-8 w-48" />
        <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
          {Array.from({ length: 4 }).map((_, i) => <Skeleton key={i} className="h-28" />)}
        </div>
        <Skeleton className="h-64" />
      </div>
    );
  }

  if (hasError) {
    return (
      <div className="p-4 sm:p-6 lg:p-8 space-y-6">
        <h1 className="text-2xl font-bold">Dashboard</h1>
        <Card className="border-destructive/40">
          <CardContent className="flex flex-col items-center justify-center gap-4 py-16 text-center">
            <AlertCircle className="h-8 w-8 text-destructive" />
            <div className="space-y-1">
              <p className="font-medium">Unable to load dashboard metrics</p>
              <p className="text-sm text-muted-foreground">
                Check the API service and your session, then try again.
              </p>
            </div>
            <Button
              variant="outline"
              onClick={() => void Promise.all([
                usageQuery.refetch(),
                studentsQuery.refetch(),
                keysQuery.refetch(),
              ])}
            >
              <RefreshCw className="h-4 w-4" />
              Retry
            </Button>
          </CardContent>
        </Card>
      </div>
    );
  }

  const stats = [
    {
      label: "Total API Calls",
      value: (usage?.total_calls ?? 0).toLocaleString(),
      icon: Activity,
      sub: `${todayCalls} today`,
    },
    {
      label: "Active Students",
      value: (students?.total ?? 0).toLocaleString(),
      icon: Users,
      sub: "across all keys",
    },
    {
      label: "Tokens Used",
      value: ((usage?.tokens_used ?? 0) / 1000).toFixed(1) + "K",
      icon: Zap,
      sub: "this period",
    },
    {
      label: "Top Feature",
      value: topTool?.tool ?? "—",
      icon: TrendingUp,
      sub: topTool ? `${topTool.count} calls` : "no data yet",
    },
  ];

  return (
    <div className="p-4 sm:p-6 lg:p-8 space-y-6">
      <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-3">
        <h1 className="text-2xl font-bold">Dashboard</h1>
        <Badge variant="secondary">{activeKeyCount} active keys</Badge>
      </div>

      {activeKeyCount === 0 ? (
        <Card>
          <CardContent className="flex flex-col items-start justify-between gap-4 py-6 sm:flex-row sm:items-center">
            <div className="flex items-start gap-3">
              <KeyRound className="mt-0.5 h-5 w-5 text-primary" />
              <div>
                <p className="font-medium">Create your first API key</p>
                <p className="text-sm text-muted-foreground">
                  Analytics begin after your first authenticated MCP tool call.
                </p>
              </div>
            </div>
            <Button asChild>
              <Link href="/keys">Create API Key</Link>
            </Button>
          </CardContent>
        </Card>
      ) : usage?.total_calls === 0 ? (
        <Card>
          <CardContent className="flex flex-col items-start justify-between gap-4 py-6 sm:flex-row sm:items-center">
            <div className="flex items-start gap-3">
              <BookOpen className="mt-0.5 h-5 w-5 text-primary" />
              <div>
                <p className="font-medium">Make your first API call</p>
                <p className="text-sm text-muted-foreground">
                  Follow the integration guide to start recording usage and students.
                </p>
              </div>
            </div>
            <Button asChild variant="outline">
              <Link href="/docs">Open Docs</Link>
            </Button>
          </CardContent>
        </Card>
      ) : null}

      {/* Stat cards */}
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        {stats.map(({ label, value, icon: Icon, sub }) => (
          <Card key={label}>
            <CardHeader className="flex flex-row items-center justify-between pb-2">
              <CardTitle className="text-sm font-medium text-muted-foreground">{label}</CardTitle>
              <Icon className="h-4 w-4 text-muted-foreground" />
            </CardHeader>
            <CardContent>
              <p className="text-2xl font-bold">{value}</p>
              <p className="text-xs text-muted-foreground mt-1">{sub}</p>
            </CardContent>
          </Card>
        ))}
      </div>

      {/* Calls per day chart */}
      <Card>
        <CardHeader>
          <CardTitle className="text-base">API Calls — Last 30 Days</CardTitle>
        </CardHeader>
        <CardContent>
          {(usage?.by_day?.length ?? 0) === 0 ? (
            <div className="flex h-48 items-center justify-center text-sm text-muted-foreground">
              No usage data yet. Make your first API call to see analytics.
            </div>
          ) : (
            <ResponsiveContainer width="100%" height={200}>
              <BarChart data={usage?.by_day ?? []} margin={{ left: -20 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="hsl(var(--border))" />
                <XAxis
                  dataKey="date"
                  tick={{ fontSize: 11 }}
                  tickFormatter={(d) => d.slice(5)}
                  stroke="hsl(var(--muted-foreground))"
                />
                <YAxis tick={{ fontSize: 11 }} stroke="hsl(var(--muted-foreground))" />
                <Tooltip
                  contentStyle={{
                    background: "hsl(var(--card))",
                    border: "1px solid hsl(var(--border))",
                    borderRadius: "8px",
                    fontSize: 12,
                  }}
                />
                <Bar dataKey="count" fill="hsl(var(--primary))" radius={[4, 4, 0, 0]} name="Calls" />
              </BarChart>
            </ResponsiveContainer>
          )}
        </CardContent>
      </Card>

      {/* Tool breakdown */}
      {(usage?.by_tool?.length ?? 0) > 0 && (
        <Card>
          <CardHeader>
            <CardTitle className="text-base">Calls by Feature</CardTitle>
          </CardHeader>
          <CardContent className="space-y-3">
            {[...(usage?.by_tool ?? [])].sort((a, b) => b.count - a.count).map(({ tool, count }) => {
              const pct = Math.round((count / (usage?.total_calls || 1)) * 100);
              return (
                <div key={tool} className="space-y-1">
                  <div className="flex justify-between text-sm">
                    <span className="font-medium capitalize">{tool.replace("_", " ")}</span>
                    <span className="text-muted-foreground">{count.toLocaleString()} ({pct}%)</span>
                  </div>
                  <div className="h-2 rounded-full bg-muted overflow-hidden">
                    <div className="h-full rounded-full bg-primary transition-all" style={{ width: `${pct}%` }} />
                  </div>
                </div>
              );
            })}
          </CardContent>
        </Card>
      )}
    </div>
  );
}
