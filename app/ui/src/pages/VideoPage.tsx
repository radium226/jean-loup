import { useMutation, useQuery } from '@tanstack/react-query'
import { ArrowRight, Download, Play } from 'lucide-react'

import { client, type Picture } from '../client'
import Button from '../components/Button'
import EmptyPage from '../components/EmptyPage'
import Message from '../components/Message'
import Spinner from '../components/Spinner'
import { countDays, formatShortDay } from '../dates'
import { picturesQuery } from '../queries'

export default function VideoPage() {
  const { data, error } = useQuery(picturesQuery)
  if (!data) {
    return error ? <Message>{error.message}</Message> : <Spinner />
  }
  const pictures = data.filter((picture) => picture.intent === 'time_lapse')
  const [firstPicture, lastPicture] = [pictures.at(0), pictures.at(-1)]
  if (!firstPicture || !lastPicture) {
    return <EmptyPage>Activez le time-lapse dans les réglages pour voir votre plante grandir.</EmptyPage>
  }
  return <TimeLapseVideo firstPicture={firstPicture} lastPicture={lastPicture} pictureCount={pictures.length} />
}

interface TimeLapseVideoProps {
  firstPicture: Picture
  lastPicture: Picture
  pictureCount: number
}

function TimeLapseVideo({ firstPicture, lastPicture, pictureCount }: TimeLapseVideoProps) {
  const generateVideo = useMutation({ mutationFn: client.generateVideo })
  const url = generateVideo.data?.url
  const dayCount = countDays(firstPicture.takenAt, lastPicture.takenAt) + 1
  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-3xl sm:text-4xl">
          {dayCount} jour{dayCount > 1 && 's'} de croissance
        </h2>
        <p className="mt-1 text-muted">
          {pictureCount} photo{pictureCount > 1 && 's'} du time-lapse
        </p>
      </div>
      {url ? (
        <video
          src={url}
          controls
          autoPlay
          loop
          playsInline
          muted
          className="max-h-[70dvh] w-full rounded-3xl bg-black"
        />
      ) : (
        <div className="grid grid-cols-[1fr_auto_1fr] items-center gap-2 sm:gap-4">
          <Milestone picture={firstPicture} title="Première photo" />
          {/* In the middle of the pictures, without their captions */}
          <ArrowRight className="mb-12 size-5 text-leaf" aria-hidden="true" />
          <Milestone picture={lastPicture} title="Dernière photo" />
        </div>
      )}
      <Message>{generateVideo.error?.message}</Message>
      {url ? (
        <a href={url} download className="inline-flex items-center gap-2 font-semibold text-leaf hover:underline">
          <Download className="size-5" aria-hidden="true" />
          Télécharger la vidéo
        </a>
      ) : (
        <Button onClick={() => generateVideo.mutate()} isBusy={generateVideo.isPending}>
          {!generateVideo.isPending && <Play className="size-5 fill-current" aria-hidden="true" />}
          {generateVideo.isPending ? 'Création de la vidéo, cela peut être long…' : 'Voir la vidéo'}
        </Button>
      )}
    </div>
  )
}

function Milestone({ picture, title }: { picture: Picture; title: string }) {
  return (
    <figure>
      <img
        src={picture.thumbnailUrl}
        alt="La plante"
        className="aspect-4/3 w-full rounded-2xl bg-sunken object-cover"
      />
      <figcaption className="px-1 pt-2 text-sm">
        <span className="font-semibold">{title}</span>
        <span className="block text-muted">{formatShortDay(picture.takenAt)}</span>
      </figcaption>
    </figure>
  )
}
