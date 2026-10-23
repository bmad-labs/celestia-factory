---
name: generate-image
description: Generate images with Azure OpenAI (gpt-image-2, FLUX.2-pro, FLUX.2-flex). Use when the user asks to generate, create, draw, or render an image, picture, illustration, icon, or artwork.
---

# Generate image

Run [`scripts/generate_image.py`](scripts/generate_image.py) from the repo root. It reads `AZURE_OPENAI_ENDPOINT`, `AZURE_OPENAI_API_KEY`, and `AZURE_OPENAI_AVAILABLE_MODELS` from `./.env`, saves each image, and prints one absolute path per line. Python stdlib only; nothing to install.

```bash
python .claude/skills/generate-image/scripts/generate_image.py "<prompt>" [--model M] [--size WxH] [--out PATH]
```

`--help` lists every flag; `--list-models` prints the deployments in `.env`.

## Steps

1. **Write the prompt.** Expand the user's request into a concrete description: subject, composition, style, lighting, palette, and any text that must appear in the image. Keep every detail the user gave, word for word.
2. **Pick the model** from the table below. Default `gpt-image-2`. Use the model the user names when they name one.
3. **Run the script.** Default output is `_output/images/<timestamp>-<slug>.<ext>`. Pass `--out` with a file name when the user names a destination, or a directory for several images.
4. **Look at the result.** Read each printed path to view the image, and check it against the prompt. Done when every printed file matches the request; on a visible miss (wrong subject, missing element, garbled required text), revise the prompt and regenerate once, then show the user both attempts.
5. **Report** the saved paths and the final prompt.

## Models

| Model | Strength | Flags that apply |
|---|---|---|
| `gpt-image-2` | Follows long prompts, renders text in images, transparent backgrounds | `--size` (`1024x1024`, `1536x1024`, `1024x1536`, `auto`), `--quality low\|medium\|high\|auto`, `--background transparent\|opaque\|auto`, `--format png\|jpeg\|webp`, `--n` |
| `FLUX.2-pro` | Photorealism, highest FLUX quality | `--size WxH` (any width and height, sent as `width`/`height`), `--n` |
| `FLUX.2-flex` | Faster, cheaper FLUX drafts | same as `FLUX.2-pro` |

FLUX returns JPEG; the script sets the file extension from the image bytes, so a `--out foo.png` FLUX run saves `foo.jpg`. Use the printed path, not the requested one.

Use `--quality low` for drafts and iteration; it is much cheaper than `high`.

## Endpoints

The script routes by model name, so the agent only passes `--model`. Recorded here for debugging an HTTP error:

- `gpt-image-*`: `POST {AZURE_OPENAI_ENDPOINT}/images/generations` (OpenAI v1 API, `api-key` header).
- `FLUX.*`: `POST {resource}/providers/blackforestlabs/v1/flux-2-pro|flux-2-flex?api-version=preview`, where `{resource}` is `AZURE_OPENAI_ENDPOINT` with `/openai/v1` removed. A FLUX request to `/openai/v1/images/generations` returns 404.

For FLUX the script sends only prompt, size, and `--n`; gpt-image flags are dropped. On an HTTP 400 the script prints the response body, which names the rejected field; fix that field before retrying.

`.env` holds the API key. Read keys through the script; when showing `.env` to the user, mask `AZURE_OPENAI_API_KEY`.
