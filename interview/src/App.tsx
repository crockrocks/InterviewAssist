import { lazy, Suspense, useEffect } from 'react';
import { Navigate, Route, Routes, useLocation } from 'react-router-dom';

import Shell from './components/Shell';
import { Loading, Problem } from './components/ui';
import { homeOf, useUser } from './lib/session';
import Welcome from './pages/Welcome';

const Jobs = lazy(() => import('./pages/Jobs'));
const JobEditor = lazy(() => import('./pages/JobEditor'));
const JobPage = lazy(() => import('./pages/JobPage'));
const Compare = lazy(() => import('./pages/Compare'));
const Openings = lazy(() => import('./pages/Openings'));
const Opening = lazy(() => import('./pages/Opening'));
const MyApplications = lazy(() => import('./pages/MyApplications'));
const Profile = lazy(() => import('./pages/Profile'));

export default function App() {
  const { data: user, error, isPending, refetch } = useUser();
  const { pathname } = useLocation();
  useEffect(() => { window.scrollTo(0, 0); }, [pathname]);

  if (isPending) return <div className="mx-auto max-w-3xl p-6"><Loading /></div>;
  if (error) return <div className="mx-auto max-w-3xl p-6"><Problem error={error} retry={() => refetch()} /></div>;
  if (!user) return <Welcome />;

  return (
    <Suspense fallback={<div className="mx-auto max-w-3xl p-6"><Loading /></div>}>
      <Routes>
        <Route element={<Shell user={user} />}>
          {user.role === 'recruiter' ? (
            <>
              <Route path="/jobs" element={<Jobs />} />
              <Route path="/jobs/new" element={<JobEditor />} />
              <Route path="/jobs/:jobId" element={<JobPage />} />
              <Route path="/jobs/:jobId/edit" element={<JobEditor />} />
              <Route path="/jobs/:jobId/compare" element={<Compare />} />
            </>
          ) : (
            <>
              <Route path="/openings" element={<Openings />} />
              <Route path="/openings/:jobId" element={<Opening />} />
              <Route path="/applications" element={<MyApplications />} />
              <Route path="/profile" element={<Profile user={user} />} />
            </>
          )}
          <Route path="*" element={<Navigate to={homeOf(user)} replace />} />
        </Route>
      </Routes>
    </Suspense>
  );
}
