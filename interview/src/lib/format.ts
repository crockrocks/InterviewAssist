import type { Stage } from './types';

export const STAGES: { id: Stage; label: string }[] = [
  { id: 'applied', label: 'Applied' },
  { id: 'shortlisted', label: 'Shortlisted' },
  { id: 'interview', label: 'Interview' },
  { id: 'offer', label: 'Offer' },
  { id: 'hired', label: 'Hired' },
  { id: 'rejected', label: 'Rejected' },
];

export const stageLabel = (stage: Stage) => STAGES.find((s) => s.id === stage)?.label ?? 'Withdrawn';
/** The same stage in the words a candidate sees. */
export const candidateStage = (stage: Stage) => (stage === 'rejected' ? 'Not selected' : stageLabel(stage));

const relative = new Intl.RelativeTimeFormat('en', { numeric: 'auto' });

export function ago(iso: string): string {
  const minutes = Math.round((new Date(iso).getTime() - Date.now()) / 60000);
  if (Math.abs(minutes) < 1) return 'just now';
  if (Math.abs(minutes) < 60) return relative.format(minutes, 'minute');
  if (Math.abs(minutes) < 60 * 24) return relative.format(Math.round(minutes / 60), 'hour');
  return relative.format(Math.round(minutes / 1440), 'day');
}

export const day = (iso: string) => new Date(iso).toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' });
export const externalUrl = (url: string) => (/^https?:\/\//i.test(url) ? url : `https://${url}`);
