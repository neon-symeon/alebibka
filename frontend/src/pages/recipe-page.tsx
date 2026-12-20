import { Check, Clock, Minus, Pencil, Plus, Share2 } from 'lucide-react'
import { useState } from 'react'
import { Link, useLocation, useParams } from 'react-router'

import { api } from '@/api/client'
import type { components } from '@/api/schema'
import { useApi } from '@/api/use-api'
import { RecipeImage } from '@/components/recipe-image'
import { Button } from '@/components/ui/button'
import { Checkbox } from '@/components/ui/checkbox'
import { formatAmount, scaleQuantity } from '@/lib/quantity'
import { formatMinutes } from '@/lib/time'
import { useBack } from '@/lib/back'
import { BackLink } from '@/components/back-link'

export function RecipePage() {
  const { slug = '' } = useParams()
  const recipe = useApi(`recipe/${slug}`, () => api.GET('/api/v1/recipes/{slug}', { params: { path: { slug } } }))

  if (recipe.loading) return <p className="py-16 text-center text-muted-foreground">Wczytuję…</p>
  if (!recipe.data) return <p className="py-16 text-center">Nie znaleziono przepisu.</p>

  // key: a new recipe starts with its own servings and no ticked ingredients
  return <RecipeView key={slug} recipe={recipe.data} />
}

type Recipe = components['schemas']['RecipePublicWithIngredients']

function RecipeView({ recipe }: { recipe: Recipe }) {
  const me = useApi('me', () => api.GET('/api/auth/me'))
  const canEdit = Boolean(me.data && (me.data.is_admin || me.data.id === recipe.user_id))
  const baseServings = recipe.servings ?? 1
  const [servings, setServings] = useState(baseServings)
  const [ticked, setTicked] = useState<Set<number>>(new Set())
  const [copied, setCopied] = useState(false)
  const back = useBack()
  const location = useLocation()
  // a sub-recipe's arrow returns here, and from here on to where this recipe was opened
  const backHere = { path: location.pathname, label: recipe.title, scroll: 0, state: location.state }
  const factor = servings / baseServings
  const steps = (recipe.instructions ?? '').split('\n').map((line) => line.trim()).filter(Boolean)

  function toggle(index: number) {
    const next = new Set(ticked)
    if (next.has(index)) next.delete(index)
    else next.add(index)
    setTicked(next)
  }

  // the phone's share sheet; on a desktop the link goes to the clipboard
  async function share() {
    const url = window.location.href
    if (navigator.share) {
      await navigator.share({ title: recipe.title, url }).catch(() => undefined)
      return
    }
    await navigator.clipboard.writeText(url)
    setCopied(true)
  }

  return (
    <article className="space-y-8 pt-4">
      <BackLink back={back} />

      {/* the title above the photo, as on gordonramsay.com */}
      <div className="space-y-3">
        <h1 className="text-center font-heading text-3xl font-semibold leading-tight">{recipe.title}</h1>
        {recipe.description && <p className="text-center text-muted-foreground">{recipe.description}</p>}
      </div>

      {/* phone: a square across the whole screen width; desktop: 16:9 across the whole page (as on gordonramsay.com) */}
      <header className="-mx-4 space-y-4 sm:mx-0">
        <div className="relative overflow-hidden sm:rounded-2xl">
          <RecipeImage src={recipe.image_url} alt={recipe.image_alt} className="aspect-square w-full md:aspect-video" />
          {/* bottom right of the photo: within reach of the thumb, away from the back arrow */}
          <button
            type="button"
            onClick={share}
            aria-label={copied ? 'Skopiowano link' : 'Udostępnij'}
            className="absolute right-3 bottom-3 flex size-11 items-center justify-center rounded-full bg-white/90 text-foreground shadow-md backdrop-blur transition-transform active:scale-95"
          >
            {copied ? <Check className="size-5 text-terracotta" /> : <Share2 className="size-5" />}
          </button>
        </div>
        {/* occasions always on the left, under the photo */}
        <div className="flex flex-wrap gap-3 px-4 sm:px-0">
          {recipe.occasions.map((occasion) => (
            <Link key={occasion.slug} to={`/?occasion=${occasion.slug}`} className="text-sm font-medium text-terracotta-text hover:underline">
              {occasion.name}
            </Link>
          ))}
        </div>
        {recipe.time_minutes && (
          <div className="px-4 sm:px-0">
            <Tile icon={<Clock />} label="Czas" value={formatMinutes(recipe.time_minutes)} />
          </div>
        )}
      </header>

      <div className="grid gap-8 md:grid-cols-[minmax(0,1fr)_minmax(0,2fr)]">
        <section className="space-y-4">
          <h2 className="pb-8 text-center font-heading md:pb-4 md:text-left text-xl font-semibold">Składniki</h2>
          <div className="flex items-center gap-3 pb-4">
            <Button size="icon" variant="outline" className="rounded-full" aria-label="Mniej porcji"
              disabled={servings <= 1} onClick={() => setServings(servings - 1)}>
              <Minus />
            </Button>
            <span className="w-8 text-center text-lg font-semibold tabular-nums">{servings}</span>
            <Button size="icon" variant="outline" className="rounded-full" aria-label="Więcej porcji"
              onClick={() => setServings(servings + 1)}>
              <Plus />
            </Button>
            <span className="text-sm text-muted-foreground">porcji</span>
          </div>
          <ul className="space-y-1">
            {recipe.ingredients.map((line, index) => (
              <li key={index}>
                <label className="flex cursor-pointer items-start gap-3 rounded-md px-1 py-1.5 hover:bg-muted">
                  <Checkbox className="mt-0.5" checked={ticked.has(index)} onCheckedChange={() => toggle(index)} />
                  <span className={ticked.has(index) ? 'text-muted-foreground line-through' : ''}>
                    {line.quantity !== null && (
                      <strong className="font-semibold">{formatAmount(scaleQuantity(line.quantity, factor), line.unit)} </strong>
                    )}
                    {line.sub_recipe ? (
                      <Link to={`/przepisy/${line.sub_recipe.slug}/`} state={{ back: backHere }} className="text-primary underline underline-offset-2">
                        {line.sub_recipe.title}
                      </Link>
                    ) : (
                      line.ingredient?.name
                    )}
                    {line.note && <span className="text-muted-foreground">, {line.note}</span>}
                  </span>
                </label>
              </li>
            ))}
          </ul>
        </section>

        {/* phone: a line under the ingredients; desktop: a line between the two columns */}
        <section className="space-y-4 border-t pt-8 md:border-t-0 md:border-l md:pt-0 md:pl-8">
          <h2 className="pb-12 text-center font-heading md:pb-4 md:text-left text-xl font-semibold">Przygotowanie</h2>
          {steps.length > 1 ? (
            // big number, thin line, text with air: readable from a step away (after gordonramsay.com)
            <ol className="space-y-8 md:space-y-5">
              {steps.map((step, index) => (
                // phone: number above with a line under it; desktop: "1 | text" in one row
                <li key={index} className="space-y-3 md:flex md:items-start md:gap-4 md:space-y-0">
                  <div className="border-b pb-2 text-center font-heading text-3xl font-semibold text-terracotta md:w-10 md:shrink-0 md:border-r md:border-b-0 md:pr-4 md:pb-0 md:text-right md:text-2xl">
                    {index + 1}
                  </div>
                  <p className="text-lg leading-relaxed md:pt-0.5 md:text-base">{step}</p>
                </li>
              ))}
            </ol>
          ) : (
            <p className="leading-relaxed">{steps[0] ?? 'Brak opisu przygotowania.'}</p>
          )}
        </section>
      </div>

      {/* a bridge from reading to changing: the author and admin only, at the end of the page */}
      {canEdit && (
        <div className="border-t pt-4">
          <Button asChild variant="ghost" className="min-h-11 rounded-full px-4 text-muted-foreground">
            <Link to={`/przepisy/${recipe.slug}/edytuj`}>
              <Pencil /> Edytuj przepis
            </Link>
          </Button>
        </div>
      )}
    </article>
  )
}

function Tile({ icon, label, value }: { icon: React.ReactNode; label: string; value: string }) {
  return (
    <div className="flex items-center gap-2 rounded-lg border px-3 py-2 [&_svg]:size-5 [&_svg]:text-muted-foreground">
      {icon}
      <div className="leading-tight">
        <div className="text-xs text-muted-foreground">{label}</div>
        <div className="font-semibold">{value}</div>
      </div>
    </div>
  )
}
