import createClient from 'openapi-fetch'

import type { paths } from './schema'

// Same origin as the page: in development Vite passes /api to the backend (vite.config.ts).
// schema.d.ts is generated from the backend's OpenAPI with npm run api:types.
export const api = createClient<paths>()
