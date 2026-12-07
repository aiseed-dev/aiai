// SPDX-License-Identifier: AGPL-3.0-or-later
// Cloudflare Email Worker. Hands mail for aiseed.dev to the receiver on deb2 (mail-in.aiseed.dev).
// In the Cloudflare dashboard, set two variables on the Worker:
//   INBOUND_URL   = https://mail-in.aiseed.dev/inbound
//   INBOUND_TOKEN = the same value as /etc/mail-inbound/token on deb2 (as an encrypted secret)
// Optional third variable, to read mail outside home through another mail service:
//   FORWARD_TO    = JSON map from an aiseed.dev address to a forwarding address,
//                   e.g. {"taro@aiseed.dev": "taro@example.com"}
//                   Each forwarding address must be verified under Email Routing > Destination addresses.
//   A copy is forwarded only after deb2 has the mail. A failed forward is logged, not retried,
//   so the sender is never asked to send again because of it.
// Only the receiver's response header X-Mail-Inbound is looked at.
//   delivered -> done. unknown-recipient, rejected -> refuse the sender permanently.
//   anything else (no header, wrong path, deb2 down) -> throw.
//   Cloudflare then gives the sending server a temporary refusal (4xx), and it tries again.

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
        "X-Rcpt-To": message.to,
      },
      body: readable,
    });
    await piping;
    const outcome = res.headers.get("X-Mail-Inbound");
    if (res.status === 204 && outcome === "delivered") {
      await forwardCopy(message, env);
      return;
    }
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

async function forwardCopy(message, env) {
  if (!env.FORWARD_TO) return;
  let to;
  try {
    to = JSON.parse(env.FORWARD_TO)[message.to.toLowerCase()];
  } catch (e) {
    console.error(`FORWARD_TO is not valid JSON: ${e}`);
    return;
  }
  if (!to) return;
  try {
    await message.forward(to);
  } catch (e) {
    console.error(`forward failed: ${e}`);
  }
}
