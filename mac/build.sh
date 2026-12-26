#!/bin/bash
# Build the Mac app, mac/build/Footsim.app: the window (Footsim/main.swift), the game as the
# phone carries it (ios/scripts/assemble_bundle.sh), and a Python of its own with the locked
# libraries, so it needs nothing else on the Mac. Personal use only: it holds the EA FC world.
# Usage: mac/build.sh [install]   (install: also put it in /Applications)
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
BUILD="$ROOT/mac/build"
APP="$BUILD/Footsim.app"
INSIDE="$APP/Contents/Resources"
INSTALLED="/Applications/Footsim.app"

"$ROOT/ios/scripts/assemble_bundle.sh" personal

rm -rf "$APP" "$BUILD/AppIcon.iconset"
mkdir -p "$APP/Contents/MacOS" "$INSIDE" "$BUILD/AppIcon.iconset"
rsync -a "$ROOT/ios/build/app" "$INSIDE/"
cp "$ROOT/mac/Footsim/serve.py" "$INSIDE/"

# Python: uv's own build of it can be moved anywhere. Without the parts a game never uses.
HOME_OF_PYTHON="$(cd "$ROOT/backend" && uv run --frozen python -c 'import sys; print(sys.base_prefix)')"
rsync -a --exclude '__pycache__' --exclude 'test/' --exclude 'idlelib/' --exclude 'tkinter/' \
    --exclude 'turtledemo/' --exclude 'ensurepip/' --exclude 'site-packages/*' --exclude '/include' \
    --exclude '/share' --exclude '/lib/itcl*' --exclude '/lib/libtcl*' --exclude '/lib/tcl*' \
    --exclude '/lib/tk*' --exclude '/lib/thread*' --exclude '/lib/pkgconfig' --exclude '_tkinter*' \
    "$HOME_OF_PYTHON/" "$INSIDE/python/"
(cd "$ROOT/backend" && uv export --frozen --no-dev --no-emit-project --no-hashes --quiet) \
    > "$BUILD/requirements.txt"
uv pip install --quiet --python "$INSIDE/python/bin/python3.13" --target "$INSIDE/app_packages" \
    -r "$BUILD/requirements.txt"
rm -rf "$INSIDE/app_packages/bin"
"$INSIDE/python/bin/python3.13" -I -m compileall -q --invalidation-mode unchecked-hash \
    "$INSIDE/python/lib/python3.13" "$INSIDE/app_packages" >/dev/null

for size in 16 32 128 256 512; do
    ICON="$ROOT/ios/Footsim/Assets.xcassets/AppIcon.appiconset/icon-1024.png"
    sips -z $size $size "$ICON" --out "$BUILD/AppIcon.iconset/icon_${size}x${size}.png" >/dev/null
    sips -z $((size * 2)) $((size * 2)) "$ICON" --out "$BUILD/AppIcon.iconset/icon_${size}x${size}@2x.png" >/dev/null
done
iconutil -c icns "$BUILD/AppIcon.iconset" -o "$INSIDE/AppIcon.icns"

VERSION="$(/usr/bin/python3 -c 'import json, sys; print(json.load(open(sys.argv[1]))["FOOTSIM_VERSION"])' "$INSIDE/app/build.json")"
cp "$ROOT/mac/Footsim/Info.plist" "$APP/Contents/Info.plist"
plutil -replace CFBundleShortVersionString -string "$VERSION" "$APP/Contents/Info.plist"
plutil -replace CFBundleVersion -string "$VERSION" "$APP/Contents/Info.plist"

xcrun swiftc -O -target arm64-apple-macos14.0 "$ROOT/mac/Footsim/main.swift" \
    "$ROOT/ios/Footsim/Pad.swift" -o "$APP/Contents/MacOS/Footsim"
codesign --force --sign - "$APP"  # signed for this Mac only
codesign --verify --strict "$APP"
echo "built: $APP (v$VERSION, $(du -sh "$APP" | cut -f1 | tr -d ' '))"

if [ "${1:-}" = "install" ]; then
    if pgrep -qf "^$INSTALLED/Contents/MacOS/Footsim"; then
        echo "Footsim is open: quit it, then run this again" >&2
        exit 1
    fi
    # Careers live in ~/Library/Application Support/Footsim, outside the app: they stay.
    rsync -a --delete "$APP/" "$INSTALLED/"
    echo "installed: $INSTALLED"
fi
