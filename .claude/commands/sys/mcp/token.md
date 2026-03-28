# sys:mcp:token — Generate or Rotate an Encrypted MCP Bearer Token

Generate a new RSA-encrypted MCP bearer token via the Splunk MCP Server's built-in REST
endpoint and update `.mcp.json` with it. No reverse engineering needed — the endpoint is
part of the `Splunk_MCP_Server` app.

> **Requires environment variables:** Set `SPLUNK_USERNAME` and `SPLUNK_PASSWORD` before running.
> Example: `export SPLUNK_USERNAME=admin && export SPLUNK_PASSWORD=yourpassword`

## Parse Arguments

Extract from `$ARGUMENTS`:
- `--user <username>` — Splunk username to mint the token for (default: `admin`)
- `--expires <duration>` — Token expiry (default: `+30d`). Accepts Splunk relative time (`+30d`, `+1h`) or ISO datetime
- `--rotate-keys` — Also rotate the server's RSA key pair before minting (use when keys are compromised or for scheduled rotation)
- `--show` — Print the token to stdout (default: hidden for security)
- `--no-update` — Generate token but do NOT update `.mcp.json` (just print)

Examples:
- `/sys:mcp:token` — Generate 30-day token for admin, update `.mcp.json`
- `/sys:mcp:token --user admin --expires +90d`
- `/sys:mcp:token --rotate-keys` — Rotate RSA keys then mint new token
- `/sys:mcp:token --no-update --show` — Generate and print, don't write to file

## Steps

### Step 1: Parse Arguments

Set defaults:
- `USERNAME = admin`
- `EXPIRES = +30d`
- `ROTATE_KEYS = false`
- `SHOW_TOKEN = false`
- `UPDATE_FILE = true`

Override from `$ARGUMENTS`.

### Step 2: Optionally Rotate RSA Keys

If `--rotate-keys` was specified:

```bash
curl -sk -u $SPLUNK_USERNAME:$SPLUNK_PASSWORD \
  https://localhost:8089/servicesNS/nobody/Splunk_MCP_Server/mcp_token \
  -d action=rotate \
  -d output_mode=json \
  | python3 -c "
import json, sys
r = json.load(sys.stdin)
if 'error' in r:
    print('ERROR:', r['error'])
    sys.exit(1)
print('Keys rotated at:', r.get('rotated_at'))
print('Fingerprint:', r.get('public_key_fingerprint', '?')[:16], '...')
"
```

Report the rotation result before proceeding.

### Step 3: Generate the Encrypted Token

```bash
python3 -c "
import urllib.request, urllib.parse, json, sys, os

username = '$USERNAME'
expires_on = '$EXPIRES'
base_url = 'https://localhost:8089'
endpoint = f'{base_url}/servicesNS/nobody/Splunk_MCP_Server/mcp_token'
params = urllib.parse.urlencode({'username': username, 'expires_on': expires_on, 'output_mode': 'json'})
url = f'{endpoint}?{params}'

import ssl, base64
ctx = ssl.create_default_context()
ctx.check_hostname = False
ctx.verify_mode = ssl.CERT_NONE

creds = base64.b64encode(f'{os.environ[\"SPLUNK_USERNAME\"]}:{os.environ[\"SPLUNK_PASSWORD\"]}'.encode()).decode()
req = urllib.request.Request(url, headers={'Authorization': f'Basic {creds}'})
try:
    with urllib.request.urlopen(req, context=ctx) as resp:
        data = json.load(resp)
        if 'token' in data:
            print(data['token'])
        else:
            print('ERROR:', json.dumps(data), file=sys.stderr)
            sys.exit(1)
except Exception as e:
    print(f'ERROR: {e}', file=sys.stderr)
    sys.exit(1)
"
```

Capture the output as `NEW_TOKEN`. If the command exits non-zero, stop and report the error.

### Step 4: Update .mcp.json

If `--no-update` was NOT specified, update the project's `.mcp.json` with the new token.

Read the current `.mcp.json`, find the `splunk` server entry under `mcpServers`, and replace the Bearer token value in the `Authorization` header arg:

```python
python3 -c "
import json, sys

new_token = sys.argv[1]
mcp_path = '.mcp.json'

with open(mcp_path) as f:
    config = json.load(f)

splunk = config.get('mcpServers', {}).get('splunk', {})
args = splunk.get('args', [])

# Find the --header arg and update the Authorization value
for i, arg in enumerate(args):
    if arg == '--header' and i + 1 < len(args):
        if args[i+1].startswith('Authorization: Bearer '):
            args[i+1] = f'Authorization: Bearer {new_token}'
            break

with open(mcp_path, 'w') as f:
    json.dump(config, f, indent=2)
print('Updated .mcp.json')
" \"\$NEW_TOKEN\"
```

### Step 5: Report

Output a summary:

```
MCP Token Generated
  User:    <USERNAME>
  Expires: <EXPIRES> from now
  Blocks:  <N> (token length / RSA block size — normal for JWT tokens)
  File:    .mcp.json updated ✓

Next step: restart Claude Code or run /mcp to reload the server connection.
```

If `--show` was specified, also print the token value.

If `--no-update` was specified, print a reminder that `.mcp.json` was NOT updated.

### Notes

**How this works:**
The `Splunk_MCP_Server` app exposes a REST endpoint at:
```
GET https://localhost:8089/servicesNS/nobody/Splunk_MCP_Server/mcp_token
```

It:
1. Creates a Splunk JWT token with `audience: mcp` via `services/authorization/tokens`
2. Encrypts it with the server's RSA public key (PKCS#1 v1.5, multi-block base64)
3. Returns `{"token": "<encrypted>"}` — the value goes directly in `Authorization: Bearer`

The server's RSA private key lives in `storage/passwords` under `Splunk_MCP_Server:private_key:`.
Key rotation (`--rotate-keys`) generates a new RSA pair and invalidates all previously issued tokens.

**Capability required:** `mcp_tool_admin` (admin has this by default)

**Token format:** `<base64_block1>.<base64_block2>` — the `.` separator means the JWT was split
across RSA blocks (normal — JWTs are too large for a single 2048-bit RSA operation).
