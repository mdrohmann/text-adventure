---
name: pr-description
description: >
  Defines the required structure for pull request descriptions in this repo. Use
  this whenever opening, creating, or drafting a PR here — including as part of
  a `git push` + `gh pr create` flow, the
  commit-push-pr skill, or when asked to "write a PR description", "draft
  the PR body", or revise an existing PR's description. Trigger this even
  if the user just says "open a PR" without mentioning structure — the four
  sections below (who/why, human requirements, key decisions, token usage)
  are mandatory and must appear in this order before any other PR content
  like a test plan.
---

## Why this exists

A PR here is often read later by someone who wasn't watching Claude work —
sometimes not by a human at all until well after the fact. The description
is the only artifact that carries that missing context forward. Four things
tend to go missing by default: who the change is actually for, what's still
left on a human's plate, which non-obvious calls got made along the way,
and how expensive the work was to produce. This skill exists to make sure
those four things are never skipped.

## Required structure

Every PR description in this repo follows this order. If a section
genuinely doesn't apply, say so explicitly (e.g. "None — ready to merge as
is") rather than dropping it — that tells the reader it was considered, not
forgotten.

**1. Opening line(s) — who this is for, and why**

Before anything else, state plainly who the PR is for (a specific person,
"future me", "whoever picks up the checkpoint loader next") and why it's
needed now — the actual trigger: a bug someone hit, a feature that was
asked for, a limitation discovered while building something else. One or
two sentences, no header — this is the first thing in the body.

**2. `## Human-provided requirements`**

Everything a human has provided that the model didn't have to infer.
The idea is to make sure the reviewer knows what was explicitly asked for, and
can make suggestion on what they think was missing in the spec or prompts. This
includes also non-requirements that were explicitly stated, like "don't do X" or
"avoid Y".

**3. `## Key decisions`**

The most consequential choices made without explicit instruction —
architecture or design tradeoffs, ambiguity resolved unilaterally, anything
a reviewer should specifically double-check because the user never spelled
it out. Order by how costly it would be if the call was wrong. If the task
was fully spec'd and nothing was left to judgment, write "No non-obvious
decisions — implementation followed the spec directly."

**4. `## Token usage`**

A rough sense of what the work cost in context — order of magnitude is
enough ("~40k tokens", "light, single-file change", "heavy — several large
file reads and a couple of false starts") — plus at least one concrete way
to reduce it next time: a smaller diff, more targeted reads instead of
broad exploration, reusing findings instead of re-deriving them, splitting
the task into smaller PRs. The point is to build a habit of noticing waste,
so name something specific rather than "will be more careful."

## Template

```markdown
<Who this is for and why it's needed — 1-2 sentences, no header>

## Human-provided requirements
- ...

## Key decisions
- ...

## Token usage
...
```

Anything else the PR needs — test plan, screenshots, checklist — goes
*after* Token usage, not before. These four elements always come first.

## Notes

- Keep every section tight: a few bullets, not paragraphs. A reviewer
  should be oriented in under 30 seconds.
- This applies to the PR description body only (what `gh pr create --body`
  or the GitHub UI description field receives) — not commit messages.
