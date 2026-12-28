#!/bin/zsh
# The interpreter and packages Acervo Desktop carries, into one folder that can be moved anywhere. Run by
# `scripts/build_desktop.sh`, which keeps the result until this file or the requirements change.
#
#   scripts/desktop_runtime.sh <python version> <destination> <cache>
set -euo pipefail

version="${1:?}"
destination="${2:?}"
cache="${3:?}"
project_root="${0:A:h:h}"
staging="${destination:?}.staging"
rm -rf "${staging:?}"

# python-build-standalone's build, which is what uv installs: it finds itself from where it is.
installed="$cache/python/cpython-$version-macos-aarch64-none"
uv python install "$version" --install-dir "$cache/python" --no-bin
ditto "$installed" "$staging"

# For the oldest macOS the app opens on, not the one it is built on.
MACOSX_DEPLOYMENT_TARGET=14.0 uv pip install --python "$staging/bin/python3.12" --break-system-packages \
  --python-platform aarch64-apple-darwin --link-mode copy -r "$project_root/requirements/desktop.txt" "$project_root"/vendor/lexibeat/lexibeat-*.whl

# faster-whisper imports PyAV for a decoder Acervo never calls (`hearing/ear.py` hands it samples), and
# PyAV's package carries FFmpeg with x264 and x265, which are under the GPL. An empty module stands in.
packages="${staging:?}/lib/python3.12/site-packages"
uv pip uninstall --python "$staging/bin/python3.12" --break-system-packages av
print '"""Stands in for PyAV, which Acervo Desktop does not carry: see scripts/desktop_runtime.sh."""' >"$packages/av.py"

# What nothing here runs: the interpreter has its library built in, the commands packages install name the
# folder they were installed in, and so do the settings Python would build an extension with.
find "${staging:?}/bin" -mindepth 1 ! -name python3.12 -delete
for unused in test idlelib tkinter turtledemo ensurepip lib2to3 config-3.12-darwin; do
  rm -rf "${staging:?}/lib/python3.12/$unused"
done
rm -rf "${staging:?}/include" "${staging:?}/share" "${staging:?}/lib/pkgconfig" "${packages:?}/pip"
find "${staging:?}/lib" -mindepth 1 -maxdepth 1 ! -name "python3.12" -exec rm -rf {} +
find "${packages:?}" -type d \( -name tests -o -name test \) -prune -exec rm -rf {} +
find "${packages:?}" -name direct_url.json -delete
find "${staging:?}/lib" -name "_tkinter*" -delete
sed -i '' "s#$installed#/install#g" "$staging"/lib/python3.12/_sysconfigdata_*.py
find "${staging:?}" -name __pycache__ -prune -exec rm -rf {} +

# Some packages carry files for other Pythons, which do not compile and are never imported.
"$staging/bin/python3.12" -I -B -m compileall -q -j 0 --invalidation-mode unchecked-hash \
  -s "$staging" "$staging/lib" || true

rm -rf "${destination:?}"
mv "$staging" "$destination"
