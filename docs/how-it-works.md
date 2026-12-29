# How it works

The left half of the handlebar passes on the buttons of both halves. Zwoosht holds it over Bluetooth
LE while it is on, and sends each button one way:

| Way | For | How |
|---|---|---|
| OpenBikeControl | shifting and steering in MyWhoosh | MyWhoosh finds the server with mDNS and connects to TCP port 36867 |
| MyWhoosh Link | camera, emotes, U-turn and tuck | MyWhoosh connects to TCP port 21587 |
| Bluetooth keyboard | keys and media keys, in every app | HID over GATT, paired with the tablet once |

The profile `mywhoosh` is on while MyWhoosh is connected, `media` at any other time.

## MyWhoosh

- MyWhoosh 5.7.0 lists camera, menu and arrows for OpenBikeControl but ignores them.
- It looks for a controller named `BikeControl` that says nothing first; the mDNS fields are the same
  as those of that app.
- **Link is optional.** MyWhoosh connects to the address where the MyWhoosh Link app last ran, so the
  server only gets those buttons when it has that address. Opening the Link app on another device
  moves them back to that device.
- Over Link, MyWhoosh also streams data about the riders nearby. Zwoosht does not read or log it.

## The keyboard

- It is there only while the handlebar is on; otherwise the tablet keeps its on-screen keyboard.
- Pairing is refused unless it was opened (`SIGUSR1`, 15 minutes).

## The handlebar

- Another app cannot use the handlebar while Zwoosht holds it: stop the service first.
- A connection that a killed run left behind keeps the handlebar silent. Zwoosht ends it at the start.
- Firmware 1.3 and later needs an unlock by the Zwift app each day; 1.2.0 does not.

## Thanks

The protocol facts come from [BikeControl](https://github.com/OpenBikeControl/bikecontrol) and
[ZwiftBridge](https://github.com/amirlagasse/ZwiftBridge); no code was copied. Zwoosht is not
connected to Zwift or MyWhoosh.
