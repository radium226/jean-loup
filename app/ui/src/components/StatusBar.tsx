import { useQuery } from '@tanstack/react-query'

import { statusQuery } from '../queries'

const GIGABYTE = 1024 ** 3
// Less than what the machine needs to take a picture
const FULL = 100 * 1024 ** 2

export default function StatusBar() {
  const { data: status } = useQuery(statusQuery)
  if (!status) {
    return null
  }
  const { batteryPercentage, freeSpaceInBytes } = status
  const freeSpace = (freeSpaceInBytes / GIGABYTE).toLocaleString('fr', { maximumFractionDigits: 1 })
  return (
    <div className="flex gap-4 text-sm text-green-100">
      <span title="Batterie">🔋 {batteryPercentage === undefined ? '?' : `${batteryPercentage} %`}</span>
      {freeSpaceInBytes < FULL ? (
        <span className="font-semibold text-amber-300">💾 Carte SD pleine</span>
      ) : (
        <span title="Espace libre">💾 {freeSpace} Go</span>
      )}
    </div>
  )
}
