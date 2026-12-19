import { useMe } from '@/api/queries'
import { todayIn } from '@/lib/date'

/** For pages behind the session guard, where a user always exists. */
export function useUser() {
  const { data } = useMe()
  if (!data) throw new Error('useUser needs a signed-in user')
  return data
}

export const useToday = () => todayIn(useUser().timezone)
