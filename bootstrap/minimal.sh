#!/bin/bash
set -euo pipefail

# ============================================================================
# Minimal Bootstrap — shell, git, SSH, env vars
# ============================================================================
# Just the essentials to get a working shell on a fresh server.
# No Homebrew, no Claude, no Node. Under 60 seconds.
#
# Usage: curl -sL 'https://init.autometa.tech/minimal?token=autometa' | bash
# ============================================================================

REGION="${AWS_DEFAULT_REGION:-us-east-1}"

echo "=========================================="
echo "  Minimal Bootstrap"
echo "=========================================="
echo ""

ssm_get() {
    local name="$1"
    local decrypt="${2:-false}"
    if [ "$decrypt" = "true" ]; then
        aws ssm get-parameter --name "$name" --with-decryption --query Parameter.Value --output text --region "$REGION" 2>/dev/null
    else
        aws ssm get-parameter --name "$name" --query Parameter.Value --output text --region "$REGION" 2>/dev/null
    fi
}

secret_get() {
    aws secretsmanager get-secret-value --secret-id "$1" --query SecretString --output text --region "$REGION" 2>/dev/null
}

# Homebrew's path differs between Linux and Mac. Prints the one that exists.
brew_bin() {
    local p
    for p in /home/linuxbrew/.linuxbrew/bin/brew /opt/homebrew/bin/brew; do
        [ -x "$p" ] && { echo "$p"; return 0; }
    done
    return 1
}

# ------------------------------------------
# Step 1: Verify AWS CLI + access
# ------------------------------------------
echo "[1/5] Verifying AWS CLI..."
if ! command -v aws &>/dev/null; then
    echo "  AWS CLI not found — attempting install via Homebrew..."
    if command -v brew &>/dev/null; then
        brew install awscli
    elif brew_bin >/dev/null; then
        eval "$("$(brew_bin)" shellenv)"
        brew install awscli
    else
        echo "ERROR: Neither AWS CLI nor Homebrew found."
        echo "  Install AWS CLI: https://docs.aws.amazon.com/cli/latest/userguide/getting-started-install.html"
        echo "  Or install Homebrew first: /bin/bash -c \"\$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)\""
        exit 1
    fi
fi

if ! aws sts get-caller-identity --region "$REGION" &>/dev/null; then
    echo "ERROR: AWS CLI installed but not configured. Run 'aws configure' first."
    exit 1
fi
echo "  OK"

# ------------------------------------------
# Step 2: Git config
# ------------------------------------------
echo "[2/5] Configuring git..."
GIT_NAME=$(ssm_get /git/GIT_USER_NAME)
GIT_EMAIL=$(ssm_get /git/GIT_USER_EMAIL)
git config --global user.name "$GIT_NAME"
git config --global user.email "$GIT_EMAIL"
git config --global init.defaultBranch main
git config --global pull.rebase false
echo "  $GIT_NAME <$GIT_EMAIL>"

# ------------------------------------------
# Step 3: SSH key
# ------------------------------------------
echo "[3/5] Setting up SSH..."
mkdir -p ~/.ssh
chmod 700 ~/.ssh

SSH_KEY=$(secret_get "beaunewcomb/ssh-private-key" 2>/dev/null || echo "")
if [ -n "$SSH_KEY" ] && [ "$SSH_KEY" != "null" ]; then
    echo "$SSH_KEY" > ~/.ssh/id_ed25519
    chmod 600 ~/.ssh/id_ed25519
    ssh-keygen -y -f ~/.ssh/id_ed25519 > ~/.ssh/id_ed25519.pub 2>/dev/null || true
    chmod 644 ~/.ssh/id_ed25519.pub
    echo "  SSH key installed"
else
    echo "  No SSH key in Secrets Manager — skipping"
fi

if [ ! -f ~/.ssh/config ]; then
    cat > ~/.ssh/config << 'SSHCONFIG'
Host github.com
    IdentityFile ~/.ssh/id_ed25519
    StrictHostKeyChecking accept-new

Host *
    ServerAliveInterval 60
    ServerAliveCountMax 3
SSHCONFIG
    chmod 600 ~/.ssh/config
fi

# ------------------------------------------
# Step 4: Environment variables
# ------------------------------------------
echo "[4/5] Setting up environment..."

# Write a simple .bashrc with all Parameter Store vars
cat > ~/.bashrc_bootstrap << 'ENVRC'
# Environment from AWS Parameter Store
export NODE_TLS_REJECT_UNAUTHORIZED="$(aws ssm get-parameter --name /node/NODE_TLS_REJECT_UNAUTHORIZED --query Parameter.Value --output text 2>/dev/null)"
export AWS_DEFAULT_REGION="$(aws ssm get-parameter --name /config/AWS_DEFAULT_REGION --query Parameter.Value --output text 2>/dev/null)"
export SPLUNK_HOST="$(aws ssm get-parameter --name /splunk/SPLUNK_HOST --query Parameter.Value --output text 2>/dev/null)"
export SPLUNK_PORT="$(aws ssm get-parameter --name /splunk/SPLUNK_PORT --query Parameter.Value --output text 2>/dev/null)"
export SPLUNK_USER="$(aws ssm get-parameter --name /splunk/SPLUNK_USER --query Parameter.Value --output text 2>/dev/null)"
export SPLUNK_PASS="$(aws ssm get-parameter --name /splunk/SPLUNK_PASS --with-decryption --query Parameter.Value --output text 2>/dev/null)"
export ANTHROPIC_API_KEY="$(aws ssm get-parameter --name /anthropic/ANTHROPIC_API_KEY --with-decryption --query Parameter.Value --output text 2>/dev/null)"
export GITHUB_PERSONAL_ACCESS_TOKEN="$(aws ssm get-parameter --name /beaunewcomb/GITHUB_PERSONAL_ACCESS_TOKEN --with-decryption --query Parameter.Value --output text 2>/dev/null)"
ENVRC

# Source it from .bashrc if not already there
if ! grep -q "bashrc_bootstrap" ~/.bashrc 2>/dev/null; then
    echo "" >> ~/.bashrc
    echo "# Parameter Store env vars" >> ~/.bashrc
    echo "[ -f ~/.bashrc_bootstrap ] && source ~/.bashrc_bootstrap" >> ~/.bashrc
fi

echo "  Env vars configured (sourced from ~/.bashrc_bootstrap)"

# ------------------------------------------
# Step 5: GitHub auth
# ------------------------------------------
echo "[5/5] Configuring GitHub CLI auth..."
GH_TOKEN=$(ssm_get /beaunewcomb/GITHUB_PERSONAL_ACCESS_TOKEN true)
if [ -n "$GH_TOKEN" ] && command -v gh &>/dev/null; then
    echo "$GH_TOKEN" | gh auth login --with-token 2>/dev/null && echo "  gh CLI authenticated" || echo "  gh CLI not available"
else
    # Just set git credential helper for HTTPS
    git config --global credential.helper store
    echo "https://beaunewcomb79:${GH_TOKEN}@github.com" > ~/.git-credentials 2>/dev/null || true
    chmod 600 ~/.git-credentials 2>/dev/null || true
    echo "  Git HTTPS credentials stored"
fi

echo ""
echo "=========================================="
echo "  Minimal bootstrap complete!"
echo "=========================================="
echo ""
echo "  source ~/.bashrc to load env vars"
echo ""
echo "  For full setup (Homebrew, ZSH, Claude Code):"
echo "    curl -sL 'https://init.autometa.tech/bootstrap?token=autometa' | bash"
echo ""
