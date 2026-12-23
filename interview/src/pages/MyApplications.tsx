import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Check } from 'lucide-react';
import { Link } from 'react-router-dom';

import { Confirm, Empty, Loading, Problem } from '../components/ui';
import { api, messageOf } from '../lib/api';
import { candidateStage, day } from '../lib/format';
import { useToast } from '../lib/toast';
import type { MyApplication, Stage } from '../lib/types';

const PATH: Stage[] = ['applied', 'shortlisted', 'interview', 'offer', 'hired'];

export default function MyApplications() {
  const mine = useQuery({ queryKey: ['my-applications'], queryFn: () => api<MyApplication[]>('/my-applications') });
  return (
    <div className="mx-auto max-w-3xl">
      <h1 className="mb-4">My applications</h1>
      {mine.isPending ? <Loading /> : mine.error ? <Problem error={mine.error} retry={() => mine.refetch()} /> : mine.data.length === 0
        ? <Empty title="You haven't applied yet" action={<Link to="/openings" className="btn-main">Find jobs</Link>}>Your applications and their progress show up here.</Empty>
        : <ul className="space-y-3">{mine.data.map((a) => <Item key={a.id} a={a} />)}</ul>}
    </div>
  );
}

function Item({ a }: { a: MyApplication }) {
  const client = useQueryClient();
  const toast = useToast();
  const withdraw = useMutation({
    mutationFn: () => api(`/my-applications/${a.id}/withdraw`, { method: 'POST' }),
    onSuccess: () => {
      toast.good('Application withdrawn.');
      for (const key of ['my-applications', 'openings', 'opening']) client.invalidateQueries({ queryKey: [key] });
    },
    onError: (e) => toast.bad(messageOf(e)),
  });
  const over = a.stage === 'rejected' || a.stage === 'withdrawn';
  const reached = PATH.indexOf(a.stage);
  const when = (stage: Stage) => a.history.filter((h) => h.to === stage).at(-1)?.at;
  const ended = when(a.stage);

  return (
    <li className="card p-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2>{a.job ? <Link className="hover:underline" to={`/openings/${a.job.id}`}>{a.job.title}</Link> : 'This job was removed'}</h2>
          <p className="text-muted">{[a.job?.company, `applied ${day(a.appliedAt)}`].filter(Boolean).join(' · ')}</p>
        </div>
        {!over && a.stage !== 'hired' && (
          <Confirm trigger="Withdraw" className="btn" title="Withdraw this application?" action="Withdraw"
            body={`${a.job?.company ?? 'The company'} will see that you withdrew. You can apply again while the job is open.`} onConfirm={() => withdraw.mutate()} />
        )}
      </div>
      {over ? <p className="mt-3"><span className="tag">{candidateStage(a.stage)}</span>{ended && <span className="ml-2 text-xs text-muted">{day(ended)}</span>}</p> : (
        <ol className="mt-4 grid grid-cols-5 gap-1.5">
          {PATH.map((stage, i) => {
            const at = i <= reached ? when(stage) : undefined;
            return (
              <li key={stage} aria-current={i === reached ? 'step' : undefined}>
                <div className={`h-1.5 rounded-full ${i <= reached ? 'bg-accent' : 'bg-line'}`} />
                <p className={`mt-1.5 flex items-center gap-1 text-[11px] sm:text-xs ${i === reached ? 'font-semibold' : 'text-muted'}`}>{i < reached && <Check size={12} className="hidden sm:block" />}<span className="truncate">{candidateStage(stage)}</span></p>
                {at && <p className="hidden text-xs text-muted sm:block">{day(at)}</p>}
              </li>
            );
          })}
        </ol>
      )}
    </li>
  );
}
