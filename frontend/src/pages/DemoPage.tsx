import { Activity, Database, Fingerprint, Monitor, ShieldCheck } from 'lucide-react';
import { Link } from 'react-router-dom';

import { DemoBanner } from '@/components/common/DemoBanner';
import { ActivityTimeline } from '@/components/dashboard/ActivityTimeline';
import { EventTable } from '@/components/dashboard/EventTable';
import { MetricCard } from '@/components/dashboard/MetricCard';
import { RiskBadge } from '@/components/dashboard/RiskBadge';
import { SeverityBadge } from '@/components/dashboard/SeverityBadge';
import { PublicFooter } from '@/components/marketing/PublicFooter';
import { PublicNavbar } from '@/components/marketing/PublicNavbar';
import { Button } from '@/components/ui/button';
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table';
import { useDemoMode } from '@/features/demo/demoModeContext';
import {
  demoAlerts,
  demoAuditEvents,
  demoDetections,
  demoEndpoints,
  demoEvents,
  demoIdentities,
  demoIncidents,
  demoInvestigations,
  demoRiskSnapshots,
  demoStatistics,
  demoTelemetry,
} from '@/data/demoData';

function SectionTitle({ title, note }: { title: string; note: string }) {
  return (
    <div className="mb-4 flex flex-wrap items-end justify-between gap-2">
      <h2 className="text-lg font-semibold tracking-tight text-slate-100">{title}</h2>
      <p className="text-[11px] tracking-wide text-slate-500 uppercase">{note}</p>
    </div>
  );
}

export function DemoPage() {
  const { enabled } = useDemoMode();

  return (
    <div className="min-h-screen bg-canvas">
      <PublicNavbar />
      {!enabled ? <DemoBanner /> : null}

      <main className="mx-auto max-w-7xl space-y-12 px-4 py-12 sm:px-6 lg:px-8">
        <section className="space-y-5">
          <div className="space-y-3">
            <p className="text-xs font-semibold tracking-[0.2em] text-brand-cyan uppercase">
              Synthetic SOC workspace
            </p>
            <h1 className="max-w-3xl text-3xl font-semibold tracking-tight text-slate-50 sm:text-4xl">
              Explore KerbSentra without touching production data
            </h1>
            <p className="max-w-3xl text-sm leading-relaxed text-slate-400">
              Every identity, endpoint, event, alert, investigation, incident, and metric on this
              page is fictional demonstration data. Nothing here represents live telemetry, a real
              customer, or a real security incident. Synthetic data. Not live telemetry.
            </p>
          </div>
          <div className="flex flex-wrap gap-3">
            <Button asChild>
              <Link to="/dashboard">Open Security Console</Link>
            </Button>
            <Button asChild variant="outline">
              <Link to="/">Return home</Link>
            </Button>
          </div>
        </section>

        <section
          aria-label="Demo platform metrics"
          className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4"
        >
          {demoStatistics.slice(0, 4).map(({ label, value, suffix, tone }, index) => (
            <MetricCard
              key={label}
              enterDelay={index * 70}
              label={label}
              value={value}
              suffix={suffix}
              icon={Activity}
              tone={tone}
              hint="Synthetic demonstration value."
              demoLabel
            />
          ))}
        </section>

        <section>
          <SectionTitle
            title="Identity and endpoint inventory"
            note="Demo records · northwind.lab"
          />
          <div className="grid gap-5 lg:grid-cols-2">
            <div className="panel-surface rounded-xl p-5">
              <div className="mb-4 flex items-center gap-2 text-sm font-semibold text-slate-100">
                <Fingerprint className="h-4 w-4 text-brand-cyan" aria-hidden="true" />
                Identity records
              </div>
              <Table aria-label="Demo identity records">
                <TableHeader>
                  <TableRow>
                    <TableHead>Principal</TableHead>
                    <TableHead>Risk</TableHead>
                    <TableHead>Indicator</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {demoIdentities.map((identity) => (
                    <TableRow key={identity.id}>
                      <TableCell className="font-medium">
                        {identity.principal}@{identity.domain}
                      </TableCell>
                      <TableCell>
                        <RiskBadge score={identity.riskScore} level={identity.riskLevel} />
                      </TableCell>
                      <TableCell className="text-xs text-slate-400">
                        {identity.indicators[0]}
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </div>

            <div className="panel-surface rounded-xl p-5">
              <div className="mb-4 flex items-center gap-2 text-sm font-semibold text-slate-100">
                <Monitor className="h-4 w-4 text-brand-cyan" aria-hidden="true" />
                Windows endpoints
              </div>
              <Table aria-label="Demo Windows endpoints">
                <TableHeader>
                  <TableRow>
                    <TableHead>Host</TableHead>
                    <TableHead>IP</TableHead>
                    <TableHead>Health</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {demoEndpoints.map((endpoint) => (
                    <TableRow key={endpoint.id}>
                      <TableCell className="font-medium">{endpoint.hostname}</TableCell>
                      <TableCell className="font-mono text-xs text-slate-400">
                        {endpoint.ip}
                      </TableCell>
                      <TableCell>
                        <SeverityBadge
                          severity={
                            endpoint.health === 'healthy'
                              ? 'low'
                              : endpoint.health === 'degraded'
                                ? 'medium'
                                : 'high'
                          }
                        />
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </div>
          </div>
        </section>

        <section>
          <SectionTitle title="Security events and alerts" note="Synthetic telemetry" />
          <div className="space-y-5">
            <EventTable
              label="Synthetic security events"
              rows={demoEvents.map((event) => ({
                id: event.id,
                title: event.title,
                detail: `${event.source} · ${event.eventId} · ${event.endpoint}`,
                severity: event.severity,
                time: event.observed_at.slice(11, 16),
              }))}
            />
            <div className="grid gap-4 lg:grid-cols-3">
              {demoAlerts.map((alert) => (
                <div key={alert.id} className="panel-surface rounded-xl p-5">
                  <div className="flex items-start justify-between gap-3">
                    <p className="text-sm font-semibold text-slate-100">{alert.title}</p>
                    <SeverityBadge severity={alert.severity} />
                  </div>
                  <p className="pt-3 font-mono text-[11px] text-brand-cyan">{alert.rule}</p>
                  <p className="pt-2 text-xs text-slate-500">MITRE: {alert.mitre.join(', ')}</p>
                  <p className="pt-1 text-xs text-slate-500">Status: {alert.status}</p>
                </div>
              ))}
            </div>
          </div>
        </section>

        <section>
          <SectionTitle
            title="Detection coverage and identity risk"
            note="No deterministic logic changed"
          />
          <div className="grid gap-5 lg:grid-cols-2">
            <div className="panel-surface rounded-xl p-5">
              <div className="mb-4 flex items-center gap-2 text-sm font-semibold text-slate-100">
                <ShieldCheck className="h-4 w-4 text-brand-cyan" aria-hidden="true" />
                Detection results
              </div>
              <div className="space-y-3">
                {demoDetections.map((detection) => (
                  <div
                    key={detection.id}
                    className="rounded-lg border border-ink-700/70 bg-ink-950/40 p-4"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <p className="text-sm font-medium text-slate-200">{detection.name}</p>
                      <span className="font-mono text-[11px] text-brand-cyan">
                        {detection.tactic}
                      </span>
                    </div>
                    <p className="pt-2 text-xs text-slate-500">
                      {detection.ruleId} · {detection.technique} · {detection.matches} demo matches
                      · {detection.confidence}% confidence
                    </p>
                  </div>
                ))}
              </div>
            </div>
            <div className="panel-surface rounded-xl p-5">
              <div className="mb-4 flex items-center gap-2 text-sm font-semibold text-slate-100">
                <Database className="h-4 w-4 text-brand-cyan" aria-hidden="true" />
                Risk snapshots
              </div>
              <div className="space-y-3">
                {demoRiskSnapshots.map((snapshot) => (
                  <div
                    key={snapshot.id}
                    className="rounded-lg border border-ink-700/70 bg-ink-950/40 p-4"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <p className="text-sm font-medium text-slate-200">{snapshot.principal}</p>
                      <RiskBadge score={snapshot.score} level={snapshot.level} />
                    </div>
                    <p className="pt-2 text-xs text-slate-500">{snapshot.reason}</p>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </section>

        <section>
          <SectionTitle title="Investigation and incident activity" note="Synthetic case records" />
          <div className="grid gap-5 lg:grid-cols-[1.1fr_0.9fr]">
            <div className="panel-surface rounded-xl p-5">
              <p className="mb-4 text-sm font-semibold text-slate-100">Investigations</p>
              <div className="space-y-3">
                {demoInvestigations.map((investigation) => (
                  <div
                    key={investigation.id}
                    className="rounded-lg border border-ink-700/70 bg-ink-950/40 p-4"
                  >
                    <p className="text-sm font-medium text-slate-200">{investigation.title}</p>
                    <p className="pt-2 text-xs text-slate-500">
                      {investigation.status} · {investigation.analyst} ·{' '}
                      {investigation.evidenceCount} evidence items
                    </p>
                  </div>
                ))}
              </div>
              <div className="mt-5 space-y-3 border-t border-ink-700/70 pt-5">
                {demoIncidents.map((incident) => (
                  <div
                    key={incident.id}
                    className="flex flex-wrap items-center justify-between gap-2"
                  >
                    <div>
                      <p className="text-sm font-medium text-slate-200">{incident.title}</p>
                      <p className="pt-1 text-xs text-slate-500">
                        {incident.status} · owner {incident.owner}
                      </p>
                    </div>
                    <SeverityBadge severity={incident.severity} />
                  </div>
                ))}
              </div>
            </div>
            <div className="panel-surface rounded-xl p-5">
              <p className="mb-4 text-sm font-semibold text-slate-100">Audit activity</p>
              <ActivityTimeline
                items={demoAuditEvents.slice(0, 5).map((event) => ({
                  id: event.id,
                  title: event.action,
                  detail:
                    event.context.data_class === 'demo'
                      ? 'Synthetic audit record'
                      : event.actor_type,
                  time: event.created_at,
                }))}
              />
            </div>
          </div>
        </section>

        <section>
          <SectionTitle title="Telemetry health" note="Fixture / demo state" />
          <div className="grid gap-4 sm:grid-cols-3">
            {demoTelemetry.map((source) => (
              <div key={source.id} className="panel-surface rounded-xl p-5">
                <p className="text-sm font-semibold text-slate-100">{source.source}</p>
                <p className="pt-2 text-xs text-slate-500">
                  State: <span className="text-brand-cyan">{source.state}</span>
                </p>
                <p className="pt-1 text-xs text-slate-500">Lag: {source.lagSeconds}s</p>
                <p className="pt-1 text-xs text-slate-500">
                  Last hour: {source.eventsLastHour} events
                </p>
              </div>
            ))}
          </div>
        </section>
      </main>

      <PublicFooter />
    </div>
  );
}
