#!/usr/bin/env bash
set -euo pipefail
package_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
workspace="${1:?Usage: build.sh NEW_WORKSPACE_DIRECTORY}"
: "${ZEPHYR_SDK_INSTALL_DIR:?Set this to Zephyr SDK 0.15.2}"
for command_name in git west cmake ninja python3 cc dtc; do command -v "$command_name" >/dev/null; done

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
cp "$workspace/build/zephyr/zmk.uf2" "$workspace/b6pro25_pid076b_v1.0.91_cmdleft2.uf2"
echo "Built application image: $workspace/b6pro25_pid076b_v1.0.91_cmdleft2.uf2"
