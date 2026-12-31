import type { ReactNode } from 'react'

const STYLES = {
  error: 'bg-red-50 text-red-800 ring-red-200',
  success: 'bg-green-50 text-green-900 ring-green-200',
}

export default function Message({ children, style = 'error' }: { children: ReactNode; style?: keyof typeof STYLES }) {
  if (!children) {
    return null
  }
  return (
    <p role={style === 'error' ? 'alert' : 'status'} className={`rounded-xl px-4 py-3 text-sm ring-1 ${STYLES[style]}`}>
      {children}
    </p>
  )
}
