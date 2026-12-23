import { Tab, TabGroup, TabList, TabPanel, TabPanels } from '@headlessui/react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ExternalLink, Github, Linkedin, Mail, Phone, RefreshCw, ShieldAlert, Trash2 } from 'lucide-react';
import { useState, type FormEvent, type ReactNode } from 'react';

import { busy, isStale } from '../lib/applicants';
import { api, fileUrl, messageOf } from '../lib/api';
import { ago, day, externalUrl, stageLabel } from '../lib/format';
import { useToast } from '../lib/toast';
import type { ApplicantCard, Application, Job, Stage } from '../lib/types';
import MoveMenu from './MoveMenu';
import { Empty, Loading, Modal, Problem, Rating, Spinner } from './ui';

export default function CandidatePanel({ id, card, job, onClose, onMove }: {
  id: string | null; card?: ApplicantCard; job: Job; onClose: () => void; onMove: (card: ApplicantCard, to: Stage) => void;
}) {
  const application = useQuery({
    queryKey: ['application', id], queryFn: () => api<Application>(`/applications/${id}`), enabled: !!id,
    refetchInterval: (q) => (q.state.data && busy(q.state.data.screening) ? 2000 : false),
  });
  const a = application.data;

  return (
    <Modal open={!!id} onClose={onClose} side title={
      <div className="flex flex-wrap items-center gap-x-3 gap-y-2">
        <div className="min-w-0 flex-1">
          <p className="truncate text-lg">{card?.profile.name ?? a?.profile.name ?? 'Candidate'}</p>
          <p className="truncate text-sm font-normal text-muted">{card?.profile.position ?? a?.profile.position}</p>
        </div>
        {card && <MoveMenu stage={card.stage} name={card.profile.name} onMove={(to) => onMove(card, to)} />}
      </div>
    }>
      {application.error ? <Problem error={application.error} retry={() => application.refetch()} /> : !a ? <Loading /> : (
        <>
          <Contact application={a} />
          <TabGroup className="mt-4">
            <TabList className="flex gap-1 border-b border-line">
              {['Assessment', 'Résumé', `Notes${a.notes.length ? ` (${a.notes.length})` : ''}`, 'History'].map((t) => (
                <Tab key={t} className="-mb-px whitespace-nowrap border-b-2 border-transparent px-2 py-2 sm:px-3 font-medium text-muted data-[selected]:border-accent data-[selected]:text-ink">{t}</Tab>
              ))}
            </TabList>
            <TabPanels className="pt-4">
              <TabPanel><Assessment a={a} job={job} /></TabPanel>
              <TabPanel><Resume a={a} /></TabPanel>
              <TabPanel><Notes a={a} jobId={job.id} /></TabPanel>
              <TabPanel><History a={a} /></TabPanel>
            </TabPanels>
          </TabGroup>
        </>
      )}
    </Modal>
  );
}

function Contact({ application: { profile, appliedAt } }: { application: Application }) {
  const link = (href: string, icon: ReactNode, text: string) => (
    <a href={href} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1.5 text-muted hover:text-ink">{icon}{text}</a>
  );
  return (
    <div className="flex flex-wrap gap-x-4 gap-y-1 text-[13px]">
      {link(`mailto:${profile.email}`, <Mail size={14} />, profile.email)}
      {profile.phone && link(`tel:${profile.phone}`, <Phone size={14} />, profile.phone)}
      {profile.linkedin && link(externalUrl(profile.linkedin), <Linkedin size={14} />, 'LinkedIn')}
      {profile.github && link(externalUrl(profile.github), <Github size={14} />, 'GitHub')}
      <span className="text-muted">Applied {day(appliedAt)}</span>
    </div>
  );
}

function Assessment({ a, job }: { a: Application; job: Job }) {
  const client = useQueryClient();
  const toast = useToast();
  const { screening: s } = a;
  const screen = useMutation({
    mutationFn: () => api(`/applications/${a.id}/screen`, { method: 'POST' }),
    onSuccess: () => {
      client.invalidateQueries({ queryKey: ['application', a.id] });
      client.invalidateQueries({ queryKey: ['applicants', job.id] });
    },
    onError: (e) => toast.bad(messageOf(e)),
  });
  const button = (label: string) => (
    <button className="btn" disabled={screen.isPending} onClick={() => screen.mutate()}>{screen.isPending ? <Spinner /> : <RefreshCw size={14} />}{label}</button>
  );

  if (busy(s)) return <div role="status" className="flex items-center gap-2 py-8 text-muted"><Spinner />{s.status === 'queued' ? 'Waiting for its turn.' : 'Reading the résumé against your criteria. This can take up to a minute.'}</div>;
  if (s.status === 'failed') return <Empty title="Screening failed" action={button('Try again')}>{s.error}</Empty>;
  if (s.status === 'none' || !s.criteria) {
    return job.criteria.length
      ? <Empty title="Not screened yet" action={button('Screen this résumé')}>The AI looks for evidence of each criterion and quotes what it finds. You make the decision.</Empty>
      : <Empty title="This job has no criteria">Edit the job and add screening criteria first.</Empty>;
  }
  const missing = s.criteria.filter((c) => c.must && c.rating === 0);
  return (
    <div className="space-y-4">
      {s.suspicious && (
        <p className="flex gap-2 rounded-md border border-warn/40 bg-warn/10 p-3 text-warn">
          <ShieldAlert size={17} className="mt-0.5 shrink-0" />
          This résumé contains text written to influence an AI reviewer. That text was removed before scoring. Read the résumé yourself.
        </p>
      )}
      <div className="flex flex-wrap items-start gap-4">
        <p className="text-4xl font-semibold tabular-nums tracking-tight">{s.score}<span className="text-base font-normal text-muted"> / 100</span></p>
        <p className="min-w-56 flex-1">{s.summary}</p>
      </div>
      {missing.length > 0 && <p className="text-warn">No evidence for {missing.length} must-have {missing.length === 1 ? 'criterion' : 'criteria'}.</p>}
      <ul className="divide-y divide-line border-y border-line">
        {s.criteria.map((c) => (
          <li key={c.id} className="py-3">
            <div className="flex flex-wrap items-center justify-between gap-x-3 gap-y-1">
              <p className="font-medium">{c.label}{c.must && <span className="tag ml-2 align-middle">Must have</span>}</p>
              <Rating value={c.rating} />
            </div>
            {c.quote && <blockquote className="mt-1.5 border-l-2 border-accent/60 pl-3">“{c.quote}”</blockquote>}
            {c.gap && <p className="mt-1 text-muted">{c.gap}</p>}
          </li>
        ))}
      </ul>
      <div className="flex flex-wrap items-center gap-3 text-xs text-muted">
        <p className="min-w-56 flex-1">
          {isStale(s, job) && <span className="text-warn">The criteria changed after this score. </span>}
          Rated by {s.model}{s.finishedAt && ` ${ago(s.finishedAt)}`}. Quotes are checked against the résumé; the score is the weighted average of the ratings. AI can be wrong.
        </p>
        {button('Screen again')}
      </div>
    </div>
  );
}

function Resume({ a: { profile, note } }: { a: Application }) {
  const url = fileUrl(profile.resumeFile.id);
  return (
    <div className="space-y-4">
      {note && <div className="rounded-md bg-sunken p-3"><p className="mb-1 text-xs font-medium text-muted">Message from the candidate</p><p className="whitespace-pre-wrap">{note}</p></div>}
      <a href={url} target="_blank" rel="noreferrer" className="btn"><ExternalLink size={14} />Open {profile.resumeFile.name}</a>
      <iframe src={`${url}#navpanes=0&view=FitH`} title={`Résumé of ${profile.name}`} className="hidden h-[70vh] w-full rounded-md border border-line bg-white sm:block" />
      <p className="flex flex-wrap gap-1.5 sm:hidden">{profile.skills.map((s) => <span key={s} className="tag">{s}</span>)}</p>
    </div>
  );
}

function Notes({ a, jobId }: { a: Application; jobId: string }) {
  const [text, setText] = useState('');
  const client = useQueryClient();
  const toast = useToast();
  const refresh = () => {
    client.invalidateQueries({ queryKey: ['application', a.id] });
    client.invalidateQueries({ queryKey: ['applicants', jobId] });
  };
  const add = useMutation({
    mutationFn: () => api(`/applications/${a.id}/notes`, { body: { text } }),
    onSuccess: () => { setText(''); refresh(); }, onError: (e) => toast.bad(messageOf(e)),
  });
  const remove = useMutation({
    mutationFn: (id: string) => api(`/applications/${a.id}/notes/${id}`, { method: 'DELETE' }),
    onSuccess: refresh, onError: (e) => toast.bad(messageOf(e)),
  });
  const submit = (e: FormEvent) => { e.preventDefault(); if (text.trim()) add.mutate(); };
  return (
    <div className="space-y-4">
      <form onSubmit={submit}>
        <label htmlFor="note" className="label">Private note</label>
        <textarea id="note" className="field min-h-20" maxLength={4000} value={text} onChange={(e) => setText(e.target.value)} placeholder="The candidate never sees this." />
        <button className="btn-main mt-2" disabled={!text.trim() || add.isPending}>{add.isPending && <Spinner />}Add note</button>
      </form>
      <ul className="space-y-3">
        {[...a.notes].reverse().map((n) => (
          <li key={n.id} className="rounded-md bg-sunken p-3">
            <div className="flex items-center justify-between text-xs text-muted">
              {n.author}, {ago(n.at)}
              <button aria-label="Delete note" className="hover:text-bad" onClick={() => remove.mutate(n.id)}><Trash2 size={14} /></button>
            </div>
            <p className="mt-1 whitespace-pre-wrap">{n.text}</p>
          </li>
        ))}
      </ul>
    </div>
  );
}

function History({ a }: { a: Application }) {
  return (
    <ol className="space-y-3 border-l border-line pl-4">
      {[...a.history].reverse().map((e) => (
        <li key={e.id}>
          <p>{e.type === 'applied' ? `${e.actor} applied` : e.to === 'withdrawn' ? `${e.actor} withdrew` : `${e.actor} moved from ${stageLabel(e.from!)} to ${stageLabel(e.to)}`}</p>
          <p className="text-xs text-muted">{day(e.at)}, {ago(e.at)}</p>
        </li>
      ))}
    </ol>
  );
}
