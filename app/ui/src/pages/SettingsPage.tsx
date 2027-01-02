import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Aperture, Power, Router, Smartphone, Wifi } from 'lucide-react'
import { type ReactNode, type SubmitEvent, useState } from 'react'

import { client, type Network, type NetworkChange, type TimeLapse } from '../client'
import Button from '../components/Button'
import Card from '../components/Card'
import Dialog from '../components/Dialog'
import { Field, Input, Switch } from '../components/Fields'
import FirmwareCard from '../components/FirmwareCard'
import LogsCard from '../components/LogsCard'
import Message from '../components/Message'
import Spinner from '../components/Spinner'
import { formatDayAndTime, fromLocalInput, toLocalInput } from '../dates'
import { statusQuery, timeLapseQuery, wifiClientQuery, wifiHotspotDevicesQuery, wifiHotspotQuery } from '../queries'

const MINUTES = { name: 'minutes', minutes: 1 }
const UNITS = [{ name: 'jours', minutes: 24 * 60 }, { name: 'heures', minutes: 60 }, MINUTES]

export default function SettingsPage() {
  const timeLapse = useQuery(timeLapseQuery)
  const wifiHotspot = useQuery(wifiHotspotQuery)
  const wifiClient = useQuery(wifiClientQuery)
  return (
    <div className="max-w-2xl space-y-5">
      <Message>{(timeLapse.error ?? wifiHotspot.error ?? wifiClient.error)?.message}</Message>
      {timeLapse.isPending && <Spinner />}
      {timeLapse.data && <TimeLapseForm timeLapse={timeLapse.data} />}
      {wifiHotspot.data && wifiClient.data && (
        <>
          <WifiHotspotCard wifiHotspot={wifiHotspot.data} isWifiClientEnabled={wifiClient.data.enabled} />
          <WifiClientCard wifiClient={wifiClient.data} isWifiHotspotEnabled={wifiHotspot.data.enabled} />
        </>
      )}
      <FirmwareCard />
      <LogsCard />
      <PowerOff />
    </div>
  )
}

function TimeLapseForm({ timeLapse }: { timeLapse: TimeLapse }) {
  const queryClient = useQueryClient()
  const initialUnit = UNITS.find(({ minutes }) => timeLapse.intervalInMinutes % minutes === 0) ?? MINUTES
  const [enabled, setEnabled] = useState(timeLapse.enabled)
  const [unit, setUnit] = useState(initialUnit)
  const [interval, setInterval] = useState(String(timeLapse.intervalInMinutes / initialUnit.minutes))
  const [firstPictureAt, setFirstPictureAt] = useState(toLocalInput(timeLapse.nextPictureAt))

  const save = useMutation({
    mutationFn: () =>
      client.setTimeLapse(enabled, Math.round(Number(interval) * unit.minutes), fromLocalInput(firstPictureAt)),
    onSuccess: (savedTimeLapse) => {
      setFirstPictureAt(toLocalInput(savedTimeLapse.nextPictureAt))
      queryClient.setQueryData(timeLapseQuery.queryKey, savedTimeLapse)
    },
  })

  return (
    <Card Icon={Aperture} title="Time-lapse">
      <form onSubmit={submit(save.mutate)} className="space-y-5">
        <Switch label="Prendre des photos régulièrement" value={enabled} onChange={setEnabled} />
        {enabled && (
          <>
            <Field label="Une photo toutes les">
              <span className="flex gap-2">
                <Input
                  type="number"
                  min={1}
                  required
                  value={interval}
                  onChange={(event) => setInterval(event.target.value)}
                  className="w-24"
                />
                <select
                  aria-label="Unité"
                  value={unit.name}
                  onChange={(event) => setUnit(UNITS.find(({ name }) => name === event.target.value) ?? MINUTES)}
                  className="flex-1 rounded-xl bg-sunken px-4 py-3"
                >
                  {UNITS.map(({ name }) => (
                    <option key={name}>{name}</option>
                  ))}
                </select>
              </span>
            </Field>
            <Field label="Prochaine photo" help="Si ce champ est vide, elle sera prise après un intervalle.">
              <Input
                type="datetime-local"
                value={firstPictureAt}
                onChange={(event) => setFirstPictureAt(event.target.value)}
              />
            </Field>
          </>
        )}
        <Message>{save.error?.message}</Message>
        <Message style="success">
          {save.data &&
            (save.data.nextPictureAt
              ? `Prochaine photo ${formatDayAndTime(save.data.nextPictureAt)}.`
              : 'Le time-lapse est arrêté.')}
        </Message>
        <Button type="submit" isBusy={save.isPending}>
          Enregistrer
        </Button>
      </form>
    </Card>
  )
}

function WifiHotspotCard({ wifiHotspot, isWifiClientEnabled }: { wifiHotspot: Network; isWifiClientEnabled: boolean }) {
  const queryClient = useQueryClient()
  return (
    <Card Icon={Router} title="Point d'accès Wi-Fi">
      <p className="text-muted">Jean-Loup crée son propre réseau : le site est alors sur http://jean-loup.local.</p>
      <NetworkForm
        network={wifiHotspot}
        switchLabel="Créer un réseau"
        isOtherEnabled={isWifiClientEnabled}
        save={client.setWifiHotspot}
        onSave={(savedWifiHotspot) => queryClient.setQueryData(wifiHotspotQuery.queryKey, savedWifiHotspot)}
      >
        Enregistré. Le point d'accès redémarre : il faudra peut-être vous y reconnecter.
      </NetworkForm>
      {wifiHotspot.enabled && <WifiHotspotDevices />}
    </Card>
  )
}

function WifiHotspotDevices() {
  const { data: devices, error } = useQuery(wifiHotspotDevicesQuery)
  if (error) return <Message>La liste des appareils connectés n'est pas disponible.</Message>
  if (!devices) return null
  return (
    <section className="grid gap-2">
      <h3 className="font-semibold">Appareils connectés ({devices.length})</h3>
      {devices.length === 0 && <p className="text-muted">Aucun appareil pour le moment.</p>}
      <ul className="grid gap-2">
        {devices.map(({ macAddress, address, name }) => (
          <li key={macAddress} className="flex items-center gap-2.5">
            <Smartphone aria-hidden className="size-5 shrink-0 text-muted" />
            <span className="min-w-0 truncate">{name ?? 'Appareil sans nom'}</span>
            <span className="ml-auto shrink-0 text-muted text-sm">{address ?? 'Connexion…'}</span>
          </li>
        ))}
      </ul>
    </section>
  )
}

function WifiClientCard({ wifiClient, isWifiHotspotEnabled }: { wifiClient: Network; isWifiHotspotEnabled: boolean }) {
  const queryClient = useQueryClient()
  return (
    <Card Icon={Wifi} title="Connexion Wi-Fi">
      <p className="text-muted">Jean-Loup rejoint le réseau de votre maison, en 2,4 GHz.</p>
      {wifiClient.enabled && <WifiClientState />}
      <NetworkForm
        network={wifiClient}
        switchLabel="Rejoindre un réseau"
        isOtherEnabled={isWifiHotspotEnabled}
        save={client.setWifiClient}
        onSave={(savedWifiClient) => queryClient.setQueryData(wifiClientQuery.queryKey, savedWifiClient)}
      >
        Enregistré. Le point d'accès peut redémarrer : il faudra peut-être vous y reconnecter.
      </NetworkForm>
    </Card>
  )
}

function WifiClientState() {
  const { data: status } = useQuery({ ...statusQuery, refetchInterval: 3_000 })
  switch (status?.wifiClient.state) {
    case 'connected':
      return (
        <Message style="success">
          Connecté.{status.wifiClient.address && ` Le site est aussi sur http://${status.wifiClient.address}.`}
        </Message>
      )
    case 'wrong_password':
      return <Message>Le mot de passe est refusé par ce réseau.</Message>
    case 'connecting':
      return (
        <p className="flex items-center gap-2.5 text-muted">
          <Spinner /> Recherche du réseau…
        </p>
      )
    default:
      return null
  }
}

interface NetworkFormProps {
  network: Network
  switchLabel: string
  isOtherEnabled: boolean
  save: (change: NetworkChange) => Promise<Network>
  onSave: (network: Network) => void
  // What is said once it's saved
  children: ReactNode
}

function NetworkForm({ network, switchLabel, isOtherEnabled, save, onSave, children }: NetworkFormProps) {
  const [enabled, setEnabled] = useState(network.enabled)
  const [name, setName] = useState(network.name)
  const [password, setPassword] = useState('')
  const mutation = useMutation({
    mutationFn: () => save({ enabled, name, password: password || undefined }),
    onSuccess: (savedNetwork) => {
      setPassword('')
      onSave(savedNetwork)
    },
  })

  return (
    <form onSubmit={submit(mutation.mutate)} className="space-y-5">
      <Switch label={switchLabel} value={enabled} onChange={setEnabled} />
      {enabled && (
        <>
          <Field label="Nom du réseau">
            <Input required maxLength={32} value={name} onChange={(event) => setName(event.target.value)} />
          </Field>
          <Field
            label="Mot de passe"
            help={network.hasPassword ? 'Laissez vide pour ne pas le changer.' : 'Au moins 8 caractères, sans accent.'}
          >
            <Input
              required={!network.hasPassword}
              minLength={8}
              maxLength={63}
              autoComplete="off"
              value={password}
              onChange={(event) => setPassword(event.target.value)}
            />
          </Field>
        </>
      )}
      {!enabled && !isOtherEnabled && (
        <Message>Sans point d'accès ni Wi-Fi, ce site n'est plus accessible depuis un téléphone.</Message>
      )}
      <Message>{mutation.error?.message}</Message>
      <Message style="success">{mutation.isSuccess && children}</Message>
      <Button type="submit" isBusy={mutation.isPending}>
        Enregistrer
      </Button>
    </form>
  )
}

function PowerOff() {
  const powerOff = useMutation({ mutationFn: client.powerOff })
  const [isConfirming, setIsConfirming] = useState(false)

  function confirm() {
    setIsConfirming(false)
    powerOff.mutate()
  }

  return (
    <Card Icon={Power} title="Extinction">
      <p className="text-muted">Jean-Loup redémarrera tout seul pour la prochaine photo du time-lapse.</p>
      <Message>{powerOff.error?.message}</Message>
      {powerOff.isSuccess ? (
        <Message style="success">Jean-Loup s'éteint. À bientôt !</Message>
      ) : (
        <Button style="danger" onClick={() => setIsConfirming(true)} isBusy={powerOff.isPending}>
          Éteindre
        </Button>
      )}
      {isConfirming && (
        <Dialog
          label="Éteindre Jean-Loup ?"
          onClose={() => setIsConfirming(false)}
          className="m-auto w-[calc(100%-2rem)] max-w-sm rounded-3xl bg-surface p-6 text-ink"
        >
          <h2 className="text-xl">Éteindre Jean-Loup ?</h2>
          <p className="mt-2 mb-6 text-muted">Le site ne sera plus accessible jusqu'à son redémarrage.</p>
          <div className="flex flex-col-reverse gap-2 sm:flex-row sm:justify-end">
            <Button style="secondary" onClick={() => setIsConfirming(false)}>
              Annuler
            </Button>
            <Button style="danger" onClick={confirm}>
              Oui, éteindre
            </Button>
          </div>
        </Dialog>
      )}
    </Card>
  )
}

function submit(action: () => void) {
  return (event: SubmitEvent) => {
    event.preventDefault()
    action()
  }
}
