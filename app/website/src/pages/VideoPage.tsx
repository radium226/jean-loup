import { useState } from 'react'

import { useAction, useResource } from '../actions'
import { client } from '../client'
import Button from '../components/Button'
import Message from '../components/Message'
import { formatDateAndTime } from '../dates'

export default function VideoPage() {
  const { value: pictures, error } = useResource(client.listPictures)
  const [url, setUrl] = useState<string | null>(null)
  const generateVideo = useAction(async () => setUrl((await client.generateVideo()).url))

  const timeLapsePictures = pictures?.filter((picture) => picture.intent === 'time_lapse') ?? []
  const [firstPicture, lastPicture] = [timeLapsePictures.at(0), timeLapsePictures.at(-1)]
  return (
    <div className="space-y-4">
      <div className="flex aspect-4/3 items-center justify-center overflow-hidden rounded-2xl bg-stone-900">
        {url ? (
          <video src={url} controls autoPlay playsInline muted className="size-full" />
        ) : (
          lastPicture && <img src={lastPicture.thumbnailUrl} alt="" className="size-full object-contain opacity-40" />
        )}
      </div>
      {firstPicture && lastPicture ? (
        <p className="text-sm text-stone-500">
          {timeLapsePictures.length} photo{timeLapsePictures.length > 1 && 's'}, du {formatDateAndTime(firstPicture.takenAt)} au{' '}
          {formatDateAndTime(lastPicture.takenAt)}
        </p>
      ) : (
        pictures && <p className="text-sm text-stone-500">Il n'y a pas encore de photo du time-lapse.</p>
      )}
      <Message>{error ?? generateVideo.error}</Message>
      {lastPicture && !url && (
        <Button onClick={generateVideo.run} isBusy={generateVideo.isRunning}>
          {generateVideo.isRunning ? 'Création de la vidéo, cela peut être long…' : 'Voir la vidéo'}
        </Button>
      )}
      {url && (
        <a href={url} download className="inline-block font-medium text-green-800 underline">
          Télécharger la vidéo
        </a>
      )}
    </div>
  )
}
