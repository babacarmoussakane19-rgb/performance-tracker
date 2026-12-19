import { zodResolver } from '@hookform/resolvers/zod'
import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { z } from 'zod'
import { useSignIn } from '@/api/queries'
import { Field, FormError } from '@/components/common'
import { Logo } from '@/components/layout/app-layout'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'

const email = z.email('Enter a valid email address')
const loginSchema = z.object({
  display_name: z.string(),
  email,
  password: z.string().min(1, 'Enter your password'),
})
const registerSchema = z.object({
  display_name: z.string().trim().min(1, 'Enter your name').max(80),
  email,
  password: z.string().min(10, 'Use at least 10 characters').max(128),
})

export function AuthPage() {
  const [mode, setMode] = useState<'login' | 'register'>('login')
  const isNew = mode === 'register'
  return (
    <div className="grid min-h-dvh lg:grid-cols-[1.1fr_1fr]">
      <div className="hidden flex-col justify-between bg-sidebar p-12 text-sidebar-foreground lg:flex">
        <div className="text-white">
          <Logo />
        </div>
        <div className="max-w-md">
          <p className="text-4xl leading-tight font-semibold tracking-tight text-balance text-white">
            See what your days add up to.
          </p>
          <p className="mt-4 text-pretty">
            Log what you did, partial progress included. Streaks, consistency and weekly reports are
            worked out from your own entries.
          </p>
        </div>
        <p className="text-sm">45 of 60 minutes counts as 75%, not as a failure.</p>
      </div>
      <main className="flex items-center justify-center px-5 py-12">
        <div className="w-full max-w-sm">
          <div className="mb-10 lg:hidden">
            <Logo />
          </div>
          <h1 className="text-2xl font-semibold tracking-tight">
            {isNew ? 'Create your account' : 'Sign in'}
          </h1>
          {/* The key resets the fields' errors when switching mode. */}
          <AuthForm key={mode} mode={mode} />
          <p className="mt-6 text-sm text-muted-foreground">
            {isNew ? 'Already have an account?' : 'New here?'}{' '}
            <Button
              variant="link"
              className="h-auto p-0"
              onClick={() => setMode(isNew ? 'login' : 'register')}
            >
              {isNew ? 'Sign in' : 'Create an account'}
            </Button>
          </p>
        </div>
      </main>
    </div>
  )
}

function AuthForm({ mode }: { mode: 'login' | 'register' }) {
  const isNew = mode === 'register'
  const signIn = useSignIn(mode)
  const { register, handleSubmit, formState } = useForm({
    resolver: zodResolver(isNew ? registerSchema : loginSchema),
    defaultValues: { display_name: '', email: '', password: '' },
  })
  const { errors } = formState

  const submit = handleSubmit(({ display_name, ...credentials }) =>
    signIn.mutate(
      isNew
        ? {
            ...credentials,
            display_name,
            timezone: Intl.DateTimeFormat().resolvedOptions().timeZone,
          }
        : credentials,
    ),
  )

  return (
    <form onSubmit={(event) => void submit(event)} noValidate className="mt-6 space-y-4">
      {isNew && (
        <Field label="Name" htmlFor="name" error={errors.display_name?.message}>
          <Input
            id="name"
            autoComplete="name"
            aria-invalid={!!errors.display_name}
            {...register('display_name')}
          />
        </Field>
      )}
      <Field label="Email" htmlFor="email" error={errors.email?.message}>
        <Input
          id="email"
          type="email"
          autoComplete="email"
          aria-invalid={!!errors.email}
          {...register('email')}
        />
      </Field>
      <Field
        label="Password"
        htmlFor="password"
        error={errors.password?.message}
        hint={isNew ? 'At least 10 characters.' : undefined}
      >
        <Input
          id="password"
          type="password"
          autoComplete={isNew ? 'new-password' : 'current-password'}
          aria-invalid={!!errors.password}
          {...register('password')}
        />
      </Field>
      <FormError error={signIn.error} />
      <Button type="submit" className="w-full" disabled={signIn.isPending}>
        {isNew ? 'Create account' : 'Sign in'}
      </Button>
    </form>
  )
}
