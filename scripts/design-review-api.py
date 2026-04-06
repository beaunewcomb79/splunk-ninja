#!/usr/bin/env python3
"""
Design Review API — External Vision Analysis
=============================================
Sends a dashboard screenshot to the Anthropic Messages API for an independent
"fresh eyes" design critique. Returns structured findings JSON.

Requires: ANTHROPIC_API_KEY environment variable.

Usage:
  python3 scripts/design-review-api.py --screenshot /tmp/dashboard.png
  python3 scripts/design-review-api.py --screenshot /tmp/dashboard.png --rubric references/design-critique-guide.md
"""

from __future__ import annotations

import sys
import os
import json
import base64
import argparse
import urllib.request
import urllib.error

DEFAULT_MODEL = "claude-sonnet-4-6-20250514"

REVIEW_PROMPT = """You are a visual design consultant reviewing a Splunk Dashboard Studio dashboard screenshot.

Analyze the dashboard screenshot and provide structured design feedback. Evaluate:

1. **Contrast** — Can all text be read easily? Do KPI numbers stand out?
2. **Color Harmony** — Do the colors work together? Is there a coherent palette?
3. **Layout Balance** — Is visual weight distributed evenly? Clear information hierarchy?
4. **Typography** — Clear size hierarchy? Titles vs labels vs values distinguished?
5. **Accessibility** — Would colorblind users have trouble? Any text too small?
6. **Design Language** — Is there a consistent visual style (flat, glass, neumorphic)?
7. **Overall Impression** — Does it look professional and polished?

For each issue you find, provide:
- severity: "critical", "warning", or "suggestion"
- category: one of "contrast", "color_harmony", "layout_balance", "typography", "accessibility", "design_language"
- finding: what's wrong
- instruction: specific fix instruction

Respond ONLY with valid JSON in this exact format:
{
  "scores": {
    "contrast": <1-5>,
    "color_harmony": <1-5>,
    "layout_balance": <1-5>,
    "typography": <1-5>,
    "accessibility": <1-5>,
    "design_language": <1-5>,
    "overall": <1-5>
  },
  "findings": [
    {
      "severity": "critical|warning|suggestion",
      "category": "<category>",
      "finding": "<description>",
      "instruction": "<specific fix>"
    }
  ]
}"""


def call_anthropic_vision(image_path: str, rubric_text: str = "", model: str = DEFAULT_MODEL) -> dict:
    """Send screenshot to Anthropic Messages API for design review."""
    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        return {"error": "ANTHROPIC_API_KEY not set"}

    # Read and encode the image
    with open(image_path, "rb") as f:
        image_data = base64.standard_b64encode(f.read()).decode("utf-8")

    # Determine media type
    ext = os.path.splitext(image_path)[1].lower()
    media_type = "image/png" if ext == ".png" else "image/jpeg"

    # Build the prompt
    prompt = REVIEW_PROMPT
    if rubric_text:
        prompt += f"\n\nAdditional evaluation rubric:\n{rubric_text[:3000]}"

    # Build the API request
    payload = {
        "model": model,
        "max_tokens": 4096,
        "messages": [
            {
                "role": "user",
                "content": [
                    {
                        "type": "image",
                        "source": {
                            "type": "base64",
                            "media_type": media_type,
                            "data": image_data,
                        },
                    },
                    {
                        "type": "text",
                        "text": prompt,
                    },
                ],
            }
        ],
    }

    headers = {
        "Content-Type": "application/json",
        "x-api-key": api_key,
        "anthropic-version": "2023-06-01",
    }

    req = urllib.request.Request(
        "https://api.anthropic.com/v1/messages",
        data=json.dumps(payload).encode("utf-8"),
        headers=headers,
        method="POST",
    )

    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            response = json.loads(resp.read())
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace")
        return {"error": f"API error {e.code}: {body[:500]}"}
    except Exception as e:
        return {"error": f"Request failed: {e}"}

    # Extract the text response
    text = ""
    for block in response.get("content", []):
        if block.get("type") == "text":
            text += block["text"]

    if not text:
        return {"error": "Empty response from API"}

    # Parse JSON from the response (may be wrapped in markdown code block)
    text = text.strip()
    if text.startswith("```"):
        # Strip markdown code fences
        lines = text.split("\n")
        lines = [l for l in lines if not l.strip().startswith("```")]
        text = "\n".join(lines)

    try:
        result = json.loads(text)
        # Tag all findings as external source
        for f in result.get("findings", []):
            f["source"] = "external"
            f["id"] = f"EXT-{result['findings'].index(f) + 1:03d}"
        return result
    except json.JSONDecodeError:
        return {"error": f"Could not parse API response as JSON", "raw": text[:1000]}


def main():
    parser = argparse.ArgumentParser(
        description="Send dashboard screenshot to Anthropic API for design review"
    )
    parser.add_argument("--screenshot", required=True, metavar="PATH",
                        help="Path to dashboard screenshot")
    parser.add_argument("--rubric", metavar="PATH",
                        help="Path to design critique guide markdown")
    parser.add_argument("--model", default=DEFAULT_MODEL,
                        help=f"Model to use (default: {DEFAULT_MODEL})")

    args = parser.parse_args()

    if not os.path.exists(args.screenshot):
        print(json.dumps({"error": f"Screenshot not found: {args.screenshot}"}))
        sys.exit(1)

    rubric_text = ""
    if args.rubric and os.path.exists(args.rubric):
        with open(args.rubric) as f:
            rubric_text = f.read()

    result = call_anthropic_vision(args.screenshot, rubric_text, model=args.model)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
