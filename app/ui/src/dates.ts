// The machine only knows the UTC time, and the browser knows the local one

const DATE_AND_TIME = new Intl.DateTimeFormat('fr', { dateStyle: 'long', timeStyle: 'short' })
const MONTH = new Intl.DateTimeFormat('fr', { month: 'long', year: 'numeric' })
const SHORT_DATE_AND_TIME = new Intl.DateTimeFormat('fr', {
  weekday: 'short',
  day: 'numeric',
  hour: '2-digit',
  minute: '2-digit',
})

export const formatDateAndTime = (date: string) => DATE_AND_TIME.format(new Date(date))
export const formatMonth = (date: string) => MONTH.format(new Date(date))
export const formatShortDateAndTime = (date: string) => SHORT_DATE_AND_TIME.format(new Date(date))

// The format of <input type="datetime-local">
export function toLocalInput(date?: string): string {
  if (!date) {
    return ''
  }
  const local = new Date(date)
  local.setMinutes(local.getMinutes() - local.getTimezoneOffset())
  return local.toISOString().slice(0, 16)
}

export const fromLocalInput = (value: string) => (value ? new Date(value).toISOString() : undefined)
