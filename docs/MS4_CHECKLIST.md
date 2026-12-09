# Milestone 4 checklist

Source: `Milestone 4/Milestone 4.md` (git-ignored). Due **Thu 2026-12-10, 9:59 pm ET**; no late days. Self and peer evaluation due Fri 2026-12-11, 9:59 pm ET (each student).
Status: ✅ done · 🟡 in progress · ⬜ to do.

## Code (8 points)

| Requirement | Where | Status | Notes |
|---|---|---|---|
| One main notebook, clearly named, group number and names at the top | `cs1090a_ms4_main_group37.ipynb` (repo root) | 🟡 | First pass. Starts from `data/processed/`; the MS2 notebook builds those files |
| Markdown heading per section; markdown between code cells | same | 🟡 | Group edit pending |
| Dependencies listed; setup described; relative paths | `requirements.txt` (from `uv.lock`), notebook §1 | ✅ | |
| Restart and Run All without errors | — | ✅ | Ran once on 2026-12-08 (212 s), which scored the test winters (D-053) |
| No dead code or leftover debugging cells | — | 🟡 | §7 interpretations written; group read-through pending |
| Generative-AI and course citations | notebook §9 | ✅ | Group to check against the course citation guide |
| Zip ≤ 50 MB: notebook, `src/`, `data/processed/` inputs, `notebooks/snowpredict.ipynb`, `requirements.txt` | — | ⬜ | Raw data (156 MB) left out; notebook points to the public repo |

## Report (35 points) and video (25 points)

| Requirement | Status | Notes |
|---|---|---|
| Report PDF, 2000–2500 words, single column | ⬜ | Figures: `figures/ms4_*.png`; tables: `data/processed/ms4_*.csv` |
| Report cites data, papers, code, course material and AI use | ⬜ | Reuse the list in notebook §9 |
| Video ≤ 6:00, every member on camera, unlisted link in a Canvas comment | ⬜ | |
| AC209A method requirement | ⬜ | Applies only if a group member is in 209A |

## Open before the test run

- Whether the reference may itself be the "chosen" forecast at a resort where no model beats it on validation (Brighton: ridge is 0.04 cm worse).
- Snow-input policy for the final models (D-052 open item).
