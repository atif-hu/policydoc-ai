#!/usr/bin/env bash
# Bootstrap PolicyDoc AI on Ubuntu EC2 (22.04 / 24.04).
#
# Usage (from your laptop, after SSH key is on the instance):
#   scp -r policydoc-ai ubuntu@<EC2_IP>:~/
#   ssh ubuntu@<EC2_IP>
#   cd ~/policydoc-ai && sudo bash deploy/setup-ec2.sh
#
# Or clone from Git:
#   sudo bash deploy/setup-ec2.sh https://github.com/you/policydoc-ai.git

set -euo pipefail

APP_DIR="/opt/policydoc-ai"
APP_USER="policydoc"
GIT_URL="${1:-}"

if [[ $EUID -ne 0 ]]; then
  echo "Run as root: sudo bash deploy/setup-ec2.sh"
  exit 1
fi

echo "==> Installing system packages..."
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y -qq \
  python3 python3-venv python3-pip \
  nginx curl git ca-certificates rsync

# Node.js 20 LTS (for frontend build)
if ! command -v node >/dev/null 2>&1 || [[ "$(node -v | cut -d. -f1 | tr -d v)" -lt 18 ]]; then
  curl -fsSL https://deb.nodesource.com/setup_20.x | bash -
  apt-get install -y -qq nodejs
fi

echo "==> Creating app user..."
if ! id "$APP_USER" &>/dev/null; then
  useradd --system --home "$APP_DIR" --shell /usr/sbin/nologin "$APP_USER"
fi

echo "==> Deploying application to $APP_DIR..."
if [[ -n "$GIT_URL" ]]; then
  rm -rf "$APP_DIR"
  git clone --depth 1 "$GIT_URL" "$APP_DIR"
elif [[ -d "$(dirname "$0")/.." ]] && [[ -f "$(dirname "$0")/../backend/main.py" ]]; then
  SRC="$(cd "$(dirname "$0")/.." && pwd)"
  mkdir -p "$APP_DIR"
  rsync -a --delete \
    --exclude backend/.venv \
    --exclude backend/data/uploads \
    --exclude backend/data/indexes \
    --exclude frontend/node_modules \
    --exclude frontend/dist \
    --exclude .env \
    "$SRC/" "$APP_DIR/"
else
  echo "No source found. Pass a git URL or run from the project directory."
  exit 1
fi

mkdir -p "$APP_DIR/backend/data/uploads" "$APP_DIR/backend/data/indexes"
chown -R "$APP_USER:$APP_USER" "$APP_DIR"

echo "==> Python virtualenv + dependencies..."
sudo -u "$APP_USER" python3 -m venv "$APP_DIR/backend/.venv"
sudo -u "$APP_USER" "$APP_DIR/backend/.venv/bin/pip" install -q --upgrade pip
sudo -u "$APP_USER" "$APP_DIR/backend/.venv/bin/pip" install -q -r "$APP_DIR/backend/requirements.txt"

echo "==> Building frontend..."
cd "$APP_DIR/frontend"
sudo -u "$APP_USER" npm ci --silent 2>/dev/null || sudo -u "$APP_USER" npm install --silent
sudo -u "$APP_USER" npm run build

echo "==> Configuring environment..."
if [[ ! -f "$APP_DIR/.env" ]]; then
  cp "$APP_DIR/.env.example" "$APP_DIR/.env"
  chmod 600 "$APP_DIR/.env"
  chown "$APP_USER:$APP_USER" "$APP_DIR/.env"
  echo ""
  echo "IMPORTANT: Edit $APP_DIR/.env and set OPENAI_API_KEY before using the app."
  echo "  sudo nano $APP_DIR/.env"
  echo ""
fi

echo "==> Installing systemd service..."
cp "$APP_DIR/deploy/systemd/policydoc-ai.service" /etc/systemd/system/policydoc-ai.service
systemctl daemon-reload
systemctl enable policydoc-ai
systemctl restart policydoc-ai

echo "==> Configuring nginx..."
cp "$APP_DIR/deploy/nginx/policydoc-ai.conf" /etc/nginx/sites-available/policydoc-ai
ln -sf /etc/nginx/sites-available/policydoc-ai /etc/nginx/sites-enabled/policydoc-ai
rm -f /etc/nginx/sites-enabled/default
nginx -t
systemctl enable nginx
systemctl restart nginx

echo ""
echo "Setup complete."
echo "  App URL:  http://$(curl -s http://169.254.169.254/latest/meta-data/public-ipv4 2>/dev/null || echo '<EC2_PUBLIC_IP>')"
echo "  Health:   http://<EC2_PUBLIC_IP>/api/health"
echo "  Logs:     journalctl -u policydoc-ai -f"
echo ""
echo "Next steps:"
echo "  1. Set OPENAI_API_KEY in $APP_DIR/.env"
echo "  2. sudo systemctl restart policydoc-ai"
echo "  3. Open EC2 security group: allow inbound TCP 80 (and 443 if using HTTPS)"
echo "  4. Optional HTTPS: see deploy/DEPLOY-EC2.md"
