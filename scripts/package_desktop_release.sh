#!/bin/zsh
# Build Acervo Desktop, pack it as a release, and check the packed copy. Nothing is published: it ends by
# printing the command that does.
#
# What changed is read from the version's section in docs/desktop-changes.md, which has to be written first: the
# app shows it to whoever has an older version.
set -euo pipefail

project_root="${0:A:h:h}"
cd "$project_root"
eval "$(scripts/version.sh)"
release="$project_root/build/desktop/release"
changes=$(awk -v version="$ACERVO_APP_VERSION" '/^## /{ wanted = ($2 == version); next } wanted' docs/desktop-changes.md)
[[ -n "${changes//[[:space:]]/}" ]] || {
  print -u2 "docs/desktop-changes.md says nothing about $ACERVO_APP_VERSION. Write its section, or set the version in package.json."
  exit 1
}
scripts/build_desktop.sh "$@"

name="Acervo-Desktop-$ACERVO_APP_VERSION-$ACERVO_APP_BUILD.zip"
rm -rf "${release:?}"
mkdir -p "$release"
print "Packing..."
ditto -c -k --sequesterRsrc --keepParent "build/desktop/Acervo Desktop.app" "$release/$name"
(cd "$release" && shasum -a 256 "$name" >SHA256SUMS)
print -r -- "${changes##[[:space:]]#}

For a Mac with Apple silicon. [How to install and open it](https://github.com/anton-dergunov/acervo-llm-dictionary/blob/main/docs/desktop.md)." >"$release/notes.md"
print "Checking the packed copy..."
.venv/bin/python scripts/check_desktop.py --zip "$release/$name"

tag="desktop-$ACERVO_APP_VERSION-$ACERVO_APP_BUILD"
print "\n$(du -h "$release/$name" | cut -f1 | tr -d ' ') at ${release#$project_root/}/$name. To publish it:\n"
print "  gh release create $tag --prerelease --title \"Acervo Desktop $ACERVO_APP_VERSION (early version)\" \\"
print "    --notes-file \"${release#$project_root/}/notes.md\" \\"
print "    \"${release#$project_root/}/$name\" \"${release#$project_root/}/SHA256SUMS\" && git fetch --tags"
