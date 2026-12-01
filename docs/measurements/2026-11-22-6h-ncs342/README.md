# BeeLight 6 h current measurement, 2026-11-22 00:40:00 to 06:40:00

Setup: PCB version 1, NCS v3.4.2, ncs-zigbee v2.0.0, release build (bl-r1-poll), BME688 ULP,
2.9 V bench supply, PPK2 in ampere mode, 2x47 uF across supply, J-Link unplugged, Home Assistant Z2M, channel 11.

- Mean: 29.74 uA (21600 s, no gaps, 1.159e9 samples)
- Quiescent median: 0.53 uA; quiet seconds are about 2 % of the charge
- Normal 5-min block: about 5.8 mAs; 10 blocks about 23.5 mAs (about 8 uA of the mean, cause unknown)
- Mean without those blocks: about 21.5 uA
- Peaks: up to 54.6 mA, mostly with radio activity; real current or PPK artefact not determined
- Life at 29.7 uA (80 % usable): CR2032 about 8 months, CR2477 about 3 years
- Zigbee: no data 02:39:53 to 05:30:12; device announces 04:55:43 and 05:55:55; no MCU reset seen
- After 05:55 the device polls every 60 s instead of 10 min
- First CO2/IAQ at 01:39 (556 ppm / 75), end 794 ppm / 117; VOC stayed 0
- Battery report fell from 31 to 23 % at a constant 2.9 V
