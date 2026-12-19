import { Archive, ArchiveRestore, Ellipsis, Pencil, Trash2 } from 'lucide-react'
import { useState } from 'react'
import { useArchiveHabit, useDeleteHabit, useRestoreHabit } from '@/api/queries'
import type { Habit } from '@/api/types'
import { ConfirmDialog } from '@/components/common'
import { Button } from '@/components/ui/button'
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu'
import { HabitFormDialog } from './habit-form'

export function HabitActions({ habit, onDeleted }: { habit: Habit; onDeleted?: () => void }) {
  const [dialog, setDialog] = useState<'edit' | 'archive' | 'delete' | null>(null)
  const archive = useArchiveHabit()
  const restore = useRestoreHabit()
  const remove = useDeleteHabit()
  const close = () => setDialog(null)

  return (
    <>
      <DropdownMenu>
        <DropdownMenuTrigger asChild>
          <Button variant="ghost" size="icon" aria-label={`Actions for ${habit.name}`}>
            <Ellipsis />
          </Button>
        </DropdownMenuTrigger>
        <DropdownMenuContent align="end">
          <DropdownMenuItem onSelect={() => setDialog('edit')}>
            <Pencil /> Edit
          </DropdownMenuItem>
          {habit.is_active ? (
            <DropdownMenuItem onSelect={() => setDialog('archive')}>
              <Archive /> Archive
            </DropdownMenuItem>
          ) : (
            <DropdownMenuItem onSelect={() => restore.mutate(habit.id)}>
              <ArchiveRestore /> Restore
            </DropdownMenuItem>
          )}
          <DropdownMenuSeparator />
          <DropdownMenuItem variant="destructive" onSelect={() => setDialog('delete')}>
            <Trash2 /> Delete
          </DropdownMenuItem>
        </DropdownMenuContent>
      </DropdownMenu>

      <HabitFormDialog habit={habit} open={dialog === 'edit'} onOpenChange={close} />
      <ConfirmDialog
        open={dialog === 'archive'}
        onOpenChange={close}
        title={`Archive ${habit.name}?`}
        description="It stops being scheduled, and its history stays in your statistics. You can restore it later: the streak resumes where it stopped."
        confirmLabel="Archive habit"
        onConfirm={() => archive.mutate(habit.id)}
      />
      <ConfirmDialog
        open={dialog === 'delete'}
        onOpenChange={close}
        title={`Delete ${habit.name}?`}
        description="Its entries and goals are deleted too, and past statistics change. This cannot be undone. Archive it instead to keep the history."
        confirmLabel="Delete habit"
        onConfirm={() => remove.mutate(habit.id, { onSuccess: onDeleted })}
      />
    </>
  )
}
