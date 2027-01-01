---
name: AI task
about: One pull request of work on one pipeline, which AI can do alone.
title: "[AI] <pipeline>: <skill>"
labels: ai-task
---

<!-- An agent may build this with nobody to ask, so it must stand on its own. Anything it can't do, such as granting
     access or changing standards/, goes in its own human task. -->

**Pipeline:** <!-- its folder name -->
**Skill:** <!-- build-ingest, profile-data, build-transform or build-export -->
**Needs:** <!-- such as "#12 merged, #13 built, #14 closed", or "none". merged: a pull request. built: a ticket whose
     open pull request has run in dev. closed: a ticket -->

## Goal

<!-- One or two sentences: what this adds, and why it's needed -->

## Scope

<!-- Which section of the pipeline's README to build. Link to it, don't repeat its business rules. For a change or a fix,
     say which rules, tables or files. -->

## Acceptance criteria

- [ ] Every business rule in scope has a status in the pull request
- [ ] <!-- Something else a reviewer can check, such as a target for cost or coverage if the owner set one -->

## Out of scope

<!-- What to leave alone, such as another step or a later ticket, or "None" -->
