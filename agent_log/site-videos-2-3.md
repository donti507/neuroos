# Video series parts 2 and 3

Acceptance criteria before implementation

Verify the two YouTube titles, retain the existing facade, list the first three videos in order and keep part 1 featured on Home. Use responsive cards, sharp thumbnail fallbacks and user-activated, keyboard-accessible privacy-enhanced playback. Capture both pages on desktop and mobile, run tests and check CI. Open an unmerged PR.

## Changes and checks

- Retrieved the exact titles using YouTube oEmbed in Actions job 155534860956. Both videos list MD Ali Ashraf Yad. Preserved the original spacing in `site/data/videos.json`. Used short topic summaries and omitted optional lengths because oEmbed does not provide durations.
- Updated `site/videos.html`, `site/js/videos*.mjs` and `site/styles/videos.css` to show the series once, in order, and reuse the button and privacy-enhanced iframe. Home retains Part 1 and the existing full-series link. Part 4 is unchanged.
- `site/tests/videos.test.mjs` checks IDs, order, thumbnail sources and rendering. `scripts/check_site_videos.py` checks desktop, tablet and mobile layouts, click/Enter/Space activation, focus, titles and privacy. The offline run forces 120-pixel and HTTP error fallbacks. CI uses real thumbnails for desktop and mobile captures and intercepts embed navigation after verifying the iframe URL.
- `node --test site/tests/*.test.mjs` passed 36 tests. `python scripts/build_site_l4_data.py --check`, `python scripts/check_site_videos.py --offline` and the frontend npm build passed. Vite reported the existing chunk-size advisory. The site job in `.github/workflows/ci.yml` publishes four Playwright screenshots.
