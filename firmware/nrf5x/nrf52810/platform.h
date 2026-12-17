#ifndef FMH_NRF52810_PLATFORM_H
#define FMH_NRF52810_PLATFORM_H

/*
 * What main.c needs from the chip and the SoftDevice, for the nRF52810 (S112, nRF5 SDK 17).
 * Same functions as ble_stack.h, which serves nRF51 and nRF52832 with the old SDK.
 */
#include <stdbool.h>
#include <stdint.h>

#define TICK_TIMER_MAX_SECONDS 3600

/* Starts the SoftDevice. Low frequency clock: internal RC oscillator, so no crystal is needed. */
void init_ble(void);

/* These three need a stopped advertisement; startAdvertisement() applies them. */
void stopAdvertisement(void);
void setMacAddress(uint8_t *addr, bool random_static);
void setAdvertisementData(uint8_t *data, uint8_t dlen);

/* Starts non-connectable advertising every `interval` milliseconds. */
void startAdvertisement(int interval);

/* Sleeps until something happens. */
void power_manage(void);

/* Calls handler(NULL) from an interrupt every `seconds` seconds. */
void tick_timer_start(uint32_t seconds, void (*handler)(void *));

/* Optional lab build: measured SoC supply in mV, or 0 on failure. */
uint16_t battery_supply_mv(void);

#endif
