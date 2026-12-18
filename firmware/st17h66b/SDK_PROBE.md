# ST17H66 SDK header compatibility check

Status: **community SDK declaration check only**. Not a supported ST17H66B
build target. No OSAL runtime integration, radio, link, firmware artifact, or
hardware flashing is implemented by this probe.

## Pinned inputs and provenance

The third-party mirror [biemster/ST17H66_SDK](https://github.com/biemster/ST17H66_SDK/tree/019b881e43da6730ea24977fd6c8a20532f36763)
describes the content as an unmodified SDK. GitHub repository metadata reports
no repository-level license. Provenance, licensing, official compiler support,
and exact B package/ROM compatibility remain unverified. This check is not
permission to redistribute or deploy the SDK. No SDK files are bundled here.

Only the following four header blobs are required and pinned by the verifier:

| SDK header | Git blob SHA-1 |
|---|---|
| `components/inc/types.h` | `4836eb5b780462a412bb71d0a15d445c275cf2eb` |
| `components/osal/include/OSAL_Timers.h` | `1b20b130201730b0b80e20db30e25350809f190f` |
| `components/osal/include/OSAL_PwrMgr.h` | `18d08f17261b862230f62eaf336b3a5c950f505b` |
| `components/osal/include/comdef.h` | `c5c0c372d57df3a9c32759a7317607d3c40b11d5` |

Relevant evidence: the timer header declares a millisecond system clock plus
start/stop/query timer functions. The task power manager has task-state votes and
different always-on/battery modes. The SDK aliases `uint32` to an unsigned
long rather than an explicitly fixed-width standard type, which is why the
probe rejects a 64-bit host ABI. The probe checks the type declarations without
calling the functions. Actual timer wrap semantics, timeout and event
behavior, scheduler task limits, accurate wakeup, and sleep preservation remain
runtime questions. Do not infer these from matching declaration signatures.
The ADC and HAL power/register APIs are deliberately outside this probe.

## Running

Requirements: Python 3.9+ and a C11 compiler.

Independent verifier self-tests (no SDK required), from repository root:

```sh
python3 -B -m unittest discover -s firmware/st17h66b -p 'test_verify_sdk_headers.py' -v
```

With a lawfully obtained SDK root containing the exact pinned file bytes:

```sh
python3 -B firmware/st17h66b/verify_sdk_headers.py /absolute/path/to/sdk
```

The default command invokes `arm-none-eabi-gcc` for a Cortex-M0 Thumb
syntax-only check. To use a different installation location, add
`--cc /path/to/arm-none-eabi-gcc`. This is a proposed declaration test compiler,
not a verified vendor-supported toolchain. For a separate, explicitly labelled
host fallback with GCC:

```sh
python3 -B firmware/st17h66b/verify_sdk_headers.py /absolute/path/to/sdk --host-32
```

The verifier performs raw Git blob hash comparisons and rejects changed or
missing headers. Avoid tools that transcode or normalize header bytes: the
pinned comdef header contains a non-UTF-8 byte in a comment. A matching file
hash checks the specific inputs, not the SDK's full repository revision or
license. Do not run any SDK-supplied scripts.

## Test status

2026-12-18: all six self-tests passed. Four header bytes were obtained for a
temporary local syntax-only test, checked against their pinned Git blob hashes,
and tested with GCC using `-m32 -ffreestanding -fsyntax-only`. The host ILP32
probe passed. The Cortex-M0 compiler is unavailable in the test environment;
the ARM syntax-only test and any firmware/hardware validation are outstanding.

CI may run the SDK-free self-tests automatically. Keep actual SDK probes manual
and only use privately supplied, authorized SDK headers until redistribution
terms are established. Do not treat either kind of check as proof of B support.
