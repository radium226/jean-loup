import type { LucideIcon } from 'lucide-react'
import type { ReactNode } from 'react'

export default function Card({ Icon, title, children }: { Icon: LucideIcon; title: string; children: ReactNode }) {
  return (
    <section className="space-y-5 rounded-3xl bg-surface p-5 ring-1 ring-line sm:p-7">
      <h2 className="flex items-center gap-2.5 text-xl">
        <Icon className="size-5 text-leaf" aria-hidden="true" />
        {title}
      </h2>
      {children}
    </section>
  )
}
