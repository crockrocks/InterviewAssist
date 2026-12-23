import { useMutation, useQueryClient } from '@tanstack/react-query';
import { Columns3, List, Pencil, ScanText, Search } from 'lucide-react';
import { useMemo, useState } from 'react';
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom';

import Board from '../components/Board';
import CandidatePanel from '../components/CandidatePanel';
import MoveMenu from '../components/MoveMenu';
import { Empty, Loading, Problem, Score, Spinner } from '../components/ui';
import { busy, isStale, useApplicants, useJob, useMove } from '../lib/applicants';
import { api, messageOf } from '../lib/api';
import { ago, stageLabel, STAGES } from '../lib/format';
import { useToast } from '../lib/toast';
import type { ApplicantCard, Job, Stage } from '../lib/types';

type Sort = 'score' | 'newest' | 'name';
const SORTS: Record<Sort, (a: ApplicantCard, b: ApplicantCard) => number> = {
  score: (a, b) => (b.screening.score ?? -1) - (a.screening.score ?? -1),
  newest: (a, b) => b.appliedAt.localeCompare(a.appliedAt),
  name: (a, b) => a.profile.name.localeCompare(b.profile.name),
};

export default function JobPage() {
  const jobId = useParams().jobId!;
  const [params, setParams] = useSearchParams();
  const job = useJob(jobId);
  const applicants = useApplicants(jobId);
  const move = useMove(jobId);
  const navigate = useNavigate();
  const [search, setSearch] = useState('');
  const [minimum, setMinimum] = useState(0);
  const [sort, setSort] = useState<Sort>('score');
  const [stage, setStage] = useState<Stage | ''>('');
  const [selected, setSelected] = useState<string[]>([]);

  const view = params.get('view') === 'table' ? 'table' : 'board';
  const openId = params.get('candidate');
  const setParam = (key: string, value: string | null) => setParams((p) => {
    if (value) p.set(key, value); else p.delete(key);
    return p;
  }, { replace: key === 'view' });

  const shown = useMemo(() => {
    const words = search.toLowerCase().split(/\s+/).filter(Boolean);
    return (applicants.data ?? []).filter((a) => {
      const text = [a.profile.name, a.profile.position, ...a.profile.skills].join(' ').toLowerCase();
      return words.every((w) => text.includes(w)) && (!minimum || (a.screening.score ?? -1) >= minimum);
    }).sort(SORTS[sort]);
  }, [applicants.data, search, minimum, sort]);

  if (job.isPending || applicants.isPending) return <Loading />;
  const error = job.error ?? applicants.error;
  if (error || !job.data || !applicants.data) return <Problem error={error} retry={() => { job.refetch(); applicants.refetch(); }} />;

  const actions = {
    open: (id: string) => setParam('candidate', id),
    move: (card: ApplicantCard, to: Stage) => move.mutate({ card, to }),
    selected,
    toggle: (id: string) => setSelected((s) => (s.includes(id) ? s.filter((x) => x !== id) : s.length < 4 ? [...s, id] : s)),
  };
  const withdrawn = applicants.data.filter((a) => a.stage === 'withdrawn').length;

  return (
    <>
      <Header job={job.data} applicants={applicants.data} />
      {applicants.data.length === 0 ? (
        <Empty title="No applicants yet">
          {job.data.status === 'open' ? 'This job is visible to candidates. Applicants show up here as they apply.' : 'Open the job so candidates can apply.'}
        </Empty>
      ) : (
        <>
          <div className="mb-4 flex flex-wrap items-center gap-2">
            <div className="relative min-w-48 flex-1 sm:max-w-xs">
              <Search size={15} className="absolute left-3 top-2.5 text-muted" />
              <input type="search" aria-label="Search candidates" placeholder="Name, title or skill" className="field pl-9" value={search} onChange={(e) => setSearch(e.target.value)} />
            </div>
            <select aria-label="Minimum score" className="field w-auto" value={minimum} onChange={(e) => setMinimum(Number(e.target.value))}>
              <option value={0}>Any score</option>{[40, 60, 80].map((n) => <option key={n} value={n}>{n} or higher</option>)}
            </select>
            {view === 'table' && (
              <select aria-label="Stage" className="field w-auto" value={stage} onChange={(e) => setStage(e.target.value as Stage | '')}>
                <option value="">All stages</option>
                {STAGES.map((s) => <option key={s.id} value={s.id}>{s.label}</option>)}<option value="withdrawn">Withdrawn</option>
              </select>
            )}
            <select aria-label="Sort by" className="field w-auto" value={sort} onChange={(e) => setSort(e.target.value as Sort)}>
              <option value="score">Highest score</option><option value="newest">Newest</option><option value="name">Name</option>
            </select>
            <div className="ml-auto flex rounded-md border border-line p-0.5" role="group" aria-label="View">
              {([['board', Columns3], ['table', List]] as const).map(([v, Icon]) => (
                <button key={v} aria-pressed={view === v} onClick={() => setParam('view', v === 'table' ? v : null)}
                  className={`flex items-center gap-1.5 rounded px-2.5 py-1 font-medium capitalize ${view === v ? 'bg-sunken' : 'text-muted'}`}><Icon size={15} />{v}</button>
              ))}
            </div>
          </div>
          {shown.length === 0 ? <Empty title="Nobody matches these filters" action={<button className="btn" onClick={() => { setSearch(''); setMinimum(0); }}>Clear filters</button>} />
            : view === 'board' ? <Board job={job.data} cards={shown} {...actions} />
              : <Table job={job.data} cards={shown.filter((c) => !stage || c.stage === stage)} {...actions} />}
          {view === 'board' && withdrawn > 0 && <p className="text-xs text-muted">{withdrawn} withdrawn, shown in the table view.</p>}
        </>
      )}
      {selected.length > 0 && (
        <div className="fixed inset-x-0 bottom-4 z-40 mx-auto flex w-fit items-center gap-3 rounded-full border border-line bg-panel py-2 pl-5 pr-2 shadow-pop">
          <span>{selected.length} selected{selected.length === 4 && ', the most'}</span>
          <button className="text-muted underline underline-offset-2" onClick={() => setSelected([])}>Clear</button>
          <button className="btn-main rounded-full" disabled={selected.length < 2} onClick={() => navigate(`/jobs/${jobId}/compare?ids=${selected.join(',')}`)}>
            {selected.length < 2 ? 'Pick one more' : 'Compare'}
          </button>
        </div>
      )}
      <CandidatePanel id={openId} card={applicants.data.find((a) => a.id === openId)} job={job.data} onClose={() => setParam('candidate', null)} onMove={actions.move} />
    </>
  );
}

function Header({ job, applicants }: { job: Job; applicants: ApplicantCard[] }) {
  const client = useQueryClient();
  const toast = useToast();
  const waiting = applicants.filter((a) => !['rejected', 'withdrawn', 'hired'].includes(a.stage) && !busy(a.screening)
    && (a.screening.status !== 'done' || isStale(a.screening, job))).length;
  const screen = useMutation({
    mutationFn: () => api<{ queued: number }>(`/jobs/${job.id}/screen`, { method: 'POST' }),
    onSuccess: ({ queued }) => {
      toast.good(`Screening ${queued} ${queued === 1 ? 'résumé' : 'résumés'}.`);
      client.invalidateQueries({ queryKey: ['applicants', job.id] });
    },
    onError: (e) => toast.bad(messageOf(e)),
  });
  return (
    <div className="mb-5 flex flex-wrap items-start gap-3">
      <div className="min-w-60 flex-1">
        <Link to="/jobs" className="text-xs text-muted hover:text-ink">Jobs /</Link>
        <h1>{job.title}{job.status !== 'open' && <span className="tag ml-2 align-middle capitalize">{job.status}</span>}</h1>
        <p className="text-muted">{[job.location, job.level, job.pay].filter(Boolean).join(' · ')}</p>
      </div>
      {job.criteria.length === 0 ? <Link to={`/jobs/${job.id}/edit`} className="btn-main">Add screening criteria</Link>
        : waiting > 0 && <button className="btn" disabled={screen.isPending} onClick={() => screen.mutate()}>{screen.isPending ? <Spinner /> : <ScanText size={15} />}Screen {waiting} waiting</button>}
      <Link to={`/jobs/${job.id}/edit`} className="btn"><Pencil size={14} />Edit job</Link>
    </div>
  );
}

function Table({ job, cards, open, move, selected, toggle }: {
  job: Job; cards: ApplicantCard[]; open: (id: string) => void; move: (c: ApplicantCard, to: Stage) => void; selected: string[]; toggle: (id: string) => void;
}) {
  if (!cards.length) return <Empty title="Nobody in this stage" />;
  return (
    <div className="card overflow-x-auto">
      <table className="w-full min-w-[640px] text-left">
        <thead className="border-b border-line text-xs text-muted">
          <tr>{['Compare', 'Candidate', 'Score', 'Stage', 'Applied', ''].map((h, i) => <th key={i} className="px-4 py-2.5 font-medium">{h || <span className="sr-only">Actions</span>}</th>)}</tr>
        </thead>
        <tbody className="divide-y divide-line">
          {cards.map((c) => (
            <tr key={c.id} className="hover:bg-sunken/50">
              <td className="w-20 px-4 py-2.5"><input type="checkbox" aria-label={`Compare ${c.profile.name}`} className="h-4 w-4 accent-[rgb(var(--accent))]" checked={selected.includes(c.id)} onChange={() => toggle(c.id)} /></td>
              <td className="px-4 py-2.5"><button className="text-left" onClick={() => open(c.id)}><span className="block font-medium hover:underline">{c.profile.name}</span><span className="text-xs text-muted">{c.profile.position}</span></button></td>
              <td className="px-4 py-2.5"><Score screening={c.screening} stale={isStale(c.screening, job)} /></td>
              <td className="px-4 py-2.5">{stageLabel(c.stage)}</td>
              <td className="whitespace-nowrap px-4 py-2.5 text-muted">{ago(c.appliedAt)}</td>
              <td className="px-4 py-2.5 text-right">{c.stage !== 'withdrawn' && <MoveMenu compact stage={c.stage} name={c.profile.name} onMove={(to) => move(c, to)} />}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
