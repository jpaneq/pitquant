#!/usr/bin/env bash
# Run on the server after a verified current data transfer, not against an empty DB.
set -euo pipefail
cd /opt/pitquant
test -s /srv/pitquant/data/pitquant.db
test -s /etc/pitquant/server.env
test -s /etc/pitquant/Caddyfile
python3 scripts/cloud_transfer.py verify --root /srv/pitquant
set -a
source /etc/pitquant/server.env
set +a
docker compose -f deploy/oracle/compose.yaml build api
docker compose -f deploy/oracle/compose.yaml run --rm -T --no-deps api alembic upgrade head
docker compose -f deploy/oracle/compose.yaml up -d --wait
install -m 0644 deploy/oracle/pitquant-cycle.service /etc/systemd/system/
install -m 0644 deploy/oracle/pitquant-cycle.timer /etc/systemd/system/
systemctl daemon-reload
systemctl enable --now pitquant-cycle.timer
systemctl start --no-block pitquant-cycle.service
systemctl list-timers pitquant-cycle.timer --no-pager
echo "HTTPS protected by authentication; cycle updates data/reviews without fitting or opening orders."
