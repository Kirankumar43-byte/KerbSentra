import { useQuery } from '@tanstack/react-query';
import { KeyRound, ShieldCheck } from 'lucide-react';

import { ErrorState } from '@/components/common/States';
import { DemoBanner } from '@/components/common/DemoBanner';
import { PageHeader } from '@/components/common/PageHeader';
import { Badge } from '@/components/ui/badge';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Skeleton } from '@/components/ui/skeleton';
import { MfaEnrollment } from '@/features/auth/MfaEnrollment';
import { useAuth } from '@/hooks/useAuth';
import { useDemoMode } from '@/features/demo/demoModeContext';
import { api } from '@/services/api';

export function ProfilePage() {
  const { tokens, user } = useAuth();
  const { enabled: demoEnabled } = useDemoMode();
  const profileQuery = useQuery({
    queryKey: ['auth', 'me'],
    queryFn: () => api.me(tokens),
  });

  const profile = profileQuery.data ?? user;

  return (
    <>
      {demoEnabled ? <DemoBanner /> : null}
      <PageHeader
        title="Operator profile"
        description="Current operator identity and permissions as reported by the authentication API."
      />

      {profileQuery.error ? (
        <ErrorState
          message={
            profileQuery.error instanceof Error
              ? profileQuery.error.message
              : 'The profile request failed.'
          }
          onRetry={() => void profileQuery.refetch()}
        />
      ) : null}

      <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
        <Card>
          <CardHeader>
            <CardTitle>Identity</CardTitle>
            <CardDescription>GET /api/v1/auth/me</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            {profileQuery.isPending && !profile ? (
              <div className="space-y-3">
                <Skeleton className="h-5 w-52" />
                <Skeleton className="h-5 w-40" />
                <Skeleton className="h-5 w-32" />
              </div>
            ) : profile ? (
              <dl className="space-y-4 text-sm">
                <div>
                  <dt className="text-xs tracking-wide text-slate-500 uppercase">Display name</dt>
                  <dd className="pt-1 text-slate-100">{profile.display_name}</dd>
                </div>
                <div>
                  <dt className="text-xs tracking-wide text-slate-500 uppercase">Email</dt>
                  <dd className="pt-1 text-slate-100">{profile.email}</dd>
                </div>
                <div>
                  <dt className="text-xs tracking-wide text-slate-500 uppercase">Operator ID</dt>
                  <dd className="pt-1 font-mono text-xs text-slate-300">{profile.id}</dd>
                </div>
                <div className="flex items-center gap-2">
                  <ShieldCheck className="h-4 w-4 text-accent-400" />
                  <dt className="text-slate-300">MFA</dt>
                  <dd>
                    <Badge variant={profile.mfa_enabled ? 'success' : 'neutral'}>
                      {profile.mfa_enabled ? 'Enabled' : 'Not enabled'}
                    </Badge>
                    {profile.mfa_required ? <Badge variant="warning">Required</Badge> : null}
                  </dd>
                </div>
              </dl>
            ) : (
              <p className="text-sm text-slate-500">No profile is available.</p>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Access</CardTitle>
            <CardDescription>Roles and permissions attached to the current token.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-5">
            <div>
              <p className="mb-2 text-xs tracking-wide text-slate-500 uppercase">Roles</p>
              <div className="flex flex-wrap gap-2">
                {profile?.roles.length ? (
                  profile.roles.map((role) => (
                    <Badge key={role} variant="default">
                      {role}
                    </Badge>
                  ))
                ) : (
                  <span className="text-sm text-slate-500">No roles returned.</span>
                )}
              </div>
            </div>
            <div>
              <p className="mb-2 text-xs tracking-wide text-slate-500 uppercase">Permissions</p>
              <div className="flex flex-wrap gap-2">
                {profile?.permissions.length ? (
                  profile.permissions.map((permission) => (
                    <Badge key={permission} variant="neutral" className="font-mono text-[11px]">
                      {permission}
                    </Badge>
                  ))
                ) : (
                  <span className="text-sm text-slate-500">No permissions returned.</span>
                )}
              </div>
            </div>
            <div className="flex items-start gap-2 rounded-lg border border-ink-700 bg-ink-950/50 p-3 text-xs text-slate-400">
              <KeyRound className="mt-0.5 h-4 w-4 shrink-0 text-accent-400" />
              <p>
                Access tokens stay in browser memory. Refresh runs through the HttpOnly cookie with
                an explicit CSRF header; no token is written to browser storage.
              </p>
            </div>
          </CardContent>
        </Card>
      </div>

      <div className="mt-6">
        <MfaEnrollment />
      </div>
    </>
  );
}
