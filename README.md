# Keychron B6 Pro: fix Command + Option + Left Arrow

This unofficial firmware fixes Command + Option + Left Arrow not working on the Keychron B6 Pro 2025 ANSI in Mac mode. It changes how the keyboard handles this key combination; no macOS key remapping is needed.

The shortcut is confirmed and working great on my own keyboard.

## Check compatibility

This firmware supports the B6 Pro 2025 ANSI (B6P-K1), USB ID `3434:076B`. Other B6 Pro revisions, ISO/JIS layouts and B1 Pro keyboards are unsupported.

The B6 Pro name covers several hardware revisions. To verify yours matches, connect it by USB, set the connection switch to Cable, and run this in macOS Terminal to display its USB identifiers:

```sh
system_profiler SPUSBDataType SPUSBHostDataType 2>/dev/null | grep -A 5 -i 'Keychron B6'
```

The output must show Vendor ID `0x3434` and Product ID `0x076b`. If either differs or no keyboard appears, check the model and connection before continuing.

Before installing, consider one tradeoff: if you use left Command + left Option + Page Down, it can send Left Arrow instead. The keyboard hardware cannot reliably tell these two combinations apart, so this fix gives Left Arrow priority.

## Install

Use Finder to save the current firmware snapshot and install the update:

1. Download the [firmware file](firmware/b6pro25_pid076b_v1.0.91_cmdleft2.uf2?raw=true). If GitHub shows a file page, click Download raw file. [Checksum verification is optional](docs/BUILD.md#optional-download-check).
2. To enter flashing mode, set the keyboard switches to Win and Cable, connect USB, then hold Fn + the minus key (`-`) for three seconds. A blue light flashes and a drive named `NRF52BOOT` appears in Finder.
3. Open `NRF52BOOT` and copy `CURRENT.UF2` into a folder on your Mac, such as Documents/Keychron backup. Keep this snapshot private because it contains saved settings. To undo the update, follow the recovery procedure below to restore Keychron stock firmware.
4. Drag the downloaded `b6pro25_pid076b_v1.0.91_cmdleft2.uf2` into `NRF52BOOT`. This starts the firmware update.
5. Wait for copying and automatic restart; the drive may disappear automatically. Power-cycle once if typing does not resume, then switch back to Mac. To test the shortcut, hold left Command and left Option, then press Left Arrow without holding any other keys. To confirm the installed version, rerun the USB check above and look for Version `1.91`.

## How To Restore Keychron stock firmware

To undo this fix, install [Keychron's stock v1.0.0 firmware][stock]. This restores the manufacturer's firmware, which may differ from the version previously on your keyboard.

Download that file, repeat install step 2 to enter flashing mode, then drag `zmk_b6pro25_us_v1.00_2508221111.uf2` into `NRF52BOOT`. Wait for restart and return the switch to Mac. [Recovery details](docs/BUILD.md#recovery).

## Firmware changes

Based on Keychron ZMK 1.0.1. All paths below are relative to `app/`; the four-file [source patch](build/source.patch) contains the complete changes.

In `module/drivers/kscan/kscan_gpio_matrix.c`, `b6_usn_option_cmd_left_check()` constrains Keychron's existing `fix_option_cmd_left` exception. Left Command `(3,10)`, left Option `(6,17)`, Left Arrow `(3,17)` and Page Down `(6,10)` form an electrically ambiguous rectangle in the diode-less 8×18 COL2ROW matrix.

Raw row-mask bits index the GPIO list after `kscan_gpio_list_sort_by_port()`, not devicetree row numbers. Zephyr's unstable sort produces `[1,2,3,4,5,6,7,0]`: rows 3 and 6 occupy bits 2 and 5 (`0x24`, not `0x48`). The helper derives the mask dynamically through `data->inputs.gpios[input].index`, so it works across input orderings.

`fix_caps_alt_del_check()` now receives `dev` and permits the Left Arrow exception only after both left modifiers are recognized, in Mac mode, with the exact rectangle sensed and every other column clear. Compile-time shield/USB guards and runtime geometry checks restrict it to this target. Keymaps, debounce and the global sorter are unchanged.

The remaining changes handle shield discovery and version identification:

- `boards/shields/keychron/Kconfig.shield`: exposes the nested ANSI shield to Zephyr 3.2.
- `src/version.h` and `boards/shields/keychron/b6n/us/keychron_b6_usn.conf`: identify application/Bluetooth firmware as `v1.0.91-cmdleft2`; runtime USB version is `1.91`.

945 host-test scenarios pass. The UF2 writes only application firmware, preserving bootloader and saved settings. This remains a targeted workaround, with the Page Down tradeoff above.

[Build and diagnosis](docs/BUILD.md) | [Source patch](build/source.patch) | [Validation](build/evidence/validation.md) | [Licensing](NOTICE.md)

[stock]: https://cdn.shopify.com/s/files/1/0059/0630/1017/files/zmk_b6pro25_us_v1.00_2508221111.uf2?v=1770258816
