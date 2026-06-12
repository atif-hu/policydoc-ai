#!/usr/bin/env bash
# Bootstrap PolicyDoc AI on AWS EC2 (Amazon Linux 2023 / 2, or Ubuntu 22.04+).
#
# Usage:
#   scp -r policydoc-ai ec2-user@<EC2_IP>:~/
#   ssh ec2-user@<EC2_IP>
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

detect_os() {
  if [[ -f /etc/os-release ]]; then
    # shellcheck source=/dev/null
    . /etc/os-release
    echo "${ID:-unknown}"
  else
    echo "unknown"
  fi
}

pkg_manager() {
  if command -v apt-get >/dev/null 2>&1; then
    echo "apt"
  elif command -v dnf >/dev/null 2>&1; then
    echo "dnf"
  elif command -v yum >/dev/null 2>&1; then
    echo "yum"
  else
    echo "unknown"
  fi
}

install_node() {
  local pkg
  pkg=$(pkg_manager)
  if command -v node >/dev/null 2>&1 && [[ "$(node -v | cut -d. -f1 | tr -d v)" -ge 18 ]]; then
    return
  fi
  case "$pkg" in
    apt)
      curl -fsSL https://deb.nodesource.com/setup_20.x | bash -
      apt-get install -y -qq nodejs
      ;;
    dnf|yum)
      curl -fsSL https://rpm.nodesource.com/setup_20.x | bash -
      "$pkg" install -y nodejs
      ;;
  esac
}

python_bin() {
  for candidate in python3.11 python3.10 python3; do
    if command -v "$candidate" >/dev/null 2>&1; then
      local minor
      minor=$("$candidate" -c "import sys; print(sys.version_info.minor)")
      if [[ "$candidate" == "python3" ]] && [[ "$minor" -lt 10 ]]; then
        continue
      fi
      echo "$candidate"
      return
    fi
  done
  echo "python3"
}

install_system_packages() {
  local os_id pkg
  os_id=$(detect_os)
  pkg=$(pkg_manager)

  echo "==> Detected OS: $os_id (package manager: $pkg)"

  case "$pkg" in
    apt)
      export DEBIAN_FRONTEND=noninteractive
      apt-get update -qq
      apt-get install -y -qq \
        python3 python3-venv python3-pip \
        nginx curl git ca-certificates rsync
      ;;
    dnf|yum)
      # Amazon Linux ships curl-minimal; installing "curl" conflicts with it.
      if ! command -v curl >/dev/null 2>&1; then
        "$pkg" install -y curl-minimal || "$pkg" install -y curl
      fi
      "$pkg" install -y \
        python3.11 python3.11-pip python3.11-devel \
        python3 python3-pip nginx git rsync \
        gcc
      ;;
    *)
      echo "Unsupported Linux distribution. Use Amazon Linux 2023 or Ubuntu 22.04+."
      exit 1
      ;;
  esac

  install_node
}

configure_nginx() {
  local os_id
  os_id=$(detect_os)

  if [[ "$os_id" == "ubuntu" ]] || [[ "$os_id" == "debian" ]]; then
    mkdir -p /etc/nginx/sites-available /etc/nginx/sites-enabled
    cp "$APP_DIR/deploy/nginx/policydoc-ai.conf" /etc/nginx/sites-available/policydoc-ai
    ln -sf /etc/nginx/sites-available/policydoc-ai /etc/nginx/sites-enabled/policydoc-ai
    rm -f /etc/nginx/sites-enabled/default
  else
    cp "$APP_DIR/deploy/nginx/policydoc-ai.conf" /etc/nginx/conf.d/policydoc-ai.conf
    rm -f /etc/nginx/conf.d/default.conf 2>/dev/null || true
  fi

  if command -v getenforce >/dev/null 2>&1 && [[ "$(getenforce)" == "Enforcing" ]]; then
    echo "==> Allowing nginx to proxy to backend (SELinux)..."
    setsebool -P httpd_can_network_connect 1 2>/dev/null || true
  fi

  nginx -t
  systemctl enable nginx
  systemctl restart nginx
}

get_public_ip() {
  local token ip
  token=$(curl -s -X PUT "http://169.254.169.254/latest/api/token" \
    -H "X-aws-ec2-metadata-token-ttl-seconds: 2160" 2>/dev/null || true)
  if [[ -n "$token" ]]; then
    ip=$(curl -s -H "X-aws-ec2-metadata-token: $token" \
      http://169.254.169.254/latest/meta-data/public-ipv4 2>/dev/null || true)
  else
    ip=$(curl -s http://169.254.169.254/latest/meta-data/public-ipv4 2>/dev/null || true)
  fi
  echo "${ip:-<EC2_PUBLIC_IP>}"
}

install_system_packages

echo "==> Creating app user..."
if ! id "$APP_USER" &>/dev/null; then
  useradd --system --home "$APP_DIR" --shell /sbin/nologin "$APP_USER" 2>/dev/null \
    || useradd --system --home "$APP_DIR" --shell /usr/sbin/nologin "$APP_USER"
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
PYTHON=$(python_bin)
echo "    Using $PYTHON ($($PYTHON --version))"
sudo -u "$APP_USER" "$PYTHON" -m venv "$APP_DIR/backend/.venv"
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
configure_nginx

PUBLIC_IP=$(get_public_ip)

echo ""
echo "Setup complete."
echo "  App URL:  http://$PUBLIC_IP"
echo "  Health:   http://$PUBLIC_IP/api/health"
echo "  Logs:     journalctl -u policydoc-ai -f"
echo ""
echo "Next steps:"
echo "  1. Set OPENAI_API_KEY in $APP_DIR/.env"
echo "  2. sudo systemctl restart policydoc-ai"
echo "  3. Open EC2 security group: allow inbound TCP 80 (and 443 if using HTTPS)"
echo "  4. Optional HTTPS: see deploy/DEPLOY-EC2.md"
