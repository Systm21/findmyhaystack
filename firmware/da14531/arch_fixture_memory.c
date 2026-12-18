/*
 * Minimal scratch-memory helpers for compiler-generated operations in the
 * synthetic linker fixture. No allocator, hardware memory, or SDK runtime.
 * Volatile byte access prevents the compiler introducing recursive calls to
 * the helpers. AAPCS runtime entry signatures follow Arm RTABI32.
 */
#include <stddef.h>

void *memset(void *dest, int value, size_t count)
{
    volatile unsigned char *p = dest;
    for (size_t i = 0; i < count; ++i) p[i] = (unsigned char)value;
    return dest;
}

void *memcpy(void *dest, const void *src, size_t count)
{
    volatile unsigned char *d = dest;
    const volatile unsigned char *s = src;
    for (size_t i = 0; i < count; ++i) d[i] = s[i];
    return dest;
}

void __aeabi_memset(void *dest, size_t count, int value)
{
    (void)memset(dest, value, count);
}

void __aeabi_memset4(void *dest, size_t count, int value)
{
    __aeabi_memset(dest, count, value);
}

void __aeabi_memset8(void *dest, size_t count, int value)
{
    __aeabi_memset(dest, count, value);
}

void __aeabi_memclr(void *dest, size_t count)
{
    __aeabi_memset(dest, count, 0);
}

void __aeabi_memclr4(void *dest, size_t count)
{
    __aeabi_memclr(dest, count);
}

void __aeabi_memclr8(void *dest, size_t count)
{
    __aeabi_memclr(dest, count);
}

void __aeabi_memcpy(void *dest, const void *src, size_t count)
{
    (void)memcpy(dest, src, count);
}

void __aeabi_memcpy4(void *dest, const void *src, size_t count)
{
    __aeabi_memcpy(dest, src, count);
}

void __aeabi_memcpy8(void *dest, const void *src, size_t count)
{
    __aeabi_memcpy(dest, src, count);
}
