"""Settings. Every value can be overridden with an environment variable."""

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = Path(os.environ.get("FILM_DATA_DIR", ROOT / "web" / "public" / "data"))
CACHE = Path(os.environ.get("FILM_CACHE_DIR", ROOT / ".film_cache"))

# Free-tier quotas are counted per model, so each step uses a different one.
# Using a different model to verify also avoids asking a model to mark its own work.
SCAN_MODEL = os.environ.get("FILM_SCAN_MODEL", "gemini-3.5-flash-lite")
ANALYST_MODEL = os.environ.get("FILM_ANALYST_MODEL", "gemini-3.8-flash")
VERIFY_MODEL = os.environ.get("FILM_VERIFY_MODEL", "gemini-3.6-flash")

# YouTube's developer policies limit how long search results may be kept.
CACHE_DAYS = 30

SCAN_FPS = 1.0
# A play lasts a few seconds, so one frame a second misses footwork and hands.
CLIP_FPS = 5.0
TOKENS_PER_FRAME = 258
# The free tier has been reported at 250,000 tokens a minute; stay well below it.
MAX_REQUEST_TOKENS = 200_000

MAX_SCAN_SECONDS = 12 * 60
MAX_PLAYS = 16
MIN_CLIP_SECONDS = 3
MAX_CLIP_SECONDS = 15
MAX_CLIPS_PER_REQUEST = 8  # the API accepts up to 10 videos in one request

# Google allows 8 hours of YouTube video a day on the free tier.
MAX_VIDEO_SECONDS_PER_RUN = 7 * 3600
