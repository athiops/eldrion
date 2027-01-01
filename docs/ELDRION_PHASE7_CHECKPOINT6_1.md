# Eldrion Phase 7 Checkpoint 6.1 — Dependency Integrity & Release Verification

**Date:** 2027-01-02
**Starting commit:** `7923ac29a2e5d2175b1c5794265864be9b5aeddf` (`7923ac2`, `main`)
**Isolation method:** Detached temporary Git worktree (`wt-cp61`, removed after verification). Primary working tree's `node_modules`, `.next`, running preview servers (`localhost:3100`, `127.0.0.1:8100`), `demarly_preview` database, and unstaged `docs/guides/AGENT-SETUP.md` remained **100% untouched**.

---

## 1. PR #16 Verification Findings (at `7923ac2`)

Dependabot PR #16 (`98b343c`, merged in `38043c2`) bumped 4 devDependencies to major versions in `web/package.json`:

| Package | Pre-PR-#16 | PR #16 | Result in Isolated Worktree |
|---|---|---|---|
| `@types/node` | `^24.19.4` | `^26.6.12` | Exceeds Node 24 runtime baseline |
| `eslint` | `^9.39.5` | `^10.17.0` | **Peer conflict** with `eslint-plugin-import@2.32.0`, `eslint-plugin-jsx-a11y@6.10.2`, `eslint-plugin-react@7.37.5` |
| `jsdom` | `^29.1.1` | `^31.3.0` | Passed Vitest, reverted with PR #16 group for clean baseline consistency |
| `typescript` | `^6.0.3` | `^7.1.2` | **HARD BREAK:** `npm run lint` crashed (`EXIT=2`) — `typescript-eslint does not support TS 7.0` inside `eslint-config-next@16.4.6` (`peer >=4.8.4 <6.1.0`) |

### Test Results on Unmodified PR #16 (`7923ac2`)
- `npm ci`: `EXIT=0` (only by overriding peer dependencies across `eslint@10` and `typescript@7`)
- `npm audit`: **1 moderate** vulnerability (`minimatch` `11.0.0 - 11.0.24`, `GHSA-p9q2-3w37-w9wr`)
- `npm run typecheck`: `EXIT=0`
- `npm run lint`: **`EXIT=2` — CRASH** (`Error: typescript-eslint does not support TS 7.0.` at `eslint-config-next/node_modules/typescript-eslint/dist/index.js:52:11`)
- `npm test`: `EXIT=0` (`54/54` files, `422/422` tests, `13.81s`)
- `NEXT_DIST_DIR=.next-cp61 npm run build`: `EXIT=0` (`27/27` routes)

---

## 2. Corrective Action Applied (Normal Git Commit — Zero Force-Push)

1. Restored `web/package.json` and `web/package-lock.json` to pre-PR-#16 compatible versions (`@types/node: ^24.19.4`, `eslint: ^9.39.5`, `jsdom: ^29.1.1`, `typescript: ^6.0.3`).
   - *Verified clean revert (`task-893`):* `npm ci` (`0`, zero peer overrides; deprecation notice only on `eslint@9.39.5` while Next.js ecosystem lags ESLint 10), `typecheck` (`0`), `lint` (`0`), `vitest` (`0`, `54/54` files / `422/422` tests), `build` (`0`, `27/27` routes).
   - Initial audit on reverted lockfile reported **3 transitive dev advisories** (2 moderate, 1 high): `@isaacs/nonrecursive-glob-match`, `js-yaml`, and `minimatch`.
2. Applied non-breaking **`npm audit fix`** (no `--force`) in the isolated worktree — updated **4 transitive dev packages only**:
   - `@isaacs/nonrecursive-glob-match`: `1.1.0` → **`1.1.15`** (`GHSA-69rp-mmxg-f33g`, moderate)
   - `brace-expansion` (nested under `@typescript-eslint/typescript-estree`): `5.1.2` → **`5.1.6`**
   - `minimatch` (nested under `@typescript-eslint/typescript-estree`): `11.0.10` → **`11.0.33`** (`GHSA-p9q2-3w37-w9wr` + 4 related advisories, moderate)
   - `js-yaml`: `4.3.2` → **`4.4.0`** (`GHSA-2xrw-5p2q-h55j`, **high**)

---

## 3. Final Verification Results (Isolated Worktree, Clean Reverted + Patched Lockfile)

| Gate | Command | Result | Exit |
|---|---|---|---:|
| Clean Install | `npm ci` (`web/` in `wt-cp61`) | `579` packages, zero peer conflicts (pre-patch) → 4 patched | `0` |
| Security Audit | `npm audit` | **`found 0 vulnerabilities`** | `0` |
| Typecheck | `npm run typecheck` (`tsc --noEmit`) | Passed | `0` |
| Lint | `npm run lint` (`eslint`) | Passed (`eslint@9.39.5` + `typescript@6.0.3`) | `0` |
| Unit / Component Tests | `npm test` (`vitest run`) | **`54/54` files, `422/422` tests passed** (`15.01s`) | `0` |
| Production Build | `NEXT_DIST_DIR=.next-cp61 npm run build` | **`27/27` routes** (`Next.js 16.4.6` Turbopack) | `0` |

**Note on ESLint 9 deprecation:** `npm ci` prints a deprecation warning for `eslint@9.39.5`. Do **not** upgrade to `eslint@10` or `typescript@7` until `eslint-config-next`, `typescript-eslint`, `eslint-plugin-import`, `eslint-plugin-jsx-a11y`, and `eslint-plugin-react` publish compatible peer releases.

**Environment safety:** Temporary worktree removed (`git worktree remove --force`); primary working tree `node_modules`, `.next`, preview servers, `demarly_preview`, and `docs/guides/AGENT-SETUP.md` remained untouched.
