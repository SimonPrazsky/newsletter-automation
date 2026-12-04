"""FastHTML application object. Route modules register themselves on import."""

from fasthtml.common import Link, Meta, Script, fast_app

from modules.storage import BASE_DIR

app, rt = fast_app(
    default_hdrs=False,          # no CDN scripts – everything is served locally
    pico=False,
    surreal=False,
    live=False,
    static_path=str(BASE_DIR / "static"),
    key_fname=str(BASE_DIR / ".sesskey"),
    htmlkw={"lang": "cs"},
    hdrs=(
        Meta(charset="utf-8"),
        Meta(name="viewport", content="width=device-width, initial-scale=1"),
        Script(src="/vendor/htmx-2.0.7.min.js"),
        Script(src="/app.js"),
        Link(rel="stylesheet", href="/app.css"),
        Link(rel="icon", href="/favicon.svg", type="image/svg+xml"),
    ),
)

# Register routes (import order defines nothing important).
from ui import pages, planner, settings_page  # noqa: E402,F401
