import { ArrowLeft } from 'lucide-react';
import { Link, useParams, useSearchParams } from 'react-router-dom';

import MoveMenu from '../components/MoveMenu';
import { Empty, Loading, Problem, Rating, Score } from '../components/ui';
import { isStale, useApplicants, useJob, useMove } from '../lib/applicants';

export default function Compare() {
  const jobId = useParams().jobId!;
  const ids = (useSearchParams()[0].get('ids') ?? '').split(',').slice(0, 4);
  const job = useJob(jobId);
  const applicants = useApplicants(jobId);
  const move = useMove(jobId);
  if (job.isPending || applicants.isPending) return <Loading />;
  const error = job.error ?? applicants.error;
  if (error || !job.data || !applicants.data) return <Problem error={error} />;

  const people = ids.flatMap((id) => applicants.data.find((a) => a.id === id) ?? []);
  const back = <Link to={`/jobs/${jobId}`} className="btn"><ArrowLeft size={15} />Back to {job.data.title}</Link>;
  if (people.length < 2) return <Empty title="Pick at least two candidates to compare" action={back} />;

  return (
    <>
      <div className="mb-5 flex flex-wrap items-center gap-3"><h1 className="flex-1">Compare candidates</h1>{back}</div>
      <div className="card overflow-x-auto">
        <table className="w-full min-w-[720px] table-fixed text-left align-top">
          <thead className="border-b border-line">
            <tr>
              <th className="w-52 px-4 py-3 align-bottom text-xs font-medium text-muted">Criterion</th>
              {people.map((p) => (
                <th key={p.id} scope="col" className="space-y-1.5 px-4 py-3 align-top font-normal">
                  <Link to={`/jobs/${jobId}?candidate=${p.id}`} className="block font-semibold hover:underline">{p.profile.name}</Link>
                  <span className="block text-xs text-muted">{p.profile.position}</span>
                  <span className="flex items-center justify-between"><span className="text-lg"><Score screening={p.screening} stale={isStale(p.screening, job.data)} /></span>
                    <MoveMenu stage={p.stage} name={p.profile.name} onMove={(to) => move.mutate({ card: p, to })} /></span>
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-line">
            {job.data.criteria.map((c) => (
              <tr key={c.id}>
                <th scope="row" className="px-4 py-3 align-top font-medium">{c.label}{c.must && <span className="tag mt-1 block w-fit">Must have</span>}</th>
                {people.map((p) => {
                  // Match on the wording too: after an edit, the same id can mean something else.
                  const rated = p.screening.criteria?.find((r) => r.id === c.id && r.label === c.label);
                  return (
                    <td key={p.id} className="space-y-1 px-4 py-3 align-top">
                      {rated ? <><Rating value={rated.rating} />{rated.quote && <p>“{rated.quote}”</p>}{rated.gap && <p className="text-xs text-muted">{rated.gap}</p>}</>
                        : <span className="text-xs text-muted">Not rated yet</span>}
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}
