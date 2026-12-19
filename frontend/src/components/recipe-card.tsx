import { Clock } from 'lucide-react'
import { Link, useNavigate } from 'react-router'

import { RecipeImage } from '@/components/recipe-image'
import { Badge } from '@/components/ui/badge'
import { type Back, isPlainClick } from '@/lib/back'
import { formatMinutes } from '@/lib/time'
import type { components } from '@/api/schema'

type Recipe = components['schemas']['RecipePublic']

// back: the list this card is on, so the recipe's arrow returns to it
export function RecipeCard({ recipe, back }: { recipe: Recipe; back: Back }) {
  const navigate = useNavigate()
  const to = `/przepisy/${recipe.slug}/`

  return (
    <Link
      to={to}
      onClick={(event) => {
        if (!isPlainClick(event)) return
        event.preventDefault()
        navigate(to, { state: { back: { ...back, scroll: window.scrollY } } })
      }}
      className="group block border-b pb-6 last:border-b-0 sm:last:border-b"
    >
      {/* text below the photo without a frame; a thin line separates recipes (after gordonramsay.com) */}
      <RecipeImage src={recipe.image_url} alt={recipe.image_alt} className="aspect-video w-full rounded-lg" />
      <div className="space-y-2 pt-4">
        <div className="flex flex-wrap gap-1.5 empty:hidden">
          {recipe.time_minutes && (
            <Badge variant="secondary">
              <Clock /> {formatMinutes(recipe.time_minutes)}
            </Badge>
          )}
        </div>
        <h2 className="font-heading text-lg font-semibold leading-snug group-hover:underline">{recipe.title}</h2>
      </div>
    </Link>
  )
}
