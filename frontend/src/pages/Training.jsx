import React, { useEffect, useState } from 'react';
import { useParams } from 'react-router-dom';
import { PageHeader, EmptyState } from '@/components/primitives';
import { api } from '@/lib/api';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Textarea } from '@/components/ui/textarea';
import { Label } from '@/components/ui/label';
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger, DialogFooter, DialogDescription } from '@/components/ui/dialog';
import { Card } from '@/components/ui/card';
import { Checkbox } from '@/components/ui/checkbox';
import { toast } from 'sonner';
import { GraduationCap, PlusCircle, Sparkles, Save, Send, Loader2, Trash2 } from 'lucide-react';

export default function TrainingPage() {
  const { companyId } = useParams();
  const [company, setCompany] = useState(null);
  const [items, setItems] = useState([]);
  const [selected, setSelected] = useState(null);
  const [drafting, setDrafting] = useState(false);
  const [sending, setSending] = useState(false);

  // Send options
  const [allStaff, setAllStaff] = useState(false);
  const [newHires, setNewHires] = useState(true);
  const [extraRecipients, setExtraRecipients] = useState('');
  const [extraCc, setExtraCc] = useState('');
  const [subject, setSubject] = useState('');

  const load = async () => {
    const r = await api.get(`/trainings?company_id=${companyId}`); setItems(r.data);
    if (r.data.length && !selected) setSelected(r.data[0]);
  };
  useEffect(() => { api.get(`/companies/${companyId}`).then((r) => setCompany(r.data)); load(); }, [companyId]);
  useEffect(() => { setSubject(selected ? `Training: ${selected.title}` : ''); }, [selected?.id]);

  const create = async () => {
    const title = prompt('Training title');
    if (!title) return;
    try { const r = await api.post('/trainings', { company_id: companyId, title, description: '', content: '' }); await load(); setSelected(r.data); toast.success('Created'); }
    catch (e) { toast.error('Failed'); }
  };

  const draft = async () => {
    if (!selected) return;
    setDrafting(true);
    try { const r = await api.post('/ai/draft-training', { company_id: companyId, topic: selected.title, audience: selected.audience || 'new hires', duration_minutes: selected.duration_minutes || 120 }); setSelected({ ...selected, content: r.data.content }); toast.success('AI draft ready'); }
    catch (e) { toast.error('AI failed'); }
    finally { setDrafting(false); }
  };

  const save = async () => {
    if (!selected) return;
    try { const r = await api.patch(`/trainings/${selected.id}`, { title: selected.title, description: selected.description, content: selected.content, audience: selected.audience, duration_minutes: selected.duration_minutes }); setSelected(r.data); toast.success('Saved'); load(); }
    catch (e) { toast.error('Save failed'); }
  };

  const del = async () => { if (!selected || !window.confirm('Delete training?')) return; await api.delete(`/trainings/${selected.id}`); setSelected(null); load(); };

  const send = async () => {
    if (!selected) return;
    setSending(true);
    try {
      const r = await api.post(`/trainings/${selected.id}/send`, {
        recipients: extraRecipients.split(/[\n,]/).map((s) => s.trim()).filter(Boolean),
        cc: extraCc.split(/[\n,]/).map((s) => s.trim()).filter(Boolean),
        include_all_staff: allStaff,
        include_new_hires: newHires,
        subject,
      });
      const status = r.data.result?.status;
      if (status === 'sent') toast.success(`Sent to ${r.data.recipients_count} recipients`);
      else if (status === 'queued') toast.message(`Queued - SMTP not configured yet. Recipients: ${r.data.recipients_count}`);
      else toast.error('Send failed: ' + (r.data.result?.reason || 'unknown'));
      load();
    } catch (e) { toast.error(e?.response?.data?.detail || 'Failed'); }
    finally { setSending(false); }
  };

  return (
    <>
      <PageHeader
        title={`${company?.name || '…'} · Staff Training`}
        description="AI-drafted training modules you can email to all staff or specific new hires."
        actions={<Button onClick={create} data-testid="add-training-button"><PlusCircle className="h-4 w-4 mr-2" />New program</Button>}
      />
      <div className="px-4 sm:px-6 lg:px-8 py-6 grid gap-4 lg:grid-cols-[280px_1fr]">
        <div className="space-y-2">
          {items.length === 0 ? (
            <p className="text-sm text-muted-foreground">Create a training program to get started.</p>
          ) : items.map((t) => (
            <button key={t.id} onClick={() => setSelected(t)} className={`w-full text-left rounded-lg border p-3 hover:bg-accent transition-colors ${selected?.id === t.id ? 'bg-accent border-primary/40' : 'bg-card'}`} data-testid={`training-item-${t.id}`}>
              <p className="text-sm font-medium truncate">{t.title}</p>
              <p className="text-xs text-muted-foreground">{(t.send_history || []).length} sends</p>
            </button>
          ))}
        </div>
        <div>
          {!selected ? (
            <EmptyState icon={GraduationCap} title="Select a training program" description="Or create one from the top-right button." />
          ) : (
            <Card className="p-5 space-y-3">
              <div className="grid grid-cols-2 gap-3">
                <div className="space-y-1"><Label className="text-xs">Title</Label><Input value={selected.title || ''} onChange={(e) => setSelected({ ...selected, title: e.target.value })} data-testid="training-title-input" /></div>
                <div className="space-y-1"><Label className="text-xs">Audience</Label><Input value={selected.audience || 'new hires'} onChange={(e) => setSelected({ ...selected, audience: e.target.value })} /></div>
                <div className="space-y-1 md:col-span-2"><Label className="text-xs">Description</Label><Input value={selected.description || ''} onChange={(e) => setSelected({ ...selected, description: e.target.value })} /></div>
              </div>
              <div className="space-y-1">
                <div className="flex items-center justify-between">
                  <Label className="text-xs">Content (Markdown)</Label>
                  <div className="flex items-center gap-2">
                    <Button size="sm" variant="outline" onClick={draft} disabled={drafting} data-testid="training-ai-draft">{drafting ? <Loader2 className="h-3.5 w-3.5 mr-1 animate-spin" /> : <Sparkles className="h-3.5 w-3.5 mr-1" />} AI draft</Button>
                    <Button size="sm" onClick={save} data-testid="training-save-button"><Save className="h-3.5 w-3.5 mr-1" />Save</Button>
                    <Button size="sm" variant="ghost" onClick={del} data-testid="training-delete-button"><Trash2 className="h-3.5 w-3.5" /></Button>
                  </div>
                </div>
                <Textarea rows={16} value={selected.content || ''} onChange={(e) => setSelected({ ...selected, content: e.target.value })} className="font-mono text-sm" data-testid="training-content-textarea" />
              </div>
              <div className="rounded-lg border bg-muted/40 p-3 space-y-2">
                <p className="text-xs font-semibold">Send training</p>
                <div className="flex flex-wrap items-center gap-4">
                  <label className="flex items-center gap-2 text-sm"><Checkbox checked={allStaff} onCheckedChange={(v) => setAllStaff(!!v)} data-testid="training-all-staff" /> All staff</label>
                  <label className="flex items-center gap-2 text-sm"><Checkbox checked={newHires} onCheckedChange={(v) => setNewHires(!!v)} data-testid="training-new-hires" /> New hires (onboarding)</label>
                </div>
                <div className="grid md:grid-cols-2 gap-2">
                  <div className="space-y-1"><Label className="text-xs">Additional recipients</Label><Input value={extraRecipients} onChange={(e) => setExtraRecipients(e.target.value)} placeholder="comma or newline separated" data-testid="training-recipients-extra" /></div>
                  <div className="space-y-1"><Label className="text-xs">Additional CC</Label><Input value={extraCc} onChange={(e) => setExtraCc(e.target.value)} placeholder="director@company.com" /></div>
                </div>
                <div className="space-y-1"><Label className="text-xs">Subject</Label><Input value={subject} onChange={(e) => setSubject(e.target.value)} data-testid="training-subject" /></div>
                <div className="flex justify-end"><Button onClick={send} disabled={sending} data-testid="training-send-button">{sending ? <Loader2 className="h-3.5 w-3.5 mr-1 animate-spin" /> : <Send className="h-3.5 w-3.5 mr-1" />}Send emails</Button></div>
                <p className="text-[11px] text-muted-foreground">Company default CC recipients are always added automatically.</p>
              </div>
              {selected.send_history && selected.send_history.length > 0 && (
                <div className="text-xs">
                  <p className="font-semibold mb-1">Send history</p>
                  <ul className="space-y-1 text-muted-foreground">
                    {selected.send_history.slice(-5).reverse().map((h) => (
                      <li key={h.id}>{new Date(h.timestamp).toLocaleString()} · to {h.to.length} · {h.status}</li>
                    ))}
                  </ul>
                </div>
              )}
            </Card>
          )}
        </div>
      </div>
    </>
  );
}
