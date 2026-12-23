import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import { api, messageOf } from './api';
import { stageLabel } from './format';
import { useToast } from './toast';
import type { ApplicantCard, Job, Screening, Stage } from './types';

export const useJob = (jobId: string) => useQuery({ queryKey: ['job', jobId], queryFn: () => api<Job>(`/jobs/${jobId}`) });

export const busy = (s: Screening) => s.status === 'queued' || s.status === 'running';
export const isStale = (s: Screening, job: Job) => s.status === 'done' && s.criteriaVersion !== job.criteriaVersion;

export const useApplicants = (jobId: string) => useQuery({
  queryKey: ['applicants', jobId],
  queryFn: () => api<ApplicantCard[]>(`/jobs/${jobId}/applications`),
  refetchInterval: (query) => (query.state.data?.some((a) => busy(a.screening)) ? 2000 : false),
});

/** Move a candidate: the card jumps at once, and jumps back if the server refuses. */
export function useMove(jobId: string) {
  const client = useQueryClient();
  const toast = useToast();
  const key = ['applicants', jobId];
  return useMutation({
    mutationFn: ({ card, to }: { card: ApplicantCard; to: Stage }) =>
      api(`/applications/${card.id}/stage`, { body: { expected: card.stage, to } }),
    onMutate: async ({ card, to }) => {
      await client.cancelQueries({ queryKey: key });
      const before = client.getQueryData<ApplicantCard[]>(key);
      client.setQueryData<ApplicantCard[]>(key, (all) => all?.map((a) => (a.id === card.id ? { ...a, stage: to } : a)));
      return { before };
    },
    onError: (error, _, context) => {
      client.setQueryData(key, context?.before);
      toast.bad(messageOf(error));
    },
    onSuccess: (_, { card, to }) => toast.good(`${card.profile.name} moved to ${stageLabel(to)}.`),
    onSettled: (_, __, { card }) => {
      client.invalidateQueries({ queryKey: key });
      client.invalidateQueries({ queryKey: ['application', card.id] });
      client.invalidateQueries({ queryKey: ['jobs'] });
    },
  });
}
