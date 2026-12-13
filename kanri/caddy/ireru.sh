#!/bin/sh
# SPDX-License-Identifier: AGPL-3.0-or-later
# Put Caddy on the official Caddy apt repository, update it every morning with
# unattended-upgrades, restart it after an update, and split /etc/caddy/Caddyfile
# into one file per snippet and per site (wakeru.py, from the same folder).
# Run as root on the server: sh ireru.sh   (wakeru.py next to it)
set -eu

here=$(cd "$(dirname "$0")" && pwd)
[ "$(id -u)" = 0 ] || { echo "ireru: run as root"; exit 1; }
[ -f "$here/wakeru.py" ] || { echo "ireru: wakeru.py is not next to this script"; exit 1; }
command -v gpg >/dev/null || apt-get install -y gpg

FPR=65760C51EDEA2017CEA2CA15155B6D79CA56EA34   # Caddy Web Server <contact@caddyserver.com>
KEYRING=/usr/share/keyrings/caddy-stable-archive-keyring.gpg
work=$(mktemp -d)
chmod 755 "$work"   # the caddy user runs the downloaded binary from here
trap 'rm -rf "$work"' EXIT

echo "== 1. the official repository (https://caddyserver.com/docs/install)"
curl -1sLf https://dl.cloudsmith.io/public/caddy/stable/gpg.key -o "$work/caddy.key"
gpg --show-keys --with-colons "$work/caddy.key" | grep -q "^fpr:::::::::$FPR:" \
    || { echo "ireru: the key is not the one Caddy publishes ($FPR)"; exit 1; }
gpg --dearmor < "$work/caddy.key" > "$KEYRING"
chmod 644 "$KEYRING"
echo "deb [signed-by=$KEYRING] https://dl.cloudsmith.io/public/caddy/stable/deb/debian any-version main" \
    > /etc/apt/sources.list.d/caddy-stable.list
cat > /etc/apt/preferences.d/caddy <<'EOF'
# caddy comes from the Caddy repository only, never from Debian or backports
Package: caddy
Pin: origin dl.cloudsmith.io
Pin-Priority: 900
EOF
cat > /etc/apt/apt.conf.d/52unattended-upgrades-caddy <<'EOF'
// unattended-upgrades also takes caddy from the Caddy repository
Unattended-Upgrade::Origins-Pattern:: "origin=cloudsmith/caddy/stable";
EOF
# The package starts caddy but does not restart it on upgrade, so the old binary
# would keep running. After every dpkg run, restart caddy if its binary was replaced.
cat > /etc/apt/apt.conf.d/80caddy-restart <<'EOF'
// restart caddy when an upgrade replaced its binary (the package itself does not)
DPkg::Post-Invoke { "pid=$(systemctl show -p MainPID --value caddy.service 2>/dev/null); if [ -n \"$pid\" ] && [ \"$pid\" != 0 ] && readlink /proc/$pid/exe | grep -q deleted; then systemctl restart caddy.service; fi; true"; };
EOF
apt-get update -o Dir::Etc::sourcelist=/etc/apt/sources.list.d/caddy-stable.list \
    -o Dir::Etc::sourceparts=- -o APT::Get::List-Cleanup=0
apt-cache policy caddy | head -6

if command -v caddy >/dev/null; then
    echo "== 2. split the Caddyfile (checked with the caddy that runs now)"
    python3 "$here/wakeru.py"

    echo "== 3. check the split config with the new caddy before installing it"
    (cd "$work" && apt-get download caddy >/dev/null && dpkg-deb -x caddy_*.deb new)
    "$work/new/usr/bin/caddy" version
    if ! runuser -u caddy -- env HOME=/var/lib/caddy "$work/new/usr/bin/caddy" validate \
            --config /etc/caddy/Caddyfile --adapter caddyfile > "$work/validate.log" 2>&1; then
        tail -5 "$work/validate.log"
        echo "ireru: the new caddy does not accept the config; caddy was not changed"
        exit 1
    fi
    echo "ireru: the new caddy accepts the config"

    echo "== 4. install it (keeps /etc/caddy as it is; the hook above restarts caddy)"
    DEBIAN_FRONTEND=noninteractive apt-get install -y -o Dpkg::Options::=--force-confold caddy
else
    echo "== 2. install caddy (there was none), then split its Caddyfile"
    DEBIAN_FRONTEND=noninteractive apt-get install -y caddy
    python3 "$here/wakeru.py"
    systemctl restart caddy
fi
caddy version
sleep 3
systemctl is-active caddy
