// The machine only knows the UTC time, and the browser knows the local one

const DAY = new Intl.DateTimeFormat('fr', { weekday: 'long', day: 'numeric', month: 'long' })
const SHORT_DAY = new Intl.DateTimeFormat('fr', { day: 'numeric', month: 'short' })
const MONTH = new Intl.DateTimeFormat('fr', { month: 'long', year: 'numeric' })
const TIME = new Intl.DateTimeFormat('fr', { hour: '2-digit', minute: '2-digit' })
const PRECISE_TIME = new Intl.DateTimeFormat('fr', { dateStyle: 'short', timeStyle: 'medium' })
const NEAR_DAY = new Intl.RelativeTimeFormat('fr', { numeric: 'auto' })

const DAY_IN_MILLISECONDS = 24 * 60 * 60 * 1000

export const formatShortDay = (date: string) => SHORT_DAY.format(new Date(date))
export const formatMonth = (date: string) => MONTH.format(new Date(date))
export const formatTime = (date: string) => TIME.format(new Date(date))
export const formatPreciseTime = (date: string) => PRECISE_TIME.format(new Date(date))

// Like "demain à 12:00", or "mardi 29 décembre à 12:00" when it's further
export function formatDayAndTime(date: string): string {
  return `${formatDay(date)} à ${formatTime(date)}`
}

// Like "aujourd'hui", or "mardi 29 décembre" when it's further
export function formatDay(date: string): string {
  const days = countDays(new Date().toISOString(), date)
  return Math.abs(days) <= 1 ? NEAR_DAY.format(days, 'day') : DAY.format(new Date(date))
}

// Between two days of the calendar, whatever the time is
export function countDays(from: string, to: string): number {
  const [firstMidnight, lastMidnight] = [new Date(from), new Date(to)].map((date) => date.setHours(0, 0, 0, 0))
  // A day can have 23 or 25 hours
  return Math.round(((lastMidnight ?? 0) - (firstMidnight ?? 0)) / DAY_IN_MILLISECONDS)
}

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
