# TwinLab web dashboard (`frontend/`)

The ops-head surface: a live 3D twin of every machine, one status verdict per machine
(DANGER / CHECK / OK / NO SIGNAL, worst first), a "Needs attention" feed, machine detail with trend
charts, a TV floor view and the Groq chat panel. React 19 + Vite + three.js.
The owner's surface is the Android app (`../android`).

```powershell
npm ci               # first time (node_modules is gitignored)
npm run dev          # http://localhost:5173
npm run build        # -> dist/
npm run preview      # serves dist/ on 127.0.0.1:4173 (what the Cloudflare Tunnel publishes)
npm run lint         # oxlint
npm run models       # only after editing src/twin/models.js: rewrites the .glb files for web + Android
```

The backend must be running on `:8000`. `vite.config.js` proxies `/api` (prefix stripped) and `/ws`
to it, so the dashboard never hard-codes a backend URL, in dev or behind the tunnel.

## Routes (hash router, no dependency)

| Route | Screen |
| :--- | :--- |
| `#/` | Fleet: status ribbon, machine tiles, plant tabs, Needs-attention feed, Add machine |
| `#/machine/<device_id>` | Machine detail: twin, per-sensor trend charts, edit and delete |
| `#/floor` | TV floor view |

## Source map

| Path | |
| :--- | :--- |
| `src/screens/` | `Fleet`, `MachineDetail`, `FloorView` |
| `src/components/` | `TopBar`, `TrendChart`, `RegisterDevice`, `EditDevice`, `ChatPanel`, `Modal` |
| `src/twin/` | three.js twins: `models.js` (procedural machines), `stage.js` (one scissored WebGL canvas for all twins), `Twin.jsx` |
| `src/hooks/` | `usePoll` (no overlap, timeout, pauses while the tab is hidden), `useDeviceSocket` (backoff + jitter) |
| `src/status.jsx` | The one status chip: word + icon + pattern + colour, never colour alone |
| `src/api.js` | REST client |

Design system: [`../DESIGN.md`](../DESIGN.md). Product truth: [`../PRODUCT.md`](../PRODUCT.md).

## Public URL

`https://twinlab.omnitex.app` serves `npm run build && npm run preview` through the Cloudflare Tunnel
(see [`../docs/cloudflare-tunnel.md`](../docs/cloudflare-tunnel.md)). The preview serves a static build:
rebuild after every change. Vite rejects unknown hostnames, so a new one must be added to
`server.allowedHosts` in `vite.config.js`.
