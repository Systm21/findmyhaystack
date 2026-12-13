#include <stdbool.h>
#include <stdint.h>

/*
 * Google Find Hub (Find My Device Network, FMDN) advertisement for DIY trackers.
 *
 * Static mode: the tracker advertises a fixed 20 byte ephemeral identifier (EID) that was
 * registered in the owner's Google account; no clock or crypto is needed on the tag.
 * Rolling mode: the EID is recomputed every 1024 seconds (fmdn_eid.c).
 * In both modes the endpoint announces the upcoming EIDs to Google every few hours.
 */

#define FINDHUB_EID_LENGTH 20

/* Fills the advertisement data for the given EID and returns its length */
uint8_t findhub_build_advertisement(const uint8_t *eid, uint8_t *adv_data);

/* Derives a random static BLE address from the EID */
void findhub_build_address(const uint8_t *eid, uint8_t *addr);
