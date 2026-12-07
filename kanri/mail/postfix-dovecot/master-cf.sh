#!/bin/sh
# SPDX-License-Identifier: AGPL-3.0-or-later
# Shapes /etc/postfix/master.cf for this mail system (run against Debian's default master.cf).
set -e
# Close port 25 to the outside (Cloudflare takes incoming mail)
postconf -M# smtp/inet
# Port 465 for our own machines to send from (TLS and authentication required)
postconf -Me 'submissions/inet=submissions inet n - y - - smtpd'
postconf -P 'submissions/inet/syslog_name=postfix/submissions' \
            'submissions/inet/smtpd_tls_wrappermode=yes' \
            'submissions/inet/smtpd_sasl_auth_enable=yes' \
            'submissions/inet/smtpd_client_restrictions=permit_sasl_authenticated,reject' \
            'submissions/inet/smtpd_sender_restrictions=reject_sender_login_mismatch' \
            'submissions/inet/smtpd_recipient_restrictions=permit_sasl_authenticated,reject'
