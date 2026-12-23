import { keepPreviousData, useQuery } from '@tanstack/react-query';
import { Search } from 'lucide-react';
import { useDeferredValue, useState } from 'react';
import { Link } from 'react-router-dom';

import { Empty, Loading, Problem } from '../components/ui';
import { api } from '../lib/api';
import { ago, candidateStage } from '../lib/format';
import type { OpeningCard, Stage } from '../lib/types';

export default function Openings() {
  const [search, setSearch] = useState('');
  const q = useDeferredValue(search.trim());
  const jobs = useQuery({
    queryKey: ['openings', q], placeholderData: keepPreviousData,
    queryFn: () => api<(OpeningCard & { myStage: Stage | null })[]>(`/openings?q=${encodeURIComponent(q)}`),
  });
  return (
    <div className="mx-auto max-w-3xl">
      <h1 className="mb-4">Find jobs</h1>
      <div className="relative mb-4">
        <Search size={16} className="absolute left-3 top-3 text-muted" />
        <input type="search" aria-label="Search jobs" className="field py-2.5 pl-10" placeholder="Title, skill, company or place" value={search} onChange={(e) => setSearch(e.target.value)} />
      </div>
      {jobs.isPending ? <Loading /> : jobs.error ? <Problem error={jobs.error} retry={() => jobs.refetch()} /> : jobs.data.length === 0 ? (
        q ? <Empty title={`No jobs match “${q}”`} action={<button className="btn" onClick={() => setSearch('')}>Clear search</button>} />
          : <Empty title="No open jobs right now">New ones appear here as soon as a company posts them.</Empty>
      ) : (
        <ul className="card divide-y divide-line">
          {jobs.data.map((j) => (
            <li key={j.id}>
              <Link to={`/openings/${j.id}`} className="block px-5 py-4 hover:bg-sunken/60">
                <div className="flex items-start justify-between gap-3">
                  <h2>{j.title}</h2>
                  {j.myStage && <span className="tag text-accent">{candidateStage(j.myStage)}</span>}
                </div>
                <p className="text-muted">{[j.company, j.location, j.level, j.pay].filter(Boolean).join(' · ')}</p>
                {j.summary && <p className="mt-1.5">{j.summary}</p>}
                <p className="mt-1.5 text-xs text-muted">Posted {ago(j.createdAt)}</p>
              </Link>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
