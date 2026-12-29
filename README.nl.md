# Zwoosht

[English](README.md)

Maakt van een Zwift Ride-stuur een bediening voor MyWhoosh en een bluetooth-toetsenbord met mediatoetsen.

**Stand:** in gebruik op één Debian 13-server; het toetsenbord is een proef.

| Werkt | |
|---|---|
| Schakelen en sturen in MyWhoosh op een tablet | ja |
| Camera, emotes, omkeren en tuck | via MyWhoosh Link ([grenzen](docs/how-it-works.md#mywhoosh)) |
| Mediatoetsen en andere toetsen in elke app | proef |
| Een pagina om te kiezen wat elke knop doet | ja |

## Installeren

Een Debian 13-server met bluetooth in dezelfde ruimte als de fiets, op hetzelfde netwerk als de tablet:

```bash
sudo apt install --no-install-recommends avahi-daemon bluez python3-aiohttp python3-bleak
sudo useradd --system --no-create-home --shell /usr/sbin/nologin zwoosht
python3 -m zipapp src -m zwoosht.__main__:main -o zwoosht.pyz
sudo install -D -m 644 zwoosht.pyz /usr/local/lib/zwoosht/zwoosht.pyz
sudo install -m 644 deploy/zwoosht.service /etc/systemd/system/
sudo install -m 644 deploy/zwoosht.avahi.service /etc/avahi/services/zwoosht.service
sudo systemctl daemon-reload && sudo systemctl enable --now zwoosht
```

Laat alleen het thuisnetwerk bij de TCP-poorten 36867 en 21587: er zit geen aanmelding op.

De instelpagina luistert op poort 8772 van de server zelf (`--port`; 0 zet hem uit). Ook daar zit geen
aanmelding op: zet er een reverse proxy met https voor waar alleen je privénetwerk bij kan.

## Gebruiken

1. Zet het stuur aan. Sluit andere apps die het gebruiken.
2. Open in MyWhoosh het koppelscherm, tik op het OpenBikeControl-icoon en kies `BikeControl`.
3. Open voor het toetsenbord de instelpagina, druk op **Koppelen openen** en kies `Zwoosht` in de
   bluetooth-instellingen van de tablet.
4. Kies op de pagina wat elke knop doet, per profiel. Een knop kan ook van profiel wisselen.

Meer: [hoe het werkt](docs/how-it-works.md) (Engels).

## Ontwikkelen

```bash
uv sync --locked
uv run pytest
```

In [AGENTS.md](AGENTS.md) staan de werkregels en alle controles. Meld een beveiligingsprobleem zoals
[SECURITY.md](SECURITY.md) zegt.

Beeldmerk en iconen: [brand/](brand/README.md).
