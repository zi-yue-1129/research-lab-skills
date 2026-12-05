# research-lab-skills — Project Routing Rules

## Research Mode Routing

Active mode is declared by `/mode <name>`. When a mode is active, use it to adjust
which skills to prioritize and how session endings are handled.

| Mode | Primary Skills | Do NOT auto-trigger |
|------|---------------|---------------------|
| `exp` | `research-log` (Full mode) | deep-research, academic-pipeline |
| `daily` | none (freeform) | deep-research, academic-pipeline |
| `explore` | `deep-research` | academic-pipeline |
| `report` | `report-slides` | academic-pipeline |
| `publish` | `academic-pipeline` | — |

**Rules:**

- **exp**: Run `git_context.py` silently at mode start. On `/mode end`, draft a Full-mode
  research-log entry pre-filled with git diff bullets and git HEAD.

- **daily**: Lightweight notes only. Do NOT invoke deep-research or academic-pipeline
  unless the user explicitly asks. On `/mode end`, draft a minimal log entry asking
  for reading topics and key insights.

- **explore**: Route first to `deep-research`. When deep-research produces a report,
  offer `/mode end` to draft a log entry extracting the Research Question and key findings.
  Sub-modes (systematic-review, lit-review, fact-check) get their own templates — see
  `skills/research-mode/references/mode_templates.md`.

- **report**: Route to `report-slides`. After deck generation, suggest `/mode end` to
  log the slide deck paths and audience. If the deck teaches a topic (a course
  lecture or tutorial) rather than reporting the user's own research progress,
  route to `lecture-slides` instead.

- **publish**: Route to `academic-pipeline`. After each stage completes, offer `/mode end`
  to log the stage status. `/ars-*` commands automatically activate publish mode (Phase 3).

**If no mode is active:** apply the Academic Research Skills Routing Discipline below.

---

## Profiles

Conventions that belong to one person, course, lab, field, venue, or language
live in a named **profile**, never in a skill's core. A profile is orthogonal
to both kinds of mode above: modes say which task or phase, a profile says
whose conventions.

- `/profile` commands and resolution: `skills/research-profile/SKILL.md`.
- Registry of shipped profiles: `PROFILE_REGISTRY.md`.
- With no profile active, every skill uses its general core defaults.
- Profile names describe what the profile does; never name a person, school,
  lab, course, or paper. Example text inside a profile is de-identified too.
- A profile never overrides an IRON RULE, integrity gate, or citation requirement.

---

## Installation

Skills installed here are available globally after `bash install.sh`.
To install locally only: `bash install.sh --local`

---

## Academic Research Skills Routing Discipline (v3.9.2)

**Routing precedence:** This section runs BEFORE Routing Rules 1-5. Once this section settles on a destination, Rules 1-5 apply within that destination's skill family.

**Step 0 — Escape hatch check (before any classification):** If the user's first message begins with `[direct-mode]` (case-insensitive byte-0 token, optionally preceded by whitespace/newlines that are stripped on parse), record this fact, strip the prefix and surrounding whitespace from the message, and skip directly to **Step 1 explicit-intent handling** on the stripped content. The literal `[direct-mode]` is NOT passed through to the dispatched agent. If the stripped message itself has no clear skill named, Step 1 falls through to Step 3 clarification (the escape hatch bypasses cross-phase clarification (Step 2), not all routing).

Otherwise, classify the user's input:

1. **Explicit clear intent** — user invokes a specific skill via `/ars-*` slash command, or uses an unambiguous trigger keyword that maps to a single skill (e.g., "lit-review this", "review my paper", "draft an abstract"):
   → Route directly; no clarification, no orchestrator detour.

2. **Cross-phase materials detected** — user provides artifacts spanning ≥ 2 pipeline phases without naming a specific skill (e.g., pre-written abstract + pre-collected literature; full draft + reviewer comments + bibliography):
   → **Clarify**. Do NOT auto-route to a single-phase agent. List candidate workflows as a-d options in markdown body (NOT via AskUserQuestion tool). See `shared/protocols/intent_clarification_protocol.md` for the message template.
   → Reason: clarification is the safest action when materials don't unambiguously identify intent.

3. **Ambiguous intent, no materials** — user provides no artifacts and no clear request:
   → Clarify per `shared/protocols/intent_clarification_protocol.md`.

## Routing Rules

1. **academic-pipeline vs individual skills**: academic-pipeline = full pipeline orchestrator (research → write → integrity → review → revise → final integrity → finalize). If the user only needs a single function (just research, just write, just review), trigger the corresponding skill directly without the pipeline.

2. **deep-research vs academic-paper**: Complementary. deep-research = upstream research engine (investigation + fact-checking), academic-paper = downstream publication engine (paper writing + bilingual abstracts). Recommended flow: deep-research → academic-paper.

3. **deep-research socratic vs full**: socratic = guided Socratic dialogue to help users clarify their research question. full = direct production of research report. When the user's research question is unclear, suggest socratic mode.

4. **academic-paper plan vs full**: plan = chapter-by-chapter guided planning via Socratic dialogue. full = direct paper production. When the user wants to think through their paper structure, suggest plan mode.

5. **academic-paper-reviewer guided vs full**: guided = Socratic review that engages the author in dialogue about issues. full = standard multi-perspective review report. When the user wants to learn from the review, suggest guided mode.

6. **research-project-init vs deep-research socratic**: research-project-init = scopes a *project* (problem statement, scope, exclusions, contributions, constraints, resources, milestones, success/stop conditions, risks, ethics) and registers it in agent-state, without sharpening any research question or doing research. deep-research socratic = sharpens a *single* research question (FINER scoring, methodology blueprint) once one exists. When the user's request is about project-level scope/governance rather than one question, prefer research-project-init; when it's about clarifying one question, prefer deep-research socratic (unchanged default). Recommended flow: research-project-init → deep-research (socratic/full).

7. **natural-prose vs writing-voice**: natural-prose = removes machine-typical patterns (stock phrases, inflated claims, uniform rhythm, list-heavy structure) for any author, with a facts gate. writing-voice = applies one prescriptive voice from the active profile. When a reader says a draft "sounds like AI" (太有AI味), route to natural-prose; when a profile voice is active, apply it first, and its rules win on style while both skills' guardrails hold.

## Key Rules

- All claims must have citations
- Evidence hierarchy respected (meta-analyses > RCTs > cohort > case reports > expert opinion)
- Contradictions disclosed with evidence quality comparison
- AI disclosure in all reports
- Default output language matches user input, unless the active research profile's `language` axis says otherwise

## Full Academic Pipeline

```
research-project-init (optional)
  → deep-research (socratic/full)
    → academic-paper (plan/full)
      → integrity check (Stage 2.5)
        → academic-paper-reviewer (full/guided)
          → academic-paper (revision)
            → academic-paper-reviewer (re-review, max 2 loops)
              → final integrity check (Stage 4.5)
                → academic-paper (format-convert → final output)
                  → Process Summary + AI Self-Reflection Report
```

- **Suite version**: 2.0.0

## Versioning (agents: do this in every PR)

Full rules: `CONTRIBUTING.md`, "Versioning". In short:

- **Changed anything under `skills/<name>/`?** Run
  `python3 scripts/tooling/bump_version.py skill <name> <patch|minor|major>`
  once per skill per PR, and add a line under `## [Unreleased]` in
  `CHANGELOG.md`. major = default behavior changes or something is
  renamed/removed; minor = new capability, old usage unchanged; patch = fixes,
  wording, docs, paths.
- Before opening the PR, `python3 scripts/tooling/bump_version.py status` must
  report no problem. CI runs the same gate (`check_skill_version_bump.py`).
- Never edit a version string by hand, and never bump the **Suite version**
  unless the user asks for a release; then run
  `python3 scripts/tooling/bump_version.py release` in its own PR. Merging it
  tags and publishes the GitHub Release automatically.
- New skill: add its row to the Skills Overview table below, then run the
  `skill` command (it starts at 1.0.0).

## Skills Overview

| Skill | Description |
|-------|-------------|
| `research-project-init` v1.0.0 | Project scoping (upstream of deep-research) |
| `deep-research` v2.10.0 | Research engine |
| `academic-paper` v4.0.0 | Paper writer |
| `academic-paper-reviewer` v1.11.0 | Peer reviewer |
| `academic-pipeline` v3.11.2 | Pipeline orchestrator |
| `natural-prose` v1.0.0 | Audit/revise machine-sounding prose; `en`/`zh` pattern packs; facts gate |
| `writing-voice` v2.0.0 | Draft or revise in the active profile's voice; calibrate voices from manuscript edits |
| `report-slides` v1.1.0 | Research progress decks (SVG/PPTX) with the `deck_quality` gate |
| `lecture-slides` v1.0.0 | Teaching decks (course lectures, tutorials); course styles are named presets, e.g. `zh-classroom` |
| `research-log` v1.1.0 | Experiment journal: entries, index, milestones, history search |
| `research-mode` v1.1.0 | `/mode` session dispatcher and end-of-session log drafts |
| `research-profile` v1.0.0 | Named profiles (`/profile`): voice, language, field, venue, slides |
| `agent-state` v1.0.0 | Records agent runs, questions, claims and evidence in `.research/` |
| `resource-resolver` v1.0.0 | Maps resource roles to project paths (`.research/workspace.yaml`) |

## Handoff Protocol

### research-project-init → deep-research
Materials: Project ID, Initial Research Question ID(s), charter file path
(`.research/projects/<project_id>/charter.md`).

### deep-research → academic-paper
Materials: RQ Brief, Methodology Blueprint, Annotated Bibliography, Synthesis Report, INSIGHT Collection

### academic-paper → academic-paper-reviewer
Materials: Complete paper text. field_analyst_agent auto-detects domain and configures reviewers.

### academic-paper-reviewer → academic-paper (revision)
Materials: Editorial Decision Letter, Revision Roadmap, Per-reviewer detailed comments
