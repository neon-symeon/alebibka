import { Check, Copy } from 'lucide-react'
import { useEffect, useState } from 'react'
import { useSearchParams } from 'react-router'

import { api } from '@/api/client'
import type { components } from '@/api/schema'
import { useApi } from '@/api/use-api'
import { Button } from '@/components/ui/button'

type AgentRequest = components['schemas']['AgentRequestPublic']

// /polacz-agenta?request=<secret>: the consent screen an agent's /authorize sends the browser to.
// Without ?request= the same address shows how to connect an agent (docs: oauth-dla-agentow).
export function ConnectAgentPage() {
  const [params] = useSearchParams()
  const secret = params.get('request')
  return secret ? <Consent secret={secret} /> : <Instructions />
}

type Load = { state: 'loading' } | { state: 'gone' } | { state: 'ready'; request: AgentRequest }

function Consent({ secret }: { secret: string }) {
  const me = useApi('me', () => api.GET('/api/auth/me'))
  const [load, setLoad] = useState<Load>({ state: 'loading' })
  const [answered, setAnswered] = useState(false)
  const [failed, setFailed] = useState(false)

  useEffect(() => {
    let current = true
    api.GET('/api/auth/agent-requests/{secret}', { params: { path: { secret } } }).then(({ data, response }) => {
      if (!current) return
      if (response.status === 401) {
        // not signed in: straight to Google, and Google brings the browser back here
        const back = window.location.pathname + window.location.search
        window.location.assign('/api/auth/login?next=' + encodeURIComponent(back))
      } else if (data) setLoad({ state: 'ready', request: data })
      else setLoad({ state: 'gone' })
    })
    return () => {
      current = false
    }
  }, [secret])

  async function answer(choice: 'approve' | 'deny') {
    setFailed(false)
    const path = `/api/auth/agent-requests/{secret}/${choice}` as const
    const { data } = await api.POST(path, { params: { path: { secret } } })
    if (!data) return setFailed(true)
    setAnswered(true)
    window.location.assign(data.redirect_url) // back to the agent, with the code or the refusal
  }

  if (load.state === 'loading') return <p className="py-16 text-center text-muted-foreground">Wczytuję…</p>
  if (load.state === 'gone') {
    return (
      <p className="py-16 text-center">
        Prośba wygasła albo została już użyta. Wróć do agenta i uruchom /mcp ponownie.
      </p>
    )
  }
  if (answered) return <p className="py-16 text-center">Gotowe. Możesz zamknąć tę kartę i wrócić do agenta.</p>

  const { request } = load
  return (
    <div className="mx-auto max-w-md space-y-4 pt-10">
      <h1 className="font-heading text-2xl font-semibold leading-tight">Połącz agenta z aleBibką</h1>
      <p>
        {request.client_name} chce działać w aleBibce jako {me.data?.name ?? 'Ty'}: czytać, dodawać, zmieniać i usuwać
        przepisy. Dostęp wygasa po 90 dniach.
      </p>
      <p className="text-sm text-muted-foreground">Powrót do: {request.redirect_host}</p>
      {failed && <p className="text-sm text-destructive">Nie udało się wysłać odpowiedzi. Spróbuj jeszcze raz.</p>}
      <div className="flex gap-2">
        <Button onClick={() => answer('approve')}>Zezwól</Button>
        <Button variant="outline" onClick={() => answer('deny')}>
          Odmów
        </Button>
      </div>
    </div>
  )
}

// the address agents connect to; fixed, so the page shows the same one wherever it is opened
const MCP_URL = 'https://alebibka.pl/mcp'

function Instructions() {
  const antigravityConfig = JSON.stringify({ mcpServers: { alebibka: { url: MCP_URL } } }, null, 2)
  return (
    <div className="mx-auto max-w-2xl space-y-8 pt-10">
      <h1 className="font-heading text-2xl font-semibold leading-tight">Połącz agenta</h1>
      <section className="space-y-2">
        <h2 className="font-heading text-xl font-semibold">Claude Desktop i claude.ai</h2>
        <CopyLine text={MCP_URL} />
        <p className="text-sm text-muted-foreground">
          Settings &gt; Connectors &gt; Add custom connector, wklej adres, zaloguj się i kliknij Zezwól. W części źródeł
          menu nazywa się Customize &gt; Connectors.
        </p>
      </section>
      <section className="space-y-2">
        <h2 className="font-heading text-xl font-semibold">ChatGPT</h2>
        <CopyLine text={MCP_URL} />
        <p className="text-sm text-muted-foreground">
          Plugins &gt; Add &gt; Add custom MCP server. Wpisz dowolną nazwę i wklej adres, zaznacz I understand and want
          to continue i kliknij Create as a plugin. Zaloguj się i kliknij Zezwól.
        </p>
      </section>
      <section className="space-y-2">
        <h2 className="font-heading text-xl font-semibold">Antigravity Desktop</h2>
        <CopyLine text={antigravityConfig} />
        <p className="text-sm text-muted-foreground">
          Wklej to do pliku ~/.gemini/config/mcp_config.json (jeśli już coś w nim jest, dopisz tylko wpis alebibka w
          mcpServers) i uruchom Antigravity ponownie. Potem wejdź w Plugins, wybierz alebibka i kliknij Connect.
          Zaloguj się: strona aleBibki pokaże kod, który skopiuj i wklej w Antigravity.
        </p>
      </section>
      <section className="space-y-2">
        <h2 className="font-heading text-xl font-semibold">Claude Code</h2>
        <CopyLine text={`claude mcp add --transport http alebibka ${MCP_URL}`} />
        <p className="text-sm text-muted-foreground">Potem w Claude Code wpisz /mcp i wybierz alebibka.</p>
      </section>
    </div>
  )
}

function CopyLine({ text }: { text: string }) {
  const [copied, setCopied] = useState(false)

  async function copy() {
    await navigator.clipboard.writeText(text)
    setCopied(true)
    setTimeout(() => setCopied(false), 2000)
  }

  return (
    <div className="flex items-center gap-2">
      <code className="flex-1 overflow-x-auto rounded-lg bg-muted px-3 py-2 text-sm whitespace-pre">{text}</code>
      <Button variant="outline" onClick={copy}>
        {copied ? <Check /> : <Copy />}
        {copied ? 'Skopiowano' : 'Kopiuj'}
      </Button>
    </div>
  )
}
