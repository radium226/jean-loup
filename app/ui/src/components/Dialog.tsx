import { type KeyboardEventHandler, type ReactNode, useEffect, useRef } from 'react'

export interface DialogProps {
  label: string
  onClose: () => void
  onKeyDown?: KeyboardEventHandler
  className: string
  children: ReactNode
}

// Shown as long as it's rendered. The browser keeps the focus inside, and closes it with Escape
export default function Dialog({ label, onClose, onKeyDown, className, children }: DialogProps) {
  const dialog = useRef<HTMLDialogElement>(null)
  useEffect(() => dialog.current?.showModal(), [])

  return (
    <dialog
      ref={dialog}
      aria-label={label}
      onClose={onClose}
      onKeyDown={onKeyDown}
      className={`animate-appear backdrop:bg-black/60 backdrop:backdrop-blur-sm ${className}`}
    >
      {children}
    </dialog>
  )
}
