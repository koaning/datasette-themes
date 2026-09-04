import sqlite3

import pytest
from datasette.app import Datasette

from datasette_themes import THEMES, COOKIE


@pytest.fixture
def ds():
    return Datasette([], memory=True)


def _make_db(tmp_path):
    path = tmp_path / "demo.db"
    con = sqlite3.connect(path)
    con.execute("create table widgets (id integer primary key, name text)")
    con.execute("insert into widgets (name) values ('a'), ('b')")
    con.commit()
    con.close()
    return str(path)


@pytest.fixture
def ds_data(tmp_path):
    return Datasette([_make_db(tmp_path)])


@pytest.mark.asyncio
async def test_picker_page_lists_every_theme(ds):
    response = await ds.client.get("/-/themes")
    assert response.status_code == 200
    for theme in THEMES.values():
        assert theme["label"] in response.text


@pytest.mark.asyncio
async def test_themes_link_in_hamburger_menu(ds):
    response = await ds.client.get("/")
    assert response.status_code == 200
    assert "/-/themes" in response.text
    assert ">Themes<" in response.text


@pytest.mark.asyncio
async def test_off_by_default_no_theme_css(ds):
    response = await ds.client.get("/")
    assert "static-plugins/datasette_themes" not in response.text


@pytest.mark.asyncio
async def test_set_theme_sets_cookie_and_redirects(ds):
    response = await ds.client.get("/-/themes/set?theme=dark")
    assert response.status_code == 302
    assert response.headers["location"] == "/-/themes"
    assert response.cookies.get(COOKIE) == "dark"


@pytest.mark.asyncio
async def test_selected_theme_injected_via_cookie(ds):
    response = await ds.client.get("/", cookies={COOKIE: "dark"})
    assert "static-plugins/datasette_themes/dark.css" in response.text


@pytest.mark.asyncio
async def test_preview_query_param_injects_css_without_cookie(ds):
    response = await ds.client.get("/-/themes?_theme_preview=solarized")
    assert "static-plugins/datasette_themes/solarized.css" in response.text
    # Preview must not set a cookie.
    assert COOKIE not in response.cookies


@pytest.mark.asyncio
async def test_reset_clears_cookie(ds):
    response = await ds.client.get(
        "/-/themes/set?theme=__default__", cookies={COOKIE: "dark"}
    )
    assert response.status_code == 302
    # A max-age=0 cookie clears it in the browser.
    set_cookie = response.headers.get("set-cookie", "")
    assert COOKIE in set_cookie
    assert "Max-Age=0" in set_cookie


@pytest.mark.asyncio
async def test_invalid_theme_is_not_applied(ds):
    # Cookie carrying an unknown theme must not inject any CSS.
    response = await ds.client.get("/", cookies={COOKIE: "not-a-real-theme"})
    assert "static-plugins/datasette_themes" not in response.text


@pytest.mark.asyncio
async def test_invalid_theme_via_set_clears_cookie(ds):
    response = await ds.client.get("/-/themes/set?theme=bogus")
    set_cookie = response.headers.get("set-cookie", "")
    assert "Max-Age=0" in set_cookie


@pytest.mark.asyncio
@pytest.mark.parametrize("theme", list(THEMES.values()))
async def test_static_css_files_are_served(ds, theme):
    response = await ds.client.get(
        "/-/static-plugins/datasette_themes/" + theme["file"]
    )
    assert response.status_code == 200
    assert "datasette-themes" in response.text


@pytest.mark.asyncio
async def test_preview_iframe_targets_a_real_table(ds_data):
    response = await ds_data.client.get("/-/themes?_theme_preview=vercel")
    assert response.status_code == 200
    # The live preview iframe points at the first user table, carrying the
    # active preview theme so the frame is themed too.
    assert 'class="theme-preview-frame"' in response.text
    assert "/demo/widgets?_theme_preview=vercel" in response.text


@pytest.mark.asyncio
async def test_no_iframe_when_no_databases(ds):
    response = await ds.client.get("/-/themes")
    assert "<iframe" not in response.text
    assert "Attach a database" in response.text


@pytest.mark.asyncio
async def test_preview_table_config_is_respected(tmp_path):
    ds = Datasette(
        [_make_db(tmp_path)],
        metadata={
            "plugins": {"datasette-themes": {"preview_table": "demo/widgets"}}
        },
    )
    response = await ds.client.get("/-/themes?_theme_preview=rct")
    assert "/demo/widgets?_theme_preview=rct" in response.text


@pytest.mark.asyncio
async def test_custom_theme_from_config_is_listed_and_selectable():
    ds = Datasette(
        [],
        memory=True,
        metadata={
            "plugins": {
                "datasette-themes": {
                    "themes": {
                        "corp": {"label": "Corp Brand", "url": "/static/corp.css"}
                    }
                }
            }
        },
    )
    # Listed on the picker alongside the bundled themes.
    picker = await ds.client.get("/-/themes")
    assert "Corp Brand" in picker.text
    assert "Vercel" in picker.text
    # Selectable: the cookie is set and its CSS is injected site-wide.
    set_response = await ds.client.get("/-/themes/set?theme=corp")
    assert set_response.cookies.get(COOKIE) == "corp"
    page = await ds.client.get("/", cookies={COOKIE: "corp"})
    assert "/static/corp.css" in page.text


@pytest.mark.asyncio
async def test_bundled_themes_false_shows_only_custom():
    ds = Datasette(
        [],
        memory=True,
        metadata={
            "plugins": {
                "datasette-themes": {
                    "bundled_themes": False,
                    "themes": {
                        "corp": {"label": "Corp Brand", "url": "/static/corp.css"}
                    },
                }
            }
        },
    )
    picker = await ds.client.get("/-/themes")
    assert "Corp Brand" in picker.text
    # No bundled theme labels appear.
    for theme in THEMES.values():
        assert theme["label"] not in picker.text
    # A disabled bundled theme can no longer be applied via cookie.
    page = await ds.client.get("/", cookies={COOKIE: "dark"})
    assert "static-plugins/datasette_themes" not in page.text


@pytest.mark.asyncio
async def test_bundled_themes_allowlist():
    ds = Datasette(
        [],
        memory=True,
        metadata={
            "plugins": {"datasette-themes": {"bundled_themes": ["dark", "rct"]}}
        },
    )
    picker = await ds.client.get("/-/themes")
    assert THEMES["dark"]["label"] in picker.text
    assert THEMES["rct"]["label"] in picker.text
    assert THEMES["vercel"]["label"] not in picker.text
    # An excluded bundled theme is not applied even if a cookie names it.
    page = await ds.client.get("/", cookies={COOKIE: "vercel"})
    assert "static-plugins/datasette_themes" not in page.text


@pytest.mark.asyncio
async def test_next_open_redirect_is_blocked(ds):
    response = await ds.client.get(
        "/-/themes/set?theme=dark&next=https://evil.example.com/"
    )
    assert response.status_code == 302
    # External next is ignored; falls back to the local picker page.
    assert response.headers["location"] == "/-/themes"
