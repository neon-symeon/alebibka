import type { components } from '@/api/schema'

type Recipe = components['schemas']['RecipePublicWithIngredients']

// The server's limit (see zdjecia-przepisow); checked here too, to skip a pointless upload.
export const MAX_PHOTO_BYTES = 10 * 1024 * 1024

export class PhotoError extends Error {}

const PUT_MESSAGES: Record<number, string> = {
  401: 'Zaloguj się ponownie.',
  403: 'Zdjęcie zmienia tylko autor przepisu albo admin.',
  404: 'Nie ma już tego przepisu.',
  413: 'Zdjęcie jest za duże (ponad 10 MB).',
  415: 'To nie jest zdjęcie w obsługiwanym formacie (JPEG, PNG, WebP, AVIF, HEIC).',
  422: 'Opis może mieć najwyżej 255 znaków.',
}

const DELETE_MESSAGES: Record<number, string> = { ...PUT_MESSAGES, 404: 'Ten przepis nie ma zdjęcia.' }

const FALLBACK = 'Nie udało się zapisać zdjęcia. Spróbuj jeszcze raz.'

const photoUrl = (slug: string) => `/api/v1/recipes/${encodeURIComponent(slug)}/image`

// openapi-fetch is not used: its file upload needs a custom body serializer
export async function putRecipePhoto(slug: string, file: File, alt: string): Promise<Recipe> {
  const form = new FormData()
  form.append('file', file)
  if (alt.trim()) form.append('alt', alt.trim())
  // no Content-Type: the browser adds it together with the multipart boundary
  const response = await fetch(photoUrl(slug), { method: 'PUT', body: form }).catch(() => null)
  if (!response?.ok) throw new PhotoError((response && PUT_MESSAGES[response.status]) || FALLBACK)
  return response.json()
}

export async function deleteRecipePhoto(slug: string): Promise<void> {
  const response = await fetch(photoUrl(slug), { method: 'DELETE' }).catch(() => null)
  if (!response?.ok) throw new PhotoError((response && DELETE_MESSAGES[response.status]) || FALLBACK)
}
