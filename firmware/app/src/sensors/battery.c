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

#include <zephyr/pm/device.h>
#include <zephyr/logging/log.h>
#include <zephyr/drivers/sensor.h>
#include <zephyr/pm/device_runtime.h>

#include "events.h"

static void zbus_24h_callback(const struct zbus_channel *chan);

const struct device *const vbatt = DEVICE_DT_GET_OR_NULL(DT_NODELABEL(vbatt));

ZBUS_CHAN_DECLARE(battery_data_chan);
ZBUS_CHAN_DECLARE(periodic_24h_chan);
ZBUS_LISTENER_DEFINE(batt_periodic_sample_event_lis, zbus_24h_callback);

LOG_MODULE_REGISTER(battery, LOG_LEVEL_DBG);

/** @brief          Publish a battery voltage.
 *  @param voltage  Battery voltage in millivolts
 */
static void battery_publish(uint32_t voltage)
{
    int ret;
    struct battery_event evt = {
        .voltage = voltage,
    };

    LOG_DBG("Publish new data...");
    LOG_DBG("   Voltage: %u", evt.voltage);

    ret = zbus_chan_pub(&battery_data_chan, &evt, K_NO_WAIT);
    if (ret != 0) {
        LOG_ERR("Failed to publish battery data: %d", ret);
    }
}

/** @brief          Measure the battery voltage.
 *                  The source depends on the board revision and is selected in the
 *                  devicetree (node 'vbatt'): Revision 1 uses a switched voltage divider,
 *                  revision 3 the internal VDD input of the ADC.
 *  @param voltage  Pointer to the battery voltage in millivolts
 *  @return         0 when successful
 */
static int battery_measure(uint32_t *voltage)
{
    int ret;
    int err;
    struct sensor_value sensor_val;

    ret = pm_device_runtime_get(vbatt);
    if (ret != 0) {
        return ret;
    }

    ret = sensor_sample_fetch(vbatt);
    if (ret == 0) {
        ret = sensor_channel_get(vbatt, SENSOR_CHAN_VOLTAGE, &sensor_val);
    }

    err = pm_device_runtime_put(vbatt);
    if (err != 0) {
        LOG_WRN("Failed to suspend the battery measurement: %d", err);
    }

    if (ret == 0) {
        *voltage = (sensor_val.val1 * 1000) + (sensor_val.val2 / 1000);
    }

    return ret;
}

static void zbus_24h_callback(const struct zbus_channel *chan)
{
    int ret;
    uint32_t voltage;

    if (vbatt == NULL) {
        LOG_ERR("VBATT device node not found");
        return;
    }

    if (device_is_ready(vbatt)) {
        ret = battery_measure(&voltage);
        if (ret != 0) {
            LOG_ERR("Failed to measure the battery voltage: %d", ret);
            return;
        }

        battery_publish(voltage);
    } else {
        LOG_WRN("Device is not ready!");

#ifdef CONFIG_DEBUG
        static uint32_t i = 0;
        LOG_INF("Sending fake data...");
        battery_publish(i++);
#endif
    }
}

static int beelight_battery_sensor_init(void)
{
    int err;

    err = zbus_chan_add_obs(&periodic_24h_chan, &batt_periodic_sample_event_lis, K_NO_WAIT);
    if (err != 0) {
        return err;
    }

    if (vbatt == NULL) {
        LOG_ERR("VBATT device node not found!");
        return -ENODEV;
    }

#ifdef CONFIG_PM_DEVICE
    err = pm_device_runtime_enable(vbatt);
    if (err != 0) {
        LOG_ERR("Failed to enable runtime PM: %d!", err);
        return err;
    }
#endif

    return 0;
}

SYS_INIT(beelight_battery_sensor_init, APPLICATION, 1);
