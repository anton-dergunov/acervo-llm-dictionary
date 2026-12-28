#!/bin/zsh
# Build Acervo Desktop: the Mac app that carries the server, at `build/desktop/Acervo Desktop.app`.
#
#   scripts/build_desktop.sh            # reuses the Python and packages of the last build
#   scripts/build_desktop.sh --fresh    # installs them again, at their newest allowed versions
#
# Needs an Apple silicon Mac, Xcode, xcodegen, npm and uv. The app is signed for nobody (ad hoc), so its reader
# has to choose "Open Anyway" once (docs/desktop.md).
set -euo pipefail

project_root="${0:A:h:h}"
cd "$project_root"
source scripts/quietly.zsh
python_version=3.12.13
work="$project_root/build/desktop"
cache="$work/cache"
fresh=false
for argument in "$@"; do
  case "$argument" in
    --fresh) fresh=true ;;
    *) print -u2 "usage: build_desktop.sh [--fresh]"; exit 2 ;;
  esac
done
[[ "$(uname -m)" == arm64 ]] || { print -u2 "Acervo Desktop is built on an Apple silicon Mac."; exit 1; }
eval "$(scripts/version.sh)"
mkdir -p "$cache"
run_quietly "Fetching the loop generator and its music" scripts/fetch_lexibeat.sh --recordings

# The interpreter and the packages, which change far less often than Acervo does, so they are kept
# between builds under a digest of what decides them.
decides=(requirements/core.txt requirements/service.txt requirements/layout.txt requirements/desktop.txt scripts/desktop_runtime.sh \
  deploy/acervo/lexibeat/pin.json)
runtime="$cache/runtime-$python_version-$(cat $decides | shasum -a 256 | cut -c1-12)"
if $fresh || [[ ! -d "$runtime" ]]; then
  print "Installing Python and its packages..."
  run_quietly "Installing Python and its packages" scripts/desktop_runtime.sh "$python_version" "$runtime" "$cache"
  find "${cache:?}" -mindepth 1 -maxdepth 1 -name "runtime-*" ! -path "$runtime" -exec rm -rf {} +
fi

print "Fetching what the server reads..."
run_quietly "Fetching the stroke data" python3 deploy/acervo/strokes/fetch.py
run_quietly "Fetching the pitch accents" python3 deploy/acervo/accents/fetch.py
model=$(python3 -c "import json; print('models--' + json.load(open('models/hearing.json'))['model'].replace('/', '--'))")
run_quietly "Fetching the speech recogniser" env HF_HOME="$cache/huggingface" HF_HUB_DISABLE_XET=1 \
  "$runtime/bin/python3.12" -B -c "
import json
from huggingface_hub import snapshot_download
pin = json.load(open('models/hearing.json'))
snapshot_download(pin['model'], revision=pin['revision'], allow_patterns=pin['files'])"

print "Building the interface and the app..."
[[ -d web/node_modules ]] || run_quietly "Installing web dependencies" npm install --prefix web
run_quietly "Generating app icons" scripts/generate_app_icons.py
run_quietly "The web build" npm run build:web
run_quietly "Generating the Xcode project" xcodegen generate --spec macos/project.yml
run_quietly "The macOS build" xcodebuild \
  -project macos/Acervo.xcodeproj \
  -scheme AcervoDesktop \
  -configuration Release \
  -derivedDataPath "$project_root/DerivedData" \
  MARKETING_VERSION="$ACERVO_APP_VERSION" \
  CURRENT_PROJECT_VERSION="$ACERVO_APP_BUILD" \
  CODE_SIGNING_ALLOWED=NO \
  build

print "Putting the server inside..."
app="$work/Acervo Desktop.app"
rm -rf "${app:?}"
ditto "DerivedData/Build/Products/Release/Acervo Desktop.app" "$app"
# The debugging records name the folder it was built in.
strip -S -x "$app/Contents/MacOS/Acervo Desktop"
server="$app/Contents/Resources/server"
ditto "$runtime" "$server/python"
# The same tree as the server image's `/app`: the code finds its files relative to `src/`.
mkdir -p "$server"/app/{models,config,dictionaries,huggingface/hub}
rsync -a --exclude __pycache__ --exclude "*.egg-info" src prompts "$server/app/"
cp models/hearing.json "$server/app/models/"
cp config/image-styles.yaml config/story-types.yaml "$server/app/config/"
cp dictionaries/catalogue.json dictionaries/release.json "$server/app/dictionaries/"
ditto web/dist "$server/app/web"
ditto vendor/strokes "$server/app/strokes"
ditto vendor/accents "$server/app/accents"
mkdir -p "$server/app/loop-beds"
tar -xf vendor/lexibeat-beds/*.tar -C "$server/app/loop-beds" --strip-components 1
ditto "$cache/huggingface/hub/$model" "$server/app/huggingface/hub/$model"

# Compiled ahead, and never checked against the source: nothing may be written into a signed app, and
# without this every opening would compile Acervo again.
run_quietly "Compiling Acervo" "$server/python/bin/python3.12" -I -B -m compileall -q -j 0 \
  --invalidation-mode unchecked-hash -s "$server" "$server/app/src"
run_quietly "Listing the licences" "$server/python/bin/python3.12" -I -B scripts/desktop_licences.py \
  "$app/Contents/Resources/Licences.txt"

# This app is given to other people, and a tool that writes down where it ran would name this account.
if leaks=$(grep -rlF "$HOME" "$app"); then
  print -u2 "The app would carry this Mac's home folder in:"
  print -u2 "$leaks"
  exit 1
fi

# A Mac's own unzipper rewrites some letters in a file name (が becomes か and a mark). The signature then no
# longer fits, and macOS calls the app damaged.
if renamed=$(LC_ALL=C find "$app" -name "*[! -~]*" | grep .); then
  print -u2 "These file names may not survive being unzipped; name them in plain ASCII:"
  print -u2 "$renamed" | head -20
  exit 1
fi

print "Signing..."
xattr -cr "$app"
signing=(--force --sign - --timestamp=none)
# Every library is signed by itself first: signing the app covers its own program and seals the rest.
find "$server/python" -type f \( -name "*.so" -o -name "*.dylib" -o -path "*/bin/*" \) -print0 >"$work/to-sign"
run_quietly "Signing the libraries" xargs -0 -P 4 -n 40 codesign "${signing[@]}" <"$work/to-sign"
run_quietly "Signing the app" codesign "${signing[@]}" "$app"
run_quietly "Checking the signature" codesign --verify --deep --strict "$app"
print "Built Acervo Desktop $ACERVO_APP_VERSION ($ACERVO_APP_BUILD), $(du -sh "$app" | cut -f1), at ${app#$project_root/}"
