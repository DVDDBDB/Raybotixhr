import React, { useEffect, useState } from 'react';
import { PageHeader, EmptyState } from '@/components/primitives';
import { api } from '@/lib/api';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Textarea } from '@/components/ui/textarea';
import { Label } from '@/components/ui/label';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger, DialogFooter, DialogDescription } from '@/components/ui/dialog';
import { Tabs, TabsList, TabsTrigger, TabsContent } from '@/components/ui/tabs';
import { Card } from '@/components/ui/card';
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table';
import { toast } from 'sonner';
import { Save, PlusCircle, Trash2, ListChecks } from 'lucide-react';

export default function AdminSettingsPage() {
  const [tab, setTab] = useState('templates');
  const [templates, setTemplates] = useState([]);
  const [companies, setCompanies] = useState([]);
  const [companyFilter, setCompanyFilter] = useState('all');
  const [checklists, setChecklists] = useState({ onboarding: [], offboarding: [] });
  const [newTpl, setNewTpl] = useState({ name: '', category: 'recruitment', stage: 'screening', subject: '', body: '', company_id: null });

  const loadTemplates = async () => {
    const url = companyFilter === 'all' ? '/templates' : `/templates?company_id=${companyFilter}`;
    const r = await api.get(url); setTemplates(r.data);
  };
  const loadSettings = async () => {
    const r = await api.get('/admin/settings');
    setChecklists({ onboarding: r.data.default_checklists?.onboarding || [], offboarding: r.data.default_checklists?.offboarding || [] });
  };
  useEffect(() => { api.get('/companies').then((r) => setCompanies(r.data)); loadSettings(); }, []);
  useEffect(() => { loadTemplates(); }, [companyFilter]);

  const saveTemplate = async (t, updates) => {
    try { await api.patch(`/templates/${t.id}`, updates); toast.success('Saved'); loadTemplates(); } catch (e) { toast.error('Save failed'); }
  };
  const delTemplate = async (id) => { await api.delete(`/templates/${id}`); loadTemplates(); };
  const addTemplate = async () => {
    if (!newTpl.name || !newTpl.subject) return toast.error('Name and subject required');
    try { await api.post('/templates', { ...newTpl, company_id: newTpl.company_id || null }); setNewTpl({ name: '', category: 'recruitment', stage: 'screening', subject: '', body: '', company_id: null }); toast.success('Template added'); loadTemplates(); }
    catch (e) { toast.error('Failed'); }
  };

  const saveChecklists = async () => {
    try { await api.patch('/admin/settings/checklists', checklists); toast.success('Default checklists saved'); } catch { toast.error('Save failed'); }
  };

  return (
    <>
      <PageHeader title="Settings & Templates" description="Global email templates, default onboarding/offboarding checklists and app-wide configuration." />
      <div className="px-4 sm:px-6 lg:px-8 py-6">
        <Tabs value={tab} onValueChange={setTab}>
          <TabsList data-testid="settings-tabs">
            <TabsTrigger value="templates">Email templates</TabsTrigger>
            <TabsTrigger value="checklists">Default checklists</TabsTrigger>
            <TabsTrigger value="smtp">Email delivery</TabsTrigger>
          </TabsList>

          <TabsContent value="templates" className="mt-4 space-y-4">
            <Card className="p-4 space-y-3">
              <p className="font-display font-semibold">Add template</p>
              <div className="grid md:grid-cols-2 gap-3">
                <div className="space-y-1"><Label className="text-xs">Name</Label><Input value={newTpl.name} onChange={(e) => setNewTpl({ ...newTpl, name: e.target.value })} data-testid="new-tpl-name" /></div>
                <div className="space-y-1"><Label className="text-xs">Category</Label>
                  <Select value={newTpl.category} onValueChange={(v) => setNewTpl({ ...newTpl, category: v })}><SelectTrigger data-testid="new-tpl-category"><SelectValue /></SelectTrigger>
                    <SelectContent>{['recruitment','onboarding','policy','training','offboarding','payroll','other'].map((c) => <SelectItem key={c} value={c}>{c}</SelectItem>)}</SelectContent>
                  </Select>
                </div>
                <div className="space-y-1"><Label className="text-xs">Stage (recruitment)</Label>
                  <Select value={newTpl.stage || 'na'} onValueChange={(v) => setNewTpl({ ...newTpl, stage: v === 'na' ? null : v })}><SelectTrigger><SelectValue /></SelectTrigger>
                    <SelectContent><SelectItem value="na">-</SelectItem>{['sourced','screening','interview','offer','hired','rejected'].map((s) => <SelectItem key={s} value={s}>{s}</SelectItem>)}</SelectContent>
                  </Select>
                </div>
                <div className="space-y-1"><Label className="text-xs">Company (leave blank = global)</Label>
                  <Select value={newTpl.company_id || 'global'} onValueChange={(v) => setNewTpl({ ...newTpl, company_id: v === 'global' ? null : v })}><SelectTrigger><SelectValue /></SelectTrigger>
                    <SelectContent><SelectItem value="global">Global</SelectItem>{companies.map((c) => <SelectItem key={c.id} value={c.id}>{c.name}</SelectItem>)}</SelectContent>
                  </Select>
                </div>
                <div className="space-y-1 md:col-span-2"><Label className="text-xs">Subject</Label><Input value={newTpl.subject} onChange={(e) => setNewTpl({ ...newTpl, subject: e.target.value })} placeholder="You can use {{candidate_name}} {{company_name}} {{role}}" data-testid="new-tpl-subject" /></div>
                <div className="space-y-1 md:col-span-2"><Label className="text-xs">Body</Label><Textarea rows={5} value={newTpl.body} onChange={(e) => setNewTpl({ ...newTpl, body: e.target.value })} data-testid="new-tpl-body" /></div>
              </div>
              <div className="flex justify-end"><Button onClick={addTemplate} data-testid="new-tpl-save"><PlusCircle className="h-4 w-4 mr-2" />Add</Button></div>
            </Card>

            <div className="flex items-center gap-3">
              <p className="text-sm">Filter:</p>
              <Select value={companyFilter} onValueChange={setCompanyFilter}>
                <SelectTrigger className="w-56 h-9" data-testid="tpl-company-filter"><SelectValue /></SelectTrigger>
                <SelectContent><SelectItem value="all">All</SelectItem>{companies.map((c) => <SelectItem key={c.id} value={c.id}>{c.name}</SelectItem>)}</SelectContent>
              </Select>
            </div>

            <div className="rounded-xl border bg-card overflow-hidden">
              <Table>
                <TableHeader><TableRow><TableHead>Name</TableHead><TableHead>Category</TableHead><TableHead>Stage</TableHead><TableHead>Scope</TableHead><TableHead>Subject</TableHead><TableHead></TableHead></TableRow></TableHeader>
                <TableBody>
                  {templates.map((t) => (
                    <TableRow key={t.id} data-testid={`tpl-row-${t.id}`}>
                      <TableCell><Input defaultValue={t.name} onBlur={(e) => e.target.value !== t.name && saveTemplate(t, { name: e.target.value })} className="h-8" /></TableCell>
                      <TableCell><span className="text-xs capitalize">{t.category}</span></TableCell>
                      <TableCell><span className="text-xs capitalize">{t.stage || '—'}</span></TableCell>
                      <TableCell><span className="text-xs">{t.company_id ? (companies.find((c) => c.id === t.company_id)?.name || 'Custom') : 'Global'}</span></TableCell>
                      <TableCell><Input defaultValue={t.subject} onBlur={(e) => e.target.value !== t.subject && saveTemplate(t, { subject: e.target.value })} className="h-8" /></TableCell>
                      <TableCell><Button size="sm" variant="ghost" onClick={() => delTemplate(t.id)}><Trash2 className="h-4 w-4 text-muted-foreground" /></Button></TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
              {templates.length === 0 && <p className="p-6 text-center text-sm text-muted-foreground">No templates in this scope.</p>}
            </div>
            <p className="text-xs text-muted-foreground">Editable body content via each template's dialog is supported by the schema; expand as needed. For now edit the subject/name inline and use the AI panel to draft.</p>
          </TabsContent>

          <TabsContent value="checklists" className="mt-4 space-y-4">
            <Card className="p-4 space-y-3">
              <div className="flex items-center justify-between">
                <p className="font-display font-semibold flex items-center gap-2"><ListChecks className="h-4 w-4 text-primary" /> Default onboarding checklist</p>
                <Button size="sm" onClick={() => setChecklists({ ...checklists, onboarding: [...checklists.onboarding, 'New step'] })}><PlusCircle className="h-3.5 w-3.5 mr-1" />Add step</Button>
              </div>
              <ul className="space-y-2">
                {checklists.onboarding.map((step, i) => (
                  <li key={i} className="flex items-center gap-2">
                    <Input value={step} onChange={(e) => { const arr = [...checklists.onboarding]; arr[i] = e.target.value; setChecklists({ ...checklists, onboarding: arr }); }} data-testid={`onb-step-${i}`} />
                    <Button size="icon" variant="ghost" onClick={() => setChecklists({ ...checklists, onboarding: checklists.onboarding.filter((_, x) => x !== i) })}><Trash2 className="h-4 w-4" /></Button>
                  </li>
                ))}
              </ul>
            </Card>
            <Card className="p-4 space-y-3">
              <div className="flex items-center justify-between">
                <p className="font-display font-semibold flex items-center gap-2"><ListChecks className="h-4 w-4 text-primary" /> Default offboarding checklist</p>
                <Button size="sm" onClick={() => setChecklists({ ...checklists, offboarding: [...checklists.offboarding, 'New step'] })}><PlusCircle className="h-3.5 w-3.5 mr-1" />Add step</Button>
              </div>
              <ul className="space-y-2">
                {checklists.offboarding.map((step, i) => (
                  <li key={i} className="flex items-center gap-2">
                    <Input value={step} onChange={(e) => { const arr = [...checklists.offboarding]; arr[i] = e.target.value; setChecklists({ ...checklists, offboarding: arr }); }} data-testid={`off-step-${i}`} />
                    <Button size="icon" variant="ghost" onClick={() => setChecklists({ ...checklists, offboarding: checklists.offboarding.filter((_, x) => x !== i) })}><Trash2 className="h-4 w-4" /></Button>
                  </li>
                ))}
              </ul>
            </Card>
            <div className="flex justify-end"><Button onClick={saveChecklists} data-testid="save-checklists"><Save className="h-4 w-4 mr-2" />Save defaults</Button></div>
          </TabsContent>

          <TabsContent value="smtp" className="mt-4">
            <Card className="p-5 space-y-2 max-w-2xl">
              <p className="font-display font-semibold">Email delivery (SMTP)</p>
              <p className="text-sm text-muted-foreground">To actually deliver emails, configure SMTP credentials as backend environment variables:</p>
              <pre className="text-xs bg-muted p-3 rounded-lg font-mono overflow-x-auto">SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=you@company.com
SMTP_PASS=app-password
SMTP_FROM=you@company.com
SMTP_TLS=true</pre>
              <p className="text-xs text-muted-foreground">Until SMTP is configured, emails are captured as drafts with full recipient logs and are visible in the timeline & analytics.</p>
            </Card>
          </TabsContent>
        </Tabs>
      </div>
    </>
  );
}
