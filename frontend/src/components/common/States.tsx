import { AlertTriangle, Database, RefreshCw } from 'lucide-react';
import type { ReactNode } from 'react';

import { Alert } from '@/components/ui/alert';
import { Button } from '@/components/ui/button';

interface ErrorStateProps {
  message: string;
  onRetry?: () => void;
}

export function ErrorState({ message, onRetry }: ErrorStateProps) {
  return (
    <Alert className="flex flex-col gap-3 border-red-500/30 bg-red-500/10 text-red-200 sm:flex-row sm:items-center sm:justify-between">
      <span className="flex items-center gap-2">
        <AlertTriangle className="h-4 w-4 shrink-0" />
        {message}
      </span>
      {onRetry ? (
        <Button type="button" variant="outline" size="sm" onClick={onRetry}>
          <RefreshCw className="h-3.5 w-3.5" />
          Retry
        </Button>
      ) : null}
    </Alert>
  );
}

interface DeniedStateProps {
  title?: string;
  message?: string;
  code?: string;
}

export function DeniedState({
  title = 'Access denied',
  message = 'You do not have permission to view this area.',
  code,
}: DeniedStateProps) {
  return (
    <div
      className="flex min-h-64 flex-col items-center justify-center gap-3 rounded-lg border border-red-500/30 bg-red-500/5 p-6 text-center"
      data-testid="access-denied"
    >
      <AlertTriangle className="h-7 w-7 text-red-300" />
      <p className="text-base font-semibold text-slate-100">{title}</p>
      <p className="max-w-md text-sm text-slate-400">{message}</p>
      {code ? <p className="font-mono text-xs text-slate-500">{code}</p> : null}
    </div>
  );
}

interface UnavailableStateProps {
  title: string;
  reason?: string;
  icon?: ReactNode;
}

export function UnavailableState({ title, reason, icon }: UnavailableStateProps) {
  return (
    <div className="flex min-h-40 flex-col items-center justify-center gap-2 rounded-lg border border-dashed border-ink-700 bg-ink-950/40 p-6 text-center">
      <span className="text-slate-500">{icon ?? <Database className="h-6 w-6" />}</span>
      <p className="text-sm font-medium text-slate-300">{title}</p>
      <p className="max-w-md text-xs text-slate-500">
        {reason ?? 'This data source is not part of the implemented API.'}
      </p>
    </div>
  );
}
