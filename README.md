# Zwoosht

[Nederlands](README.nl.md)

Turns a Zwift Ride handlebar into a controller for MyWhoosh and a Bluetooth keyboard with media keys.

**Status:** in use on one Debian 13 server; the keyboard is a trial.

| Works | |
|---|---|
| Shifting and steering in MyWhoosh on a tablet | yes |
| Camera, emotes, U-turn and tuck | through MyWhoosh Link ([limits](docs/how-it-works.md#mywhoosh)) |
| Media keys and other keys in every app | trial |
| A page to choose what each button does | yes |

## Install

A Debian 13 server with Bluetooth in the same room as the bike, on the same network as the tablet:

```bash
sudo apt install --no-install-recommends avahi-daemon bluez python3-aiohttp python3-bleak
sudo useradd --system --no-create-home --shell /usr/sbin/nologin zwoosht
python3 -m zipapp src -m zwoosht.__main__:main -o zwoosht.pyz
sudo install -D -m 644 zwoosht.pyz /usr/local/lib/zwoosht/zwoosht.pyz
sudo install -m 644 deploy/zwoosht.service /etc/systemd/system/
sudo install -m 644 deploy/zwoosht.avahi.service /etc/avahi/services/zwoosht.service
sudo systemctl daemon-reload && sudo systemctl enable --now zwoosht
```

Let only the home network reach TCP ports 36867 and 21587: there is no sign-in on them.

The settings page listens on port 8772 of the server itself (`--port`; 0 switches it off). It has no
sign-in either: put a reverse proxy with https before it that only your private network can reach.

## Use

1. Switch the handlebar on. Close other apps that use it.
2. In MyWhoosh, open the connection screen, tap the OpenBikeControl icon and choose `BikeControl`.
3. For the keyboard, open the settings page, press **Open pairing** and choose `Zwoosht` in the
   Bluetooth settings of the tablet.
4. Choose on the page what each button does, per profile. An action can also switch the profile.

More: [how it works](docs/how-it-works.md).

## Development

```bash
uv sync --locked
uv run pytest
```

[AGENTS.md](AGENTS.md) holds the working rules and all checks. Report a security problem as
[SECURITY.md](SECURITY.md) says.

Artwork and icons: [brand/](brand/README.md).
