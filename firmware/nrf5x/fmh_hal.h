#ifndef FMH_HAL_H
#define FMH_HAL_H

/* Firmware-to-platform contract. No vendor SDK headers in this interface.
 * Implementations must preserve the existing network formats and timing,
 * support the platform's safe power modes, and report unavailable readings.
 * This interface is not a claim of support for any new hardware.
 */
#include <stdbool.h>
#include <stdint.h>

void init_ble(void);
/* Called only after a start. True means the SDK reports stopped;
 * false means shutdown is unconfirmed. Never equate request with completion. */
bool stopAdvertisement(void);
void setMacAddress(uint8_t *addr, bool random_static);
void setAdvertisementData(uint8_t *data, uint8_t dlen);
void startAdvertisement(int interval);
void power_manage(void);

/* Callback from timer/interrupt context; never perform blocking work there. */
void tick_timer_start(uint32_t seconds, void (*handler)(void *));

/* Platform-specific persistence. Zero means no saved value. Save may be async.
 * Implementations must copy the supplied value to persistent staging memory. */
uint32_t fmh_hal_clock_load(void);
void fmh_hal_clock_save(uint32_t counter);

/* Coarse battery percentage: 0..100, or FMH_BATTERY_UNKNOWN (255). */
uint8_t fmh_hal_battery_level(void);

#endif
