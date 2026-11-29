import {Zcl} from "zigbee-herdsman";
import * as m from "zigbee-herdsman-converters/lib/modernExtend";

// BeeLight specific measurement clusters. They are registered by this converter,
// so Zigbee2MQTT and its node_modules do not need to be patched.
const measurementCluster = (name, ID) =>
    m.deviceAddCustomCluster(name, {
        name,
        ID,
        attributes: {
            measuredValue: {name: "measuredValue", ID: 0x0000, type: Zcl.DataType.UINT16, report: true},
            minMeasuredValue: {name: "minMeasuredValue", ID: 0x0001, type: Zcl.DataType.UINT16},
            maxMeasuredValue: {name: "maxMeasuredValue", ID: 0x0002, type: Zcl.DataType.UINT16},
            tolerance: {name: "tolerance", ID: 0x0003, type: Zcl.DataType.UINT8},
        },
        commands: {},
        commandsResponse: {},
    });

const measurement = (name, cluster, description, unit, change) =>
    m.numeric({
        name,
        cluster,
        attribute: "measuredValue",
        reporting: {min: "5_MINUTES", max: "1_HOUR", change},
        description,
        unit,
        scale: 1,
        access: "STATE_GET",
    });

// Firmware without BSEC reports "<version>-nobsec" as SW build ID and has no gas clusters.
// Devices without this marker use older firmware, which always has them.
const hasBsec = (device) => !device?.softwareBuildID?.endsWith("-nobsec");

// Limits exposes and reporting of an extend to firmware with BSEC
const bsecOnly = (extend) => ({
    ...extend,
    exposes: extend.exposes?.map((expose) => (device, options) => {
        if (!hasBsec(device)) {
            return [];
        }

        return typeof expose === "function" ? expose(device, options) : [expose];
    }),
    configure: extend.configure
        ?.filter((configure) => configure !== undefined)
        .map((configure) => async (device, coordinatorEndpoint, definition) => {
            if (hasBsec(device)) {
                await configure(device, coordinatorEndpoint, definition);
            }
        }),
});

export default {
    zigbeeModel: ["BeeLight_v2"],
    model: "BeeLight_v2",
    vendor: "Kampi",
    description: "Zigbee-based Light and Environment Sensor (https://github.com/Kampi/BeeLight)",
    extend: [
        measurementCluster("msBeelightIAQ", 0x1a0a),
        measurementCluster("msBeelightVOC", 0x1a0b),
        measurementCluster("msBeelightCO2", 0x1a0c),
        bsecOnly(measurement("BeeLight_iaq", "msBeelightIAQ", "Measured IAQ value", "", 10)),
        bsecOnly(measurement("BeeLight_co2", "msBeelightCO2", "Measured CO2 value", "ppm", 100)),
        bsecOnly(measurement("BeeLight_voc", "msBeelightVOC", "Measured VOC value", "ppm", 5)),
        m.battery(),
        m.illuminance(),
        m.temperature(),
        m.pressure(),
        m.humidity(),
    ],
};
