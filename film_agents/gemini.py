"""Client for the parts of the Gemini API the agents use.

Videos are passed as public YouTube links. Nothing is downloaded.
"""

import json
import re
import time
from dataclasses import dataclass

from . import config
from .http import ApiError, request_json

BASE = "https://generativelanguage.googleapis.com/v1beta"


class DailyQuota(Exception):
    """The free allowance is used up for today."""


class BadAnswer(Exception):
    """The model returned nothing usable."""


@dataclass(frozen=True)
class Clip:
    video_id: str
    start: float
    end: float
    fps: float

    @property
    def seconds(self) -> float:
        return self.end - self.start

    @property
    def tokens(self) -> int:
        return int(self.seconds * self.fps * config.TOKENS_PER_FRAME)


class Gemini:
    def __init__(self, key: str, send=request_json, sleep=time.sleep):
        self._key = key
        self._send = send
        self._sleep = sleep
        self.video_seconds = 0.0
        # Newer request fields. If a model rejects one, it is dropped for the rest of the run.
        self._optional = {"mediaProcessing", "contentLayers"}

    def models(self) -> list[str]:
        names, token = [], ""
        while True:
            page = self._send(f"{BASE}/models?pageSize=1000&pageToken={token}", self._key)
            names += [m["name"].removeprefix("models/") for m in page.get("models", [])]
            token = page.get("nextPageToken", "")
            if not token:
                return names

    def ask(self, model: str, prompt: str, clips: list[Clip], schema: dict) -> dict:
        """Show the clips to the model and return its answer as parsed JSON."""
        seconds = sum(c.seconds for c in clips)
        if self.video_seconds + seconds > config.MAX_VIDEO_SECONDS_PER_RUN:
            raise DailyQuota("this run reached its limit of free video time")
        answer = self._send_with_retry(model, prompt, clips, schema)
        self.video_seconds += seconds
        return _parse(answer)

    def _body(self, prompt: str, clips: list[Clip], schema: dict) -> dict:
        parts = []
        for number, clip in enumerate(clips, 1):
            meta = {
                "startOffset": f"{clip.start:g}s",
                "endOffset": f"{clip.end:g}s",
                "fps": clip.fps,
            }
            # Pictures only: commentary would tell the agent what to think.
            if "contentLayers" in self._optional:
                meta["contentLayers"] = ["FRAMES"]
            part = {
                "fileData": {"fileUri": f"https://www.youtube.com/watch?v={clip.video_id}"},
                "videoMetadata": meta,
            }
            if "mediaProcessing" in self._optional:
                part["mediaProcessing"] = "STATIC"
            parts += [{"text": f"Clip {number}:"}, part]
        parts.append({"text": prompt})
        return {
            "contents": [{"role": "user", "parts": parts}],
            "generationConfig": {
                "mediaResolution": "MEDIA_RESOLUTION_MEDIUM",
                "responseFormat": {"text": {"mimeType": "APPLICATION_JSON", "schema": schema}},
            },
        }

    def _send_with_retry(self, model, prompt, clips, schema) -> dict:
        url = f"{BASE}/models/{model}:generateContent"
        waits = [5, 20, 60]
        while True:
            try:
                return self._send(url, self._key, self._body(prompt, clips, schema))
            except ApiError as err:
                rejected = {f for f in self._optional if err.status == 400 and _names(f, err)}
                if rejected:
                    self._optional -= rejected
                    continue
                if err.status == 429 and _is_daily(err):
                    raise DailyQuota(f"{model}: free requests for today are used up") from None
                if err.status in (0, 429, 500, 503, 504) and waits:
                    self._sleep(max(waits.pop(0), _retry_delay(err)))
                    continue
                if err.status == 429:
                    raise DailyQuota(f"{model}: {err.message}") from None
                raise


def _names(field: str, err: ApiError) -> bool:
    snake = re.sub(r"([A-Z])", r"_\1", field).lower()
    text = (err.message + json.dumps(err.details)).lower()
    return field.lower() in text or snake in text


def _is_daily(err: ApiError) -> bool:
    return "perday" in json.dumps(err.details).lower()


def _retry_delay(err: ApiError) -> float:
    for detail in err.details:
        match = re.fullmatch(r"([\d.]+)s", str(detail.get("retryDelay", "")))
        if match:
            return min(float(match[1]) + 1, 90)
    return 0


def _parse(answer: dict) -> dict:
    candidates = answer.get("candidates") or []
    if not candidates:
        raise BadAnswer(f"no answer: {json.dumps(answer.get('promptFeedback', {}))}")
    reason = candidates[0].get("finishReason")
    if reason not in (None, "STOP"):
        raise BadAnswer(f"stopped early: {reason}")
    parts = candidates[0].get("content", {}).get("parts", [])
    text = "".join(p.get("text", "") for p in parts if not p.get("thought"))
    try:
        parsed = json.loads(text)
    except ValueError:
        raise BadAnswer("answer was not JSON") from None
    if not isinstance(parsed, dict):
        raise BadAnswer("answer was not an object")
    return parsed
