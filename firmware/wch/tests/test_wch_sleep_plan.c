#include "../wch_sleep_plan.h"
#include <assert.h>
#include <stddef.h>
#include <stdio.h>
#include <stdint.h>

static void reject(const fmh_wch_sleep_limits *limits, uint32_t now, uint32_t deadline)
{
    fmh_wch_sleep_plan plan = {123, 123};
    assert(!fmh_wch_plan_sleep(limits, now, deadline, &plan));
    assert(plan.trigger == 0 && plan.sleep_ticks == 0);
}

int main(void)
{
    /* Exhaustive wrap/deadline check in a small synthetic counter domain,
     * using an independent forward-walking oracle. */
    fmh_wch_sleep_limits limits = {31, 15, 3, 2, 8};
    for (uint32_t now = 0; now < limits.modulus; ++now) {
        for (uint32_t deadline = 0; deadline < limits.modulus; ++deadline) {
            uint32_t distance = 0, cursor = now;
            while (cursor != deadline) {
                cursor = (cursor + 1) % limits.modulus;
                ++distance;
            }
            bool expected = distance >= 5 && distance <= 11;
            fmh_wch_sleep_plan plan;
            assert(fmh_wch_plan_sleep(&limits, now, deadline, &plan) == expected);
            if (expected) {
                assert(plan.sleep_ticks == distance - 3);
                assert((now + plan.sleep_ticks) % limits.modulus == plan.trigger);
                assert((plan.trigger + 3) % limits.modulus == deadline);
            } else {
                assert(!plan.sleep_ticks && !plan.trigger);
            }
        }
    }

    /* Pinned CH592 RTC modulus; nominal 32 kHz lab profile, not a measured
     * board timing guarantee. Ensure exact-zero wake target is canonical. */
    limits = (fmh_wch_sleep_limits){0xA8C00000u, 1920000u, 51u, 32u, 1920000u};
    fmh_wch_sleep_plan plan;
    assert(fmh_wch_plan_sleep(&limits, limits.modulus - 100, 51, &plan));
    assert(plan.trigger == 0 && plan.sleep_ticks == 100);
    assert(fmh_wch_plan_sleep(&limits, limits.modulus - 200, 30, &plan));
    assert(plan.trigger == limits.modulus - 21 && plan.sleep_ticks == 179);
    assert(fmh_wch_plan_sleep(&limits, 0, 83, &plan));
    assert(plan.trigger == 32 && plan.sleep_ticks == 32);
    reject(&limits, 0, 82);
    reject(&limits, 100, 99);
    reject(&limits, 100, 100);
    reject(&limits, 100, 151);
    reject(&limits, 0, 1920001);
    reject(&limits, limits.modulus, 0);
    reject(&limits, 0, limits.modulus);
    reject(NULL, 0, 100);
    assert(!fmh_wch_plan_sleep(&limits, 0, 100, NULL));

    limits.horizon_ticks = limits.modulus / 2;
    reject(&limits, 0, 100);
    limits = (fmh_wch_sleep_limits){31, 15, 0, 2, 8};
    reject(&limits, 0, 10);
    limits.wake_guard_ticks = 3;
    limits.min_sleep_ticks = 0;
    reject(&limits, 0, 10);
    limits.min_sleep_ticks = 9;
    reject(&limits, 0, 10);
    limits.min_sleep_ticks = 2;
    limits.max_sleep_ticks = 31;
    reject(&limits, 0, 10);

    /* Verify math even near the uint32_t boundary. */
    limits = (fmh_wch_sleep_limits){UINT32_MAX, 1000, 10, 1, 100};
    assert(fmh_wch_plan_sleep(&limits, UINT32_MAX - 20, 10, &plan));
    assert(plan.trigger == 0 && plan.sleep_ticks == 20);
    puts("PASS 961 RTC wrap/deadline pairs and CH592 edge/configuration cases");
}
