from datasette import hookimpl
from datasette.utils.asgi import Response

# The single source of truth for which themes exist. Each entry maps a theme
# id (used in the cookie and query string) to a display label and the CSS file
# bundled under datasette_themes/static/.
THEMES = {
    "vercel": {"label": "Vercel", "file": "vercel.css"},
    "dark": {"label": "Dark", "file": "dark.css"},
    "solarized": {"label": "Solarized", "file": "solarized.css"},
    "sepia": {"label": "Sepia", "file": "sepia.css"},
    "rct": {"label": "RollerCoaster", "file": "rct.css"},
}

# Name of the cookie that remembers the visitor's chosen theme.
COOKIE = "ds_theme"

# Sentinel used by the "Reset to default" action to clear the cookie.
DEFAULT = "__default__"

# One year, in seconds.
COOKIE_MAX_AGE = 60 * 60 * 24 * 365


def _theme_css_url(datasette, name):
    "Return the static-plugins URL for a valid theme, else None."
    if name in THEMES:
        return datasette.urls.static_plugins("datasette_themes", THEMES[name]["file"])
    return None


async def _preview_target(datasette):
    """Return a "database/table" path to show as a live preview in the picker.

    Uses the ``preview_table`` plugin config value when set (e.g. "aom_units/units"),
    otherwise auto-picks the first visible table of the first user database. Returns
    None when there is nothing sensible to show (e.g. no databases attached).
    """
    configured = (datasette.plugin_config("datasette-themes") or {}).get("preview_table")
    if configured:
        return configured
    for name, db in datasette.databases.items():
        if name == "_internal":
            continue
        try:
            visible = await db.table_names()
            hidden = set(await db.hidden_table_names())
        except Exception:  # noqa: BLE001 - be defensive about odd databases
            continue
        for table in visible:
            if table not in hidden:
                return "{}/{}".format(name, table)
    return None


@hookimpl
def extra_css_urls(request, datasette):
    # Off by default: only inject CSS when a theme is being previewed or has
    # been selected via the cookie. Preview takes precedence so the picker page
    # can show a live preview without touching the persisted choice.
    if request is None:
        return []
    name = request.args.get("_theme_preview") or request.cookies.get(COOKIE)
    url = _theme_css_url(datasette, name)
    return [url] if url else []


@hookimpl
def menu_links(datasette, request):
    return [{"href": datasette.urls.path("/-/themes"), "label": "Themes"}]


@hookimpl
def register_routes():
    return [
        (r"^/-/themes$", themes_page),
        (r"^/-/themes/set$", themes_set),
    ]


async def themes_page(request, datasette):
    # Preview query param wins over the persisted cookie so previewing never
    # overwrites the visitor's current selection.
    preview = request.args.get("_theme_preview")
    current = request.cookies.get(COOKIE)
    active = preview if preview in THEMES else None
    if active is None:
        active = current if current in THEMES else None

    themes = [
        {"id": key, "label": value["label"]} for key, value in THEMES.items()
    ]

    # Build the URL for the embedded live preview: a real table page, carrying
    # the active theme so the iframe shows how tables/facets/SQL actually look.
    demo_path = await _preview_target(datasette)
    demo_url = None
    if demo_path:
        demo_url = datasette.urls.path("/" + demo_path.lstrip("/"))
        if active:
            demo_url += "?_theme_preview={}".format(active)

    html = await datasette.render_template(
        "themes.html",
        {
            "themes": themes,
            "active": active,
            # The theme applied to *this* page (preview or current cookie).
            "preview_css_url": _theme_css_url(datasette, active),
            # The persisted selection, for the "currently active" indicator.
            "current": current if current in THEMES else None,
            # A real table page to embed as a live preview (may be None).
            "demo_url": demo_url,
        },
        request=request,
    )
    return Response.html(html)


async def themes_set(request, datasette):
    name = request.args.get("theme")
    # Only redirect to local paths to avoid an open redirect.
    next_path = request.args.get("next") or datasette.urls.path("/-/themes")
    if not next_path.startswith("/"):
        next_path = datasette.urls.path("/-/themes")

    response = Response.redirect(next_path)
    if name in THEMES:
        response.set_cookie(
            COOKIE,
            name,
            path="/",
            max_age=COOKIE_MAX_AGE,
            samesite="lax",
        )
    else:
        # "__default__", missing, or an unknown value clears the cookie.
        response.set_cookie(COOKIE, "", path="/", max_age=0)
    return response
