import React, { useEffect, useState } from 'react';
import { useParams } from 'react-router-dom';
import { PageHeader, EmptyState, StatCard } from '@/components/primitives';
import { api } from '@/lib/api';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Table, TableHeader, TableRow, TableHead, TableBody, TableCell } from '@/components/ui/table';
import { Tabs, TabsList, TabsTrigger, TabsContent } from '@/components/ui/tabs';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger, DialogFooter, DialogDescription } from '@/components/ui/dialog';
import { Card } from '@/components/ui/card';
import { Switch } from '@/components/ui/switch';
import { toast } from 'sonner';
import { PlusCircle, Wallet, Play, Printer, Trash2, FileSpreadsheet, Receipt } from 'lucide-react';
import { fmtINR, monthName } from '@/lib/format';
import { useNavigate } from 'react-router-dom';

function EmployeeDialog({ companyId, employee, onSaved }) {
  const [open, setOpen] = useState(false);
  const [f, setF] = useState({
    name: '', email: '', employee_code: '', role: '', pan: '', bank_account: '', bank_ifsc: '', bank_name: '',
    basic: 30000, hra: 15000, special_allowance: 12000, other_allowance: 3000, bonus: 0,
    annual_ctc: 720000, pf_applicable: true, esi_applicable: false, tds_regime: 'new', pt_applicable: true, active: true,
  });

  useEffect(() => {
    if (employee) {
      setF({
        ...employee,
        basic: employee.salary_structure?.basic || 0,
        hra: employee.salary_structure?.hra || 0,
        special_allowance: employee.salary_structure?.special_allowance || 0,
        other_allowance: employee.salary_structure?.other_allowance || 0,
        bonus: employee.salary_structure?.bonus || 0,
      });
    }
  }, [employee]);

  const submit = async () => {
    const payload = {
      company_id: companyId,
      name: f.name, email: f.email, employee_code: f.employee_code, role: f.role, pan: f.pan,
      bank_account: f.bank_account, bank_ifsc: f.bank_ifsc, bank_name: f.bank_name,
      salary_structure: { basic: +f.basic, hra: +f.hra, special_allowance: +f.special_allowance, other_allowance: +f.other_allowance, bonus: +f.bonus },
      annual_ctc: +f.annual_ctc, pf_applicable: !!f.pf_applicable, esi_applicable: !!f.esi_applicable,
      tds_regime: f.tds_regime, pt_applicable: !!f.pt_applicable, active: !!f.active,
    };
    try {
      if (employee) await api.patch(`/payroll/employees/${employee.id}`, payload);
      else await api.post('/payroll/employees', payload);
      toast.success('Saved'); setOpen(false); onSaved && onSaved();
    } catch (e) { toast.error(e?.response?.data?.detail || 'Failed'); }
  };

  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild>{employee ? <Button size="sm" variant="ghost" data-testid={`edit-employee-${employee.id}`}>Edit</Button> : <Button data-testid="add-payroll-employee"><PlusCircle className="h-4 w-4 mr-2" />Add employee</Button>}</DialogTrigger>
      <DialogContent className="max-w-3xl">
        <DialogHeader><DialogTitle>{employee ? 'Edit employee' : 'Add payroll employee'}</DialogTitle><DialogDescription>Salary structure, statutory flags and bank details for India payroll.</DialogDescription></DialogHeader>
        <div className="grid md:grid-cols-2 gap-3 max-h-[70vh] overflow-y-auto pr-1">
          <div className="space-y-1.5"><Label>Full name</Label><Input value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} data-testid="emp-name" /></div>
          <div className="space-y-1.5"><Label>Email</Label><Input value={f.email} onChange={(e) => setF({ ...f, email: e.target.value })} /></div>
          <div className="space-y-1.5"><Label>Employee code</Label><Input value={f.employee_code} onChange={(e) => setF({ ...f, employee_code: e.target.value })} /></div>
          <div className="space-y-1.5"><Label>Role</Label><Input value={f.role} onChange={(e) => setF({ ...f, role: e.target.value })} /></div>
          <div className="space-y-1.5"><Label>PAN</Label><Input value={f.pan} onChange={(e) => setF({ ...f, pan: e.target.value })} /></div>
          <div className="space-y-1.5"><Label>Bank name</Label><Input value={f.bank_name} onChange={(e) => setF({ ...f, bank_name: e.target.value })} /></div>
          <div className="space-y-1.5"><Label>Bank account</Label><Input value={f.bank_account} onChange={(e) => setF({ ...f, bank_account: e.target.value })} /></div>
          <div className="space-y-1.5"><Label>IFSC</Label><Input value={f.bank_ifsc} onChange={(e) => setF({ ...f, bank_ifsc: e.target.value })} /></div>

          <div className="md:col-span-2 pt-2 border-t"><p className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">Salary structure (monthly)</p></div>
          <div className="space-y-1.5"><Label>Basic</Label><Input type="number" value={f.basic} onChange={(e) => setF({ ...f, basic: e.target.value })} /></div>
          <div className="space-y-1.5"><Label>HRA</Label><Input type="number" value={f.hra} onChange={(e) => setF({ ...f, hra: e.target.value })} /></div>
          <div className="space-y-1.5"><Label>Special allowance</Label><Input type="number" value={f.special_allowance} onChange={(e) => setF({ ...f, special_allowance: e.target.value })} /></div>
          <div className="space-y-1.5"><Label>Other allowance</Label><Input type="number" value={f.other_allowance} onChange={(e) => setF({ ...f, other_allowance: e.target.value })} /></div>
          <div className="space-y-1.5"><Label>Bonus</Label><Input type="number" value={f.bonus} onChange={(e) => setF({ ...f, bonus: e.target.value })} /></div>
          <div className="space-y-1.5"><Label>Annual CTC</Label><Input type="number" value={f.annual_ctc} onChange={(e) => setF({ ...f, annual_ctc: e.target.value })} /></div>

          <div className="md:col-span-2 pt-2 border-t"><p className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">Statutory flags</p></div>
          <label className="flex items-center justify-between rounded-lg border p-2"><span className="text-sm">PF applicable</span><Switch checked={f.pf_applicable} onCheckedChange={(v) => setF({ ...f, pf_applicable: v })} /></label>
          <label className="flex items-center justify-between rounded-lg border p-2"><span className="text-sm">ESI applicable</span><Switch checked={f.esi_applicable} onCheckedChange={(v) => setF({ ...f, esi_applicable: v })} /></label>
          <label className="flex items-center justify-between rounded-lg border p-2"><span className="text-sm">Professional tax</span><Switch checked={f.pt_applicable} onCheckedChange={(v) => setF({ ...f, pt_applicable: v })} /></label>
          <div className="space-y-1.5"><Label>TDS regime</Label><Select value={f.tds_regime} onValueChange={(v) => setF({ ...f, tds_regime: v })}><SelectTrigger><SelectValue /></SelectTrigger><SelectContent><SelectItem value="new">New (FY 25-26)</SelectItem><SelectItem value="old">Old</SelectItem></SelectContent></Select></div>
          <label className="flex items-center justify-between rounded-lg border p-2 md:col-span-2"><span className="text-sm">Active</span><Switch checked={f.active} onCheckedChange={(v) => setF({ ...f, active: v })} /></label>
        </div>
        <DialogFooter><Button variant="outline" onClick={() => setOpen(false)}>Cancel</Button><Button onClick={submit} data-testid="emp-save">Save</Button></DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

export default function PayrollPage() {
  const { companyId } = useParams();
  const navigate = useNavigate();
  const [company, setCompany] = useState(null);
  const [employees, setEmployees] = useState([]);
  const [runs, setRuns] = useState([]);
  const [tab, setTab] = useState('employees');
  const [month, setMonth] = useState(new Date().getMonth() + 1);
  const [year, setYear] = useState(new Date().getFullYear());
  const [running, setRunning] = useState(false);

  const load = async () => {
    const [e, r] = await Promise.all([
      api.get(`/payroll/employees?company_id=${companyId}`),
      api.get(`/payroll/runs?company_id=${companyId}`),
    ]);
    setEmployees(e.data); setRuns(r.data);
  };
  useEffect(() => { api.get(`/companies/${companyId}`).then((r) => setCompany(r.data)); load(); }, [companyId]);

  const del = async (id) => { if (!window.confirm('Delete employee?')) return; await api.delete(`/payroll/employees/${id}`); load(); };

  const runPayroll = async () => {
    setRunning(true);
    try {
      const r = await api.post('/payroll/runs', { company_id: companyId, month: +month, year: +year });
      toast.success(`Payroll finalized • Net payout ${fmtINR(r.data.totals.net_pay)}`);
      setTab('runs'); load();
    } catch (e) { toast.error(e?.response?.data?.detail || 'Run failed'); }
    finally { setRunning(false); }
  };

  const delRun = async (id) => { if (!window.confirm('Delete this payroll run?')) return; await api.delete(`/payroll/runs/${id}`); load(); };

  const totalSalary = employees.reduce((s, e) => s + ((e.salary_structure?.basic||0) + (e.salary_structure?.hra||0) + (e.salary_structure?.special_allowance||0) + (e.salary_structure?.other_allowance||0) + (e.salary_structure?.bonus||0)), 0);

  return (
    <>
      <PageHeader
        title={`${company?.name || '…'} · Payroll (India)`}
        description="Employee salary structures, PF/ESI/TDS calculations, printable payslips and bank payment reports."
        actions={<EmployeeDialog companyId={companyId} onSaved={load} />}
      />
      <div className="px-4 sm:px-6 lg:px-8 py-6 space-y-6">
        <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
          <StatCard label="Total employees" value={employees.length} icon={Wallet} tone="primary" />
          <StatCard label="Active" value={employees.filter((e) => e.active).length} icon={Wallet} tone="good" />
          <StatCard label="Est. monthly outgo" value={fmtINR(totalSalary)} icon={Receipt} />
          <StatCard label="Payroll runs" value={runs.length} icon={FileSpreadsheet} />
        </div>

        <Tabs value={tab} onValueChange={setTab}>
          <TabsList data-testid="payroll-tabs">
            <TabsTrigger value="employees">Employees</TabsTrigger>
            <TabsTrigger value="run">Run payroll</TabsTrigger>
            <TabsTrigger value="runs">Runs & reports</TabsTrigger>
          </TabsList>
          <TabsContent value="employees" className="mt-4">
            {employees.length === 0 ? (
              <EmptyState icon={Wallet} title="No employees yet" description="Add employees to run payroll for this company." action={<EmployeeDialog companyId={companyId} onSaved={load} />} />
            ) : (
              <div className="rounded-xl border bg-card overflow-hidden">
                <Table>
                  <TableHeader><TableRow>
                    <TableHead>Employee</TableHead><TableHead>Code</TableHead><TableHead className="text-right">Basic</TableHead><TableHead className="text-right">Gross</TableHead><TableHead>PF/ESI</TableHead><TableHead>Regime</TableHead><TableHead>Status</TableHead><TableHead></TableHead>
                  </TableRow></TableHeader>
                  <TableBody>
                    {employees.map((e) => {
                      const gross = (e.salary_structure?.basic||0) + (e.salary_structure?.hra||0) + (e.salary_structure?.special_allowance||0) + (e.salary_structure?.other_allowance||0) + (e.salary_structure?.bonus||0);
                      return (
                        <TableRow key={e.id} data-testid={`emp-row-${e.id}`}>
                          <TableCell><p className="font-medium">{e.name}</p><p className="text-xs text-muted-foreground">{e.role}</p></TableCell>
                          <TableCell>{e.employee_code || '—'}</TableCell>
                          <TableCell className="text-right tabular-nums">{fmtINR(e.salary_structure?.basic)}</TableCell>
                          <TableCell className="text-right tabular-nums font-medium">{fmtINR(gross)}</TableCell>
                          <TableCell><span className="text-xs text-muted-foreground">{e.pf_applicable ? 'PF' : ''}{e.pf_applicable && e.esi_applicable ? ' · ' : ''}{e.esi_applicable ? 'ESI' : ''}{!e.pf_applicable && !e.esi_applicable ? '—' : ''}</span></TableCell>
                          <TableCell><span className="text-xs capitalize">{e.tds_regime}</span></TableCell>
                          <TableCell><span className={`text-xs px-2 py-0.5 rounded ${e.active ? 'bg-[hsl(var(--success-soft))] text-[hsl(var(--success))]' : 'bg-muted text-muted-foreground'}`}>{e.active ? 'active' : 'inactive'}</span></TableCell>
                          <TableCell className="flex items-center gap-1">
                            <EmployeeDialog companyId={companyId} employee={e} onSaved={load} />
                            <Button size="icon" variant="ghost" onClick={() => del(e.id)}><Trash2 className="h-4 w-4 text-muted-foreground" /></Button>
                          </TableCell>
                        </TableRow>
                      );
                    })}
                  </TableBody>
                </Table>
              </div>
            )}
          </TabsContent>

          <TabsContent value="run" className="mt-4">
            <Card className="p-5 max-w-2xl">
              <h3 className="font-display font-semibold">Run monthly payroll</h3>
              <p className="text-sm text-muted-foreground">Compute PF, ESI, TDS and net payout for every active employee. Finalized runs generate printable payslips and bank reports.</p>
              <div className="grid grid-cols-2 gap-3 mt-4">
                <div className="space-y-1"><Label className="text-xs">Month</Label><Select value={String(month)} onValueChange={(v) => setMonth(+v)}><SelectTrigger data-testid="payroll-month"><SelectValue /></SelectTrigger><SelectContent>{Array.from({ length: 12 }).map((_, i) => <SelectItem key={i+1} value={String(i+1)}>{monthName(i+1)}</SelectItem>)}</SelectContent></Select></div>
                <div className="space-y-1"><Label className="text-xs">Year</Label><Input type="number" value={year} onChange={(e) => setYear(e.target.value)} data-testid="payroll-year" /></div>
              </div>
              <Button className="mt-4" onClick={runPayroll} disabled={running || employees.length === 0} data-testid="payroll-run-button">
                {running ? 'Running…' : <><Play className="h-4 w-4 mr-2" />Run payroll</>}
              </Button>
            </Card>
          </TabsContent>

          <TabsContent value="runs" className="mt-4">
            {runs.length === 0 ? (
              <EmptyState icon={FileSpreadsheet} title="No payroll runs yet" description="Run your first payroll to see printable reports and payslips." />
            ) : (
              <div className="space-y-3">
                {runs.map((r) => (
                  <Card key={r.id} className="p-4" data-testid={`payroll-run-${r.id}`}>
                    <div className="flex items-start justify-between gap-3 flex-wrap">
                      <div>
                        <p className="font-display font-semibold">{monthName(r.month)} {r.year}</p>
                        <p className="text-xs text-muted-foreground">Generated by {r.generated_by_name || '—'} on {new Date(r.generated_at).toLocaleString()}</p>
                        <div className="grid grid-cols-2 md:grid-cols-6 gap-3 mt-3">
                          <div><p className="text-[10px] uppercase text-muted-foreground">Employees</p><p className="tabular-nums font-medium">{r.entries.length}</p></div>
                          <div><p className="text-[10px] uppercase text-muted-foreground">Gross</p><p className="tabular-nums font-medium">{fmtINR(r.totals.gross)}</p></div>
                          <div><p className="text-[10px] uppercase text-muted-foreground">PF</p><p className="tabular-nums">{fmtINR(r.totals.pf_employee)}</p></div>
                          <div><p className="text-[10px] uppercase text-muted-foreground">ESI</p><p className="tabular-nums">{fmtINR(r.totals.esi_employee)}</p></div>
                          <div><p className="text-[10px] uppercase text-muted-foreground">TDS</p><p className="tabular-nums">{fmtINR(r.totals.tds)}</p></div>
                          <div><p className="text-[10px] uppercase text-muted-foreground">Net payout</p><p className="tabular-nums font-semibold text-primary">{fmtINR(r.totals.net_pay)}</p></div>
                        </div>
                      </div>
                      <div className="flex flex-wrap gap-2">
                        <Button size="sm" variant="outline" onClick={() => window.open(`/payroll/print/bank/${r.id}`, '_blank')} data-testid={`print-bank-${r.id}`}><Printer className="h-3.5 w-3.5 mr-1" />Bank report</Button>
                        <Button size="sm" variant="ghost" onClick={() => delRun(r.id)}><Trash2 className="h-4 w-4 text-muted-foreground" /></Button>
                      </div>
                    </div>
                    <div className="mt-3 rounded-lg border overflow-hidden">
                      <Table>
                        <TableHeader><TableRow>
                          <TableHead>Employee</TableHead><TableHead className="text-right">Gross</TableHead><TableHead className="text-right">PF</TableHead><TableHead className="text-right">ESI</TableHead><TableHead className="text-right">TDS</TableHead><TableHead className="text-right">Net</TableHead><TableHead></TableHead>
                        </TableRow></TableHeader>
                        <TableBody>
                          {r.entries.map((en) => (
                            <TableRow key={en.employee_id}>
                              <TableCell><p className="font-medium">{en.name}</p><p className="text-xs text-muted-foreground">{en.email}</p></TableCell>
                              <TableCell className="text-right tabular-nums">{fmtINR(en.gross)}</TableCell>
                              <TableCell className="text-right tabular-nums">{fmtINR(en.pf_employee)}</TableCell>
                              <TableCell className="text-right tabular-nums">{fmtINR(en.esi_employee)}</TableCell>
                              <TableCell className="text-right tabular-nums">{fmtINR(en.tds)}</TableCell>
                              <TableCell className="text-right tabular-nums font-medium">{fmtINR(en.net_pay)}</TableCell>
                              <TableCell><Button size="sm" variant="ghost" onClick={() => window.open(`/payroll/print/payslip/${r.id}/${en.employee_id}`, '_blank')} data-testid={`print-payslip-${r.id}-${en.employee_id}`}><Printer className="h-3.5 w-3.5" /></Button></TableCell>
                            </TableRow>
                          ))}
                        </TableBody>
                      </Table>
                    </div>
                  </Card>
                ))}
              </div>
            )}
          </TabsContent>
        </Tabs>
      </div>
    </>
  );
}
