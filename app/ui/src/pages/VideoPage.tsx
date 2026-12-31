import { useMutation, useQuery } from '@tanstack/react-query'

import { client } from '../client'
import Button from '../components/Button'
import Message from '../components/Message'
import { formatDateAndTime } from '../dates'
import { picturesQuery } from '../queries'

export default function VideoPage() {
  const { data: pictures, error } = useQuery(picturesQuery)
  const generateVideo = useMutation({ mutationFn: client.generateVideo })
  const url = generateVideo.data?.url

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
          {timeLapsePictures.length} photo{timeLapsePictures.length > 1 && 's'}, du{' '}
          {formatDateAndTime(firstPicture.takenAt)} au {formatDateAndTime(lastPicture.takenAt)}
        </p>
      ) : (
        pictures && <p className="text-sm text-stone-500">Il n'y a pas encore de photo du time-lapse.</p>
      )}
      <Message>{(error ?? generateVideo.error)?.message}</Message>
      {lastPicture && !url && (
        <Button onClick={() => generateVideo.mutate()} isBusy={generateVideo.isPending}>
          {generateVideo.isPending ? 'Création de la vidéo, cela peut être long…' : 'Voir la vidéo'}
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
