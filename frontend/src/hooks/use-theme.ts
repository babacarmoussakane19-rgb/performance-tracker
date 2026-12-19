import { useEffect, useState } from 'react'

export type Theme = 'system' | 'light' | 'dark'

/** The same rule runs in public/theme.js before the first paint. */
function apply(theme: Theme) {
  const dark =
    theme === 'dark' || (theme === 'system' && matchMedia('(prefers-color-scheme: dark)').matches)
  document.documentElement.classList.toggle('dark', dark)
}

export function useTheme() {
  const [theme, setTheme] = useState<Theme>(() => {
    const stored = localStorage.getItem('theme')
    return stored === 'light' || stored === 'dark' ? stored : 'system'
  })
  useEffect(() => {
    localStorage.setItem('theme', theme)
    apply(theme)
    const media = matchMedia('(prefers-color-scheme: dark)')
    const onChange = () => apply(theme)
    media.addEventListener('change', onChange)
    return () => media.removeEventListener('change', onChange)
  }, [theme])
  return { theme, setTheme }
}
