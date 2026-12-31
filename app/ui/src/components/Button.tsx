import type { ReactNode } from 'react'

import Spinner from './Spinner'

const STYLES = {
  primary: 'bg-green-800 text-white hover:bg-green-900',
  danger: 'bg-white text-red-700 ring-1 ring-red-200 hover:bg-red-50',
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
      className={`inline-flex w-full cursor-pointer items-center justify-center gap-2 rounded-xl px-5 py-3 font-medium transition disabled:cursor-wait disabled:opacity-60 sm:w-auto ${STYLES[style]}`}
    >
      {isBusy && <Spinner />}
      {children}
    </button>
  )
}
