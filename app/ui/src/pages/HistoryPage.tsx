import { useInfiniteQuery, useQuery } from '@tanstack/react-query'
import {
  Camera,
  CameraOff,
  ChevronDown,
  CircleArrowUp,
  Clapperboard,
  FileCog,
  Film,
  type LucideIcon,
  Power,
  PowerOff,
  Smartphone,
  SquareTerminal,
  TriangleAlert,
  Wifi,
} from 'lucide-react'
import { useState } from 'react'

import type { EventKind, MachineEvent, Picture } from '../client'
import Button from '../components/Button'
import EmptyPage from '../components/EmptyPage'
import Message from '../components/Message'
import PictureViewer from '../components/PictureViewer'
import Spinner from '../components/Spinner'
import { formatDay, formatDayAndTime, formatTime } from '../dates'
import { describeEvent, describeSource, groupByVisit, isFailure, type Visit } from '../events'
import { eventsQuery, picturesQuery } from '../queries'

const ICONS: Record<EventKind, LucideIcon> = {
  powered_on: Power,
  powered_off: PowerOff,
  stopped_unexpectedly: TriangleAlert,
  picture_taken: Camera,
  picture_failed: CameraOff,
  time_lapse_started: Clapperboard,
  time_lapse_changed: Clapperboard,
  time_lapse_stopped: Clapperboard,
  wifi_hotspot_changed: Wifi,
  wifi_client_changed: Wifi,
  device_connected: Smartphone,
  device_disconnected: Smartphone,
  ssh_connected: SquareTerminal,
  ssh_disconnected: SquareTerminal,
  settings_imported: FileCog,
  video_made: Film,
  system_upgraded: CircleArrowUp,
  upgrade_cancelled: TriangleAlert,
  pisugar_failed: TriangleAlert,
  firmware_updated: CircleArrowUp,
  firmware_failed: TriangleAlert,
}

export default function HistoryPage() {
  const { data, error, hasNextPage, fetchNextPage, isFetchingNextPage } = useInfiniteQuery(eventsQuery)
  const { data: pictures = [] } = useQuery(picturesQuery)
  const [openPicture, setOpenPicture] = useState<Picture | null>(null)

  if (!data) {
    return error ? <Message>{error.message}</Message> : <Spinner />
  }
  const visits = groupByVisit(data.pages.flat())
  if (visits.length === 0) {
    return <EmptyPage>Ce que fait Jean-Loup apparaîtra ici.</EmptyPage>
  }
  const visitsByDay = Map.groupBy(visits, ({ main }) => formatDay(main.happenedAt))
  const picturesById = new Map(pictures.map((picture) => [picture.id, picture]))
  return (
    <div className="space-y-8">
      <Message>{error?.message}</Message>
      {[...visitsByDay].map(([day, visitsOfDay]) => (
        <section key={day}>
          <h2 className="mb-3 text-xl first-letter:uppercase">{day}</h2>
          <ol className="divide-y divide-line rounded-3xl bg-surface px-4 ring-1 ring-line sm:px-6">
            {visitsOfDay.map((visit) => (
              <li key={visit.events.at(-1)?.id} className="py-3">
                <VisitLine
                  visit={visit}
                  picture={picturesById.get(visit.main.pictureId ?? '')}
                  onOpenPicture={setOpenPicture}
                />
              </li>
            ))}
          </ol>
        </section>
      ))}
      {hasNextPage && (
        <Button style="secondary" onClick={() => fetchNextPage()} isBusy={isFetchingNextPage}>
          Voir ce qui précède
        </Button>
      )}
      {openPicture && (
        <PictureViewer
          pictures={pictures.toReversed()}
          picture={openPicture}
          onChange={setOpenPicture}
          onClose={() => setOpenPicture(null)}
        />
      )}
    </div>
  )
}

interface VisitLineProps {
  visit: Visit
  picture: Picture | undefined
  onOpenPicture: (picture: Picture) => void
}

function VisitLine({ visit: { main, events }, picture, onOpenPicture }: VisitLineProps) {
  const thumbnail = picture && (
    <button type="button" onClick={() => onOpenPicture(picture)} className="shrink-0 cursor-pointer">
      <img
        src={picture.thumbnailUrl}
        alt={`La plante, ${formatDayAndTime(picture.takenAt)}`}
        loading="lazy"
        className="h-12 w-16 rounded-xl bg-sunken object-cover transition hover:brightness-110"
      />
    </button>
  )
  if (events.length === 1) {
    return (
      <div className="flex items-center gap-3">
        <EventLine event={main} />
        {thumbnail}
      </div>
    )
  }
  return (
    // The button of the picture can't be in the summary, which is already a button
    <div className="flex items-start gap-3">
      <details className="group min-w-0 flex-1">
        <summary className="flex min-h-12 cursor-pointer list-none items-center gap-2 rounded-xl [&::-webkit-details-marker]:hidden">
          <EventLine event={main} />
          <ChevronDown
            className="size-4 shrink-0 text-muted transition-transform group-open:rotate-180"
            aria-hidden="true"
          />
        </summary>
        <ol className="mt-2 space-y-2 border-line border-l-2 pl-4 text-sm">
          {events.map((event) => (
            <li key={event.id}>
              <EventLine event={event} />
            </li>
          ))}
        </ol>
      </details>
      {thumbnail}
    </div>
  )
}

function EventLine({ event }: { event: MachineEvent }) {
  const Icon = ICONS[event.kind]
  const source = describeSource(event)
  return (
    <div className="flex min-w-0 flex-1 items-center gap-3">
      <time dateTime={event.happenedAt} className="shrink-0 text-muted tabular-nums">
        {formatTime(event.happenedAt)}
      </time>
      <Icon className={`size-5 shrink-0 ${isFailure(event) ? 'text-alert' : 'text-leaf'}`} aria-hidden="true" />
      <p className="wrap-anywhere min-w-0">
        <span className={isFailure(event) ? 'text-alert' : ''}>{describeEvent(event)}</span>
        {source && <span className="text-muted text-sm"> {source}</span>}
      </p>
    </div>
  )
}
