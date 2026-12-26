# BeeLight - Zigbee based light & environment sensor for Home Automation

[![License](https://img.shields.io/badge/License-GPL%203.0-blue.svg)](https://opensource.org/license/gpl-3-0/)
[![PCB](https://github.com/Kampi/BeeLight/actions/workflows/hw-pcb.yaml/badge.svg)](https://www.github.com/Kampi/BeeLight/actions/workflows/hw-pcb.yaml)
[![Documentation](https://img.shields.io/badge/Documentation-HTML-007ec6?longCache=true&style=flat&logo=asciidoctor&colorA=555555)](https://kampi.github.io/BeeLight/)

## Table of Contents

- [BeeLight - Zigbee based light \& environment sensor for Home Automation](#beelight---zigbee-based-light--environment-sensor-for-home-automation)
  - [Table of Contents](#table-of-contents)
  - [About](#about)
    - [Technical features](#technical-features)
  - [Before you start](#before-you-start)
    - [PCB](#pcb)
    - [Firmware](#firmware)
      - [Build the firmware](#build-the-firmware)
      - [Flash the firmware](#flash-the-firmware)
      - [Generate the production config for the device](#generate-the-production-config-for-the-device)
        - [Using west](#using-west)
        - [Using the command line](#using-the-command-line)
    - [Housing](#housing)
    - [Zigbee](#zigbee)
      - [Standard clusters](#standard-clusters)
      - [Custom cluster](#custom-cluster)
      - [Zigbee Dongle](#zigbee-dongle)
      - [Install the device to Zigbee2MQTT](#install-the-device-to-zigbee2mqtt)
      - [Using the NCS Zigbee Shell](#using-the-ncs-zigbee-shell)
  - [Directory structure](#directory-structure)
  - [Resources](#resources)
  - [Maintainer](#maintainer)

## About

Open-Source Zigbee-based light and environmental sensor with [Zigbee2MQTT](https://www.zigbee2mqtt.io/) support for your Home Automation (e.g., Home Assistant).

![Top view of the BeeLight PCB](docs/images/Device.png)

### Technical features

- Cutting-edge MCU with an nRF54L, running Zephyr
- Powered by a single CR2477 coin cell
- Can measure
  - Temperature
  - Humidity
  - Pressure
  - IAQ, CO2 equivalent and VOC equivalent (optional, build with BSEC)
  - Light intensity
  - Battery voltage
- Small housing (38x41x20 mm) with a 32x29 mm PCB
- Very basic electronic → Can be assembled by hand very easily
- Zigbee2MQTT compatibility

![Block diagram](docs/images/Block%20diagram.png)

## Before you start

The project directory contains the hardware as a [KiCad 10](https://www.kicad.org/download/) project, the firmware and the Zigbee2MQTT configuration. You can check it out with Git:

```sh
git clone https://github.com/Kampi/BeeLight
cd BeeLight
cd firmware/app
west init -l .
west update
```

The firmware is pinned in `firmware/app/west.yml`:

| Component | Version |
| --- | --- |
| nRF Connect SDK | v3.4.2 (Zephyr 4.4.2) |
| ncs-zigbee add-on | v2.0.0 (ZBOSS 5.0.5.2, Zigbee 3.0 mode via `CONFIG_ZIGBEE_PRO_CORE_BEHAVIOR_R22`) |
| Toolchain | nRF Connect SDK toolchain for v3.4 (Zephyr SDK 1.0.1) |

You also need [nrfutil](https://www.nordicsemi.com/Products/Development-tools/nRF-Util) and the `nrf5sdk-tools` to flash the production configuration to the sensor. First install `nrfutil` and then run the following command to install the SDK tools:

```sh
nrfutil install nrf5sdk-tools
```

### PCB

The project uses [Kibot](https://github.com/INTI-CMNB/KiBot) to automatically generate all required output data. After installing it you can execute the following command to run it:

```sh
cd beelight
./kibot_launch.sh
```

As an alternative you can run it via CI/CD in GitHub.

> **NOTE**
> You have to provide a Mouser API key with a variable called `MOUSER_KEY` to make use of the KiCost feature in the Kibot job.
>
> **NOTE**
> The programming connector is optional and can be left out or unsoldered after flashing the device.

### Firmware

#### Build the firmware

The firmware can be built with the following command:

```sh
cd firmware/app
west build --build-dir build . --sysbuild --pristine --board beelight@1/nrf54l15/cpuapp -- -DNCS_TOOLCHAIN_VERSION=NONE -DEXTRA_CONF_FILE=config/debug.conf -DBOARD_ROOT=.
```

Select the board revision that matches your PCB:

| PCB | Board | I2C |
| --- | --- | --- |
| Version 1 | `beelight@1/nrf54l15/cpuapp` | emulated (`gpio-i2c`, SDA P2.06, SCL P0.03) |
| Version 3 (default) | `beelight@3/nrf54l15/cpuapp` | hardware TWIM30 (SDA P0.04, SCL P0.03) |

The Zigbee channel is fixed with `CONFIG_ZIGBEE_CHANNEL` (default 25) and must match your coordinator.

The gas measurement of the BME688 is disabled by default because its heater dominates the power consumption. To build with Bosch BSEC for IAQ, CO2 and VOC, add `config/bsec.conf`:

```sh
west build --build-dir build . --sysbuild --pristine --board beelight@1/nrf54l15/cpuapp -- -DNCS_TOOLCHAIN_VERSION=NONE "-DEXTRA_CONF_FILE=config/release.conf;config/bsec.conf" -DBOARD_ROOT=.
```

| Build | Measured values | Average current | SW build ID |
| --- | --- | --- | --- |
| Default | Temperature, humidity, pressure, light, battery | about 2.5 µA | `<version>-nobsec` |
| With `config/bsec.conf` | Additionally IAQ, CO2 and VOC | about 30 µA | `<version>-bsec` |

The currents were measured on PCB version 1 at 2.9 V, see [docs/measurements](docs/measurements). The default build was measured over 24 h with a mean of 2.45 µA, which is about 8 years with a CR2032 (80 % usable, without self-discharge). The CR2477 of this device has about four times the capacity, so its self-discharge limits the runtime.

You also need a Zigbee network to test and integrate the device. I use [Zigbee2MQTT](https://www.zigbee2mqtt.io/) running on a Raspberry Pi which allows me to connect my Zigbee network with my Home Automation.

> **NOTE**
> I do not support other Zigbee networks (like [ZHA](https://www.home-assistant.io/integrations/zha/)). The Zigbee standard allows you to connect the device with all other networks but I can't deliver a functional integration for these networks. You have to do it on your own!

#### Flash the firmware

After building the firmware you can run

```sh
west flash
```

to flash the firmware into the module.

> **NOTE**
> For some reason the current consumption stays high after flashing. I recommend a complete power cycle after flashing to make sure the device is consuming the lowest current possible.
>
> **NOTE**
> Do not erase the whole device when updating: the production config at `0x17a000` holds the IEEE address. Without it the device joins with a different address.

The flash layout is defined in `boards/kampi/beelight/beelight_nrf54l15_cpuapp.dts`:

| Partition | Address | Size |
| --- | --- | --- |
| Application | `0x000000` | 1480 kB |
| ZBOSS NVRAM | `0x172000` | 32 kB |
| ZBOSS production config | `0x17a000` | 4 kB |
| Settings (ZMS) | `0x17b000` | 8 kB |

> **NOTE**
> When updating from a firmware based on NCS 2.9, erase only the ZBOSS NVRAM and the settings partition (ZMS replaces FCB) and join the network again. The BSEC calibration starts from scratch.

#### Generate the production config for the device

##### Using west

You can run the command `west upload-config` to build and upload your configuration to the device automatically.

##### Using the command line

You must flash a production config to the device, before you can use it with Zigbee. You can either use the prebuilt config from the project or adjust it according to your needs.

```sh
nrfutil nrf5sdk-tools zigbee production_config zigbee_config.yml zigbee_config.hex --offset 0x17a000
nrfjprog --program zigbee_config.hex --verify
```

> **NOTE**
> The offset `0x17a000` is the `zboss_product_config` partition in the board devicetree. Also make sure to change `extended_address` in the Zigbee
> configuration file if you use more than one device!

### Housing

The housing is optimized for 3D printing and needs ~12 g of filament (PLA). It consists of a bottom part and a lid with clamping ribs, screws are not required. You can find the Fusion project, the STEP files and the notes for printing and assembly in the [cad](cad/README.md) directory and the print project for Bambu Studio in the [3d-print](3d-print) directory of this project.

### Zigbee

The device uses different standard and custom cluster to report the data to the network.

#### Standard clusters

| Cluster | ID |
| ------- | -- |
| Battery (Power Configuration) | 0x0001 |
| Temperature | 0x0402 |
| Pressure | 0x0403 |
| Rel. Humidity | 0x0405 |
| Light | 0x0400 |

#### Custom cluster

Firmware built with BSEC uses three custom cluster to report `IAQ`, `VOC` and `CO2` to the network. The default build does not have these clusters. Each cluster has the attributes `value`, `min_value`, `max_value` and `tolerance`.

The Basic cluster attribute `SWBuildID` (`0x4000`) shows the variant, for example `3.0.0-nobsec` or `3.0.0-bsec`.

| Cluster | ID |
| ------- | -- |
| IAQ | 0x1A0A |
| VOC | 0x1A0B |
| CO2 | 0x1A0C |

| Attribute | ID |
| --------- | -- |
| Value | 0x0000 |
| Min. Value | 0x0001 |
| Max. Value | 0x0002 |
| Tolerance | 0x0003 |

#### Zigbee Dongle

Make sure to use a Zigbee 3 compatible dongle like [SONOFF ZBDongle-E](https://sonoff.tech/product/gateway-and-sensors/sonoff-zigbee-3-0-usb-dongle-plus-e/) and update the firmware to the latest version to prevent issues. You can follow [this](https://dongle.sonoff.tech/sonoff-dongle-flasher/) guide if you use a SONOFF dongle.

#### Install the device to Zigbee2MQTT

The external converter registers the custom IAQ, VOC and CO2 clusters itself, so Zigbee2MQTT and its `node_modules` do not need to be patched (tested with Zigbee2MQTT 2.12.0).

1. Download and install [Zigbee2MQTT](https://github.com/zigbee2mqtt/hassio-zigbee2mqtt)
2. Copy `z2m/data/external_converters/beelight.mjs` to the `external_converters` directory in the `data` directory of your `Zigbee2MQTT` installation
3. Restart Zigbee2MQTT
4. Permit joining and power on the device

The device can now be connected to your Zigbee network and with this to your Home Assistant.

The converter shows IAQ, CO2 and VOC only for firmware with BSEC. After changing the firmware variant of a paired device, interview it again in Zigbee2MQTT so that the new SW build ID and clusters are read.

![Zigbee2MQTT](docs/images/Zigbee2MQTT.png)
![HomeAssistant](docs/images/HomeAssistant.png)

#### Using the NCS Zigbee Shell

You can test the device by using the NCS Zigbee Shell example and an nRF54DK or an nRF5340DK.

1. Flash the Zigbee Shell example to your board
2. Execute `nvram disable`
3. Execute `bdb role zc`
4. Execute `bdb channel 25` (must match `CONFIG_ZIGBEE_CHANNEL`)
5. Execute `bdb start`
6. Flash the sensor device firmware and the network configuration
7. Reset the sensor device and start the join procedure
8. You should get this output from the network coordinator device

```sh
[00:05:05.648,345] <inf> zigbee_app_utils: Joined network successfully (Extended PAN ID: f4ce36b2d4c06ca0, PAN ID: 0x6057)
[00:05:24.536,529] <inf> zigbee_app_utils: Device authorization event received (short: 0x02fa, long: 86d79ac5bae41fa3, authorization type: 3, authorization status: 0)
[00:05:24.536,773] <inf> zigbee_app_utils: Unimplemented signal (signal: 53, status: 0)
[00:05:24.537,139] <inf> zigbee_app_utils: Device update received (short: 0x02fa, long: 86d79ac5bae41fa3, status: 1)
```

9. Now you can read the clusters with `zcl attr read <Address> 10 <Cluster> 0x0104 0x0000`
10. Use `zcl subscribe on <Address> 10 <Cluster> 0x0104 0x00 33 <Min (s)> <Max (s)>` to create a binding for the given cluster

## Directory structure

- `3d-print`: Print project of the housing (Bambu Studio)
- `cad`: [Fusion project, STEP models and assembly notes](cad/README.md) of the housing, models of the PCB
- `docs`: Project documentation
  - `firmware`: Firmware documentation
  - `images`: All documentation-related images
  - `pages.json`: Content of the [website](https://kampi.github.io/BeeLight/) with the hardware and firmware documentation
  - `measurements`: Current measurements
- `beelight`: KiCad project for the PCB
- `firmware`: Zephyr project for the device firmware
- `prebuilt`: Prebuilt binaries
- `release-checks`: Reviews of the release pipelines
- `scripts`: Helper scripts
- `z2m`: Zigbee2MQTT-related files

## Resources

- [Adding new Zigbee2MQTT devices](https://www.zigbee2mqtt.io/advanced/support-new-devices/01_support_new_devices.html)
- [Zigbee Cluster Library Specification](https://zigbeealliance.org/wp-content/uploads/2019/12/07-5123-06-zigbee-cluster-library-specification.pdf)
- [Generating HEX files for Zigbee production configuration](https://docs.nordicsemi.com/bundle/nrfutil/page/nrfutil-nrf5sdk-tools/guides/generating_zigbee_hex.html)
- [Zigbee Converters](https://github.com/Koenkk/zigbee-herdsman-converters)
- [KiBot Template](https://github.com/nguyen-v/KDT_Hierarchical_KiBot)
- [Zigbee Shell](https://docs.nordicsemi.com/bundle/addon-zigbee-r23-latest/page/lib/shell.html#zdo_ieeeaddr)

## Maintainer

- [Daniel Kampert](mailto:DanielKampert@kampis-elektroecke.de)
