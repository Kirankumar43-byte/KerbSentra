import { ArrowLeft, Fingerprint, ScanSearch, ShieldCheck } from 'lucide-react';
import { Link } from 'react-router-dom';

import { BrandMark } from '@/components/brand/BrandMark';
import { ThemeToggle } from '@/components/common/ThemeToggle';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { LoginForm } from '@/features/auth/LoginForm';

export function LoginPage() {
  return (
    <main className="grid min-h-screen bg-canvas lg:grid-cols-[minmax(0,1fr)_minmax(420px,520px)]">
      <section className="relative hidden flex-col justify-between overflow-hidden border-r border-ink-700/60 p-12 lg:flex">
        <div className="hero-grid absolute inset-0" aria-hidden="true" />
        <div className="hero-glow absolute inset-0" aria-hidden="true" />
        <div className="relative flex items-center gap-4">
          <span className="text-brand-cyan">
            <BrandMark className="h-12 w-12" />
          </span>
          <div>
            <p className="text-xl font-bold tracking-[0.2em] text-slate-100">KERBSENTRA</p>
            <p className="text-sm text-slate-400">Detect. Correlate. Investigate. Respond.</p>
          </div>
        </div>
        <div className="relative max-w-xl space-y-6">
          <p className="text-xs font-semibold tracking-[0.2em] text-brand-cyan uppercase">
            Operator access
          </p>
          <h1 className="text-4xl font-semibold leading-tight tracking-tight text-slate-100">
            Identity threat intelligence for the security operations lab.
          </h1>
          <p className="text-base leading-relaxed text-slate-400">
            Investigate from stored evidence, follow identity relationships, and keep every
            conclusion traceable to its source.
          </p>
          <div className="grid gap-3 pt-2 text-xs text-slate-400">
            <span className="flex items-center gap-2">
              <Fingerprint className="h-4 w-4 text-brand-cyan" aria-hidden="true" />
              Permission-aware identity and risk views
            </span>
            <span className="flex items-center gap-2">
              <ScanSearch className="h-4 w-4 text-brand-cyan" aria-hidden="true" />
              Deterministic detections with stored evidence
            </span>
            <span className="flex items-center gap-2">
              <ShieldCheck className="h-4 w-4 text-brand-cyan" aria-hidden="true" />
              Simulation-only response boundaries
            </span>
          </div>
        </div>
        <p className="relative max-w-lg text-xs leading-relaxed text-slate-500">
          Security operations console. Access is governed by the KERBSENTRA API and operator
          permissions.
        </p>
      </section>

      <section className="flex items-center justify-center p-6 sm:p-10">
        <div className="w-full max-w-md space-y-5">
          <div className="flex justify-end">
            <ThemeToggle />
          </div>
          <Link
            to="/"
            className="inline-flex items-center gap-2 text-xs text-slate-500 transition-colors hover:text-brand-cyan"
          >
            <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
            Back to public site
          </Link>
          <Card className="panel-surface card-enter">
            <CardHeader className="gap-2 pb-4">
              <div className="mb-2 text-brand-cyan lg:hidden">
                <BrandMark className="h-10 w-10" />
              </div>
              <CardTitle className="text-xl">Operator sign in</CardTitle>
              <CardDescription>
                Use an operator account created by the bootstrap or administration API.
              </CardDescription>
            </CardHeader>
            <CardContent>
              <LoginForm />
            </CardContent>
          </Card>
          <p className="text-center text-[11px] leading-relaxed text-slate-600">
            Synthetic demo data is available from the public site and can be enabled inside the
            console. It is never live telemetry.
          </p>
        </div>
      </section>
    </main>
  );
}
