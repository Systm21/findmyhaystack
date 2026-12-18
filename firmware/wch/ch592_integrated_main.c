/* Isolated CH592 vendor-reference-board neutral RF diagnostic.
 * Reference KEY1/KEY2 pins only; verify board wiring before power-on.
 * No tracker application, keys, location service, or BLE initialization before local start. */
#include "CONFIG.h"
#include "HAL.h"
#include "wch_ble_lab_diagnostic.h"
#include "ch592_integrated_owner.h"

#if !defined(FMH_CH592_INTEGRATED_LAB) || FMH_CH592_INTEGRATED_LAB != 1
#error "Explicit bench-only opt-in required"
#endif
#if HAL_SLEEP != 0 || BLE_MAC != 0 || BLE_SNV != 0 || DCDC_ENABLE != 0 || HAL_KEY != 0
#error "Unexpected board qualification configuration"
#endif

__attribute__((aligned(4))) uint32_t MEM_BUF[BLE_MEMHEAP_SIZE / 4];

/* Debug observation only. 0=waiting, 1=initializing, 2=cancelled before
 * role start, 3=begin failed, 0x100+diagnostic state thereafter.
 * A reported STOPPED is not proof of actual RF-off. */
volatile uint32_t fmh_ch592_integrated_status;

static bool start_pressed(void) { return HAL_PUSH_BUTTON1() != 0; }
static bool stop_pressed(void) { return HAL_PUSH_BUTTON2() != 0; }

int main(void)
{
    fmh_owner_gate gate = {0};
    SetSysClock(CLK_SOURCE_PLL_60MHz);
    GPIOB_ModeCfg(KEY1_BV | KEY2_BV, GPIO_ModeIN_PU);
    for (;;) {
        /* Physical stop is sampled before start; no BLE stack is yet initialized. */
        fmh_owner_action action = fmh_owner_sample(&gate, start_pressed(), stop_pressed());
        if (action == FMH_OWNER_CANCEL) {
            fmh_ch592_integrated_status = 2;
            for (;;) mDelaymS(10);
        }
        if (action == FMH_OWNER_START) break;
        mDelaymS(10);
    }

    fmh_ch592_integrated_status = 1;
    CH59x_BLEInit();
    HAL_Init();
    if (stop_pressed()) {
        fmh_wch_diag_cancel();
        fmh_ch592_integrated_status = 2;
    } else if (!fmh_wch_diag_begin(true)) {
        fmh_ch592_integrated_status = 3;
        fmh_wch_diag_cancel();
    }

    for (;;) {
        /* Keep SDK task loop responsive, never automatically restart.
         * Bench must have an independent physical cutoff. */
        if (stop_pressed() && gate.state != FMH_OWNER_LOCKED) {
            (void)fmh_owner_sample(&gate, false, true);
            fmh_wch_diag_cancel();
        }
        TMOS_SystemProcess();
        fmh_ch592_integrated_status = 0x100u + (uint32_t)fmh_wch_diag_get_status();
    }
}
