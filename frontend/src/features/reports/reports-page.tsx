import { ChevronRight, FileText } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router'
import { useReports } from '@/api/queries'
import type { PeriodType, ReportSummary } from '@/api/types'
import { Delta, EmptyState, PageHeader, QueryView, Segmented } from '@/components/common'
import { formatMonth, formatRange } from '@/lib/date'
import { formatMinutes, formatPercent } from '@/lib/format'

export const periodTitle = (type: PeriodType, period: { start: string; end: string }) =>
  type === 'month' ? formatMonth(period.start) : formatRange(period.start, period.end)

export default function ReportsPage() {
  const [type, setType] = useState<PeriodType>('week')
  const query = useReports(type)
  return (
    <>
      <PageHeader title="Reports" description="Written automatically when a week or a month ends.">
        <Segmented
          label="Report type"
          value={type}
          onChange={setType}
          options={[
            { value: 'week', label: 'Weekly' },
            { value: 'month', label: 'Monthly' },
          ]}
        />
      </PageHeader>
      <Link
        to={`/reports/current-${type}`}
        className="mb-5 flex items-center justify-between gap-3 rounded-xl border bg-accent p-4 outline-none hover:border-primary focus-visible:ring-[3px] focus-visible:ring-ring/50"
      >
        <span>
          <span className="font-semibold">This {type} so far</span>
          <span className="block text-sm text-muted-foreground">
            A live preview. The final report follows once the {type} is over.
          </span>
        </span>
        <ChevronRight className="size-5 text-muted-foreground" aria-hidden />
      </Link>
      <QueryView query={query}>
        {(reports) =>
          reports.length ? (
            <ul className="divide-y rounded-xl border bg-card">
              {reports.map((report) => (
                <ReportRow key={report.id} report={report} />
              ))}
            </ul>
          ) : (
            <EmptyState icon={FileText} title={`No finished ${type} yet`}>
              Your first report appears here as soon as a {type} with at least one entry is over.
            </EmptyState>
          )
        }
      </QueryView>
    </>
  )
}

function ReportRow({ report }: { report: ReportSummary }) {
  return (
    <li>
      <Link
        to={`/reports/${report.id}`}
        className="flex flex-wrap items-center gap-x-6 gap-y-1 p-4 outline-none first:rounded-t-xl hover:bg-muted focus-visible:ring-[3px] focus-visible:ring-ring/50"
      >
        <span className="min-w-52 flex-1 font-medium">
          {periodTitle(report.period_type, report.period)}
        </span>
        <span className="w-24 text-sm">
          {report.performance_delta == null ? (
            <span className="text-muted-foreground">No baseline</span>
          ) : (
            <Delta value={report.performance_delta} />
          )}
        </span>
        <span className="w-20 text-sm text-muted-foreground tabular-nums">
          {formatMinutes(report.minutes)}
        </span>
        <span className="w-14 text-right text-lg font-semibold tabular-nums">
          {formatPercent(report.performance)}
        </span>
        <ChevronRight className="hidden size-4 text-muted-foreground sm:block" aria-hidden />
      </Link>
    </li>
  )
}
