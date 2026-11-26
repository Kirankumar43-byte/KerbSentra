import { Navigate, Outlet, useLocation } from 'react-router-dom';
import type { ReactNode } from 'react';

import { DeniedState } from '@/components/common/States';
import { LoadingScreen } from '@/components/common/LoadingScreen';
import { useAuth } from '@/hooks/useAuth';

interface RequirePermissionProps {
  permissions: string[];
  mode?: 'all' | 'any';
  children?: ReactNode;
}

export function RequirePermission({ permissions, mode = 'all', children }: RequirePermissionProps) {
  const { status, user, denial } = useAuth();
  const location = useLocation();

  if (status === 'loading') {
    return <LoadingScreen label="Checking operator permissions" />;
  }

  if (status !== 'authenticated') {
    return <Navigate to="/login" replace state={{ from: location.pathname }} />;
  }

  if (denial) {
    return <DeniedState message={denial.message} code={denial.code} />;
  }

  const held = user?.permissions ?? [];
  const allowed =
    mode === 'all'
      ? permissions.every((permission) => held.includes(permission))
      : permissions.some((permission) => held.includes(permission));

  if (!allowed) {
    return <DeniedState code="authz.function_denied" />;
  }

  return children ?? <Outlet />;
}
