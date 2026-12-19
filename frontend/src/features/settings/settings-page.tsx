import { zodResolver } from '@hookform/resolvers/zod'
import { Pencil, Plus, Trash2 } from 'lucide-react'
import { type FormEvent, useState } from 'react'
import { useForm } from 'react-hook-form'
import { z } from 'zod'
import {
  useCategories,
  useChangePassword,
  useDeleteAccount,
  useDeleteCategory,
  useSaveCategory,
  useUpdateProfile,
} from '@/api/queries'
import type { Category, Color } from '@/api/types'
import {
  ConfirmDialog,
  Field,
  FormError,
  PageHeader,
  Panel,
  QueryView,
  Segmented,
} from '@/components/common'
import { Button } from '@/components/ui/button'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from '@/components/ui/dialog'
import { Input } from '@/components/ui/input'
import { ColorPicker } from '@/features/habits/habit-form'
import { type Theme, useTheme } from '@/hooks/use-theme'
import { useUser } from '@/hooks/use-user'
import { colorVar } from '@/lib/habit'

export default function SettingsPage() {
  return (
    <>
      <PageHeader title="Settings" />
      <div className="grid items-start gap-5 lg:grid-cols-2">
        <ProfilePanel />
        <AppearancePanel />
        <CategoriesPanel />
        <div className="space-y-5">
          <PasswordPanel />
          <DeletePanel />
        </div>
      </div>
    </>
  )
}

function ProfilePanel() {
  const user = useUser()
  const update = useUpdateProfile()
  const [name, setName] = useState(user.display_name)
  const [timezone, setTimezone] = useState(user.timezone)
  const zones = Intl.supportedValuesOf('timeZone')
  const options = zones.includes(user.timezone) ? zones : [user.timezone, ...zones]
  const changed = name.trim() !== user.display_name || timezone !== user.timezone

  const submit = (event: FormEvent) => {
    event.preventDefault()
    update.mutate({ display_name: name.trim(), timezone })
  }
  return (
    <Panel title="Profile" description={user.email}>
      <form onSubmit={submit} className="space-y-4">
        <Field label="Name" htmlFor="profile-name">
          <Input
            id="profile-name"
            required
            maxLength={80}
            value={name}
            onChange={(event) => setName(event.target.value)}
          />
        </Field>
        <Field
          label="Timezone"
          htmlFor="profile-timezone"
          hint="Decides when your day starts and ends."
        >
          <select
            id="profile-timezone"
            value={timezone}
            onChange={(event) => setTimezone(event.target.value)}
            className="h-9 w-full rounded-md border border-input bg-card px-3 text-sm outline-none focus-visible:border-ring focus-visible:ring-[3px] focus-visible:ring-ring/50"
          >
            {options.map((zone) => (
              <option key={zone}>{zone}</option>
            ))}
          </select>
        </Field>
        <FormError error={update.error} />
        <Button type="submit" disabled={!changed || !name.trim() || update.isPending}>
          Save profile
        </Button>
      </form>
    </Panel>
  )
}

function AppearancePanel() {
  const { theme, setTheme } = useTheme()
  return (
    <Panel title="Appearance" description="Kept on this device.">
      <Segmented<Theme>
        label="Theme"
        value={theme}
        onChange={setTheme}
        options={[
          { value: 'system', label: 'System' },
          { value: 'light', label: 'Light' },
          { value: 'dark', label: 'Dark' },
        ]}
      />
    </Panel>
  )
}

function CategoriesPanel() {
  const query = useCategories()
  const remove = useDeleteCategory()
  const [deleting, setDeleting] = useState<Category | null>(null)
  return (
    <Panel
      title="Categories"
      description="Group habits to compare areas of your life."
      action={
        <CategoryDialog>
          <Button variant="outline" size="sm">
            <Plus /> Add
          </Button>
        </CategoryDialog>
      }
    >
      <QueryView query={query} blocks={1}>
        {(categories) =>
          categories.length ? (
            <ul className="divide-y">
              {categories.map((category) => (
                <li key={category.id} className="flex items-center gap-3 py-2 text-sm">
                  <span
                    aria-hidden
                    className="size-3 rounded-sm"
                    style={{ background: colorVar(category.color) }}
                  />
                  <span className="min-w-0 flex-1 truncate font-medium">{category.name}</span>
                  <CategoryDialog category={category}>
                    <Button variant="ghost" size="icon-sm" aria-label={`Edit ${category.name}`}>
                      <Pencil />
                    </Button>
                  </CategoryDialog>
                  <Button
                    variant="ghost"
                    size="icon-sm"
                    aria-label={`Delete ${category.name}`}
                    onClick={() => setDeleting(category)}
                  >
                    <Trash2 />
                  </Button>
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-sm text-muted-foreground">No categories.</p>
          )
        }
      </QueryView>
      <ConfirmDialog
        open={deleting !== null}
        onOpenChange={() => setDeleting(null)}
        title={`Delete ${deleting?.name ?? ''}?`}
        description="Its habits are kept and become uncategorised."
        confirmLabel="Delete category"
        onConfirm={() => deleting && remove.mutate(deleting.id)}
      />
    </Panel>
  )
}

function CategoryDialog({
  category,
  children,
}: {
  category?: Category
  children: React.ReactNode
}) {
  const [open, setOpen] = useState(false)
  const [name, setName] = useState(category?.name ?? '')
  const [color, setColor] = useState<Color>(category?.color ?? 'blue')
  const save = useSaveCategory(category?.id)

  const submit = (event: FormEvent) => {
    event.preventDefault()
    save.mutate(
      { name: name.trim(), color },
      {
        onSuccess: () => {
          setOpen(false)
          if (!category) setName('')
        },
      },
    )
  }
  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild>{children}</DialogTrigger>
      <DialogContent className="sm:max-w-sm">
        <DialogHeader>
          <DialogTitle>{category ? 'Edit category' : 'New category'}</DialogTitle>
          <DialogDescription>Its colour is used in the charts.</DialogDescription>
        </DialogHeader>
        <form onSubmit={submit} className="space-y-4">
          <Field label="Name" htmlFor="category-name">
            <Input
              id="category-name"
              required
              maxLength={50}
              value={name}
              onChange={(event) => setName(event.target.value)}
            />
          </Field>
          <Field label="Colour">
            <ColorPicker value={color} onChange={setColor} />
          </Field>
          <DialogFooter>
            <Button type="submit" disabled={!name.trim() || save.isPending}>
              Save category
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}

const passwordSchema = z.object({
  current_password: z.string().min(1, 'Enter your current password'),
  new_password: z.string().min(10, 'Use at least 10 characters').max(128),
})

function PasswordPanel() {
  const change = useChangePassword()
  const { register, handleSubmit, reset, formState } = useForm({
    resolver: zodResolver(passwordSchema),
    defaultValues: { current_password: '', new_password: '' },
  })
  const submit = handleSubmit((values) => change.mutate(values, { onSuccess: () => reset() }))
  return (
    <Panel title="Password" description="Changing it signs out your other devices.">
      <form onSubmit={(event) => void submit(event)} noValidate className="space-y-4">
        <Field
          label="Current password"
          htmlFor="current-password"
          error={formState.errors.current_password?.message}
        >
          <Input
            id="current-password"
            type="password"
            autoComplete="current-password"
            {...register('current_password')}
          />
        </Field>
        <Field
          label="New password"
          htmlFor="new-password"
          error={formState.errors.new_password?.message}
        >
          <Input
            id="new-password"
            type="password"
            autoComplete="new-password"
            {...register('new_password')}
          />
        </Field>
        <FormError error={change.error} />
        <Button type="submit" variant="outline" disabled={change.isPending}>
          Change password
        </Button>
      </form>
    </Panel>
  )
}

function DeletePanel() {
  const remove = useDeleteAccount()
  const [password, setPassword] = useState('')
  return (
    <Panel
      title="Delete account"
      description="Removes your habits, entries, goals and reports for good."
    >
      <Dialog
        onOpenChange={() => {
          setPassword('')
          remove.reset()
        }}
      >
        <DialogTrigger asChild>
          <Button variant="outline" className="text-bad">
            Delete my account
          </Button>
        </DialogTrigger>
        <DialogContent className="sm:max-w-sm">
          <DialogHeader>
            <DialogTitle>Delete your account?</DialogTitle>
            <DialogDescription>
              Everything you recorded is erased. This cannot be undone.
            </DialogDescription>
          </DialogHeader>
          <form
            className="space-y-4"
            onSubmit={(event) => {
              event.preventDefault()
              remove.mutate(password)
            }}
          >
            <Field label="Your password" htmlFor="delete-password">
              <Input
                id="delete-password"
                type="password"
                autoComplete="current-password"
                value={password}
                onChange={(event) => setPassword(event.target.value)}
              />
            </Field>
            <FormError error={remove.error} />
            <DialogFooter>
              <Button type="submit" variant="destructive" disabled={!password || remove.isPending}>
                Delete account
              </Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>
    </Panel>
  )
}
