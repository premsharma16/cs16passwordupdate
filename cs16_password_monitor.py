"""
CS 1.6 RCON Password Monitor → Vercel Site Updater
====================================================
Polls your CS 1.6 server via RCON, detects sv_password changes,
and pushes updates to your Vercel-hosted password page.

Setup:
  1. pip install requests
  2. Deploy the Vercel site (see README.md)
  3. Fill in the config below
  4. Run:  python cs16_password_monitor.py

Optional CLI overrides:
  python cs16_password_monitor.py --ip 1.2.3.4 --port 27015 --rcon secret
"""

import socket
import time
import logging
import requests
import argparse
import sys

# ──────────────────────────────────────────────
#  CONFIGURATION — edit these values
# ──────────────────────────────────────────────
CONFIG = {
    # CS 1.6 Server
    "server_ip": "127.0.0.1",
    "server_port": 27015,
    "rcon_password": "your_rcon_password",

    # Polling
    "poll_interval_seconds": 30,

    # Vercel Site
    "site_url": "https://your-app.vercel.app",  # Your deployed Vercel URL
    "api_secret": "change_this_to_a_long_random_string",  # Must match API_SECRET env var on Vercel
}
# ──────────────────────────────────────────────


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
log = logging.getLogger("cs16-pw-monitor")


# ──────────────────────────────────────────────
#  HALF-LIFE 1 RCON (UDP protocol)
# ──────────────────────────────────────────────

def hl1_rcon_command(ip: str, port: int, rcon_password: str, command: str, timeout: float = 5.0) -> str:
    """
    Send an RCON command to a Half-Life 1 / CS 1.6 server.

    HL1 RCON is UDP-based with a challenge-response flow:
      1. Send challenge request
      2. Receive challenge number
      3. Send RCON command with challenge + password
      4. Receive response
    """
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.settimeout(timeout)

    try:
        # Step 1: Request challenge number
        challenge_packet = b"\xFF\xFF\xFF\xFFchallenge rcon\n"
        sock.sendto(challenge_packet, (ip, port))

        # Step 2: Receive challenge
        data, _ = sock.recvfrom(4096)
        response_text = data[4:].decode("utf-8", errors="replace").strip()

        if not response_text.startswith("challenge rcon"):
            raise RuntimeError(f"Unexpected challenge response: {response_text}")

        challenge_number = response_text.split()[-1]

        # Step 3: Send RCON command
        rcon_packet = f"\xFF\xFF\xFF\xFFrcon {challenge_number} \"{rcon_password}\" {command}\n"
        sock.sendto(rcon_packet.encode("utf-8"), (ip, port))

        # Step 4: Collect response (may come in multiple packets)
        full_response = b""
        try:
            while True:
                chunk, _ = sock.recvfrom(4096)
                full_response += chunk[4:]  # strip 0xFFFFFFFF header
        except socket.timeout:
            pass

        return full_response.decode("utf-8", errors="replace").strip()

    finally:
        sock.close()


def get_server_password(ip: str, port: int, rcon_password: str) -> str:
    """Query sv_password from the server and parse the value."""
    raw = hl1_rcon_command(ip, port, rcon_password, "sv_password")

    # Typical response formats:
    #   "sv_password" is "mypass123"
    #   "sv_password" = "mypass123"
    for line in raw.splitlines():
        line_clean = line.strip().lstrip("l").strip()

        if "sv_password" in line_clean.lower():
            parts = line_clean.split('"')
            for i in range(len(parts) - 1, -1, -1):
                candidate = parts[i].strip()
                if candidate and "sv_password" not in candidate.lower() and candidate not in ("is", "="):
                    return candidate

            tokens = line_clean.split()
            if tokens:
                return tokens[-1].strip('"')

    log.warning(f"Could not parse sv_password from RCON response:\n{raw}")
    return ""


# ──────────────────────────────────────────────
#  VERCEL SITE UPDATER
# ──────────────────────────────────────────────

def push_to_site(password: str, config: dict) -> bool:
    """POST the new password to the Vercel API endpoint."""
    url = config["site_url"].rstrip("/") + "/api/password"

    try:
        resp = requests.post(
            url,
            json={"password": password},
            headers={
                "Authorization": f"Bearer {config['api_secret']}",
                "Content-Type": "application/json",
            },
            timeout=15,
        )

        if resp.status_code == 200:
            log.info(f"Site updated successfully → {password}")
            return True
        else:
            log.error(f"Site update failed [{resp.status_code}]: {resp.text}")
            return False

    except Exception as e:
        log.error(f"Failed to reach site: {e}")
        return False


# ──────────────────────────────────────────────
#  MAIN POLLING LOOP
# ──────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="CS 1.6 Password Monitor → Vercel")
    parser.add_argument("--ip", help="Server IP (overrides config)")
    parser.add_argument("--port", type=int, help="Server port (overrides config)")
    parser.add_argument("--rcon", help="RCON password (overrides config)")
    parser.add_argument("--interval", type=int, help="Poll interval in seconds")
    parser.add_argument("--site-url", help="Vercel site URL (overrides config)")
    parser.add_argument("--api-secret", help="API secret (overrides config)")
    args = parser.parse_args()

    config = CONFIG.copy()
    if args.ip:          config["server_ip"] = args.ip
    if args.port:        config["server_port"] = args.port
    if args.rcon:        config["rcon_password"] = args.rcon
    if args.interval:    config["poll_interval_seconds"] = args.interval
    if args.site_url:    config["site_url"] = args.site_url
    if args.api_secret:  config["api_secret"] = args.api_secret

    ip       = config["server_ip"]
    port     = config["server_port"]
    rcon_pw  = config["rcon_password"]
    interval = config["poll_interval_seconds"]

    log.info("=" * 50)
    log.info("CS 1.6 Password Monitor → Vercel Site")
    log.info("=" * 50)
    log.info(f"Server   : {ip}:{port}")
    log.info(f"Site     : {config['site_url']}")
    log.info(f"Interval : {interval}s")
    log.info("")

    # ── Initial password fetch ──
    last_password = None
    try:
        last_password = get_server_password(ip, port, rcon_pw)
        log.info(f"Current password: {last_password or '(none/empty)'}")

        # Push initial password to site
        push_to_site(last_password, config)

    except Exception as e:
        log.error(f"Initial RCON connection failed: {e}")
        log.error("Check your server IP, port, and RCON password.")
        sys.exit(1)

    # ── Poll loop ──
    log.info("")
    log.info("Monitoring for changes... (Ctrl+C to stop)")
    log.info("")

    consecutive_errors = 0
    MAX_ERRORS = 10

    while True:
        time.sleep(interval)

        try:
            current_password = get_server_password(ip, port, rcon_pw)
            consecutive_errors = 0  # reset on success

            if current_password != last_password:
                log.info(f"PASSWORD CHANGED: '{last_password}' → '{current_password}'")
                push_to_site(current_password, config)
                last_password = current_password
            else:
                log.debug(f"No change (password: {current_password or '(empty)'})")

        except socket.timeout:
            consecutive_errors += 1
            log.warning(f"RCON timeout ({consecutive_errors}/{MAX_ERRORS})")

        except Exception as e:
            consecutive_errors += 1
            log.error(f"Error ({consecutive_errors}/{MAX_ERRORS}): {e}")

        if consecutive_errors >= MAX_ERRORS:
            log.error(f"Too many consecutive errors ({MAX_ERRORS}). Exiting.")
            sys.exit(1)


if __name__ == "__main__":
    main()
