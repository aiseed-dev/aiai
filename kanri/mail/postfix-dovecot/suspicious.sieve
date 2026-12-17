# /etc/dovecot/sieve/suspicious.sieve: mail the receiver (mail-inbound) marked as suspicious goes to 疑わしい.
require ["fileinto", "mailbox"];
if exists "X-Aiseed-Suspicious" {
  fileinto :create "疑わしい";
  stop;
}
