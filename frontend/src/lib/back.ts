import { useLocation } from 'react-router'

// Where the arrow on a recipe page leads: the list or recipe the reader came from, with its
// filters, scroll position and its own way back (a sub-recipe returns to its main recipe).
export type Back = { path: string; label: string; scroll?: number; state?: unknown }

const START: Back = { path: '/', label: 'Wszystkie przepisy' }

export function useBack(): Back {
  const state = useLocation().state as { back?: Back } | null
  return state?.back ?? START
}

// a plain click; ctrl, cmd, shift or the middle button keep the browser's own behaviour
export function isPlainClick(event: React.MouseEvent) {
  return event.button === 0 && !event.metaKey && !event.ctrlKey && !event.shiftKey && !event.altKey
}
