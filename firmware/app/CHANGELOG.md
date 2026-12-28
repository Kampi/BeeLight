# CHANGELOG

## [3.0.0] - 2026-12-26

**Added:**

- Add the board revision 3 with the Fanstel BM15C: LED on P1.06, button on P1.04, 32.768 kHz crystal, I2C on TWIM30 and battery measurement with the internal VDD input of the ADC

**Changed:**

- Increase the resolution of the APDS9306 from 13 to 18 bit (about 0.44 lux instead of 14 lux per count)
- Use the board revision 3 as default
- Report 100 % battery at 3.0 V (nominal voltage of a coin cell) instead of 3.3 V
- Switch the code formatting from AStyle to clangd / clang-format (Zephyr rules with 4 spaces instead of tabs), `west format` formats the code

**Removed:**

- Remove the board revision 2

**Fixed:**

- Compare the min and max illuminance with the ZCL-scaled value instead of the lux value and start with undefined values
- Publish the light value of the current measurement instead of the previous one (5 minutes old, 0 after the start)
- Do not evaluate an uninitialized result when the battery measurement fails, log the error instead
- Store the light value with 32 bit, it was wrong above 65535 lux
- Toggle the LED in the identify mode, it was never switched on

## [2.1.0] - 2026-11-29

**Changed:**

- Switch to nRF Connect SDK (NCS) v3
- Switch to ZBOSS R23
- Switch to Z2M 2.12.0, the external converter registers the custom clusters (no patched `node_modules`)
- Switch to NCS v3.4.2 and ncs-zigbee v2.0.0 (ZBOSS 5), both pinned in the west manifest
- Move the flash partitions to the devicetree (no Partition Manager), the production config stays at `0x17a000`
- Switch settings from FCB to ZMS and the C library to picolibc
- Change the default Zigbee channel to 25
- Disable the BME688 gas measurement and BSEC by default, `config/bsec.conf` enables them
- Set the Zigbee keepalive to the 10 minute long poll interval
- Show IAQ, CO2 and VOC in the Z2M converter only for firmware with BSEC

**Fixed:**

- Report the BSEC accuracy instead of the fractional part of the measured value as tolerance

**Removed:**

- Remove the APDS9306 Zephyr patches, they are part of Zephyr now

**Added:**

- Add BME688
- Add support for BME688 only and Bosch BSEC
- Add blocklist to west manifest
- Add groupfilters to west manifest
- Add west command to build and flash the device configuration
- Add custom cluster for VOC, IAQ and CO2 for Zigbee2MQTT
- Add patches for custom cluster for ncs-zigbee
- Report the firmware version and BSEC variant as Zigbee SW build ID

## [1.0] - 12.01.2024

- Initial release
