#ifndef FMH_APP_H
#define FMH_APP_H

/* One initialization per boot, followed by cooperative steps in task context.
 * The HAL must already be able to complete init_ble() before returning.
 * Do not call either function from interrupts or concurrently. The platform
 * owns dispatch and sleeping when main.c is built with FMH_EXTERNAL_MAIN.
 */
void fmh_app_init(void);
void fmh_app_step(void);

#endif
