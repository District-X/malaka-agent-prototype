# malaka-agent-prototype

Prototipe agent stateful gratis di Cloudflare Workers + Durable Objects (SDK `agents@0.36.0`).

Gerbang keamanan: auth Bearer sebelum routing, nama instance dikunci ke pemilik, header props klien dibuang, validator state dengan cap ukuran, tanpa CORS, secret hanya binding server-side.

Endpoint: `GET /agents/malaka-agent/malaka/state`, `POST .../increment`, `POST .../note` — semua butuh header `Authorization: Bearer <AGENT_TOKEN>`.
