import type { InputHTMLAttributes, ReactNode } from 'react'

export function Field({ label, help, children }: { label: string; help?: string; children: ReactNode }) {
  return (
    // biome-ignore lint/a11y/noLabelWithoutControl: the input is one of the children
    <label className="block space-y-1.5">
      <span className="text-sm font-medium text-stone-600">{label}</span>
      {children}
      {help && <span className="block text-sm text-stone-500">{help}</span>}
    </label>
  )
}

export function Input({ className = 'w-full', ...props }: InputHTMLAttributes<HTMLInputElement>) {
  return (
    <input
      {...props}
      className={`rounded-lg border-0 bg-stone-50 px-3 py-2.5 ring-1 ring-stone-300 focus:ring-2 focus:ring-green-700 focus:outline-none ${className}`}
    />
  )
}

export function Switch({
  label,
  value,
  onChange,
}: {
  label: string
  value: boolean
  onChange: (value: boolean) => void
}) {
  return (
    <label className="flex cursor-pointer items-center justify-between gap-4">
      <span className="font-medium">{label}</span>
      <input
        type="checkbox"
        checked={value}
        onChange={(event) => onChange(event.target.checked)}
        className="peer sr-only"
      />
      <span className="relative h-7 w-12 shrink-0 rounded-full bg-stone-300 transition peer-checked:bg-green-700 peer-focus-visible:ring-2 peer-focus-visible:ring-green-700 peer-focus-visible:ring-offset-2 after:absolute after:top-1 after:left-1 after:size-5 after:rounded-full after:bg-white after:transition peer-checked:after:translate-x-5" />
    </label>
  )
}
