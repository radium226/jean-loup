import { CircleCheck, TriangleAlert } from 'lucide-react'
import type { ReactNode } from 'react'

const STYLES = {
  error: { Icon: TriangleAlert, role: 'alert', className: 'bg-alert-soft text-alert' },
  success: { Icon: CircleCheck, role: 'status', className: 'bg-leaf-soft text-leaf' },
}

export default function Message({ children, style = 'error' }: { children: ReactNode; style?: keyof typeof STYLES }) {
  if (!children) {
    return null
  }
  const { Icon, role, className } = STYLES[style]
  return (
    <p role={role} className={`flex animate-appear gap-2.5 rounded-2xl px-4 py-3 font-medium text-sm ${className}`}>
      <Icon className="size-5 shrink-0" aria-hidden="true" />
      <span>{children}</span>
    </p>
  )
}
