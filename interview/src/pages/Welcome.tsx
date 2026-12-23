import { ArrowRight, Quote, UserRound, UsersRound } from 'lucide-react';
import { useState, type FormEvent } from 'react';

import { Logo, ThemeButton } from '../components/Shell';
import { Field, Rating, Spinner } from '../components/ui';
import { demoRequest, useSwitchUser } from '../lib/session';
import type { Role } from '../lib/types';

export default function Welcome() {
  const enter = useSwitchUser();
  const [mode, setMode] = useState<'login' | 'register'>('login');
  const [role, setRole] = useState<Role>('candidate');
  const demo = (as: Role) => enter.mutate(demoRequest(as));

  const submit = (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    const fields = new FormData(e.currentTarget);
    fields.delete('as'); // the choice is already in `role`
    const values = Object.fromEntries(fields);
    enter.mutate(mode === 'login' ? { path: '/login', body: values }
      : { path: '/register', body: { ...values, role } });
  };

  return (
    <div className="mx-auto flex min-h-screen max-w-6xl flex-col px-5 sm:px-8">
      <header className="flex h-16 items-center justify-between"><Logo /><ThemeButton /></header>
      <main className="grid flex-1 items-center gap-10 py-8 lg:grid-cols-[1.15fr_1fr] lg:gap-16">
        <div>
          <h1 className="max-w-xl text-3xl leading-tight sm:text-[2.6rem]">Every score comes with the sentence that earned it.</h1>
          <p className="mt-4 max-w-lg text-base text-muted">
            InterviewAssist reads each résumé against criteria you control, quotes its evidence, and leaves the decision to you.
          </p>
          <div className="mt-7 flex flex-wrap gap-3">
            <button className="btn-main h-11 px-4" disabled={enter.isPending} onClick={() => demo('recruiter')}><UsersRound size={17} />Try as recruiter</button>
            <button className="btn h-11 px-4" disabled={enter.isPending} onClick={() => demo('candidate')}><UserRound size={17} />Try as candidate</button>
            {enter.isPending && <span role="status" className="flex items-center gap-2 text-muted"><Spinner />One moment</span>}
          </div>
          <p className="mt-3 text-xs text-muted">No account needed. You get a private demo with made-up people, deleted after 24 hours.</p>
          <figure className="card mt-10 hidden max-w-lg p-5 sm:block" aria-label="Example of a rated criterion">
            <div className="flex items-center justify-between gap-3"><span className="font-medium">Optimised inference for edge devices</span><Rating value={3} /></div>
            <p className="mt-3 flex gap-2.5"><Quote size={16} className="mt-0.5 shrink-0 text-accent" />Cut inference from 41 ms to 9 ms on Jetson Orin with TensorRT and INT8 quantisation</p>
          </figure>
        </div>

        <section className="card p-6" aria-label={mode === 'login' ? 'Sign in' : 'Create account'}>
          <div className="mb-5 flex gap-1 rounded-md bg-sunken p-1" role="group" aria-label="Sign in or create an account">
            {(['login', 'register'] as const).map((m) => (
              <button key={m} type="button" aria-pressed={mode === m} onClick={() => setMode(m)}
                className={`flex-1 rounded py-1.5 font-medium ${mode === m ? 'bg-panel shadow-sm' : 'text-muted'}`}>{m === 'login' ? 'Sign in' : 'Create account'}</button>
            ))}
          </div>
          <form key={mode} onSubmit={submit} className="space-y-4">
            {mode === 'register' && (
              <>
                <fieldset>
                  <legend className="label">I am</legend>
                  <div className="grid grid-cols-2 gap-2">
                    {([['candidate', 'Looking for a job'], ['recruiter', 'Hiring']] as const).map(([value, label]) => (
                      <label key={value} className={`flex cursor-pointer items-center gap-2 rounded-md border px-3 py-2 ${role === value ? 'border-accent' : 'border-line'}`}>
                        <input type="radio" name="as" value={value} className="accent-[rgb(var(--accent))]" checked={role === value} onChange={() => setRole(value)} />{label}
                      </label>
                    ))}
                  </div>
                </fieldset>
                <Field label="Name" name="name" required maxLength={120} autoComplete="name" />
                {role === 'recruiter' && <Field label="Company" name="company" required maxLength={200} autoComplete="organization" />}
              </>
            )}
            <Field label="Email" name="email" type="email" required autoComplete="email" />
            <Field label="Password" name="password" type="password" required minLength={mode === 'register' ? 8 : undefined}
              hint={mode === 'register' ? 'At least 8 characters.' : undefined} autoComplete={mode === 'login' ? 'current-password' : 'new-password'} />
            <button className="btn-main h-10 w-full" disabled={enter.isPending}>{mode === 'login' ? 'Sign in' : 'Create account'}<ArrowRight size={15} /></button>
          </form>
        </section>
      </main>
    </div>
  );
}
