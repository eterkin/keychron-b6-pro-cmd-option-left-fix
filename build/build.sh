#!/usr/bin/env bash
# Rebuild only. Never mounts, detects, or writes to the keyboard.
set -euo pipefail
package_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
workspace="${1:?Usage: build.sh NEW_WORKSPACE_DIRECTORY KNOWN_GOOD_UF2}"
known_good="${2:?Supply the path to zmk_b6pro25_us_v1.00_2508221111.uf2}"
: "${ZEPHYR_SDK_INSTALL_DIR:?Set this to Zephyr SDK 0.15.2}"
for command_name in git west cmake ninja python3 cc dtc; do command -v "$command_name" >/dev/null; done
# Reject a missing or wrong stock image before fetching or compiling anything.
known_good="$(python3 - "$known_good" <<'CHECK'
from pathlib import Path
import hashlib, sys
p = Path(sys.argv[1]).resolve()
expected = "b13e5c82545de4247189c179955aae9dae58cf2a0d267ca82cdfdda27f1eb18a"
if not p.is_file() or hashlib.sha256(p.read_bytes()).hexdigest() != expected:
    raise SystemExit("Stock firmware missing or checksum mismatch; use the documented 076B image.")
print(p)
CHECK
)"
if [[ -e "$workspace" ]]; then
    echo "Refusing to reuse an existing workspace: $workspace" >&2
    exit 1
fi
mkdir -p "$workspace"
workspace="$(cd "$workspace" && pwd)"
git init -q "$workspace/zmk"
git -C "$workspace/zmk" remote add origin https://github.com/Keychron/zmk.git
git -C "$workspace/zmk" fetch --depth=1 origin c284513085c005edf5f9a52b28c8090cc6ed01d2
git -C "$workspace/zmk" checkout --detach FETCH_HEAD
cd "$workspace/zmk"
west init -l app
west update --narrow -o=--depth=1
# Check all active dependency revisions against the delivered build record.
python3 - "$package_dir/evidence/dependencies.json" <<'PY'
import json,subprocess,sys
for project in json.load(open(sys.argv[1])):
    actual=subprocess.check_output(['git','-C',project['path'],'rev-parse','HEAD'],text=True).strip()
    assert actual==project['revision'], f"Dependency moved: {project['name']}"
PY
git -C zephyr apply --check "$package_dir/keychron-required-zephyr.patch"
git -C zephyr apply "$package_dir/keychron-required-zephyr.patch"
git apply --check "$package_dir/source.patch"
git apply "$package_dir/source.patch"
for input_order in zephyr identity reverse; do
    python3 "$package_dir/tests/test_scanner.py" "$workspace/zmk" --order "$input_order"
done
cc -DCONFIG_SHIELD_KEYCHRON_B6_US_N=1 -I "$workspace/zmk/app/src" "$package_dir/tests/test_version.c" -o "$workspace/version-test"
"$workspace/version-test"
export ZEPHYR_TOOLCHAIN_VARIANT=zephyr
west build -s app -b keychron -d "$workspace/build" -- -DSHIELD=keychron_b6_usn
python3 "$package_dir/tests/verify_image.py" "$known_good" "$workspace/build/zephyr" > "$workspace/image-verification.json"
cp "$workspace/build/zephyr/zmk.uf2" "$workspace/b6pro25_pid076b_v1.0.91_cmdleft2.uf2"
echo "Verified application image: $workspace/b6pro25_pid076b_v1.0.91_cmdleft2.uf2"
