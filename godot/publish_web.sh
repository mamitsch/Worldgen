#!/bin/zsh
# Builds the web version and pushes it to the branch gh-pages, which GitHub Pages serves.
set -e
cd "${0:A:h}"
godot=${GODOT:-/Applications/Godot.app/Contents/MacOS/Godot}
mkdir -p build/web && touch build/.gdignore
$godot --headless --path . --import > /dev/null
$godot --headless --path . --export-release Web build/web/index.html
[[ -s build/web/index.pck ]]
url=$(git remote get-url origin)
version=$(git rev-parse --short HEAD)
name=$(git log -1 --format=%an) mail=$(git log -1 --format=%ae)
site=$(mktemp -d)
cp build/web/* $site && touch $site/.nojekyll
cd $site
git init -q -b gh-pages
git add -A
git -c user.name="$name" -c user.email="$mail" commit -qm "Web version of $version"
git push -f $url gh-pages                # one commit only: the branch holds a build, not history
