# Week 5 — Dashboard: Findings

## What was built

A Flask backend (`dashboard/backend/app.py`) that calls the detector's
existing `/history` endpoint over in-cluster Service DNS and layers
aggregation on top:

- `GET /api/summary` — total alerts, remediations taken, top triggered rule
- `GET /api/alerts` — full alert history, newest first

A single-file React frontend (`dashboard/frontend/index.html`, no Node
build step) rendering:
- Three summary stat blocks (total alerts / remediations taken / top rule)
- Tabbed views: full alert feed vs. remediation-only history
- A dense table with severity-coded left borders and action badges,
  auto-refreshing every 5 seconds

Deployed as its own pod, calling the detector service internally rather
than reading its audit log file directly - keeps the detector as the
single source of truth for what actions were taken.

## Bugs found and fixed this week

### 1. `runAsNonRoot: true` without an actual non-root user in the image

Both `detector` and `dashboard` deployments set `runAsNonRoot: true` (to
satisfy the Week 4 OPA policy), but neither Dockerfile actually created a
non-root user - `python:3.12-slim` defaults to root. This meant the
policy was declared but never actually enforced by a running pod.

### 2. `COPY` preserving strict host file permissions

After adding a non-root user, the container crashed with
`PermissionError: [Errno 13] Permission denied: '/app/app.py'`. Docker's
`COPY` preserves the source file's permission bits from the host - and
this project's files were `600` (owner-only) on disk, likely due to a
strict host umask. Fixed by explicitly `chown -R appuser:appuser /app`
after copying, so ownership (and effective permission) doesn't depend on
the host's umask.

### 3. Non-numeric `USER` breaks Kubernetes' `runAsNonRoot` verification

Even after creating a non-root user, pods failed to start with:
`container has runAsNonRoot and image has non-numeric user (appuser),
cannot verify user is non-root`. The kubelet verifies `runAsNonRoot`
statically from the image config before starting the container, and can
only do this reliably for a **numeric UID** - a named user requires
actually running the container to resolve, which defeats the point of a
pre-start check. Fixed by creating the user with an explicit
`--uid 1000` and setting `USER 1000` instead of `USER appuser`.

### 4. Babel Standalone's default JSX runtime breaks in a plain `<script>` tag

The dashboard frontend was originally written in JSX inside a
`<script type="text/babel">` tag. This rendered a blank page with no
console error (browsers silently no-op unknown script types when the
transpiler that should handle them isn't loaded). After adding the Babel
Standalone CDN script, a new error appeared:
`Uncaught SyntaxError: Cannot use import statement outside a module`.

Cause: recent Babel Standalone versions default `@babel/preset-react`'s
JSX transform to the "automatic" runtime, which compiles JSX into code
containing `import { jsx } from "react/jsx-runtime"` - a real ES module
import. A plain (non-`type="module"`) `<script>` tag cannot execute an
`import` statement, so the whole script silently failed to run.

Fixed by removing JSX and Babel entirely - the frontend was rewritten
using plain `React.createElement()` calls, which need no transpilation
step at all and work in a completely ordinary `<script>` tag. This also
removes an entire class of future CDN/transpiler version-drift issues.

## Verification

With the fixes in place, triggered the same "shell into a pod" attack
used in Weeks 2 and 3 against a live `attacker` pod. Confirmed on the
dashboard itself (not just via `kubectl logs`):
- A new row appeared within ~5s: `Terminal shell in container`,
  pod `attacker`, namespace `default`, action `isolate_network`
  (rendered in the distinct success-colored badge)
- `Total alerts` and `Remediations taken` stat blocks updated live
- Rows with no pod attribution (e.g. `Read sensitive file untrusted`,
  which can fire on host-level activity) correctly show `-` for
  pod/namespace rather than guessing

## Deliverable status

- [x] Flask backend exposing an API: live alert feed, remediation
      history, cluster security posture summary
- [x] React frontend: table/timeline view of alerts and actions taken
- [x] Working dashboard showing real-time alerts and remediation actions
- [x] Verified live against a real triggered attack, not just sample data
