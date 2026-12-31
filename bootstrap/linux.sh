#!/bin/bash
set -euo pipefail

# ============================================================================
# Beau's Linux Server Bootstrap
# ============================================================================
# Usage: curl -sL "https://<lambda-url>/bootstrap?token=<secret>" | bash
#
# Prerequisites:
#   - AWS CLI installed and configured with credentials that can read
#     Parameter Store and Secrets Manager
#   - Internet access for Homebrew, oh-my-zsh, npm installs
#
# What this does:
#   1. Installs Homebrew + packages
#   2. Installs & configures ZSH + oh-my-zsh + plugins
#   3. Pulls all env vars from AWS Parameter Store → ~/.zshrc
#   4. Pulls SSH private key from AWS Secrets Manager → ~/.ssh/
#   5. Configures git (name, email, default branch)
#   6. Installs Claude Code (via npm)
#   7. Installs Node.js (via Homebrew)
# ============================================================================

REGION="${AWS_DEFAULT_REGION:-us-east-1}"

echo "=========================================="
echo "  Server Bootstrap"
echo "=========================================="
echo ""

# Helper: read from Parameter Store
ssm_get() {
    local name="$1"
    local decrypt="${2:-false}"
    if [ "$decrypt" = "true" ]; then
        aws ssm get-parameter --name "$name" --with-decryption --query Parameter.Value --output text --region "$REGION" 2>/dev/null
    else
        aws ssm get-parameter --name "$name" --query Parameter.Value --output text --region "$REGION" 2>/dev/null
    fi
}

# Helper: read from Secrets Manager
secret_get() {
    local name="$1"
    aws secretsmanager get-secret-value --secret-id "$name" --query SecretString --output text --region "$REGION" 2>/dev/null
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
echo "[1/8] Verifying AWS CLI..."
if ! command -v aws &>/dev/null; then
    echo "  AWS CLI not found — installing via Homebrew..."
    if command -v brew &>/dev/null; then
        brew install awscli
    elif brew_bin >/dev/null; then
        eval "$("$(brew_bin)" shellenv)"
        brew install awscli
    else
        echo "  Homebrew not found either — installing Homebrew first..."
        NONINTERACTIVE=1 /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
        eval "$("$(brew_bin)" shellenv)"
        brew install awscli
    fi
fi

echo "  Verifying AWS access..."
if ! aws sts get-caller-identity --region "$REGION" &>/dev/null; then
    echo "ERROR: AWS CLI installed but not configured. Run 'aws configure' first."
    exit 1
fi
echo "  AWS access confirmed: $(aws sts get-caller-identity --query Arn --output text --region "$REGION")"

# ------------------------------------------
# Step 2: Install Homebrew
# ------------------------------------------
echo "[2/8] Installing Homebrew..."
if command -v brew &>/dev/null; then
    echo "  Homebrew already installed"
else
    NONINTERACTIVE=1 /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
    # Add to PATH for this session
    eval "$("$(brew_bin)" shellenv)"
fi

# Install packages
PACKAGES=$(ssm_get /config/BREW_PACKAGES)
echo "  Installing packages: $PACKAGES"
brew install $PACKAGES node 2>/dev/null || true
echo "  Packages installed"

# ------------------------------------------
# Step 3: Install ZSH + oh-my-zsh
# ------------------------------------------
echo "[3/8] Setting up ZSH + oh-my-zsh..."
ZSH_PATH=$(ssm_get /zsh/ZSH)

if [ -d "$ZSH_PATH" ]; then
    echo "  oh-my-zsh already installed"
else
    RUNZSH=no KEEP_ZSHRC=yes sh -c "$(curl -fsSL https://raw.githubusercontent.com/ohmyzsh/ohmyzsh/master/tools/install.sh)"
fi

# Install ZSH plugins
ZSH_CUSTOM="${ZSH_PATH}/custom"
if [ ! -d "${ZSH_CUSTOM}/plugins/zsh-autosuggestions" ]; then
    git clone https://github.com/zsh-users/zsh-autosuggestions "${ZSH_CUSTOM}/plugins/zsh-autosuggestions"
fi
if [ ! -d "${ZSH_CUSTOM}/plugins/zsh-syntax-highlighting" ]; then
    git clone https://github.com/zsh-users/zsh-syntax-highlighting "${ZSH_CUSTOM}/plugins/zsh-syntax-highlighting"
fi
if [ ! -d "${ZSH_CUSTOM}/plugins/zsh-ai" ]; then
    git clone https://github.com/beaunewcomb79/zsh-ai "${ZSH_CUSTOM}/plugins/zsh-ai" 2>/dev/null || echo "  zsh-ai plugin not available"
fi
echo "  ZSH plugins installed"

# ------------------------------------------
# Step 4: Build ~/.zshrc from Parameter Store
# ------------------------------------------
echo "[4/8] Building ~/.zshrc from Parameter Store..."
cat > ~/.zshrc << 'ZSHRC'
# All environment config pulled from AWS Parameter Store
export NODE_TLS_REJECT_UNAUTHORIZED="$(aws ssm get-parameter --name /node/NODE_TLS_REJECT_UNAUTHORIZED --query Parameter.Value --output text 2>/dev/null)"
export ZSH="$(aws ssm get-parameter --name /zsh/ZSH --query Parameter.Value --output text 2>/dev/null)"
export ZSH_THEME="$(aws ssm get-parameter --name /zsh/ZSH_THEME --query Parameter.Value --output text 2>/dev/null)"
export ZSH_AI_PROVIDER="$(aws ssm get-parameter --name /zsh/ZSH_AI_PROVIDER --query Parameter.Value --output text 2>/dev/null)"
export AWS_DEFAULT_REGION="$(aws ssm get-parameter --name /config/AWS_DEFAULT_REGION --query Parameter.Value --output text 2>/dev/null)"
export SPLUNK_HOST="$(aws ssm get-parameter --name /splunk/SPLUNK_HOST --query Parameter.Value --output text 2>/dev/null)"
export SPLUNK_PORT="$(aws ssm get-parameter --name /splunk/SPLUNK_PORT --query Parameter.Value --output text 2>/dev/null)"
export SPLUNK_USER="$(aws ssm get-parameter --name /splunk/SPLUNK_USER --query Parameter.Value --output text 2>/dev/null)"
export SPLUNK_PASS="$(aws ssm get-parameter --name /splunk/SPLUNK_PASS --with-decryption --query Parameter.Value --output text 2>/dev/null)"
export ANTHROPIC_API_KEY="$(aws ssm get-parameter --name /anthropic/ANTHROPIC_API_KEY --with-decryption --query Parameter.Value --output text 2>/dev/null)"
export GITHUB_PERSONAL_ACCESS_TOKEN="$(aws ssm get-parameter --name /beaunewcomb/GITHUB_PERSONAL_ACCESS_TOKEN --with-decryption --query Parameter.Value --output text 2>/dev/null)"

# Oh My Zsh plugins (must be after ZSH and ZSH_THEME are set)
plugins=(git zsh-autosuggestions zsh-ai zsh-syntax-highlighting)

source $ZSH/oh-my-zsh.sh

# Set up Homebrew environment for zsh
for p in /home/linuxbrew/.linuxbrew/bin/brew /opt/homebrew/bin/brew; do
    [ -x "$p" ] && eval "$("$p" shellenv)" && break
done

# Aliases
alias clauded='claude --dangerously-skip-permissions'
ZSHRC

echo "  ~/.zshrc written"

# ------------------------------------------
# Step 5: SSH key from Secrets Manager
# ------------------------------------------
echo "[5/8] Setting up SSH key..."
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
    echo "  No SSH key found in Secrets Manager (beaunewcomb/ssh-private-key)"
    echo "  To add one later: aws secretsmanager create-secret --name beaunewcomb/ssh-private-key --secret-string file://~/.ssh/id_ed25519"
fi

# SSH config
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
    echo "  SSH config written"
fi

# ------------------------------------------
# Step 6: Git config
# ------------------------------------------
echo "[6/8] Configuring git..."
GIT_NAME=$(ssm_get /git/GIT_USER_NAME)
GIT_EMAIL=$(ssm_get /git/GIT_USER_EMAIL)
git config --global user.name "$GIT_NAME"
git config --global user.email "$GIT_EMAIL"
git config --global init.defaultBranch main
git config --global pull.rebase false
echo "  git configured: $GIT_NAME <$GIT_EMAIL>"

# ------------------------------------------
# Step 7: Install Claude Code
# ------------------------------------------
echo "[7/8] Installing Claude Code..."
if command -v claude &>/dev/null; then
    echo "  Claude Code already installed"
else
    npm install -g @anthropic-ai/claude-code 2>/dev/null && echo "  Claude Code installed" || echo "  Claude Code install failed (may need sudo)"
fi

# ------------------------------------------
# Step 8: Set default shell to ZSH
# ------------------------------------------
echo "[8/8] Setting default shell..."
ZSH_BIN=$(which zsh 2>/dev/null || echo "$(dirname "$(brew_bin)")/zsh")
if [ -f "$ZSH_BIN" ]; then
    if [ "$SHELL" != "$ZSH_BIN" ]; then
        # Add to /etc/shells if not there
        grep -q "$ZSH_BIN" /etc/shells 2>/dev/null || echo "$ZSH_BIN" | sudo tee -a /etc/shells
        sudo chsh -s "$ZSH_BIN" "$(whoami)" 2>/dev/null && echo "  Default shell set to zsh" || echo "  Could not change shell (run: chsh -s $ZSH_BIN)"
    else
        echo "  Already using zsh"
    fi
fi

echo ""
echo "=========================================="
echo "  Bootstrap complete!"
echo "=========================================="
echo ""
echo "  Start a new shell:  exec zsh -l"
echo "  Or source:          source ~/.zshrc"
echo ""
echo "  Next steps:"
echo "    cd /opt/projects && git clone https://github.com/beaunewcomb79/splunk-ninja.git"
echo "    cd splunk-ninja && claude"
echo ""
