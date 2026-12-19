import { ArrowLeft, Download } from 'lucide-react'
import type { ReactNode } from 'react'
import { Link, useParams } from 'react-router'
import { useReport } from '@/api/queries'
import type { HabitScore, Report } from '@/api/types'
import { ChartCard } from '@/components/charts/chart-card'
import { ColumnChart } from '@/components/charts/charts'
import { HabitIcon, Meter, PageHeader, Panel, QueryView } from '@/components/common'
import { Button } from '@/components/ui/button'
import {
  CategoryPanel,
  EvolutionCharts,
  HabitRanking,
  ScoreStrip,
} from '@/features/analytics/overview-sections'
import { formatMonth, formatMonthShort, formatRange, formatShort } from '@/lib/date'
import { formatPercent } from '@/lib/format'
import { periodTitle } from './reports-page'

export default function ReportPage() {
  const { reportId = '' } = useParams()
  // "current-week" and "current-month" show the live preview.
  const query = useReport(reportId.replace('current-', 'current/'))
  return (
    <>
      <Link
        to="/reports"
        className="mb-4 inline-flex items-center gap-1.5 text-sm text-muted-foreground hover:text-foreground"
      >
        <ArrowLeft className="size-4" aria-hidden /> Reports
      </Link>
      <QueryView query={query}>{(report) => <Content report={report} />}</QueryView>
    </>
  )
}

function Content({ report }: { report: Report }) {
  const { payload, period_type: type } = report
  const { overview, evolution } = payload
  const isWeek = type === 'week'
  return (
    <>
      <PageHeader
        title={periodTitle(type, report.period)}
        description={
          report.in_progress
            ? `Live preview of the ${type} in progress`
            : `${isWeek ? 'Weekly' : 'Monthly'} report`
        }
      >
        {report.id != null && (
          <Button variant="outline" asChild>
            <a href={`/api/reports/${report.id}/pdf`} download>
              <Download /> Download PDF
            </a>
          </Button>
        )}
      </PageHeader>
      <div className="space-y-5">
        <ScoreStrip overview={overview} />
        <div className="grid items-start gap-5 lg:grid-cols-2">
          <Panel title="Highlights">
            {payload.highlights.length ? (
              <ul className="list-disc space-y-1.5 pl-4 text-sm marker:text-primary">
                {payload.highlights.map((line) => (
                  <li key={line}>{line}</li>
                ))}
              </ul>
            ) : (
              <Muted>Too few days to draw anything out yet.</Muted>
            )}
          </Panel>
          {evolution.length > 1 ? (
            <ChartCard
              title={`Performance per ${type}`}
              description={`Up to the last six ${type}s`}
              table={{
                columns: [isWeek ? 'Week' : 'Month', 'Performance', 'Completion'],
                rows: evolution.map((point) => [
                  periodTitle(type, point.period),
                  formatPercent(point.performance),
                  formatPercent(point.completion_rate),
                ]),
              }}
            >
              <ColumnChart
                height={180}
                ariaLabel={`Performance over the last ${evolution.length} ${type}s`}
                max={100}
                format={formatPercent}
                points={evolution.map(({ period, performance }) => ({
                  label: isWeek ? formatShort(period.start) : formatMonthShort(period.start),
                  name: isWeek ? formatRange(period.start, period.end) : formatMonth(period.start),
                  value: performance,
                }))}
              />
            </ChartCard>
          ) : (
            <Panel title={`Performance per ${type}`}>
              <Muted>The evolution shows from your second {type} onwards.</Muted>
            </Panel>
          )}
        </div>
        {overview.habits.length > 0 && (
          <>
            <EvolutionCharts overview={overview} />
            <div className="grid items-start gap-5 lg:grid-cols-2">
              <HabitGroup
                title="Best performing"
                habits={payload.best_habits}
                empty="No habit reached 80% in this period."
              />
              <HabitGroup
                title="Needs attention"
                habits={payload.needs_attention}
                empty="Every habit is at 70% or above."
              />
            </div>
            <div className="grid items-start gap-5 lg:grid-cols-[1.7fr_1fr]">
              <Panel title="Habit ranking">
                <HabitRanking habits={overview.habits} />
              </Panel>
              <CategoryPanel overview={overview} />
            </div>
          </>
        )}
        {payload.goals.length > 0 && (
          <Panel
            title="Goals"
            description={
              report.in_progress ? 'As of today' : `As they stood when the ${type} ended`
            }
          >
            <ul className="space-y-4">
              {payload.goals.map((goal) => (
                <li key={`${goal.title}-${goal.habit_name}`} className="text-sm">
                  <div className="flex justify-between gap-3">
                    <span className="min-w-0">
                      <span className="font-medium">{goal.title}</span>{' '}
                      <span className="text-muted-foreground">({goal.habit_name})</span>
                    </span>
                    <span className="whitespace-nowrap">
                      {goal.status === 'achieved' ? 'Achieved' : formatPercent(goal.percent)}
                    </span>
                  </div>
                  <Meter
                    value={goal.percent}
                    label={`${goal.title}, progress`}
                    className="mt-1.5"
                  />
                </li>
              ))}
            </ul>
          </Panel>
        )}
      </div>
    </>
  )
}

const Muted = ({ children }: { children: ReactNode }) => (
  <p className="text-sm text-muted-foreground">{children}</p>
)

function HabitGroup({
  title,
  habits,
  empty,
}: {
  title: string
  habits: HabitScore[]
  empty: string
}) {
  return (
    <Panel title={title}>
      {habits.length ? (
        <ul className="space-y-3">
          {habits.map((habit) => (
            <li key={habit.habit_id} className="flex items-center gap-3 text-sm">
              <HabitIcon icon={habit.icon} color={habit.color} size="sm" />
              <Link to={`/habits/${habit.habit_id}`} className="flex-1 font-medium hover:underline">
                {habit.name}
              </Link>
              <span className="font-semibold tabular-nums">
                {formatPercent(habit.score.performance)}
              </span>
            </li>
          ))}
        </ul>
      ) : (
        <Muted>{empty}</Muted>
      )}
    </Panel>
  )
}
