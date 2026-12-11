# Shop integrations

Use `--db FILE` before a command to choose the shop log. For HTTP, the same JSON objects are sent using `POST /stock/ACTION`. `GET /healthz`, `GET /routes`, and `GET /shop` are discovery endpoints. Unknown stock returns 404 and invalid input returns 422 on HTTP. CLI emits errors to stderr with exit code 2.

| Action | Fields beyond `stock` |
|---|---|
| open | `width` and `threshold` as positive integers |
| scan | `worker`, positive `revision`, `rows` of `[id, position, penalty]` |
| sources, profile, windows, bins | Optional `source` of an archived survey, `minimum` for windows |
| cut-plan | No additional fields; reports the datum rejoin piece and the generic longest piece |
| survey-span, profile-span | Optional `start` and `end` |
| survey-diff, profile-diff, window-diff | Archived `before` and optional `source` |
| worker, explain, blocks | `worker`, `position` and `stride` respectively |
| obstruction, partition, capacity | `begin` and `end` for a window, `unit` for partition, `lengths` for capacity |
| issue | `ticket`, optional `begin` and `end`; set `continuation` to true to continue a mounted stroke |
| retrieve | `ticket` |
| seat, feed | `bench`, `ticket`, `sha256`; optional `count` for feed |
| handoff | `ticket` of a continuation sheet |
| lock | `bench` |
| receipts, remaining | Optional `start` and `end` |
| position | `position` |
| orders, clamp, mounted, segments | No additional fields |

Positions are zero-based. Ends and terminal positions are excluded. Empty scans report no marks, while an unscanned strip is unavailable: issuing before any scan is refused with `no survey`, and an explicit empty scan is treated as a clean strip. Each instruction allocates a single stroke. Locking stops the clamp. Feeding all the way to the terminal position also locks it.

### Margins and signable ranges

For every cell the protection margin is the minimum over every *valid* defect of `(cell - position)^2 + penalty`, where a defect reported by several workers (retransmissions and overlapping shards) counts once and a worker's newer legal revision replaces its older records. Because the merge is by defect identifier, the whole batch, any sharding, out-of-order delivery and identical retransmissions produce the same digest, margin vector and cuttable set. A cell is cuttable only when its margin reaches the strip threshold, so an issued half-open interval must be cuttable at every cell; interior protection cells are refused even when both ends are clean.

### Default output policy

`issue` without an explicit range signs the longest fully cuttable contiguous run; the earliest run wins ties. This serves the stock library, which accepts datum-free generic segments and values length. Rejoining the old roll requires the physical datum at cell 0, so the datum head run is issued with an explicit range (or read from `cut-plan`, which also reports the cuttable and protected cells each use gives up).

### Continuation after a survey revision

A strip has exactly one clamp placement. After part of a stroke is fed, the scan team may legally revise; already cut cells and the old ticket keep the survey edition they were cut under, and the old portable file remains retrievable and offline-readable. If the remaining interval must change, issue a continuation (`continuation: true`): it chains `previous` to the seated sheet's checksum, begins exactly at the shoe's next cell, uses the current survey to take the longest still-continuous cuttable prefix, and stops before the first current protection cell without crossing the original terminal. Seating a continuation reuses the open clamp instead of creating a second placement. The predecessor is marked superseded, so after the handoff the old ticket can no longer feed unworked cells; cut cells are never revisited and protection cells are never crossed. `handoff` and `receipt-audit` verify the join position, recorded handoff cursor, sources and archived predecessor.

`issue` and `retrieve` accept CLI `--out PATH`; HTTP provides the same file as base64 in `data`. `inspect PATH` and `compare-files FIRST SECOND` read only portable sheets. The file has a `SELVAGE-CUT/1` header, a SHA-256 line, and a canonical JSON line with trailing newline. The file checksum appears in the shop receipt. Keep the checksum when sending requests to the fixture.

For a mounted stroke, `next-stop` previews the first current protection cell without moving the fixture. `piece` takes `begin` and `length`, `consumption` reports actual coordinates, and `receipt-audit` compares registered receipts with their archived sheets. `ancestry` and `order-check` take a `ticket`. `order-sources` groups sheets by survey. GET `/mounts` shows the shop's current clamp states.

`survey-density` uses `pitch`. `profile-at` accepts `positions`, `bands` accepts `limits`, and `worst` and `transitions` accept a bounded `start` and `end`. `head-clearance` takes a `position`. `parallel-options` takes a desired `begin`, `end` and maximum reposition `distance`. `common-windows` takes an archived `before` digest and `minimum`, and `placement` takes a required `length`. These actions inspect the stock and create no instructions.
