---
name: documentation-writing
description: How documentation is written - plain simple language, bold-led bullets, explicit defaults and intended behaviour, verified claims, and a design doc and decisions log kept separate and in sync. Use when writing, editing, rewording or reviewing documentation such as an architecture or design doc, a decisions log or a README. Not for code docstrings, which follow the project's coding standards.
---

# Documentation writing

Documentation is written to be read, so readability comes first. Where the repo's `CLAUDE.md` or existing docs set a more specific convention, follow it.

## Language

- **Use plain, simple words.** Write short sentences that carry one idea each. Use a technical term only where it is needed, and explain it the first time it appears.
- **Say exactly what you mean.** Describe the concrete behaviour, not a vague summary of it: "the parser tries each format in turn until one fits", not "the parser uses it to work out the format". If a sentence would need explaining, rewrite the sentence.
- **Be concise.** Cut words that add nothing. When asked to reword a paragraph, keep it a concise paragraph: don't turn it into a list or add an example unless necessary.
- **Use British spelling:** serialise, recognise, behaviour, licence (the noun).
- **Avoid em dashes.** Use commas, colons or separate sentences instead of dashes.
- **Use one term per idea, everywhere.** Define each term once, in a Terms table, and use it the same way throughout. Prefer the word readers already know, such as the standard term in the field over a coined one. When a name changes, rename it in every file and update the wording around it so related terms still match.
- **Address the reader as "you".** Call the project by its name. Phrase advice as "we recommend".

## Structure

- **Number the top-level sections** (`## 1. Purpose`), and cross-reference them as §1, §2 and so on. Number a section with 2.1, 2.2 and subsections of those by 2.1.1 and 2.1.2 etc. Cross-reference with § numbers, not heading links, because a heading's link changes whenever it is renumbered.
- **Order the doc from why to how.** Start with the purpose and the problem being solved. Then give the scope, as "in scope" and "not in scope" lists, where each excluded item says why and whether it can be added later. Then a Terms table, then the detail.
- **Put a status line under the title,** with the last-updated date.
- **Start each bullet with a bold sentence that states the point,** then explain it in plain sentences. A reader skimming only the bold text should still get the gist.
- **Use tables for comparisons,** such as options, settings, supported versions or which approach to use. Keep the cells short.
- **Use short code examples that show real use.** Add a comment on the right showing the result or its type: `user = load_user(42)    # a User, or None if not found`. Add an example only where it makes the point clearer. Keep example to showing a single feature where possible and don't include unnecessary extra code.
- **Change existing text in place.** Fit a change into the section it belongs to rather than adding a new section for it. Remove whatever it replaces.

## Content

- **Document intended behaviour explicitly.** Say what happens, including in edge cases such as empty, missing or malformed input, and state that it is intended behaviour.
- **State every default.** Wherever a flag or setting is introduced say what it defaults to.
- **Say why.** Each rule, limit or default gets a short reason.
- **Say what the project does not do.** Draw the line of responsibility clearly. When something is the user's job, say so, and say what goes wrong if they don't do it.
- **Spell out security and privacy risks where they arise,** such as secrets in URLs, error messages and logs. Say what the project protects, what it does not, and what we recommend. Before calling something safe, test it with real-looking secrets and personal data in every place they could appear.
- **Check facts about other tools before stating them.** Test the behaviour with a throwaway script, or search for it. Then record what you found with the versions, and the date where it may change: "(checked on <tool> <version>)". Don't state unchecked behaviour about other tools as fact.
- **Record only what has been decided.** A question the user is exploring, or asked you to expand on, stays open until they settle it. Keep open questions in one consolidated section, remove ones that are closed, and keep future work under "Planned for later".
- **Keep every doc consistent after a change.** Search all docs for the old name or behaviour and update every mention, including comments in code blocks and the reasons given in other decisions. This includes files outside the docs that point into them, such as `CLAUDE.md`, when section numbers change.
- **Give errors their own section.** List every error the project raises: when, by what, and what it holds. Split errors raised when things are defined from errors raised at run time, and include the unhappy paths left to other code.
- **Check examples against the rest of the doc.** Each example must follow the doc's own rules and fit the other examples: an example of a failure must not be a case that another part of the same example would handle successfully.

## Design docs and decisions logs

- **A design doc describes the design as it stands. A decisions log records why.** The design doc links a decision where it applies, as `([decision 12](decisions_log.md))`, and doesn't repeat the full argument.
- **Group the log into numbered topic sections, each one table:** `| # | Decision | Alternatives considered | Rationale |`. A decision keeps its number when it is grouped, so numbers need not be in order. Keep entries concise: say each decision, alternative and reason once. The decision is stated as it now stands. The alternatives column lists the options turned down. The rationale says why the decision won and why each alternative lost, with any checks that support it.
- **Update a decision in place when it changes.** Keep the reasons that still apply, and move the old approach into the alternatives. Remove a decision that was reversed or dropped. A new decision takes the next number, and naming decisions are recorded too.
- **When consolidating the log,** merge entries about the same thing, renumber, then update every reference in both files, including the log's references to its own entries.

## Working with the user

- **When the user asks what a passage means, explain it in chat first.** Use simple terms and a small example if that helps. Then offer to reword the doc, and change it only if they agree.
- **When the user asks a question, answer it and stop.** Don't edit the doc until they confirm the change.
- **Give a recommendation, not just a list of options,** and say what you would pick and why.
- **List the details you decided yourself.** When carrying out agreed changes needs a detail the user didn't decide, such as a name, an exception type or an order of precedence, make the obvious choice and list it for approval at the end. Do the same for any departure from an agreed plan.
- **Review against three checks when asked:** every agreed change is included, nothing unagreed is included, and the skill's rules are followed. Report each separately.
