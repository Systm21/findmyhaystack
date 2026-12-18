# Stock B85 PM_Demo: isolated compile and link diagnostic

The previous PM compile-only check verifies the unchanged vendor C units and
sleep handler references. This gate additionally verifies the **original
stock** timer-suspend example links with its C/assembly startup and B85 SDK
archive. The stock `SUSPEND_32K_RC_WAKEUP` mode is non-radio; other vendor
example branches are not selected. No custom tracker or BLE code is built
and no image is extracted, kept or published.

## Reproducible recipe

Same external SDK revision `560fb334878028136150abfa3738a5af682349a7`, toolchain
image digest and exact compiler version as the preceding GPIO and PM gates.
See [PM_LAB_NOTES.md](PM_LAB_NOTES.md) and [LINKER_NOTES.md](LINKER_NOTES.md).
The host script reuses the PM-specific verification of revision, clean
tree, target metadata, original C/header hashes and suspend mode. It adds
exact startup, linker script and driver archive hashes. It derives a
sorted source list from Git-tracked files under the original target
directories (including the original startup assembly) and compares it
with the actual mounted file inventory before compilation.

In the existing CI workflow, after checking out the SDK and pulling the
pinned image, run the following in a single Bash step. The host writes
only temporary source-list and textual symbol/section reports:

```bash
set -euo pipefail
sources=$(mktemp)
report=$(mktemp)
trap 'rm -f "$sources" "$report"' EXIT
python3 firmware/telink/check_pm_link_inputs.py \
  --sdk-root external-tc-platform-sdk > "$sources"
docker run --rm -i --network none --cap-drop ALL \
  --security-opt no-new-privileges --read-only \
  --tmpfs /tmp:rw,exec,nosuid,nodev,size=512m \
  --mount "type=bind,source=$PWD/firmware/telink,target=/checks,readonly" \
  --mount "type=bind,source=$PWD/external-tc-platform-sdk,target=/sdk,readonly" \
  --env HOME=/tmp --entrypoint /bin/bash "$TC32_IMAGE" \
  /checks/build_pm_lab.sh < "$sources" | tee "$report"
python3 firmware/telink/check_link_report.py "$report"
```

The existing independent link report checker can validate PM as well as
GPIO: both targets use the identical flash startup mode and pinned linker
script. It must run on the PM report separately. The PM gate itself checks
TC32 relocatable/linked ELF architecture, zero flash entry, representative
sections, no unresolved symbols, and actual defined RC handler/sleep
symbols after linking. There is no firmware conversion, vendor post-build
hook, target execution, writable host binary mount or device operation.
The temporary ELF, objects and map are confined to the container tmpfs.

## What this establishes, and what it does not

If the gate passes, it establishes static compatibility of this exact
compiler candidate, SDK sources, boot layout, vendor driver archive and the
selected PM API. It does not show that the chip boots, enters suspend,
retains state, calibrates the RC clock accurately, or wakes reliably.
Static linker SRAM calculations do not establish peak stack usage,
physical capacity of a particular variant or runtime retention. The
vendor default LED and active waits remain unchanged; estimated battery
life cannot be inferred. No hardware current or timer readings follow
from linking. No network detection or radio behavior is tested.

The manufacturer source references and licensing caveats remain those in
PM_LAB_NOTES and LINKER_NOTES. The source and archive stay external. A
linked symbol is proof of link resolution only, not a runtime assertion.
