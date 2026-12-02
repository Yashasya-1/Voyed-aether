# shared-types

`openapi.json` is generated from the FastAPI application and is the contract
between the backend and any client (regenerate with `make openapi`).
`envelope.ts` mirrors the scientific response envelope used by every science
endpoint. The web app currently keeps an equivalent copy in
`apps/web/src/lib/types.ts`; when the Enterprise API (Phase 8) adds external
clients, generate TypeScript types from `openapi.json` (e.g. `openapi-typescript`)
and import them from here instead.
