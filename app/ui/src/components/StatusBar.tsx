import { useQuery } from '@tanstack/react-query'
import { BatteryFull, BatteryLow, BatteryMedium, BatteryWarning, HardDrive } from 'lucide-react'

import { statusQuery } from '../queries'

const GIGABYTE = 1024 ** 3
// Less than what the machine needs to take a picture
const FULL = 100 * 1024 ** 2

export default function StatusBar() {
  const { data: status } = useQuery(statusQuery)
  if (!status) {
    return null
  }
  return (
    <div className="flex gap-4 font-medium text-muted text-sm tabular-nums">
      <FreeSpace bytes={status.freeSpaceInBytes} />
      <Battery percentage={status.batteryPercentage} />
    </div>
  )
}

function FreeSpace({ bytes }: { bytes: number }) {
  const isFull = bytes < FULL
  const gigabytes = (bytes / GIGABYTE).toLocaleString('fr', { maximumFractionDigits: 1 })
  return (
    <span title="Espace libre" className={`flex items-center gap-1.5 ${isFull ? 'text-alert' : ''}`}>
      <HardDrive className="size-4" aria-hidden="true" />
      {isFull ? 'Carte SD pleine' : `${gigabytes} Go`}
    </span>
  )
}

function Battery({ percentage }: { percentage: number | undefined }) {
  const Icon = getBatteryIcon(percentage)
  const isLow = percentage !== undefined && percentage < 20
  return (
    <span title="Batterie" className={`flex items-center gap-1.5 ${isLow ? 'text-alert' : ''}`}>
      <Icon className="size-5" aria-hidden="true" />
      {percentage === undefined ? '?' : `${percentage} %`}
    </span>
  )
}

function getBatteryIcon(percentage: number | undefined) {
  if (percentage === undefined) {
    return BatteryWarning
  }
  if (percentage < 20) {
    return BatteryLow
  }
  return percentage < 70 ? BatteryMedium : BatteryFull
}
