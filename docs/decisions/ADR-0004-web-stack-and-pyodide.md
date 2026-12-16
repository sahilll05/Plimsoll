# ADR-0004: Web Stack, Pyodide Pinning, and Privacy Enforcement

## Context
ReleaseGate's website (`web/`) must run the exact same Python evaluation core in the user's browser with zero server-side data handling, free static hosting (GitHub Pages), and strict Content-Security-Policy enforcement.

## Decision
1. **Frontend Stack:** Vite + React + TypeScript + Tailwind CSS.
2. **In-Browser Python Runtime:** Pin **Pyodide `v0.27.5`** (`https://cdn.jsdelivr.net/pyodide/v0.27.5/full/`), verified with `pyodide.mjs` SRI hash `sha384-J+AHtem0UqcNg3Xb22eVBViLVz8HX/UCQNje892q5Xs3Eb558Nk0uCccEK7bPLu2`.
   - Core packages (`numpy 2.0.2`, `pandas 2.2.3`, `scipy 1.14.1`, `pydantic 2.10.5`, `pyyaml 6.0.2`, `jinja2 3.1.3`) are all officially bundled in Pyodide `v0.27.5`.
   - The pure-Python `releasegate` wheel (`releasegate-0.1.0-py3-none-any.whl`) is built in CI and copied into `web/public/wheels/`, then fetched same-origin in the Web Worker and extracted directly into `sysconfig.get_paths()["purelib"]` via Python's stdlib `zipfile` so no `micropip` or `pypi.org` requests occur.
3. **Web Worker Isolation & Protocol:** All Pyodide execution runs inside a dedicated Module Web Worker (`web/src/workers/pyodide.worker.ts`) using transferable `ArrayBuffer` CSV payloads and the typed protocol (`INIT` -> `READY`, `RUN` -> `PROGRESS` -> `RESULT` | `ERROR`, `CANCEL`).
4. **Browser Memory & Latency Safeguards:** Default browser `max_cells` is `2,000,000` (100 MB file limit) and default browser `bootstrap_resamples` is `1,000` (configurable), guiding users to the CLI for larger datasets.
5. **Security & Privacy:** Enforce CSP restricting `connect-src` to `'self' https://cdn.jsdelivr.net`, register a Service Worker (`sw.js`) for offline-after-load caching of static assets and wheels, escape all rendered text via React text nodes (no `innerHTML` with user data), and verify zero outbound data requests in Playwright tests.

## Consequences
- Zero JavaScript re-implementation of statistical tests, slicing, or policy logic.
- First load downloads the Pyodide WebAssembly runtime (~tens of MB) once, then caches locally.
- Any upgrade to Pyodide requires updating the pinned version, SRI hash, and re-running the Playwright smoke test.
