import { SeverityBadge } from '@/components/dashboard/SeverityBadge';
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table';
import type { DemoSeverity } from '@/data/demoData';

export interface EventTableRow {
  id: string;
  title: string;
  detail: string;
  severity: DemoSeverity;
  time: string;
}

interface EventTableProps {
  rows: EventTableRow[];
  label?: string;
}

export function EventTable({ rows, label = 'Security events' }: EventTableProps) {
  return (
    <div className="overflow-hidden rounded-xl border border-ink-700/80">
      <Table aria-label={label}>
        <TableHeader>
          <TableRow>
            <TableHead>Event</TableHead>
            <TableHead>Source</TableHead>
            <TableHead>Severity</TableHead>
            <TableHead className="text-right">Observed</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {rows.map((row) => (
            <TableRow key={row.id} className="hover:bg-ink-800/40">
              <TableCell className="font-medium text-slate-200">{row.title}</TableCell>
              <TableCell className="text-slate-400">{row.detail}</TableCell>
              <TableCell>
                <SeverityBadge severity={row.severity} />
              </TableCell>
              <TableCell className="text-right font-mono text-xs text-slate-500">
                {row.time}
              </TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </div>
  );
}
