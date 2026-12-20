#!/bin/sh
# 3DECKER-NX: the base a CI run of 3decker-ci.yml compares against (pr_checks.sh <base>), printed on stdout. Environment: EVENT, BASE_REF, BEFORE, REF_NAME from the
# workflow; GH_TOKEN and GH_REPO for gh.
#   a pull request: its target branch
#   a push: the newest commit of this branch's history whose whole run passed. A push whose run was cancelled (cancel-in-progress) or failed is then held
#     against the next push, instead of becoming its base and never being reported (second audit, G-Q1)
#   without one: the push's previous tip when the runner has it (not after a force push or on a new branch); else the parent
set -u
if [ "${EVENT:-}" = pull_request ]; then echo "origin/$BASE_REF"; exit 0; fi
headsha=$(git rev-parse HEAD)
for s in $(gh run list --workflow 3decker-ci.yml --branch "${REF_NAME:-}" --status success --limit 30 --json headSha --jq '.[].headSha' 2>/dev/null); do
    if [ "$s" != "$headsha" ] && git merge-base --is-ancestor "$s" HEAD 2>/dev/null; then echo "$s"; exit 0; fi
done
if [ -n "${BEFORE:-}" ] && [ "$BEFORE" != 0000000000000000000000000000000000000000 ] && git cat-file -e "$BEFORE^{commit}" 2>/dev/null; then echo "$BEFORE"; exit 0; fi
echo HEAD~1
