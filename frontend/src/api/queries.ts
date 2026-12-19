import {
  keepPreviousData,
  QueryCache,
  QueryClient,
  useMutation,
  useQuery,
  useQueryClient,
} from '@tanstack/react-query'
import { toast } from 'sonner'
import { api, ApiError } from './client'
import type {
  Category,
  Dashboard,
  Goal,
  GoalCreate,
  GoalWrite,
  Habit,
  HabitAnalytics,
  HabitCreate,
  HabitWrite,
  HistoryEntry,
  Overview,
  PeriodType,
  Report,
  ReportSummary,
  TrackingDay,
  User,
} from './types'

const ME = ['me']

export const queryClient: QueryClient = new QueryClient({
  queryCache: new QueryCache({
    onError: (error) => {
      // The session expired: the app falls back to the sign-in page.
      if (error instanceof ApiError && error.status === 401) queryClient.setQueryData(ME, null)
    },
  }),
  defaultOptions: {
    queries: {
      staleTime: 30_000,
      retry: (count, error) =>
        count < 2 && !(error instanceof ApiError && error.status >= 400 && error.status < 500),
    },
  },
})

// Session --------------------------------------------------------------------------

export function useMe() {
  return useQuery({
    queryKey: ME,
    queryFn: () =>
      api<User>('/auth/me').catch((error: unknown) => {
        if (error instanceof ApiError && error.status === 401) return null
        throw error
      }),
    staleTime: Infinity,
  })
}

/**
 * Switches account without showing one user's cached data to another. The session
 * query itself is updated, not removed: the mounted app is subscribed to it.
 */
function switchUser(client: QueryClient, user: User | null) {
  client.removeQueries({ predicate: (query) => query.queryKey[0] !== ME[0] })
  client.setQueryData(ME, user)
}

export function useSignIn(mode: 'login' | 'register') {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (body: Record<string, string>) => api<User>(`/auth/${mode}`, 'POST', body),
    onSuccess: (user) => switchUser(client, user),
  })
}

function useEndSession<T>(request: (input: T) => Promise<unknown>) {
  const client = useQueryClient()
  return useMutation({
    mutationFn: request,
    onSuccess: () => switchUser(client, null),
  })
}

export const useSignOut = () => useEndSession<void>(() => api('/auth/logout', 'POST'))
export const useDeleteAccount = () =>
  useEndSession((password: string) => api('/auth/me/delete', 'POST', { password }))

// Data -----------------------------------------------------------------------------

export const useHabits = () =>
  useQuery({ queryKey: ['habits'], queryFn: () => api<Habit[]>('/habits') })

export const useCategories = () =>
  useQuery({ queryKey: ['categories'], queryFn: () => api<Category[]>('/categories') })

export const useDashboard = () =>
  useQuery({ queryKey: ['dashboard'], queryFn: () => api<Dashboard>('/dashboard') })

export const useTrackingDay = (day: string) =>
  useQuery({
    queryKey: ['tracking', day],
    queryFn: () => api<TrackingDay>(`/tracking/${day}`),
    placeholderData: keepPreviousData,
  })

export const useHistory = (limit: number, habitId?: number) =>
  useQuery({
    queryKey: ['history', limit, habitId],
    queryFn: () =>
      api<HistoryEntry[]>(
        `/tracking/history?limit=${limit}${habitId ? `&habit_id=${habitId}` : ''}`,
      ),
    placeholderData: keepPreviousData,
  })

export type Range = { period: PeriodType } | { start: string; end: string }

export const useOverview = (range: Range) =>
  useQuery({
    queryKey: ['overview', range],
    queryFn: () =>
      api<Overview>(
        'period' in range
          ? `/analytics/period/${range.period}`
          : `/analytics/overview?start=${range.start}&end=${range.end}`,
      ),
    placeholderData: keepPreviousData,
  })

export const useHabitAnalytics = (habitId: number, start: string, end: string) =>
  useQuery({
    queryKey: ['habit-analytics', habitId, start, end],
    queryFn: () => api<HabitAnalytics>(`/analytics/habits/${habitId}?start=${start}&end=${end}`),
    placeholderData: keepPreviousData,
  })

export const useReports = (type: PeriodType) =>
  useQuery({
    queryKey: ['reports', type],
    queryFn: () => api<ReportSummary[]>(`/reports?period_type=${type}`),
  })

export const useReport = (id: string) =>
  useQuery({ queryKey: ['report', id], queryFn: () => api<Report>(`/reports/${id}`) })

export const useGoals = () =>
  useQuery({ queryKey: ['goals'], queryFn: () => api<Goal[]>('/goals') })

// Changes --------------------------------------------------------------------------

/**
 * Nearly every figure derives from habits and entries, so any write refreshes
 * everything on screen. Errors surface as a toast unless `silent`, for forms that
 * display them inline.
 */
function useChange<Input, Output = unknown>(
  request: (input: Input) => Promise<Output>,
  options: { success?: string; silent?: boolean } = {},
) {
  const client = useQueryClient()
  return useMutation({
    mutationFn: request,
    onSuccess: () => {
      if (options.success) toast.success(options.success)
      return client.invalidateQueries({ predicate: (query) => query.queryKey[0] !== 'me' })
    },
    onError: (error) => {
      if (!options.silent) toast.error(error.message)
    },
  })
}

export const useSaveHabit = (id?: number) =>
  useChange(
    (data: HabitWrite | HabitCreate) =>
      id ? api<Habit>(`/habits/${id}`, 'PUT', data) : api<Habit>('/habits', 'POST', data),
    { success: id ? 'Habit updated' : 'Habit created', silent: true },
  )
export const useArchiveHabit = () =>
  useChange((id: number) => api(`/habits/${id}/archive`, 'POST'), { success: 'Habit archived' })
export const useRestoreHabit = () =>
  useChange((id: number) => api(`/habits/${id}/restore`, 'POST'), { success: 'Habit restored' })
export const useDeleteHabit = () =>
  useChange((id: number) => api(`/habits/${id}`, 'DELETE'), { success: 'Habit deleted' })

export const useSaveEntry = () =>
  useChange((input: { habitId: number; day: string; value: number; note: string }) =>
    api(`/habits/${input.habitId}/entries/${input.day}`, 'PUT', {
      value: input.value,
      note: input.note,
    }),
  )
export const useDeleteEntry = () =>
  useChange((input: { habitId: number; day: string }) =>
    api(`/habits/${input.habitId}/entries/${input.day}`, 'DELETE'),
  )

export const useSaveCategory = (id?: number) =>
  useChange(
    (data: { name: string; color: string }) =>
      api(id ? `/categories/${id}` : '/categories', id ? 'PUT' : 'POST', data),
    { success: 'Category saved' },
  )
export const useDeleteCategory = () =>
  useChange((id: number) => api(`/categories/${id}`, 'DELETE'), { success: 'Category deleted' })

export const useCreateGoal = () =>
  useChange((data: GoalCreate) => api<Goal>('/goals', 'POST', data), {
    success: 'Goal created',
    silent: true,
  })
export const useUpdateGoal = (id: number) =>
  useChange((data: GoalWrite) => api<Goal>(`/goals/${id}`, 'PUT', data), {
    success: 'Goal updated',
    silent: true,
  })
export const useDeleteGoal = () =>
  useChange((id: number) => api(`/goals/${id}`, 'DELETE'), { success: 'Goal deleted' })
export const useAddMilestone = (goalId: number) =>
  useChange((data: { title: string; target_value: number }) =>
    api(`/goals/${goalId}/milestones`, 'POST', data),
  )
export const useDeleteMilestone = (goalId: number) =>
  useChange((id: number) => api(`/goals/${goalId}/milestones/${id}`, 'DELETE'))

export function useUpdateProfile() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (data: { display_name: string; timezone: string }) =>
      api<User>('/auth/me', 'PUT', data),
    onSuccess: (user) => {
      client.setQueryData(ME, user)
      toast.success('Profile saved')
      // A new timezone may change which day is today.
      return client.invalidateQueries({ predicate: (query) => query.queryKey[0] !== 'me' })
    },
  })
}

export const useChangePassword = () =>
  useMutation({
    mutationFn: (data: { current_password: string; new_password: string }) =>
      api<User>('/auth/me/password', 'POST', data),
    onSuccess: () => toast.success('Password changed. Other devices were signed out.'),
  })
