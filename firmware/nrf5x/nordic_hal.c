/* Nordic platform adapter shared by the SDK 11 and SDK 17 builds.
 * Vendor-specific flash layout, application timer, and battery read belong
 * here, not in the portable application. Existing persistence behavior kept.
 */
#include <stddef.h>
#include "fmh_hal.h"
#include "battery_model.h"
#include "nrf_soc.h"

#ifdef FMH_NRF52810
#include "nrf52810/platform.h"
#else
#include "ble_stack.h"
#include "app_timer.h"

#define APP_TIMER_PRESCALER 0
#define APP_TIMER_OP_QUEUE_SIZE 4
APP_TIMER_DEF(m_tick_timer_id);

bool stopAdvertisement(void)
{
    /* SDK 11 documents INVALID_STATE as ambiguous, not confirmed stop. */
    return sd_ble_gap_adv_stop() == NRF_SUCCESS;
}

void tick_timer_start(uint32_t seconds, void (*handler)(void *))
{
    uint32_t err_code;
    APP_TIMER_INIT(APP_TIMER_PRESCALER, APP_TIMER_OP_QUEUE_SIZE, NULL);
    err_code = app_timer_create(&m_tick_timer_id, APP_TIMER_MODE_REPEATED, handler);
    APP_ERROR_CHECK(err_code);
    err_code = app_timer_start(m_tick_timer_id, APP_TIMER_TICKS(seconds * 1000, APP_TIMER_PRESCALER), NULL);
    APP_ERROR_CHECK(err_code);
}
#endif

#ifdef S130
#include "nrf51_battery.h"
#endif

#if defined(NRF52)
#define FLASH_PAGE_SIZE 4096
#else
#define FLASH_PAGE_SIZE 1024
#endif
#define CLOCK_STORE_WORDS (FLASH_PAGE_SIZE / 4)

/* Retain the same section name, alignment and erased initial data. */
static const volatile uint32_t clock_store[CLOCK_STORE_WORDS]
    __attribute__((used, aligned(FLASH_PAGE_SIZE), section(".rodata.fmh_clock"))) =
        {[0 ... CLOCK_STORE_WORDS - 1] = 0xFFFFFFFF};
static uint32_t clock_save_value;

uint32_t fmh_hal_clock_load(void)
{
    uint32_t value = 0;
    for (int i = 0; i < CLOCK_STORE_WORDS && clock_store[i] != 0xFFFFFFFF; ++i)
        value = clock_store[i];
    return value;
}

void fmh_hal_clock_save(uint32_t counter)
{
    int free_index = -1;
    for (int i = 0; i < CLOCK_STORE_WORDS; ++i)
    {
        if (clock_store[i] == 0xFFFFFFFF)
        {
            free_index = i;
            break;
        }
    }
    if (free_index < 0)
    {
        /* Preserve the legacy erase and append behavior for this refactoring. */
        sd_flash_page_erase((uint32_t)(uintptr_t)clock_store / FLASH_PAGE_SIZE);
        return;
    }
    clock_save_value = counter;
    sd_flash_write((uint32_t *)&clock_store[free_index], &clock_save_value, 1);
}

uint8_t fmh_hal_battery_level(void)
{
#ifdef S130
    return get_current_level();
#elif defined(FMH_NRF52810) && defined(FMH_ENABLE_BATTERY_MONITOR) && FMH_ENABLE_BATTERY_MONITOR
    uint16_t mv = battery_supply_mv();
    return mv == 0 ? FMH_BATTERY_UNKNOWN : fmh_battery_percent(mv);
#else
    return FMH_BATTERY_UNKNOWN;
#endif
}
