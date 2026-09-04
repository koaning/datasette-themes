# datasette-themes

A [Datasette](https://datasette.io/) plugin that ships a set of ambitious CSS
themes and lets a visitor pick one from the hamburger (navigation) menu — with a
**live preview against a real table** (rows, facets, SQL and images) before you commit.

- **Off by default** — Datasette looks exactly as it normally does until a visitor
  picks a theme.
- **Live preview** — the picker embeds a real table page in an iframe and restyles
  it as you preview each theme, so you see how tables, facets and SQL actually look.
- **No JavaScript, no flash** — the chosen theme is remembered in a cookie and
  injected server-side on first paint via the `extra_css_urls` hook.
- **Full restyles, not recolors** — each theme changes typography, spacing, radii,
  shadows, tables, facets, forms and the header/hamburger chrome.

## Bundled themes

| Theme | Description |
|-------|-------------|
| Vercel | Clean, high-contrast, Geist-inspired: monochrome surfaces, hairline borders, a blue accent, soft radii. |
| Dark | A comfortable modern dark theme. |
| Solarized | Ethan Schoonover's Solarized Dark palette. |
| Sepia | A warm, low-glare "aged paper" light theme with a serif reading feel. |
| RollerCoaster | RollerCoaster Tycoon 2 panel chrome — taupe bevels, grass background and a bundled pixel font. Inspired by [koaning/rct-css](https://github.com/koaning/rct-css). |

## Installation

```bash
datasette install datasette-themes
```

## Usage

Open Datasette, click the hamburger menu (top right) and choose **Themes**. On the
picker page:

- Click a theme name to **preview** it — the page and the embedded table restyle,
  without changing your saved choice.
- Click **Use "…"** to save that theme in a cookie so it applies across the whole
  site and future visits (in this browser).
- Click **Reset to default** to clear the cookie and return to Datasette's stock look.

### Configuring the preview table

By default the picker embeds the first table of the first database. To point it at a
specific table, set `preview_table` in the plugin config:

```json
{
  "plugins": {
    "datasette-themes": {
      "preview_table": "aom_units/units"
    }
  }
}
```

## Try the demo locally

The repo includes a demo that loads real sample databases (Age of Mythology units
with inline images, earthquakes, Everest climbs, student sleep/GPA) and runs the
plugin alongside [`datasette-render-images`](https://datasette.io/plugins/datasette-render-images):

```bash
make dev          # builds the demo databases if needed, then serves on :8123
```

Then open <http://localhost:8123/-/themes>. Inside Conductor, the **Run** button is
wired to the same command via `.conductor/settings.toml`.

The demo databases are rebuilt from the public instance at `datasette.exe.xyz` (raw
`.db` downloads are disabled there, so `demo/build.py` reconstructs them from the
CSV/SQL API and re-fetches the unit icon image blobs). They are gitignored; rebuild
with:

```bash
make data
```

## Adding your own themes (via config)

You don't have to fork the plugin to ship your own themes. Serve a CSS file from
your Datasette (for example with `datasette --static static:./static`) and register
it under the `themes` plugin config. Each entry is a theme id mapping to a `label`
and the stylesheet `url`:

```json
{
  "plugins": {
    "datasette-themes": {
      "themes": {
        "corp": { "label": "Corp Brand", "url": "/static/corp.css" }
      }
    }
  }
}
```

Custom themes appear in the picker (with live preview) and behave exactly like the
bundled ones. Root-relative `url`s are resolved against Datasette's `base_url`, so
they keep working under a path prefix; absolute `https://…` URLs are used as-is.

### Showing only your own themes

Use `bundled_themes` to control which of the shipped themes are offered:

- `true` (default) — show all bundled themes.
- `false` — hide every bundled theme.
- a list of ids — an allowlist, e.g. `["dark", "rct"]`.

To show **only your own** themes, hide the bundled ones and define your own:

```json
{
  "plugins": {
    "datasette-themes": {
      "bundled_themes": false,
      "themes": {
        "corp": { "label": "Corp Brand", "url": "/static/corp.css" }
      }
    }
  }
}
```

A theme that is hidden (or never registered) can't be applied even via an old
cookie or a `?_theme_preview=` link.

### Editing the bundled themes from source

The bundled themes are plain CSS files under `datasette_themes/static/`, registered in
the `THEMES` dict in `datasette_themes/__init__.py`. Datasette serves these files with no
cache headers, so when the plugin is installed editable you can **edit a `.css` file
and simply refresh the browser** — no server restart or reinstall needed.

## How it works

| Hook | Role |
|------|------|
| `extra_css_urls` | Injects the active theme's CSS URL (from the `?_theme_preview=` query param, else the `ds_theme` cookie). Returns nothing when no theme is selected. |
| `menu_links` | Adds the **Themes** item to the hamburger menu. |
| `register_routes` | `/-/themes` (picker page) and `/-/themes/set` (saves the cookie and redirects back). |

CSS files are served by Datasette's built-in plugin static handling at
`/-/static-plugins/datasette_themes/<file>.css`.

## Development

```bash
make test         # uv run --with-editable '.[test]' --with pytest-asyncio pytest
```

## Credits

The RollerCoaster theme's pixel font is **Departure Mono** (bundled under
`datasette_themes/static/`, see the included license) and the aesthetic is adapted
from [rct-css](https://github.com/koaning/rct-css).
