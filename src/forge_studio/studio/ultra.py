"""Ultra Code: a lead divides the work, several agents do it at the same time, two others check it.

The app keeps the order, not a model: who may start, how many at once, that everything is reviewed
and tested, and when it ends.
"""

from __future__ import annotations

import asyncio
from collections.abc import Sequence
from itertools import cycle
from typing import TYPE_CHECKING, Any

from forge_studio.studio import crew
from forge_studio.studio.conversations import AGENT_NAMES, Agent, Message, Role, Task

if TYPE_CHECKING:
    from forge_studio.studio.runs import Run, Runs

MAX_TASKS = 8
DIVIDE = """\
Divide the user's request into tasks for these agents: {agents}. At most {parallel} of them work at
the same time. Look at the scene or the files first when that helps you to divide the work well.

- Use as few tasks as the request needs, {most} at most. One is fine for something small.
- Every task must be clear without the others: say what to make, sizes, names of objects or files,
  and how to tell that it is right.
- Tasks that change the same object or the same file must follow each other: name the earlier ones
  in `after`. Tasks that do not depend on each other run at the same time.
- If something has to exist before anything else, such as the project, make it the first task and
  let the others come after it.
- Roles: "planner" works out a design in words, "builder" makes and programs. Reviewing and testing
  follow by themselves; do not make tasks for them.
- When their newest message asks for nothing to be made or changed, such as a question, just answer
  it and leave the list empty.

Say in one or two sentences to the user how you divide the work. Then end with this JSON in a code
block and nothing after it:
```json
{{"tasks": [{{"id": "a", "title": "a few words", "role": "builder", "agent": "{example}",
"brief": "what to do", "after": []}}]}}
```"""
TASK = """\
Do this task of the lead and nothing else:

{title}
{brief}

{others}Other agents have the other tasks. Leave their objects and files alone. End with one or two
sentences on what exists now, with the exact names, because the next agents build on them."""
FIX = """\
The review or the tests asked for changes. Make every change that was asked for, and nothing else.
End with one or two sentences on what you changed."""
CHECK = """\
All tasks have ended. Check the whole result against the user's request, not just one task."""
JOIN = """\
All work has ended. Tell the user what exists now, how the parts fit together, what the review and
the tests found, and what is missing or was not tested. Go only by what is in the conversation. Do
not write JSON."""


def read_tasks(data: dict[str, Any] | None, pool: Sequence[Agent]) -> list[Task]:
    """The lead's list, with everything that would not work taken out."""
    listed = data.get("tasks") if data else None
    tasks: list[Task] = []
    if not isinstance(listed, list):
        return tasks
    turns = cycle(pool)
    names = {n.lower(): a for a in pool for n in (a, AGENT_NAMES[a])}
    for item in listed[:MAX_TASKS]:
        if not isinstance(item, dict) or not str(item.get("brief") or "").strip():
            continue
        brief = str(item["brief"]).strip()[:4000]
        id_ = str(item.get("id") or len(tasks) + 1)[:40]
        if any(t.id == id_ for t in tasks):
            continue
        role = item.get("role")
        after = item.get("after")
        known = {t.id for t in tasks}  # only earlier tasks, so nobody waits in a circle
        tasks.append(Task(
            id=id_, title=str(item.get("title") or brief)[:80], brief=brief,
            role="planner" if role == "planner" else "builder",
            agent=names.get(str(item.get("agent")).lower()) or next(turns),
            after=[a for a in map(str, after) if a in known] if isinstance(after, list) else [],
        ))  # fmt: skip
    return tasks


async def work(runs: Runs, run: Run) -> None:
    pool = list(run.engines)
    team = run.preferences.team
    first = team.planner if team.planner in pool else pool[0]
    parallel = run.preferences.ultra.parallel
    order = DIVIDE.format(
        agents=", ".join(AGENT_NAMES[a] for a in pool), parallel=parallel, most=MAX_TASKS,
        example=AGENT_NAMES[pool[-1]],
    )  # fmt: skip

    no_wish = False  # a question, for example: it is answered, and there is nothing to divide

    def divide(message: Message) -> None:
        nonlocal no_wish
        data = crew.take_data(message)
        message.tasks = read_tasks(data, pool)
        no_wish = data is not None and data.get("tasks") == []
        if no_wish:
            message.role = None

    lead = await runs.turn(run, first, "lead", order=order, finish=divide)
    if lead is not None and not lead.tasks and not no_wish:
        again = "There was no usable list of tasks in your last answer.\n\n" + order
        lead = await runs.turn(run, first, "lead", order=again, finish=divide)
    if lead is None or no_wish:
        return
    if not lead.tasks:  # still nothing: one agent does all of it, and the board says so
        lead.tasks = [
            Task(id="1", title="Everything", role="builder", agent=pool[-1],
                 brief="Carry out the user's whole request.")
        ]  # fmt: skip
        runs.tell_tasks(lead)
    await _do_all(runs, run, lead, parallel)
    if not any(t.status == "done" for t in lead.tasks):
        return
    await _validate(runs, run, pool, parallel)
    if await runs.turn(run, first, "lead", 2, order=JOIN) is not None:
        runs.count("ultra")


async def _do_all(runs: Runs, run: Run, lead: Message, parallel: int) -> None:
    tasks = {t.id: t for t in lead.tasks}
    working: dict[asyncio.Task[Message | None], Task] = {}
    try:
        while True:
            for task in tasks.values():
                before = [tasks[a].status for a in task.after]
                if task.status != "waiting":
                    continue
                if any(s in ("failed", "skipped") for s in before):
                    task.status = "skipped"
                elif all(s == "done" for s in before) and len(working) < parallel:
                    task.status = "working"
                    others = list(working.values())
                    working[asyncio.create_task(_do(runs, run, task, others))] = task
            runs.tell_tasks(lead)
            if not working:
                break
            ended, _ = await asyncio.wait(working, return_when=asyncio.FIRST_COMPLETED)
            for one in ended:
                working.pop(one).status = "done" if one.result() else "failed"
    finally:  # stopped: nobody goes on alone
        for one in working:
            one.cancel()
        await asyncio.gather(*working, return_exceptions=True)
        for task in tasks.values():
            if task.status in ("waiting", "working"):
                task.status = "skipped"
        runs.tell_tasks(lead)
        runs.save(run.conversation)


async def _do(runs: Runs, run: Run, task: Task, others: list[Task]) -> Message | None:
    now = "".join(f"- {t.title}\n" for t in others)
    order = TASK.format(
        title=task.title, brief=task.brief,
        others=f"Going on at the same time:\n{now}\n" if now else "",
    )  # fmt: skip
    return await runs.turn(run, task.agent, task.role, order=order, task=task)


async def _validate(runs: Runs, run: Run, pool: list[Agent], parallel: int) -> None:
    """Review and test; what they ask for is changed and checked again."""
    team = run.preferences.team
    reviewer = team.reviewer if team.reviewer in pool else pool[0]
    tester = next((a for a in pool if a != reviewer), reviewer)
    builder = team.builder if team.builder in pool else pool[-1]
    for number in range(1, team.rounds + 1):
        pair: tuple[tuple[Agent, Role], ...] = ((reviewer, "reviewer"), (tester, "tester"))
        turns = [runs.turn(run, a, role, number, order=CHECK) for a, role in pair]
        if parallel > 1:
            async with asyncio.TaskGroup() as group:
                jobs = [group.create_task(t) for t in turns]
            said = [j.result() for j in jobs]
        else:
            said = [await t for t in turns]
        wants = any(m is not None and m.verdict == "changes" for m in said)
        if not wants or number == team.rounds:
            return
        if not await runs.turn(run, builder, "builder", number + 1, order=FIX):
            return
