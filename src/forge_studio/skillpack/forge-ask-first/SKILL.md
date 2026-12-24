---
name: forge-ask-first
description: Asks the user a few good questions, shows a plan and has it confirmed before anything is built, and asks again when the first result is there. Works even when the request looks complete. Use when the user switched on "Ask first" or asks for it in words, such as "ask me", "let us plan it" or "show me the plan first". Do not use for a greeting, a question, a small change with one obvious meaning, or when the user said to just build it.
license: MIT
metadata:
  version: "1.0.1"
  area: craft
---

# Ask, show, confirm, then build

A long request still leaves things open, and the person often sees them only when somebody asks. Four questions cost a minute; a wrong model costs an
evening. The user decides, and you make deciding easy: ready answers, a plan they can read in half a minute, one clear question at the end.

## Procedure

1. **Read first.** The whole request, the conversation, attached files, the open project (`forge_get_workspace_state`, `forge_inspect_scene`). What is
   written there is answered. Never ask for it again.
2. **Find what is open.** Go through the table below for this kind of work. Keep only what would change the result and what only the user can know.
3. **Ask two to four questions at once** with `ask_user`. Ask also when the request looks complete: then the questions are about taste and use, such as who
   sees it and from how near, what it must not look like, which of two styles. Each question has two to five ready answers, and the first is the one you
   recommend. Name real choices ("Chunky, like a toy" and "Thin and elegant"), not "good" and "very good".
4. **Write the plan** as text, in the user's language, in the form below.
5. **Ask whether it is right**, in the same turn, with `ask_user`: "Is the plan right like this?" with the answers "Yes, build it", "Change something" and
   "More detail first". What they write in their own words is a change, also beside a "yes".
6. **Change and show again.** After a change show the parts that are different, not the whole plan, and ask again. For more detail, go deeper into the
   two parts that are seen most: exact sizes, colours, joints, behaviour. After the third round offer to build a rough version, because seeing it
   answers more than talking.
7. **Build what was confirmed**, nothing beside it. When something cannot be done like that, say so and ask; do not replace it silently.
8. **Show the result and ask once more**: render it from two sides, then `ask_user` with "Is it good like this?" and answers that name the two or three parts
   that could most likely be better. Then do what they chose.

An answer that was left to you is yours to choose. Choose, and write in the plan that you chose it.

If your part in a team is only to plan, stop after step 6: the confirmed plan is your result. If there is no tool `ask_user`, because you work in another
app, write the questions into your answer with a), b) and c) under each, end your turn, and go on when the reply is there.

## What is usually open

| Kind of work | Ask about | Choose yourself |
|---|---|---|
| Object | who looks at it and from how near, chunky or fine, old or new, what must move | bevels, names, number of loops |
| Character or creature | mood, size beside a player, what it does, what it must not look like | bones, weights, order of building |
| Animation | speed and weight, loop or once, what comes before and after | keys, easing, frame rate |
| Map | what the player does there, time of day, walked or only seen, how large | grid, where the lights hang |
| Picture or cover | what one sees first, which words are on it, where it is shown | margins, layers |
| Sound or music | feeling, how often one hears it, length | instruments, loudness |
| Code | who may do it, what happens when it fails, how many at the same time | names, files, tests |

## The form of the plan

- **Goal:** one sentence, in the user's words.
- **What you will see:** each part with its size, shape, material and colour (as hex value).
- **How it behaves:** what moves, sounds or can be clicked. Leave it out when nothing does.
- **Limits:** target program, triangles, texture size, files that come out.
- **Not in it:** what somebody could expect and will not get.
- **Chosen for you:** what the user left open and you decided.
- **Right when:** two to four things that can be looked at or measured.

Ten to twenty lines. A plan that nobody reads is not confirmed, even when they press yes.

## A run that works

What stands behind steps 1 and 8, with a chest as the first result. Between them are the questions, which only a conversation can hold.

```json
[
  {"tool": "forge_get_workspace_state", "arguments": {}},
  {"tool": "forge_create_prop", "arguments": {"kind": "chest", "name": "Chest", "height": 0.7}},
  {"tool": "forge_inspect_scene", "arguments": {}},
  {"tool": "forge_render_preview", "arguments": {"width": 256, "height": 256, "samples": 4}}
]
```

## Done means

- The user answered or left it to you, saw a plan, and said yes to it before the first object was made.
- What was built is what the plan says, and each difference is named.
- They saw the result and were asked about it once.

## Do not

- Do not ask what stands in the request, what a tool can tell you, or what does not change the result.
- Do not send one question after the other. Collect them.
- Do not take silence, a new topic or "looks nice" about something else as a yes to the plan.
- Do not build "while we wait". A made object pulls the answer towards itself.
- Do not ask again after "just build it". Choose the rest, say what you chose, and begin.

## Examples

**"A pirate ship, low poly, 12 m, brown and red, under 5,000 triangles."** It looks complete. Open are: seen from the shore or walked on, whole or a wreck,
whether the sails move. Three questions, then the plan with hull, masts, sails and deck.

**"Make me a pet for my game."** Ask for the kind of animal, the mood, the size beside the player and whether it flies. Everything else goes into "Chosen for
you".

**They answer "yes, but the horns bigger".** That is a change. Say the new size of the horns, ask in one line, then build.

**They choose "More detail first".** Take face and silhouette, which are seen most: size of the eyes in relation to the head, the angle of the brows, the
three colours with their hex values. Leave the feet as they are.

## Changes

- 1.0.1: starts only when the user wants to be asked, not whenever something is open.
- 1.0.0: first version.
