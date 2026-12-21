import { useEffect } from 'react'
import { useLocation, useNavigate, useSearchParams } from 'react-router'

import { api } from '@/api/client'
import { useApi } from '@/api/use-api'
import { BackLink } from '@/components/back-link'
import { CategoryTiles } from '@/components/category-tiles'
import { RecipeCard } from '@/components/recipe-card'
import { Badge } from '@/components/ui/badge'
import { cn } from '@/lib/utils'

export function RecipeList() {
  const [params, setParams] = useSearchParams()
  const occasion = params.get('occasion')
  const tag = params.get('tag')
  const ingredient = params.get('ingredient')
  const phrase = params.get('q') ?? ''

  // filters go to the API; the title search runs here until the API has one (d-wyszukiwarka-przepisow)
  const recipes = useApi(`recipes?${occasion}&${tag}&${ingredient}`, () =>
    api.GET('/api/v1/recipes', { params: { query: { occasion, tag, ingredient } } }),
  )
  const occasions = useApi('occasions', () => api.GET('/api/v1/occasions'))
  const tags = useApi('tags', () => api.GET('/api/v1/tags'))
  const ingredients = useApi('ingredients', () => api.GET('/api/v1/ingredients'))

  const shown = (recipes.data ?? []).filter((recipe) => simplify(recipe.title).includes(simplify(phrase)))

  const location = useLocation()
  const occasionName = occasions.data?.find((item) => item.slug === occasion)?.name ?? ''
  const back = { path: location.pathname + location.search, label: occasion ? occasionName : 'Wszystkie przepisy' }

  // back from a recipe: the same place on the list once the recipes are loaded
  // once: the position is then removed from history, so a reload starts at the top
  const navigate = useNavigate()
  const scroll = (location.state as { scroll?: number } | null)?.scroll
  useEffect(() => {
    if (recipes.loading || !scroll) return
    window.scrollTo(0, scroll)
    navigate(location.pathname + location.search, { replace: true, state: null })
  }, [recipes.loading, scroll, navigate, location.pathname, location.search])

  function setFilter(name: string, value: string | null) {
    const next = new URLSearchParams(params)
    if (value) next.set(name, value)
    else next.delete(name)
    setParams(next)
  }

  return (
    <div className="space-y-6 pt-4">
      {occasion ? (
        // an occasion picked: only its recipes, the tiles and filters step aside
        <section className="space-y-3">
          <BackLink back={{ path: '/', label: 'Wszystkie przepisy' }} />
          <h1 className="font-heading text-2xl font-semibold sm:text-3xl">{occasionName}</h1>
        </section>
      ) : (
      <section className="space-y-4">
          <h1 className="font-heading text-2xl font-semibold sm:text-3xl">Wybierz smakowity przepis</h1>
          <CategoryTiles occasions={occasions.data ?? []} active={null} onPick={(value) => setFilter('occasion', value)} />
          <div className="flex flex-wrap items-center gap-2">
            {tags.data?.map((item) => (
              <Chip key={item.id} active={tag === item.name} onClick={() => setFilter('tag', tag === item.name ? null : item.name)}>
                #{item.name}
              </Chip>
            ))}
            <select
              className="h-8 rounded-full border bg-background px-3 text-sm"
              value={ingredient ?? ''}
              onChange={(event) => setFilter('ingredient', event.target.value || null)}
              aria-label="Składnik"
            >
              <option value="">Składnik: dowolny</option>
              {ingredients.data?.map((item) => (
                <option key={item.id} value={item.name}>
                  {item.name}
                </option>
              ))}
            </select>
          </div>
        </section>
      )}

      {recipes.failed && <p className="text-destructive">Nie udało się pobrać przepisów.</p>}
      {!recipes.loading && !recipes.failed && (
        <p className="text-sm text-muted-foreground">{countLabel(shown.length)}</p>
      )}

      <div className="grid gap-x-6 gap-y-6 sm:grid-cols-2 lg:grid-cols-3">
        {shown.map((recipe) => (
          <RecipeCard key={recipe.slug} recipe={recipe} back={back} />
        ))}
      </div>
    </div>
  )
}

function Chip({ active, onClick, children }: { active: boolean; onClick: () => void; children: React.ReactNode }) {
  return (
    <Badge asChild variant={active ? 'default' : 'outline'} className={cn('h-8 cursor-pointer px-3 text-sm')}>
      <button type="button" onClick={onClick}>
        {children}
      </button>
    </Badge>
  )
}

// "zurek" finds "Żurek": lower case without Polish diacritics
function simplify(text: string) {
  return text.toLowerCase().replaceAll('ł', 'l').normalize('NFD').replace(/\p{Diacritic}/gu, '')
}

// 1 przepis, 2–4 przepisy, 5 przepisów, 22 przepisy
function countLabel(count: number) {
  const tens = count % 100
  const ones = count % 10
  if (count === 1) return '1 przepis'
  if (ones >= 2 && ones <= 4 && (tens < 12 || tens > 14)) return `${count} przepisy`
  return `${count} przepisów`
}
