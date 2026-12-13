#include <stdbool.h>
#include <stdint.h>

/*
 * Google Find Hub (Find My Device Network, FMDN) advertisement for DIY trackers.
 *
 * The tracker advertises a static 20 byte ephemeral identifier (EID) that was registered in
 * the owner's Google account (endpoint/google_setup.py --register or the app). The endpoint
 * announces this EID to Google every few hours, so no clock or crypto is needed on the tag.
 */

#define FINDHUB_EID_LENGTH 20

/* Fills the advertisement data for the given EID and returns its length */
uint8_t findhub_build_advertisement(const uint8_t *eid, uint8_t *adv_data);

/* Derives a random static BLE address from the EID */
void findhub_build_address(const uint8_t *eid, uint8_t *addr);
