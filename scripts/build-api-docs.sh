#!/usr/bin/env bash
# CoThinker — render the committed API specs as static pages
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
#
# Usage: scripts/build-api-docs.sh <out-dir>
#
# Renders surfaces/{contract,operator}/openapi.json with Redoc (pre-rendered
# HTML plus the pinned Redoc standalone bundle, copied next to the pages and
# referenced by a relative path; Google Fonts are disabled) and
# surfaces/{contract,operator}/asyncapi.yaml with the AsyncAPI React
# component's standalone bundle, also copied next to the pages. The result
# is plain static files: no server, no CDN at read time, no third-party
# request. scripts/check_static_pages.py verifies this on the output.
# Used by .github/workflows/api-docs-pages.yml; runs the same way locally.
set -euo pipefail

REDOCLY_CLI_VERSION="1.34.5"
# Must match the Redoc version bundled into @redocly/cli above (the CDN URL
# in its pages names it); the build fails if the URL is not found.
REDOC_VERSION="2.5.0"
ASYNCAPI_REACT_COMPONENT_VERSION="2.6.5"

out="${1:?usage: scripts/build-api-docs.sh <out-dir>}"
repo="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT

mkdir -p "$out/assets/asyncapi" "$out/assets/redoc"
cp "$repo/docs/api-docs/index.html" "$out/index.html"

npm install --prefix "$work" --no-audit --no-fund --ignore-scripts \
  "@asyncapi/react-component@${ASYNCAPI_REACT_COMPONENT_VERSION}" \
  "redoc@${REDOC_VERSION}" >/dev/null
redoc_pkg="$work/node_modules/redoc"
cp "$redoc_pkg/bundles/redoc.standalone.js" "$out/assets/redoc/redoc.standalone.js"
cp "$redoc_pkg/LICENSE" "$out/assets/redoc/LICENSE"
redoc_cdn="https://cdn.redocly.com/redoc/v${REDOC_VERSION}/bundles/redoc.standalone.js"
bundle="$work/node_modules/@asyncapi/react-component"
cp "$bundle/browser/standalone/index.js" "$out/assets/asyncapi/standalone.js"
cp "$bundle/browser/standalone/index.js.LICENSE.txt" "$out/assets/asyncapi/standalone.js.LICENSE.txt"
cp "$bundle/styles/default.min.css" "$out/assets/asyncapi/default.min.css"

for api in contract operator; do
  mkdir -p "$out/$api"
  npx --yes "@redocly/cli@${REDOCLY_CLI_VERSION}" build-docs \
    "$repo/surfaces/$api/openapi.json" --disableGoogleFont \
    -o "$out/$api/openapi.html"
  grep -qF "$redoc_cdn" "$out/$api/openapi.html" \
    || { echo "expected Redoc CDN URL not found in $api/openapi.html" >&2; exit 1; }
  sed -i "s#${redoc_cdn}#../assets/redoc/redoc.standalone.js#" "$out/$api/openapi.html"
  cp "$repo/surfaces/$api/openapi.json" "$out/$api/openapi.json"
  cp "$repo/surfaces/$api/asyncapi.yaml" "$out/$api/asyncapi.yaml"
  python3 "$repo/scripts/asyncapi_for_docs.py" \
    "$repo/surfaces/$api/asyncapi.yaml" "$out/$api/asyncapi.render.yaml"
  cp "$repo/docs/api-docs/asyncapi.html" "$out/$api/asyncapi.html"
done

touch "$out/.nojekyll"
echo "wrote static API docs to $out"
