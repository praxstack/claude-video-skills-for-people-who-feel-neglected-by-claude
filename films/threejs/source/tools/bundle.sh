#!/bin/sh
# Rebuild timeline + Theatre state, then bundle the page.
cd "$(dirname "$0")/.." && node tools/build.mjs && npx esbuild src/main.js --bundle --outfile=dist/film.js --loader:.woff2=dataurl --define:process.env.NODE_ENV='"production"' --log-level=warning && \
printf '<!doctype html><html><head><meta charset="utf-8"><style>html,body{margin:0;background:#000}canvas{display:block}</style></head><body><script src="film.js"></script></body></html>' > dist/index.html && echo bundled
