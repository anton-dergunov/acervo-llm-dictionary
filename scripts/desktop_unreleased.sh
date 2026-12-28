#!/bin/sh
# What has changed since the last release of Acervo Desktop: its version, its date, and the commits after it.
#
#   scripts/desktop_unreleased.sh           # npm run desktop:unreleased
#   scripts/desktop_unreleased.sh --line    # one line, which ./deploy.sh ends with; nothing if there is no news
set -eu

cd "$(dirname -- "$0")/.."
tag=$(git describe --tags --match 'desktop-*' --abbrev=0 2>/dev/null) || {
  [ "${1:-}" = --line ] || echo "No desktop-* tag is here. git fetch --tags brings the ones on GitHub."
  exit 0
}
version=${tag#desktop-}
version=${version%-*}
count=$(git rev-list --count "$tag..HEAD")
commits="$count commits"
[ "$count" -ne 1 ] || commits="1 commit"

if [ "${1:-}" = --line ]; then
  [ "$count" -eq 0 ] || echo "Acervo Desktop $version is $commits behind (npm run desktop:unreleased)."
  exit 0
fi
echo "Acervo Desktop $version, $(git log -1 --format=%cs "$tag"). Since then, $commits:"
echo
git --no-pager log --format='  %h  %cs  %s' "$tag..HEAD"
echo
echo "docs/desktop-changes.md is what its users are told."
