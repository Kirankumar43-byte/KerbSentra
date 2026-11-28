import { ArrowLeft, Fingerprint, ScanSearch, ShieldCheck } from 'lucide-react';
import { Link } from 'react-router-dom';

import { BrandMark } from '@/components/brand/BrandMark';
import { ThemeToggle } from '@/components/common/ThemeToggle';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { LoginForm } from '@/features/auth/LoginForm';

export function LoginPage() {
  return (
    <main className="grid min-h-screen bg-canvas lg:grid-cols-[minmax(0,1fr)_minmax(440px,560px)]">
      <section className="relative hidden overflow-hidden border-r border-ink-700/60 p-12 lg:flex lg:flex-col lg:justify-between">
        <div className="hero-grid absolute inset-0" aria-hidden="true" />
        <div className="hero-glow absolute inset-0" aria-hidden="true" />
        <div
          className="cyber-radar absolute -right-24 top-16 h-72 w-72 rounded-full opacity-50"
          aria-hidden="true"
        />
        <div className="relative flex items-center gap-4">
          <span className="text-brand-cyan">
            <BrandMark className="h-12 w-12" />
          </span>
          <div>
            <p className="text-xl font-bold tracking-[0.22em] text-slate-100">KERBSENTRA</p>
            <p className="text-sm text-slate-400">Detect. Correlate. Investigate. Respond.</p>
          </div>
        </div>

        <div className="relative max-w-xl space-y-6">
          <p className="text-xs font-semibold tracking-[0.24em] text-brand-cyan uppercase">
            Secure operator access
          </p>
          <h1 className="text-4xl font-semibold leading-tight tracking-tight text-slate-100">
            Secure Access to KERBSENTRA
          </h1>
          <p className="text-base leading-relaxed text-slate-400">
            Authenticate to access your security operations workspace.
          </p>
          <div className="grid gap-3 pt-2 text-sm text-slate-400">
            <span className="flex items-center gap-2">
              <Fingerprint className="h-4 w-4 text-brand-cyan" aria-hidden="true" />
              Identity-centered investigation and risk context
            </span>
            <span className="flex items-center gap-2">
              <ScanSearch className="h-4 w-4 text-brand-cyan" aria-hidden="true" />
              Evidence-backed detections and correlation
            </span>
            <span className="flex items-center gap-2">
              <ShieldCheck className="h-4 w-4 text-brand-cyan" aria-hidden="true" />
              Controlled, simulation-only response workflows
            </span>
          </div>
        </div>

        <p className="relative max-w-lg text-xs leading-relaxed text-slate-500">
          Access is governed by KERBSENTRA authentication, MFA, RBAC, and audit controls.
        </p>
      </section>

      <section className="relative flex items-center justify-center overflow-hidden p-6 sm:p-10">
        <div className="hero-grid absolute inset-0 opacity-30 lg:hidden" aria-hidden="true" />
        <div className="relative w-full max-w-md space-y-5">
          <div className="flex items-center justify-between">
            <Link
              to="/"
              className="inline-flex items-center gap-2 text-xs text-slate-500 transition-colors hover:text-brand-cyan"
            >
              <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
              Back to public site
            </Link>
            <ThemeToggle />
          </div>

          <Card className="glass-panel card-enter border-ink-700/70">
            <CardHeader className="gap-2 pb-4">
              <div className="mb-2 text-brand-cyan lg:hidden">
                <BrandMark className="h-10 w-10" />
              </div>
              <p className="text-xs font-semibold tracking-[0.2em] text-brand-cyan uppercase">
                Secure Access
              </p>
              <CardTitle className="text-2xl text-slate-100">Operator sign in</CardTitle>
              <CardDescription className="text-slate-400">
                Authenticate to access your security operations workspace.
              </CardDescription>
            </CardHeader>
            <CardContent>
              <LoginForm />
            </CardContent>
          </Card>

          <p className="text-center text-[11px] leading-relaxed text-slate-600">
            Demo data is available on the public site and inside the console when enabled. It is
            never live telemetry.
          </p>
        </div>
      </section>
    </main>
  );
}
