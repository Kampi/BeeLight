# Changelog

## [Unreleased]

## [3.0.0] - 2026-12-28

**Added:**

- Add a 32.768 kHz crystal (Y401) to P1.00 and P1.01
- Add a new housing for this board: Fusion project, STEP models and 3D print project

**Changed:**

- Replace the MCU module BL54L15 with the Fanstel BM15C (M401)
- Update the project to the latest KiCad template
- Rename the directory of the KiCad project from hardware to beelight
- Move the LED to P1.06 and the button to P1.04
- Replace the green LED D401 with a red one (HSMC-C170) and change its series resistor (R406) to 470R, the forward voltage of the green LED is higher than the battery voltage
- Use a GND plane on the top layer and route +BATT as track
- Move the BME688 (IC402) to the edge of the board without copper around it
- Keep the copper away from the screw heads and add the mounting holes H401 and H402 to the schematic
- Update the block diagram (`docs/BeeLight.drawio` and the Block Diagram sheet)
- Move the revision text out of the area of the battery holder
- Assemble the pull-up resistor (R405) of the light sensor interrupt
- Change the surface finish to lead-free HASL and the solder mask to green

**Removed:**

- Remove the battery voltage divider (Q401, R401, R402, R403, C401), the MCU measures VDD internally

## [2.1.0] - 2026-12-01

**Added:**

- Add two 47 uF bulk capacitors (C107, C108) to +BATT

**Changed:**

- Rearrange C105, C106 and IC103 and adapt the routing
- Update the project to the latest KiCad template and KiCad 10
- Rename the text variable VARIANT to PCB_VARIANT

[unreleased]: https://github.com/Kampi/BeeLight/compare/3.0.0...HEAD
[3.0.0]: https://github.com/Kampi/BeeLight/compare/2.1.0...3.0.0
[2.1.0]: https://github.com/Kampi/BeeLight/compare/718af6ff59b60978bdc50ecaf49e134dc6c5a77d...2.1.0

**Full Changelog**:
https://github.com/Kampi/BeeLight/compare/2.1.0...3.0.0
