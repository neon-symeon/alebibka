import { Search } from 'lucide-react'
import { Link, useNavigate, useSearchParams } from 'react-router'

import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'

export function SiteHeader() {
  const [params] = useSearchParams()
  const navigate = useNavigate()

  // the search phrase lives in the address (?q=), so the list filters as you type
  function search(text: string) {
    const next = new URLSearchParams(params)
    if (text) next.set('q', text)
    else next.delete('q')
    navigate({ pathname: '/', search: next.toString() }, { replace: true })
  }

  return (
    <header className="sticky top-0 z-10 border-b bg-background/95 backdrop-blur">
      <div className="mx-auto flex max-w-6xl items-center gap-3 px-4 py-3 sm:px-6">
        <Link to="/" className="flex shrink-0 items-center gap-2 font-heading text-xl font-semibold text-primary">
          <img src="/logo.svg" alt="" className="h-7 w-auto" />
          <span className="hidden sm:inline">aleBibka</span>
        </Link>
        <div className="relative flex-1">
          <Search className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" />
          <Input
            type="search"
            placeholder="Czego szukasz?"
            className="rounded-full pl-9"
            value={params.get('q') ?? ''}
            onChange={(event) => search(event.target.value)}
          />
        </div>
        <Button asChild variant="outline" className="rounded-full">
          <a href="/api/auth/login">Zaloguj</a>
        </Button>
      </div>
    </header>
  )
}
