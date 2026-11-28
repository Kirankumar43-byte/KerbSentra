import { ArrowUpRight, ExternalLink, ShieldCheck } from 'lucide-react';
import { Link } from 'react-router-dom';

import { BrandMark } from '@/components/brand/BrandMark';

const repositoryUrl = 'https://github.com/Kirankumar43-byte/KerbSentra.git';

export function PublicFooter() {
  return (
    <footer className="border-t border-ink-700/60 bg-sidebar/70">
      <div className="mx-auto grid max-w-7xl gap-10 px-4 py-14 sm:px-6 lg:grid-cols-[1.3fr_1fr_1fr_1fr] lg:px-8">
        <div className="space-y-4">
          <Link to="/" className="flex items-center gap-3" aria-label="KERBSENTRA home">
            <span className="text-brand-cyan">
              <BrandMark className="h-8 w-8" />
            </span>
            <span className="text-sm font-bold tracking-[0.22em] text-slate-100">KERBSENTRA</span>
          </Link>
          <p className="text-xs font-semibold tracking-[0.18em] text-brand-cyan uppercase">
            Detect. Correlate. Investigate. Respond.
          </p>
          <p className="max-w-sm text-sm leading-relaxed text-slate-500">
            Identity threat intelligence and AI-assisted security operations for evidence-driven
            investigation workflows.
          </p>
        </div>

        <div>
          <p className="mb-3 text-xs font-semibold tracking-widest text-slate-300 uppercase">
            Platform
          </p>
          <div className="grid gap-2 text-sm text-slate-500">
            <a href="#platform" className="hover:text-brand-cyan">
              Platform
            </a>
            <a href="#features" className="hover:text-brand-cyan">
              Features
            </a>
            <a href="#architecture" className="hover:text-brand-cyan">
              Architecture
            </a>
            <a href="#demo" className="hover:text-brand-cyan">
              Demo
            </a>
          </div>
        </div>

        <div>
          <p className="mb-3 text-xs font-semibold tracking-widest text-slate-300 uppercase">
            Console
          </p>
          <div className="grid gap-2 text-sm text-slate-500">
            <Link to="/login" className="hover:text-brand-cyan">
              Login
            </Link>
            <Link to="/dashboard" className="hover:text-brand-cyan">
              Security Console
            </Link>
            <span className="inline-flex items-center gap-1.5 text-slate-500">
              <ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" />
              Simulation-only response
            </span>
          </div>
        </div>

        <div>
          <p className="mb-3 text-xs font-semibold tracking-widest text-slate-300 uppercase">
            Project
          </p>
          <div className="grid gap-2 text-sm text-slate-500">
            <a
              href={repositoryUrl}
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-1.5 hover:text-brand-cyan"
            >
              <ExternalLink className="h-4 w-4" aria-hidden="true" />
              GitHub repository
              <ArrowUpRight className="h-3.5 w-3.5" aria-hidden="true" />
            </a>
            <Link to="/demo" className="hover:text-brand-cyan">
              Demo Environment
            </Link>
          </div>
        </div>
      </div>

      <div className="border-t border-ink-700/50 px-4 py-5 text-center text-[11px] text-slate-600">
        KERBSENTRA displays synthetic demonstration data only where labeled. It does not claim live
        telemetry, live integrations, or autonomous remediation.
      </div>
    </footer>
  );
}
