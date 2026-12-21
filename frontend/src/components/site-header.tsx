import { Bot, LogOut, Search } from 'lucide-react'
import { Link, useNavigate, useSearchParams } from 'react-router'

import { api } from '@/api/client'
import { useApi } from '@/api/use-api'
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
        <Account />
      </div>
    </header>
  )
}

// Signed in: the first letter of the name and a sign-out button; otherwise "Zaloguj".
// Google brings the browser back to the home page, which asks /me again.
function Account() {
  const me = useApi('me', () => api.GET('/api/auth/me'))

  async function signOut() {
    await api.POST('/api/auth/logout')
    window.location.assign('/') // a fresh start: nothing of the session stays in memory
  }

  if (me.loading) return <div className="size-9 shrink-0" aria-hidden />
  if (!me.data) {
    return (
      <Button asChild variant="outline" className="rounded-full">
        <a href="/api/auth/login">Zaloguj</a>
      </Button>
    )
  }
  return (
    <div className="flex shrink-0 items-center gap-1">
      <span
        title={me.data.name}
        className="flex size-9 items-center justify-center rounded-full bg-primary font-heading font-semibold text-primary-foreground"
      >
        {me.data.name.charAt(0).toUpperCase()}
      </span>
      <Button asChild variant="ghost" className="rounded-full" aria-label="Połącz agenta">
        <Link to="/polacz-agenta">
          <Bot />
        </Link>
      </Button>
      <Button variant="ghost" className="rounded-full" onClick={signOut} aria-label="Wyloguj">
        <LogOut />
        <span className="hidden sm:inline">Wyloguj</span>
      </Button>
    </div>
  )
}
