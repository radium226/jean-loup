import { useQuery } from '@tanstack/react-query'
import { ScrollText } from 'lucide-react'
import { useState } from 'react'

import type { LogLine, ServiceName } from '../client'
import { formatPreciseTime } from '../dates'
import { logsQuery } from '../queries'
import Button from './Button'
import Card from './Card'
import { Field } from './Fields'
import Message from './Message'
import Spinner from './Spinner'

const SERVICES: Record<ServiceName, string> = {
  camera: 'Appareil photo',
  controller: 'Contrôleur',
  pisugar: 'PiSugar',
  website: 'Site web',
  'wifi-client': 'Connexion Wi-Fi',
  'wifi-hotspot': "Point d'accès Wi-Fi",
}

export default function LogsCard() {
  const [isOpen, setIsOpen] = useState(false)
  return (
    <Card Icon={ScrollText} title="Journaux">
      <p className="text-muted">Ce que les services de Jean-Loup ont fait, pour comprendre un problème.</p>
      {isOpen && <Logs />}
      <Button style="secondary" onClick={() => setIsOpen(!isOpen)}>
        {isOpen ? 'Masquer' : 'Afficher'}
      </Button>
    </Card>
  )
}

function Logs() {
  const [service, setService] = useState<ServiceName>()
  const { data: lines, error, isPending } = useQuery(logsQuery(service))
  return (
    <>
      <Field label="Service">
        <select
          value={service ?? ''}
          onChange={(event) => setService((event.target.value || undefined) as ServiceName | undefined)}
          className="w-full rounded-xl bg-sunken px-4 py-3"
        >
          <option value="">Tous</option>
          {Object.entries(SERVICES).map(([name, title]) => (
            <option key={name} value={name}>
              {title}
            </option>
          ))}
        </select>
      </Field>
      <Message>{error?.message}</Message>
      {isPending && <Spinner />}
      {lines?.length === 0 && <p className="text-muted">Rien pour le moment.</p>}
      {lines && lines.length > 0 && <Lines lines={lines} />}
    </>
  )
}

// The newest one is the first one, so there is no need to scroll
function Lines({ lines }: { lines: LogLine[] }) {
  return (
    <ol className="max-h-96 divide-y divide-line overflow-y-auto rounded-2xl bg-sunken px-4 text-sm">
      {lines.toReversed().map(({ writtenAt, service, message, isProblem }, index) => (
        // biome-ignore lint/suspicious/noArrayIndexKey: two lines can be the same
        <li key={index} className="py-2.5">
          <p className="text-muted text-xs">
            {formatPreciseTime(writtenAt)} · {SERVICES[service]}
          </p>
          <p className={`wrap-anywhere whitespace-pre-wrap font-mono ${isProblem ? 'text-alert' : ''}`}>{message}</p>
        </li>
      ))}
    </ol>
  )
}
