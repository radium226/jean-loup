import { type FormEvent, useState } from 'react'

import { useAction, useResource } from '../actions'
import { client, type Hotspot, type TimeLapse } from '../client'
import Button from '../components/Button'
import Card from '../components/Card'
import { Field, Input, Switch } from '../components/Fields'
import Message from '../components/Message'
import Spinner from '../components/Spinner'
import { formatDateAndTime, fromLocalInput, toLocalInput } from '../dates'

const UNITS = [
  { name: 'jours', minutes: 24 * 60 },
  { name: 'heures', minutes: 60 },
  { name: 'minutes', minutes: 1 },
]

export default function SettingsPage() {
  const timeLapse = useResource(client.getTimeLapse)
  const hotspot = useResource(client.getHotspot)
  return (
    <div className="space-y-5">
      <Message>{timeLapse.error ?? hotspot.error}</Message>
      {timeLapse.value ? <TimeLapseForm timeLapse={timeLapse.value} onSave={timeLapse.setValue} /> : <Spinner />}
      {hotspot.value && <HotspotForm hotspot={hotspot.value} onSave={hotspot.setValue} />}
      <PowerOff />
    </div>
  )
}

function TimeLapseForm({ timeLapse, onSave }: { timeLapse: TimeLapse; onSave: (timeLapse: TimeLapse) => void }) {
  const initialUnit = UNITS.find(({ minutes }) => timeLapse.intervalInMinutes % minutes === 0)!
  const [enabled, setEnabled] = useState(timeLapse.enabled)
  const [unit, setUnit] = useState(initialUnit)
  const [interval, setInterval] = useState(String(timeLapse.intervalInMinutes / initialUnit.minutes))
  const [firstPictureAt, setFirstPictureAt] = useState(toLocalInput(timeLapse.nextPictureAt))
  const [isSaved, setIsSaved] = useState(false)

  const save = useAction(async () => {
    setIsSaved(false)
    const savedTimeLapse = await client.setTimeLapse(enabled, Math.round(Number(interval) * unit.minutes), fromLocalInput(firstPictureAt))
    setFirstPictureAt(toLocalInput(savedTimeLapse.nextPictureAt))
    onSave(savedTimeLapse)
    setIsSaved(true)
  })

  return (
    <Card title="Time-lapse">
      <form onSubmit={submit(save.run)} className="space-y-5">
        <Switch label="Prendre des photos régulièrement" value={enabled} onChange={setEnabled} />
        {enabled && (
          <>
            <Field label="Une photo toutes les">
              <span className="flex gap-2">
                <Input type="number" min={1} required value={interval} onChange={(event) => setInterval(event.target.value)} className="w-24" />
                <select
                  aria-label="Unité"
                  value={unit.name}
                  onChange={(event) => setUnit(UNITS.find(({ name }) => name === event.target.value)!)}
                  className="flex-1 rounded-lg bg-stone-50 px-3 py-2.5 ring-1 ring-stone-300"
                >
                  {UNITS.map(({ name }) => (
                    <option key={name}>{name}</option>
                  ))}
                </select>
              </span>
            </Field>
            <Field label="Prochaine photo" help="Si ce champ est vide, elle sera prise après un intervalle.">
              <Input type="datetime-local" value={firstPictureAt} onChange={(event) => setFirstPictureAt(event.target.value)} />
            </Field>
          </>
        )}
        <Message>{save.error}</Message>
        <Message style="success">
          {isSaved && (timeLapse.nextPictureAt ? `Prochaine photo le ${formatDateAndTime(timeLapse.nextPictureAt)}.` : 'Le time-lapse est arrêté.')}
        </Message>
        <Button type="submit" isBusy={save.isRunning}>
          Enregistrer
        </Button>
      </form>
    </Card>
  )
}

function HotspotForm({ hotspot, onSave }: { hotspot: Hotspot; onSave: (hotspot: Hotspot) => void }) {
  const [{ enabled, name, password }, setHotspot] = useState(hotspot)
  const [isSaved, setIsSaved] = useState(false)

  const save = useAction(async () => {
    setIsSaved(false)
    onSave(await client.setHotspot({ enabled, name, password }))
    setIsSaved(true)
  })

  return (
    <Card title="Wi-Fi de Jean-Loup">
      <form onSubmit={submit(save.run)} className="space-y-5">
        <Switch
          label="Créer un réseau Wi-Fi"
          value={enabled}
          onChange={(enabled) => setHotspot({ enabled, name, password })}
        />
        {enabled && (
          <>
            <Field label="Nom du réseau">
              <Input required maxLength={32} value={name} onChange={(event) => setHotspot({ enabled, name: event.target.value, password })} />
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
        <Message>{save.error}</Message>
        <Message style="success">{isSaved && 'Enregistré. Le Wi-Fi redémarre : il faudra peut-être vous y reconnecter.'}</Message>
        <Button type="submit" isBusy={save.isRunning}>
          Enregistrer
        </Button>
      </form>
    </Card>
  )
}

function PowerOff() {
  const [isOff, setIsOff] = useState(false)
  const powerOff = useAction(async () => {
    if (window.confirm('Éteindre Jean-Loup ? Il redémarrera tout seul pour la prochaine photo du time-lapse.')) {
      await client.powerOff()
      setIsOff(true)
    }
  })
  return (
    <Card title="Extinction">
      <Message>{powerOff.error}</Message>
      {isOff ? (
        <Message style="success">Jean-Loup s'éteint. À bientôt !</Message>
      ) : (
        <Button style="danger" onClick={powerOff.run} isBusy={powerOff.isRunning}>
          Éteindre
        </Button>
      )}
    </Card>
  )
}

function submit(action: () => void) {
  return (event: FormEvent) => {
    event.preventDefault()
    action()
  }
}
