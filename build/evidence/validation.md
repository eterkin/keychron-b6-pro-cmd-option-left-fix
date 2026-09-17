# Validation: v1.0.91-cmdleft2

## Hardware evidence

Left Command + left Option + Left Arrow was reported working on one B6 Pro 2025 ANSI (`3434:076B`) running this firmware. No new hardware test or flash was performed during repository preparation. Complete Bluetooth, 2.4 GHz, battery and operating-mode testing is not recorded.

## Host checks repeated September 16, 2026

Both patches apply to their pinned upstream sources. The resulting four modified source files exactly match the source archive used for the working image.

| Input ordering | Scenarios | Scan/debounce cycles | Result |
| --- | ---: | ---: | --- |
| Actual Zephyr sort: `1 2 3 4 5 6 7 0` | 315 | 21,684 | Pass |
| Original order | 315 | 21,684 | Pass |
| Reversed order | 315 | 21,684 | Pass |
| Total | 945 | 65,052 | Pass |

Tests exercise actual scanner/debounce code with simulated GPIO, the actual Zephyr sorter and undefined-behavior sanitization. They cover individual positions, modifier orders, release orders, Page Down substitution, other arrow chords, extra keys, Windows mode, contact bounce and ambiguous startup. No stuck keys were observed in these simulations. The earlier incorrect fixed-row-mask implementation fails under actual Zephyr ordering, as expected.

The version test passes for application `v1.0.91-cmdleft2`, launcher `0x01005b`, and runtime USB `bcdDevice` `0x0191` (displayed as `1.91`).

## Included firmware

The supplied UF2 is unchanged from the hardware-tested image. Its SHA-256 is recorded in the root [SHA256SUMS](../../SHA256SUMS). The [image verifier](../tests/verify_image.py) was rerun against the original ELF, BIN, configuration and known-good stock image; its result is [image-verification.json](image-verification.json).

- 868 UF2 blocks, family ID `0xADA52840`, target `3434:076B`.
- Programmed interval: `[0x1000,0x37400)` within the application partition.
- No image payload targets MBR, saved settings, bootloader or UICR.
- Binary payload agrees with the original ELF/BIN; USB, BLE, 2.4 GHz and battery configuration checks pass.

Static USB descriptor records in the JSON contain a template value (`0x0302`). Firmware assigns the displayed USB version at runtime; the separate version test establishes `0x0191`.

A full cross-compilation was not repeated during repository preparation. The [build manifest](build-manifest.json) describes the original build. None of these checks constitutes a device flash readback, exhaustive hardware validation, or a guarantee against firmware failures.
