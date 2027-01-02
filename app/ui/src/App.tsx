import { Camera, Clapperboard, History, Images, SlidersHorizontal, Sprout } from 'lucide-react'
import { useSyncExternalStore } from 'react'

import StatusBar from './components/StatusBar'
import CameraPage from './pages/CameraPage'
import GalleryPage from './pages/GalleryPage'
import HistoryPage from './pages/HistoryPage'
import SettingsPage from './pages/SettingsPage'
import VideoPage from './pages/VideoPage'

const HOME_PAGE = { hash: '#camera', Icon: Camera, title: 'Photo', Page: CameraPage }
const PAGES = [
  HOME_PAGE,
  { hash: '#gallery', Icon: Images, title: 'Galerie', Page: GalleryPage },
  { hash: '#video', Icon: Clapperboard, title: 'Time-lapse', Page: VideoPage },
  { hash: '#history', Icon: History, title: 'Historique', Page: HistoryPage },
  { hash: '#settings', Icon: SlidersHorizontal, title: 'Réglages', Page: SettingsPage },
]

export default function App() {
  const hash = useHash()
  const currentPage = PAGES.find((page) => page.hash === hash) ?? HOME_PAGE
  return (
    <div className="mx-auto min-h-dvh max-w-6xl pb-28 sm:px-6 sm:pb-10">
      <header className="flex items-center justify-between px-5 pt-5 pb-3 sm:px-0 sm:py-7">
        <a href={HOME_PAGE.hash} className="flex items-center gap-2 font-title text-xl font-bold tracking-tight">
          <Sprout className="size-6 text-leaf" aria-hidden="true" />
          Jean-Loup
        </a>
        <StatusBar />
      </header>
      <div className="sm:flex sm:gap-10">
        <Navigation currentHash={currentPage.hash} />
        <main key={currentPage.hash} className="min-w-0 flex-1 animate-appear px-4 pt-2 sm:px-0 sm:pt-0">
          <h1 className="sr-only">{currentPage.title}</h1>
          <currentPage.Page />
        </main>
      </div>
    </div>
  )
}

// At the bottom of the phones, where the thumb is, and on the side of the other screens
function Navigation({ currentHash }: { currentHash: string }) {
  return (
    <nav className="fixed inset-x-0 bottom-0 z-10 border-line border-t bg-surface/90 pb-[env(safe-area-inset-bottom)] backdrop-blur-lg sm:static sm:w-44 sm:shrink-0 sm:border-0 sm:bg-transparent sm:backdrop-blur-none">
      <ul className="flex px-2 py-1.5 sm:sticky sm:top-6 sm:flex-col sm:gap-1 sm:p-0">
        {PAGES.map(({ hash, Icon, title }) => (
          <li key={hash} className="flex-1">
            <a
              href={hash}
              aria-current={hash === currentHash ? 'page' : undefined}
              className="group flex flex-col items-center gap-0.5 text-muted text-xs transition-colors hover:text-ink aria-[current]:font-semibold aria-[current]:text-leaf sm:flex-row sm:gap-3 sm:rounded-full sm:px-4 sm:py-2.5 sm:text-base sm:aria-[current]:bg-leaf-soft"
            >
              <span className="rounded-full px-4 py-1 transition-colors group-aria-[current]:bg-leaf-soft sm:p-0">
                <Icon className="size-5.5 sm:size-5" aria-hidden="true" />
              </span>
              {title}
            </a>
          </li>
        ))}
      </ul>
    </nav>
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
