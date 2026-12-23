import { X } from 'lucide-react';
import { createContext, useCallback, useContext, useMemo, useRef, useState, type ReactNode } from 'react';

interface Toast { id: number; text: string; bad: boolean }
interface Notify { good: (text: string) => void; bad: (text: string) => void }

const Context = createContext<Notify>({ good: () => {}, bad: () => {} });
export const useToast = () => useContext(Context);

export function ToastProvider({ children }: { children: ReactNode }) {
  const [toasts, setToasts] = useState<Toast[]>([]);
  const next = useRef(1);
  const close = useCallback((id: number) => setToasts((all) => all.filter((t) => t.id !== id)), []);

  const notify = useMemo<Notify>(() => {
    const add = (text: string, bad: boolean) => {
      const id = next.current++;
      setToasts((all) => [...all.slice(-2), { id, text, bad }]);
      setTimeout(() => close(id), bad ? 8000 : 4000);
    };
    return { good: (text) => add(text, false), bad: (text) => add(text, true) };
  }, [close]);

  return (
    <Context.Provider value={notify}>
      {children}
      <div aria-live="polite" className="fixed inset-x-4 bottom-4 z-[60] flex flex-col items-center gap-2 sm:left-auto sm:items-end">
        {toasts.map((t) => (
          <div key={t.id} className={`card flex max-w-sm items-start gap-3 px-4 py-3 shadow-pop ${t.bad ? 'border-bad/50 text-bad' : ''}`}>
            <span>{t.text}</span>
            <button onClick={() => close(t.id)} aria-label="Dismiss" className="text-muted hover:text-ink"><X size={16} /></button>
          </div>
        ))}
      </div>
    </Context.Provider>
  );
}
