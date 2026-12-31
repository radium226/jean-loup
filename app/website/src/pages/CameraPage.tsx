import { useState } from 'react'

import { useAction, useResource } from '../actions'
import { client, type Picture } from '../client'
import Button from '../components/Button'
import Message from '../components/Message'
import { formatDateAndTime } from '../dates'

export default function CameraPage() {
  const { value: pictures, error } = useResource(client.listPictures)
  const [newPicture, setNewPicture] = useState<Picture | null>(null)
  const takePicture = useAction(async () => setNewPicture(await client.takePicture()))

  const picture = newPicture ?? pictures?.at(-1)
  return (
    <div className="space-y-4">
      <figure className="overflow-hidden rounded-2xl bg-white shadow-sm ring-1 ring-stone-200">
        <div className="flex aspect-4/3 items-center justify-center bg-stone-200">
          {picture ? (
            <img src={picture.url} alt="La dernière photo" className="size-full object-contain" />
          ) : (
            <span className="text-7xl">🪴</span>
          )}
        </div>
        <figcaption className="px-4 py-3 text-sm text-stone-500">
          {picture ? `Prise le ${formatDateAndTime(picture.takenAt)}` : "Il n'y a pas encore de photo"}
        </figcaption>
      </figure>
      <Message>{takePicture.error ?? error}</Message>
      <Button onClick={takePicture.run} isBusy={takePicture.isRunning}>
        {takePicture.isRunning ? 'Ne bougez plus…' : 'Prendre une photo'}
      </Button>
    </div>
  )
}
