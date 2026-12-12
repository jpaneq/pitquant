#!/usr/bin/env bash
# Run on the Oracle Ubuntu host only, AFTER Always Free eligibility is checked.
set -euo pipefail
if [[ $(id -u) != 0 ]]; then
  echo "Run with sudo on the Oracle server" >&2
  exit 1
fi
if [[ ! -f /etc/os-release ]] || ! grep -q '^ID=ubuntu' /etc/os-release; then
  echo "Ubuntu required; refusing to change another operating system" >&2
  exit 1
fi
export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install -y ca-certificates curl git python3 python3-bcrypt ufw
install -m 0755 -d /etc/apt/keyrings /etc/pitquant /srv/pitquant/data
curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
chmod a+r /etc/apt/keyrings/docker.asc
# shellcheck source=/dev/null
source /etc/os-release
echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu ${VERSION_CODENAME} stable" > /etc/apt/sources.list.d/docker.list
apt-get update
apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
systemctl enable --now docker
ufw allow OpenSSH
ufw allow 80/tcp
ufw allow 443/tcp
ufw --force enable
chown 1000:1000 /srv/pitquant/data
echo "Host prepared. No app, scheduled job, model fit or real-money trade started."
