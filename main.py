"""
VKH Praha – Central Hub (newsletter, ohlášky na mši, úklid).

Run:   python main.py
Open:  http://localhost:5001

Code layout:
  modules/   business logic (calendar, matching, weeks, cleaning, ohlášky, newsletter)
  ui/        FastHTML routes and components
  static/    CSS, JS, vendored htmx
  data/      JSON data (created on first start; old akce.json/events.json/config.json are migrated)
"""

import os

from modules import migrate
from ui.app import app  # noqa: F401  (uvicorn entry point: main:app)

for line in migrate.run():
    print("[migrace]", line)

if __name__ == "__main__":
    import uvicorn

    host = os.environ.get("VKH_HOST", "127.0.0.1")   # set VKH_HOST=0.0.0.0 to allow other devices
    port = int(os.environ.get("VKH_PORT", "5001"))
    print(f"VKH Hub běží na http://localhost:{port}")
    uvicorn.run(app, host=host, port=port)
