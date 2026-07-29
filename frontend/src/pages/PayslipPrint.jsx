import React, { useEffect, useState } from 'react';
import { useParams } from 'react-router-dom';
import { api } from '@/lib/api';
import { fmtINR, monthName } from '@/lib/format';
import { Button } from '@/components/ui/button';
import { Printer } from 'lucide-react';

export default function PayslipPrintPage() {
  const { runId, employeeId } = useParams();
  const [run, setRun] = useState(null);
  const [entry, setEntry] = useState(null);
  const [company, setCompany] = useState(null);
  const [emp, setEmp] = useState(null);

  useEffect(() => {
    (async () => {
      const r = await api.get(`/payroll/runs/${runId}`);
      setRun(r.data);
      const e = r.data.entries.find((x) => x.employee_id === employeeId);
      setEntry(e);
      const c = await api.get(`/companies/${r.data.company_id}`);
      setCompany(c.data);
      const empRes = await api.get(`/payroll/employees?company_id=${r.data.company_id}`);
      setEmp((empRes.data || []).find((x) => x.id === employeeId));
    })();
  }, [runId, employeeId]);

  if (!run || !entry) return <div className="p-8 text-muted-foreground">Loading…</div>;

  const br = entry.breakdown;

  return (
    <div className="min-h-screen bg-white p-6 md:p-12 print-page">
      <div className="no-print mb-4 flex justify-between items-center">
        <a href={-1} onClick={(e) => { e.preventDefault(); window.close(); }} className="text-sm text-primary hover:underline">← Close</a>
        <Button onClick={() => window.print()} data-testid="print-payslip"><Printer className="h-4 w-4 mr-2" />Print / Save PDF</Button>
      </div>

      <div className="max-w-3xl mx-auto">
        <div className="flex items-start justify-between border-b pb-4">
          <div>
            <h1 className="font-display text-2xl font-semibold">{company?.name}</h1>
            <p className="text-sm text-muted-foreground">{company?.address || 'India'}</p>
            <p className="text-sm text-muted-foreground">GST: {company?.gst || '—'} · PAN: {company?.pan || '—'}</p>
          </div>
          <div className="text-right">
            <p className="font-display font-semibold">Payslip</p>
            <p className="text-sm">{monthName(run.month)} {run.year}</p>
          </div>
        </div>

        <div className="grid grid-cols-2 gap-4 mt-6 text-sm">
          <div><p className="text-muted-foreground text-xs">Employee</p><p className="font-medium">{entry.name}</p></div>
          <div><p className="text-muted-foreground text-xs">Employee code</p><p>{entry.employee_code || '—'}</p></div>
          <div><p className="text-muted-foreground text-xs">Role</p><p>{emp?.role || '—'}</p></div>
          <div><p className="text-muted-foreground text-xs">PAN</p><p>{emp?.pan || '—'}</p></div>
          <div><p className="text-muted-foreground text-xs">Bank</p><p>{emp?.bank_name || '—'}</p></div>
          <div><p className="text-muted-foreground text-xs">Account · IFSC</p><p>{emp?.bank_account || '—'} · {emp?.bank_ifsc || '—'}</p></div>
        </div>

        <div className="grid grid-cols-2 gap-6 mt-6">
          <div>
            <h3 className="font-display font-semibold mb-2 pb-1 border-b">Earnings</h3>
            <div className="space-y-1 text-sm tabular-nums">
              <div className="flex justify-between"><span>Basic</span><span>{fmtINR(br.earnings.basic)}</span></div>
              <div className="flex justify-between"><span>HRA</span><span>{fmtINR(br.earnings.hra)}</span></div>
              <div className="flex justify-between"><span>Special allowance</span><span>{fmtINR(br.earnings.special_allowance)}</span></div>
              <div className="flex justify-between"><span>Other allowance</span><span>{fmtINR(br.earnings.other_allowance)}</span></div>
              <div className="flex justify-between"><span>Bonus</span><span>{fmtINR(br.earnings.bonus)}</span></div>
              <div className="flex justify-between font-semibold border-t mt-2 pt-2"><span>Gross</span><span>{fmtINR(br.gross)}</span></div>
            </div>
          </div>
          <div>
            <h3 className="font-display font-semibold mb-2 pb-1 border-b">Deductions</h3>
            <div className="space-y-1 text-sm tabular-nums">
              <div className="flex justify-between"><span>PF (employee)</span><span>{fmtINR(br.deductions.pf_employee)}</span></div>
              <div className="flex justify-between"><span>ESI (employee)</span><span>{fmtINR(br.deductions.esi_employee)}</span></div>
              <div className="flex justify-between"><span>TDS</span><span>{fmtINR(br.deductions.tds)}</span></div>
              <div className="flex justify-between"><span>Professional tax</span><span>{fmtINR(br.deductions.professional_tax)}</span></div>
              <div className="flex justify-between font-semibold border-t mt-2 pt-2"><span>Total deductions</span><span>{fmtINR(br.deductions.total)}</span></div>
            </div>
          </div>
        </div>

        <div className="mt-8 rounded-lg border p-4 bg-muted/40">
          <div className="flex justify-between items-center">
            <div>
              <p className="text-xs text-muted-foreground uppercase tracking-wider">Net pay</p>
              <p className="font-display text-3xl font-semibold tabular-nums">{fmtINR(br.net_pay)}</p>
            </div>
            <div className="text-right text-xs text-muted-foreground">
              <p>Employer contributions</p>
              <p>PF: {fmtINR(br.employer_contributions.pf_employer)}</p>
              <p>ESI: {fmtINR(br.employer_contributions.esi_employer)}</p>
            </div>
          </div>
        </div>

        <p className="text-[10px] text-muted-foreground mt-6">This is a system-generated payslip. TDS is a monthly estimate based on the selected regime and is subject to final year-end computation.</p>
      </div>
    </div>
  );
}
