import type { Range } from '@/api/queries'
import { Segmented } from '@/components/common'
import { Input } from '@/components/ui/input'
import { addDays, isDay } from '@/lib/date'

export type Preset = 'week' | 'month' | '7' | '30' | '90' | 'custom'

export interface RangeState {
  preset: Preset
  start: string
  end: string
}

const LABELS: Record<Preset, string> = {
  week: 'This week',
  month: 'This month',
  '7': '7 days',
  '30': '30 days',
  '90': '90 days',
  custom: 'Custom',
}

export const initialRange = (today: string, preset: Preset): RangeState => ({
  preset,
  start: addDays(today, -29),
  end: today,
})

/** Explicit dates for every rolling preset; used where calendar periods do not apply. */
export function toDates({ preset, start, end }: RangeState, today: string) {
  if (preset === '7' || preset === '30' || preset === '90') {
    return { start: addDays(today, 1 - Number(preset)), end: today }
  }
  return { start, end }
}

export const toRange = (state: RangeState, today: string): Range =>
  state.preset === 'week' || state.preset === 'month'
    ? { period: state.preset }
    : toDates(state, today)

export function RangePicker({
  value,
  presets,
  today,
  onChange,
}: {
  value: RangeState
  presets: Preset[]
  today: string
  onChange: (value: RangeState) => void
}) {
  return (
    <div className="flex flex-wrap items-center gap-2">
      <Segmented
        label="Time range"
        value={value.preset}
        options={presets.map((preset) => ({ value: preset, label: LABELS[preset] }))}
        onChange={(preset) => onChange({ ...value, preset })}
      />
      {value.preset === 'custom' && (
        <div className="flex items-center gap-2 text-sm">
          <Input
            type="date"
            aria-label="From"
            className="w-38 bg-card"
            value={value.start}
            max={value.end}
            min={addDays(value.end, -365)}
            onChange={({ target }) =>
              isDay(target.value) &&
              target.value <= value.end &&
              onChange({ ...value, start: target.value })
            }
          />
          to
          <Input
            type="date"
            aria-label="To"
            className="w-38 bg-card"
            value={value.end}
            min={value.start}
            max={today}
            onChange={({ target }) =>
              isDay(target.value) &&
              target.value >= value.start &&
              target.value <= today &&
              onChange({ ...value, end: target.value })
            }
          />
        </div>
      )}
    </div>
  )
}
