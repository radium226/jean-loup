import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { BatteryCharging } from 'lucide-react'
import { useState } from 'react'

import { client, type PisugarFirmware } from '../client'
import { pisugarFirmwareQuery } from '../queries'
import Button from './Button'
import Card from './Card'
import Dialog from './Dialog'
import Message from './Message'
import Spinner from './Spinner'

export default function FirmwareCard() {
  const { data: firmware, error } = useQuery(pisugarFirmwareQuery)
  return (
    <Card Icon={BatteryCharging} title="Logiciel du PiSugar">
      <Message>{error?.message}</Message>
      {!(firmware || error) && <Spinner />}
      {firmware && <FirmwareUpdate firmware={firmware} />}
    </Card>
  )
}

function FirmwareUpdate({ firmware }: { firmware: PisugarFirmware }) {
  const queryClient = useQueryClient()
  const [isConfirming, setIsConfirming] = useState(false)
  const update = useMutation({
    mutationFn: client.updatePisugarFirmware,
    // It only says that the update has started, or why it's refused. Then the machine gives its progress
    onSettled: () => queryClient.invalidateQueries(pisugarFirmwareQuery),
  })

  function confirm() {
    setIsConfirming(false)
    update.mutate()
  }

  if (firmware.isUpdating) return <Progress value={firmware.updateProgress} />
  return (
    <>
      <dl className="grid grid-cols-[auto_1fr] gap-x-6 gap-y-2">
        <dt className="text-muted">Version installée</dt>
        <dd>{firmware.installedVersion ?? 'Aucune : sa mise à jour a été interrompue'}</dd>
        <dt className="text-muted">Version disponible</dt>
        <dd>{firmware.availableVersion ?? 'Aucune'}</dd>
      </dl>
      <Message>{update.error?.message}</Message>
      <Message>{firmware.failure && `La dernière mise à jour a échoué : ${firmware.failure}`}</Message>
      <Message style="success">{update.isSuccess && !firmware.hasUpdate && 'Le PiSugar est à jour.'}</Message>
      {firmware.hasUpdate && (
        <Button onClick={() => setIsConfirming(true)} isBusy={update.isPending}>
          {firmware.installedVersion ? 'Mettre à jour' : 'Réparer'}
        </Button>
      )}
      {isConfirming && (
        <Dialog
          label="Mettre à jour le PiSugar ?"
          onClose={() => setIsConfirming(false)}
          className="m-auto w-[calc(100%-2rem)] max-w-sm rounded-3xl bg-surface p-6 text-ink"
        >
          <h2 className="text-xl">Mettre à jour le PiSugar ?</h2>
          <ul className="mt-2 mb-6 list-disc space-y-1 pl-5 text-muted">
            <li>Laissez le chargeur branché sur le PiSugar jusqu'à la fin, et n'appuyez sur aucun bouton.</li>
            <li>Si la mise à jour est interrompue, le PiSugar n'a plus de logiciel : il faudra la recommencer.</li>
            <li>L'ancienne version ne pourra pas être réinstallée.</li>
          </ul>
          <div className="flex flex-col-reverse gap-2 sm:flex-row sm:justify-end">
            <Button style="secondary" onClick={() => setIsConfirming(false)}>
              Annuler
            </Button>
            <Button onClick={confirm}>Oui, mettre à jour</Button>
          </div>
        </Dialog>
      )}
    </>
  )
}

// The machine goes on alone, so it's also shown when the page is opened again, or on another device
function Progress({ value }: { value?: number }) {
  return (
    <div className="space-y-3">
      <p className="flex items-center justify-between gap-2.5 font-semibold">
        Mise à jour en cours…
        {value !== undefined && <span className="tabular-nums">{value} %</span>}
      </p>
      <progress
        aria-label="Mise à jour du PiSugar"
        max={100}
        value={value}
        className="h-2.5 w-full appearance-none overflow-hidden rounded-full bg-sunken indeterminate:animate-pulse [&::-moz-progress-bar]:bg-leaf [&::-webkit-progress-bar]:bg-sunken [&::-webkit-progress-value]:bg-leaf"
      />
      <p className="text-muted">Ne débranchez rien et n'éteignez pas Jean-Loup. Vous pouvez quitter cette page.</p>
    </div>
  )
}
