import { useQuery } from '@tanstack/react-query'
import { Clapperboard } from 'lucide-react'
import { useState } from 'react'

import type { Picture } from '../client'
import EmptyPage from '../components/EmptyPage'
import Message from '../components/Message'
import PictureViewer from '../components/PictureViewer'
import Spinner from '../components/Spinner'
import { formatDayAndTime, formatMonth, formatShortDay, formatTime } from '../dates'
import { picturesQuery } from '../queries'

export default function GalleryPage() {
  const { data, error } = useQuery(picturesQuery)
  const [openPicture, setOpenPicture] = useState<Picture | null>(null)

  if (!data) {
    return error ? <Message>{error.message}</Message> : <Spinner />
  }
  if (data.length === 0) {
    return <EmptyPage>Les photos de votre plante apparaîtront ici.</EmptyPage>
  }
  const latestPicturesFirst = data.toReversed()
  const picturesByMonth = Map.groupBy(latestPicturesFirst, (picture) => formatMonth(picture.takenAt))
  return (
    <div className="space-y-8">
      {[...picturesByMonth].map(([month, pictures]) => (
        <section key={month}>
          <h2 className="mb-3 flex items-baseline justify-between text-xl">
            <span className="first-letter:uppercase">{month}</span>
            <span className="font-medium font-sans text-muted text-sm tracking-normal">
              {pictures.length} photo{pictures.length > 1 && 's'}
            </span>
          </h2>
          <ul className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-4">
            {pictures.map((picture) => (
              <li key={picture.id}>
                <Thumbnail picture={picture} onClick={() => setOpenPicture(picture)} />
              </li>
            ))}
          </ul>
        </section>
      ))}
      {openPicture && (
        <PictureViewer
          pictures={latestPicturesFirst}
          picture={openPicture}
          onChange={setOpenPicture}
          onClose={() => setOpenPicture(null)}
        />
      )}
    </div>
  )
}

function Thumbnail({ picture, onClick }: { picture: Picture; onClick: () => void }) {
  return (
    <button type="button" onClick={onClick} className="group w-full cursor-pointer text-left">
      <span className="block overflow-hidden rounded-2xl bg-sunken">
        <img
          src={picture.thumbnailUrl}
          alt={`La plante, ${formatDayAndTime(picture.takenAt)}`}
          loading="lazy"
          className="aspect-4/3 w-full object-cover transition duration-300 group-hover:scale-105"
        />
      </span>
      <span className="flex items-center gap-1.5 px-1 pt-1.5 text-sm">
        <span className="font-semibold">{formatShortDay(picture.takenAt)}</span>
        <span className="text-muted">{formatTime(picture.takenAt)}</span>
        {picture.intent === 'time_lapse' && (
          <Clapperboard className="ml-auto size-4 text-leaf" role="img" aria-label="Dans le time-lapse" />
        )}
      </span>
    </button>
  )
}
