import React, { useEffect, useState } from 'react';
import { PageHeader, StatCard } from '@/components/primitives';
import { api } from '@/lib/api';
import { Tabs, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table';
import { Phone, Video, Send, ClipboardList, BarChart3, Receipt, Users } from 'lucide-react';
import { BarChart, Bar, LineChart, Line, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid, Legend } from 'recharts';

export default function AnalyticsPage() {
  const [scope, setScope] = useState('week');
  const [start, setStart] = useState('');
  const [end, setEnd] = useState('');
  const [companyId, setCompanyId] = useState('all');
  const [companies, setCompanies] = useState([]);
  const [data, setData] = useState(null);

  useEffect(() => { api.get('/companies').then((r) => setCompanies(r.data)); }, []);
  useEffect(() => {
    const params = new URLSearchParams({ scope });
    if (companyId !== 'all') params.set('company_id', companyId);
    if (scope === 'custom' && start && end) { params.set('start', start); params.set('end', end); }
    api.get(`/analytics/summary?${params.toString()}`).then((r) => setData(r.data));
  }, [scope, companyId, start, end]);

  if (!data) return null;

  return (
    <>
      <PageHeader
        title="Analytics & Efficiency"
        description="Track calls, interviews, onboardings and payroll runs across your HR team. Filter by date range, company or staff."
        actions={
          <Tabs value={scope} onValueChange={setScope}>
            <TabsList data-testid="analytics-scope">
              <TabsTrigger value="today">Today</TabsTrigger>
              <TabsTrigger value="week">Week</TabsTrigger>
              <TabsTrigger value="month">Month</TabsTrigger>
              <TabsTrigger value="custom">Custom</TabsTrigger>
            </TabsList>
          </Tabs>
        }
      >
        <div className="flex items-end gap-3 flex-wrap">
          {scope === 'custom' && (
            <>
              <div className="space-y-1"><Label className="text-xs">Start</Label><Input type="date" value={start} onChange={(e) => setStart(e.target.value)} className="h-9" data-testid="analytics-start" /></div>
              <div className="space-y-1"><Label className="text-xs">End</Label><Input type="date" value={end} onChange={(e) => setEnd(e.target.value)} className="h-9" data-testid="analytics-end" /></div>
            </>
          )}
          <div className="space-y-1">
            <Label className="text-xs">Company</Label>
            <Select value={companyId} onValueChange={setCompanyId}>
              <SelectTrigger className="h-9 w-56" data-testid="analytics-company"><SelectValue /></SelectTrigger>
              <SelectContent>
                <SelectItem value="all">All companies</SelectItem>
                {companies.map((c) => <SelectItem key={c.id} value={c.id}>{c.name}</SelectItem>)}
              </SelectContent>
            </Select>
          </div>
          <p className="text-xs text-muted-foreground">{data.range?.start} → {data.range?.end}</p>
        </div>
      </PageHeader>

      <div className="px-4 sm:px-6 lg:px-8 py-6 space-y-6">
        <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-3">
          <StatCard label="Calls" value={data.kpis.calls} icon={Phone} tone="primary" />
          <StatCard label="Interviews" value={data.kpis.interviews} icon={Video} tone="good" />
          <StatCard label="Emails" value={data.kpis.emails} icon={Send} />
          <StatCard label="Stage changes" value={data.kpis.stage_changes} icon={ClipboardList} />
          <StatCard label="Onboarding steps" value={data.kpis.onboardings} icon={Users} />
          <StatCard label="Payroll runs" value={data.kpis.payroll_runs} icon={Receipt} />
          <StatCard label="Jobs created" value={data.kpis.jobs_created || 0} icon={Users} />
          <StatCard label="Jobs approved" value={data.kpis.jobs_approved || 0} icon={ClipboardList} tone="good" />
          <StatCard label="Jobs closed" value={data.kpis.jobs_closed || 0} icon={Receipt} tone="primary" />
          <StatCard label="Avg days to close" value={data.kpis.avg_days_to_close != null ? `${data.kpis.avg_days_to_close}d` : '—'} icon={Send} />
        </div>

        <div className="grid lg:grid-cols-2 gap-4">
          <div className="rounded-xl border bg-card p-4">
            <h3 className="font-display font-semibold">Activity per day</h3>
            <div className="h-72 mt-2">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={data.per_day}>
                  <CartesianGrid strokeDasharray="3 3" stroke="hsl(var(--border))" />
                  <XAxis dataKey="date" tickLine={false} axisLine={false} fontSize={11} stroke="hsl(var(--muted-foreground))" />
                  <YAxis tickLine={false} axisLine={false} fontSize={11} allowDecimals={false} stroke="hsl(var(--muted-foreground))" />
                  <Tooltip contentStyle={{ background: 'hsl(var(--card))', borderColor: 'hsl(var(--border))', borderRadius: 8, fontSize: 12 }} />
                  <Legend wrapperStyle={{ fontSize: 12 }} />
                  <Line type="monotone" dataKey="calls" stroke="hsl(var(--chart-1))" strokeWidth={2} dot={false} />
                  <Line type="monotone" dataKey="interviews" stroke="hsl(var(--chart-3))" strokeWidth={2} dot={false} />
                  <Line type="monotone" dataKey="emails" stroke="hsl(var(--chart-2))" strokeWidth={2} dot={false} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          </div>

          <div className="rounded-xl border bg-card p-4">
            <h3 className="font-display font-semibold">Per staff efficiency</h3>
            <div className="h-72 mt-2">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data.per_staff}>
                  <CartesianGrid strokeDasharray="3 3" stroke="hsl(var(--border))" />
                  <XAxis dataKey="actor_name" tickLine={false} axisLine={false} fontSize={11} stroke="hsl(var(--muted-foreground))" />
                  <YAxis tickLine={false} axisLine={false} fontSize={11} allowDecimals={false} stroke="hsl(var(--muted-foreground))" />
                  <Tooltip contentStyle={{ background: 'hsl(var(--card))', borderColor: 'hsl(var(--border))', borderRadius: 8, fontSize: 12 }} />
                  <Legend wrapperStyle={{ fontSize: 12 }} />
                  <Bar dataKey="calls" stackId="a" fill="hsl(var(--chart-1))" />
                  <Bar dataKey="interviews" stackId="a" fill="hsl(var(--chart-3))" />
                  <Bar dataKey="emails" stackId="a" fill="hsl(var(--chart-2))" />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>
        </div>

        <div>
          <h3 className="font-display font-semibold">HR staff leaderboard</h3>
          <div className="rounded-xl border bg-card overflow-hidden mt-2">
            <Table>
              <TableHeader><TableRow>
                <TableHead>Staff</TableHead><TableHead className="text-right">Calls</TableHead><TableHead className="text-right">Interviews</TableHead><TableHead className="text-right">Emails</TableHead><TableHead className="text-right">Stage changes</TableHead><TableHead className="text-right">Jobs created</TableHead><TableHead className="text-right">Jobs closed</TableHead><TableHead className="text-right">Total actions</TableHead>
              </TableRow></TableHeader>
              <TableBody>
                {data.per_staff.length === 0 && <TableRow><TableCell colSpan={8} className="text-center py-6 text-muted-foreground">No activity yet in this range.</TableCell></TableRow>}
                {data.per_staff.sort((a, b) => b.total - a.total).map((s) => (
                  <TableRow key={s.actor_id} data-testid={`staff-row-${s.actor_id}`}>
                    <TableCell className="font-medium">{s.actor_name}</TableCell>
                    <TableCell className="text-right tabular-nums">{s.calls}</TableCell>
                    <TableCell className="text-right tabular-nums">{s.interviews}</TableCell>
                    <TableCell className="text-right tabular-nums">{s.emails}</TableCell>
                    <TableCell className="text-right tabular-nums">{s.stage_changes}</TableCell>
                    <TableCell className="text-right tabular-nums">{s.jobs_created || 0}</TableCell>
                    <TableCell className="text-right tabular-nums">{s.jobs_closed || 0}</TableCell>
                    <TableCell className="text-right tabular-nums font-medium">{s.total}</TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </div>
        </div>
      </div>
    </>
  );
}
