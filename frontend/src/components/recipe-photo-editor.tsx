import { Camera, Trash2 } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'

import { deleteRecipePhoto, MAX_PHOTO_BYTES, PhotoError, putRecipePhoto } from '@/api/photo'
import type { components } from '@/api/schema'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'

type Recipe = components['schemas']['RecipePublicWithIngredients']
type Props = { recipe: Recipe; onChange: (recipe: Recipe) => void }

const BUTTON = 'min-h-11 rounded-full px-4'

export function RecipePhotoEditor({ recipe, onChange }: Props) {
  const input = useRef<HTMLInputElement>(null)
  const [file, setFile] = useState<File | null>(null)
  const [previewUrl, setPreviewUrl] = useState<string | null>(null)
  const [previewFailed, setPreviewFailed] = useState(false)
  const [alt, setAlt] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const hasPhoto = Boolean(recipe.image_url)

  // the preview address is released when it is replaced or the editor closes
  useEffect(() => {
    if (!previewUrl) return
    return () => URL.revokeObjectURL(previewUrl)
  }, [previewUrl])

  function pick(event: React.ChangeEvent<HTMLInputElement>) {
    const chosen = event.target.files?.[0]
    // cleared so that the same file chosen again after "Anuluj" still fires onChange
    event.target.value = ''
    if (!chosen) return
    setPreviewFailed(false)
    if (chosen.size > MAX_PHOTO_BYTES) {
      setFile(null)
      setPreviewUrl(null)
      setError('Zdjęcie jest za duże (ponad 10 MB).')
      return
    }
    setError(null)
    setFile(chosen)
    setPreviewUrl(URL.createObjectURL(chosen))
    // the API gives the title in place of an empty description: not worth editing
    if (!file) setAlt(recipe.image_alt && recipe.image_alt !== recipe.title ? recipe.image_alt : '')
  }

  function cancel() {
    setFile(null)
    setPreviewUrl(null)
    setError(null)
  }

  async function save() {
    if (!file) return
    setBusy(true)
    setError(null)
    try {
      onChange(await putRecipePhoto(recipe.slug, file, alt))
      cancel()
    } catch (e) {
      setError(e instanceof PhotoError ? e.message : 'Nie udało się zapisać zdjęcia. Spróbuj jeszcze raz.')
    } finally {
      setBusy(false)
    }
  }

  async function remove() {
    if (!window.confirm('Usunąć zdjęcie? Tego nie da się cofnąć.')) return
    setBusy(true)
    setError(null)
    try {
      await deleteRecipePhoto(recipe.slug)
      onChange({ ...recipe, image_url: null, image_alt: null })
    } catch (e) {
      setError(e instanceof PhotoError ? e.message : 'Nie udało się usunąć zdjęcia. Spróbuj jeszcze raz.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="space-y-3 px-4 sm:px-0">
      {/* no capture attribute: the iPhone then offers the gallery, the camera and files */}
      <input ref={input} type="file" accept="image/*" className="hidden" onChange={pick} />

      {file ? (
        <div className="space-y-3">
          {/* a tap on the preview opens the picker again, to choose another photo */}
          <button
            type="button"
            onClick={() => input.current?.click()}
            disabled={busy}
            aria-label="Wybierz inne zdjęcie"
            className="block aspect-square w-full max-w-xs overflow-hidden rounded-2xl border text-left"
          >
            {previewUrl && !previewFailed ? (
              <img src={previewUrl} alt="" className="size-full object-cover" onError={() => setPreviewFailed(true)} />
            ) : (
              <p className="p-4 text-sm text-muted-foreground">
                {file.name}: podgląd niedostępny, zdjęcie i tak zostanie zapisane.
              </p>
            )}
          </button>
          <p className="text-sm text-muted-foreground">Serwer przytnie zdjęcie do kwadratu ze środka. Dotknij zdjęcia, żeby wybrać inne.</p>
          <label className="block space-y-1 text-sm font-medium">
            Co widać na zdjęciu (nieobowiązkowe)
            <Input value={alt} maxLength={255} onChange={(e) => setAlt(e.target.value)} disabled={busy} />
          </label>
          <div className="flex gap-2">
            <Button className={BUTTON} onClick={save} disabled={busy}>
              {busy ? 'Wysyłam…' : 'Zapisz zdjęcie'}
            </Button>
            <Button variant="outline" className={BUTTON} onClick={cancel} disabled={busy}>
              Anuluj
            </Button>
          </div>
        </div>
      ) : (
        <div className="flex gap-2">
          <Button variant="outline" className={BUTTON} onClick={() => input.current?.click()} disabled={busy}>
            <Camera /> {hasPhoto ? 'Zmień zdjęcie' : 'Dodaj zdjęcie'}
          </Button>
          {hasPhoto && (
            <Button variant="ghost" className={BUTTON} onClick={remove} disabled={busy}>
              <Trash2 /> Usuń zdjęcie
            </Button>
          )}
        </div>
      )}

      {error && (
        <p role="alert" className="text-sm text-destructive">
          {error}
        </p>
      )}
    </div>
  )
}
