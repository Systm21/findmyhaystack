/* Supervised B85 reference-board, one-shot, non-network measurement.
 * Uses the unchanged vendor PM main, platform setup and internal RC path.
 * No RF application, LED, UART or automatic restart. */
#include "app_config.h"

#if !MCU_CORE_B85 || !defined(FMH_B85_MEASURE) || (FMH_B85_MEASURE != 0 && FMH_B85_MEASURE != 1)
#error "Select an explicit B85 bench measurement variant"
#endif
#if PM_MODE != SUSPEND_32K_RC_WAKEUP
#error "Expected pinned SDK internal RC setup"
#endif

#define LOCAL_PAD GPIO_PD0
volatile unsigned int fmh_b85_measure_status;
volatile int fmh_b85_measure_wake_result;
volatile int fmh_b85_measure_wake_source;
static volatile unsigned int ram_probe;

static void wait_level(unsigned int high)
{
    unsigned int consecutive = 0;
    while (consecutive < 10u) {
        consecutive = ((unsigned int)gpio_read(LOCAL_PAD) == high)
                    ? consecutive + 1u : 0u;
        sleep_ms(10);
    }
}

void user_init(void)
{
    gpio_set_func(LOCAL_PAD, AS_GPIO);
    gpio_set_output_en(LOCAL_PAD, 0);
    gpio_set_input_en(LOCAL_PAD, 1);
    gpio_setup_up_down_resistor(LOCAL_PAD, PM_PIN_PULLDOWN_100K);
    fmh_b85_measure_wake_result = -1;
    fmh_b85_measure_wake_source = -1;
    fmh_b85_measure_status = 1u;
    /* Require fresh local press and release on a verified reference input. */
    wait_level(0u);
    wait_level(1u);
    wait_level(0u);
    ram_probe = 0x5a39a5c3u;
    rc_24m_cal();
    cpu_set_gpio_wakeup(LOCAL_PAD, Level_High, 1);
    fmh_b85_measure_status = 2u;
}

void main_loop(void)
{
    if (fmh_b85_measure_status != 2u)
        return;

#if FMH_B85_MEASURE
    if (!gpio_read(LOCAL_PAD)) {
        fmh_b85_measure_wake_result =
            cpu_sleep_wakeup(SUSPEND_MODE, PM_WAKEUP_PAD, 0);
        fmh_b85_measure_wake_source = pm_get_wakeup_src();
    }
#else
    while (!gpio_read(LOCAL_PAD)) {}
#endif
    cpu_set_gpio_wakeup(LOCAL_PAD, Level_High, 0);
    /* Observed input and sentinel only, not proof of correct PM wake. */
    fmh_b85_measure_status =
        (gpio_read(LOCAL_PAD) && ram_probe == 0x5a39a5c3u) ? 3u : 4u;
}
