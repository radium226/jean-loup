import { Sprout } from 'lucide-react'
import type { ReactNode } from 'react'

export default function EmptyPage({ children }: { children: ReactNode }) {
  return (
    <div className="flex flex-col items-center gap-4 rounded-3xl bg-sunken px-6 py-20 text-center text-muted">
      <Sprout className="size-12 text-leaf" strokeWidth={1.5} aria-hidden="true" />
      <p className="max-w-xs">{children}</p>
    </div>
  )
}
