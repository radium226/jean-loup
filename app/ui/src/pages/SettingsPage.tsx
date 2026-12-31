import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { type SubmitEvent, useState } from 'react'

import { client, type Hotspot, type TimeLapse } from '../client'
import Button from '../components/Button'
import Card from '../components/Card'
import { Field, Input, Switch } from '../components/Fields'
import Message from '../components/Message'
import Spinner from '../components/Spinner'
import { formatDateAndTime, fromLocalInput, toLocalInput } from '../dates'
import { hotspotQuery, timeLapseQuery } from '../queries'

const MINUTES = { name: 'minutes', minutes: 1 }
const UNITS = [{ name: 'jours', minutes: 24 * 60 }, { name: 'heures', minutes: 60 }, MINUTES]

export default function SettingsPage() {
  const timeLapse = useQuery(timeLapseQuery)
  const hotspot = useQuery(hotspotQuery)
  return (
    <div className="space-y-5">
      <Message>{(timeLapse.error ?? hotspot.error)?.message}</Message>
      {timeLapse.isPending && <Spinner />}
      {timeLapse.data && <TimeLapseForm timeLapse={timeLapse.data} />}
      {hotspot.data && <HotspotForm hotspot={hotspot.data} />}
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
    <Card title="Time-lapse">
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
                  className="flex-1 rounded-lg bg-stone-50 px-3 py-2.5 ring-1 ring-stone-300"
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
              ? `Prochaine photo le ${formatDateAndTime(save.data.nextPictureAt)}.`
              : 'Le time-lapse est arrêté.')}
        </Message>
        <Button type="submit" isBusy={save.isPending}>
          Enregistrer
        </Button>
      </form>
    </Card>
  )
}

function HotspotForm({ hotspot }: { hotspot: Hotspot }) {
  const queryClient = useQueryClient()
  const [{ enabled, name, password }, setHotspot] = useState(hotspot)

  const save = useMutation({
    mutationFn: () => client.setHotspot({ enabled, name, password }),
    onSuccess: (savedHotspot) => queryClient.setQueryData(hotspotQuery.queryKey, savedHotspot),
  })

  return (
    <Card title="Wi-Fi de Jean-Loup">
      <form onSubmit={submit(save.mutate)} className="space-y-5">
        <Switch
          label="Créer un réseau Wi-Fi"
          value={enabled}
          onChange={(enabled) => setHotspot({ enabled, name, password })}
        />
        {enabled && (
          <>
            <Field label="Nom du réseau">
              <Input
                required
                maxLength={32}
                value={name}
                onChange={(event) => setHotspot({ enabled, name: event.target.value, password })}
              />
            </Field>
            <Field label="Mot de passe" help="Au moins 8 caractères, sans accent.">
              <Input
                required
                minLength={8}
                maxLength={63}
                autoComplete="off"
                value={password}
                onChange={(event) => setHotspot({ enabled, name, password: event.target.value })}
              />
            </Field>
          </>
        )}
        <Message>{save.error?.message}</Message>
        <Message style="success">
          {save.isSuccess && 'Enregistré. Le Wi-Fi redémarre : il faudra peut-être vous y reconnecter.'}
        </Message>
        <Button type="submit" isBusy={save.isPending}>
          Enregistrer
        </Button>
      </form>
    </Card>
  )
}

function PowerOff() {
  const powerOff = useMutation({ mutationFn: client.powerOff })

  function confirmAndPowerOff() {
    if (window.confirm('Éteindre Jean-Loup ? Il redémarrera tout seul pour la prochaine photo du time-lapse.')) {
      powerOff.mutate()
    }
  }

  return (
    <Card title="Extinction">
      <Message>{powerOff.error?.message}</Message>
      {powerOff.isSuccess ? (
        <Message style="success">Jean-Loup s'éteint. À bientôt !</Message>
      ) : (
        <Button style="danger" onClick={confirmAndPowerOff} isBusy={powerOff.isPending}>
          Éteindre
        </Button>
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
