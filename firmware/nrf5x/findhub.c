#include <string.h>
#include "findhub.h"

/*
 * Octet  Value         Description
 * 0      0x02          Length
 * 1      0x01          Flags data type
 * 2      0x06          Flags (LE General Discoverable, BR/EDR not supported)
 * 3      0x19          Length
 * 4      0x16          Service data, 16 bit UUID
 * 5-6    0xAA 0xFE     FMDN service UUID 0xFEAA
 * 7      0x41          FMDN frame type with unwanted tracking protection mode indication
 * 8-27   EID           20 byte ephemeral identifier
 * 28     0x00          Hashed flags
 */
static const uint8_t findhub_adv_template[] = {
    0x02, 0x01, 0x06,
    0x19, 0x16, 0xAA, 0xFE, 0x41,
    0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
    0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
    0x00,
};

uint8_t findhub_build_advertisement(const uint8_t *eid, uint8_t *adv_data)
{
    memcpy(adv_data, findhub_adv_template, sizeof(findhub_adv_template));
    memcpy(&adv_data[8], eid, FINDHUB_EID_LENGTH);
    return sizeof(findhub_adv_template);
}

void findhub_build_address(const uint8_t *eid, uint8_t *addr)
{
    /* Use the end of the EID, so the address differs from the Apple one; 0b11 = random static */
    addr[0] = eid[19];
    addr[1] = eid[18];
    addr[2] = eid[17];
    addr[3] = eid[16];
    addr[4] = eid[15];
    addr[5] = eid[14] | 0xC0;
}
