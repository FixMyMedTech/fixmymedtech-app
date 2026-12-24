# vision.py — find and name the parts in a photo.
#
# Two pluggable stages:
#   segmenter   finds the parts (boxes). "claude" also names them.
#   classifier  names one cropped part. Optional; overrides the segmenter's name.
# Either stage can be your own model behind a URL (contract in README.md and
# examples/model_server.py). Results are only ever suggestions: a person
# accepts or rejects each one.
import base64
import io
import json

import httpx
from PIL import Image

from app import config
from app.library import CLASSES

PROMPT = """This is a photo of the inside (or outside) of a medical device: {device}.
List every distinct hardware part you can actually see. For each give a tight
bounding box as fractions of the image (x, y = top left corner; w, h = size),
the part class slug from the list below that fits best (or "other"), any
markings you can read on it exactly as printed (else an empty string), and your
confidence from 0 to 1. Do not guess parts that are not visible.

Part classes:
{classes}"""

SCHEMA = {
    "type": "object", "additionalProperties": False, "required": ["regions"],
    "properties": {"regions": {"type": "array", "items": {
        "type": "object", "additionalProperties": False,
        "required": ["box", "label", "text", "confidence"],
        "properties": {"box": {"type": "array", "items": {"type": "number"}},
                       "label": {"type": "string"}, "text": {"type": "string"},
                       "confidence": {"type": "number"}}}}},
}


def enabled() -> bool:
    return bool(config.SEGMENTER) and (config.SEGMENTER != "claude" or bool(config.ANTHROPIC_API_KEY))


def ask_claude(content: list, schema: dict, max_tokens: int = 32000) -> dict:
    """One structured-output request, streamed."""
    import anthropic

    client = anthropic.Anthropic(api_key=config.ANTHROPIC_API_KEY)
    with client.beta.messages.stream(
        model=config.ANTHROPIC_MODEL,
        max_tokens=max_tokens,
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
        output_config={"effort": "medium", "format": {"type": "json_schema", "schema": schema}},
        messages=[{"role": "user", "content": content}],
    ) as stream:
        response = stream.get_final_message()
    if response.stop_reason != "end_turn":
        raise RuntimeError(f"Model stopped early: {response.stop_reason}")
    return json.loads(next(b.text for b in response.content if b.type == "text"))


def _claude_segment(jpeg: bytes, device: str) -> list:
    classes = "\n".join(f"{s}: {c['name']}" for s, c in CLASSES.items())
    return ask_claude([
        {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg",
                                     "data": base64.standard_b64encode(jpeg).decode()}},
        {"type": "text", "text": PROMPT.format(device=device, classes=classes)},
    ], SCHEMA)["regions"]


def _post_image(url: str, jpeg: bytes, **fields) -> dict:
    r = httpx.post(url, files={"image": ("photo.jpg", jpeg, "image/jpeg")}, data=fields, timeout=120)
    r.raise_for_status()
    return r.json()


def identify(jpeg: bytes, device: str) -> list[dict]:
    if config.SEGMENTER == "claude":
        regions = _claude_segment(jpeg, device)
    else:
        regions = _post_image(config.SEGMENTER, jpeg, device=device).get("regions", [])
    image = Image.open(io.BytesIO(jpeg))
    out = []
    for r in regions[:60]:
        try:
            x, y, w, h = (min(1.0, max(0.0, float(v))) for v in r["box"])
        except (KeyError, TypeError, ValueError):
            continue
        label, conf, provider = r.get("label"), r.get("confidence"), config.SEGMENTER
        if config.CLASSIFIER and w > 0 and h > 0:
            box = (int(x * image.width), int(y * image.height),
                   int(min(1, x + w) * image.width), int(min(1, y + h) * image.height))
            buf = io.BytesIO()
            image.crop(box).save(buf, "JPEG", quality=90)
            c = _post_image(config.CLASSIFIER, buf.getvalue(), candidates=json.dumps(list(CLASSES)))
            label, conf, provider = c.get("label", label), c.get("confidence", conf), config.CLASSIFIER
        out.append({"x": x, "y": y, "w": w, "h": h, "class_slug": label if label in CLASSES else None,
                    "text": (r.get("text") or "")[:200], "confidence": conf, "provider": provider[:200]})
    return out
