import {
  Activity,
  ArrowRight,
  Binary,
  BrainCircuit,
  ChevronRight,
  Crosshair,
  Eye,
  Fingerprint,
  LayoutDashboard,
  Network,
  Radar,
  Radio,
  ScanSearch,
  Server,
  ShieldAlert,
  ShieldCheck,
  Siren,
  Workflow,
  type LucideIcon,
} from 'lucide-react';
import { Link } from 'react-router-dom';

import { HeroDefenseVisual } from '@/components/marketing/HeroDefenseVisual';
import { PublicFooter } from '@/components/marketing/PublicFooter';
import { PublicNavbar } from '@/components/marketing/PublicNavbar';
import { Reveal } from '@/components/common/Reveal';
import { MetricCard } from '@/components/dashboard/MetricCard';
import { SeverityBadge } from '@/components/dashboard/SeverityBadge';
import { Button } from '@/components/ui/button';
import { demoAlerts, demoEvents, demoIncidents, demoStatistics } from '@/data/demoData';

const capabilityCards: {
  title: string;
  description: string;
  icon: LucideIcon;
  accent: string;
}[] = [
  {
    title: 'Identity Threat Intelligence',
    description:
      'Connect identity behavior, privilege context, and evidence into explainable risk views.',
    icon: Fingerprint,
    accent: 'Identity context',
  },
  {
    title: 'Identity Security',
    description:
      'Review identity inventory, privileged exposure, and authentication activity from implemented sources.',
    icon: ShieldCheck,
    accent: 'Access posture',
  },
  {
    title: 'Threat Detection',
    description:
      'Run deterministic detection rules with replay, evidence, and narrow compatibility where supported.',
    icon: ScanSearch,
    accent: 'Detection logic',
  },
  {
    title: 'Security Event Correlation',
    description:
      'Correlate events, identities, assets, and alerts into evidence-backed relationships.',
    icon: Network,
    accent: 'Graph links',
  },
  {
    title: 'Incident Investigation',
    description:
      'Move from alerts to timelines, notes, evidence, and case-scoped incident workflows.',
    icon: Siren,
    accent: 'Case workflow',
  },
  {
    title: 'Security Analytics',
    description:
      'Use dashboards and charts for implemented telemetry, risk, and operational health metrics.',
    icon: Activity,
    accent: 'SOC metrics',
  },
  {
    title: 'Telemetry Health',
    description:
      'Monitor source freshness, ingest status, and missing telemetry before it impacts visibility.',
    icon: Radio,
    accent: 'Source health',
  },
  {
    title: 'Response Simulation',
    description:
      'Evaluate controlled, permission-aware response workflows in simulation boundaries only.',
    icon: Workflow,
    accent: 'Safe simulation',
  },
  {
    title: 'Threat Intelligence',
    description:
      'Review source-labeled intelligence and enrichment when configured; unavailable states stay explicit.',
    icon: Crosshair,
    accent: 'Source labeled',
  },
  {
    title: 'Asset Monitoring',
    description:
      'Track assets, Windows endpoints, and lab authorization context tied to security evidence.',
    icon: Server,
    accent: 'Asset visibility',
  },
];

const workflowSteps = [
  {
    id: '01',
    title: 'COLLECT',
    description: 'Security telemetry and evidence from implemented sources and lab fixtures.',
    icon: Radio,
  },
  {
    id: '02',
    title: 'DETECT',
    description: 'Identify suspicious patterns and threats with deterministic detection rules.',
    icon: Radar,
  },
  {
    id: '03',
    title: 'CORRELATE',
    description: 'Connect identities, assets, events, alerts, and evidence into context.',
    icon: Network,
  },
  {
    id: '04',
    title: 'INVESTIGATE',
    description: 'Explore threat context, timelines, and evidence trails with analyst controls.',
    icon: Eye,
  },
  {
    id: '05',
    title: 'RESPOND',
    description: 'Explore controlled, permission-aware response workflows and simulations only.',
    icon: ShieldAlert,
  },
];

const architectureSteps = [
  { label: 'Frontend', detail: 'React SOC interface' },
  { label: 'API', detail: 'FastAPI endpoints' },
  { label: 'Authentication', detail: 'Sessions, MFA, RBAC' },
  { label: 'Detection & Correlation', detail: 'Deterministic evidence' },
  { label: 'Evidence & Investigation', detail: 'Cases and timelines' },
  { label: 'Response Simulation', detail: 'Controlled workflows' },
];

function SectionHeading({
  eyebrow,
  title,
  description,
}: {
  eyebrow: string;
  title: string;
  description: string;
}) {
  return (
    <div className="max-w-3xl space-y-4">
      <p className="text-xs font-semibold tracking-[0.24em] text-brand-cyan uppercase">{eyebrow}</p>
      <h2 className="text-3xl font-semibold tracking-tight text-slate-100 sm:text-4xl">{title}</h2>
      <p className="text-sm leading-relaxed text-slate-400 sm:text-base">{description}</p>
    </div>
  );
}

export function HomePage() {
  return (
    <div className="min-h-screen bg-canvas text-slate-100">
      <PublicNavbar />

      <main>
        <section id="home" className="relative overflow-hidden scroll-mt-20">
          <div className="hero-grid absolute inset-0" aria-hidden="true" />
          <div className="hero-glow absolute inset-0" aria-hidden="true" />
          <div className="mx-auto grid max-w-7xl gap-12 px-4 pt-16 pb-20 sm:px-6 lg:grid-cols-[1.02fr_0.98fr] lg:items-center lg:px-8 lg:pt-24 lg:pb-28">
            <Reveal className="relative space-y-8">
              <div className="inline-flex items-center gap-2 rounded-full border border-brand-cyan/25 bg-brand-cyan/8 px-3 py-1 text-[11px] font-semibold tracking-[0.18em] text-brand-cyan uppercase">
                <ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" />
                Enterprise Cyber Defence
              </div>
              <div className="space-y-5">
                <h1 className="max-w-4xl text-4xl leading-[1.04] font-semibold tracking-tight text-slate-50 sm:text-5xl lg:text-6xl">
                  Defend Identity. <span className="block text-brand-cyan">Detect Threats.</span>{' '}
                  Secure Your Enterprise.
                </h1>
                <p className="max-w-2xl text-base leading-relaxed text-slate-300 sm:text-lg">
                  KERBSENTRA is an identity threat intelligence and AI-assisted security operations
                  platform designed to correlate security evidence, uncover identity risks and help
                  security teams investigate threats with confidence.
                </p>
                <p className="max-w-2xl text-sm leading-relaxed text-slate-400">
                  KerbSentra is an AI-assisted security operations and identity threat intelligence
                  platform designed to monitor, investigate, and understand enterprise security
                  threats.
                </p>
              </div>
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
                  <Link to="/demo">View Demo Environment</Link>
                </Button>
              </div>
              <div className="flex flex-wrap gap-x-6 gap-y-2 text-[11px] tracking-[0.16em] text-slate-500 uppercase">
                <span>Evidence-driven</span>
                <span>Permission-aware</span>
                <span>Simulation-only response</span>
              </div>
            </Reveal>
            <Reveal delay={120}>
              <HeroDefenseVisual />
            </Reveal>
          </div>
        </section>

        <section
          id="platform"
          className="scroll-mt-20 border-y border-ink-700/50 bg-ink-900/25 py-20"
        >
          <div className="mx-auto max-w-7xl space-y-12 px-4 sm:px-6 lg:px-8">
            <Reveal>
              <SectionHeading
                eyebrow="What is KerbSentra?"
                title="A security workspace built around identity evidence"
                description="KERBSENTRA gives security teams a clear, controlled view of identity-related activity. It connects evidence, detections, and investigation context without claiming live production telemetry."
              />
            </Reveal>
            <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
              {[
                {
                  title: 'Understand identity-related risks',
                  text: 'Review privileged exposure, risky identities, and traceable indicators from available evidence.',
                  icon: Fingerprint,
                },
                {
                  title: 'Correlate security evidence',
                  text: 'Connect identities, assets, alerts, and events through deterministic correlation views.',
                  icon: Network,
                },
                {
                  title: 'Monitor security activity',
                  text: 'Track events, telemetry health, and operational signals through permission-aware dashboards.',
                  icon: Activity,
                },
                {
                  title: 'Investigate suspicious activity',
                  text: 'Follow timelines, incidents, and evidence trails with clear source boundaries.',
                  icon: Eye,
                },
                {
                  title: 'Explore detection logic',
                  text: 'Inspect rules, coverage, alerts, and workbench outputs where the platform supports them.',
                  icon: Binary,
                },
                {
                  title: 'Evaluate response workflows',
                  text: 'Use controlled simulation workflows to understand response planning without executing live actions.',
                  icon: Workflow,
                },
              ].map((item, index) => (
                <Reveal key={item.title} delay={index * 60}>
                  <div className="panel-surface panel-hover h-full rounded-xl p-6">
                    <span className="grid h-11 w-11 place-items-center rounded-lg bg-brand-cyan/10 text-brand-cyan ring-1 ring-brand-cyan/20">
                      <item.icon className="h-5 w-5" aria-hidden="true" />
                    </span>
                    <h3 className="mt-4 text-base font-semibold text-slate-100">{item.title}</h3>
                    <p className="mt-2 text-sm leading-relaxed text-slate-400">{item.text}</p>
                  </div>
                </Reveal>
              ))}
            </div>
          </div>
        </section>

        <section id="workflow" className="scroll-mt-20 py-20">
          <div className="mx-auto max-w-7xl space-y-12 px-4 sm:px-6 lg:px-8">
            <Reveal>
              <SectionHeading
                eyebrow="How KerbSentra Works"
                title="A clear investigation path from signal to simulation"
                description="The platform follows a simple operational flow: collect evidence, detect patterns, correlate context, investigate findings, and explore controlled response simulations."
              />
            </Reveal>
            <div className="grid gap-4 lg:grid-cols-5">
              {workflowSteps.map((step, index) => (
                <Reveal key={step.id} delay={index * 70}>
                  <div className="panel-surface relative h-full rounded-xl p-5">
                    <div className="flex items-center justify-between">
                      <span className="font-mono text-xs text-brand-cyan">{step.id}</span>
                      <step.icon className="h-4 w-4 text-brand-cyan" aria-hidden="true" />
                    </div>
                    <h3 className="mt-4 text-sm font-semibold tracking-wide text-slate-100">
                      {step.title}
                    </h3>
                    <p className="mt-2 text-sm leading-relaxed text-slate-400">
                      {step.description}
                    </p>
                    {index < workflowSteps.length - 1 ? (
                      <div className="mt-4 hidden h-px lg:block">
                        <span className="architecture-line block h-px w-full" aria-hidden="true" />
                      </div>
                    ) : null}
                  </div>
                </Reveal>
              ))}
            </div>
          </div>
        </section>

        <section
          id="features"
          className="scroll-mt-20 border-y border-ink-700/50 bg-ink-900/25 py-20"
        >
          <div className="mx-auto max-w-7xl space-y-12 px-4 sm:px-6 lg:px-8">
            <Reveal>
              <SectionHeading
                eyebrow="Platform Capabilities"
                title="Built for identity-focused security operations"
                description="Each capability below reflects implemented platform areas or clearly bounded simulation/fixture behavior. KerbSentra keeps unavailable or synthetic states visible."
              />
            </Reveal>
            <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-5">
              {capabilityCards.map((card, index) => (
                <Reveal key={card.title} delay={index * 35}>
                  <div className="panel-surface panel-hover group h-full rounded-xl p-5">
                    <div className="flex items-center justify-between">
                      <span className="grid h-11 w-11 place-items-center rounded-lg bg-brand-blue/10 text-brand-cyan ring-1 ring-brand-cyan/20 transition-colors group-hover:bg-brand-cyan/15">
                        <card.icon className="h-5 w-5" aria-hidden="true" />
                      </span>
                      <span className="rounded-full border border-ink-700 px-2 py-1 text-[10px] tracking-wide text-slate-500 uppercase">
                        {card.accent}
                      </span>
                    </div>
                    <h3 className="mt-4 text-sm font-semibold text-slate-100">{card.title}</h3>
                    <p className="mt-2 text-xs leading-relaxed text-slate-400">
                      {card.description}
                    </p>
                    <div className="mt-4 h-1 overflow-hidden rounded-full bg-ink-800">
                      <div
                        className="architecture-line h-full w-full opacity-70"
                        aria-hidden="true"
                      />
                    </div>
                  </div>
                </Reveal>
              ))}
            </div>
          </div>
        </section>

        <section id="preview" className="scroll-mt-20 py-20">
          <div className="mx-auto max-w-7xl space-y-10 px-4 sm:px-6 lg:px-8">
            <Reveal className="flex flex-wrap items-end justify-between gap-4">
              <SectionHeading
                eyebrow="Animated SOC Preview"
                title="A visual preview of the security operations workspace"
                description="This preview uses synthetic demonstration data to show the kind of alerts, timelines, and status views available in the console. It is not live telemetry."
              />
              <span className="rounded-md border border-amber-500/30 bg-amber-500/10 px-3 py-1.5 text-[11px] font-semibold tracking-wide text-amber-200 uppercase">
                Demo data · fictional values
              </span>
            </Reveal>

            <div className="grid gap-4 lg:grid-cols-[1.2fr_0.8fr]">
              <Reveal>
                <div className="panel-surface rounded-2xl p-5 sm:p-6">
                  <div className="mb-5 flex items-center justify-between">
                    <div>
                      <p className="text-sm font-semibold text-slate-100">
                        Security Operations Preview
                      </p>
                      <p className="text-xs text-slate-500">Synthetic interface snapshot</p>
                    </div>
                    <span className="inline-flex items-center gap-2 text-xs text-emerald-300">
                      <span className="live-dot" aria-hidden="true" />
                      Demo stream
                    </span>
                  </div>
                  <div className="grid gap-4 sm:grid-cols-3">
                    {demoStatistics.slice(0, 3).map(({ label, value, suffix, tone }) => (
                      <MetricCard
                        key={label}
                        label={label}
                        value={value}
                        suffix={suffix}
                        icon={Activity}
                        tone={tone}
                        hint="Synthetic demonstration value."
                        demoLabel
                      />
                    ))}
                  </div>
                  <div className="mt-5 grid gap-4 xl:grid-cols-[1.1fr_0.9fr]">
                    <div className="rounded-xl border border-ink-700/70 bg-ink-950/40 p-4">
                      <p className="mb-3 text-xs font-semibold tracking-widest text-slate-400 uppercase">
                        Event timeline
                      </p>
                      <div className="space-y-3">
                        {demoEvents.slice(0, 4).map((event) => (
                          <div key={event.id} className="flex items-start gap-3">
                            <span className="timeline-dot mt-1 h-2.5 w-2.5 rounded-full bg-brand-cyan" />
                            <div className="min-w-0 flex-1">
                              <div className="flex flex-wrap items-center gap-2">
                                <p className="text-sm text-slate-200">{event.title}</p>
                                <SeverityBadge severity={event.severity} />
                              </div>
                              <p className="text-xs text-slate-500">
                                {event.source} · {event.endpoint}
                              </p>
                            </div>
                          </div>
                        ))}
                      </div>
                    </div>
                    <div className="rounded-xl border border-ink-700/70 bg-ink-950/40 p-4">
                      <p className="mb-3 text-xs font-semibold tracking-widest text-slate-400 uppercase">
                        Threat activity
                      </p>
                      <div className="space-y-3">
                        {demoAlerts.slice(0, 3).map((alert) => (
                          <div key={alert.id} className="rounded-lg border border-ink-700/70 p-3">
                            <div className="flex items-center justify-between gap-2">
                              <p className="text-sm text-slate-200">{alert.title}</p>
                              <SeverityBadge severity={alert.severity} />
                            </div>
                            <p className="mt-1 font-mono text-[11px] text-slate-500">
                              {alert.rule}
                            </p>
                          </div>
                        ))}
                      </div>
                    </div>
                  </div>
                </div>
              </Reveal>

              <Reveal delay={80}>
                <div className="panel-surface h-full rounded-2xl p-5 sm:p-6">
                  <p className="text-sm font-semibold text-slate-100">Operational signals</p>
                  <p className="mt-1 text-xs text-slate-500">Synthetic status indicators</p>
                  <div className="mt-5 space-y-4">
                    {[
                      {
                        label: 'Identity risk indicators',
                        value: 12,
                        max: 20,
                        color: 'bg-amber-400',
                      },
                      { label: 'Alert triage queue', value: 8, max: 20, color: 'bg-brand-cyan' },
                      {
                        label: 'Telemetry sources healthy',
                        value: 2,
                        max: 3,
                        color: 'bg-emerald-400',
                      },
                      { label: 'Open incidents', value: 1, max: 5, color: 'bg-red-400' },
                    ].map((row) => (
                      <div key={row.label}>
                        <div className="mb-1 flex items-center justify-between text-xs text-slate-400">
                          <span>{row.label}</span>
                          <span>{row.value}</span>
                        </div>
                        <div className="h-2 rounded-full bg-ink-800">
                          <div
                            className={`h-2 rounded-full ${row.color}`}
                            style={{ width: `${(row.value / row.max) * 100}%` }}
                          />
                        </div>
                      </div>
                    ))}
                  </div>
                  <div className="mt-6 rounded-xl border border-ink-700/70 bg-ink-950/40 p-4">
                    <p className="text-xs font-semibold tracking-widest text-slate-400 uppercase">
                      Incident status
                    </p>
                    {demoIncidents.map((incident) => (
                      <div key={incident.id} className="mt-3">
                        <div className="flex items-center gap-2">
                          <p className="text-sm text-slate-200">{incident.title}</p>
                          <SeverityBadge severity={incident.severity} />
                        </div>
                        <p className="text-xs text-slate-500">
                          {incident.status} · owner {incident.owner}
                        </p>
                      </div>
                    ))}
                  </div>
                </div>
              </Reveal>
            </div>
          </div>
        </section>

        <section
          id="intelligence"
          className="scroll-mt-20 border-y border-ink-700/50 bg-ink-900/25 py-20"
        >
          <div className="mx-auto max-w-7xl space-y-10 px-4 sm:px-6 lg:px-8">
            <Reveal>
              <SectionHeading
                eyebrow="Threat Intelligence Visualization"
                title="See relationships before they become blind spots"
                description="The visualization below is a synthetic example of how identities, devices, events, alerts, and investigations can be connected in an evidence-aware view."
              />
            </Reveal>
            <Reveal>
              <div className="panel-surface overflow-hidden rounded-2xl p-4 sm:p-6">
                <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
                  <p className="text-sm font-semibold text-slate-100">
                    Synthetic relationship view
                  </p>
                  <div className="flex flex-wrap gap-3 text-[11px] text-slate-500">
                    <span className="inline-flex items-center gap-1">
                      <span className="h-2 w-2 rounded-full bg-brand-cyan" />
                      Identity
                    </span>
                    <span className="inline-flex items-center gap-1">
                      <span className="h-2 w-2 rounded-full bg-brand-blue" />
                      Device
                    </span>
                    <span className="inline-flex items-center gap-1">
                      <span className="h-2 w-2 rounded-full bg-amber-400" />
                      Alert
                    </span>
                    <span className="inline-flex items-center gap-1">
                      <span className="h-2 w-2 rounded-full bg-red-400" />
                      Threat signal
                    </span>
                  </div>
                </div>
                <svg
                  viewBox="0 0 900 360"
                  className="h-auto w-full"
                  role="img"
                  aria-label="Synthetic threat intelligence graph connecting identities, devices, events, alerts, and investigations"
                >
                  <g stroke="var(--network-line)" strokeWidth="1.2">
                    <line className="network-link" x1="140" y1="110" x2="300" y2="90" />
                    <line className="network-link" x1="140" y1="110" x2="280" y2="220" />
                    <line className="network-link" x1="300" y1="90" x2="470" y2="140" />
                    <line className="network-link" x1="280" y1="220" x2="470" y2="140" />
                    <line className="network-link" x1="470" y1="140" x2="640" y2="100" />
                    <line className="network-link" x1="470" y1="140" x2="650" y2="250" />
                    <line className="network-link" x1="640" y1="100" x2="780" y2="170" />
                    <line className="network-link" x1="650" y1="250" x2="780" y2="170" />
                  </g>
                  {[
                    { x: 140, y: 110, r: 24, c: 'var(--network-cyan)', t: 'svc-backup' },
                    { x: 300, y: 90, r: 22, c: 'var(--network-blue)', t: 'NWD-WKS-014' },
                    { x: 280, y: 220, r: 20, c: 'var(--network-green)', t: '4624 Event' },
                    { x: 470, y: 140, r: 26, c: 'var(--network-amber)', t: 'Alert' },
                    { x: 640, y: 100, r: 20, c: 'var(--brand-violet)', t: 'Investigation' },
                    { x: 650, y: 250, r: 20, c: 'var(--network-attention)', t: 'Threat signal' },
                    { x: 780, y: 170, r: 22, c: 'var(--network-blue)', t: 'Incident' },
                  ].map((n, i) => (
                    <g key={n.t} className="network-node" style={{ animationDelay: `${i * 0.4}s` }}>
                      <circle cx={n.x} cy={n.y} r={n.r + 10} fill={n.c} opacity="0.08" />
                      <circle cx={n.x} cy={n.y} r={n.r} fill="var(--sidebar)" stroke={n.c} />
                      <text
                        x={n.x}
                        y={n.y + 4}
                        textAnchor="middle"
                        fill="var(--slate-100)"
                        fontSize="11"
                      >
                        {n.t}
                      </text>
                    </g>
                  ))}
                </svg>
              </div>
            </Reveal>
          </div>
        </section>

        <section className="scroll-mt-20 py-20">
          <div className="mx-auto max-w-7xl space-y-10 px-4 sm:px-6 lg:px-8">
            <Reveal>
              <SectionHeading
                eyebrow="Detection & Investigation"
                title="From detection to evidence-backed investigation"
                description="KerbSentra supports investigation workflows by keeping alerts, identities, evidence, and case context connected. The sample timeline below uses synthetic data."
              />
            </Reveal>
            <div className="grid gap-4 lg:grid-cols-[0.95fr_1.05fr]">
              <Reveal>
                <div className="panel-surface rounded-2xl p-6">
                  <p className="text-sm font-semibold text-slate-100">
                    Sample investigation timeline
                  </p>
                  <div className="mt-6 space-y-5">
                    {[
                      [
                        'Event detected',
                        'A suspicious privileged sign-in pattern is observed in synthetic telemetry.',
                      ],
                      [
                        'Identity linked',
                        'The event is correlated to a privileged identity and related endpoint.',
                      ],
                      [
                        'Evidence reviewed',
                        'Analysts review stored source records and detection evidence.',
                      ],
                      [
                        'Detection triggered',
                        'A deterministic rule raises an alert with mapped technique context.',
                      ],
                      [
                        'Investigation created',
                        'A case timeline captures notes, evidence, and ownership.',
                      ],
                      [
                        'Simulation response',
                        'A controlled response workflow is evaluated in simulation only.',
                      ],
                    ].map(([title, text], index) => (
                      <div key={title} className="flex gap-4">
                        <div className="flex flex-col items-center">
                          <span className="grid h-8 w-8 place-items-center rounded-full bg-brand-cyan/12 text-xs font-semibold text-brand-cyan ring-1 ring-brand-cyan/25">
                            {index + 1}
                          </span>
                          {index < 5 ? <span className="mt-2 h-full w-px bg-ink-700" /> : null}
                        </div>
                        <div className="pb-2">
                          <p className="text-sm font-semibold text-slate-100">{title}</p>
                          <p className="mt-1 text-sm leading-relaxed text-slate-400">{text}</p>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              </Reveal>
              <Reveal delay={80}>
                <div className="panel-surface rounded-2xl p-6">
                  <p className="text-sm font-semibold text-slate-100">
                    Evidence-based investigation principles
                  </p>
                  <div className="mt-5 grid gap-3 sm:grid-cols-2">
                    {[
                      {
                        icon: BrainCircuit,
                        title: 'Explainable context',
                        text: 'AI assistance supports investigation; deterministic evidence remains primary.',
                      },
                      {
                        icon: ShieldCheck,
                        title: 'Permission-aware access',
                        text: 'Routes and actions follow RBAC and existing backend authorization.',
                      },
                      {
                        icon: Activity,
                        title: 'Traceable evidence',
                        text: 'Alerts and timelines stay connected to stored records and source boundaries.',
                      },
                      {
                        icon: Workflow,
                        title: 'Controlled response',
                        text: 'Response remains simulation-only within authorized lab boundaries.',
                      },
                    ].map((item) => (
                      <div
                        key={item.title}
                        className="rounded-xl border border-ink-700/70 bg-ink-950/35 p-4"
                      >
                        <item.icon className="h-4 w-4 text-brand-cyan" aria-hidden="true" />
                        <p className="mt-3 text-sm font-semibold text-slate-100">{item.title}</p>
                        <p className="mt-1 text-xs leading-relaxed text-slate-400">{item.text}</p>
                      </div>
                    ))}
                  </div>
                </div>
              </Reveal>
            </div>
          </div>
        </section>

        <section
          id="architecture"
          className="scroll-mt-20 border-y border-ink-700/50 bg-ink-900/25 py-20"
        >
          <div className="mx-auto max-w-7xl space-y-10 px-4 sm:px-6 lg:px-8">
            <Reveal>
              <SectionHeading
                eyebrow="Security Architecture"
                title="A transparent path from interface to evidence"
                description="The architecture view reflects the current platform shape: frontend, API, authentication, detection/correlation, investigation evidence, and controlled response simulation."
              />
            </Reveal>
            <Reveal>
              <div className="panel-surface rounded-2xl p-6">
                <div className="grid gap-3 md:grid-cols-6">
                  {architectureSteps.map((step, index) => (
                    <div key={step.label} className="relative">
                      <div className="rounded-xl border border-ink-700/70 bg-ink-950/35 p-4">
                        <p className="text-sm font-semibold text-slate-100">{step.label}</p>
                        <p className="mt-1 text-xs text-slate-400">{step.detail}</p>
                      </div>
                      {index < architectureSteps.length - 1 ? (
                        <div className="mt-3 hidden h-px md:block">
                          <span
                            className="architecture-line block h-px w-full"
                            aria-hidden="true"
                          />
                        </div>
                      ) : null}
                    </div>
                  ))}
                </div>
              </div>
            </Reveal>
          </div>
        </section>

        <section id="demo" className="scroll-mt-20 py-20">
          <div className="mx-auto max-w-7xl space-y-10 px-4 sm:px-6 lg:px-8">
            <Reveal className="flex flex-wrap items-end justify-between gap-4">
              <SectionHeading
                eyebrow="Demo Environment"
                title="Explore the platform with synthetic data"
                description="The demo workspace uses fictional identities, endpoints, events, and case records. It is designed for safe exploration and never represents live telemetry or real customer incidents."
              />
              <Button asChild>
                <Link to="/demo" className="gap-2">
                  Open Demo Environment
                  <ChevronRight className="h-4 w-4" aria-hidden="true" />
                </Link>
              </Button>
            </Reveal>
            <Reveal>
              <div className="glass-panel rounded-2xl p-6 sm:p-8">
                <div className="flex flex-wrap items-center gap-3">
                  <span className="rounded-md border border-amber-500/30 bg-amber-500/10 px-3 py-1 text-[11px] font-semibold tracking-wide text-amber-200 uppercase">
                    DEMO ENVIRONMENT — Synthetic data. Not live telemetry.
                  </span>
                  <span className="text-xs text-slate-500">
                    northwind.lab · RFC5737 addresses · fictional records
                  </span>
                </div>
                <div className="mt-6 grid gap-4 md:grid-cols-3">
                  {[
                    {
                      title: 'Identity activity',
                      text: 'Fictional users, privileged accounts, and risk indicators.',
                      icon: Fingerprint,
                    },
                    {
                      title: 'Detection alerts',
                      text: 'Sample alerts, severity, MITRE mappings, and investigation states.',
                      icon: Siren,
                    },
                    {
                      title: 'Response simulations',
                      text: 'Controlled workflow previews with no live action execution.',
                      icon: Workflow,
                    },
                  ].map((item) => (
                    <div
                      key={item.title}
                      className="rounded-xl border border-ink-700/70 bg-ink-950/35 p-4"
                    >
                      <item.icon className="h-4 w-4 text-brand-cyan" aria-hidden="true" />
                      <p className="mt-3 text-sm font-semibold text-slate-100">{item.title}</p>
                      <p className="mt-1 text-sm text-slate-400">{item.text}</p>
                    </div>
                  ))}
                </div>
              </div>
            </Reveal>
          </div>
        </section>

        <section id="about" className="scroll-mt-20 border-t border-ink-700/50 bg-ink-900/25 py-20">
          <div className="mx-auto grid max-w-7xl gap-8 px-4 sm:px-6 lg:grid-cols-[1fr_1fr] lg:px-8">
            <Reveal className="space-y-4">
              <p className="text-xs font-semibold tracking-[0.24em] text-brand-cyan uppercase">
                About
              </p>
              <h2 className="text-3xl font-semibold tracking-tight text-slate-100">
                Built with honest security boundaries
              </h2>
              <p className="text-sm leading-relaxed text-slate-400">
                KerbSentra is designed as an evidence-driven security platform. It makes implemented
                capabilities visible, keeps synthetic data clearly labeled, and avoids claiming live
                enterprise telemetry or autonomous remediation.
              </p>
            </Reveal>
            <Reveal delay={80} className="grid gap-4 sm:grid-cols-2">
              {[
                [
                  'Evidence first',
                  'Detections, correlations, and investigations stay tied to stored records.',
                ],
                ['Safe by design', 'Response actions remain simulated and permission-aware.'],
                ['RBAC throughout', 'Navigation and actions follow API permissions.'],
                [
                  'Explainable analytics',
                  'Risk and correlation views expose indicators and limitations.',
                ],
              ].map(([title, text]) => (
                <div key={title} className="panel-surface rounded-xl p-5">
                  <p className="text-sm font-semibold text-slate-100">{title}</p>
                  <p className="mt-2 text-xs leading-relaxed text-slate-500">{text}</p>
                </div>
              ))}
            </Reveal>
          </div>
        </section>
      </main>

      <PublicFooter />
    </div>
  );
}
