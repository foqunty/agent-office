---
name: repo-karsilastirma
description: Method to compare our repo with top reference repos (GitHub / Hugging Face) and produce a prioritised gap list.
---
# Repo comparison skill

## 1. Pick references (scouts)
- GitHub: `gh_search_repos` with the project's purpose + language, sort by stars; keep repos pushed in the last 12 months.
- Hugging Face: `hf_search_models` / `hf_search_spaces` when the project uses a model or demo.
- Keep 3–5 references. Prefer permissive licenses (MIT/Apache-2.0).

## 2. Collect evidence
- Ours: `repo_scan(path)`.
- Theirs: `gh_tree`, `gh_readme`, `gh_repo_info`.

## 3. Compare on this checklist
| Area | Look for |
|---|---|
| Structure | clear src/, tests/, docs/, examples/ |
| Setup | quickstart ≤ 5 commands, .env.example, Makefile/Docker |
| Quality | tests, CI workflow, linting, type hints |
| Docs | architecture diagram, GIF/video, config reference |
| Security | no keys in repo, gitleaks/secret scanning |
| Community | LICENSE, CONTRIBUTING, issue templates |

## 4. Output
Table: `practice | reference (link) | us | effort (S/M/L) | priority (1–3)` then the top 3 actions.
Only claim what the tools returned; mark unknowns as "not checked".
