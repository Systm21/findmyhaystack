/* One-shot, non-radio current-measurement fixture. PA5 reference PM wiring.
 * Never a tracker or a deployed device. External supply cutoff required. */
/* Only the verified SDK family profiles are allowed. */
#if defined(FMH_SLEEP_CH583_REFERENCE)
#include "CH58x_common.h"
#define FMH_SLEEP_RETENTION (RB_PWR_RAM30K | RB_PWR_RAM2K)
#elif defined(FMH_SLEEP_CH592_REFERENCE)
#include "CH59x_common.h"
#define FMH_SLEEP_RETENTION (RB_PWR_RAM24K | RB_PWR_RAM2K | RB_XT_PRE_EN)
#else
#error "Select an explicit vendor reference profile"
#endif
#if defined(FMH_SLEEP_CH583_REFERENCE) && defined(FMH_SLEEP_CH592_REFERENCE)
#error "Select exactly one reference profile"
#endif
#if !defined(FMH_SLEEP_MEASURE) || (FMH_SLEEP_MEASURE != 0 && FMH_SLEEP_MEASURE != 1)
#error "Select an explicit bench measurement variant"
#endif

volatile uint32_t fmh_sleep_measure_status;
static volatile uint32_t wake_seen;
static volatile uint32_t ram_probe;

__INTERRUPT
__HIGH_CODE
void GPIOA_IRQHandler(void)
{
    GPIOA_ClearITFlagBit(GPIO_Pin_5);
    wake_seen = 1u;
}

static void wait_level(uint8_t pressed)
{
    unsigned count = 0;
    while (count < 10) {
        uint8_t level = (GPIOA_ReadPortPin(GPIO_Pin_5) == 0);
        count = level == pressed ? count + 1 : 0;
        mDelaymS(10);
    }
}

int main(void)
{
    SetSysClock(CLK_SOURCE_PLL_60MHz);
    /* Do not enable DCDC, change other pins, or initialize radio or UART. */
    GPIOA_ModeCfg(GPIO_Pin_5, GPIO_ModeIN_PU);
    fmh_sleep_measure_status = 1;
    wait_level(0);
    wait_level(1);
    wait_level(0);
    ram_probe = 0x5a39a5c3u;
    GPIOA_ITModeCfg(GPIO_Pin_5, GPIO_ITMode_FallEdge);
    GPIOA_ClearITFlagBit(GPIO_Pin_5);
    PWR_PeriphWakeUpCfg(ENABLE, RB_SLP_GPIO_WAKE, Long_Delay);
    PFIC_EnableIRQ(GPIO_A_IRQn);
    fmh_sleep_measure_status = 2;
#if FMH_SLEEP_MEASURE
    if (!wake_seen && GPIOA_ReadPortPin(GPIO_Pin_5)) {
        /* Same retention mask as the pinned vendor PM demonstration. */
        LowPower_Sleep(FMH_SLEEP_RETENTION);
        SetSysClock(CLK_SOURCE_PLL_60MHz);
        HSECFG_Current(HSE_RCur_100);
    }
#else
    while (!wake_seen && GPIOA_ReadPortPin(GPIO_Pin_5)) {}
#endif
    PFIC_DisableIRQ(GPIO_A_IRQn);
    PWR_PeriphWakeUpCfg(DISABLE, RB_SLP_GPIO_WAKE, Long_Delay);
    fmh_sleep_measure_status = wake_seen && ram_probe == 0x5a39a5c3u ? 3 : 4;
    /* No automatic reentry; reset manually for a new bench repeat. */
    for (;;) {}
}
