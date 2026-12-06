# Burn queue

Required by cursor-usage GitHub soak. Unchecked lines are the todo list — top-down, one per agent pass.

## Where it lives

Put this file at:

```text
.cursor-usage/BURN-QUEUE.md
```

(Legacy root `BURN-QUEUE.md` still works if it has open items.)

## Rules

- Open work = `- [ ] …`
- Done work = `- [x] …` (soak checks the box after a successful slice)
- Prefer a concrete file path in the line so the agent knows what to touch
- Optional: mention `#123` to close that GitHub Issue when the line is done
- Do not invent a second queue format

## Example

- [ ] src/foo.ts — fix null check on bar
- [ ] README.md — document the burn queue folder (#12)
