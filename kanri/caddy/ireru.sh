#!/bin/sh
# SPDX-License-Identifier: AGPL-3.0-or-later
# Put Caddy on the official Caddy apt repository, update it every morning with
# unattended-upgrades, restart it after an update, and split /etc/caddy/Caddyfile
# into one file per snippet and per site (wakeru.py), then put the global options
# (Caddyfile) and the systemd drop-in (caddy-kanri.conf) in place, all from this folder.
# Run as root on the server: sh ireru.sh   (the other three files next to it)
set -eu

here=$(cd "$(dirname "$0")" && pwd)
[ "$(id -u)" = 0 ] || { echo "ireru: run as root"; exit 1; }
for f in wakeru.py Caddyfile caddy-kanri.conf; do
    [ -f "$here/$f" ] || { echo "ireru: $f is not next to this script"; exit 1; }
done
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

echo "== 5. global options and the admin socket"
mkdir -p /etc/systemd/system/caddy.service.d
restart=no
if ! cmp -s "$here/caddy-kanri.conf" /etc/systemd/system/caddy.service.d/kanri.conf; then
    install -m 644 "$here/caddy-kanri.conf" /etc/systemd/system/caddy.service.d/kanri.conf
    systemctl daemon-reload
    restart=yes
fi
if cmp -s "$here/Caddyfile" /etc/caddy/Caddyfile; then
    echo "ireru: the global options are the same"
    [ "$restart" = no ] || systemctl restart caddy
else
    keep=/etc/caddy/Caddyfile.mae-$(date +%Y%m%d-%H%M%S)
    cp -a /etc/caddy/Caddyfile "$keep"
    cat "$here/Caddyfile" > /etc/caddy/Caddyfile
    if ! runuser -u caddy -- env HOME=/var/lib/caddy caddy validate \
            --config /etc/caddy/Caddyfile --adapter caddyfile > "$work/validate.log" 2>&1; then
        tail -5 "$work/validate.log"
        cp -a "$keep" /etc/caddy/Caddyfile
        echo "ireru: caddy does not accept the global options; put the old ones back"
        exit 1
    fi
    echo "ireru: put the global options in place (the old ones are in $keep)"
    systemctl restart caddy
fi
sleep 3
systemctl is-active caddy
if curl -s --max-time 3 -o /dev/null http://localhost:2019/config/; then
    echo "ireru: the admin API still answers on localhost:2019"
    exit 1
fi
timeout 60 systemctl reload caddy && echo "ireru: localhost:2019 is closed and reload works"
