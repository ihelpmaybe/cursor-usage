# Burn queue

Required by cursor-usage GitHub soak. Unchecked lines are the todo list — top-down, one per agent pass.

## Rules

- Put this file at the **repo root** as `BURN-QUEUE.md` (copy from this example).
- Open work = `- [ ] …`
- Done work = `- [x] …` (soak checks the box after a successful slice).
- Prefer a concrete file path in the line so the agent knows what to touch.
- Optional: mention `#123` to close that GitHub Issue when the line is done.
- Do not invent a second queue format. Issues alone are not enough.

## Example

- [ ] slots/01.md — fill slot 01, set status done
- [ ] slots/02.md — fill slot 02, set status done
- [ ] fix README typo in Quick start (#12)
