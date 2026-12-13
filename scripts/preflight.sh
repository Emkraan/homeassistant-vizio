#!/usr/bin/env bash
# preflight.sh - run what CI runs, locally, before a push (Emkraan github-repo-standard 8c).
#
# CI (.github/workflows/validate.yml) runs hassfest, HACS validation and `python -m pytest tests -q` against
# pytest-homeassistant-custom-component, which installs the Home Assistant core. CI has no lint step. So there is
# nothing cheap to run here, and the one test step stays in CI, named below as the standard requires.
#
# preflight: tests stay in CI: python -m pytest tests -q: heavy-runtime
#
# Arguments (--pre-push, --all, --body-file FILE) are accepted and ignored so the global pre-push dispatcher and a
# person can call every repo's preflight the same way. Add a step here, with run_step, when CI gains one that runs
# without a browser, a service, a secret or a heavy runtime.
set -uo pipefail
echo "preflight: ok    nothing to run locally; tests stay in CI (heavy-runtime), see the header"
echo "preflight: PASS"
