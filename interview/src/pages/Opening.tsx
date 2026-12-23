import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ArrowLeft, FileText } from 'lucide-react';
import { useState, type FormEvent } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';

import { Area, Loading, Problem, Spinner } from '../components/ui';
import { api, messageOf } from '../lib/api';
import { candidateStage } from '../lib/format';
import { useToast } from '../lib/toast';
import type { Opening as Job, Profile } from '../lib/types';

export default function Opening() {
  const { jobId } = useParams();
  const job = useQuery({ queryKey: ['opening', jobId], queryFn: () => api<Job>(`/openings/${jobId}`) });
  if (job.isPending) return <Loading />;
  const back = <Link to="/openings" className="mb-3 inline-flex items-center gap-1 text-muted hover:text-ink"><ArrowLeft size={14} />All jobs</Link>;
  if (job.error) return <>{back}<Problem error={job.error} /></>;
  const j = job.data;
  return (
    <>
      {back}
      <div className="grid items-start gap-6 lg:grid-cols-[1fr_340px]">
        <article className="card p-6">
          <h1>{j.title}</h1>
          <p className="mt-1 text-muted">{[j.company, j.location, j.level, j.pay].filter(Boolean).join(' · ')}</p>
          <div className="mt-5 max-w-prose whitespace-pre-line leading-relaxed">{j.description}</div>
        </article>
        <aside className="card p-5 lg:sticky lg:top-20"><Apply job={j} /></aside>
      </div>
    </>
  );
}

function Apply({ job }: { job: Job }) {
  const [note, setNote] = useState('');
  const client = useQueryClient();
  const navigate = useNavigate();
  const toast = useToast();
  const profile = useQuery({ queryKey: ['profile'], queryFn: () => api<Profile | null>('/profile') });
  const apply = useMutation({
    mutationFn: () => api(`/openings/${job.id}/apply`, { body: { note } }),
    onSuccess: () => {
      for (const key of ['opening', 'openings', 'my-applications']) client.invalidateQueries({ queryKey: [key] });
      toast.good(`Application sent to ${job.company}.`);
      navigate('/applications');
    },
    onError: (e) => toast.bad(messageOf(e)),
  });
  const submit = (e: FormEvent) => { e.preventDefault(); apply.mutate(); };

  if (job.application && job.application.stage !== 'withdrawn') {
    return <><h2>You applied</h2><p className="mt-1 text-muted">Current stage: {candidateStage(job.application.stage)}.</p><Link to="/applications" className="btn mt-4">See your applications</Link></>;
  }
  if (job.status !== 'open') return <><h2>Closed</h2><p className="mt-1 text-muted">This job no longer takes applications.</p></>;
  if (profile.isPending) return <Loading rows={2} />;
  if (profile.error) return <Problem error={profile.error} retry={() => profile.refetch()} />;
  if (!profile.data) return <><h2>Add your résumé first</h2><p className="mt-1 text-muted">It takes about a minute, and you can reuse it for every job.</p><Link to="/profile" className="btn-main mt-4">Add résumé</Link></>;
  return (
    <form onSubmit={submit} className="space-y-4">
      <h2>Apply</h2>
      <p className="flex items-center gap-2 rounded-md bg-sunken px-3 py-2"><FileText size={16} className="shrink-0 text-muted" /><span className="min-w-0 flex-1 truncate">{profile.data.resumeFile.name}</span><Link to="/profile" className="text-xs underline underline-offset-2">Change</Link></p>
      <Area label="Message (optional)" rows={4} maxLength={8000} value={note} onChange={(e) => setNote(e.target.value)} placeholder="Anything your résumé doesn't say" />
      <button className="btn-main w-full" disabled={apply.isPending}>{apply.isPending && <Spinner />}Send application</button>
      <p className="text-xs text-muted">{job.company} gets your résumé and contact details. AI helps them find relevant experience; a person makes the decision.</p>
    </form>
  );
}
