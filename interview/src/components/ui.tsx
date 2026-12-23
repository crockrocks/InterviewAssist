import { Dialog, DialogBackdrop, DialogPanel, DialogTitle } from '@headlessui/react';
import { AlertCircle, Loader2, X } from 'lucide-react';
import { useId, useState, type InputHTMLAttributes, type ReactNode, type TextareaHTMLAttributes } from 'react';

import { messageOf } from '../lib/api';
import type { Screening } from '../lib/types';

export const Spinner = ({ size = 16 }: { size?: number }) => <Loader2 size={size} className="animate-spin" aria-hidden />;

export function Loading({ rows = 4 }: { rows?: number }) {
  return (
    <div role="status" aria-label="Loading" className="space-y-3">
      {Array.from({ length: rows }, (_, i) => <div key={i} className="h-16 animate-pulse rounded-lg bg-sunken" />)}
    </div>
  );
}

export function Problem({ error, retry }: { error: unknown; retry?: () => void }) {
  return (
    <div role="alert" className="card flex flex-wrap items-center gap-3 p-4">
      <AlertCircle size={18} className="text-bad" />
      <p className="flex-1">{messageOf(error)}</p>
      {retry && <button className="btn" onClick={retry}>Try again</button>}
    </div>
  );
}

export function Empty({ title, children, action }: { title: string; children?: ReactNode; action?: ReactNode }) {
  return (
    <div className="rounded-lg border border-dashed border-line px-6 py-12 text-center">
      <h2>{title}</h2>
      {children && <p className="mx-auto mt-1 max-w-md text-muted">{children}</p>}
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}

type FieldProps = { label: string; hint?: string } & InputHTMLAttributes<HTMLInputElement>;

export function Field({ label, hint, className = '', ...input }: FieldProps) {
  const id = useId();
  return (
    <div className={className}>
      <label htmlFor={id} className="label">{label}</label>
      <input id={id} className="field" aria-describedby={hint ? `${id}-hint` : undefined} {...input} />
      {hint && <p id={`${id}-hint`} className="mt-1 text-xs text-muted">{hint}</p>}
    </div>
  );
}

export function Area({ label, hint, ...area }: { label: string; hint?: string } & TextareaHTMLAttributes<HTMLTextAreaElement>) {
  const id = useId();
  return (
    <div>
      <label htmlFor={id} className="label">{label}</label>
      <textarea id={id} className="field min-h-24" aria-describedby={hint ? `${id}-hint` : undefined} {...area} />
      {hint && <p id={`${id}-hint`} className="mt-1 text-xs text-muted">{hint}</p>}
    </div>
  );
}

export function Modal({ open, onClose, title, side = false, children }: {
  open: boolean; onClose: () => void; title: ReactNode; side?: boolean; children: ReactNode;
}) {
  return (
    <Dialog open={open} onClose={onClose} className="relative z-50 focus:outline-none">
      <DialogBackdrop transition className="fixed inset-0 bg-black/40 transition-opacity duration-150 data-[closed]:opacity-0" />
      <div className={`fixed inset-0 flex ${side ? 'justify-end' : 'items-center justify-center p-4'}`}>
        <DialogPanel transition className={`flex flex-col border-line bg-panel shadow-pop transition duration-150 ${side
          ? 'h-full w-full max-w-2xl border-l data-[closed]:translate-x-8 data-[closed]:opacity-0'
          : 'max-h-full w-full max-w-md rounded-xl border data-[closed]:scale-95 data-[closed]:opacity-0'}`}>
          <div className="flex items-start justify-between gap-3 border-b border-line px-5 py-4">
            <DialogTitle as="div" className="min-w-0 flex-1 text-base font-semibold">{title}</DialogTitle>
            <button onClick={onClose} aria-label="Close" className="btn-icon -mr-2 -mt-1.5"><X size={18} /></button>
          </div>
          <div className="min-h-0 flex-1 overflow-y-auto px-5 py-4">{children}</div>
        </DialogPanel>
      </div>
    </Dialog>
  );
}

/** A button that asks "are you sure?" and runs `onConfirm` on yes. */
export function Confirm({ trigger, className, title, body, action, onConfirm }: {
  trigger: ReactNode; className: string; title: string; body: ReactNode; action: string; onConfirm: () => void;
}) {
  const [open, setOpen] = useState(false);
  return (
    <>
      <button type="button" className={className} onClick={() => setOpen(true)}>{trigger}</button>
      <Modal open={open} onClose={() => setOpen(false)} title={title}>
        <div className="text-muted">{body}</div>
        <div className="mt-5 flex justify-end gap-2">
          <button className="btn" onClick={() => setOpen(false)}>Cancel</button>
          <button className="btn-bad" onClick={() => { setOpen(false); onConfirm(); }}>{action}</button>
        </div>
      </Modal>
    </>
  );
}

const RATINGS = ['No evidence', 'Indirect', 'Clear', 'Strong'];

export function Rating({ value }: { value: number }) {
  return (
    <span className="inline-flex items-center gap-1.5 whitespace-nowrap text-xs text-muted">
      <span aria-hidden className="flex gap-0.5">
        {[1, 2, 3].map((n) => <span key={n} className={`h-2 w-3.5 rounded-sm ${n <= value ? 'bg-accent' : 'bg-line'}`} />)}
      </span>
      {RATINGS[value]}
    </span>
  );
}

export function Score({ screening, stale }: { screening: Screening; stale?: boolean }) {
  const { status, score } = screening;
  if (status === 'queued' || status === 'running') {
    return <span className="tag"><Spinner size={12} />{status === 'queued' ? 'Queued' : 'Screening'}</span>;
  }
  if (status === 'failed') return <span className="tag text-bad">Failed</span>;
  if (status === 'none' || score === undefined) return <span className="tag whitespace-nowrap">Not screened</span>;
  return (
    <span className="inline-flex items-center gap-1.5" title={stale ? 'The criteria changed after this score' : undefined}>
      {stale && <span className="tag text-warn">Outdated</span>}
      <span className="font-semibold tabular-nums">{score}<span className="sr-only"> out of 100</span></span>
    </span>
  );
}
