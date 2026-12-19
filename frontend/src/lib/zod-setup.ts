import { z } from 'zod'

// Zod compiles validators with `new Function` when it can. The production
// Content-Security-Policy forbids that, so do not even try.
z.config({ jitless: true })
