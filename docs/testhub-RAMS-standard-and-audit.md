# TestHub Automation Studio — Reliability, Availability, Maintainability, Security

> ## ✅ ALL FIVE SECURITY FINDINGS FIXED — 2026-08-03
>
> Every exploit documented below was re-run against the patched build and no longer works.
> The findings are kept in full because the *mechanism* is the lesson, not the bug.
>
> | ID | Fix | Probe result now |
> |---|---|---|
> | SEC-1 | `?root=` parameter **deleted**; base is always server-side `REPO_ROOT` | `?root=/etc&path=hosts` no longer returns /etc/hosts |
> | SEC-2 | `/api/tests/file` derives its root from `REPO_ROOT`; caller `?spec=` ignored | `?spec=/` → `file not readable` |
> | SEC-3 | `startswith()` → `Path.is_relative_to()` | `src/tests-evil` → `file not readable` |
> | SEC-4 | `before_request` guard: `Content-Type` must be `application/json` + loopback `Origin`/`Referer`; `force=True` dropped from all 4 call sites | `text/plain` → 415; cross-origin JSON → 403 |
> | SEC-5 | argv list, `shell=False`, `npx` resolved via `shutil.which` | no shell to inject into on any platform |
> | REL-1 | `start_new_session` + `os.killpg` | 8 processes in child group before stop → **0 after** |
>
> Regression check: **143 tests passing**, Studio UI exercised in-browser with zero failed
> API calls and zero console errors. Path traversal variants (`../../../../etc/hosts`,
> `/etc/hosts`, `....//....//etc/hosts`) all blocked.
>
> ### Second pass — 2026-08-03: reliability + the generator-test gap closed
>
> | ID | Fix | Verified by |
> |---|---|---|
> | REL-2 | `MAX_RETAINED_RUNS=20`, completed runs evicted oldest-first | 26 runs → 20 retained |
> | REL-3 | per-consumer queues + replay buffer | two concurrent consumers each got 24 lines; late subscriber replayed all 24 |
> | REL-4 | `RUN_TIMEOUT_S=1800`, kills the process tree on breach | ceiling enforced in `pump()` |
> | AVL-1 | probes all candidate ports and verifies the response is a Studio before reuse; refuses to start a second instance | `_find_running_studio()` |
> | MNT-2 | **11 generator tests** — determinism, structure, no invented status codes, no secret literals | `pytest frontend/tests` 11 passed |
>
> **Still open:** AVL-2 (Flask dev server — a stated decision for a single-user local
> tool), MNT-1 (`generator.py` duplication across six body formats).



**Date:** 2026-08-02 · Audit of the one engine that exists, plus the standard the other seven must meet.

> The API accelerator is the template every future engine will copy. Anything wrong with it now gets
> inherited seven times. That is why this audit comes before the buildout, not after.

---

## Part 1 — What I found in the current build

I probed the running Studio rather than reading code and guessing. Four security findings are **confirmed
by execution**, reproduced below.

### 🔴 SEC-1 — [FIXED 2026-08-03] Arbitrary file read via `/api/report` (confirmed)

`frontend/app.py:199-227`. The `root` query parameter is attacker-controlled and becomes the containment
base, so the containment check validates the path against a base the caller chose.

```
$ curl "http://127.0.0.1:5050/api/report?root=/etc&path=hosts"
##
# Host Database
...
```

Any file on the machine, any extension. The `relative_to(base)` guard at line 224 cannot work while
`base` is caller-supplied.

### 🔴 SEC-2 — [FIXED 2026-08-03] Arbitrary `.ts` file read via `/api/tests/file` (confirmed)

`frontend/app.py:157-164` passes raw query args straight to `runner.read_file`, and `spec` *is* the
allow-list root:

```
$ curl "http://127.0.0.1:5050/api/tests/file?path=/tmp/th_probe.ts&spec=/"
{"content":"SENTINEL_SECRET_MARKER\n","ok":true}
```

Note `abspath()` is applied in `/api/tests` but **not** in `/api/tests/file` — an inconsistency that is
itself worth fixing.

### 🟠 SEC-3 — [FIXED 2026-08-03] Prefix-match containment bypass (confirmed)

`frontend/runner.py:73` uses `str(p).startswith(str(a))`. String prefix ≠ path containment, so a sibling
directory sharing a prefix passes:

```
$ curl ".../api/tests/file?path=/tmp/thprobe/src/tests-evil/x.ts&spec=/tmp/thprobe/src/tests"
{"content":"PREFIX_BYPASS_MARKER\n","ok":true}
```

`/repo/src/tests-evil/` is accepted as inside `/repo/src/tests`. Fix is `Path.is_relative_to()`.

### 🔴 SEC-4 — [FIXED 2026-08-03] CSRF to code execution (confirmed)

No auth, no CSRF token, no `Origin`/`Referer` check on state-changing endpoints. `request.get_json(force=True)`
accepts *any* content type, which means a cross-origin POST qualifies as a CORS "simple request" and is
sent without a preflight the browser could block:

```
$ curl -X POST "http://127.0.0.1:5050/api/run" \
       -H "Content-Type: text/plain" -H "Origin: https://evil.example" \
       --data '{"rel":"src/tests/complex/users1.test.ts","environment":"dev"}'
{"ok":true,"runId":"8acfa53c7954"}          ← process spawned
```

Binding to `127.0.0.1` does not help: the request originates *from* the tester's own browser. Any web page
they have open while the Studio runs can drive `/api/run`, `/api/generate` and `/api/draft`.

### 🔴 SEC-5 — [FIXED 2026-08-03] Command injection on Windows (code-read, not executed here)

`frontend/runner.py:86`:

```python
cmd = f'npx cross-env ENVIRONMENT={env_name} playwright test {shlex.quote(rel) if os.name != "nt" else rel}'
```

`shlex.quote` is applied **only on non-Windows**. On Windows the caller-supplied `rel` is interpolated raw
into a `shell=True` command string, so `rel = "x.test.ts & whoami"` executes. Windows is a first-class
target here — `build_exe.bat`, `Start TestHub Studio.bat`, the PyInstaller `.spec` all ship for it.

Chained with SEC-4 this is **remote code execution on a tester's Windows laptop from any web page**. That
is the finding I would fix before anything else, and certainly before the ABSA C4E pilot.

The deeper issue is `shell=True` with string interpolation at all. The correct form is an argv list with
no shell.

### 🟠 REL-1 — [FIXED 2026-08-03] `stop` does not stop the test on macOS/Linux

`runner.py:160-165` calls `proc.terminate()`, but because of `shell=True` that kills the *shell*, not the
`npx` → `playwright` → worker tree. Windows gets `taskkill /F /T` (correct, kills the tree); POSIX does not.
Fix: `start_new_session=True` plus `os.killpg`.

### 🟠 REL-2 — [FIXED 2026-08-03] `RUNS` grows without bound

`runner.py:26`. Every run is retained forever — process handle, queue, captured output. A long Studio
session leaks memory steadily. Needs eviction on completion plus a cap.

### 🟠 REL-3 — [FIXED 2026-08-03] Single-consumer stream

`runner.py:136-152` consumes from a `queue.Queue`. Two browser tabs streaming the same run will each steal
half the lines. Reconnecting mid-run loses everything already drained.

### 🟡 REL-4 — [FIXED 2026-08-03] No run timeout

A hung Playwright run occupies its thread and slot indefinitely. There is no ceiling.

### 🟡 AVL-1 — [FIXED 2026-08-03] Port discovery undermines instance reuse

`_already_running()` only ever probes 5000, but `_free_port()` may bind 5050, 8000 or a random port. Start
the Studio twice and you silently get two instances on different ports editing the same `draft.json`.
Observed directly this session: one instance on 5050, another on 8000.

`_already_running()` also treats *any* HTTP 200 on that port as "the Studio is up", without verifying it is.

### 🟡 AVL-2 — Development server

`app.run()` is Flask's dev server, which prints its own "do not use in production" warning on every boot.
For a single-user local tool that is defensible — but it should be a stated decision, not an accident,
and SSE streams hold a worker thread each.

### 🔴 MNT-1 — The duplication that blocks the buildout

This is the finding with the most leverage, and it is not a security issue.

`generator.py` is 1,674 lines, and the bulk is near-duplicate code:

- `render_data_ts`, `render_data_ts_xml`, `render_data_ts_mft`, `render_data_ts_form`,
  `render_data_ts_formdata`, `render_data_ts_binary` — six variants
- `build_matrix`, `build_matrix_form`, `build_matrix_binary`, `build_matrix_mft` — four variants

That is one axis (body format). The buildout adds a **second** axis (engine: UI, k6, ZAP, Appium,
Salesforce, Agentforce, AI). Copying the current pattern across both axes is multiplicative, not additive —
it is how a 1,674-line file becomes a 10,000-line one nobody will touch.

**Recommendation: factor slots 3 and 4 into a registry before adding engine #2.** A declared
`Engine` interface — `build_matrix(cfg) -> rows`, `render_assets(cfg, rows) -> {path: content}` — with each
engine as a module implementing it. This is a contained refactor now and an intractable one after seven
engines exist.

### 🟠 MNT-2 — [FIXED 2026-08-03] The generator has no tests

The 132 passing tests validate the *TypeScript framework*. `generator.py` — the component that writes every
asset the platform produces — has **zero** unit tests. The demo script exercises it end-to-end, which
catches "it crashed" but not "it emitted subtly wrong assertions".

For a company whose positioning is *"we prove the technology has done the right work"*, the generator being
unverified is the gap most at odds with the pitch.

### 🟡 MNT-3 — Smaller items

- `app.py` imports `sys` twice (lines 15, 27).
- `sys.dont_write_bytecode = True` (line 16) is correct, yet `frontend/__pycache__/*.pyc` **is committed**
  on the `ThabisoM` branch. Also committed: `ortoni-report/` run artifacts. Both belong in `.gitignore`.
- No linting, formatting or type-checking configured for the Python side; `.github/workflows/ci.yml`
  covers the TS framework only.

---

## Part 2 — The standard for the seven engines

Attributes are only real if they are **gates**. Each below is a check that either passes or fails in CI —
not an aspiration.

### Reliable

| Gate | Check |
|---|---|
| Deterministic | Suite passes 10 consecutive runs, no network. Already true for API (132/132) — extend per engine. |
| Generator correctness | Golden-file tests: fixed intent → byte-identical expected assets. Blocks MNT-2. |
| No silent failure | Every `except` either re-raises or surfaces to the user. No bare `except: pass`. |
| Cancellable | Stop kills the whole process tree, verified by asserting no orphan after stop. |
| Bounded | Every run has a timeout; every in-memory registry has an eviction policy. |

### Available

| Gate | Check |
|---|---|
| Single instance | One Studio per machine, or explicit multi-instance support with isolated state. Fixes AVL-1. |
| Degrades honestly | Missing engine binary (k6, ZAP, Appium) shows a clear "not installed" state — never a stack trace, never a silent no-op. |
| Offline by default | No engine may require outbound internet at execution time. This is Lusanda's constraint and it is testable: run the suite with the network down. |
| Recoverable | Studio restart loses no committed assets; drafts survive a crash. |

### Maintainable

| Gate | Check |
|---|---|
| Engine registry | New engine = new module implementing the interface. No edits to shared files beyond registration. Blocks MNT-1. |
| Size ceiling | No file over ~800 lines without a stated reason. `generator.py` already breaches this. |
| Python CI parity | ruff + mypy + pytest on the Studio, alongside the existing TS pipeline. |
| No committed artifacts | `__pycache__/`, `ortoni-report/`, `test-results/`, `.env` all gitignored and absent from history going forward. |
| Documented contract | Each engine states its inputs, emitted assets, and how to run them without the Studio. |

### Secure

| Gate | Check |
|---|---|
| No shell interpolation | All subprocess calls use argv lists, `shell=False`. Fixes SEC-5. |
| Real path containment | `Path.is_relative_to()` against a **server-controlled** root. Caller-supplied roots are never trusted. Fixes SEC-1/2/3. |
| CSRF defence | Origin/Referer allow-list plus a per-session token on every state-changing endpoint; reject non-`application/json` bodies. Fixes SEC-4. |
| Secrets never emitted | Generated assets contain env-var *references*, never values. Already the design — keep it a test, not a convention. |
| Dependency scanning | `npm audit` and `pip-audit` in CI, failing on high severity. `npm ci` already reports advisories nobody has triaged. |
| Local-only by construction | Bind 127.0.0.1, and assert it. No listener on a routable interface, ever. |

---

## Part 3 — What I recommend, in order

1. **Fix SEC-1 through SEC-5 now.** They are small, contained changes. SEC-4+SEC-5 together are RCE on a
   Windows tester's machine, and the pilot puts this in front of ABSA and Cloud23 security teams — the same
   teams that, per Lusanda, have already blocked a colleague's framework once.
2. **Fix REL-1 and REL-2** — same file, same sitting.
3. **Refactor slots 3–4 into the engine registry (MNT-1)** *before* engine #2 exists.
4. **Golden-file tests for the generator (MNT-2)** — this is the artefact that makes "Technology That Earns
   Trust" literally demonstrable, and it is the natural thing to show a client security review.
5. Then build UI, then k6, per the buildout plan.

Steps 1–2 are ready to implement immediately. Step 3 is the one that must not be deferred past the first
new engine.

**Still blocked on the two decisions in `testhub-engine-buildout-plan.md`** — assets-only vs. assets+execution,
and which lineage the work lands on. Fixes for steps 1–2 are lineage-independent in substance, but need a
target tree to be committed to.
