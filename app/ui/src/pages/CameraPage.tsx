import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { client } from '../client'
import Button from '../components/Button'
import Message from '../components/Message'
import { formatDateAndTime } from '../dates'
import { picturesQuery } from '../queries'

export default function CameraPage() {
  const queryClient = useQueryClient()
  const pictures = useQuery(picturesQuery)
  const takePicture = useMutation({
    mutationFn: client.takePicture,
    onSuccess: () => queryClient.invalidateQueries(picturesQuery),
  })

  const picture = takePicture.data ?? pictures.data?.at(-1)
  return (
    <div className="space-y-4">
      <figure className="overflow-hidden rounded-2xl bg-white shadow-sm ring-1 ring-stone-200">
        <div className="flex aspect-4/3 items-center justify-center bg-stone-200">
          {picture ? (
            <img src={picture.url} alt="La plante" className="size-full object-contain" />
          ) : (
            <span className="text-7xl">🪴</span>
          )}
        </div>
        <figcaption className="px-4 py-3 text-sm text-stone-500">
          {picture ? `Prise le ${formatDateAndTime(picture.takenAt)}` : "Il n'y a pas encore de photo"}
        </figcaption>
      </figure>
      <Message>{(takePicture.error ?? pictures.error)?.message}</Message>
      <Button onClick={() => takePicture.mutate()} isBusy={takePicture.isPending}>
        {takePicture.isPending ? 'Ne bougez plus…' : 'Prendre une photo'}
      </Button>
    </div>
  )
}
