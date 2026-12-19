import { useEffect, useEffectEvent, useState } from 'react'

type Result<T> = { data?: T; error?: unknown }
type State<T> = { key?: string; data?: T; failed: boolean }

// Runs an API call whenever key changes; enough for read-only screens without a cache library.
// key names the request, e.g. its address with parameters.
export function useApi<T>(key: string, call: () => Promise<Result<T>>) {
  const [state, setState] = useState<State<T>>({ failed: false })
  const run = useEffectEvent(call) // the latest call, without restarting the effect

  useEffect(() => {
    let current = true
    run().then(({ data, error }) => {
      if (current) setState({ key, data, failed: Boolean(error) })
    })
    return () => {
      current = false // a newer request replaced this one
    }
  }, [key])

  const loading = state.key !== key
  return { data: loading ? undefined : state.data, failed: !loading && state.failed, loading }
}
