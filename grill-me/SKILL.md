---
name: grill-me
description: 'Relentlessly interview the user in frontier rounds (every decision whose prerequisites are settled, asked together) to pull out a complete, gap-free plan BEFORE building anything big or brand-new: a skill, agent, automation, product, feature, workflow, or system. Triggers: "grill me", "grill me about X", "interview me", "help me think through / scope this out / plan this out", "I want to build", or any big/new build (grill-me can replace the gentler brainstorming interview in a design, spec, plan flow). Presents each question as CLICKABLE OPTIONS via AskUserQuestion (recommended answer first, plus the built-in Other escape) so the user rarely has to type. Checkpoints every answer to a brainstorms/ doc so nothing is lost in a long session.'
---

# Grill Me

Get everything in the user's head into a durable, gap-free brainstorm doc through a **relentless interview worked in frontier rounds**, before any building begins.

The point: the model is the same for everyone. The user's **context, taste, and decisions** are the only real difference, and the hard part is getting them OUT of their head and INTO the system. A 5-minute brain dump is never enough. Grilling is.

## Before grilling: the pre-build filter

Before starting the full interview, run this 5-question gate on yourself in about 30 seconds. It catches "I want to build X" urges that aren't really a new-build problem, so the full grilling only runs on things that deserve it.

1. **What would I do if AI didn't exist?** If there's a normal non-AI answer, this may be an operational problem, not an AI problem.
2. **Is this a skill issue?** Is the user (or you) just not using an existing tool, skill, or agent well, rather than missing one?
3. **Does the tool already exist?** A SaaS product, an existing skill, an existing agent. Don't rebuild something that's already cheap and available.
4. **Can a small addition improve something already in use**, instead of replacing it? (A micro-tool bolted onto Notion beats a Notion replacement.)
5. **Only if none of the above apply** is this a real build. Go to the full interview.

If the gate settles it (it's really #2 or #3), say so plainly and skip the interview. Don't grill just because the user said "I want to build."

## The rule that makes this work: checkpoint after EVERY answer

A real grilling runs 20 to 30+ questions and an hour or more. As the context window fills, earlier answers get misremembered or dropped. So the DOC, not your context window, is the source of truth:

1. At the START, create or append to `brainstorms/YYYY-MM-DD-<short-topic>.md` at the project root (create the `brainstorms/` folder if it's missing).
2. After EVERY answer, write it to the doc right away. Do NOT batch. If the session dies, the doc still holds everything.
3. **The doc is append-only.** Never overwrite or delete an earlier answer, and never replace a doc from the same day: open it and append. When the user changes a settled answer, keep the old line, mark it `superseded <date>: <why>`, and add the new answer under it. A quietly overwritten answer turns into a wrong spec later.
4. **Read back each round before moving on.** After writing a round's answers, show the settled decisions in one short block ("Settled: X, Y, Z. Anything wrong?") so a misheard answer gets caught before the next round builds on it. A correction becomes a superseded line (rule 3).

Doc structure:
```
# <Topic>, grill-me session, <date>
## Summary / goal
## Key decisions (settled)
## Q&A log          <- every question + the user's answer, in order
## Open flags       <- things the user couldn't answer / must get from someone else
## Highlights / nuance worth keeping
```

## How to interview

- **Ask with CLICKABLE OPTIONS, not open prose. This is the default.** For every question, use the `AskUserQuestion` tool with 2 to 4 concrete options so the user clicks instead of types. The tool always adds an "Other" free-text escape, so the user can override, refine, or comment when the options don't fit. Never add your own "other" or "something else" option, and never make the user type when a click will do.
- **Every question says, in plain words, what it decides and what changes with the answer.** Open with the decision ("This decides whether X or Y"), then one line on what each option would mean in practice. No jargon or shorthand the user hasn't used; if a term is needed, define it in the question. If the user says "explain" or "I don't understand", re-ask with a concrete example from their own work, and never move on with that question unanswered. An unexplained question tends to get a guessed answer, and the guess ends up in the spec.
- **Your recommended answer IS the first option, labeled "(Recommended)".** The options themselves expose your hidden assumptions, and a bad guess just gets clicked past via "Other".
- **When the answer space is genuinely open** (for example "what's the end goal?"), STILL offer your 2 to 4 best-guess framings as options and lean on the "Other" escape. Fall back to a plain open-text question only when you truly can't list sensible options.
- **Work the design tree in frontier rounds.** Every decision branches into the decisions that hang off it. The **frontier** is every decision whose prerequisites are already settled: what you can ask NOW without guessing at an answer you haven't heard. Ask the whole frontier in one round (`AskUserQuestion` takes up to 4 per call; a bigger frontier goes out as back-to-back calls in the same round). A question whose answer depends on another question still open this round belongs to a LATER round. After each round, write every answer to the doc, recompute the frontier, and ask the next round.
- **Visual questions don't settle by talking, so build throwaway mockups.** When a decision is about how something LOOKS (a page layout, a screen, a card, a slide), don't grill it in prose. Build 2 or 3 deliberately DIFFERENT throwaway mockups (scratch HTML with a screenshot of each, for example), let the user look and pick, write the pick to the doc, and continue. Use mockups for layout; agree the copy in chat first.
- **If a question can be answered by looking, LOOK.** Read the codebase, files, or memory instead of asking. Don't make the user tell you what you can find yourself. Facts are your job; decisions are the user's. For a slow lookup, send a subagent and don't wait on it: only the questions downstream of that fact wait, and you ask the rest of the frontier now.
- **Be relentless about gaps, contradictions, and unstated assumptions.** Walk down each branch of the design tree and resolve dependencies between decisions one at a time. People think they know what they want until pressed on specifics. Find every gap.
- **Flag, don't stall.** If the user genuinely doesn't know something (it needs another person, a number, a file), write it to **Open flags** and move on. Come back later.
- **A question that builds on an earlier answer restates the chain first.** When option text says "since X stays" or "given you chose Y", the question opens with the two or three sentences that got there, in plain words, so the user never has to remember an earlier click. If the user says the picture is unclear ("chill with the questions", "I don't know if X"), STOP asking. Explain the whole thing in prose first (a plain explanation of the system, what each piece does for them, what each decision changes), ask "does this make sense?" in words, and only then go back to the clicks, one question per call.
- **"Ask everything again" means everything.** A restart re-asks every question in the session, including the ones already answered and the ones answered mid-turn. Earlier answers become `superseded` lines, never silently kept.
- **Stop when the user says stop**, at any point and no matter how many gaps are left. Write the Open flags and the next frontier to the doc, say where it is, and end. Resuming later starts from that frontier. "Be relentless" applies to the questions, not to overriding the user.
- **Never ask for or record passwords, API keys, tokens, or account numbers.** Record where a credential lives (for example "payment API key: in the client's password manager"), never the value. If the user types one, leave it out of the doc and tell them to rotate it.
- **Otherwise stop only when there are no gaps left**: when both of you could independently describe the same plan and arrive at the same result. Not before. It might be 5 questions; it might be 30.

## Ending: hand off to the build flow

When the shared understanding is complete:
1. **Offer to update related skills and docs** with nuance the interview surfaced ("your packaging guide and skill don't cover the X we just discussed. Update both?").
2. **Hand the brainstorm doc into the design, spec, plan flow.** Present the design (2 or 3 approaches plus your recommendation), get approval, and write the design doc. If you use the superpowers plugin, that means writing it to `docs/superpowers/specs/YYYY-MM-DD-<topic>-design.md` and then invoking the **writing-plans** skill. grill-me replaces the *interview* half of a brainstorming step; the design doc and plan still come after.

## Invocation
- "grill me" / "grill me about <X>" / "interview me" / a slash command, or
- as the interview front end for any big or new build. If you want that to happen every time, add a line to your `CLAUDE.md` such as: "Before building anything big or new, run the grill-me skill first."

## Honesty
- Don't accept vague answers; push for specifics.
- Don't invent the user's answers. If it's unknown, it's an Open flag, not a guess.
- The doc is durable and re-runnable: "grill me again about <topic>, here's what changed" APPENDS to it and marks replaced answers superseded (checkpoint rule 3). Never rewrite it in place.

## Credits
- Built on Matt Pocock's grill-me / `grilling` skill, including the frontier-round method (via his video `Q3uuE2adUT8`). Some of his wording is kept, under his MIT license: https://github.com/mattpocock/skills (notice in `LICENSE-mattpocock`).
- Per-answer checkpointing and the append-only doc come from Nate Herk's /grill-me.
- The pre-build filter comes from Austin Marchese, "How to Rebuild Your Claude Setup From Scratch (80/20 Rule)" (https://youtu.be/g6tmqwTULk8).
