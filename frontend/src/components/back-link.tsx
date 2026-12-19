import { ArrowLeft } from 'lucide-react'
import { Link } from 'react-router'

import type { Back } from '@/lib/back'

export function BackLink({ back }: { back: Back }) {
  return (
    <Link
      to={back.path}
      state={{ ...(back.state as object | undefined), scroll: back.scroll }}
      className="inline-flex items-center gap-1 text-sm text-muted-foreground hover:text-foreground"
    >
      <ArrowLeft className="size-4" /> {back.label}
    </Link>
  )
}
