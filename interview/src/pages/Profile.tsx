import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ExternalLink, FileUp, Plus, Trash2 } from 'lucide-react';
import { useState, type DragEvent, type FormEvent, type ReactNode } from 'react';
import { useNavigate } from 'react-router-dom';

import { Area, Field, Loading, Modal, Problem, Spinner } from '../components/ui';
import { api, fileUrl, messageOf } from '../lib/api';
import { useSignOut } from '../lib/session';
import { useToast } from '../lib/toast';
import type { Profile as Saved, ProfileFields, ResumeFile, User } from '../lib/types';

interface Uploaded { file: ResumeFile; parsed: Partial<ProfileFields> | null; warning: string | null }

const blank = (name: string): ProfileFields => ({
  name, phone: '', position: '', linkedin: '', github: '', skills: [], experiences: [], projects: [], educations: [], certifications: [],
});
const splitLines = (text: string) => text.split('\n').map((l) => l.trim()).filter(Boolean);

export default function Profile({ user }: { user: User }) {
  const profile = useQuery({ queryKey: ['profile'], queryFn: () => api<Saved | null>('/profile') });
  if (profile.isPending) return <Loading />;
  if (profile.error) return <Problem error={profile.error} retry={() => profile.refetch()} />;
  return <Editor user={user} saved={profile.data} />;
}

function Editor({ user, saved }: { user: User; saved: Saved | null }) {
  const [form, setForm] = useState<ProfileFields>(() => {
    if (!saved) return blank(user.name);
    const { name, phone, position, linkedin, github, skills, experiences, projects, educations, certifications } = saved;
    return { name, phone, position, linkedin, github, skills, experiences, projects, educations, certifications };
  });
  const [file, setFile] = useState<ResumeFile | null>(saved?.resumeFile ?? null);
  const [warning, setWarning] = useState<string | null>(null);
  const client = useQueryClient();
  const navigate = useNavigate();
  const toast = useToast();
  const set = <K extends keyof ProfileFields>(key: K, value: ProfileFields[K]) => setForm((f) => ({ ...f, [key]: value }));

  const upload = useMutation({
    mutationFn: (pdf: File) => {
      const body = new FormData();
      body.append('resume', pdf);
      return api<Uploaded>('/profile/resume', { body });
    },
    onSuccess: ({ file: stored, parsed, warning: problem }) => {
      setFile(stored);
      setWarning(problem);
      // Only take what the résumé really said, so a missing phone number doesn't wipe the one typed in.
      if (parsed) setForm((f) => ({ ...f, ...Object.fromEntries(Object.entries(parsed).filter(([, v]) => v && v.length)) }));
    },
    onError: (e) => toast.bad(messageOf(e)),
  });
  const save = useMutation({
    mutationFn: () => api('/profile', { method: 'PUT', body: { ...form, resumeFileId: file!.id } }),
    onSuccess: async () => {
      await client.invalidateQueries({ queryKey: ['profile'] });
      client.setQueryData(['me'], { ...user, hasProfile: true });
      toast.good('Résumé saved.');
      if (!saved) navigate('/openings');
    },
    onError: (e) => toast.bad(messageOf(e)),
  });
  const submit = (e: FormEvent) => { e.preventDefault(); save.mutate(); };

  return (
    <div className="mx-auto max-w-3xl space-y-5">
      <div><h1>Résumé</h1><p className="text-muted">Upload a PDF, check what was read from it, and save. Companies you applied to keep the version you sent.</p></div>
      <Upload file={file} busy={upload.isPending} onFile={(f) => upload.mutate(f)} />
      {warning && <p role="alert" className="rounded-md border border-warn/40 bg-warn/10 p-3 text-warn">{warning}</p>}
      {file && !upload.isPending && (
        <form onSubmit={submit} className="space-y-5">
          <section className="card grid gap-4 p-5 sm:grid-cols-2">
            <h2 className="sm:col-span-2">About you</h2>
            <Field label="Name" required maxLength={120} value={form.name} onChange={(e) => set('name', e.target.value)} />
            <Field label="Current or target role" value={form.position} onChange={(e) => set('position', e.target.value)} />
            <Field label="Phone" type="tel" value={form.phone} onChange={(e) => set('phone', e.target.value)} />
            <Field label="Email" value={user.email} disabled />
            <Field label="LinkedIn" value={form.linkedin} onChange={(e) => set('linkedin', e.target.value)} />
            <Field label="GitHub" value={form.github} onChange={(e) => set('github', e.target.value)} />
          </section>
          <Skills skills={form.skills} onChange={(v) => set('skills', v)} />
          <Section title="Experience" add="Add experience" items={form.experiences} blank={{ company: '', title: '', duration: '', responsibilities: [] }} onChange={(v) => set('experiences', v)}>
            {(x, edit) => (
              <>
                <div className="grid gap-3 sm:grid-cols-3">
                  <Field label="Company" value={x.company} onChange={(e) => edit({ company: e.target.value })} />
                  <Field label="Title" value={x.title} onChange={(e) => edit({ title: e.target.value })} />
                  <Field label="Dates" value={x.duration} onChange={(e) => edit({ duration: e.target.value })} />
                </div>
                <Lines label="What you did" value={x.responsibilities} onChange={(responsibilities) => edit({ responsibilities })} />
              </>
            )}
          </Section>
          <Section title="Projects" add="Add project" items={form.projects} blank={{ name: '', details: [] }} onChange={(v) => set('projects', v)}>
            {(x, edit) => (
              <>
                <Field label="Project" value={x.name} onChange={(e) => edit({ name: e.target.value })} />
                <Lines label="Details" value={x.details} onChange={(details) => edit({ details })} />
              </>
            )}
          </Section>
          <Section title="Education" add="Add education" items={form.educations} blank={{ institution: '', degree: '', year: '' }} onChange={(v) => set('educations', v)}>
            {(x, edit) => (
              <div className="grid gap-3 sm:grid-cols-3">
                <Field label="School" value={x.institution} onChange={(e) => edit({ institution: e.target.value })} />
                <Field label="Degree" value={x.degree} onChange={(e) => edit({ degree: e.target.value })} />
                <Field label="Year" value={x.year} onChange={(e) => edit({ year: e.target.value })} />
              </div>
            )}
          </Section>
          <section className="card p-5"><Lines label="Certifications" value={form.certifications} onChange={(v) => set('certifications', v)} /></section>
          <div className="flex justify-end"><button className="btn-main" disabled={save.isPending}>{save.isPending && <Spinner />}Save résumé</button></div>
        </form>
      )}
      <DeleteAccount demo={user.demo} />
    </div>
  );
}

function Upload({ file, busy, onFile }: { file: ResumeFile | null; busy: boolean; onFile: (f: File) => void }) {
  const [over, setOver] = useState(false);
  const drop = (e: DragEvent) => {
    e.preventDefault();
    setOver(false);
    if (e.dataTransfer.files[0] && !busy) onFile(e.dataTransfer.files[0]);
  };
  return (
    <div onDragOver={(e) => { e.preventDefault(); setOver(true); }} onDragLeave={() => setOver(false)} onDrop={drop}
      className={`rounded-lg border border-dashed p-6 text-center ${over ? 'border-accent bg-accent/10' : 'border-line bg-panel'}`}>
      {busy ? <p role="status" className="flex items-center justify-center gap-2 py-3"><Spinner />Reading your résumé. This can take up to a minute.</p> : (
        <>
          <p className="font-medium">{file ? file.name : 'Drop your résumé here'}</p>
          <p className="mb-4 text-xs text-muted">PDF, up to 5 MB and 15 pages</p>
          <div className="flex flex-wrap justify-center gap-2">
            <label className={`${file ? 'btn' : 'btn-main'} cursor-pointer focus-within:outline focus-within:outline-2 focus-within:outline-offset-2 focus-within:outline-accent`}>
              <FileUp size={15} />{file ? 'Replace' : 'Choose a file'}
              <input type="file" accept="application/pdf,.pdf" className="sr-only"
                onChange={(e) => { const f = e.target.files?.[0]; e.target.value = ''; if (f) onFile(f); }} />
            </label>
            {file && <a className="btn" href={fileUrl(file.id)} target="_blank" rel="noreferrer"><ExternalLink size={14} />Open</a>}
          </div>
        </>
      )}
    </div>
  );
}

function Skills({ skills, onChange }: { skills: string[]; onChange: (v: string[]) => void }) {
  const [text, setText] = useState('');
  const add = () => {
    const fresh = text.split(',').map((s) => s.trim()).filter((s) => s && !skills.includes(s));
    onChange([...skills, ...new Set(fresh)]);
    setText('');
  };
  return (
    <section className="card p-5">
      <h2>Skills</h2>
      <ul className="my-3 flex flex-wrap gap-1.5">
        {skills.map((s) => (
          <li key={s} className="tag py-1 text-ink">{s}<button type="button" aria-label={`Remove ${s}`} className="text-muted hover:text-bad" onClick={() => onChange(skills.filter((x) => x !== s))}>×</button></li>
        ))}
      </ul>
      <div className="flex gap-2">
        <input aria-label="Add skills" className="field" placeholder="Add a skill, or several with commas" value={text} onChange={(e) => setText(e.target.value)}
          onKeyDown={(e) => { if (e.key === 'Enter') { e.preventDefault(); add(); } }} />
        <button type="button" className="btn" disabled={!text.trim()} onClick={add}>Add</button>
      </div>
    </section>
  );
}

function Section<T extends object>({ title, add, items, blank: empty, onChange, children }: {
  title: string; add: string; items: T[]; blank: T; onChange: (v: T[]) => void; children: (item: T, edit: (change: Partial<T>) => void) => ReactNode;
}) {
  return (
    <section className="card p-5">
      <h2>{title}</h2>
      <ul className="divide-y divide-line">
        {items.map((item, i) => (
          <li key={i} className="flex gap-2 py-4">
            <div className="flex-1 space-y-3">{children(item, (change) => onChange(items.map((x, n) => (n === i ? { ...x, ...change } : x))))}</div>
            <button type="button" className="btn-icon mt-5" aria-label={`Remove ${title.toLowerCase()} ${i + 1}`} onClick={() => onChange(items.filter((_, n) => n !== i))}><Trash2 size={16} /></button>
          </li>
        ))}
      </ul>
      <button type="button" className="btn mt-2" onClick={() => onChange([...items, empty])}><Plus size={15} />{add}</button>
    </section>
  );
}

/** A list edited as one line per item. Keeps the raw text while typing, so new lines don't vanish. */
function Lines({ label, value, onChange }: { label: string; value: string[]; onChange: (v: string[]) => void }) {
  const [text, setText] = useState(value.join('\n'));
  return <Area label={label} hint="One per line" rows={Math.min(8, Math.max(3, text.split('\n').length + 1))} value={text} onChange={(e) => { setText(e.target.value); onChange(splitLines(e.target.value)); }} />;
}

function DeleteAccount({ demo }: { demo: boolean }) {
  const [open, setOpen] = useState(false);
  const [password, setPassword] = useState('');
  const signedOut = useSignOut();
  const toast = useToast();
  const remove = useMutation({
    mutationFn: () => api('/account', { method: 'DELETE', body: { password } }),
    onSuccess: () => { toast.good('Your account and résumé are deleted.'); signedOut(); },
    onError: (e) => toast.bad(messageOf(e)),
  });
  return (
    <div className="border-t border-line pt-5">
      <button className="btn-bad" onClick={() => setOpen(true)}>Delete my account</button>
      <Modal open={open} onClose={() => setOpen(false)} title="Delete your account?">
        <form onSubmit={(e) => { e.preventDefault(); remove.mutate(); }} className="space-y-4">
          <p className="text-muted">This erases your account, résumé and every application, including for the companies you applied to. It can't be undone.</p>
          {!demo && <Field label="Your password" type="password" required autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} />}
          <div className="flex justify-end gap-2"><button type="button" className="btn" onClick={() => setOpen(false)}>Cancel</button><button className="btn-bad" disabled={remove.isPending}>Delete everything</button></div>
        </form>
      </Modal>
    </div>
  );
}
