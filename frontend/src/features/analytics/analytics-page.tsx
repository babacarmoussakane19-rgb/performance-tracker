import { cn } from 'cn'
import { ChartLine } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router'
import { useOverview } from '@/api/queries'
import { EmptyState, PageHeader, Panel, QueryView } from '@/components/common'
import { Button } from '@/components/ui/button'
import { useToday } from '@/hooks/use-user'
import { formatRange } from '@/lib/date'
import { CategoryPanel, EvolutionCharts, HabitRanking, ScoreStrip } from './overview-sections'
import { initialRange, RangePicker, toRange } from './range-picker'

export default function AnalyticsPage() {
  const today = useToday()
  const [range, setRange] = useState(() => initialRange(today, '30'))
  const query = useOverview(toRange(range, today))
  const period = query.data?.period
  return (
    <>
      <PageHeader
        title="Analytics"
        description={period ? formatRange(period.start, period.end) : 'How your habits evolve.'}
      />
      <div className="mb-5">
        <RangePicker
          value={range}
          today={today}
          presets={['week', 'month', '7', '30', '90', 'custom']}
          onChange={setRange}
        />
      </div>
      <div className={cn('transition-opacity', query.isPlaceholderData && 'opacity-50')}>
        <QueryView query={query}>
          {(overview) =>
            overview.habits.length ? (
              <div className="space-y-5">
                <ScoreStrip overview={overview} />
                <EvolutionCharts overview={overview} />
                <div className="grid items-start gap-5 lg:grid-cols-[1fr_1.7fr]">
                  <CategoryPanel overview={overview} />
                  <Panel title="Habit ranking" description="Best performance first">
                    <HabitRanking habits={overview.habits} />
                  </Panel>
                </div>
                <p className="text-sm text-pretty text-muted-foreground">
                  Completion counts partial progress. Consistency counts only the targets fully
                  reached. Performance is 60% completion and 40% consistency. Today is included once
                  a habit is done, so a day in progress never lowers a score.
                </p>
              </div>
            ) : (
              <EmptyState
                icon={ChartLine}
                title="Nothing to analyse in this range"
                action={
                  <Button asChild>
                    <Link to="/track">Record today</Link>
                  </Button>
                }
              >
                No habit had a finished day here. Choose a longer range, or record your first
                entries.
              </EmptyState>
            )
          }
        </QueryView>
      </div>
    </>
  )
}
