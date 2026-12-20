// Copies what the console screen loads at runtime into frontend/public (git-ignored build outputs):
//   assets/models-detailed/*.glb  ->  public/models-detailed/
//   docs/eval/cwru_3200.json      ->  public/eval/
// Never writes public/models (that folder belongs to `npm run models`).
// Run: npm run console-assets   (also runs before dev and build)
import { copyFileSync, existsSync, mkdirSync } from 'node:fs'
import { dirname, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'

const root = resolve(dirname(fileURLToPath(import.meta.url)), '..', '..')
const jobs = [
  ...['motor', 'pump', 'compressor', 'genset', 'chiller'].map((k) => [`assets/models-detailed/${k}.glb`, `frontend/public/models-detailed/${k}.glb`]),
  ['docs/eval/cwru_3200.json', 'frontend/public/eval/cwru_3200.json'],
]

for (const [from, to] of jobs) {
  const src = resolve(root, from)
  if (!existsSync(src)) {
    console.error(`[console-assets] missing source: ${from}`)
    process.exit(1)
  }
  mkdirSync(dirname(resolve(root, to)), { recursive: true })
  copyFileSync(src, resolve(root, to))
  console.log(`[console-assets] ${to}`)
}
