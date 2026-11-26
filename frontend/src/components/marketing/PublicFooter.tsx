import { ArrowUpRight, ExternalLink, ShieldCheck } from 'lucide-react';
import { Link } from 'react-router-dom';

import { BrandMark } from '@/components/brand/BrandMark';

const repositoryUrl = 'https://github.com/Kirankumar43-byte/KerbSentra';

export function PublicFooter() {
  return (
    <footer className="border-t border-ink-700/60 bg-sidebar/60">
      <div className="mx-auto grid max-w-7xl gap-10 px-4 py-12 sm:px-6 lg:grid-cols-[1.4fr_1fr_1fr_1fr] lg:px-8">
        <div className="space-y-4">
          <Link to="/" className="flex items-center gap-3" aria-label="KERBSENTRA home">
            <span className="text-brand-cyan">
              <BrandMark className="h-8 w-8" />
            </span>
            <span className="text-sm font-bold tracking-[0.2em] text-slate-100">KERBSENTRA</span>
          </Link>
          <p className="max-w-sm text-xs leading-relaxed text-slate-500">
            Identity threat intelligence and AI-assisted security operations for isolated,
            evidence-driven security labs.
          </p>
          <p className="text-[11px] text-slate-600">Version 0.3.0 · Phases 1–12 implemented</p>
        </div>

        <div>
          <p className="mb-3 text-xs font-semibold tracking-widest text-slate-300 uppercase">
            Platform
          </p>
          <div className="grid gap-2 text-xs text-slate-500">
            <a href="#features" className="hover:text-brand-cyan">
              Features
            </a>
            <a href="#architecture" className="hover:text-brand-cyan">
              Architecture
            </a>
            <Link to="/demo" className="hover:text-brand-cyan">
              Demo environment
            </Link>
          </div>
        </div>

        <div>
          <p className="mb-3 text-xs font-semibold tracking-widest text-slate-300 uppercase">
            Security
          </p>
          <div className="grid gap-2 text-xs text-slate-500">
            <Link to="/login" className="hover:text-brand-cyan">
              Operator sign in
            </Link>
            <Link to="/dashboard" className="hover:text-brand-cyan">
              Security console
            </Link>
            <span className="inline-flex items-center gap-1.5">
              <ShieldCheck className="h-3 w-3" aria-hidden="true" />
              Simulation-only response
            </span>
          </div>
        </div>

        <div>
          <p className="mb-3 text-xs font-semibold tracking-widest text-slate-300 uppercase">
            Project
          </p>
          <div className="grid gap-2 text-xs text-slate-500">
            <a
              href={`${repositoryUrl}#readme`}
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-1.5 hover:text-brand-cyan"
            >
              Documentation
              <ArrowUpRight className="h-3 w-3" aria-hidden="true" />
            </a>
            <a
              href={repositoryUrl}
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-1.5 hover:text-brand-cyan"
            >
              GitHub
              <ExternalLink className="h-3 w-3" aria-hidden="true" />
            </a>
          </div>
        </div>
      </div>

      <div className="border-t border-ink-700/50 px-4 py-5 text-center text-[11px] text-slate-600">
        KERBSENTRA is a security lab platform. Demo statistics are synthetic and are not production
        telemetry, live detections, or real incident records.
      </div>
    </footer>
  );
}
