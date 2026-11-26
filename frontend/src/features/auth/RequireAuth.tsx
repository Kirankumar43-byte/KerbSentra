import { useEffect } from 'react';
import { Navigate, Outlet, useLocation } from 'react-router-dom';

import { DeniedState } from '@/components/common/States';
import { LoadingScreen } from '@/components/common/LoadingScreen';
import { useAuth } from '@/hooks/useAuth';

export function RequireAuth() {
  const { status, denial, clearDenial } = useAuth();
  const location = useLocation();

  useEffect(() => {
    clearDenial();
  }, [clearDenial, location.pathname]);

  if (status === 'loading') {
    return <LoadingScreen label="Restoring secure session" />;
  }

  if (status !== 'authenticated') {
    return <Navigate to="/login" replace state={{ from: location.pathname }} />;
  }

  if (denial) {
    return <DeniedState message={denial.message} code={denial.code} />;
  }

  return <Outlet />;
}
