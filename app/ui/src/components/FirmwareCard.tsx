import { useQuery } from '@tanstack/react-query'
import { BatteryCharging } from 'lucide-react'

import { pisugarFirmwareQuery } from '../queries'
import Card from './Card'
import Message from './Message'
import Spinner from './Spinner'

// It only shows the versions: the update is done with the command, by somebody who stays near the machine
export default function FirmwareCard() {
  const { data: firmware, error } = useQuery(pisugarFirmwareQuery)
  return (
    <Card Icon={BatteryCharging} title="Logiciel du PiSugar">
      <Message>{error?.message}</Message>
      {!(firmware || error) && <Spinner />}
      {firmware?.isUpdating && <p>Mise à jour en cours : ne débranchez rien.</p>}
      {firmware && !firmware.isUpdating && (
        <>
          <dl className="grid grid-cols-[auto_1fr] gap-x-6 gap-y-2">
            <dt className="text-muted">Version installée</dt>
            <dd>{firmware.installedVersion ?? 'Aucune : sa mise à jour a été interrompue'}</dd>
            <dt className="text-muted">Version disponible</dt>
            <dd>{firmware.availableVersion ?? 'Aucune'}</dd>
          </dl>
          {firmware.availableVersion && firmware.availableVersion !== firmware.installedVersion && (
            <p className="text-muted">
              Pour l'installer : <code className="wrap-anywhere">jean-loup update-pisugar-firmware</code>
            </p>
          )}
        </>
      )}
    </Card>
  )
}
