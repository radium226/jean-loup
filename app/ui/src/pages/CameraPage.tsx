import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { CalendarClock } from 'lucide-react'

import { client } from '../client'
import CameraStatusBadge from '../components/CameraStatusBadge'
import EmptyPage from '../components/EmptyPage'
import Message from '../components/Message'
import Spinner from '../components/Spinner'
import { formatDayAndTime } from '../dates'
import { picturesQuery, timeLapseQuery } from '../queries'

export default function CameraPage() {
  const queryClient = useQueryClient()
  const pictures = useQuery(picturesQuery)
  const takePicture = useMutation({
    mutationFn: client.takePicture,
    onSuccess: () => queryClient.invalidateQueries(picturesQuery),
  })

  const picture = takePicture.data ?? pictures.data?.at(-1)
  return (
    <div className="space-y-5">
      <CameraStatusBadge />
      {picture && (
        <figure className="relative mx-auto w-fit overflow-hidden rounded-3xl bg-sunken">
          <img
            key={picture.id}
            src={picture.url}
            alt="La plante"
            className={`max-h-[65dvh] animate-appear transition duration-500 ${takePicture.isPending ? 'scale-105 blur-sm' : ''}`}
          />
          <figcaption className="absolute inset-x-0 bottom-0 bg-linear-to-t from-black/70 to-transparent px-5 pt-12 pb-4 font-medium text-white first-letter:uppercase">
            {formatDayAndTime(picture.takenAt)}
          </figcaption>
        </figure>
      )}
      {pictures.data?.length === 0 && !picture && <EmptyPage>Prenez la première photo de votre plante.</EmptyPage>}
      <Message>{(takePicture.error ?? pictures.error)?.message}</Message>
      <div className="flex flex-col items-center gap-3">
        <Shutter onClick={() => takePicture.mutate()} isBusy={takePicture.isPending} />
        <NextPicture />
      </div>
    </div>
  )
}

function Shutter({ onClick, isBusy }: { onClick: () => void; isBusy: boolean }) {
  return (
    <button
      type="button"
      onClick={onClick}
      disabled={isBusy}
      className="group flex cursor-pointer flex-col items-center gap-2 font-semibold disabled:cursor-wait"
    >
      <span className="flex size-18 items-center justify-center rounded-full border-4 border-leaf p-1">
        <span className="flex size-full items-center justify-center rounded-full bg-leaf text-on-leaf transition group-hover:brightness-110 group-active:scale-90 group-disabled:scale-90">
          {isBusy && <Spinner />}
        </span>
      </span>
      {isBusy ? 'Ne bougez plus…' : 'Prendre une photo'}
    </button>
  )
}

function NextPicture() {
  const { data: timeLapse } = useQuery(timeLapseQuery)
  if (!timeLapse?.enabled || !timeLapse.nextPictureAt) {
    return null
  }
  return (
    <p className="flex items-center gap-2 text-muted text-sm">
      <CalendarClock className="size-4" aria-hidden="true" />
      Prochaine photo automatique {formatDayAndTime(timeLapse.nextPictureAt)}
    </p>
  )
}
