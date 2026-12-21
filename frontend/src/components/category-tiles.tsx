import {
  Cake,
  Coffee,
  CupSoda,
  Egg,
  Moon,
  Popcorn,
  Soup,
  TreePine,
  UtensilsCrossed,
  Warehouse,
  type LucideIcon,
} from 'lucide-react'

import { cn } from '@/lib/utils'

// Occasions come from the API (name and order); the backend knows nothing of icons.
// The icon sits here under the occasion's slug; a slug without an entry gets FALLBACK_ICON.
// The circles take the two colours of the logo in turn.
const ICONS: Record<string, LucideIcon> = {
  wigilia: TreePine,
  wielkanoc: Egg,
  sniadanie: Coffee,
  obiad: Soup,
  kolacja: Moon,
  przekaski: Popcorn,
  desery: Cake,
  napoje: CupSoda,
  przetwory: Warehouse,
}
const FALLBACK_ICON = UtensilsCrossed

const GREEN = 'bg-primary/10 text-primary'
const TERRACOTTA = 'bg-terracotta/15 text-terracotta-text'

type Props = {
  occasions: { slug: string; name: string }[]
  active: string | null
  onPick: (occasion: string | null) => void
}

// one row of circles scrolled sideways, so the recipes stay on the first screen of a phone
export function CategoryTiles({ occasions, active, onPick }: Props) {
  return (
    <div className="-mx-4 flex snap-x scroll-px-4 gap-3 overflow-x-auto px-4 py-2 sm:mx-0 sm:scroll-px-2 sm:px-2">
      {occasions.map((occasion, index) => {
        const Icon = ICONS[occasion.slug] ?? FALLBACK_ICON
        const selected = occasion.slug === active
        return (
          <button
            key={occasion.slug}
            type="button"
            onClick={() => onPick(selected ? null : occasion.slug)}
            className="group flex w-20 shrink-0 snap-start flex-col items-center gap-2 text-center"
          >
            <span
              className={cn(
                'flex size-20 items-center justify-center rounded-full transition-transform group-hover:scale-105',
                index % 2 === 0 ? GREEN : TERRACOTTA,
                selected && 'ring-4 ring-primary ring-offset-2',
              )}
            >
              <Icon className="size-1/3" strokeWidth={1.5} />
            </span>
            <span className={cn('text-sm leading-tight', selected && 'font-semibold text-primary')}>{occasion.name}</span>
          </button>
        )
      })}
    </div>
  )
}
