#include <string.h>
#include "fmdn_eid.h"
#include "aes.h"
#include "uECC.h"
#include "uECC_vli.h"

#if !defined(AES256) || AES256 != 1
#error "fmdn_eid.c needs tiny-AES-c built with AES256=1"
#endif

#if !uECC_ENABLE_VLI_API
#error "fmdn_eid.c needs micro-ecc built with uECC_ENABLE_VLI_API=1"
#endif

/* The order n of SECP160R1 has 161 bits (21 bytes) */
#define N_WORDS ((21 + uECC_WORD_SIZE - 1) / uECC_WORD_SIZE)

int fmdn_compute_eid(const uint8_t eik[FMDN_EIK_LENGTH], uint32_t time_counter, uint8_t eid[FMDN_EID_LENGTH])
{
    uint8_t block[32];
    struct AES_ctx ctx;
    uint32_t ts = time_counter & ~(FMDN_ROTATION_PERIOD - 1);
    uECC_Curve curve = uECC_secp160r1();
    unsigned n_words = uECC_curve_num_n_words(curve);
    unsigned n_bytes = uECC_curve_num_n_bytes(curve); /* 21 for secp160r1 */
    uECC_word_t product[2 * N_WORDS]; /* >= 42 bytes, holds the 32 byte r' */
    uECC_word_t r[N_WORDS];
    uint8_t private_key[24];
    uint8_t public_key[40];
    int ok;

    /* r' = AES-256-ECB over the 32 byte structure (two blocks) */
    memset(block, 0xFF, 11);
    block[11] = FMDN_ROTATION_EXPONENT;
    block[12] = (uint8_t)(ts >> 24);
    block[13] = (uint8_t)(ts >> 16);
    block[14] = (uint8_t)(ts >> 8);
    block[15] = (uint8_t)ts;
    memset(&block[16], 0x00, 11);
    block[27] = FMDN_ROTATION_EXPONENT;
    memcpy(&block[28], &block[12], 4);

    AES_init_ctx(&ctx, eik);
    AES_ECB_encrypt(&ctx, &block[0]);
    AES_ECB_encrypt(&ctx, &block[16]);
    memset(&ctx, 0, sizeof(ctx));

    /* r = r' mod n; r' (256 bit) fits into the 2 * n_words product buffer */
    memset(product, 0, sizeof(product));
    uECC_vli_bytesToNative(product, block, 32);
    uECC_vli_mmod(r, product, uECC_curve_n(curve), (wordcount_t)n_words);

    /* EID = x coordinate of r * G */
    uECC_vli_nativeToBytes(private_key, (int)n_bytes, r);
    ok = uECC_compute_public_key(private_key, public_key, curve);
    memset(private_key, 0, sizeof(private_key));
    memset(block, 0, sizeof(block));
    if (!ok)
    {
        return 0;
    }
    memcpy(eid, public_key, FMDN_EID_LENGTH);
    return 1;
}
