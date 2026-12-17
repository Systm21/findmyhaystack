# Firmware for the nRF52810 (also runs on the nRF52832), with SoftDevice S112 v7.2.0.
#
#   make -C firmware/nrf5x/nrf52810 NRF5_SDK=/path/to/nRF5_SDK_17.1.0_ddde560
#
# Needs arm-none-eabi-gcc and the nRF5 SDK 17.1.0 from Nordic (its headers, startup code and the
# SoftDevice). Result: ../compiled/nrf52810_firmware.bin, flashed at address 0.

NRF5_SDK ?= nRF5_SDK_17.1.0_ddde560
PREFIX ?= arm-none-eabi-
CC := $(PREFIX)gcc
OBJCOPY := $(PREFIX)objcopy
SIZE := $(PREFIX)size

# Optional lab-only image for hardware with a verified DC/DC circuit.
# Keep separate objects and output so the regular Studio image is never overwritten.
DCDC ?= 0
BATTERY_MONITOR ?= 0
ifeq ($(DCDC)$(BATTERY_MONITOR),00)
BUILD := _build
FIRMWARE_NAME := nrf52810_firmware
else ifeq ($(DCDC)$(BATTERY_MONITOR),10)
BUILD := _build_dcdc
FIRMWARE_NAME := nrf52810_firmware_dcdc
else ifeq ($(DCDC)$(BATTERY_MONITOR),01)
BUILD := _build_battery
FIRMWARE_NAME := nrf52810_firmware_battery
else
$(error Select at most one experiment: DCDC=1 or BATTERY_MONITOR=1)
endif
OUT := ../compiled
MDK := $(NRF5_SDK)/modules/nrfx/mdk
S112 := $(NRF5_SDK)/components/softdevice/s112
SOFTDEVICE := $(S112)/hex/s112_nrf52_7.2.0_softdevice.hex
APP_START := 0x19000

SRC := ../main.c ../nordic_hal.c ../openhaystack.c ../findhub.c ../fmdn_eid.c platform.c \
       ../third_party/micro-ecc/uECC.c ../third_party/tiny-aes/aes.c \
       $(MDK)/system_nrf52810.c
ifeq ($(BATTERY_MONITOR),1)
SRC += battery_monitor.c
endif
OBJ := $(addprefix $(BUILD)/,$(notdir $(SRC:.c=.o))) $(BUILD)/gcc_startup_nrf52810.o
# Only for sources: with VPATH, make would also take ../_build of the other firmware for this one
vpath %.c . .. ../third_party/micro-ecc ../third_party/tiny-aes $(MDK)
vpath %.S $(MDK)

FLAGS := -mcpu=cortex-m4 -mthumb -mabi=aapcs -mfloat-abi=soft
FLAGS += -DFMH_NRF52810 -DNRF52810_XXAA -DNRF52 -DFLOAT_ABI_SOFT -DS112 -DSOFTDEVICE_PRESENT -DNRF_SD_BLE_API_VERSION=7
FLAGS += -D__HEAP_SIZE=0 -D__STACK_SIZE=4096 -DFMH_ENABLE_DCDC=$(DCDC) -DFMH_ENABLE_BATTERY_MONITOR=$(BATTERY_MONITOR)
# -Wno-attributes: older GCC versions do not know "nonstring" for two-dimensional arrays (main.c)
CFLAGS := $(FLAGS) -std=gnu99 -Os -g -Wall -Werror -Wno-attributes -ffunction-sections -fdata-sections -fno-strict-aliasing -fshort-enums
CFLAGS += -I. -I.. -I../third_party/micro-ecc -I../third_party/tiny-aes
CFLAGS += -isystem $(MDK) -isystem $(S112)/headers -isystem $(S112)/headers/nrf52 -isystem $(NRF5_SDK)/components/toolchain/cmsis/include
# The same options as for the other nRF chips (../Makefile)
CFLAGS += -DuECC_ENABLE_VLI_API=1 -DuECC_OPTIMIZATION_LEVEL=1 -DuECC_SUPPORT_COMPRESSED_POINT=0
CFLAGS += -DuECC_SUPPORTS_secp192r1=0 -DuECC_SUPPORTS_secp224r1=0 -DuECC_SUPPORTS_secp256r1=0 -DuECC_SUPPORTS_secp256k1=0
CFLAGS += -DAES256=1 -DCBC=0 -DCTR=0
LDFLAGS := $(FLAGS) -T firmware.ld -L $(MDK) -Wl,--gc-sections -Wl,-Map=$(BUILD)/firmware.map --specs=nano.specs

build: $(OUT)/$(FIRMWARE_NAME).bin

$(BUILD) $(OUT):
	mkdir -p $@

$(BUILD)/%.o: %.c platform.h ../battery.h ../battery_model.h ../fmh_hal.h ../fmh_app.h Makefile | $(BUILD)
	$(CC) $(CFLAGS) -c $< -o $@

$(BUILD)/%.o: %.S Makefile | $(BUILD)
	$(CC) $(FLAGS) -c $< -o $@

$(BUILD)/firmware.elf: $(OBJ) firmware.ld
	$(CC) $(LDFLAGS) $(OBJ) -o $@
	$(SIZE) $@

# One image: MBR and SoftDevice, filled up to the start of the application, then the application
$(OUT)/$(FIRMWARE_NAME).bin: $(BUILD)/firmware.elf $(SOFTDEVICE) | $(OUT)
	$(OBJCOPY) -I ihex -O binary --gap-fill 0xFF --pad-to $(APP_START) $(SOFTDEVICE) $(BUILD)/softdevice.bin
	$(OBJCOPY) -O binary $(BUILD)/firmware.elf $(BUILD)/app.bin
	cat $(BUILD)/softdevice.bin $(BUILD)/app.bin > $@

clean:
	rm -rf $(BUILD)

.PHONY: build clean
