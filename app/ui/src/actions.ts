import { useCallback, useEffect, useState } from 'react'

export interface Action<Args extends unknown[]> {
  run: (...args: Args) => Promise<void>
  isRunning: boolean
  error: string | null
}

// Something which takes time and can fail, like everything which is asked to the machine
export function useAction<Args extends unknown[]>(action: (...args: Args) => Promise<void>): Action<Args> {
  const [isRunning, setIsRunning] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function run(...args: Args) {
    setIsRunning(true)
    setError(null)
    try {
      await action(...args)
    } catch (error) {
      setError(error instanceof Error ? error.message : String(error))
    } finally {
      setIsRunning(false)
    }
  }

  return { run, isRunning, error }
}

export interface Resource<T> {
  value: T | null
  error: string | null
  setValue: (value: T) => void
}

// Something which is read when the page is shown, then again regularly if there is a period (in seconds)
export function useResource<T>(read: () => Promise<T>, period?: number): Resource<T> {
  const [value, setValue] = useState<T | null>(null)
  const [error, setError] = useState<string | null>(null)

  const refresh = useCallback(async () => {
    try {
      setValue(await read())
      setError(null)
    } catch (error) {
      setError(error instanceof Error ? error.message : String(error))
    }
  }, [read])

  useEffect(() => {
    refresh()
    if (period) {
      const timer = setInterval(refresh, period * 1000)
      return () => clearInterval(timer)
    }
  }, [refresh, period])

  return { value, error, setValue }
}
