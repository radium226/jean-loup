// The API of the machine. The names are the same as in its varlink interface

export interface WifiClientStatus {
  state: 'off' | 'connecting' | 'connected' | 'wrong_password'
  address?: string
}

// Something which is connected to the hotspot. It has no address while it's connecting, and some phones never give their name
export interface Device {
  macAddress: string
  address?: string
  name?: string
}

export interface Status {
  now: string
  batteryPercentage?: number
  freeSpaceInBytes: number
  wifiClient: WifiClientStatus
}

export interface CameraStatus {
  isConnected: boolean
}

export interface Picture {
  id: string
  takenAt: string
  intent: 'time_lapse' | 'ad_hoc'
  url: string
  thumbnailUrl: string
}

export interface TimeLapse {
  enabled: boolean
  intervalInMinutes: number
  nextPictureAt?: string
}

// The one that the machine creates (WifiHotspot), or the one that it joins (WifiClient)
export interface Network {
  enabled: boolean
  name: string
  hasPassword: boolean
}

// Without any password, it doesn't change
export interface NetworkChange {
  enabled: boolean
  name: string
  password?: string
}

export type ServiceName = 'camera' | 'controller' | 'pisugar' | 'website' | 'wifi-client' | 'wifi-hotspot'

export interface LogLine {
  writtenAt: string
  service: ServiceName
  message: string
  // A warning or an error
  isProblem: boolean
}

export type EventKind =
  | 'powered_on'
  | 'powered_off'
  | 'stopped_unexpectedly'
  | 'picture_taken'
  | 'picture_failed'
  | 'time_lapse_started'
  | 'time_lapse_changed'
  | 'time_lapse_stopped'
  | 'wifi_hotspot_changed'
  | 'wifi_client_changed'
  | 'device_connected'
  | 'device_disconnected'
  | 'ssh_connected'
  | 'ssh_disconnected'
  | 'settings_imported'
  | 'video_made'
  | 'system_upgraded'
  | 'upgrade_cancelled'
  | 'pisugar_failed'
  | 'firmware_updated'
  | 'firmware_failed'

// Something which has happened. What its kind doesn't say is in the other fields, when it's known
export interface MachineEvent {
  id: number
  happenedAt: string
  kind: EventKind
  source?: 'alarm' | 'somebody' | 'time_lapse' | 'button' | 'website' | 'command'
  pictureId?: string
  reason?: 'no_camera' | 'camera_failed' | 'disk_full'
  intervalInMinutes?: number
  enabled?: boolean
  name?: string
  address?: string
}

export interface PisugarFirmware {
  // None when an update was interrupted
  installedVersion?: string
  // None when its package isn't installed
  availableVersion?: string
  // The available version is newer, or repairs an update which was interrupted
  hasUpdate: boolean
  isUpdating: boolean
  // In percent
  updateProgress?: number
  // Why the last update has failed, since the machine has started
  failure?: string
}

const MESSAGES: Record<string, string> = {
  CameraFailed: "L'appareil photo ne répond pas.",
  DiskFull: 'La carte SD est pleine : aucune photo ne peut être prise.',
  NoPicture: "Il n'y a pas encore de photo du time-lapse.",
  VideoFailed: "La vidéo n'a pas pu être créée.",
  InvalidTimeLapse: "L'intervalle doit être compris entre 1 minute et 1 an.",
  InvalidName: 'Le nom du réseau doit contenir entre 1 et 32 caractères.',
  InvalidPassword: 'Le mot de passe doit contenir entre 8 et 63 caractères, sans accent.',
  LogsFailed: 'Les journaux ne peuvent pas être lus.',
  PowerOffFailed: "Jean-Loup n'a pas pu s'éteindre.",
  PisugarFailed: 'Le PiSugar ne répond pas.',
  NotRunning: 'Jean-Loup est en train de démarrer. Réessayez dans un instant.',
}

// Why the machine refuses to update the PiSugar
const FIRMWARE_REFUSALS: Record<string, string> = {
  already_installed: 'Le PiSugar a déjà cette version, ou une plus récente.',
  already_updating: 'Le PiSugar est déjà en train de se mettre à jour.',
  battery_too_low: 'La batterie doit être chargée à 50 % au moins.',
  booting: 'Jean-Loup est en train de démarrer. Réessayez dans une minute.',
  not_available: "Aucune version n'est disponible sur Jean-Loup.",
  not_plugged_in: "Branchez d'abord le chargeur sur le PiSugar.",
  powering_off: "Jean-Loup est en train de s'éteindre.",
}

async function call<T>(method: string, path: string, content?: object): Promise<T> {
  let response: Response
  try {
    response = await fetch(`/api/${path}`, {
      method,
      headers: { 'Content-Type': 'application/json' },
      body: method === 'GET' ? undefined : JSON.stringify(content ?? {}),
    })
  } catch {
    throw new Error('Jean-Loup ne répond pas. Êtes-vous toujours connecté à son Wi-Fi ?')
  }
  const result = await response.json()
  if (!response.ok) {
    const message = result.error === 'FirmwareUpdateRefused' ? FIRMWARE_REFUSALS[result.reason] : MESSAGES[result.error]
    throw new Error(message ?? `Erreur inattendue : ${result.reason}`)
  }
  return result
}

export const client = {
  getStatus: () => call<Status>('GET', 'status'),
  getCameraStatus: () => call<CameraStatus>('GET', 'camera'),
  listPictures: () => call<Picture[]>('GET', 'pictures'),
  takePicture: () => call<Picture>('POST', 'pictures'),
  generateVideo: () => call<{ url: string }>('POST', 'video'),
  getTimeLapse: () => call<TimeLapse>('GET', 'time-lapse'),
  setTimeLapse: (enabled: boolean, intervalInMinutes: number, firstPictureAt?: string) =>
    call<TimeLapse>('PUT', 'time-lapse', { enabled, intervalInMinutes, firstPictureAt }),
  getWifiHotspot: () => call<Network>('GET', 'wifi-hotspot'),
  setWifiHotspot: (wifiHotspot: NetworkChange) => call<Network>('PUT', 'wifi-hotspot', wifiHotspot),
  listWifiHotspotDevices: () => call<Device[]>('GET', 'wifi-hotspot/devices'),
  getWifiClient: () => call<Network>('GET', 'wifi-client'),
  setWifiClient: (wifiClient: NetworkChange) => call<Network>('PUT', 'wifi-client', wifiClient),
  // Without any service, the ones of all of them
  getLogs: (service?: ServiceName) => call<LogLine[]>('GET', service ? `logs?service=${service}` : 'logs'),
  getPisugarFirmware: () => call<PisugarFirmware>('GET', 'pisugar-firmware'),
  updatePisugarFirmware: () => call<object>('POST', 'pisugar-firmware/update'),
  // From the latest to the oldest, and only the ones which are before the given one
  listEvents: (before?: number) => call<MachineEvent[]>('GET', before ? `events?before=${before}` : 'events'),
  powerOff: () => call<object>('POST', 'power-off'),
}
