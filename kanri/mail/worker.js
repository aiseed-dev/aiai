// SPDX-License-Identifier: AGPL-3.0-or-later
// Cloudflare Email Worker. Hands mail for aiseed.dev to the receiver on deb2 (mail-in.aiseed.dev).
// In the Cloudflare dashboard, set two variables on the Worker:
//   INBOUND_URL   = https://mail-in.aiseed.dev/inbound
//   INBOUND_TOKEN = the same value as /etc/mail-inbound/token on deb2 (as an encrypted secret)
// and, optionally, a third one:
//   ALIASES = JSON, local part -> address, e.g. {"postmaster":"<name>@aiseed.dev","abuse":"<name>@aiseed.dev"}
//   Mail from outside never passes Postfix, so Postfix's virtual aliases do not apply to it; this table does.
// Only the receiver's response header X-Mail-Inbound is looked at.
//   delivered -> done. unknown-recipient, rejected -> refuse the sender permanently.
//   anything else (no header, wrong path, deb2 down) -> throw.
//   Cloudflare then gives the sending server a temporary refusal (4xx), and it tries again.

function recipient(to, env) {
  const aliases = env.ALIASES ? JSON.parse(env.ALIASES) : {};
  const at = to.lastIndexOf("@");
  const local = to.slice(0, at).toLowerCase();
  return Object.hasOwn(aliases, local) ? aliases[local] : to;
}

export default {
  async email(message, env) {
    const { readable, writable } = new FixedLengthStream(message.rawSize);
    const piping = message.raw.pipeTo(writable);
    const res = await fetch(env.INBOUND_URL, {
      method: "POST",
      headers: {
        "Authorization": `Bearer ${env.INBOUND_TOKEN}`,
        "Content-Type": "message/rfc822",
        "X-Mail-From": message.from,
        "X-Rcpt-To": recipient(message.to, env),
      },
      body: readable,
    });
    await piping;
    const outcome = res.headers.get("X-Mail-Inbound");
    if (res.status === 204 && outcome === "delivered") return;
    if (outcome === "unknown-recipient") {
      message.setReject("No such user here");
      return;
    }
    if (outcome === "rejected") {
      message.setReject("Message rejected");
      return;
    }
    throw new Error(`deb2 に渡せない: ${res.status}`);
  },
};
