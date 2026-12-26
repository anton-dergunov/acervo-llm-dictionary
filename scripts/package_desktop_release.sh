#!/bin/zsh
# Build Acervo Desktop, pack it as a release, and check the packed copy. Nothing is published: it ends by
# printing the command that does.
set -euo pipefail

project_root="${0:A:h:h}"
cd "$project_root"
eval "$(scripts/version.sh)"
scripts/build_desktop.sh "$@"

release="$project_root/build/desktop/release"
name="Acervo-Desktop-$ACERVO_APP_VERSION-$ACERVO_APP_BUILD.zip"
rm -rf "${release:?}"
mkdir -p "$release"
print "Packing..."
ditto -c -k --sequesterRsrc --keepParent "build/desktop/Acervo Desktop.app" "$release/$name"
(cd "$release" && shasum -a 256 "$name" >SHA256SUMS)
print "Checking the packed copy..."
.venv/bin/python scripts/check_desktop.py --zip "$release/$name"

tag="desktop-$ACERVO_APP_VERSION-$ACERVO_APP_BUILD"
print "\n$(du -h "$release/$name" | cut -f1 | tr -d ' ') at ${release#$project_root/}/$name. To publish it:\n"
print "  gh release create $tag --prerelease --title \"Acervo Desktop $ACERVO_APP_VERSION (early version)\" \\"
print "    --notes \"An early version of Acervo that needs no server, for a Mac with Apple silicon. How to open it: https://github.com/anton-dergunov/acervo-llm-dictionary/blob/main/docs/desktop.md\" \\"
print "    \"${release#$project_root/}/$name\" \"${release#$project_root/}/SHA256SUMS\""
