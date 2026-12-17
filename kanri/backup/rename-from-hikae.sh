#!/bin/sh
# SPDX-License-Identifier: AGPL-3.0-or-later
# Once, on the backup machine, from the top of the aiai checkout:
#     sudo sh kanri/backup/rename-from-hikae.sh
# Moves the old names (hikae-* units and programs, /etc/hikae, /srv/hikae, the disk label,
# the keys) to the backup-* names, then installs the files of kanri/backup as manual 1.2 does.
# The snapshots stay where they are on the disk; only the folder the disk is mounted on changes.
# Running it again does no harm. Remove this file once the backup machine has been moved.
set -eu
[ "$(id -u)" = 0 ] || { echo "rename: run as root (sudo)"; exit 1; }
here=$(cd "$(dirname "$0")" && pwd)
[ -f "$here/monitor.py" ] || { echo "rename: run it from the aiai checkout"; exit 1; }

# --- look first, so nothing is half moved ---
for u in daily weekly monthly kurabe; do
    if systemctl is-active -q "hikae-$u.service"; then
        echo "rename: hikae-$u is running; run this again when it has ended"
        exit 1
    fi
done
if grep -q '^LABEL=hikae /srv/hikae ' /etc/fstab; then
    blkid -L hikae >/dev/null || { echo "rename: no disk with the label hikae; is the HDD connected?"; exit 1; }
elif ! grep -q '^LABEL=backup /srv/backup ' /etc/fstab; then
    echo "rename: /etc/fstab has neither 'LABEL=hikae /srv/hikae' nor 'LABEL=backup /srv/backup'; change it by hand"
    exit 1
fi
if [ -d /etc/hikae ] && [ -e /etc/backup ]; then
    echo "rename: both /etc/hikae and /etc/backup are there; look at them by hand"
    exit 1
fi

# --- the old units and programs ---
for t in daily weekly monthly kurabe nemuru; do
    systemctl disable --now "hikae-$t.timer" 2>/dev/null || true
done
# stopping it sets the alarm for the next night, as at a shutdown
systemctl disable --now hikae-mezamashi.service 2>/dev/null || true
rm -f /etc/systemd/system/hikae-*.service /etc/systemd/system/hikae-*.timer
rm -f /usr/local/sbin/hikae-kurabe /usr/local/sbin/hikae-nemuru /usr/local/sbin/hikae-shirase
systemctl daemon-reload
echo "rename: removed the hikae units and programs"

# --- the settings folder and the keys ---
[ -d /etc/hikae ] && mv /etc/hikae /etc/backup
for old in var-vmail srv-sftp houkoku; do
    new=$old
    [ "$old" = houkoku ] && new=report
    for e in "" .pub; do
        if [ -f "/root/.ssh/hikae-deb2-$old$e" ]; then
            mv "/root/.ssh/hikae-deb2-$old$e" "/root/.ssh/backup-deb2-$new$e"
        fi
    done
    [ -f "/root/.ssh/backup-deb2-$new" ] || { echo "rename: no key /root/.ssh/backup-deb2-$new"; exit 1; }
done
echo "rename: /etc/backup and /root/.ssh/backup-deb2-* are in place"

# --- the disk: label backup, mounted on /srv/backup ---
if grep -q '^LABEL=hikae /srv/hikae ' /etc/fstab; then
    if mountpoint -q /srv/hikae; then umount /srv/hikae; fi
    e2label "$(blkid -L hikae)" backup
    sed -i 's#^LABEL=hikae /srv/hikae #LABEL=backup /srv/backup #' /etc/fstab
    rmdir /srv/hikae 2>/dev/null || true
fi
mkdir -p /srv/backup
systemctl daemon-reload
mountpoint -q /srv/backup || mount /srv/backup
[ -d /srv/backup/rsnapshot ] || { echo "rename: /srv/backup/rsnapshot is not there"; exit 1; }
echo "rename: the HDD is mounted on /srv/backup"

# --- install, as manual 1.2 does ---
install -m 644 "$here/rsnapshot.conf" /etc/rsnapshot.conf
install -m 644 "$here/ssh_config" /etc/backup/ssh_config
install -m 755 "$here/verify.py" /usr/local/sbin/backup-verify
install -m 755 "$here/poweroff" /usr/local/sbin/backup-poweroff
install -m 755 "$here/notify" /usr/local/sbin/backup-notify
for u in daily weekly monthly verify poweroff; do
    install -m 644 "$here/backup-$u.service" "$here/backup-$u.timer" /etc/systemd/system/
done
install -m 644 "$here/backup-wake-alarm.service" /etc/systemd/system/
systemctl daemon-reload
systemctl enable --now backup-daily.timer backup-weekly.timer backup-monthly.timer backup-verify.timer \
    backup-poweroff.timer backup-wake-alarm.service
echo "rename: installed and started the backup units"

# --- check ---
rsnapshot configtest
for h in backup-deb2-var-vmail backup-deb2-srv-sftp; do
    if rsync -e 'ssh -F /etc/backup/ssh_config -o BatchMode=yes -o StrictHostKeyChecking=yes' \
            --list-only "root@$h:/" >/dev/null; then
        echo "rename: $h can be read"
    else
        echo "rename: $h cannot be read"
    fi
done
systemctl list-timers 'backup-*' --no-pager
