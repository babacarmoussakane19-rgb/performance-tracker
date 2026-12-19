import { cn } from 'cn'
import { CircleAlert, Info, TrendingUp } from 'lucide-react'
import { Link } from 'react-router'
import type { Insight } from '@/api/types'

const TONES = {
  positive: { icon: TrendingUp, className: 'text-good' },
  attention: { icon: CircleAlert, className: 'text-warn' },
  neutral: { icon: Info, className: 'text-muted-foreground' },
}

export function InsightList({ insights }: { insights: Insight[] }) {
  return (
    <ul className="space-y-4">
      {insights.map((insight) => {
        const { icon: Icon, className } = TONES[insight.tone]
        return (
          <li key={insight.title} className="flex gap-3">
            <Icon className={cn('mt-0.5 size-[18px] shrink-0', className)} aria-hidden />
            <div className="min-w-0 text-sm">
              <p className="font-medium">
                {insight.habit_id ? (
                  <Link to={`/habits/${insight.habit_id}`} className="hover:underline">
                    {insight.title}
                  </Link>
                ) : (
                  insight.title
                )}
              </p>
              <p className="mt-0.5 text-pretty text-muted-foreground">{insight.detail}</p>
            </div>
          </li>
        )
      })}
    </ul>
  )
}
