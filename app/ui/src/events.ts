// What the history shows, in French

import type { EventKind, MachineEvent } from './client'

// When the alarm has started the machine only for the time-lapse, the whole visit is only one line. It's the same for the
// SSH connections which follow each other, because a script can make many of them
export interface Visit {
  // The most useful one, which gives its title to the line
  main: MachineEvent
  // From the latest to the oldest
  events: MachineEvent[]
}

const FAILURES: EventKind[] = [
  'stopped_unexpectedly',
  'picture_failed',
  'upgrade_cancelled',
  'pisugar_failed',
  'firmware_failed',
]

const REASONS = {
  no_camera: 'aucun appareil photo',
  camera_failed: "l'appareil photo ne répond pas",
  disk_full: 'la carte SD est pleine',
}

const SOURCES = {
  alarm: "par l'alarme",
  somebody: "par quelqu'un",
  time_lapse: 'pour le time-lapse',
  button: 'avec le bouton',
  website: 'depuis le site',
  command: 'avec la commande',
}

export const isFailure = ({ kind }: MachineEvent) => FAILURES.includes(kind)

export function describeEvent(event: MachineEvent): string {
  switch (event.kind) {
    case 'powered_on':
      return 'Allumé'
    case 'powered_off':
      return event.source ? 'Éteint' : 'Éteint ou redémarré'
    case 'stopped_unexpectedly':
      return 'Arrêté brutalement'
    case 'picture_taken':
      return 'Photo prise'
    case 'picture_failed':
      return `La photo a échoué${event.reason ? ` : ${REASONS[event.reason]}` : ''}`
    case 'time_lapse_started':
      return `Time-lapse démarré : ${describeInterval(event.intervalInMinutes)}`
    case 'time_lapse_changed':
      return `Time-lapse modifié : ${describeInterval(event.intervalInMinutes)}`
    case 'time_lapse_stopped':
      return 'Time-lapse arrêté'
    case 'wifi_hotspot_changed':
      return event.enabled ? `Point d'accès Wi-Fi activé : ${event.name}` : "Point d'accès Wi-Fi désactivé"
    case 'wifi_client_changed':
      return event.enabled ? `Connexion Wi-Fi activée : ${event.name}` : 'Connexion Wi-Fi désactivée'
    case 'device_connected':
      return `Appareil connecté au point d'accès : ${event.name}`
    case 'device_disconnected':
      return `Appareil déconnecté du point d'accès : ${event.name}`
    case 'ssh_connected':
      return `Connexion SSH : ${event.name}`
    case 'ssh_disconnected':
      return `Déconnexion SSH : ${event.name}`
    case 'settings_imported':
      return 'Réglages lus sur la carte SD'
    case 'video_made':
      return 'Vidéo créée'
    case 'system_upgraded':
      return 'Système mis à jour'
    case 'upgrade_cancelled':
      return "La mise à jour a échoué : l'ancien système est toujours là"
    case 'pisugar_failed':
      return 'Le PiSugar ne répond pas'
    case 'firmware_updated':
      return 'PiSugar mis à jour'
    case 'firmware_failed':
      return 'La mise à jour du PiSugar a échoué'
  }
}

export function describeSource({ kind, source, address }: MachineEvent): string | undefined {
  if (kind.startsWith('ssh_') && address) {
    return `depuis ${address}`
  }
  // It powers off by itself once there is nothing left to do
  return kind === 'powered_off' && source === 'time_lapse' ? 'tout seul' : source && SOURCES[source]
}

export function groupByVisit(events: MachineEvent[]): Visit[] {
  const visits: Visit[] = []
  let index = 0
  for (let event = events[index]; event; event = events[index]) {
    const visit = findVisitOfAlarm(events, index) ??
      findSshConnections(events, index) ?? { main: event, events: [event] }
    visits.push(visit)
    index += visit.events.length
  }
  return visits
}

// Starts with the power off, which is the latest event. Anything unusual in between has to be visible
function findVisitOfAlarm(events: MachineEvent[], start: number): Visit | undefined {
  if (events[start]?.kind !== 'powered_off' || events[start].source !== 'time_lapse') {
    return undefined
  }
  const end = events.findIndex(({ kind }, index) => index > start && kind === 'powered_on')
  const visit = events.slice(start, end + 1)
  const others = visit.slice(1, -1)
  const isUsual = others.every(({ kind, source }) => kind.startsWith('picture_') && source === 'time_lapse')
  const poweredOn = visit.at(-1)
  return poweredOn?.source === 'alarm' && isUsual ? { main: others[0] ?? poweredOn, events: visit } : undefined
}

function findSshConnections(events: MachineEvent[], start: number): Visit | undefined {
  const isSame = (event: MachineEvent) => event.kind.startsWith('ssh_') && event.address === events[start]?.address
  const end = events.findIndex((event, index) => index >= start && !isSame(event))
  const connections = events.slice(start, end === -1 ? undefined : end)
  const main = connections.find(({ kind }) => kind === 'ssh_connected')
  return main && connections.length > 1 ? { main, events: connections } : undefined
}

function describeInterval(minutes = 0): string {
  const [count, unit] =
    minutes % 1440 === 0 ? [minutes / 1440, 'jour'] : minutes % 60 === 0 ? [minutes / 60, 'heure'] : [minutes, 'minute']
  const every = unit === 'jour' ? 'tous les' : 'toutes les'
  return count === 1 ? `une photo par ${unit}` : `une photo ${every} ${count} ${unit}s`
}
