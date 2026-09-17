# Build, verify and recover

Target: Keychron B6 Pro 2025 ANSI, USB `3434:076B`, board `keychron`, shield `keychron_b6_usn`. The build script creates files only; it never mounts or writes to a keyboard.

## Rebuild

The original build used Python 3.11.14, west 1.2.0, CMake 3.27.9, Ninja 1.11.1.1 and Zephyr SDK 0.15.2 for macOS ARM64, with GCC 12.1.0. Also install a host C compiler and the device-tree compiler (`dtc`). Other host platforms have not been validated for these instructions.

1. Install the [Zephyr SDK 0.15.2](https://github.com/zephyrproject-rtos/sdk-ng/releases/tag/v0.15.2) and its ARM Zephyr toolchain. Original SDK archive hashes are in [build-manifest.json](../build/evidence/build-manifest.json).
2. From the repository root, create an isolated Python environment and install the recorded requirements:

   ```sh
   python3.11 -m venv .venv
   . .venv/bin/activate
   python -m pip install -r build/evidence/python-requirements.txt
   export ZEPHYR_SDK_INSTALL_DIR=/path/to/zephyr-sdk-0.15.2
   ```

3. Download the stock image using the commands below, then build into a new directory:

   ```sh
   bash build/build.sh work/rebuild work/zmk_b6pro25_us_v1.00_2508221111.uf2
   ```

The script fetches Keychron commit `c284513085c005edf5f9a52b28c8090cc6ed01d2`, checks the dependency commits against [dependencies.json](../build/evidence/dependencies.json), applies the vendor and custom patches, runs scanner and version tests, compiles the firmware, and verifies the resulting UF2 against its ELF/BIN and configuration. It refuses an existing workspace or an incorrect stock-image checksum.

Output: `work/rebuild/b6pro25_pid076b_v1.0.91_cmdleft2.uf2` and `work/rebuild/image-verification.json`. Build paths and metadata may affect hashes; bit-for-bit reproduction of the included firmware is not promised. The root `SHA256SUMS` identifies the supplied, hardware-tested image, not arbitrary rebuilds.

## Optional download check

For the firmware downloaded to Downloads, run:

```sh
cd ~/Downloads
printf '%s\n' '9528a1c6ffcc1249659ddeec6ffa4d24e80b83cc625f47f1111007c0335ad2da  b6pro25_pid076b_v1.0.91_cmdleft2.uf2' | shasum -a 256 -c -
```

For a source checkout, run `shasum -a 256 -c SHA256SUMS` from its root instead.

## Recovery

To undo the custom firmware, install Keychron's stock B6 Pro 2025 ANSI PID 076B image, version 1.0.0. It is distinct from the 1.0.1 source base used for the custom build.

For recovery through Finder, follow the [README instructions](../README.md#how-to-restore-keychron-stock-firmware). To download the same image for a rebuild or an optional checksum check, run from the repository root:

```sh
mkdir -p work
curl --fail --location \
  'https://cdn.shopify.com/s/files/1/0059/0630/1017/files/zmk_b6pro25_us_v1.00_2508221111.uf2?v=1770258816' \
  --output work/zmk_b6pro25_us_v1.00_2508221111.uf2
```

Optionally verify the download before restoring:

```sh
printf '%s\n' 'b13e5c82545de4247189c179955aae9dae58cf2a0d267ca82cdfdda27f1eb18a  work/zmk_b6pro25_us_v1.00_2508221111.uf2' | shasum -a 256 -c -
```

If the download fails, or an optional checksum check reports a mismatch, stop and consult [Keychron's firmware page](https://www.keychron.com/blogs/archived/how-to-use-the-launcher-web-app-or-manually-flash-firmware-for-your-b-pro-series-keyboard). Its multiple B6 Pro variants are not interchangeable.

Set the keyboard switches to Win and Cable and connect USB. Hold Fn + the minus key (`-`) for three seconds. The indicator flashes blue and the `NRF52BOOT` firmware-update drive appears in Finder. Wait for this drive. In Finder, open the repository's `work` folder and drag `zmk_b6pro25_us_v1.00_2508221111.uf2` onto `NRF52BOOT`.

Wait for copying/restart, power-cycle if needed, and restore Mac mode. If the bootloader cannot be reached, stop and seek model-specific recovery guidance; these instructions assume a working UF2 bootloader.

The `CURRENT.UF2` snapshot saved during installation includes saved settings and
has not been validated as a restore image. Keep snapshots private and
use the stock image above for the documented restore procedure.

## What the patch changes

The left Command, left Option, Left Arrow and Page Down positions form a diode-less matrix rectangle. The scanner cannot reliably distinguish the ambiguous corners from their electrical readings. The workaround builds on Keychron's existing modifier recognition and prefers Left Arrow only in Mac mode, after both left modifiers are recognized, with no other matrix keys sensed. The corresponding Page Down chord may therefore produce Left Arrow too.

The row bits in raw scan masks follow the sorted GPIO input list, not the original devicetree row numbers. Zephyr's equal-port sort produces input order `[1,2,3,4,5,6,7,0]` on this target. The patch derives its expected row mask from the actual input list rather than assuming the original order. Other ghost combinations retain the existing protection. The implementation does not change the keymap, wiring, debounce timings or global sorter.

Four custom changes are in [source.patch](../build/source.patch):

- A board-specific scanner guard, including a compile-time `3434:076B` assertion.
- A `Kconfig.shield` include for the nested 2025 ANSI shield.
- Application/USB identifiers for `v1.0.91-cmdleft2` / `1.91`.
- The matching Bluetooth firmware revision string.

[keychron-required-zephyr.patch](../build/keychron-required-zephyr.patch) is Keychron's unchanged prerequisite patch for USB, radio interrupts and battery reporting. The upstream 2.4 GHz library is unmodified. See [component notices](../NOTICE.md).

## Run host tests separately

After the build script has prepared `work/rebuild/zmk`:

```sh
for order in zephyr identity reverse; do
  python3 build/tests/test_scanner.py work/rebuild/zmk --order "$order"
done
cc -DCONFIG_SHIELD_KEYCHRON_B6_US_N=1 -I work/rebuild/zmk/app/src \
  build/tests/test_version.c -o work/version-test
work/version-test
python3 build/tests/verify_image.py \
  work/zmk_b6pro25_us_v1.00_2508221111.uf2 work/rebuild/build/zephyr
```

Scanner tests compile extracted real scanner/debounce code and the real Zephyr sorter with simulated GPIO and scheduling. They are host simulations, not hardware or RF validation. The image verifier checks UF2 structure, addresses, family ID, ELF/BIN payload agreement, configuration, and version markers. It does not flash or read back the device.
