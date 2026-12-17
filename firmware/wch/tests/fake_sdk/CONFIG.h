/* Deliberately artificial SDK interface for host simulation only. */
#ifndef FMH_TEST_FAKE_CONFIG_H
#define FMH_TEST_FAKE_CONFIG_H
#include <stdint.h>
#define EEPROM_BLOCK_SIZE 4096u
#define EEPROM_PAGE_SIZE 256u
#define EEPROM_MAX_SIZE 32768u
#define TRUE 1
#define BLE_SNV TRUE
#define BLE_SNV_ADDR 0x7700u
#define BLE_SNV_BLOCK 256u
#define BLE_SNV_NUM 1u
uint32_t EEPROM_READ(uint32_t address, void *buffer, uint32_t length);
uint32_t EEPROM_WRITE(uint32_t address, void *buffer, uint32_t length);
uint32_t EEPROM_ERASE(uint32_t address, uint32_t length);
#endif
