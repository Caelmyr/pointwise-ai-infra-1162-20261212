# Shop integrations

Use `--db FILE` before a command to choose the shop log. For HTTP, the same JSON objects are sent using `POST /stock/ACTION`. `GET /healthz`, `GET /routes`, and `GET /shop` are discovery endpoints. Unknown stock returns 404 and invalid input returns 422 on HTTP. CLI emits errors to stderr with exit code 2.

| Action | Fields beyond `stock` |
|---|---|
| open | `width` and `threshold` as positive integers |
| scan | `worker`, positive `revision`, `rows` of `[id, position, penalty]` |
| sources, profile, windows, bins | Optional `source` of an archived survey, `minimum` for windows |
| survey-span, profile-span | Optional `start` and `end` |
| survey-diff, profile-diff, window-diff | Archived `before` and optional `source` |
| worker, explain, blocks | `worker`, `position` and `stride` respectively |
| obstruction, partition, capacity | `begin` and `end` for a window, `unit` for partition, `lengths` for capacity |
| issue | `ticket`, optional `begin` and `end` |
| retrieve | `ticket` |
| seat, feed | `bench`, `ticket`, `sha256`; optional `count` for feed |
| lock | `bench` |
| receipts, remaining | Optional `start` and `end` |
| position | `position` |
| orders, clamp, mounted, segments | No additional fields |

Positions are zero-based. Ends and terminal positions are excluded. Empty scans report no marks, while an unscanned strip is unavailable. Each instruction allocates a single stroke. Locking stops the clamp. Feeding all the way to the terminal position also locks it.

`issue` and `retrieve` accept CLI `--out PATH`; HTTP provides the same file as base64 in `data`. `inspect PATH` and `compare-files FIRST SECOND` read only portable sheets. The file has a `SELVAGE-CUT/1` header, a SHA-256 line, and a canonical JSON line with trailing newline. The file checksum appears in the shop receipt. Keep the checksum when sending requests to the fixture.

For a mounted stroke, `next-stop` previews the first current protection cell without moving the fixture. `piece` takes `begin` and `length`, `consumption` reports actual coordinates, and `receipt-audit` compares registered receipts with their archived sheets. `ancestry` and `order-check` take a `ticket`. `order-sources` groups sheets by survey. GET `/mounts` shows the shop's current clamp states.

`survey-density` uses `pitch`. `profile-at` accepts `positions`, `bands` accepts `limits`, and `worst` and `transitions` accept a bounded `start` and `end`. `head-clearance` takes a `position`. `parallel-options` takes a desired `begin`, `end` and maximum reposition `distance`. `common-windows` takes an archived `before` digest and `minimum`, and `placement` takes a required `length`. These actions inspect the stock and create no instructions.
