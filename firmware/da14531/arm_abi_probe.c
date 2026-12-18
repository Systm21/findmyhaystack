/* Compile-only architecture/ABI sanity probe. No SDK, MMIO or RF access. */
#include <limits.h>
#include <stddef.h>
#include <stdint.h>

#if !defined(__ARM_ARCH_6M__) || !defined(__thumb__) || !defined(__ARMEL__) || !defined(__ARM_EABI__)
#error "Expected little-endian ARMv6-M Thumb EABI"
#endif

#if defined(__ARM_PCS_VFP)
#error "Expected software floating-point calling convention"
#endif

_Static_assert(CHAR_BIT == 8, "Byte width");
_Static_assert(sizeof(void *) == 4, "Pointer width");
_Static_assert(sizeof(uint16_t) == 2, "Halfword width");
_Static_assert(sizeof(uint32_t) == 4, "Word width");
_Static_assert(sizeof(uint64_t) == 8, "Doubleword width");

struct da14531_abi_sample {
    uint8_t tag;
    uint32_t value;
};

_Static_assert(offsetof(struct da14531_abi_sample, value) == 4, "Natural alignment");
_Static_assert(sizeof(struct da14531_abi_sample) == 8, "Natural struct layout");

/* Force ordinary integer arithmetic and an indirect call into the object.
 * This is not a hardware driver, entry point or executable application. */
typedef uint32_t (*da14531_abi_fn)(uint32_t);

uint32_t da14531_abi_probe(da14531_abi_fn fn, const struct da14531_abi_sample *sample)
{
    uint32_t value = sample->value ^ (uint32_t)sample->tag;
    return fn(value);
}
