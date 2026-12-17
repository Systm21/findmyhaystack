#include "softdevice_handler.h"
#include "boards.h"
#include "ble.h"
#include "ble_gap.h"
#include "app_error.h"
#include <stdbool.h>

#ifndef uint8_t
typedef __uint8_t uint8_t;
typedef __uint16_t uint16_t;
typedef __uint32_t uint32_t;
typedef __uint64_t uint64_t;
#endif

#include "fmh_hal.h"
