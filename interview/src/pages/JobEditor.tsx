import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Plus, Sparkles, Trash2 } from 'lucide-react';
import { useState, type FormEvent } from 'react';
import { useNavigate, useParams } from 'react-router-dom';

import { Area, Confirm, Field, Loading, Problem, Spinner } from '../components/ui';
import { api, messageOf } from '../lib/api';
import { useToast } from '../lib/toast';
import type { Criterion, Job, JobFields, JobStatus } from '../lib/types';

const BLANK: JobFields = { title: '', location: '', level: '', pay: '', summary: '', description: '', status: 'open', criteria: [] };

export default function JobEditor() {
  const { jobId } = useParams();
  const job = useQuery({ queryKey: ['job', jobId], queryFn: () => api<Job>(`/jobs/${jobId}`), enabled: !!jobId });
  if (!jobId) return <Editor initial={BLANK} />;
  if (job.isPending) return <Loading />;
  if (job.error) return <Problem error={job.error} />;
  const { title, location, level, pay, summary, description, status, criteria } = job.data;
  return <Editor key={jobId} id={jobId} initial={{ title, location, level, pay, summary, description, status, criteria }} />;
}

function Editor({ id, initial }: { id?: string; initial: JobFields }) {
  const [form, setForm] = useState(initial);
  const client = useQueryClient();
  const navigate = useNavigate();
  const toast = useToast();
  const set = <K extends keyof JobFields>(key: K, value: JobFields[K]) => setForm((f) => ({ ...f, [key]: value }));
  const refresh = () => Promise.all([client.invalidateQueries({ queryKey: ['jobs'] }), client.invalidateQueries({ queryKey: ['job', id] })]);

  const save = useMutation({
    mutationFn: () => api<Job>(id ? `/jobs/${id}` : '/jobs', {
      method: id ? 'PUT' : 'POST', body: { ...form, criteria: form.criteria.filter((c) => c.label.trim()) },
    }),
    onSuccess: async (saved) => {
      await refresh();
      toast.good(id ? 'Job saved.' : form.status === 'open' ? 'Job posted.' : 'Draft saved.');
      navigate(`/jobs/${saved.id}`);
    },
    onError: (e) => toast.bad(messageOf(e)),
  });
  const remove = useMutation({
    mutationFn: () => api<{ result: string }>(`/jobs/${id}`, { method: 'DELETE' }),
    onSuccess: async ({ result }) => {
      await refresh();
      toast.good(result === 'closed' ? 'Job closed. Its applicants are kept.' : 'Job deleted.');
      navigate('/jobs');
    },
    onError: (e) => toast.bad(messageOf(e)),
  });

  const submit = (e: FormEvent) => { e.preventDefault(); save.mutate(); };

  return (
    <form onSubmit={submit} className="mx-auto max-w-3xl space-y-6">
      <h1>{id ? 'Edit job' : 'New job'}</h1>
      <section className="card grid gap-4 p-5 sm:grid-cols-2">
        <Field label="Job title" required maxLength={120} value={form.title} onChange={(e) => set('title', e.target.value)} className="sm:col-span-2" />
        <Field label="Location" value={form.location} onChange={(e) => set('location', e.target.value)} placeholder="Pune, hybrid" />
        <Field label="Level" value={form.level} onChange={(e) => set('level', e.target.value)} placeholder="Mid-level" />
        <Field label="Pay" value={form.pay} onChange={(e) => set('pay', e.target.value)} placeholder="₹18-26 LPA" />
        <div>
          <label htmlFor="status" className="label">Status</label>
          <select id="status" className="field" value={form.status} onChange={(e) => set('status', e.target.value as JobStatus)}>
            <option value="draft">Draft: only you can see it</option>
            <option value="open">Open: candidates can apply</option>
            <option value="closed">Closed: no new applications</option>
          </select>
        </div>
        <Field label="One-line summary" value={form.summary} maxLength={600} onChange={(e) => set('summary', e.target.value)}
          hint="Shown in the job list." className="sm:col-span-2" />
        <div className="sm:col-span-2">
          <Area label="Full description" required minLength={40} maxLength={8000} rows={12} value={form.description}
            onChange={(e) => set('description', e.target.value)} />
        </div>
      </section>

      <Criteria form={form} onChange={(criteria) => set('criteria', criteria)} />

      <div className="flex flex-wrap justify-end gap-2">
        {id && (
          <Confirm trigger="Delete job" className="btn-bad mr-auto" title="Delete this job?" action="Delete"
            body="If anyone has applied, the job is closed instead and their applications are kept." onConfirm={() => remove.mutate()} />
        )}
        <button type="button" className="btn" onClick={() => navigate(id ? `/jobs/${id}` : '/jobs')}>Cancel</button>
        <button className="btn-main" disabled={save.isPending}>{save.isPending && <Spinner />}{id ? 'Save changes' : 'Save job'}</button>
      </div>
    </form>
  );
}

function Criteria({ form, onChange }: { form: JobFields; onChange: (c: Criterion[]) => void }) {
  const toast = useToast();
  const { criteria } = form;
  const ready = form.title.trim() && form.description.trim().length >= 40;
  const draft = useMutation({
    mutationFn: () => api<Criterion[]>('/jobs/draft-criteria', { body: { title: form.title, level: form.level, description: form.description } }),
    onSuccess: onChange,
    onError: (e) => toast.bad(messageOf(e)),
  });
  const edit = (id: string, change: Partial<Criterion>) => onChange(criteria.map((c) => (c.id === id ? { ...c, ...change } : c)));
  const add = () => {
    const highest = Math.max(0, ...criteria.map((c) => Number(c.id.slice(1)) || 0));
    onChange([...criteria, { id: `c${highest + 1}`, label: '', must: false, weight: 2 }]);
  };
  const draftButton = <><Sparkles size={15} />{criteria.length ? 'Draft again' : 'Draft with AI'}</>;

  return (
    <section className="card p-5">
      <div className="flex flex-wrap items-start gap-3">
        <div className="min-w-52 flex-1">
          <h2>Screening criteria</h2>
          <p className="text-muted">Every résumé is rated on these and nothing else. Changing them marks earlier scores as outdated.</p>
        </div>
        {draft.isPending ? <button type="button" className="btn" disabled><Spinner />Drafting</button>
          : criteria.length ? (
            <Confirm trigger={draftButton} className="btn" title="Replace these criteria?" action="Replace"
              body="The AI will write a new list from the description. Your current list is lost." onConfirm={() => draft.mutate()} />
          ) : <button type="button" className="btn" disabled={!ready} onClick={() => draft.mutate()}>{draftButton}</button>}
      </div>
      {!criteria.length && !ready && <p className="mt-3 text-xs text-muted">Add a title and description first, and the AI can draft these for you.</p>}
      <ul className="mt-4 space-y-3">
        {criteria.map((c, i) => (
          <li key={c.id} className="flex flex-wrap items-center gap-2">
            <input aria-label={`Criterion ${i + 1}`} className="field min-w-52 flex-1" value={c.label} minLength={3} maxLength={200}
              placeholder="A skill or experience a résumé can show" onChange={(e) => edit(c.id, { label: e.target.value })} />
            <select aria-label={`Importance of criterion ${i + 1}`} className="field w-auto" value={c.weight} onChange={(e) => edit(c.id, { weight: Number(e.target.value) })}>
              <option value={1}>Minor</option><option value={2}>Normal</option><option value={3}>Core</option>
            </select>
            <label className="flex h-9 items-center gap-1.5 px-1">
              <input type="checkbox" className="h-4 w-4 accent-[rgb(var(--accent))]" checked={c.must} onChange={(e) => edit(c.id, { must: e.target.checked })} />
              Must have
            </label>
            <button type="button" className="btn-icon" aria-label={`Remove criterion ${i + 1}`} onClick={() => onChange(criteria.filter((x) => x.id !== c.id))}>
              <Trash2 size={16} />
            </button>
          </li>
        ))}
      </ul>
      {criteria.length < 10 && <button type="button" className="btn mt-3" onClick={add}><Plus size={15} />Add criterion</button>}
    </section>
  );
}
