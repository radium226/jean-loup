import { useQuery } from '@tanstack/react-query'
import type { ReactNode } from 'react'

import { cameraStatusQuery } from '../queries'

const STYLES = {
  connected: { dot: 'bg-leaf', text: 'text-muted' },
  missing: { dot: 'bg-alert', text: 'text-alert' },
  unknown: { dot: 'animate-pulse bg-line', text: 'text-muted' },
}

export default function CameraStatusBadge() {
  const { data: camera, error } = useQuery(cameraStatusQuery)
  if (error) {
    return <Badge style="missing">{error.message}</Badge>
  }
  if (!camera) {
    return <Badge style="unknown">Recherche de l'appareil photo…</Badge>
  }
  return camera.isConnected ? (
    <Badge style="connected">Appareil photo connecté</Badge>
  ) : (
    <Badge style="missing">Aucun appareil photo connecté</Badge>
  )
}

function Badge({ style, children }: { style: keyof typeof STYLES; children: ReactNode }) {
  const { dot, text } = STYLES[style]
  return (
    <p role="status" className={`flex items-center justify-center gap-2 font-medium text-sm ${text}`}>
      <span className={`size-2.5 shrink-0 rounded-full ${dot}`} aria-hidden="true" />
      <span>{children}</span>
    </p>
  )
}
