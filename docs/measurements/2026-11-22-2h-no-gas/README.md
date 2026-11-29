# BeeLight current measurement without VOC and IAQ, 2026-11-22 08:05:04 to 10:00:16

Setup: PCB version 1, NCS v3.4.2, ncs-zigbee v2.0.0, release build, 10 min Zigbee keepalive, 2.9 V bench supply,
PPK2 in ampere mode, 2x47 uF across supply, J-Link unplugged, Home Assistant Z2M, channel 11.

Test build: BSEC gas outputs and the BME688 heater disabled. Temperature, humidity and pressure stay active.
The driver change was temporary and is not part of the SDK or the BeeLight sources.

- Mean: 2.12 uA over 6913 s; the run was stopped before the planned 2 h
- Mean after the first 30 min: 1.38 uA
- Quiescent median: 0.55 uA
- Peaks: up to 55.2 mA; real current or PPK artefact not determined
- One Zigbee rejoin at 08:24:32, about one third of the total charge is in that event
- Reference with gas measurement: 29.74 uA, see ../2026-11-22-6h-ncs342/
