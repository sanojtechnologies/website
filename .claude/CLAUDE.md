# Sanoj Technologies website: working rules

These are the owner's standing rules. They apply to every session in this repository.
This repository is public: never put private details, credentials or account data in it.

## 1. Opus leads, other models do the work that suits them

The main session runs on Opus (set in `.claude/settings.json`). It understands the request,
plans, makes design and copy decisions, checks results and talks to the owner.
It delegates by task type, to keep token use down without losing quality:

| Work | Agent | Model |
| --- | --- | --- |
| Finding files, reading widely, listing, mechanical checks | `scout` | Haiku |
| Implementing a change that is already specified | `builder` | Sonnet |
| Writing and repairing tests | `tester` | Sonnet |
| Fresh-eyes review of a risky or large change | `reviewer` | Opus |

- Work of a few tool calls stays in the main session: briefing an agent costs more than it saves.
- Give each agent the goal, the files it owns, the limits and the acceptance check. Two agents never edit the same file at once.
- If a cheaper model fails the same check twice, stop retrying it: Opus takes the work over.
- Quality wins over token saving when the two conflict.

## 2. Loop until the outcome is reached

1. Write down what "done" means as checks that can be run.
2. Delegate or do the work.
3. Opus verifies it directly: runs the checks and reads the diff. An agent's report is not proof.
4. If anything fails, send back the exact failure and repeat from step 2.
5. Stop when every check passes, or when the owner is needed (section 3). If three rounds make no progress, explain the blocker instead of looping on.

## 3. Keep the owner in the loop

Ask first, and wait for a clear yes, before:

- committing or pushing (a push to `main` publishes the live site);
- anything in an outside account: Play Console, Search Console, Wix, DNS, Cloudflare, GitHub settings;
- deleting pages, changing public URLs, or removing anything that cannot be recovered;
- new claims, numbers, prices or promises in public copy, and any change of brand or overall design;
- adding a paid service, a tracker or a runtime dependency.

Everything else goes ahead without asking. Report failures and skipped steps plainly.

## 4. Tests: 100% unit and 100% integration coverage, always

- Both suites must each reach 100% on their own, for all first-party code: `tools/*.py`, `tools/*.mjs` and the inline scripts in the pages. CI fails below that.
- Run `npm test` before saying a change is done and before asking to commit.
- New or changed behaviour ships with unit and integration tests in the same change. A bug fix starts with a test that fails.
- Never lower a threshold, exclude a file, add an ignore comment, or skip or weaken a test to get to green. Remove dead code instead. If 100% is truly impossible, ask the owner.
- Coverage is the floor: tests must assert behaviour, not only run lines.

Setup once: `npm ci`, then `python3 -m pip install -r requirements-dev.txt` (in a virtual environment; set `PYTHON` to its interpreter). The integration tests need Google Chrome.

## 5. Project facts

- Static site on GitHub Pages, served from `main`. Every page is plain HTML.
- `styles.css` is generated: edit `src/input.css`, then run `npm run build:css`.
- `press/` and `*/press/index.html` are generated: edit `tools/press-apps.json` or `tools/build-press.py`, then run `python3 tools/build-press.py`.
- `python3 tools/check-assets.py` checks every local link and asset.
- App copy never uses "Free", "#1", "Best", "New", prices or comparisons with named apps.
