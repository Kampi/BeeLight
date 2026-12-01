# BeeLight 24 h current measurement, 2026-11-24 19:15:51 to 2026-11-25 19:15:51

Setup: PCB version 1, NCS v3.4.2, ncs-zigbee v2.0.0, release build `2.0.0-nobsec` (default build, no gas measurement),
2.9 V bench supply, PPK2 in ampere mode recorded with PPK Studio 0.1.0, 2x47 uF across supply, J-Link unplugged,
Home Assistant Z2M, channel 11. The device was paired again on 2026-11-22 before this run.

- Mean: 2.45 uA (86401 s, 8.64e9 samples, no lost samples, no supply dropout)
- Quiescent median: 0.43 uA; 91 % of the seconds are at 0.4 to 0.5 uA, about 5 % at 2.5 to 5 uA (cause unknown)
- Hourly mean: 0.70 to 6.18 uA, the first hour is 8.27 uA because of the start
- Peaks: up to 54.3 mA, highest 1 ms mean 28.9 mA
- Life at 2.45 uA (80 % usable): CR2032 about 8 years, self-discharge not included
- Zigbee: 197 reports, gaps up to 1 h when the values do not change (maximum reporting interval)
- 25 device announces without a supply dropout; the hours with many announces have the highest mean.
  At least 14 of them are firmware resets: the phase of the 5 min sensor timer (started only at boot, first run 10 s
  after boot) changes, and 7 s before the announce there is the boot pattern (10 ms at 4.5 mA, 80 ms at 0.45 mA,
  about 600 ms at 5 to 3.5 mA). The device is asleep (< 2 uA) right before each reset, with no radio activity and no
  supply dip. The time between resets is often about 60 min or a multiple of it.
  Cause (found 2026-11-29 with a diagnostic build that stores the reset cause): the measurement setup, not the
  firmware. All resets are power-on/brownout resets without a crash record. With the PPK2 in ampere mode the board
  went into a reset loop a few minutes after the J-Link was removed, with the DCDC and with the LDO regulator, and the
  loop starts after a sensor run. On the bench supply without PPK2 the board ran for more than 10 h without a reset.
  Most likely the voltage drop over the PPK2 shunt in the low current range (about 1 kOhm) pulls the supply below the
  brownout level when the current rises. The attached J-Link hides it because it raises the sleep current to about
  28 uA, so the PPK2 stays in a range with a smaller shunt. The battery report also rises from 23 to 26 % without the
  PPK2. The resets add current, so the mean of 2.45 uA is rather too high. Measure in source mode in future.
- Battery report between 23 and 31 % at a constant 2.9 V
- Before the new pairing the same device and firmware used about 905 uA because of continuous fast polling (4.5 h run, not stored here)
- Reference with gas measurement: 29.74 uA, see ../2026-11-22-6h-ncs342/

Files:

- `current.csv`: one row per second with `unix`, `samples`, `avg_uA`, `min_uA`, `max_uA`, `max_1ms_uA` and `lost_samples`.
  PPK Studio stores 10 ms means, so the time above 1 mA and 5 mA of the earlier measurements is not available.
- `current.xlsx`: overview with hourly means, battery estimate, minute means with chart and the raw seconds
- `zigbee.jsonl`: Z2M messages and events of the device
