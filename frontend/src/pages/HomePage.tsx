import {
  Activity,
  ArrowRight,
  Bot,
  Crosshair,
  Fingerprint,
  LayoutDashboard,
  Radio,
  ScanSearch,
  ShieldAlert,
  ShieldCheck,
  Target,
  Workflow,
  type LucideIcon,
} from 'lucide-react';
import { Link } from 'react-router-dom';

import { ArchitectureFlow } from '@/components/marketing/ArchitectureFlow';
import { PublicFooter } from '@/components/marketing/PublicFooter';
import { PublicNavbar } from '@/components/marketing/PublicNavbar';
import { SecurityNetworkVisual } from '@/components/marketing/SecurityNetworkVisual';
import { MetricCard } from '@/components/dashboard/MetricCard';
import { SeverityBadge } from '@/components/dashboard/SeverityBadge';
import { Button } from '@/components/ui/button';
import { demoAlerts, demoStatistics } from '@/data/demoData';

const features: { title: string; description: string; icon: LucideIcon }[] = [
  {
    title: 'Identity Threat Intelligence',
    description: 'Connect identities, privileges, and behavior into explainable risk context.',
    icon: Fingerprint,
  },
  {
    title: 'Active Directory Security',
    description:
      'Inspect privileged changes and directory activity through fixture-backed readiness.',
    icon: ShieldCheck,
  },
  {
    title: 'Security Event Monitoring',
    description: 'Normalize Windows Security, Sysmon, and synthetic Wazuh telemetry for review.',
    icon: Radio,
  },
  {
    title: 'Threat Detection',
    description: 'Run deterministic rules with replay, evidence, and narrow Sigma compatibility.',
    icon: ScanSearch,
  },
  {
    title: 'Risk Analytics',
    description: 'Review reproducible risk snapshots with traceable indicators and explanations.',
    icon: Activity,
  },
  {
    title: 'AI-Assisted Investigations',
    description:
      'Generate structured investigation support without replacing deterministic evidence.',
    icon: Bot,
  },
  {
    title: 'Incident Management',
    description: 'Track case-scoped incidents, notes, evidence custody, and status transitions.',
    icon: ShieldAlert,
  },
  {
    title: 'Security Response Simulation',
    description: 'Plan and approve simulated response actions inside an allowlisted lab boundary.',
    icon: Workflow,
  },
  {
    title: 'MITRE ATT&CK Coverage',
    description: 'Map detection rules and techniques to a clear coverage view for analysts.',
    icon: Target,
  },
  {
    title: 'Threat Intelligence Workbench',
    description: 'Review indicators and fixture-backed enrichment with explicit source labeling.',
    icon: Crosshair,
  },
];

export function HomePage() {
  return (
    <div className="min-h-screen bg-canvas">
      <PublicNavbar />

      <main>
        <section id="home" className="relative overflow-hidden scroll-mt-20">
          <div className="hero-grid absolute inset-0" aria-hidden="true" />
          <div className="mx-auto grid max-w-7xl gap-12 px-4 pt-16 pb-20 sm:px-6 lg:grid-cols-[1.05fr_0.95fr] lg:items-center lg:px-8 lg:pt-24">
            <div className="card-enter relative space-y-7">
              <div className="inline-flex items-center gap-2 rounded-full border border-brand-cyan/25 bg-brand-cyan/5 px-3 py-1 text-[11px] font-semibold tracking-widest text-brand-cyan uppercase">
                <ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" />
                Enterprise SOC Platform
              </div>
              <h1 className="max-w-3xl text-4xl leading-[1.08] font-semibold tracking-tight text-slate-50 sm:text-5xl lg:text-6xl">
                Defend Identity. Detect Threats. Secure Your Enterprise.
              </h1>
              <p className="max-w-2xl text-base leading-relaxed text-slate-400">
                KerbSentra is an AI-assisted security operations and identity threat intelligence
                platform designed to monitor, investigate, and understand enterprise security
                threats.
              </p>
              <div className="flex flex-wrap items-center gap-3">
                <Button asChild size="lg">
                  <a href="#platform" className="gap-2">
                    Explore Platform
                    <ArrowRight className="h-4 w-4" aria-hidden="true" />
                  </a>
                </Button>
                <Button asChild variant="outline" size="lg">
                  <Link to="/dashboard" className="gap-2">
                    <LayoutDashboard className="h-4 w-4" aria-hidden="true" />
                    Open Security Console
                  </Link>
                </Button>
                <Button asChild variant="ghost" size="lg">
                  <Link to="/demo">View demo data</Link>
                </Button>
              </div>
              <div className="flex flex-wrap gap-x-6 gap-y-2 text-[11px] tracking-wide text-slate-500 uppercase">
                <span>Evidence-driven</span>
                <span>Permission-aware</span>
                <span>Simulation-only response</span>
              </div>
            </div>
            <SecurityNetworkVisual />
          </div>
        </section>

        <section
          id="platform"
          className="scroll-mt-20 border-y border-ink-700/50 bg-ink-900/30 py-16"
        >
          <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
            <div className="mb-10 max-w-2xl space-y-3">
              <p className="text-xs font-semibold tracking-[0.2em] text-brand-cyan uppercase">
                Platform
              </p>
              <h2 className="text-3xl font-semibold tracking-tight text-slate-100">
                One workspace for identity-centered defense
              </h2>
              <p className="text-sm leading-relaxed text-slate-400">
                Purpose-built screens expose only implemented API capabilities. Every conclusion
                stays connected to stored evidence and an explicit source boundary.
              </p>
            </div>
            <div
              id="features"
              className="grid gap-4 scroll-mt-20 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-5"
            >
              {features.map(({ title, description, icon: Icon }, index) => (
                <div
                  key={title}
                  className="panel-surface panel-hover card-enter group rounded-xl p-5"
                  style={{ animationDelay: `${index * 50}ms` }}
                >
                  <span className="grid h-11 w-11 place-items-center rounded-lg bg-brand-blue/10 text-brand-cyan ring-1 ring-brand-cyan/20 transition-colors group-hover:bg-brand-cyan/15">
                    <Icon className="h-5 w-5" aria-hidden="true" />
                  </span>
                  <h3 className="pt-4 text-sm font-semibold text-slate-100">{title}</h3>
                  <p className="pt-2 text-xs leading-relaxed text-slate-500">{description}</p>
                </div>
              ))}
            </div>
          </div>
        </section>

        <section id="intelligence" className="scroll-mt-20 py-20">
          <div className="mx-auto grid max-w-7xl gap-10 px-4 sm:px-6 lg:grid-cols-[0.9fr_1.1fr] lg:px-8">
            <div className="space-y-5">
              <p className="text-xs font-semibold tracking-[0.2em] text-brand-cyan uppercase">
                Threat Intelligence
              </p>
              <h2 className="text-3xl font-semibold tracking-tight text-slate-100">
                Signal, context, and evidence in one investigation path
              </h2>
              <p className="text-sm leading-relaxed text-slate-400">
                Analysts move from telemetry to alerts, correlation, identity risk, and case
                evidence without leaving the console. Threat intelligence remains explicitly
                source-labeled and never invents enrichment when no provider is configured.
              </p>
              <Button asChild variant="outline">
                <Link to="/demo" className="gap-2">
                  Explore the synthetic workspace
                  <ArrowRight className="h-4 w-4" aria-hidden="true" />
                </Link>
              </Button>
            </div>
            <div className="grid gap-4">
              {demoAlerts.slice(0, 3).map((alert) => (
                <div
                  key={alert.id}
                  className="panel-surface flex flex-wrap items-center justify-between gap-3 rounded-xl p-5"
                >
                  <div className="min-w-0">
                    <div className="flex flex-wrap items-center gap-2">
                      <h3 className="text-sm font-semibold text-slate-100">{alert.title}</h3>
                      <SeverityBadge severity={alert.severity} />
                    </div>
                    <p className="pt-2 font-mono text-[11px] text-slate-500">
                      {alert.rule} · {alert.mitre.join(', ')}
                    </p>
                  </div>
                  <span className="rounded-md border border-amber-500/30 bg-amber-500/10 px-2 py-1 text-[10px] font-semibold tracking-wide text-amber-200 uppercase">
                    Demo data
                  </span>
                </div>
              ))}
            </div>
          </div>
        </section>

        <section
          id="architecture"
          className="scroll-mt-20 border-y border-ink-700/50 bg-ink-900/30 py-20"
        >
          <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
            <div className="mb-10 max-w-2xl space-y-3">
              <p className="text-xs font-semibold tracking-[0.2em] text-brand-cyan uppercase">
                Architecture
              </p>
              <h2 className="text-3xl font-semibold tracking-tight text-slate-100">
                Telemetry to decision, with a traceable path
              </h2>
              <p className="text-sm leading-relaxed text-slate-400">
                The platform separates ingestion, deterministic analysis, investigation, and
                presentation so security logic stays reproducible while the interface stays focused
                on analyst work.
              </p>
            </div>
            <ArchitectureFlow />
          </div>
        </section>

        <section className="py-20">
          <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
            <div className="mb-8 flex flex-wrap items-end justify-between gap-4">
              <div className="space-y-2">
                <p className="text-xs font-semibold tracking-[0.2em] text-brand-cyan uppercase">
                  Platform scale
                </p>
                <h2 className="text-3xl font-semibold tracking-tight text-slate-100">
                  Built for high-volume security workflows
                </h2>
              </div>
              <span className="rounded-md border border-amber-500/30 bg-amber-500/10 px-3 py-1.5 text-[11px] font-semibold tracking-wide text-amber-200 uppercase">
                Demo data · fictional values
              </span>
            </div>
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {demoStatistics.map(({ label, value, suffix, tone }) => (
                <MetricCard
                  key={label}
                  label={label}
                  value={value}
                  suffix={suffix}
                  icon={Activity}
                  tone={tone}
                  hint="Synthetic example value for interface demonstration."
                  demoLabel
                />
              ))}
            </div>
          </div>
        </section>

        <section id="about" className="scroll-mt-20 border-t border-ink-700/50 bg-ink-900/30 py-20">
          <div className="mx-auto grid max-w-7xl gap-8 px-4 sm:px-6 lg:grid-cols-[1fr_1fr] lg:px-8">
            <div className="space-y-4">
              <p className="text-xs font-semibold tracking-[0.2em] text-brand-cyan uppercase">
                About
              </p>
              <h2 className="text-3xl font-semibold tracking-tight text-slate-100">
                A serious lab platform with honest boundaries
              </h2>
              <p className="text-sm leading-relaxed text-slate-400">
                KerbSentra is implemented through Phase 12 as a private, evidence-driven security
                lab. It does not claim live enterprise telemetry, autonomous remediation, or
                production deployment. The interface is designed to make implemented capabilities
                clear and to keep synthetic data visibly separate from real records.
              </p>
            </div>
            <div className="grid gap-4 sm:grid-cols-2">
              <div className="panel-surface rounded-xl p-5">
                <p className="text-sm font-semibold text-slate-100">Evidence first</p>
                <p className="pt-2 text-xs leading-relaxed text-slate-500">
                  Detections, correlations, and investigations are tied to stored source records.
                </p>
              </div>
              <div className="panel-surface rounded-xl p-5">
                <p className="text-sm font-semibold text-slate-100">Safe by design</p>
                <p className="pt-2 text-xs leading-relaxed text-slate-500">
                  Response actions stay in simulation and require lab authorization boundaries.
                </p>
              </div>
              <div className="panel-surface rounded-xl p-5">
                <p className="text-sm font-semibold text-slate-100">RBAC throughout</p>
                <p className="pt-2 text-xs leading-relaxed text-slate-500">
                  Navigation and routes follow permissions returned by the API.
                </p>
              </div>
              <div className="panel-surface rounded-xl p-5">
                <p className="text-sm font-semibold text-slate-100">Explainable analytics</p>
                <p className="pt-2 text-xs leading-relaxed text-slate-500">
                  Risk and correlation views expose indicators, basis, and limitations.
                </p>
              </div>
            </div>
          </div>
        </section>
      </main>

      <PublicFooter />
    </div>
  );
}
