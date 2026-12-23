import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useNavigate } from 'react-router-dom';

import { api, messageOf } from './api';
import { useToast } from './toast';
import type { Role, User } from './types';

/** The signed-in user, null for a guest, undefined while loading. */
export function useUser() {
  return useQuery({
    queryKey: ['me'],
    queryFn: () => api<User | null>('/me'),
    staleTime: Infinity,
  });
}

export const homeOf = (user: User) => (user.role === 'recruiter' ? '/jobs' : user.hasProfile ? '/openings' : '/profile');

/** Everything that changes who is signed in: forget the last person's data, then go to the right place. */
export function useSwitchUser() {
  const client = useQueryClient();
  const navigate = useNavigate();
  const toast = useToast();

  return useMutation({
    mutationFn: ({ path, body }: { path: string; body: unknown }) => api<User>(path, { body }),
    onSuccess: (user) => {
      client.clear();
      client.setQueryData(['me'], user);
      navigate(homeOf(user));
    },
    onError: (e) => toast.bad(messageOf(e)),
  });
}

export const demoRequest = (role: Role, inDemo = false) => ({ path: inDemo ? '/demo/switch' : '/demo', body: { role } });

export function useSignOut() {
  const client = useQueryClient();
  const navigate = useNavigate();
  return () => {
    client.clear();
    client.setQueryData(['me'], null);
    navigate('/');
  };
}
