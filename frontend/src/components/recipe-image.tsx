import { UtensilsCrossed } from 'lucide-react'

import { cn } from '@/lib/utils'

type Props = { src?: string | null; alt?: string | null; className?: string }

// A recipe without a photo gets a placeholder that has to look good on its own.
export function RecipeImage({ src, alt, className }: Props) {
  if (src) {
    return <img src={src} alt={alt ?? ''} loading="lazy" className={cn('object-cover', className)} />
  }
  return (
    <div
      className={cn(
        'flex items-center justify-center bg-gradient-to-br from-primary/15 via-background to-terracotta/20',
        className,
      )}
    >
      <UtensilsCrossed className="size-10 text-primary/40" />
    </div>
  )
}
