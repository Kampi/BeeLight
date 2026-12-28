/*
 * This file is part of the BeeLight project <https://github.com/Kampi/BeeLight>.
 * Copyright (c) 2025 Daniel Kampert.
 *
 * This program is free software: you can redistribute it and/or modify
 * it under the terms of the GNU General Public License as published by
 * the Free Software Foundation, version 3.
 *
 * This program is distributed in the hope that it will be useful, but
 * WITHOUT ANY WARRANTY; without even the implied warranty of
 * MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the GNU
 * General Public License for more details.
 *
 * You should have received a copy of the GNU General Public License
 * along with this program. If not, see <http://www.gnu.org/licenses/>.
 */

#include <zephyr/logging/log.h>
#include <zephyr/drivers/i2c.h>
#include <zephyr/drivers/sensor.h>
#include <zephyr/pm/device_runtime.h>

#if CONFIG_BME68X_IAQ
#include <drivers/bme68x_iaq.h>
#endif /* CONFIG_BME68X_IAQ */

#include <string.h>

#include "events.h"

#if !CONFIG_BME68X_IAQ && DT_NODE_HAS_STATUS_OKAY(DT_NODELABEL(bme688))
#define BEELIGHT_BME688_DISABLE_GAS 1

/** @brief BME688 register with the run_gas bits.
 */
#define BEELIGHT_BME688_REG_CTRL_GAS_1 0x71

static const struct i2c_dt_spec bme688_i2c = I2C_DT_SPEC_GET(DT_NODELABEL(bme688));
#endif

static void zbus_5min_callback(const struct zbus_channel *chan);

const struct device *const bme688 = DEVICE_DT_GET_OR_NULL(DT_NODELABEL(bme688));

ZBUS_CHAN_DECLARE(env_data_chan);
ZBUS_CHAN_DECLARE(periodic_5min_chan);
ZBUS_LISTENER_DEFINE(env_periodic_sample_event_lis, zbus_5min_callback);

LOG_MODULE_REGISTER(env, LOG_LEVEL_DBG);

static void zbus_5min_callback(const struct zbus_channel *chan)
{
    int ret = 0;
    struct env_event evt;
#if CONFIG_BME68X_IAQ
    static bool first_output = true;
#endif /* CONFIG_BME68X_IAQ */
    struct sensor_value sensor_val;

    if ((bme688 != NULL) && (device_is_ready(bme688))) {
#ifdef BEELIGHT_BME688_DISABLE_GAS
        /* The Zephyr driver always enables the gas heater, which dominates the power
         * consumption. Clear it before every measurement because the driver sets it again
         * on a power up. */
        ret = i2c_reg_write_byte_dt(&bme688_i2c, BEELIGHT_BME688_REG_CTRL_GAS_1, 0x00);
        if (ret != 0) {
            LOG_ERR("Failed to disable the gas heater: %d", ret);
            return;
        }
#endif /* BEELIGHT_BME688_DISABLE_GAS */

        if ((sensor_sample_fetch(bme688) == 0)) {
            memset(&evt, 0, sizeof(struct env_event));

            if (sensor_channel_get(bme688, SENSOR_CHAN_AMBIENT_TEMP, &sensor_val) == 0) {
                evt.temperature = sensor_val.val1;
            }

            if (sensor_channel_get(bme688, SENSOR_CHAN_PRESS, &sensor_val) == 0) {
#if CONFIG_BME68X_IAQ
                /* The BSEC driver reports the pressure in Pa */
                evt.pressure = sensor_val.val1;
#else
                /* The Zephyr driver reports the pressure in kPa */
                evt.pressure = (sensor_val.val1 * 1000.0f) + (sensor_val.val2 / 1000.0f);
#endif /* CONFIG_BME68X_IAQ */
            }

            if (sensor_channel_get(bme688, SENSOR_CHAN_HUMIDITY, &sensor_val) == 0) {
                evt.humidity = sensor_val.val1;
            }

#if CONFIG_BME68X_IAQ
            if (sensor_channel_get(bme688, SENSOR_CHAN_CO2, &sensor_val) == 0) {
                evt.co2.value = sensor_val.val1;
            }

            if (sensor_channel_get(bme688, SENSOR_CHAN_VOC, &sensor_val) == 0) {
                evt.voc.value = sensor_val.val1;
            }

            if (sensor_channel_get(bme688, SENSOR_CHAN_IAQ, &sensor_val) == 0) {
                evt.iaq.value = sensor_val.val1;
            }

            /* val2 of the value channels is the fractional part, */
            /* the BSEC accuracy has its own channels */
            if (sensor_channel_get(bme688, SENSOR_CHAN_CO2_ACC, &sensor_val) == 0) {
                evt.co2.tolerance = sensor_val.val1;
            }

            if (sensor_channel_get(bme688, SENSOR_CHAN_VOC_ACC, &sensor_val) == 0) {
                evt.voc.tolerance = sensor_val.val1;
            }

            if (sensor_channel_get(bme688, SENSOR_CHAN_IAQ_ACC, &sensor_val) == 0) {
                evt.iaq.tolerance = sensor_val.val1;
            }
#endif /* CONFIG_BME68X_IAQ */

#if CONFIG_BME68X_IAQ
            /* BSEC delivers its first output only after the first sample. Until then
             * all values are zero, so do not report them. An atmospheric pressure of 0
             * is never valid. */
            if (evt.pressure <= 0) {
                LOG_DBG("No BSEC output yet");
                return;
            }

            /* The first BSEC output after a start is not settled yet (temperature and
             * humidity are off by several units), so drop it and report from the next
             * cycle on. */
            if (first_output) {
                first_output = false;
                LOG_DBG("Drop first BSEC output");
                return;
            }
#endif /* CONFIG_BME68X_IAQ */

            ret = zbus_chan_pub(&env_data_chan, &evt, K_NO_WAIT);

            LOG_DBG("Publish new data...");
            LOG_DBG("   Temperature: %f", (double)evt.temperature);
            LOG_DBG("   Pressure: %f", (double)evt.pressure);
            LOG_DBG("   Humidity: %f", (double)evt.humidity);
#if CONFIG_BME68X_IAQ
            LOG_DBG("   CO2: %f", (double)evt.co2.value);
            LOG_DBG("   VOC: %f", (double)evt.voc.value);
            LOG_DBG("   IAQ: %f", (double)evt.iaq.value);
#endif
        }
    } else {
        LOG_WRN("Device is not ready!");

#ifdef CONFIG_DEBUG
        static int i = 0;
        LOG_INF("Sending fake data...");
        evt.temperature = i++;
        evt.pressure = i++;
        evt.humidity = i++;
#if CONFIG_BME68X_IAQ
        evt.co2.value = i++;
        evt.voc.value = i++;
        evt.iaq.value = i++;
#endif
        ret = zbus_chan_pub(&env_data_chan, &evt, K_NO_WAIT);
#endif
    }

    if (ret != 0) {
        LOG_ERR("Failed to publish env data: %d", ret);
    }
}

static int beelight_env_sensor_init(void)
{
    int err;

    err = zbus_chan_add_obs(&periodic_5min_chan, &env_periodic_sample_event_lis, K_NO_WAIT);
    if (err != 0) {
        return err;
    }

    if (bme688 == NULL) {
        LOG_ERR("BME688 device node not found!");
        return -ENODEV;
    }

    if (device_is_ready(bme688) == false) {
        LOG_ERR("BME688 device is not ready!");
        return -ENODEV;
    }

#ifdef CONFIG_PM_DEVICE
    err = pm_device_runtime_auto_enable(bme688);
    if (err != 0) {
        LOG_ERR("Failed to enable runtime PM: %d!", err);
        return err;
    }
#endif

    return 0;
}

SYS_INIT(beelight_env_sensor_init, APPLICATION, 1);
