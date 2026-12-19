/*
 * nRF52810: SoftDevice S112 v7 without the libraries of the SDK, only its headers.
 *
 * The nRF52810 has 24 kB of RAM, so the S132 v2 used for the nRF52832 does not run on it (its image
 * needs 64 kB, and Nordic supports this chip from S112/S132 v5 on). The same image also runs on the
 * nRF52832; S112 supports both.
 */
#include <string.h>
#include "nrf.h"
#include "nrf_sdm.h"
#include "nrf_soc.h"
#include "nrf_nvic.h"
#include "ble.h"
#include "platform.h"

#define CONN_CFG_TAG 1          // no connections, but the SoftDevice wants a tag
#define ADV_DATA_MAX 31
#define TX_POWER_DBM 4
#define MS_TO_ADV_UNITS(ms) (((uint32_t)(ms) * 8) / 5)      // 0.625 ms

/* RTC1 (RTC0 belongs to the SoftDevice) with the largest prescaler: 8 Hz, 24 bit */
#define TICK_RTC NRF_RTC1
#define TICK_PRESCALER 4095
#define TICKS_PER_SECOND 8
#define TICK_MASK 0x00FFFFFF
#define APP_IRQ_PRIORITY 7

extern uint32_t __data_start__; // start of the application RAM, see firmware.ld

nrf_nvic_state_t nrf_nvic_state;

/* Read by a debugger if the tag does not start: last error and where it happened */
volatile struct { uint32_t code, line; } fmh_last_error __attribute__((section(".noinit")));

static uint8_t adv_handle = BLE_GAP_ADV_SET_HANDLE_NOT_SET;
static uint8_t adv_data[ADV_DATA_MAX];  // the SoftDevice reads it while advertising
static uint16_t adv_data_len;

static void (*tick_handler_cb)(void *);
static uint32_t tick_period;

static void fail(uint32_t code, uint32_t line)
{
    fmh_last_error.code = code;
    fmh_last_error.line = line;
    NVIC_SystemReset();
}

#define CHECK(expression)                       \
    do {                                        \
        uint32_t err_ = (expression);           \
        if (err_ != NRF_SUCCESS)                \
        {                                       \
            fail(err_, __LINE__);               \
        }                                       \
    } while (0)

static void softdevice_fault(uint32_t id, uint32_t pc, uint32_t info)
{
    fail(id, pc);
}

void HardFault_Handler(void)
{
    fail(0xFFFFFFFF, 0);
}

/* The SoftDevice waits until its events are fetched. Nothing in here needs them. */
void SWI2_EGU2_IRQHandler(void)
{
    static uint32_t buffer[(BLE_EVT_LEN_MAX(BLE_GATT_ATT_MTU_DEFAULT) + 3) / 4];
    uint32_t soc_event;
    uint16_t len;

    while (sd_evt_get(&soc_event) == NRF_SUCCESS)
    {
    }
    do
    {
        len = sizeof(buffer);
    } while (sd_ble_evt_get((uint8_t *)buffer, &len) == NRF_SUCCESS);
}

void init_ble(void)
{
    const nrf_clock_lf_cfg_t clock = {
        .source = NRF_CLOCK_LF_SRC_RC,
        .rc_ctiv = 16,                          // calibrate every 4 s if the temperature changed ...
        .rc_temp_ctiv = 2,                      // ... and every 8 s anyway
        .accuracy = NRF_CLOCK_LF_ACCURACY_500_PPM,
    };
    uint32_t ram_start = (uint32_t)&__data_start__;
    ble_cfg_t cfg;

    CHECK(sd_softdevice_enable(&clock, softdevice_fault));
#if defined(FMH_ENABLE_DCDC) && FMH_ENABLE_DCDC
    /* Only built for boards whose external DC/DC components have been verified. */
    CHECK(sd_power_dcdc_mode_set(NRF_POWER_DCDC_ENABLE));
#endif
    CHECK(sd_nvic_SetPriority(SD_EVT_IRQn, APP_IRQ_PRIORITY));
    CHECK(sd_nvic_EnableIRQ(SD_EVT_IRQn));

    /* One advertisement, no connections */
    memset(&cfg, 0, sizeof(cfg));
    cfg.gap_cfg.role_count_cfg.adv_set_count = 1;
    cfg.gap_cfg.role_count_cfg.periph_role_count = 0;
    CHECK(sd_ble_cfg_set(BLE_GAP_CFG_ROLE_COUNT, &cfg, ram_start));

    memset(&cfg, 0, sizeof(cfg));
    cfg.common_cfg.vs_uuid_cfg.vs_uuid_count = 0;
    CHECK(sd_ble_cfg_set(BLE_COMMON_CFG_VS_UUID, &cfg, ram_start));

    CHECK(sd_ble_enable(&ram_start));
}

bool stopAdvertisement(void)
{
    return adv_handle != BLE_GAP_ADV_SET_HANDLE_NOT_SET &&
           sd_ble_gap_adv_stop(adv_handle) == NRF_SUCCESS;
}

void setMacAddress(uint8_t *addr, bool random_static)
{
    ble_gap_addr_t gap_addr;

    memset(&gap_addr, 0, sizeof(gap_addr));
    memcpy(gap_addr.addr, addr, sizeof(gap_addr.addr));
    gap_addr.addr_type = random_static ? BLE_GAP_ADDR_TYPE_RANDOM_STATIC : BLE_GAP_ADDR_TYPE_PUBLIC;
    CHECK(sd_ble_gap_addr_set(&gap_addr));
}

void setAdvertisementData(uint8_t *data, uint8_t dlen)
{
    adv_data_len = dlen > ADV_DATA_MAX ? ADV_DATA_MAX : dlen;
    memcpy(adv_data, data, adv_data_len);
}

void startAdvertisement(int interval)
{
    ble_gap_adv_params_t params;
    ble_gap_adv_data_t data;

    memset(&params, 0, sizeof(params));
    params.properties.type = BLE_GAP_ADV_TYPE_NONCONNECTABLE_NONSCANNABLE_UNDIRECTED;
    params.filter_policy = BLE_GAP_ADV_FP_ANY;
    params.interval = MS_TO_ADV_UNITS(interval);
    params.duration = BLE_GAP_ADV_TIMEOUT_GENERAL_UNLIMITED;
    params.primary_phy = BLE_GAP_PHY_1MBPS;

    memset(&data, 0, sizeof(data));
    data.adv_data.p_data = adv_data;
    data.adv_data.len = adv_data_len;

    CHECK(sd_ble_gap_adv_set_configure(&adv_handle, &data, &params));
    CHECK(sd_ble_gap_tx_power_set(BLE_GAP_TX_POWER_ROLE_ADV, adv_handle, TX_POWER_DBM));
    CHECK(sd_ble_gap_adv_start(adv_handle, CONN_CFG_TAG));
}

void power_manage(void)
{
    CHECK(sd_app_evt_wait());
}

void RTC1_IRQHandler(void)
{
    if (TICK_RTC->EVENTS_COMPARE[0])
    {
        TICK_RTC->EVENTS_COMPARE[0] = 0;
        (void)TICK_RTC->EVENTS_COMPARE[0];      // the write must have arrived before the interrupt ends
        TICK_RTC->CC[0] = (TICK_RTC->CC[0] + tick_period) & TICK_MASK;
        tick_handler_cb(NULL);
    }
}

/* The SoftDevice keeps the low frequency clock running */
void tick_timer_start(uint32_t seconds, void (*handler)(void *))
{
    if (seconds == 0 || seconds > TICK_TIMER_MAX_SECONDS)
    {
        fail(NRF_ERROR_INVALID_PARAM, __LINE__);
    }
    tick_handler_cb = handler;
    tick_period = seconds * TICKS_PER_SECOND;

    TICK_RTC->TASKS_STOP = 1;
    TICK_RTC->PRESCALER = TICK_PRESCALER;
    TICK_RTC->TASKS_CLEAR = 1;
    TICK_RTC->CC[0] = tick_period;
    TICK_RTC->EVENTS_COMPARE[0] = 0;
    TICK_RTC->INTENSET = RTC_INTENSET_COMPARE0_Msk;
    CHECK(sd_nvic_SetPriority(RTC1_IRQn, APP_IRQ_PRIORITY));
    CHECK(sd_nvic_ClearPendingIRQ(RTC1_IRQn));
    CHECK(sd_nvic_EnableIRQ(RTC1_IRQn));
    TICK_RTC->TASKS_START = 1;
}

