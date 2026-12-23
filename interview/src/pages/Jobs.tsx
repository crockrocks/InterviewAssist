import { useQuery } from '@tanstack/react-query';
import { Plus } from 'lucide-react';
import { useState } from 'react';
import { Link } from 'react-router-dom';

import { Empty, Loading, Problem } from '../components/ui';
import { api } from '../lib/api';
import { ago, STAGES } from '../lib/format';
import type { JobRow } from '../lib/types';

const FILTERS = ['open', 'draft', 'closed'] as const;

export default function Jobs() {
  const jobs = useQuery({ queryKey: ['jobs'], queryFn: () => api<JobRow[]>('/jobs') });
  const [status, setStatus] = useState<(typeof FILTERS)[number]>('open');
  const newJob = <Link to="/jobs/new" className="btn-main"><Plus size={16} />New job</Link>;
  const shown = jobs.data?.filter((j) => j.status === status) ?? [];

  return (
    <>
      <div className="mb-5 flex flex-wrap items-center gap-3">
        <h1 className="flex-1">Jobs</h1>
        {newJob}
      </div>
      {jobs.isPending ? <Loading /> : jobs.error ? <Problem error={jobs.error} retry={() => jobs.refetch()} /> : jobs.data.length === 0 ? (
        <Empty title="Post your first job" action={newJob}>
          Paste a job description, let the AI draft the screening criteria, and edit them until they match what you need.
        </Empty>
      ) : (
        <>
          <div className="mb-3 flex gap-1" role="group" aria-label="Filter by status">
            {FILTERS.map((f) => (
              <button key={f} aria-pressed={status === f} onClick={() => setStatus(f)}
                className={`rounded-md px-3 py-1.5 font-medium capitalize ${status === f ? 'bg-sunken' : 'text-muted hover:text-ink'}`}>
                {f} <span className="tabular-nums text-muted">{jobs.data.filter((j) => j.status === f).length}</span>
              </button>
            ))}
          </div>
          {shown.length === 0 ? <Empty title={`No ${status} jobs`} /> : (
            <ul className="card divide-y divide-line">
              {shown.map((job) => <Row key={job.id} job={job} />)}
            </ul>
          )}
        </>
      )}
    </>
  );
}

function Row({ job }: { job: JobRow }) {
  const active = STAGES.filter((s) => s.id !== 'rejected');
  const total = active.reduce((sum, s) => sum + (job.counts[s.id] ?? 0), 0);
  return (
    <li>
      <Link to={`/jobs/${job.id}`} className="flex flex-col gap-3 px-4 py-4 transition-colors hover:bg-sunken/60 md:flex-row md:items-center">
        <div className="min-w-0 flex-1">
          <h2 className="truncate">{job.title}</h2>
          <p className="text-muted">{[job.location, job.level, `posted ${ago(job.createdAt)}`].filter(Boolean).join(' · ')}</p>
        </div>
        {total === 0 ? <p className="text-muted">No active candidates</p> : (
          <dl className="flex gap-4">
            {active.map((s) => (
              <div key={s.id} className={`text-center ${job.counts[s.id] ? '' : 'opacity-40'}`}>
                <dd className="text-base font-semibold tabular-nums">{job.counts[s.id] ?? 0}</dd>
                <dt className="text-xs text-muted">{s.label}</dt>
              </div>
            ))}
          </dl>
        )}
      </Link>
    </li>
  );
}
