import { Compass } from 'lucide-react'
import { lazy } from 'react'
import { Link, Route, Routes } from 'react-router'
import { useMe } from '@/api/queries'
import { EmptyState, ErrorState } from '@/components/common'
import { AppLayout } from '@/components/layout/app-layout'
import { Button } from '@/components/ui/button'
import { AuthPage } from '@/features/auth/auth-page'

// Split by page, so that signing in does not download the chart library.
const DashboardPage = lazy(() => import('@/features/dashboard/dashboard-page'))
const TrackingPage = lazy(() => import('@/features/tracking/tracking-page'))
const HabitsPage = lazy(() => import('@/features/habits/habits-page'))
const HabitPage = lazy(() => import('@/features/habits/habit-page'))
const AnalyticsPage = lazy(() => import('@/features/analytics/analytics-page'))
const ReportsPage = lazy(() => import('@/features/reports/reports-page'))
const ReportPage = lazy(() => import('@/features/reports/report-page'))
const GoalsPage = lazy(() => import('@/features/goals/goals-page'))
const SettingsPage = lazy(() => import('@/features/settings/settings-page'))

export function App() {
  const me = useMe()

  if (me.data === undefined) {
    return me.error ? (
      <div className="mx-auto max-w-lg px-4 pt-24">
        <ErrorState error={me.error} onRetry={() => void me.refetch()} />
      </div>
    ) : (
      <div role="status" aria-label="Loading" className="min-h-dvh" />
    )
  }
  if (me.data === null) return <AuthPage />

  return (
    <Routes>
      <Route element={<AppLayout />}>
        <Route index element={<DashboardPage />} />
        <Route path="track/:day?" element={<TrackingPage />} />
        <Route path="habits" element={<HabitsPage />} />
        <Route path="habits/:habitId" element={<HabitPage />} />
        <Route path="analytics" element={<AnalyticsPage />} />
        <Route path="reports" element={<ReportsPage />} />
        <Route path="reports/:reportId" element={<ReportPage />} />
        <Route path="goals" element={<GoalsPage />} />
        <Route path="settings" element={<SettingsPage />} />
        <Route
          path="*"
          element={
            <EmptyState
              icon={Compass}
              title="This page does not exist"
              action={
                <Button asChild>
                  <Link to="/">Go to the dashboard</Link>
                </Button>
              }
            >
              The address may be mistyped, or the page may have moved.
            </EmptyState>
          }
        />
      </Route>
    </Routes>
  )
}
