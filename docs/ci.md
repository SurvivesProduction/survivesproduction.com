# Site CI

Workflow: `.github/workflows/ci.yml`. It runs on `pull_request` only (never `pull_request_target`),
with `permissions: contents: read` and no secrets.

## Jobs

| Job | What it runs | Browser |
|---|---|---|
| `static-checks` | `tests/headers/check_headers.py` (+ `--selftest`), `tools/csp_build.py --check`, `python3 -m unittest discover -s tests -p "test_*.py"`, `node --check tests/*.js`. Also `tools/build_header.py --check` and `tests/nav/test_header_markup.py`, but only once those files exist (they are not in this tree yet; the step prints a notice and skips) | no |
| `workflow-lint` | `scripts/ci_lint.py .github/workflows/ci.yml` | no |
| `browser-tests` | installs Playwright and chromium (cached), runs `node tests/csp.test.js`. **Unverified on ubuntu-latest** | yes |
| `site-ci-ok` | runs always; fails unless every job above succeeded | no |

## Make `site-ci-ok` the required check (Noah)

1. Open a pull request so the workflow runs once. GitHub only offers a check name after it has run.
2. Repo Settings, Branches (or Rules, Rulesets), edit the rule for `main`.
3. Turn on "Require status checks to pass before merging".
4. Search for `site-ci-ok`, add it, save.

Require only `site-ci-ok`. It fails when any other job fails, is skipped or is cancelled, so new jobs only
need to be added to its `needs:` list. Do not require the individual jobs.

## Pins

Every `uses:` must be pinned to a 40-character commit SHA. This checkout has no readable pins to copy, so
each action carries a `# TODO pin` marker on a version tag. `scripts/ci_lint.py` lists them and passes;
`scripts/ci_lint.py --strict` fails on them. To finish:

1. For each listed action, look up the commit SHA of the release tag on GitHub.
2. Replace `@v4 # TODO pin` with `@<sha> # v4`.
3. Add `--strict` to the `workflow-lint` step.

## Local checks

```
python3 scripts/ci_lint.py .github/workflows/ci.yml
python3 -m unittest tests/test_ci_lint.py
```
