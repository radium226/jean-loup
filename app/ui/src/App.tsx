import { useSyncExternalStore } from 'react'

import StatusBar from './components/StatusBar'
import CameraPage from './pages/CameraPage'
import GalleryPage from './pages/GalleryPage'
import SettingsPage from './pages/SettingsPage'
import VideoPage from './pages/VideoPage'

const HOME_PAGE = { hash: '#camera', emoji: '📸', title: 'Appareil photo', Page: CameraPage }
const PAGES = [
  HOME_PAGE,
  { hash: '#gallery', emoji: '🎞️', title: 'Galerie', Page: GalleryPage },
  { hash: '#video', emoji: '🎬', title: 'Time-lapse', Page: VideoPage },
  { hash: '#settings', emoji: '⚙️', title: 'Réglages', Page: SettingsPage },
]

export default function App() {
  const hash = useHash()
  const currentPage = PAGES.find((page) => page.hash === hash) ?? HOME_PAGE
  return (
    <div className="mx-auto min-h-dvh max-w-5xl pb-20 sm:pb-8">
      <header className="flex items-center justify-between bg-green-900 px-4 py-3 text-white sm:mt-4 sm:rounded-2xl sm:px-6">
        <span className="text-lg font-semibold">🪴 Jean-Loup</span>
        <StatusBar />
      </header>
      <div className="sm:flex sm:gap-6 sm:pt-6">
        {/* At the bottom of the phones, on the side of the other screens */}
        <nav className="fixed inset-x-0 bottom-0 z-10 border-t border-stone-200 bg-white sm:static sm:w-52 sm:shrink-0 sm:border-0 sm:bg-transparent">
          <ul className="flex sm:flex-col sm:gap-1">
            {PAGES.map((page) => (
              <li key={page.hash} className="flex-1">
                <a
                  href={page.hash}
                  aria-current={page === currentPage ? 'page' : undefined}
                  className="flex flex-col items-center gap-0.5 px-1 py-2 text-xs text-stone-500 aria-[current]:font-semibold aria-[current]:text-green-900 sm:flex-row sm:gap-3 sm:rounded-xl sm:px-4 sm:py-3 sm:text-base sm:hover:bg-stone-200 sm:aria-[current]:bg-green-100"
                >
                  <span className="text-xl">{page.emoji}</span>
                  {page.title}
                </a>
              </li>
            ))}
          </ul>
        </nav>
        <main className="min-w-0 flex-1 p-4 sm:p-0">
          <h1 className="sr-only">{currentPage.title}</h1>
          <currentPage.Page />
        </main>
      </div>
    </div>
  )
}

function useHash(): string {
  return useSyncExternalStore(
    (onChange) => {
      window.addEventListener('hashchange', onChange)
      return () => window.removeEventListener('hashchange', onChange)
    },
    () => window.location.hash,
  )
}
