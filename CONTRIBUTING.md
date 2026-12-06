# Contributing

Thanks for helping the office grow.

1. `make setup && make test`: the whole suite runs on mock models, no keys and no network.
2. Make your change on a branch. Keep the repo free of emoji, API keys and real personal data
   (demo data uses the fictional user Alfred and `example.com` addresses).
3. `make hooks` (or `pre-commit install`) to block commits that add a secret.
4. New agent? Follow "Hire a new agent in 3 files" in the README, then `make cards`.
   The diversity test (`tests/test_office.py::test_model_diversity_rules`) must stay green.
5. New tool? Mark it `irreversible=True` if it cannot be undone and `untrusted=True` if it returns outside content,
   and add a test.
6. Open a pull request; the template has the checklist.

Tried the quickstart on a fresh machine? Please file an **Install test report** issue, even if everything worked.
