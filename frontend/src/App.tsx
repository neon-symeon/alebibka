import { useEffect } from 'react'
import { Route, Routes, useLocation } from 'react-router'

import { SiteHeader } from '@/components/site-header'
import { ConnectAgentPage } from '@/pages/connect-agent'
import { RecipeList } from '@/pages/recipe-list'
import { RecipeEditPage } from '@/pages/recipe-edit-page'
import { RecipePage } from '@/pages/recipe-page'

// Pages by address; /przepisy/<slug>/ is also served by FastAPI for Google (docs: seo).
export default function App() {
  const { pathname, search } = useLocation()
  // a new page starts at the top, as in a browser without JavaScript; the list restores its own place
  useEffect(() => {
    window.scrollTo(0, 0)
  }, [pathname, search])

  return (
    <div className="min-h-svh bg-background">
      {/* phone: a recipe page shows the recipe only, the arrow leads back; desktop keeps the header */}
      <div className={pathname.startsWith('/przepisy/') ? 'hidden md:block' : undefined}>
        <SiteHeader />
      </div>
      <main className="mx-auto max-w-6xl px-4 pb-16 sm:px-6">
        <Routes>
          <Route path="/" element={<RecipeList />} />
          <Route path="/przepisy/:slug" element={<RecipePage />} />
          <Route path="/przepisy/:slug/edytuj" element={<RecipeEditPage />} />
          <Route path="/polacz-agenta" element={<ConnectAgentPage />} />
          <Route path="*" element={<p className="py-16 text-center">Nie ma takiej strony.</p>} />
        </Routes>
      </main>
    </div>
  )
}
