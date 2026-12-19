import {
  Cake,
  Coffee,
  CupSoda,
  Egg,
  Moon,
  Popcorn,
  Soup,
  TreePine,
  Warehouse,
  type LucideIcon,
} from 'lucide-react'

import { cn } from '@/lib/utils'

// MOCK-UP: occasions come from the API; the meal categories do not exist yet (they will be tags).
// Icons stand in for the graphics; the circles take the two colours of the logo in turn.
type Tile = { key: string; name: string; icon: LucideIcon; tone: string; occasion?: string }

const GREEN = 'bg-primary/10 text-primary'
const TERRACOTTA = 'bg-terracotta/15 text-terracotta-text'

const TILES: Tile[] = [
  { key: 'wigilia', name: 'Wigilia', icon: TreePine, tone: GREEN, occasion: 'wigilia' },
  { key: 'wielkanoc', name: 'Wielkanoc', icon: Egg, tone: TERRACOTTA, occasion: 'wielkanoc' },
  { key: 'sniadanie', name: 'Śniadanie', icon: Coffee, tone: GREEN },
  { key: 'obiad', name: 'Obiad', icon: Soup, tone: TERRACOTTA },
  { key: 'kolacja', name: 'Kolacja', icon: Moon, tone: GREEN },
  { key: 'przekaski', name: 'Przekąski', icon: Popcorn, tone: TERRACOTTA },
  { key: 'desery', name: 'Desery', icon: Cake, tone: GREEN },
  { key: 'napoje', name: 'Napoje', icon: CupSoda, tone: TERRACOTTA },
  { key: 'przetwory', name: 'Przetwory', icon: Warehouse, tone: GREEN },
]

type Props = { active: string | null; onPick: (occasion: string | null) => void }

// one row of circles scrolled sideways, so the recipes stay on the first screen of a phone
export function CategoryTiles({ active, onPick }: Props) {
  return (
    <div className="-mx-4 flex snap-x scroll-px-4 gap-3 overflow-x-auto px-4 py-2 sm:mx-0 sm:scroll-px-2 sm:px-2">
      {TILES.map((tile) => {
        const Icon = tile.icon
        const selected = tile.occasion !== undefined && tile.occasion === active
        return (
          <button
            key={tile.key}
            type="button"
            title={tile.occasion ? undefined : 'Makieta: kategoria jeszcze nie istnieje'}
            onClick={() => tile.occasion && onPick(selected ? null : tile.occasion)}
            className="group flex w-20 shrink-0 snap-start flex-col items-center gap-2 text-center"
          >
            <span
              className={cn(
                'flex size-20 items-center justify-center rounded-full transition-transform group-hover:scale-105',
                tile.tone,
                selected && 'ring-4 ring-primary ring-offset-2',
              )}
            >
              <Icon className="size-1/3" strokeWidth={1.5} />
            </span>
            <span className={cn('text-sm leading-tight', selected && 'font-semibold text-primary')}>{tile.name}</span>
          </button>
        )
      })}
    </div>
  )
}
