import { ChartColumn, Table2 } from 'lucide-react'
import { type ReactNode, useState } from 'react'
import { Panel } from '@/components/common'
import { Button } from '@/components/ui/button'

export interface ChartTable {
  columns: string[]
  rows: (string | number)[][]
}

/** Every chart can be read as a table: for screen readers, and for exact values. */
export function ChartCard({
  title,
  description,
  table,
  className,
  children,
}: {
  title: string
  description?: ReactNode
  table: ChartTable
  className?: string
  children: ReactNode
}) {
  const [asTable, setAsTable] = useState(false)
  return (
    <Panel
      title={title}
      description={description}
      className={className}
      action={
        <Button
          variant="ghost"
          size="icon-sm"
          className="-mt-1 -mr-2 text-muted-foreground"
          aria-label={asTable ? `Show ${title} as a chart` : `Show ${title} as a table`}
          title={asTable ? 'Show chart' : 'Show table'}
          onClick={() => setAsTable(!asTable)}
        >
          {asTable ? <ChartColumn /> : <Table2 />}
        </Button>
      }
    >
      {asTable ? (
        <div className="max-h-64 overflow-auto">
          <table className="w-full text-sm">
            <thead className="sticky top-0 bg-card text-left text-muted-foreground">
              <tr>
                {table.columns.map((column, index) => (
                  <th
                    key={column}
                    className={`border-b py-2 font-medium ${index ? 'text-right' : ''}`}
                  >
                    {column}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {table.rows.map((row) => (
                <tr key={row[0]} className="border-b last:border-0">
                  {row.map((cell, index) => (
                    <td key={index} className={`py-1.5 ${index ? 'text-right tabular-nums' : ''}`}>
                      {cell}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        children
      )}
    </Panel>
  )
}
