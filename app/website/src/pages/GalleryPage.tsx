import { useEffect, useState } from 'react'

import { useResource } from '../actions'
import { client, type Picture } from '../client'
import Message from '../components/Message'
import Spinner from '../components/Spinner'
import { formatDateAndTime, formatMonth, formatShortDateAndTime } from '../dates'

export default function GalleryPage() {
  const { value: pictures, error } = useResource(client.listPictures)
  const [selectedPicture, setSelectedPicture] = useState<Picture | null>(null)

  if (error) {
    return <Message>{error}</Message>
  }
  if (!pictures) {
    return <Spinner />
  }
  if (pictures.length === 0) {
    return <p className="py-16 text-center text-stone-500">Il n'y a pas encore de photo.</p>
  }
  return (
    <div className="space-y-6">
      {groupByMonth(pictures).map(([month, picturesOfMonth]) => (
        <section key={month}>
          <h2 className="mb-2 text-sm font-medium text-stone-500 first-letter:uppercase">{month}</h2>
          <ul className="grid grid-cols-2 gap-2 sm:grid-cols-3 lg:grid-cols-4">
            {picturesOfMonth.map((picture) => (
              <li key={picture.id}>
                <button
                  type="button"
                  onClick={() => setSelectedPicture(picture)}
                  className="group relative block w-full cursor-pointer overflow-hidden rounded-xl bg-stone-200"
                >
                  <img
                    src={picture.thumbnailUrl}
                    alt={`Photo du ${formatDateAndTime(picture.takenAt)}`}
                    loading="lazy"
                    className="aspect-4/3 w-full object-cover transition group-hover:scale-105"
                  />
                  <span className="absolute inset-x-0 bottom-0 flex justify-between bg-black/50 px-2 py-1 text-xs text-white">
                    {formatShortDateAndTime(picture.takenAt)}
                    {picture.intent === 'time_lapse' && <span title="Time-lapse">🎬</span>}
                  </span>
                </button>
              </li>
            ))}
          </ul>
        </section>
      ))}
      {selectedPicture && <FullPicture picture={selectedPicture} onClose={() => setSelectedPicture(null)} />}
    </div>
  )
}

function FullPicture({ picture, onClose }: { picture: Picture; onClose: () => void }) {
  useEffect(() => {
    const closeOnEscape = (event: KeyboardEvent) => event.key === 'Escape' && onClose()
    window.addEventListener('keydown', closeOnEscape)
    return () => window.removeEventListener('keydown', closeOnEscape)
  }, [onClose])

  return (
    <div role="dialog" aria-modal="true" onClick={onClose} className="fixed inset-0 z-20 flex flex-col bg-black/90 text-white">
      <div className="flex items-center justify-between px-4 py-3">
        <span>{formatDateAndTime(picture.takenAt)}</span>
        <button type="button" aria-label="Fermer" className="cursor-pointer px-2 text-2xl">
          ×
        </button>
      </div>
      <img src={picture.url} alt="" className="min-h-0 flex-1 object-contain pb-4" />
    </div>
  )
}

// From the latest to the oldest
function groupByMonth(pictures: Picture[]): [string, Picture[]][] {
  const picturesByMonth = new Map<string, Picture[]>()
  for (const picture of [...pictures].reverse()) {
    const month = formatMonth(picture.takenAt)
    picturesByMonth.set(month, [...(picturesByMonth.get(month) ?? []), picture])
  }
  return [...picturesByMonth]
}
