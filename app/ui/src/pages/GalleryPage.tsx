import { useQuery } from '@tanstack/react-query'
import { useEffect, useRef, useState } from 'react'

import type { Picture } from '../client'
import Message from '../components/Message'
import Spinner from '../components/Spinner'
import { formatDateAndTime, formatMonth, formatShortDateAndTime } from '../dates'
import { picturesQuery } from '../queries'

export default function GalleryPage() {
  const { data: pictures, error } = useQuery(picturesQuery)
  const [selectedPicture, setSelectedPicture] = useState<Picture | null>(null)

  if (!pictures) {
    return error ? <Message>{error.message}</Message> : <Spinner />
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
                    alt={`La plante, le ${formatDateAndTime(picture.takenAt)}`}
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
  const dialog = useRef<HTMLDialogElement>(null)
  // The browser then keeps the focus inside, and closes it with Escape
  useEffect(() => dialog.current?.showModal(), [])

  return (
    <dialog
      ref={dialog}
      onClose={onClose}
      aria-label={`Photo du ${formatDateAndTime(picture.takenAt)}`}
      className="fixed inset-0 m-0 size-full max-h-none max-w-none bg-black/90 text-white"
    >
      <form method="dialog" className="flex h-full flex-col">
        <div className="flex items-center justify-between px-4 py-3">
          <span>{formatDateAndTime(picture.takenAt)}</span>
          <button type="submit" aria-label="Fermer" className="cursor-pointer px-2 text-2xl">
            ×
          </button>
        </div>
        {/* A tap anywhere on the picture also closes it */}
        <button type="submit" tabIndex={-1} aria-hidden="true" className="min-h-0 flex-1 pb-4">
          <img src={picture.url} alt="" className="size-full object-contain" />
        </button>
      </form>
    </dialog>
  )
}

// From the latest to the oldest
function groupByMonth(pictures: Picture[]): [string, Picture[]][] {
  return [...Map.groupBy(pictures.toReversed(), (picture) => formatMonth(picture.takenAt))]
}
