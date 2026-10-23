#!/usr/bin/env python3
"""Generate images with Azure OpenAI deployments. Stdlib only.

gpt-image-* models go to {endpoint}/images/generations (OpenAI v1 API).
FLUX.* models go to {resource}/providers/blackforestlabs/v1/<flux-slug>?api-version=preview,
with --size WxH sent as width/height.

Reads AZURE_OPENAI_ENDPOINT, AZURE_OPENAI_API_KEY, AZURE_OPENAI_AVAILABLE_MODELS
from ./.env (variables already set in the environment win).

Prints one saved file path per line on stdout; errors go to stderr with exit 1.
"""
import argparse
import base64
import datetime
import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

DEFAULT_MODEL = "gpt-image-2"
DEFAULT_OUT_DIR = "_output/images"


def load_env(path: Path) -> None:
    if not path.is_file():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        value = value.strip().strip('"').strip("'")
        os.environ.setdefault(key.strip(), value)


def require(name: str) -> str:
    value = os.environ.get(name)
    if not value:
        sys.exit(f"error: {name} missing from environment and .env")
    return value


def slugify(text: str, limit: int = 40) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return slug[:limit].rstrip("-") or "image"


def post_json(url: str, api_key: str, body: dict) -> dict:
    request = urllib.request.Request(
        url,
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json", "api-key": api_key},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=300) as response:
            return json.loads(response.read())
    except urllib.error.HTTPError as error:
        detail = error.read().decode("utf-8", errors="replace")
        sys.exit(f"error: HTTP {error.code} from {url}\n{detail}")
    except urllib.error.URLError as error:
        sys.exit(f"error: cannot reach {url}: {error.reason}")


def image_extension(data: bytes) -> str:
    if data.startswith(b"\x89PNG"):
        return "png"
    if data.startswith(b"\xff\xd8"):
        return "jpg"
    if data[8:12] == b"WEBP":
        return "webp"
    return "bin"


def build_request(endpoint: str, args: argparse.Namespace) -> tuple[str, dict]:
    body = {"model": args.model, "prompt": args.prompt, "n": args.n}
    if args.model.lower().startswith("flux"):
        resource = re.sub(r"/openai/v1$", "", endpoint)
        slug = args.model.lower().replace(".", "-")
        url = f"{resource}/providers/blackforestlabs/v1/{slug}?api-version=preview"
        match = re.fullmatch(r"(\d+)x(\d+)", (args.size or "1024x1024").lower())
        if not match:
            sys.exit(f"error: FLUX needs --size WxH, got {args.size!r}")
        body.update(width=int(match[1]), height=int(match[2]))
        return url, body
    for field in ("size", "quality", "background", "output_format"):
        value = getattr(args, field)
        if value:
            body[field] = value
    return f"{endpoint}/images/generations", body


def fetch_bytes(url: str) -> bytes:
    with urllib.request.urlopen(url, timeout=300) as response:
        return response.read()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("prompt", help="image description")
    parser.add_argument("--model", default=DEFAULT_MODEL, help=f"deployment name (default {DEFAULT_MODEL})")
    parser.add_argument("--size", help="WxH, e.g. 1024x1024, 1536x1024, 1024x1536 (gpt-image also: auto)")
    parser.add_argument("--quality", help="gpt-image: low | medium | high | auto")
    parser.add_argument("--n", type=int, default=1, help="number of images")
    parser.add_argument("--background", help="gpt-image: transparent | opaque | auto")
    parser.add_argument("--format", dest="output_format", help="png | jpeg | webp")
    parser.add_argument("--out", help="output file (n=1) or directory")
    parser.add_argument("--env", default=".env", help="path to .env (default ./.env)")
    parser.add_argument("--list-models", action="store_true", help="print AZURE_OPENAI_AVAILABLE_MODELS and exit")
    args = parser.parse_args()

    load_env(Path(args.env))

    if args.list_models:
        print("\n".join(os.environ.get("AZURE_OPENAI_AVAILABLE_MODELS", "").split(",")))
        return

    endpoint = require("AZURE_OPENAI_ENDPOINT").rstrip("/")
    api_key = require("AZURE_OPENAI_API_KEY")

    url, body = build_request(endpoint, args)
    result = post_json(url, api_key, body)
    images = result.get("data") or []
    if not images:
        sys.exit(f"error: response has no images\n{json.dumps(result, indent=2)[:2000]}")

    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    out = Path(args.out) if args.out else Path(DEFAULT_OUT_DIR)
    single_file = out.suffix != "" and len(images) == 1

    for index, image in enumerate(images, start=1):
        if "b64_json" in image:
            data = base64.b64decode(image["b64_json"])
        elif "url" in image:
            data = fetch_bytes(image["url"])
        else:
            sys.exit(f"error: image entry has neither b64_json nor url: {list(image)}")

        extension = image_extension(data)
        if single_file:
            # Keep the caller's name but fix a suffix that lies about the bytes (FLUX returns JPEG).
            given = out.suffix.lower().lstrip(".")
            same = given == extension or {given, extension} == {"jpg", "jpeg"}
            path = out if same else out.with_suffix(f".{extension}")
        else:
            suffix = f"-{index}" if len(images) > 1 else ""
            path = out / f"{stamp}-{slugify(args.prompt)}{suffix}.{extension}"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        print(path.resolve())

        revised = image.get("revised_prompt")
        if revised:
            print(f"revised_prompt: {revised}", file=sys.stderr)


if __name__ == "__main__":
    main()
