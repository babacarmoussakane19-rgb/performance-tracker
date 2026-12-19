import { cn } from 'cn'
import {
  CalendarCheck,
  ChartLine,
  Ellipsis,
  FileText,
  Flag,
  LayoutDashboard,
  ListChecks,
  LogOut,
  type LucideIcon,
  Settings,
} from 'lucide-react'
import { Suspense } from 'react'
import { NavLink, Outlet, useLocation, useNavigate } from 'react-router'
import { useSignOut } from '@/api/queries'
import { LoadingState } from '@/components/common'
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu'
import { useReminders } from '@/hooks/use-reminders'
import { useUser } from '@/hooks/use-user'

interface NavItem {
  to: string
  label: string
  icon: LucideIcon
}

const MAIN: NavItem[] = [
  { to: '/', label: 'Dashboard', icon: LayoutDashboard },
  { to: '/track', label: 'Track', icon: CalendarCheck },
  { to: '/habits', label: 'Habits', icon: ListChecks },
  { to: '/analytics', label: 'Analytics', icon: ChartLine },
]
const MORE: NavItem[] = [
  { to: '/reports', label: 'Reports', icon: FileText },
  { to: '/goals', label: 'Goals', icon: Flag },
  { to: '/settings', label: 'Settings', icon: Settings },
]

export function Logo() {
  return (
    <span className="flex items-center gap-2.5 font-semibold tracking-tight whitespace-nowrap">
      <img src="/favicon.svg" alt="" className="size-7 rounded-md ring-1 ring-white/15" />
      Performance Tracker
    </span>
  )
}

export function AppLayout() {
  const user = useUser()
  const signOut = useSignOut()
  useReminders()

  return (
    <div className="min-h-dvh lg:pl-60">
      <a
        href="#main"
        className="sr-only z-50 rounded-md bg-card px-4 py-2 focus:not-sr-only focus:fixed focus:top-3 focus:left-3"
      >
        Skip to content
      </a>

      <aside className="fixed inset-y-0 left-0 hidden w-60 flex-col bg-sidebar px-3 py-5 text-sidebar-foreground lg:flex">
        <div className="px-2 text-[15px] text-white">
          <Logo />
        </div>
        <nav aria-label="Main" className="mt-8 flex flex-1 flex-col gap-0.5">
          {[...MAIN, ...MORE].map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              end={to === '/'}
              className={({ isActive }) =>
                cn(
                  'flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors outline-none hover:text-white focus-visible:ring-2 focus-visible:ring-white/60',
                  isActive && 'bg-sidebar-active text-white',
                )
              }
            >
              <Icon className="size-[18px]" aria-hidden />
              {label}
            </NavLink>
          ))}
        </nav>
        <div className="flex items-center gap-2 border-t border-white/10 px-3 pt-4">
          <div className="min-w-0 flex-1">
            <p className="truncate text-sm font-medium text-white">{user.display_name}</p>
            <p className="truncate text-xs">{user.email}</p>
          </div>
          <button
            type="button"
            aria-label="Sign out"
            title="Sign out"
            onClick={() => signOut.mutate()}
            className="rounded-md p-2 outline-none hover:text-white focus-visible:ring-2 focus-visible:ring-white/60"
          >
            <LogOut className="size-4" />
          </button>
        </div>
      </aside>

      <main
        id="main"
        className="mx-auto max-w-6xl px-4 pt-6 pb-28 sm:px-6 lg:px-8 lg:pt-9 lg:pb-12"
      >
        <Suspense fallback={<LoadingState />}>
          <Outlet />
        </Suspense>
      </main>

      <MobileNav onSignOut={() => signOut.mutate()} />
    </div>
  )
}

const tabClass = (isActive: boolean) =>
  cn(
    'flex flex-1 flex-col items-center gap-1 py-2.5 text-[11px] font-medium outline-none focus-visible:bg-sidebar-active',
    isActive && 'text-white',
  )

function MobileNav({ onSignOut }: { onSignOut: () => void }) {
  const { pathname } = useLocation()
  const navigate = useNavigate()
  const inMore = MORE.some((item) => pathname.startsWith(item.to))
  return (
    <nav
      aria-label="Main"
      className="fixed inset-x-0 bottom-0 z-40 flex bg-sidebar pb-[env(safe-area-inset-bottom)] text-sidebar-foreground lg:hidden"
    >
      {MAIN.map(({ to, label, icon: Icon }) => (
        <NavLink key={to} to={to} end={to === '/'} className={({ isActive }) => tabClass(isActive)}>
          <Icon className="size-5" aria-hidden />
          {label}
        </NavLink>
      ))}
      <DropdownMenu>
        <DropdownMenuTrigger className={tabClass(inMore)}>
          <Ellipsis className="size-5" aria-hidden />
          More
        </DropdownMenuTrigger>
        <DropdownMenuContent align="end" side="top" className="mb-1 w-44">
          {MORE.map(({ to, label, icon: Icon }) => (
            <DropdownMenuItem key={to} onSelect={() => void navigate(to)}>
              <Icon /> {label}
            </DropdownMenuItem>
          ))}
          <DropdownMenuSeparator />
          <DropdownMenuItem onSelect={onSignOut}>
            <LogOut /> Sign out
          </DropdownMenuItem>
        </DropdownMenuContent>
      </DropdownMenu>
    </nav>
  )
}
