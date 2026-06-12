# Deploy PolicyDoc AI on AWS EC2

This guide walks through launching an AWS EC2 instance and running PolicyDoc AI with **nginx** (frontend + reverse proxy) and **systemd** (FastAPI backend).

Works on **Amazon Linux 2023** (default AWS AMI, user `ec2-user`) and **Ubuntu 24.04** (user `ubuntu`).

## Architecture on EC2

```
Browser → :80 nginx → /          → React static files (frontend/dist)
                    → /api/*     → uvicorn :8000 (localhost only)
```

The backend is not exposed publicly; only nginx listens on port 80.

---

## 1. Launch the EC2 instance

In the [AWS EC2 console](https://console.aws.amazon.com/ec2/):

| Setting | Recommendation |
|---------|----------------|
| **AMI** | **Amazon Linux 2023** (recommended) or Ubuntu Server 24.04 LTS |
| **Instance type** | `t3.small` (2 vCPU, 2 GB) for demos; `t3.micro` works but indexing is slow |
| **Key pair** | Create or select one — you need the `.pem` file to SSH |
| **Storage** | 20 GB gp3 (PDFs + indexes live on disk) |
| **Security group** | See below |

**SSH user:** `ec2-user` on Amazon Linux, `ubuntu` on Ubuntu.

### Security group (inbound rules)

| Type | Port | Source | Purpose |
|------|------|--------|---------|
| SSH | 22 | **Your IP only** | Admin access |
| HTTP | 80 | `0.0.0.0/0` | Web app |
| HTTPS | 443 | `0.0.0.0/0` | Optional, after SSL setup |

Do **not** open port 8000 to the internet.

---

## 2. Connect via SSH

From PowerShell (Windows):

```powershell
# Fix key permissions if needed (first time only)
icacls "C:\path\to\your-key.pem" /inheritance:r /grant:r "$($env:USERNAME):(R)"

# Amazon Linux:
ssh -i "C:\path\to\your-key.pem" ec2-user@<EC2_PUBLIC_IP>

# Ubuntu:
# ssh -i "C:\path\to\your-key.pem" ubuntu@<EC2_PUBLIC_IP>
```

Replace `<EC2_PUBLIC_IP>` with the instance’s public IPv4 from the EC2 console.

---

## 3. Copy the project to the server

**Option A — SCP from your machine** (if the repo is local):

```powershell
scp -i "C:\path\to\your-key.pem" -r C:\Users\user\Documents\LLM\policydoc-ai ec2-user@<EC2_PUBLIC_IP>:~/
```

**Option B — Clone from GitHub** (skip SCP; use git URL in step 4).

---

## 4. Run the setup script

On the EC2 instance:

```bash
# If you copied the folder locally:
cd ~/policydoc-ai
sudo bash deploy/setup-ec2.sh

# Or clone from Git:
sudo bash deploy/setup-ec2.sh https://github.com/YOUR_USER/policydoc-ai.git
```

The script installs Python, Node.js, nginx, builds the frontend, and starts services.

---

## 5. Set your OpenAI API key

```bash
sudo nano /opt/policydoc-ai/.env
```

Set:

```env
OPENAI_API_KEY=sk-your-key-here
OPENAI_MODEL=gpt-4o-mini
BACKEND_PORT=8000
```

Save and restart:

```bash
sudo systemctl restart policydoc-ai
```

Verify:

```bash
curl http://localhost/api/health
```

You should see `"llm_configured": true`.

---

## 6. Open the app

In your browser: `http://<EC2_PUBLIC_IP>`

Upload a PDF and ask a question. First indexing run may take 1–3 minutes depending on document size.

---

## Useful commands

| Task | Command |
|------|---------|
| Backend logs | `sudo journalctl -u policydoc-ai -f` |
| Restart backend | `sudo systemctl restart policydoc-ai` |
| Restart nginx | `sudo systemctl restart nginx` |
| Backend status | `sudo systemctl status policydoc-ai` |
| Redeploy after code change | See **Updating** below |

---

## Updating the app

After pulling new code or copying files to `/opt/policydoc-ai`:

```bash
cd /opt/policydoc-ai
sudo -u policydoc bash -c 'cd backend && .venv/bin/pip install -r requirements.txt'
sudo -u policydoc bash -c 'cd frontend && npm ci && npm run build'
sudo systemctl restart policydoc-ai
sudo systemctl reload nginx
```

---

## Optional: HTTPS with Let’s Encrypt

If you have a domain pointing to the EC2 public IP:

```bash
sudo apt-get install -y certbot python3-certbot-nginx
sudo certbot --nginx -d yourdomain.com
```

Certbot updates nginx automatically. Renewal is handled by a systemd timer.

Add your domain to `.env` if you ever split frontend/API origins:

```env
CORS_ORIGINS=https://yourdomain.com
```

With the default nginx setup (same origin), CORS is not required.

---

## Optional: Elastic IP

EC2 public IPs change if you stop/start the instance. For a stable URL:

1. EC2 → **Elastic IPs** → Allocate
2. Associate with your instance

---

## Cost notes

- **EC2**: `t3.small` ≈ $15–17/month on-demand (varies by region). Free tier may cover `t3.micro` for 12 months if eligible.
- **OpenAI**: Billed per API call — not included in AWS.
- **EBS**: ~$2/month for 20 GB gp3.

---

## Troubleshooting

| Symptom | Fix |
|---------|-----|
| `apt-get: command not found` | You're on **Amazon Linux**, not Ubuntu. Re-copy the updated `deploy/setup-ec2.sh` and re-run (see below) |
| `curl` / `curl-minimal` conflict on dnf | Amazon Linux already has `curl-minimal`. Use the latest `setup-ec2.sh` (it skips installing `curl`) |
| Backend crash loop / 502 | Amazon Linux defaults to Python 3.9; app needs 3.10+. Run: `sudo dnf install -y python3.11 python3.11-devel`, recreate venv with `python3.11`, or pull latest code (includes 3.9 compatibility fix) |
| Site doesn’t load | Check security group allows port 80; `sudo systemctl status nginx` |
| “Set OPENAI_API_KEY” badge | Edit `/opt/policydoc-ai/.env`, restart backend |
| Upload times out | nginx timeouts are 600s in `deploy/nginx/policydoc-ai.conf`; check `journalctl -u policydoc-ai` |
| 502 Bad Gateway | Backend down — `sudo systemctl restart policydoc-ai` |
| Out of memory on t3.micro | Upgrade to `t3.small` or add 2 GB swap |

Add swap on small instances:

```bash
sudo fallocate -l 2G /swapfile
sudo chmod 600 /swapfile
sudo mkswap /swapfile
sudo swapon /swapfile
echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab
```
