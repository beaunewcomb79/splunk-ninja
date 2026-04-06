"""
Bootstrap server — serves build scripts by name with token auth.

URL pattern:
    https://init.autometa.tech/<build>?token=<secret>

Examples:
    https://init.autometa.tech/bootstrap?token=autometa     ← full setup
    https://init.autometa.tech/minimal?token=autometa        ← just shell + git
    https://init.autometa.tech/splunk-dev?token=autometa     ← splunk dev env

Builds are .sh files bundled in the Lambda zip. Add a new build by
creating a new .sh file in the bootstrap/ directory and redeploying.
"""

import os
import glob
import boto3


def handler(event, context):
    # Get token from query string
    params = event.get("queryStringParameters") or {}
    provided_token = params.get("token", "")

    # Validate against stored token
    ssm = boto3.client("ssm", region_name=os.environ.get("AWS_REGION", "us-east-1"))
    try:
        stored = ssm.get_parameter(Name="/bootstrap/TOKEN", WithDecryption=True)
        expected_token = stored["Parameter"]["Value"]
    except Exception:
        return {
            "statusCode": 500,
            "body": "Bootstrap token not configured in Parameter Store (/bootstrap/TOKEN)",
        }

    if not provided_token or provided_token != expected_token:
        return {
            "statusCode": 403,
            "body": "Invalid or missing token. Usage: curl -sL 'https://init.autometa.tech/<build>?token=<secret>' | bash",
        }

    # Extract build name from path
    path = event.get("path", "") or event.get("rawPath", "") or ""
    # Strip leading slash and stage prefix (e.g., /prod/bootstrap → bootstrap)
    build = path.strip("/").split("/")[-1] if path.strip("/") else ""

    if not build:
        # No build specified — serve the README as documentation
        readme_path = os.path.join(os.path.dirname(__file__), "README.md")
        if os.path.isfile(readme_path):
            with open(readme_path) as f:
                return {
                    "statusCode": 200,
                    "headers": {"Content-Type": "text/plain"},
                    "body": f.read(),
                }
        # Fallback if README missing
        script_dir = os.path.dirname(__file__)
        builds = sorted(
            os.path.splitext(os.path.basename(f))[0]
            for f in glob.glob(os.path.join(script_dir, "*.sh"))
        )
        return {
            "statusCode": 200,
            "headers": {"Content-Type": "text/plain"},
            "body": "Available builds:\n" + "\n".join(f"  - {b}" for b in builds)
            + "\n\nUsage: curl -sL 'https://init.autometa.tech/<build>?token=autometa' | bash\n",
        }

    # Find and return the build script
    script_path = os.path.join(os.path.dirname(__file__), f"{build}.sh")
    if not os.path.isfile(script_path):
        script_dir = os.path.dirname(__file__)
        available = sorted(
            os.path.splitext(os.path.basename(f))[0]
            for f in glob.glob(os.path.join(script_dir, "*.sh"))
        )
        return {
            "statusCode": 404,
            "body": f"Build '{build}' not found.\n\nAvailable builds:\n"
            + "\n".join(f"  - {b}" for b in available) + "\n",
        }

    with open(script_path) as f:
        script = f.read()

    return {
        "statusCode": 200,
        "headers": {"Content-Type": "text/plain"},
        "body": script,
    }
