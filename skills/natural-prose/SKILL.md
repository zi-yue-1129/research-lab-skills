---
name: natural-prose
description: "Audit and revise academic prose and slide text that reads as machine-written (stock phrases, inflated claims, filler connectives, uniform sentence rhythm, list-heavy structure) so it reads as its author wrote it, with every number, citation and limitation kept. Language patterns come from selectable packs (`en`, `zh`). Not for hiding AI use: disclosure rules still apply. Triggers: sounds like AI, too AI, AI tone, reads like ChatGPT, my advisor says this sounds AI-written, make it sound natural, de-AI, humanize my paper, 太有AI味, AI味, 去AI味, 很像AI寫的, 像機器寫的, 老師說太像AI, 讓文字更自然."
metadata:
  version: "1.0.0"
  last_updated: "2026-12-02"
  status: active
  data_access_level: redacted
  task_type: open-ended
  related_skills:
    - academic-paper
    - writing-voice
    - research-profile
    - academic-paper-reviewer
    - report-slides
    - lecture-slides
---

# Natural Prose

When a reader says a draft "sounds like AI", they are rarely reacting to one
word. They are reacting to three things at once: stock phrasing, claims that
are bigger or vaguer than the evidence, and a shape that is too regular (every
paragraph the same length, every sentence the same rhythm, every point a
bullet, every sentence opened by "Moreover"). This skill finds all three,
fixes them with the author, and proves afterwards that no result moved.

**Boundary.** The goal is prose that is precise and sounds like its author.
It is not a way to hide that AI helped: if the venue or institution requires
an AI-use disclosure, `academic-paper`'s `disclosure` mode still applies, and
nothing here is tuned against AI detectors. The best fix for machine-sounding
text is usually the author's own knowledge (why this design, what failed,
what the number means), which no rewrite can invent.

## Core principle

Academic prose already has a correct human voice: plain, specific, and
calibrated, with each claim tied to its evidence. So the work is
subtraction and anchoring, not decoration. Never add personality, humour,
rhetorical questions or casual phrasing to a manuscript to make it "sound
human". Remove what is generic, and tie what remains to a number, a figure,
a citation, or a reason.

## Inputs

- The draft: Markdown, plain text, LaTeX or `.docx` (one section is fine),
  or a deck: `.pptx`, or a slide spec or plan (see *Slides*).
- Optional: something the author wrote before using AI tools (a thesis
  chapter, an old paper). It is the best guide to their real voice; read it
  with `shared/protocols/style_calibration_protocol.md`.
- Optional: the reader's comments ("too AI", "too wordy", circled phrases).
  Treat those as the priority list.

## Which patterns, which voice

```bash
NP_DIR="$(dirname "$(find ~/.claude -path "*/natural-prose/SKILL.md" | head -1)")"
PROFILE="$(find ~/.claude -path "*/research-profile/scripts/profile.py" | head -1)"
python "$PROFILE" --active --json      # add --session <name> if /profile use was given
```

- **Pattern pack.** The audit picks the pack from the text's script; pass
  `--lang` to override. Packs live in `references/patterns/`: `en.md` and
  `zh.md` describe each category with before and after examples, and the
  matching `.json` holds what the script matches. A mixed draft (Chinese body,
  English abstract) is audited one part per pack.
- **Voice.** If the active profile sets `axes.voice`, its rules win over this
  skill's style preferences where they conflict. Example: a voice that asks
  for explicit connectives keeps them; this skill then only flags a chain of
  *filler* openers, not every connective. The guardrails below outrank both.
- **Language.** With no profile, write in the draft's own language. With
  `axes.language.body` set, use it for anything you write new.

State once what is in use: `Pack: zh · Voice: none` or
`Pack: en · Voice: formal-explicit-voice`.

## Process

### 1. Audit (do not edit yet)

```bash
python3 "$NP_DIR/scripts/prose_audit.py" draft.md            # report
python3 "$NP_DIR/scripts/prose_audit.py" draft.md --json     # for tooling
```

The script reports, by line: **tells** (stock phrasing to rewrite),
**checks** (wording to test against the evidence before deciding: "significantly"
with no test, "prove", "novel", "numerous"), and **structure** (filler
connective chains, overlong sentences, metronomic rhythm, uniform paragraphs,
list-heavy sections, bold lead-ins, dashes). It is a first pass. Then read the
draft yourself for what no pattern can catch:

- **Generic sentences**: true of any paper in the field ("Data quality is
  important for model performance"). Ask what *this* paper knows that makes
  the sentence specific.
- **Unanchored claims**: comparisons, robustness, efficiency, importance with
  no number, figure, table or citation behind them.
- **Template structure**: every section built as claim, three supports,
  summary; every paragraph closing with a one-line moral.
- **Synonym cycling**: one concept called three names to avoid repetition.
  In a paper, consistent terms are clarity.

When the user asked for a review rather than a rewrite, stop here and give the
audit as a short table plus the five findings that matter most.

### 2. Ask what only the author knows

For each generic or unanchored sentence that matters, ask the author one
concrete question instead of inventing an answer: "Which baseline, and by how
much?", "Why this threshold?", "What went wrong with the first approach?".
Collect the answers in one round. Where there is no answer yet, the rewrite
leaves a visible marker (`[TODO: number?]`, `【待補：數據】`) rather than a
plausible-sounding guess.

### 3. Rewrite, in this order

1. **Claims.** Match each verb to its evidence (see *Claim and evidence*).
   Add the missing pointer, quantify the vague size, or scale the claim down.
2. **Structure.** Merge or cut paragraphs that restate; turn bullet lists that
   carry an argument back into paragraphs; drop the one-line moral that ends a
   paragraph; let section shape follow its job.
3. **Sentences.** Split clause-stacked sentences; join choppy ones that carry
   one idea; vary length where the content changes pace.
4. **Wording.** Replace or delete the stock phrases the pack flags, using the
   field's own terms.

Keep the original's coverage: same sections, same points, same order unless
the order was the problem. A rewrite that is shorter because content vanished
is a failure, not an improvement.

### 4. Gate

```bash
python3 "$NP_DIR/scripts/prose_audit.py" --compare draft.md revised.md
```

The facts gate inventories every number, citation key, cross-reference and
inline equation in both versions and fails on any difference. A failure is
either a mistake to undo or a deliberate change the author approved (a
`[TODO]` they have now filled in); say which for each item. Then run the
guardrail questions below. Re-run the audit on the revision: remaining tells
should be ones you chose to keep, with a reason.

### 5. Report

Return the revised text and a short change log:

- What changed, by category, with counts ("12 stock openers removed, 4
  claims given a table pointer, 3 bullet lists turned into paragraphs").
- Claims you softened, and claims left waiting on the author (`[TODO]`).
- Anything kept on purpose (a hedge, a passive, a field term) and why.
- The facts gate result.

## Claim and evidence

For every empirical claim, ask two questions: is it backed in the text by a
number, a figure or table, or a citation; and is the verb no stronger than
that backing?

| Evidence in hand | Verb range |
|---|---|
| Formal proof; pre-registered confirmatory test | proves, establishes, confirms |
| Controlled experiment with a reported test | shows, demonstrates (in this setting) |
| Results on the tested datasets, no test | improves on, outperforms (on these benchmarks) |
| Correlational or qualitative evidence | indicates, suggests, is consistent with |
| Prior work only | has been reported to, X et al. found |

- **Unbacked claim:** add the pointer ("(Table 3)") or soften it.
- **Vague size:** give the number or range and say against what
  ("2 to 6 points over the strongest baseline", not "a large improvement").
  Compare against the strongest competitor, not the weakest.
- **"Significant":** only for a reported statistical test; otherwise say
  "large", "consistent", or give the number.
- **Novelty:** say what is new relative to the closest prior work, by name.

## Keep these (do not over-correct)

- **Calibrated hedges** with a reason ("suggests", "may reflect", "we
  hypothesize") when the evidence really is uncertain. Turning "suggests" into
  "shows" to sound confident is the opposite of this skill.
- **"We"** and **passive voice** where the actor does not matter (Methods).
- **Repetition of a defined term.** Never swap a technical term for a synonym.
- **Roadmap sentences** at the end of an Introduction, and **real
  enumerations** (datasets, hypotheses, steps).
- **Methods prose** that is procedural and even in rhythm. Uniform rhythm is
  a problem in an argument, not in a protocol.
- **Quotations, equations, symbols, names of methods and metrics**, verbatim.
- **Venue conventions** the author names (a required contribution list, a
  structured abstract) win over every style preference here.

## Guardrails

These hold for every pack and every voice, and outrank both.

- **IRON RULE: never change, drop or invent a number, citation, or result.**
  The facts gate is mandatory after every rewrite.
- **IRON RULE: never drop a limitation to make a sentence smoother.** If a
  caveat is awkward, give it its own sentence.
- **IRON RULE: never strengthen a claim past its evidence**, and never
  invent evidence (preliminary data, a baseline, a reason for a design
  choice) to anchor one. Ask the author or leave a `[TODO]`.

After every revision:

1. Is every caveat still present and still true?
2. Does any verb outrun its evidence?
3. Did the facts gate pass, or is each difference approved?

## Register by document type

- **Paper sections.** Everything above. Introductions and Discussions carry
  most tells; Abstracts carry most inflated claims; Related Work carries most
  citation dumps and synonym cycling.
- **Rebuttals and response letters.** Thank once, then answer each point with
  what changed and where (page, line, table). Cut apology and flattery chains.
- **Grant and fellowship proposals.** A proposal is sold on vision plus
  feasibility, so ambition ("long-term goal", "transformative") is expected.
  Do not trim it like a paper; instead check that each bold aim sits next to
  its feasibility evidence (preliminary result, prior publication,
  collaborator, a foundation it builds on). Aims name questions or outcomes,
  not techniques. Follow the funder's own template for structure. See
  `references/proposal_register.md`.

## Slides

Slide text and speaker notes pick up the same stock phrases, and an
overclaimed takeaway is worse on a slide, because it is the line the audience
remembers. The slide register keeps the lexical patterns and drops the prose
structure rules, since bullets and fragments are normal there:

```bash
python3 "$NP_DIR/scripts/prose_audit.py" deck.pptx                    # by slide, notes included
python3 "$NP_DIR/scripts/prose_audit.py" deck.pptx --no-notes
python3 "$NP_DIR/scripts/prose_audit.py" --register slides plan.yaml  # a spec or plan, by line
python3 "$NP_DIR/scripts/prose_audit.py" --compare old.pptx new.pptx  # facts gate works on decks too
```

A `.pptx` is always audited in the slide register. Off: rhythm, paragraph
length, list share, dashes. On: every tell and check, filler-connective runs
within one slide, and `dense-bullet` (a line over the pack's `slide_unit`
limit: 25 words or 45 characters), which usually means a second point that
belongs in the notes. Fix the source (spec or plan), not the exported file.
`report-slides` runs this in its Stage 4 content review and `lecture-slides`
after its preview step.

## Using it with other skills

- **`academic-paper`**: its Writing Quality Check
  (`references/writing_quality_check.md`) runs this skill's audit during the
  draft self-review and before handoff in `revision` mode. Ask for it on a
  finished draft with "make this sound less like AI".
- **`writing-voice`**: apply the profile voice first, then this skill's audit;
  both share the same guardrails, and the voice wins on style.
- **`academic-paper-reviewer`**: a reviewer comment like "the writing feels
  generated" maps to this skill's audit; attach the audit table to the
  revision roadmap item.

## Adding a language pack

A pack is `references/patterns/<lang>.json` (what the script matches) plus
`<lang>.md` (each category with real before and after examples). Copy the
shape of `en.json`: `limits`, `dash_pattern`, `filler_connectives`,
`enumeration_scaffold`, optional `structure_hints` in the pack's language, and
`categories` with `id`, `kind` (`tell` or `check`), `hint`, `patterns`, and an
optional `unless_sentence_matches`. Category ids should match the existing
packs where the idea carries over. A pack holds patterns of a language, not of
one field or one reader: a single reader's preferences belong in a profile
voice (`writing-voice`). Add test sentences for the pack to
`scripts/tests/test_prose_audit.py`.

## Credits

The pattern categories and the claim-and-evidence emphasis were informed by
[academic-humanizer](https://github.com/AIScientists-Dev/academic-humanizer)
(MIT), which builds on [humanizer](https://github.com/blader/humanizer) (MIT).
The text, packs, and scripts here are written independently. See
`THIRD_PARTY_NOTICES.md`.
