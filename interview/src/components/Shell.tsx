import { useMutation } from '@tanstack/react-query';
import { Menu, MenuButton, MenuItem, MenuItems } from '@headlessui/react';
import { ArrowLeftRight, ChevronDown, LogOut, Moon, Sun } from 'lucide-react';
import { useState } from 'react';
import { Link, NavLink, Outlet } from 'react-router-dom';

import { api, messageOf } from '../lib/api';
import { demoRequest, homeOf, useSignOut, useSwitchUser } from '../lib/session';
import { useToast } from '../lib/toast';
import type { User } from '../lib/types';

const LINKS = {
  recruiter: [['/jobs', 'Jobs']],
  candidate: [['/openings', 'Find jobs'], ['/applications', 'My applications'], ['/profile', 'Résumé']],
} as const;

export function Logo() {
  return (
    <span className="flex items-center gap-2 font-semibold tracking-tight">
      <img src={`${import.meta.env.BASE_URL}favicon.svg`} alt="" className="h-6 w-6" />
      InterviewAssist
    </span>
  );
}

export function ThemeButton() {
  const [dark, setDark] = useState(() => document.documentElement.classList.contains('dark'));
  const toggle = () => {
    document.documentElement.classList.toggle('dark', !dark);
    try { localStorage.setItem('theme', dark ? 'light' : 'dark'); } catch { /* storage blocked: lasts until reload */ }
    setDark(!dark);
  };
  return (
    <button className="btn-icon" onClick={toggle} aria-label={dark ? 'Use light mode' : 'Use dark mode'}>
      {dark ? <Sun size={17} /> : <Moon size={17} />}
    </button>
  );
}

export default function Shell({ user }: { user: User }) {
  const toast = useToast();
  const signedOut = useSignOut();
  const switchUser = useSwitchUser();
  const signOut = useMutation({
    mutationFn: () => api('/logout', { method: 'POST' }),
    onSuccess: signedOut,
    onError: (e) => toast.bad(messageOf(e)),
  });
  const other = user.role === 'recruiter' ? 'candidate' : 'recruiter';

  return (
    <div className="flex min-h-screen flex-col">
      <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:z-50 focus:m-2 focus:rounded focus:bg-panel focus:p-2">Skip to content</a>
      {user.demo && (
        <div className="flex flex-wrap items-center justify-center gap-x-3 gap-y-1 bg-sunken px-4 py-1.5 text-center text-xs text-muted">
          <span>Demo with made-up people. It deletes itself after 24 hours.</span>
          <button className="inline-flex items-center gap-1 font-medium text-ink underline underline-offset-2"
            disabled={switchUser.isPending} onClick={() => switchUser.mutate(demoRequest(other, true))}>
            <ArrowLeftRight size={12} /> See the {other} side
          </button>
        </div>
      )}
      <header className="sticky top-0 z-30 border-b border-line bg-panel">
        <div className="mx-auto flex h-14 max-w-7xl items-center gap-4 px-4 sm:px-6">
          <Link to={homeOf(user)}><Logo /></Link>
          <nav className="hidden flex-1 gap-1 sm:flex" aria-label="Main"><Links user={user} /></nav>
          <div className="ml-auto flex items-center gap-1">
            <ThemeButton />
            <Menu>
              <MenuButton className="btn border-transparent bg-transparent">
                <span className="max-w-32 truncate">{user.name}</span><ChevronDown size={14} />
              </MenuButton>
              <MenuItems anchor={{ to: 'bottom end', gap: 6 }} className="menu">
                <div className="px-2.5 py-1.5 text-xs text-muted">{user.demo ? `Demo ${user.role}` : user.email}{user.company && <><br />{user.company}</>}</div>
                <MenuItem><button className="menu-item" onClick={() => signOut.mutate()}><LogOut size={15} />Sign out</button></MenuItem>
              </MenuItems>
            </Menu>
          </div>
        </div>
        <nav className="flex gap-1 overflow-x-auto border-t border-line px-3 py-1 sm:hidden" aria-label="Main"><Links user={user} /></nav>
      </header>
      <main id="main" className="mx-auto w-full max-w-7xl flex-1 px-4 py-6 sm:px-6"><Outlet /></main>
    </div>
  );
}

function Links({ user }: { user: User }) {
  return LINKS[user.role].map(([to, label]) => (
    <NavLink key={to} to={to} className={({ isActive }) =>
      `whitespace-nowrap rounded-md px-3 py-1.5 font-medium ${isActive ? 'bg-sunken text-ink' : 'text-muted hover:text-ink'}`}>
      {label}
    </NavLink>
  ));
}
