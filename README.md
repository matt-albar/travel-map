# Travel map

An interactive map of places I've been (green) and places on my travel list (blue, darker for higher priority).

**Live site:** https://matt-albar.github.io/travel-map/

## How it updates

The data comes from my "Matt - Vacations & Trips" Google Sheet:

| Tab | Used for |
|---|---|
| Map Points | One row per pin: place, latitude, longitude, and the trip or destination it belongs to |
| Travel History | Trip dates, purpose, highlights and photo album links shown in pin popups |
| Travel Backlog | Tier, best time to go, things to do and estimated cost shown in pin popups |
| My travel history | Grades, what I did and trip summaries on the My travel history page |
| Rating Guide | Criteria, weights and grade scale shown on that page |

The GitHub Action in `.github/workflows/deploy.yml` runs every day, on every push to `main`, and on demand (Actions tab, "Run workflow"). It runs `scripts/build_places.py`, which reads those tabs, rewrites `site/places.json` and `site/ratings.json`, commits them if anything changed, and deploys `site/` to GitHub Pages. No pull requests or approvals are involved.

If the sheet can't be read, the site deploys with the last saved `places.json`, and the run shows a warning.

### Adding a place
1. Add the trip to **Travel History** or the destination to **Travel Backlog**.
2. Add a row to **Map Points** with the place name, coordinates (right-click the spot in Google Maps to copy them), Source (`History`, `Backlog` or `Home`), and the exact Trip or Destination name.
3. The site picks it up on the next daily run, or right away if you run the workflow by hand.

When a backlog destination's Status is set to `Done`, its pins turn green.

## Not published
The site leaves out the History tab's Est. Cost and Notes columns.

## Files
- `site/index.html`: the page (D3 + TopoJSON, no build step)
- `site/trips.html`: the My travel history page
- `site/places.json`: generated pin data
- `site/ratings.json`: generated trip grades and summaries
- `site/countries-50m.json`, `site/states-10m.json`: map shapes from Natural Earth via [world-atlas](https://github.com/topojson/world-atlas) and [us-atlas](https://github.com/topojson/us-atlas)
- `site/d3.min.js`, `site/topojson-client.min.js`: vendored libraries (BSD/ISC licensed)

To preview locally: `cd site && python -m http.server`, then open http://localhost:8000.

## Trip photos and memories

- **Memory (shown on site)** in Travel History: one line per trip, shown in the trip and pin popups.
- **Cover photo:** run `python scripts/add_photo.py "<Trip>" photo.jpg`. It strips GPS and camera data and saves `site/photos/<trip>.jpg`, which wins over the sheet's **Cover Photo URL** column.
- Trips without a memory or photo just don't show one.
