#!/bin/sh
# Installs the platform on a new Ubuntu server. Running it again is safe.
#
#   sudo sh deploy/setup.sh www.example.com
set -eu
[ "$(id -u)" = 0 ] || { echo "Start it with sudo." >&2; exit 1; }
address=${1:?Which address? sudo sh deploy/setup.sh www.example.com}
folder=$(cd "$(dirname "$0")/.." && pwd)
cd "$folder"

# A new server may be installing its own updates at the same time.
echo 'DPkg::Lock::Timeout "600";' >/etc/apt/apt.conf.d/90-wait-for-lock

command -v docker >/dev/null || curl -fsSL https://get.docker.com | sh

# Building the pages needs more memory than a small server has.
if [ ! -f /swapfile ] && [ "$(swapon --show | wc -l)" = 0 ]; then
    fallocate -l 2G /swapfile
    chmod 600 /swapfile
    mkswap /swapfile >/dev/null
    swapon /swapfile
    echo "/swapfile none swap sw 0 0" >>/etc/fstab
fi

if [ ! -f .env ]; then
    umask 077
    cat >.env <<EOF
# The next line makes every "docker compose" command use the public version.
COMPOSE_FILE=docker-compose.yml:docker-compose.prod.yml
SITE_ADDRESS=$address
POSTGRES_USER=trading
POSTGRES_PASSWORD=$(od -An -N24 -tx1 /dev/urandom | tr -d ' \n')
POSTGRES_DB=trading

# Yahoo Finance reserves its data for personal use, so a public site shows
# simulated prices, labelled as such.
YAHOO_DATA=false
# The market starts again by itself after its last day.
REPLAY_LOOP=true

# Real emails, for forgotten passwords. Without them, the page says that the
# platform sends no email.
# SMTP_HOST=
# SMTP_PORT=587
# SMTP_USER=
# SMTP_PASSWORD=
# SMTP_STARTTLS=true
# MAIL_FROM=

# Without a key, the assistant answers with prepared texts, and costs nothing.
# ANTHROPIC_API_KEY=
EOF
    umask 022
fi
sed -i "s/^SITE_ADDRESS=.*/SITE_ADDRESS=$address/" .env

docker compose build
# The secret that encrypts personal data. An existing one is never replaced.
docker compose run --rm --no-deps -T backend sh -c \
    '[ -s /keys/app-secret ] || (umask 077; python -c "import secrets; print(secrets.token_urlsafe(48))" >/keys/app-secret)'
if ! docker compose up -d --wait --wait-timeout 300; then
    # A port or a download can be briefly unavailable. The list shows who holds the ports.
    ss -Htanp '( sport = :80 or sport = :443 )' || true
    echo "Trying once more in 20 seconds."
    sleep 20
    docker compose up -d --wait --wait-timeout 300
fi

# Every night: a backup, kept for seven days.
cat >/etc/cron.d/trading-floor <<EOF
PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
15 2 * * * root cd $folder && docker compose run --rm -T backup >/var/log/trading-backup.log 2>&1 && find backups -name 'trading-*.tar' -mtime +7 -delete
EOF

echo "Ready: https://$address"
