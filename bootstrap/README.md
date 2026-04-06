# init.autometa.tech — Server Bootstrap Service

A serverless bootstrap system hosted on AWS Lambda + API Gateway. Serves shell scripts for setting up new Linux servers with a single `curl | bash` command.

## Architecture

```
curl -sL 'https://init.autometa.tech/<build>?token=<secret>' | bash
                        │
                        ▼
              API Gateway (init.autometa.tech)
              CNAME → d-zjj9q3quii.execute-api.us-east-1.amazonaws.com
                        │
                        ▼
              Lambda: server-bootstrap
              ├── Validates token against /bootstrap/TOKEN in Parameter Store
              ├── Extracts build name from URL path
              └── Returns matching .sh file (or lists available builds)
```

## How It Works

- Each **build** is a `.sh` file in this directory
- The Lambda zip contains `lambda_function.py` + all `.sh` files
- URL path maps directly to filename: `/linux` → `linux.sh`, `/minimal` → `minimal.sh`
- Token auth: query param `?token=<secret>` validated against `/bootstrap/TOKEN` in AWS Parameter Store
- Hitting the base URL with no build path lists all available builds

## Available Builds

| Build | URL | What it does |
|-------|-----|-------------|
| `linux` | `https://init.autometa.tech/linux?token=autometa` | Full setup: Homebrew, ZSH, oh-my-zsh, plugins, all env vars from Parameter Store, SSH key from Secrets Manager, git config, Node.js, Claude Code |
| `minimal` | `https://init.autometa.tech/minimal?token=autometa` | Essentials only: git config, SSH key, env vars from Parameter Store, GitHub auth. No Homebrew, no ZSH, no Claude. Under 60 seconds. |

## Creating a New Build

### 1. Write the script

Create a new `.sh` file in this directory:

```bash
# bootstrap/my-new-build.sh
#!/bin/bash
set -euo pipefail

REGION="${AWS_DEFAULT_REGION:-us-east-1}"

# Helper to read from Parameter Store
ssm_get() {
    local name="$1"
    local decrypt="${2:-false}"
    if [ "$decrypt" = "true" ]; then
        aws ssm get-parameter --name "$name" --with-decryption --query Parameter.Value --output text --region "$REGION" 2>/dev/null
    else
        aws ssm get-parameter --name "$name" --query Parameter.Value --output text --region "$REGION" 2>/dev/null
    fi
}

# Helper to read from Secrets Manager
secret_get() {
    aws secretsmanager get-secret-value --secret-id "$1" --query SecretString --output text --region "$REGION" 2>/dev/null
}

# Always check for AWS CLI first
if ! command -v aws &>/dev/null; then
    echo "AWS CLI not found. Install it first."
    exit 1
fi

if ! aws sts get-caller-identity --region "$REGION" &>/dev/null; then
    echo "AWS CLI not configured. Run 'aws configure' first."
    exit 1
fi

# ... your setup steps here ...
```

### 2. Deploy

```bash
cd bootstrap
zip -j /tmp/bootstrap.zip lambda_function.py *.sh
# BUT exclude files that aren't builds (like deploy.sh):
zip -j /tmp/bootstrap.zip lambda_function.py linux.sh minimal.sh my-new-build.sh

aws lambda update-function-code \
    --function-name server-bootstrap \
    --zip-file fileb:///tmp/bootstrap.zip \
    --region us-east-1
```

Or use the deploy script for a full teardown/rebuild:
```bash
./deploy.sh
```

### 3. Test

```bash
# Should return your script
curl -s 'https://init.autometa.tech/my-new-build?token=autometa' | head -5

# Should list it as available
curl -s 'https://init.autometa.tech/nonexistent?token=autometa'
```

## AWS Resources

| Resource | Name/ARN | Purpose |
|----------|----------|---------|
| Lambda | `server-bootstrap` | Serves build scripts |
| API Gateway | `kroc9qtcb7` (server-bootstrap) | Routes requests, handles custom domain |
| Custom Domain | `init.autometa.tech` | CNAME to API Gateway regional endpoint |
| ACM Certificate | `*.autometa.tech` | Wildcard TLS cert for custom domain |
| Route53 | `autometa.tech` (zone Z08107223B5ZJ7DI0SUP6) | DNS |
| SSM Parameter | `/bootstrap/TOKEN` | Auth token (SecureString) |
| IAM Role | `lambda-bootstrap-role` | Lambda execution + SSM read |

## Parameter Store Layout

All builds pull from these paths:

```
/bootstrap/TOKEN                              ← auth token (SecureString)
/config/AWS_DEFAULT_REGION                    ← us-east-1
/node/NODE_TLS_REJECT_UNAUTHORIZED            ← 0
/zsh/ZSH                                     ← ~/.oh-my-zsh
/zsh/ZSH_THEME                               ← robbyrussell
/zsh/ZSH_AI_PROVIDER                         ← anthropic
/splunk/SPLUNK_HOST                           ← hostname
/splunk/SPLUNK_PORT                           ← 8089
/splunk/SPLUNK_USER                           ← admin
/splunk/SPLUNK_PASS                           ← (SecureString)
/anthropic/ANTHROPIC_API_KEY                  ← (SecureString)
/beaunewcomb/GITHUB_PERSONAL_ACCESS_TOKEN     ← (SecureString)
/git/GIT_USER_NAME                            ← Beau Newcomb
/git/GIT_USER_EMAIL                           ← beaunewcomb@gmail.com
/config/BREW_PACKAGES                         ← zsh ncurses pcre2
```

Secrets Manager:
```
beaunewcomb/ssh-private-key                   ← SSH private key (not yet created)
```

## Changing the Token

```bash
aws ssm put-parameter --name /bootstrap/TOKEN --value "new-token" --type SecureString --overwrite
```

Takes effect immediately — no Lambda redeploy needed.

## Build Ideas

- `splunk-dev` — Full Splunk development environment (Splunk, MCP server, splunk-ninja repo)
- `docker-host` — Docker + Docker Compose + common images
- `mac` — macOS variant (Homebrew paths differ, uses launchd not systemd)
- `ci-runner` — Minimal CI agent setup (git, docker, node, python)
