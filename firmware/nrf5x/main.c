/*
 * findmyhaystack firmware for nRF51 / nRF52
 *
 * Advertises in Apple's Find My network (OpenHaystack keys) and in Google's Find Hub network
 * (static FMDN EID), alternating between both. Either network can be left out by not patching
 * its placeholder; then the tag behaves exactly like a single-network tag.
 *
 * Based on the Macless Haystack / acalatrava openhaystack-alternative firmware.
 */
#include <stdbool.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include "ble_stack.h"
#include "openhaystack.h"
#include "findhub.h"
#include "app_timer.h"
#include "battery.h"

#define ADVERTISING_INTERVAL 5000            // advertising interval in milliseconds (one network)
#define ADVERTISING_INTERVAL_DUAL 2000       // shorter interval while alternating, so each network gets several packets per window
#define NETWORK_SWITCH_INTERVAL_SECONDS 10   // how long each network is advertised before switching
#define IDLE_TICK_INTERVAL_SECONDS 60        // timer period if only one network is used
#define KEY_CHANGE_INTERVAL_MINUTES 30       // how often to rotate to the next Apple key
#define BATTERY_UPDATE_INTERVAL_HOURS 24     // how often to refresh the battery status
#define MAX_KEYS 20                          // maximum number of Apple keys to rotate through

#define APP_TIMER_PRESCALER 0
#define APP_TIMER_OP_QUEUE_SIZE 4

APP_TIMER_DEF(m_tick_timer_id);

/* Apple Find My: space for MAX_KEYS public keys, patched into the binary after the build */
static char public_key[MAX_KEYS][28] __attribute__((nonstring)) = {
    "OFFLINEFINDINGPUBLICKEYHERE!",
};

/*
 * Google Find Hub: 20 byte EID, patched into the binary after the build.
 * Global (not static) and not const, so the compiler keeps it as patchable data.
 */
char google_eid[FINDHUB_EID_LENGTH] __attribute__((nonstring)) = "GOOGLE_FINDHUB_EID!!";

typedef enum { NETWORK_APPLE, NETWORK_GOOGLE } network_t;

static int last_filled_index = -1;
static int current_index = 0;
static bool apple_enabled = false;
static bool google_enabled = false;
static network_t current_network = NETWORK_APPLE;

static uint8_t apple_addr[6];
static uint8_t apple_adv[31];
static uint8_t apple_adv_len = 0;
static uint8_t google_addr[6];
static uint8_t google_adv[31];
static uint8_t google_adv_len = 0;

static uint32_t tick_seconds = 0;
static uint32_t seconds_since_key_change = 0;
static uint32_t seconds_since_battery_update = 0;

/* The placeholders are compared byte by byte, so the marker strings exist only once in the binary */
static bool apple_key_is_placeholder(void)
{
    return public_key[0][0] == 'O' && public_key[0][1] == 'F' && public_key[0][2] == 'F' &&
           public_key[0][3] == 'L' && public_key[0][4] == 'I' && public_key[0][5] == 'N';
}

static bool google_eid_is_placeholder(void)
{
    return google_eid[0] == 'G' && google_eid[1] == 'O' && google_eid[2] == 'O' &&
           google_eid[3] == 'G' && google_eid[4] == 'L' && google_eid[5] == 'E';
}

static bool key_is_empty(const char *key)
{
    for (int i = 0; i < 28; i++)
    {
        if (key[i] != 0)
        {
            return false;
        }
    }
    return true;
}

static void prepare_apple_key(void)
{
    apple_adv_len = setAdvertisementKey(public_key[current_index], apple_addr, apple_adv);
    updateBatteryLevel(apple_adv);
}

static void advertise_current_network(void)
{
    sd_ble_gap_adv_stop();

    if (current_network == NETWORK_GOOGLE)
    {
        setMacAddress(google_addr, true);
        setAdvertisementData(google_adv, google_adv_len);
    }
    else
    {
        setMacAddress(apple_addr, false);
        setAdvertisementData(apple_adv, apple_adv_len);
    }

    startAdvertisement((apple_enabled && google_enabled) ? ADVERTISING_INTERVAL_DUAL : ADVERTISING_INTERVAL);
}

static void tick_handler(void *p_context)
{
    bool changed = false;

    seconds_since_key_change += tick_seconds;
    seconds_since_battery_update += tick_seconds;

    if (apple_enabled && last_filled_index > 0 &&
        seconds_since_key_change >= KEY_CHANGE_INTERVAL_MINUTES * 60)
    {
        seconds_since_key_change = 0;
        current_index = (current_index + 1) % (last_filled_index + 1);
        prepare_apple_key();
        changed = true;
    }

    if (apple_enabled && seconds_since_battery_update >= BATTERY_UPDATE_INTERVAL_HOURS * 3600)
    {
        seconds_since_battery_update = 0;
        updateBatteryLevel(apple_adv);
        changed = true;
    }

    if (apple_enabled && google_enabled)
    {
        current_network = current_network == NETWORK_APPLE ? NETWORK_GOOGLE : NETWORK_APPLE;
        changed = true;
    }

    if (changed)
    {
        advertise_current_network();
    }
}

int main(void)
{
    apple_enabled = !apple_key_is_placeholder();
    google_enabled = !google_eid_is_placeholder();

    if (apple_enabled)
    {
        for (int i = MAX_KEYS - 1; i >= 0; i--)
        {
            if (!key_is_empty(public_key[i]))
            {
                last_filled_index = i;
                break;
            }
        }
        apple_enabled = last_filled_index >= 0;
    }

    init_ble();

    if (!apple_enabled && !google_enabled)
    {
        /* Nothing patched: stay silent */
        while (1)
        {
            power_manage();
        }
    }

    if (apple_enabled)
    {
        prepare_apple_key();
    }
    if (google_enabled)
    {
        google_adv_len = findhub_build_advertisement((const uint8_t *)google_eid, google_adv);
        findhub_build_address((const uint8_t *)google_eid, google_addr);
    }
    current_network = apple_enabled ? NETWORK_APPLE : NETWORK_GOOGLE;
    advertise_current_network();

    /*
     * One short periodic timer drives everything. app_timer only handles timeouts up to
     * 2^24 ticks (512 s at prescaler 0), longer intervals are counted in software.
     */
    /* Google only: static advertisement, no timer needed at all */
    if (apple_enabled)
    {
        uint32_t err_code;
        tick_seconds = (apple_enabled && google_enabled) ? NETWORK_SWITCH_INTERVAL_SECONDS : IDLE_TICK_INTERVAL_SECONDS;

        APP_TIMER_INIT(APP_TIMER_PRESCALER, APP_TIMER_OP_QUEUE_SIZE, NULL);
        err_code = app_timer_create(&m_tick_timer_id, APP_TIMER_MODE_REPEATED, tick_handler);
        APP_ERROR_CHECK(err_code);
        err_code = app_timer_start(m_tick_timer_id, APP_TIMER_TICKS(tick_seconds * 1000, APP_TIMER_PRESCALER), NULL);
        APP_ERROR_CHECK(err_code);
    }

    while (1)
    {
        power_manage();
    }
}
