# Milestone 3 checklist

Source: `Milestone 3/Milestone 3.md` (git-ignored). Due **Sat 2026-12-05, 9:59 pm ET**, or the start of the presentation if that is earlier.
Presentation to our TF during the week of Nov 30, about 25 minutes (8–10 min talk + questions); every member present and speaking for about the same time.
Status: ✅ done · 🟡 in progress · ⬜ to do.

## Deliverables

| Requirement | Where | Status | Notes |
|---|---|---|---|
| Notebook: EDA, baseline model and its results | `notebooks/ms3.ipynb` | ✅ | Runs offline with embedded data and fit code. §1 discloses prior test access and limits of the archived inputs. |
| Slides PDF, numbered, one point per slide, readable plots | `Milestone 3/SnowPredict_MS3.pdf` (git-ignored), built by a local slide script (git-ignored) | 🟡 | Draft, 16 slides with speaker notes. Group to rewrite text and fill in who does what (slide 16) |
| Presentation booked with our TF; speaking parts split | — | ⬜ | Group |
| One member uploads slides + notebook to Canvas | — | ⬜ | Group |

## Notebook, in the order the spec asks

| Requirement | Where | Status |
|---|---|---|
| Group number and names at the top; table of contents | title cell | ✅ |
| Project question, and how the EDA changed it | §1 | ✅ |
| EDA plots and tables, each followed by what it shows and what it changes | §2 | ✅ |
| Baseline: which model and why | §3, D-047 | ✅ |
| Training and validation data; why some rows are left out | §2–3, D-046 | ✅ |
| Preprocessing, parameters tuned, metrics | §3 | ✅ |
| Validation results with the chosen metrics | §4 | ✅ |
| Where the model does well and poorly; what changes next | §4–5 | ✅ |
| Modelling pipeline with assumptions and parameters to tune | §5 | ✅ |
| Runs without errors; no unused or commented-out code | Run All, notebook alone | ✅ |

## Decisions made for this milestone

D-045 (own notebook; test winters closed), D-046 (drop SNOTEL gauge totals), D-047 (ridge on the reference's error), D-048 (no transform),
D-049 (first lag check), D-050 (final models), D-051 (standalone notebook), D-052 (input checks).

## Questions for our TF

- At 30 days ridge adds little to the reference. Should we also report a shorter horizon?
