# Couch Review – phone remote for Anki

Lean back and review. Couch Review is a free Anki add-on that turns your phone into a remote: swipe or tap to show the answer and rate the card. No app is needed on the phone, it runs in the browser.

![Couch Review on a phone: swipe mode and buttons mode](/screenshot.png)

> **Early version.** Back up your collection before trying it (File → Export → Anki Collection Package).

## Installation

**From AnkiWeb (recommended)**

1. In Anki choose Tools → Add-ons → Get Add-ons.
2. Enter the code `274736342` ([add-on page](https://ankiweb.net/shared/info/274736342)).
3. Restart Anki.

**From GitHub**

1. On this page choose Code → Download ZIP and unpack it.
2. In Anki choose Tools → Add-ons → View Files, with no add-on selected. The add-ons folder opens.
3. Move the `couch-review-source` folder into it and restart Anki.

## Usage

1. Connect the computer and the phone to the same Wi-Fi, or connect the computer to the phone's hotspot. Turn off VPN.
2. In Anki choose Tools → **Couch Review: start / show QR code**.
3. Scan the code with the phone camera and open the link.
4. Start reviewing a deck in Anki.

Stop it with Tools → **Couch Review: stop**. It also stops after 30 minutes without a command or when the profile is closed.

## Two modes

Switch between them at the top of the phone screen. The choice is remembered.

**Swipe:** swipe on the large area. Labels show what each direction does. Buttons stay at the bottom.

| Direction | Default |
|---|---|
| → right | Good |
| ← left | Again |
| ↑ up | Easy |
| ↓ down | Hard |

- On a question, a tap or a rating swipe only reveals the answer.
- Change the directions with ⚙. Options: Again, Hard, Good, Easy, Undo, Audio, Nothing.

**Buttons:** large buttons only.

Settings are stored in the phone's browser separately for each computer address, so you may need to set them again after changing networks.

Undo is Anki's normal Undo, so it can also undo the last thing you did on the computer.

## Compatibility

Used on macOS with an iPhone. Automated tests run on Anki 26.11 on Linux, with the phone page in Chromium and simulated touch.

## Troubleshooting

| Problem | Solution |
|---|---|
| Page does not load | Check that both devices are on the same network, VPN is off and the firewall allows Anki. |
| "Pairing expired" | Scan the current QR code. The key changes every time the server starts. |
| Network changed | Choose "start / show QR code" again and scan the new code. |
| Answer buttons missing | Start reviewing a deck and close any open dialogs. |

## Security

Security was a priority. Unlike some other remote add-ons, Couch Review requires pairing through the QR code, signs every command, stops after 30 idle minutes, has no analytics and includes other security fixes.

- The server runs only after you start it and listens only on the computer's local network address.
- Commands are signed with a random key from the QR code (HMAC-SHA256) and cannot be replayed. The key is never sent over the network.
- The server accepts only a fixed list of commands. It does not read or write files on request and does not run code from the phone.
- No analytics, nothing is loaded from the internet.
- **The connection is not encrypted.** An active attacker on the same network could tamper with the page. Do not use it on public networks.
- The code has not had an independent security audit.

Found a problem? Please open an issue. For security problems, contact me privately first.

## How it was made

The code was written with Claude, an AI model by Anthropic. I described the features and tried it on my own devices.

## Credits

- Inspired by [Ankimote](https://github.com/TheDabblingDuck/ankimote) by TheDabblingDuck.
- QR codes by [segno](https://github.com/heuer/segno), BSD license (`couch-review-source/vendor/segno/LICENSE`).

## Support

Couch Review is free. If it helps you study, you can [buy me a coffee](https://ko-fi.com/jirka2509).

## License

Couch Review is free software under the [GNU AGPL v3 or later](LICENSE). It comes **without any warranty**, to the extent permitted by law.

Copyright © 2026 Couch Review contributors.

Couch Review is not affiliated with or endorsed by Ankitects or AnkiWeb.
