#!/usr/bin/env python3
"""Check symbol evidence from a disposable B85 vendor GPIO ELF, not a binary."""
import argparse
import json
from pathlib import Path
import re

BASE = 0x840000
END = 0x848000
STACK_MARGIN = 600
REQUIRED = {
    "__start", "__LOAD_FLASH", "__LOAD_RAM", "__LOAD_DUT", "__SRAM_SIZE",
    "_ramcode_size_align_256_", "_rstored_", "_retention_data_start_",
    "_retention_data_end_", "_start_data_", "_end_data_", "_start_bss_",
    "_end_bss_", "_bin_size_", "_retention_use_size_div_16_",
}


def parse_report(lines):
    state = "before"
    values = {}
    for raw in lines:
        line = raw.strip()
        if line == "FMH_B85_SYMBOLS_BEGIN":
            if state != "before":
                raise ValueError("Duplicate or nested symbol report")
            state = "inside"
        elif line == "FMH_B85_SYMBOLS_END":
            if state != "inside":
                raise ValueError("Unexpected report end")
            state = "after"
        elif state == "inside":
            match = re.fullmatch(r"([0-9a-fA-F]+)\s+([A-Za-z])\s+(\S+)", line)
            if match and match[3] in REQUIRED:
                name = match[3]
                if name in values:
                    raise ValueError(f"Duplicate symbol {name}")
                value = int(match[1], 16)
                if value > 0xFFFFFFFF or match[2] == "U":
                    raise ValueError(f"Invalid symbol {name}")
                values[name] = value
    if state != "after" or values.keys() != REQUIRED:
        raise ValueError(f"Incomplete symbol report; missing {sorted(REQUIRED-values.keys())}")
    return values


def validate(v):
    if (v["__LOAD_FLASH"], v["__LOAD_RAM"], v["__LOAD_DUT"]) != (1, 0, 0):
        raise ValueError("Expected vendor flash startup mode")
    if v["__SRAM_SIZE"] != END:
        raise ValueError("Unexpected SDK-selected SRAM end")
    ramcode = v["_ramcode_size_align_256_"]
    if not 0 < ramcode < END-BASE or ramcode % 256:
        raise ValueError("Invalid aligned RAM code size")
    if not 0 <= v["__start"] < ramcode <= v["_rstored_"] <= v["_bin_size_"]:
        raise ValueError("Invalid entry/code/load image ordering")
    ret_start, ret_end = v["_retention_data_start_"], v["_retention_data_end_"]
    data_start, data_end = v["_start_data_"], v["_end_data_"]
    bss_start, bss_end = v["_start_bss_"], v["_end_bss_"]
    if ret_start != BASE + 0x900 + ramcode:
        raise ValueError("Unexpected cache/retention placement")
    if not BASE <= ret_start <= ret_end <= data_start <= data_end <= bss_start <= bss_end < END - STACK_MARGIN:
        raise ValueError("RAM layout or vendor stack margin violated")
    if any(n % 4 for n in (ret_start, ret_end, data_start, data_end)) or bss_start % 16:
        raise ValueError("Linker alignment violated")
    retention_units = v["_retention_use_size_div_16_"]
    if retention_units != (ret_end - BASE + 15)//16 or retention_units >= 2048:
        raise ValueError("Vendor retention assertion violated")
    return {
        "sdk_sram_window_bytes": END-BASE,
        "ramcode_and_vectors_aligned_bytes": ramcode,
        "retention_span_from_sram_base_bytes": ret_end-BASE,
        "linked_ram_span_through_bss_bytes": bss_end-BASE,
        "unallocated_span_after_bss_bytes": END-bss_end,
        "vendor_stack_margin_bytes": STACK_MARGIN,
        "vendor_bin_size_symbol_bytes": v["_bin_size_"],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    args = parser.parse_args()
    with args.report.open(encoding="utf-8") as lines:
        values = parse_report(lines)
    print(json.dumps(validate(values), indent=2))
    print("PASS vendor-symbol layout; no physical memory, flash capacity or runtime claim.")


if __name__ == "__main__":
    main()
