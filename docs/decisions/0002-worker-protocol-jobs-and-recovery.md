# ADR 0002: worker protocol, jobs and crash recovery

- Status: accepted (Phase 1)

## Worker protocol

- Transport: TCP on `127.0.0.1`, ephemeral port chosen by the server; the worker connects back.
- Framing: 4-byte big-endian length, then a UTF-8 JSON-RPC 2.0 message. Frames above
  `worker.max_frame_mb` are rejected.
- Handshake: the first message from the worker is `rpc.hello` carrying the one-time token; any
  other first message or a wrong token closes the socket.
- Commands are registered in `blender_runtime/registry.py` by name (`modeling.create_primitive`,
  `export.asset`, `render.preview`, ...). There is **no** command that evaluates code, runs a
  shell or accepts a script; unknown names fail with `UNKNOWN_COMMAND`.
- Defence in depth: the worker re-checks every path against `FORGE_ALLOWED_ROOTS` (`fsguard.py`)
  even though the server already validated it.
- Exit: the worker exits by itself when the server connection drops (verified with SIGKILL of the
  server: no orphan worker).

## Jobs

Slow operations (render, export) are jobs persisted in SQLite. States:
`queued -> running -> succeeded | failed | cancelled | timed_out`, enforced by
`ALLOWED_TRANSITIONS`; a terminal state never changes. `wait=true` (default) returns when the job
ends or after the call's `timeout_s`; in the second case the result is `ok` with the job still
`running`, and the client polls `forge_get_job_status` (`wait=false` returns immediately). If the MCP
request itself is cancelled while waiting, the job is cancelled too (implemented; no automated test). `forge_cancel_job` sends `rpc.cancel` and,
if the command has not stopped within `worker.cancel_grace_s`, kills the worker; it restarts on the
next call. A Cycles render does not check for cancellation, so in practice it is killed.

## Autosave and recovery

- After each mutating tool the live scene is saved to `tmp/autosave.blend` of the active project,
  throttled to one write per `worker.autosave_min_interval_s` (default 2 s).
- A throttled mutation is **remembered** (`_autosave_pending`) and flushed before the next render or
  export job, the two operations that can be cancelled or time out and so restart the worker.
  Found by `test_cancelling_a_render_stops_it_and_the_server_keeps_working`: before the flag
  existed, two edits inside one throttle window left the autosave one edit behind.
- After a worker restart the scene is restored from the autosave, else from the last saved
  `.blend`, else it starts empty.
- Remaining exposure: a worker that crashes on its own (not through our cancel path) can lose edits
  made since the previous autosave (up to `autosave_min_interval_s` of work, plus whatever the
  failing command was doing). SIGKILL of the *server* does not corrupt the database (SQLite WAL).
- Deleting objects first writes a backup of the live scene to `backups/`.
