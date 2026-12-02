#!/usr/bin/env bash
# CoThinker — make the Redoc output request nothing from a foreign host
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
#
# Usage:
#   scripts/localize_redoc_bundle.sh bundle <redoc.standalone.js>
#       Replaces the footer logo URL (an <img> with an onError fallback, so
#       it simply renders nothing) with `data:,`.
#   scripts/localize_redoc_bundle.sh page <openapi.html> <redoc-version>
#       Points the page's Redoc CDN script at the copied local bundle.
# Each step fails loudly when its expected URL is absent, so a Redoc or CLI
# bump cannot silently ship the foreign request again.
set -euo pipefail

logo="https://cdn.redoc.ly/redoc/logo-mini.svg"

case "${1:-}" in
  bundle)
    file="${2:?usage: localize_redoc_bundle.sh bundle <redoc.standalone.js>}"
    grep -qF "$logo" "$file" \
      || { echo "Redoc footer logo URL not found in $file" >&2; exit 1; }
    sed -i "s#${logo}#data:,#g" "$file"
    ;;
  page)
    file="${2:?usage: localize_redoc_bundle.sh page <openapi.html> <version>}"
    version="${3:?usage: localize_redoc_bundle.sh page <openapi.html> <version>}"
    cdn="https://cdn.redocly.com/redoc/v${version}/bundles/redoc.standalone.js"
    grep -qF "$cdn" "$file" \
      || { echo "expected Redoc CDN URL not found in $file" >&2; exit 1; }
    sed -i "s#${cdn}#../assets/redoc/redoc.standalone.js#" "$file"
    ;;
  *)
    echo "usage: localize_redoc_bundle.sh bundle <file> | page <file> <version>" >&2
    exit 2
    ;;
esac
