import { ChevronLeft, ChevronRight, Download, type LucideIcon, X } from 'lucide-react'
import { type KeyboardEvent, type TouchEvent, useRef } from 'react'

import type { Picture } from '../client'
import { formatDayAndTime } from '../dates'
import Dialog from './Dialog'

// In pixels: a shorter move is a tap
const SWIPE_DISTANCE = 50

export interface PictureViewerProps {
  pictures: Picture[]
  picture: Picture
  onChange: (picture: Picture) => void
  onClose: () => void
}

// One picture on the whole screen. The arrows and the swipes show the ones which are next to it
export default function PictureViewer({ pictures, picture, onChange, onClose }: PictureViewerProps) {
  const touchStart = useRef<number | null>(null)
  const index = pictures.findIndex(({ id }) => id === picture.id)

  function show(newIndex: number) {
    const newPicture = pictures[newIndex]
    if (newPicture) {
      onChange(newPicture)
    }
  }

  function onKeyDown(event: KeyboardEvent) {
    if (event.key === 'ArrowLeft') {
      show(index - 1)
    } else if (event.key === 'ArrowRight') {
      show(index + 1)
    }
  }

  function onTouchStart(event: TouchEvent) {
    // With two fingers, it's a zoom
    touchStart.current = event.touches.length === 1 ? (event.touches[0]?.clientX ?? null) : null
  }

  function onTouchEnd(event: TouchEvent) {
    const end = event.changedTouches[0]?.clientX
    if (touchStart.current === null || end === undefined) {
      return
    }
    const distance = end - touchStart.current
    touchStart.current = null
    if (Math.abs(distance) > SWIPE_DISTANCE) {
      show(distance > 0 ? index - 1 : index + 1)
    }
  }

  return (
    <Dialog
      label="Photo en grand"
      onClose={onClose}
      onKeyDown={onKeyDown}
      className="fixed inset-0 m-0 size-full max-h-none max-w-none bg-black text-white"
    >
      <div className="flex h-full flex-col" onTouchStart={onTouchStart} onTouchEnd={onTouchEnd}>
        <div className="flex items-center gap-1 px-4 py-3">
          {/* The first one, because the browser gives it the focus */}
          <RoundButton Icon={X} label="Fermer" onClick={onClose} />
          <p className="flex-1 text-center font-semibold first-letter:uppercase">{formatDayAndTime(picture.takenAt)}</p>
          <a href={picture.url} download aria-label="Télécharger" className="rounded-full p-2.5 hover:bg-white/15">
            <Download className="size-6" aria-hidden="true" />
          </a>
        </div>
        <img
          key={picture.id}
          src={picture.url}
          alt={`La plante, ${formatDayAndTime(picture.takenAt)}`}
          className="min-h-0 flex-1 animate-appear object-contain"
        />
        <div className="flex items-center justify-center gap-6 py-3 tabular-nums">
          <RoundButton
            Icon={ChevronLeft}
            label="Photo précédente"
            onClick={() => show(index - 1)}
            isDisabled={index === 0}
          />
          <span className="text-sm text-white/70">
            {index + 1} / {pictures.length}
          </span>
          <RoundButton
            Icon={ChevronRight}
            label="Photo suivante"
            onClick={() => show(index + 1)}
            isDisabled={index === pictures.length - 1}
          />
        </div>
      </div>
    </Dialog>
  )
}

interface RoundButtonProps {
  Icon: LucideIcon
  label: string
  onClick: () => void
  isDisabled?: boolean
}

function RoundButton({ Icon, label, onClick, isDisabled = false }: RoundButtonProps) {
  return (
    <button
      type="button"
      aria-label={label}
      onClick={onClick}
      // Really disabled, it would lose the focus, and the arrows of the keyboard with it
      aria-disabled={isDisabled}
      className="cursor-pointer rounded-full p-2.5 transition hover:bg-white/15 aria-disabled:cursor-default aria-disabled:opacity-30"
    >
      <Icon className="size-6" aria-hidden="true" />
    </button>
  )
}
