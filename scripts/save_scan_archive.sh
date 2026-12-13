#!/usr/bin/env bash
# Save generated files onto the latest main without overwriting concurrent data.
set -euo pipefail

if [[ "$#" -lt 2 || "${GITHUB_REF:-}" != refs/heads/main ]]; then
  echo 'Salvataggio consentito solo su main con file espliciti.' >&2
  exit 2
fi
message=$1
shift
base=$(git rev-parse HEAD)
git add -- "$@"
if git diff --cached --quiet -- "$@"; then
  exit 0
fi
git -c user.name='github-actions[bot]' \
    -c user.email='41898282+github-actions[bot]@users.noreply.github.com' \
    commit -m "$message" -- "$@"
generated=$(git rev-parse HEAD)

for attempt in 1 2 3 4; do
  git fetch --no-tags --depth=1 origin refs/heads/main
  latest=$(git rev-parse FETCH_HEAD)
  if git diff --quiet "$latest" "$generated" -- "$@"; then
    # The same result is already present (including a push whose response was lost).
    git switch --detach "$latest"
    exit 0
  fi
  if ! git diff --quiet "$base" "$latest" -- "$@"; then
    echo '::error::Il catalogo remoto è cambiato: nessun dato è stato sovrascritto.' >&2
    exit 1
  fi
  if [[ "$latest" != "$base" || $(git rev-parse HEAD) != "$generated" ]]; then
    git switch --detach "$latest"
    git diff --binary "$base" "$generated" -- "$@" | git apply --index
    git -c user.name='github-actions[bot]' \
        -c user.email='41898282+github-actions[bot]@users.noreply.github.com' \
        commit -m "$message" -- "$@"
  fi
  if git push origin HEAD:refs/heads/main; then
    exit 0
  fi
  echo "::warning::Salvataggio non riuscito (tentativo $attempt/4); verifico di nuovo main." >&2
done
echo '::error::Salvataggio del catalogo non riuscito dopo quattro tentativi.' >&2
exit 1
