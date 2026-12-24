# Parts & Teardown (by Fix My MedTech)

A standalone service that turns "what is usually inside this kind of device" into
"what is confirmed inside this exact model", one guided teardown at a time.

It has its own database, web interface and API. Fix My MedTech is one client of it;
any other platform can be another.

## Run it

```bash
cd parts-service
cp .env.example .env        # set SECRET_KEY, and SIGNUP=open for the first account
docker compose up --build -d
# web: http://localhost:8891   API docs: http://localhost:8891/api/docs
```

Without Docker: `pip install -r requirements.txt && uvicorn app.main:app --port 8891`.
Create a workspace (the key is shown once): `python -m app.cli create-workspace "My workshop"`,
or set `SIGNUP=open` and use the sign-up box on the first page.

With the whole Fix My MedTech local stack (`docker-compose.local.yml`), the service is
started and connected for you. The device page then has **Open the device**.

Test: `python tests/test_flow.py`.

## Connect a platform

Every call carries `Authorization: Bearer <workspace key>`.

| Call | What for |
| --- | --- |
| `GET /api/v1/bom?brand=&model=` | The parts list of a model, each line with its status and why it is listed |
| `GET /api/v1/bom?type=` | The generic list for a device type |
| `GET /api/v1/device-types` | The 37 device types |
| `POST /api/v1/sessions` | Start a guided teardown; returns the `url` to send the engineer to |
| `GET /api/v1/sessions?external_ref=` | Sessions for your own device id |
| `POST /api/v1/sessions/{id}/photos` · `/parts` | Do it from your own interface |
| `POST /api/v1/manuals/parts` | Add parts you extracted from a manual yourself |
| `GET /api/v1/dataset` | Your confirmed photos and labels, to train a model |

A session `url` is a capability link: whoever has it can work on that session for 30 days.

## How sure is a line?

| Status | Meaning |
| --- | --- |
| confirmed | An engineer saw it in this model |
| manual | A manual of this model lists it (with page) |
| suggested | An image model saw it and nobody has checked |
| generic | Only the device type's template says so |
| absent | Engineers looked and it isn't there |

Engineers outrank manuals. Each workspace counts once, with its latest answer.

## Part categories

Three levels, one question each:

1. **Family** (15): what does it do? Power, fluidics, boards, sensors…
2. **Part class** (163): what kind of thing is it? Stepper motor, SMPS, check valve…
3. **Specific part**: which exact one? Maker, part number, specs, quantity.

A class belongs to one family (`family` in `data/generic_bom.json`). "Can it be made
locally, and how" is a property of a part, not a category.

## Plug in your own models

Two optional stages, each either built in or a URL of yours (`examples/model_server.py`):

- `VISION_SEGMENTER=claude` or a URL. Receives multipart `image` and `device`, returns
  `{"regions": [{"box": [x, y, w, h], "label": "cooling_fan", "text": "24V", "confidence": 0.8}]}`
  with the box as fractions of the image (0 to 1). Only `box` is required.
- `VISION_CLASSIFIER=<url>` (optional). Receives one cropped `image` and `candidates`
  (JSON list of part classes), returns `{"label": "...", "confidence": 0.9}`.

Their output is only ever a suggestion until a person accepts it.

## Manuals

With `ANTHROPIC_API_KEY` set, a manual PDF (uploaded, or attached from iFixit) is read
into parts with their page numbers. Server-side model fallbacks are enabled. The default
model needs 30-day data retention on the Anthropic account.

## iFixit

Each workspace can store its own iFixit API key (encrypted), which iFixit requires from
1 January 2027. Guides are CC BY-NC-SA: keep the attribution and link, get a licence for
commercial use, and do not train models on iFixit content. Publishing a teardown back to
iFixit is not built; a session can be exported as Markdown.

## Settings

See `.env.example`. `PUBLIC_URL` must be the address engineers' phones can reach.
