#ifndef FMDN_EID_H
#define FMDN_EID_H

#include <stdint.h>

/*
 * Rotating Google Find Hub (FMDN) ephemeral identifiers.
 *
 * Same algorithm as the FMDN specification and GoogleFindMyTools (FMDNCrypto/eid_generator.py):
 *   r' = AES-256-ECB(EIK, FF*11 | K | ts | 00*11 | K | ts)   with ts = counter with the low K bits cleared
 *   r  = r' mod n(SECP160R1)
 *   EID = x(r * G)
 * The EID changes every 2^K = 1024 seconds.
 */

#define FMDN_EID_LENGTH 20
#define FMDN_EIK_LENGTH 32
#define FMDN_ROTATION_EXPONENT 10
#define FMDN_ROTATION_PERIOD (1UL << FMDN_ROTATION_EXPONENT)

/* Computes the EID for the given beacon time counter (seconds). Returns 1 on success. */
int fmdn_compute_eid(const uint8_t eik[FMDN_EIK_LENGTH], uint32_t time_counter, uint8_t eid[FMDN_EID_LENGTH]);

#endif
