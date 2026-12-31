import type { ReactNode } from 'react'

import Spinner from './Spinner'

const STYLES = {
  primary: 'bg-leaf text-on-leaf hover:brightness-110',
  secondary: 'bg-sunken text-ink hover:bg-line',
  danger: 'bg-alert-soft text-alert hover:brightness-95',
}

export interface ButtonProps {
  children: ReactNode
  onClick?: () => void
  type?: 'button' | 'submit'
  style?: keyof typeof STYLES
  isBusy?: boolean
}

export default function Button({ children, onClick, type = 'button', style = 'primary', isBusy = false }: ButtonProps) {
  return (
    <button
      type={type}
      onClick={onClick}
      disabled={isBusy}
      className={`inline-flex w-full cursor-pointer items-center justify-center gap-2.5 rounded-full px-6 py-3 font-semibold transition active:scale-[0.98] disabled:cursor-wait disabled:opacity-60 sm:w-auto ${STYLES[style]}`}
    >
      {isBusy && <Spinner />}
      {children}
    </button>
  )
}
