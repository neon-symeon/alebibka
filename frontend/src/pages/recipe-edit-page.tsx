import { ArrowLeft } from 'lucide-react'
import { useState } from 'react'
import { Link, useParams } from 'react-router'

import { api } from '@/api/client'
import type { components } from '@/api/schema'
import { useApi } from '@/api/use-api'
import { RecipeImage } from '@/components/recipe-image'
import { RecipePhotoEditor } from '@/components/recipe-photo-editor'

type Recipe = components['schemas']['RecipePublicWithIngredients']

export function RecipeEditPage() {
  const { slug = '' } = useParams()
  const recipe = useApi(`recipe/${slug}`, () => api.GET('/api/v1/recipes/{slug}', { params: { path: { slug } } }))
  const me = useApi('me', () => api.GET('/api/auth/me'))

  if (recipe.loading || me.loading) return <p className="py-16 text-center text-muted-foreground">Wczytuję…</p>
  if (!recipe.data) return <p className="py-16 text-center">Nie znaleziono przepisu.</p>
  // the same rule as in the API: the author or an admin
  if (!me.data || !(me.data.is_admin || me.data.id === recipe.data.user_id)) {
    return (
      <p className="py-16 text-center">
        Przepis zmienia tylko jego autor albo admin. <Link to={`/przepisy/${slug}/`} className="underline">Wróć do przepisu</Link>
      </p>
    )
  }
  // key: another recipe starts with its own state
  return <RecipeEditView key={slug} loaded={recipe.data} />
}

function RecipeEditView({ loaded }: { loaded: Recipe }) {
  // the photo editor replaces the recipe with the server's answer
  const [recipe, setRecipe] = useState(loaded)

  return (
    <div className="space-y-6 pt-4">
      <Link
        to={`/przepisy/${recipe.slug}/`}
        className="inline-flex items-center gap-1 text-sm text-muted-foreground hover:text-foreground"
      >
        <ArrowLeft className="size-4" /> Wróć do przepisu
      </Link>
      <h1 className="font-heading text-2xl font-semibold leading-tight">Edytuj: {recipe.title}</h1>

      <section className="space-y-3">
        <h2 className="font-heading text-xl font-semibold">Zdjęcie</h2>
        <RecipeImage src={recipe.image_url} alt={recipe.image_alt} className="aspect-square w-full max-w-xs rounded-2xl" />
        <RecipePhotoEditor recipe={recipe} onChange={setRecipe} />
      </section>
    </div>
  )
}
