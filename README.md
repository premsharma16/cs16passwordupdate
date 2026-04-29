# CS 1.6 Server Password Monitor

Automatically detects when your CS 1.6 server password changes and updates a
live web page your players can bookmark — no more manually sharing passwords
on WhatsApp.

```
┌─────────────┐     RCON poll      ┌───────────────┐     POST /api/password     ┌────────────────┐
│  CS 1.6     │ ◄───────────────── │  Python       │ ──────────────────────────► │  Vercel Site   │
│  Server     │     every 30s      │  Monitor      │     (on change only)       │  (players      │
│             │                    │  Script       │                            │   bookmark)    │
└─────────────┘                    └───────────────┘                            └────────────────┘
```

## What You Need

| Item | Where to get it |
|------|----------------|
| A Vercel account (free) | https://vercel.com/signup |
| An Upstash Redis database (free) | https://upstash.com |
| Python 3.7+ on any machine that can reach your CS server | Already installed on most systems |
| RCON access to your CS 1.6 server | Your server's `server.cfg` |

---

## Step 1: Create Upstash Redis (free database)

1. Go to [console.upstash.com](https://console.upstash.com) and sign up.
2. Click **Create Database** → pick any region → create it.
3. On the database page, copy these two values:
   - `UPSTASH_REDIS_REST_URL`
   - `UPSTASH_REDIS_REST_TOKEN`

   You'll need them in the next step.

---

## Step 2: Deploy to Vercel

### Option A: One-click (easiest)

1. Push this folder to a GitHub repo.
2. Go to [vercel.com/new](https://vercel.com/new) → Import the repo.
3. In **Environment Variables**, add:

   | Name | Value |
   |------|-------|
   | `UPSTASH_REDIS_REST_URL` | (from Step 1) |
   | `UPSTASH_REDIS_REST_TOKEN` | (from Step 1) |
   | `API_SECRET` | Any long random string, e.g. `kj38Fz9xQ_mySecret2024` |

4. Click **Deploy**. Your site is live at `https://your-app.vercel.app`.

### Option B: Vercel CLI

```bash
npm i -g vercel
cd cs16-password-site
vercel

# Then set environment variables:
vercel env add UPSTASH_REDIS_REST_URL
vercel env add UPSTASH_REDIS_REST_TOKEN
vercel env add API_SECRET

# Redeploy:
vercel --prod
```

---

## Step 3: Run the Monitor Script

On any PC/VPS that can reach your CS 1.6 server:

```bash
pip install requests

# Edit the CONFIG section in cs16_password_monitor.py, then:
python cs16_password_monitor.py
```

### Configuration

Edit the `CONFIG` block at the top of `cs16_password_monitor.py`:

```python
CONFIG = {
    "server_ip": "103.x.x.x",              # Your CS 1.6 server IP
    "server_port": 27015,                   # Server port
    "rcon_password": "your_rcon_password",   # RCON password from server.cfg

    "poll_interval_seconds": 30,            # How often to check

    "site_url": "https://your-app.vercel.app",  # Your Vercel URL
    "api_secret": "kj38Fz9xQ_mySecret2024",    # Must match API_SECRET on Vercel
}
```

Or use CLI flags:

```bash
python cs16_password_monitor.py \
  --ip 103.x.x.x \
  --port 27015 \
  --rcon myrconpass \
  --site-url https://my-cs-site.vercel.app \
  --api-secret kj38Fz9xQ_mySecret2024
```

---

## Step 4: Share with Players

Send your players the Vercel URL:
> "Bookmark this → https://your-app.vercel.app"

The page auto-refreshes every 30 seconds. Players can click the password
to copy it to clipboard.

---

## How It Works

1. **Monitor script** polls the CS 1.6 server via RCON every 30s.
2. When `sv_password` changes, it POSTs the new password to `/api/password`.
3. The API stores it in Upstash Redis.
4. The web page fetches from `/api/password` every 30s and displays it.

---

## Running as a Background Service (optional)

### Linux (systemd)

```bash
sudo tee /etc/systemd/system/cs16-monitor.service << 'EOF'
[Unit]
Description=CS 1.6 Password Monitor
After=network.target

[Service]
ExecStart=/usr/bin/python3 /path/to/cs16_password_monitor.py
Restart=always
RestartSec=10
User=your_username

[Install]
WantedBy=multi-user.target
EOF

sudo systemctl enable cs16-monitor
sudo systemctl start cs16-monitor
```

### Windows (Task Scheduler)

1. Open Task Scheduler → Create Basic Task
2. Trigger: "When the computer starts"
3. Action: Start a program
   - Program: `python`
   - Arguments: `C:\path\to\cs16_password_monitor.py`

### Keep it simple (screen/tmux)

```bash
screen -S cs16monitor
python cs16_password_monitor.py
# Press Ctrl+A then D to detach
```

---

## Troubleshooting

| Problem | Fix |
|---------|-----|
| RCON timeout | Verify IP/port, check firewall allows UDP |
| "Bad rcon_password" | Double-check `rcon_password` in `server.cfg` |
| Site shows "Connection error" | Check Vercel deployment logs, verify env vars |
| 401 on POST | `api_secret` in script doesn't match `API_SECRET` env var on Vercel |

---

## File Structure

```
cs16-password-site/
├── public/
│   └── index.html              # Password display page (CS 1.6 themed)
├── api/
│   └── password.js             # Serverless API (GET/POST) with Upstash Redis
├── cs16_password_monitor.py    # RCON polling script (runs on your machine)
├── package.json
├── vercel.json
└── README.md
```
