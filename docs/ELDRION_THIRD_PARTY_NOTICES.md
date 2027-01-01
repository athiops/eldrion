# Eldrion Command Center — Third-Party Notices

This document consolidates third-party attribution and dependency licence findings for **Eldrion Command Center** as of 2027-01-01.

> **Important:** The original upstream foundation (`LICENSE`, commit `59bc17b`) carries `FSL-1.1-ALv2` (`Copyright 2026 Demarly LLC`). **Original notices in [`LICENSE`](../LICENSE) and [`THIRD_PARTY_NOTICES.md`](../THIRD_PARTY_NOTICES.md) remain intact and MUST NOT be removed.**

---

## 1. Upstream Origin Notice

- **Origin project:** Demarly (baseline snapshot `59bc17b`, tag `v0-demarly-baseline`)
- **Licence:** `FSL-1.1-ALv2` — Functional Source License, Version 1.1, ALv2 Future License
- **Copyright:** `Copyright 2026 Demarly LLC`
- **Full text:** [`LICENSE`](../LICENSE)

## 2. Adapted Code, UI Primitives & Bundled Assets

Retained directly from [`THIRD_PARTY_NOTICES.md`](../THIRD_PARTY_NOTICES.md) and `licenses/`:

| Asset / Path | Source | Licence | Notice File |
|---|---|---|---|
| `web/src/features/desk/composer-loader.tsx` | BoardUI Composer Loader | MIT (© 2026 Mertcan Dundar Esmergul) | `licenses/boardui-MIT.txt` |
| `api/demarly/{adapters/base,adapters/runs_http,net}.py`, `web/src/vendor/org-layout/layout.ts` | Paperclip / Nous Research | MIT (© 2025 Paperclip AI / © 2026 Nous Research) | `licenses/paperclip-MIT.txt` |
| `web/src/components/ui/*` (selected primitives), spatial orbit cues | affectUI | MIT (© 2026 Florian Höller) | `licenses/affectui-MIT.txt` |
| `web/src/components/ui/{button,dialog,sheet,select,dropdown-menu,tabs,table}.tsx`, `utils.ts` | shadcn/ui | MIT | Per-file header |
| `web/src/app/fonts/` | Young Serif, Instrument Sans | SIL OFL 1.1 | `web/public/licenses/*.txt` |
| `gl-matrix` 3.4.4 | gl-matrix | MIT | `web/public/licenses/gl-matrix-MIT.txt` |
| `web/public/logos/agents/*.svg` | LobeHub Icons (`@lobehub/icons-static-svg` 1.107.0) | MIT (icon set); brand marks owned by respective owners | Upstream |
| `web/src/features/connectors/demo-marks.ts` | Simple Icons 16.39.0 / 11.15.0 | CC0-1.0 | Upstream |
| `api/demarly/features/managed_agents/boat.py` | Rakazo Boat provider (concept reference only) | Apache-2.0 | https://www.apache.org/licenses/LICENSE-2.0 |
| `runtime/managed-agent` | `@earendil-works/pi-agent-core`, `@earendil-works/pi-ai` 1.8.0 | MIT | Guest release |
| `runtime/screen-tools` | Ubuntu 24.04 `x11vnc`, `websockify`, `novnc` | **GPL-2.0 / LGPL-3.0 / MPL-2.0** | Ships inside VM bundle |

## 3. Direct Python Dependencies (`api/pyproject.toml`, 90 total installed in `api/.venv`)

| Package | Version | Licence |
|---|---|---|
| `asyncpg` | 0.32.0 | Apache-2.0 |
| `composio` | 0.35.0 | Apache Software License |
| `cronsim` | 2.9 | BSD License |
| `cryptography` | 51.0.0 | Apache-2.0 OR BSD-3-Clause |
| `fastapi` | 0.165.0 | MIT |
| `httpx` | 0.29.0 | BSD-3-Clause |
| `joserfc` | 1.8.0 | BSD-3-Clause |
| `markitdown` | 0.1.9 | MIT |
| `mcp` | 2.3.0 | MIT |
| `pgvector` | 0.5.1 | MIT |
| `playwright` | 1.65.3 | Apache-2.0 |
| `pydantic` | 2.14.4 | MIT |
| `pydantic-settings` | 2.16.3 | MIT |
| `python-multipart` | 0.0.34 | Apache-2.0 |
| `sse-starlette` | 3.7.1 | BSD-3-Clause |
| `tzdata` | 2026.6 | Apache-2.0 |
| `uvicorn` | 0.55.0 | BSD-3-Clause |
| `websockets` | 17.4 | BSD-3-Clause |

Notable transitive Python weak-copyleft package: `certifi 2026.11.20` (`MPL-2.0`, unmodified CA bundle).

## 4. Direct Web Dependencies (`web/package.json`, 668 lockfile entries)

| Package | Version | Licence |
|---|---|---|
| `@base-ui/react` | 1.9.0 | MIT |
| `@types/d3-force` | 3.0.10 | MIT |
| `@xyflow/react` | 13.0.3 | MIT |
| `class-variance-authority` | 0.7.1 | Apache-2.0 |
| `clsx` | 2.1.1 | MIT |
| `d3-force` | 3.0.1 | ISC |
| `gl-matrix` | 3.4.4 | MIT |
| `lucide-react` | 1.85.0 | ISC |
| `next` | 16.4.6 | MIT |
| `react` / `react-dom` | 19.3.1 | MIT |
| `react-markdown` | 10.1.0 | MIT |
| `rehype-sanitize` | 6.0.0 | MIT |
| `remark-gfm` | 4.0.1 | MIT |
| `simple-icons` | 16.39.0 | CC0-1.0 |
| `swr` | 2.5.1 | MIT |
| `tailwind-merge` | 3.7.3 | MIT |
| `zod` | 4.6.7 | MIT |

Notable transitive web copyleft / attribution packages (from `web/package-lock.json`):
- `@img/sharp-libvips-*` & `@img/sharp-*` (`LGPL-3.0-or-later`, dynamic native binaries via `next` image optimizer).
- `lightningcss*` (`MPL-2.0`, build-time via Tailwind v4).
- `axe-core 4.14.1` (`MPL-2.0`, dev/testing).
- `caniuse-lite 1.0.30001829` (`CC-BY-4.0`, attribution required if redistributed).

## 5. Go Dependencies (`vps-connector/go.mod`)

- `github.com/gorilla/websocket v1.5.3` (per upstream Go ecosystem; verify `go.sum` with Go toolchain when installed).
- `gopkg.in/yaml.v3 v3.0.1` (per upstream Go ecosystem; verify `go.sum` with Go toolchain when installed).

## 6. Third-Party Trademarks

Product marks for Claude, Claude Code, Claude Duet, OpenAI, Codex, Dots, Grok, Grok Bot, Hermes Agent, OpenClaw, Muse, Meta, Gemini, Antigravity, Cursor, OpenCode, Slack, and LinkedIn remain the trademarks of their respective owners and are used solely for product identification.
