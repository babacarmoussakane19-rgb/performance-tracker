import {
  Activity,
  Apple,
  BedDouble,
  Bike,
  BookOpen,
  Brain,
  BriefcaseBusiness,
  Brush,
  Code,
  Coffee,
  Droplets,
  Dumbbell,
  Footprints,
  Heart,
  House,
  Languages,
  Leaf,
  type LucideIcon,
  Moon,
  Music,
  PenLine,
  PiggyBank,
  Smile,
  Sun,
  Target,
  Users,
} from 'lucide-react'
import type { Color, GoalType, HabitType } from '@/api/types'

export const ICONS: Record<string, LucideIcon> = {
  target: Target,
  activity: Activity,
  dumbbell: Dumbbell,
  footprints: Footprints,
  bike: Bike,
  heart: Heart,
  droplets: Droplets,
  apple: Apple,
  coffee: Coffee,
  bed: BedDouble,
  moon: Moon,
  sun: Sun,
  'book-open': BookOpen,
  languages: Languages,
  brain: Brain,
  code: Code,
  pen: PenLine,
  briefcase: BriefcaseBusiness,
  brush: Brush,
  music: Music,
  leaf: Leaf,
  smile: Smile,
  users: Users,
  house: House,
  savings: PiggyBank,
}

export const COLORS: Color[] = [
  'blue',
  'orange',
  'aqua',
  'yellow',
  'magenta',
  'green',
  'violet',
  'red',
  'slate',
]

export const colorVar = (color: Color | string) => `var(--c-${color})`

export const HABIT_TYPES: { value: HabitType; label: string; hint: string }[] = [
  { value: 'boolean', label: 'Yes / no', hint: 'Done or not done' },
  { value: 'quantitative', label: 'Amount', hint: 'Pages, glasses, kilometres' },
  { value: 'duration', label: 'Duration', hint: 'Minutes or hours' },
  { value: 'count', label: 'Count', hint: 'Sessions or repetitions' },
  { value: 'rating', label: 'Rating', hint: 'A score from 1 to 10' },
]

export const GOAL_TYPES: { value: GoalType; label: string; hint: string }[] = [
  { value: 'total_sessions', label: 'Total sessions', hint: 'Complete 100 workouts' },
  { value: 'total_value', label: 'Total amount', hint: 'Read 3,000 pages in all' },
  { value: 'streak', label: 'Streak', hint: 'Hold a 30-day streak' },
  { value: 'weekly_sessions', label: 'Sessions per week', hint: '4 times a week, for 8 weeks' },
  { value: 'daily_value', label: 'Amount per day', hint: '20 pages a day, on 30 days' },
]
