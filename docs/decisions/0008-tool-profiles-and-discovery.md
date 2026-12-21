# ADR 0008: tool profiles and discovery tools

- Status: accepted (hub Phase 3, 2026-12-21)
- Deciders: project maintainers

## Context

The registry passed fifty tools and grows with every phase. The list is sent to the model by most clients, and several
clients limit it or choose badly from long ones. Hiding tools without a way to reach them would make Forge weaker.

## Decisions

1. **A profile is a list of names** (`profiles.py`). Tools keep their single definition in the registry.
2. **Discovery is part of every profile**: search, explain, recommend, capabilities, workspace state, and
   `forge_call_tool`, which runs a hidden tool. `full` leaves the dispatcher out, since nothing is hidden there.
3. **`forge_call_tool` goes through the same runner** as a direct call: same validation, limits, path policy and log.
   Tools marked destructive need `confirm=true`, because the client's own confirmation only sees the dispatcher.
   A tool that announces changed lists at run time (`tools/list_changed`) was the alternative; client support for it
   could not be checked, so nothing depends on it.
4. **Defaults differ on purpose.** `forge connect` writes `core` into new entries, as a person is choosing at that moment.
   A bare `serve` stays `full`, so existing configurations and scripts see no change.
5. **The planner is a table of rules**, not a model: the same goal always gives the same plan, and it says what Forge cannot
   do instead of guessing.
6. **A profile is not a permission.** Access control belongs to the gateway (ADR 0007).

## Consequences

- A new tool is hidden from the short profiles until it is added to one; it is always in `full` and in search results.
- A client that asks before destructive tools asks for every `forge_call_tool`, which is the safe direction to be wrong in.
- `forge_list_skills` and `forge_get_skill` arrive with the skill pack; until then they do not exist.
