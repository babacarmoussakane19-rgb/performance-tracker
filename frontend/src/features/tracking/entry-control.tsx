import { cn } from 'cn'
import { Check, Minus, Plus } from 'lucide-react'
import { useEffect, useState } from 'react'
import { useDeleteEntry, useSaveEntry } from '@/api/queries'
import type { TrackingItem } from '@/api/types'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { formatNumber } from '@/lib/format'

/** Records a value in the way that fits the habit's type. */
export function EntryControl({ item, day }: { item: TrackingItem; day: string }) {
  const save = useSaveEntry()
  const clear = useDeleteEntry()
  const busy = save.isPending || clear.isPending
  const value = item.entry?.value ?? 0

  const record = (next: number) => {
    const note = item.entry?.note ?? ''
    // Back to zero without a note is the same as never having logged anything.
    if (next === 0 && !note) {
      if (item.entry) clear.mutate({ habitId: item.habit_id, day })
    } else if (next !== value || !item.entry) {
      save.mutate({ habitId: item.habit_id, day, value: next, note })
    }
  }

  if (item.habit_type === 'boolean') {
    const done = value === 1
    return (
      <Button
        type="button"
        variant={done ? 'default' : 'outline'}
        aria-pressed={done}
        aria-label={`${item.name}: ${done ? 'done, undo' : 'mark as done'}`}
        disabled={busy}
        onClick={() => record(done ? 0 : 1)}
        className="min-w-28"
      >
        <Check aria-hidden className={cn(!done && 'opacity-40')} />
        {done ? 'Done' : 'Mark done'}
      </Button>
    )
  }
  if (item.habit_type === 'rating') {
    return (
      <div
        role="group"
        aria-label={`${item.name}, rating from 1 to 10`}
        className="grid grid-cols-10 gap-1"
      >
        {Array.from({ length: 10 }, (_, index) => index + 1).map((score) => (
          <button
            key={score}
            type="button"
            disabled={busy}
            aria-pressed={score === value}
            onClick={() => record(score === value ? 0 : score)}
            className={cn(
              'h-9 min-w-7 rounded-md border text-sm tabular-nums transition-colors outline-none hover:border-primary focus-visible:ring-[3px] focus-visible:ring-ring/50 disabled:opacity-60',
              score <= value && 'border-transparent bg-accent',
              score === value && 'bg-primary font-semibold text-primary-foreground',
            )}
          >
            {score}
          </button>
        ))}
      </div>
    )
  }
  return <AmountControl item={item} value={value} busy={busy} onRecord={record} />
}

function AmountControl({
  item,
  value,
  busy,
  onRecord,
}: {
  item: TrackingItem
  value: number
  busy: boolean
  onRecord: (value: number) => void
}) {
  const [draft, setDraft] = useState(String(value || ''))
  useEffect(() => setDraft(String(value || '')), [value])

  const step = item.habit_type === 'duration' ? (item.unit === 'hours' ? 0.25 : 5) : 1
  const commit = (text: string) => {
    const parsed = Number(text.replace(',', '.'))
    if (text.trim() !== '' && (!Number.isFinite(parsed) || parsed < 0)) {
      setDraft(String(value || ''))
      return
    }
    onRecord(Math.round(parsed * 100) / 100)
  }

  return (
    <div className="flex items-center gap-1.5">
      <Button
        type="button"
        variant="outline"
        size="icon"
        aria-label={`Remove ${step} from ${item.name}`}
        disabled={busy || value <= 0}
        onClick={() => onRecord(Math.max(0, Math.round((value - step) * 100) / 100))}
      >
        <Minus />
      </Button>
      <div className="relative">
        <Input
          inputMode="decimal"
          aria-label={`${item.name}${item.unit ? `, in ${item.unit}` : ''}`}
          placeholder="0"
          value={draft}
          onChange={(event) => setDraft(event.target.value)}
          onBlur={() => commit(draft)}
          onKeyDown={(event) => {
            if (event.key === 'Enter') event.currentTarget.blur()
          }}
          className="w-20 text-center tabular-nums"
        />
      </div>
      <Button
        type="button"
        variant="outline"
        size="icon"
        aria-label={`Add ${step} to ${item.name}`}
        disabled={busy}
        onClick={() => onRecord(Math.round((value + step) * 100) / 100)}
      >
        <Plus />
      </Button>
      {item.frequency !== 'weekly_total' && value < item.target_value && (
        <Button
          type="button"
          variant="ghost"
          className="px-2.5 text-primary"
          disabled={busy}
          onClick={() => onRecord(item.target_value)}
          aria-label={`Set ${item.name} to its target, ${formatNumber(item.target_value)}`}
        >
          <Check /> Full
        </Button>
      )}
    </div>
  )
}
