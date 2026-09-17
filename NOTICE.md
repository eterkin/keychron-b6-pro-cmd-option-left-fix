# License and third-party components

The source changes, build scripts and tests in this project use the MIT license in [LICENSE](LICENSE). Retain existing ZMK and other upstream copyright notices when distributing their code.

The compiled firmware contains third-party components; the project's MIT license does not relicense those components:

| Component | Source and licensing information |
| --- | --- |
| Keychron's ZMK fork | [Pinned source](https://github.com/Keychron/zmk/tree/c284513085c005edf5f9a52b28c8090cc6ed01d2), [MIT license](https://github.com/Keychron/zmk/blob/c284513085c005edf5f9a52b28c8090cc6ed01d2/LICENSE) |
| Zephyr and vendor modifications | [Pinned Zephyr source](https://github.com/zmkfirmware/zephyr/tree/1ae0eb5ce8adafcec993e6fb8f4eeb6f818a7772); see [Apache-2.0](LICENSES/Apache-2.0.txt) and individual file notices. The vendor patch retains its original attribution. |
| Hardware support and other dependencies | Exact upstream repositories and revisions are in [dependencies.json](build/evidence/dependencies.json). Their own licenses apply. |
| Keychron 2.4 GHz radio library | `app/src/24G/lib_nrf_esb_24G.a`, unchanged from the pinned Keychron source. The upstream README describes this functionality as proprietary; a separate redistribution license for this binary was not identified in the inspected directory. No additional rights to this library are granted here. |

Keychron's stock recovery firmware is downloaded directly from Keychron and is not included in this repository. This is an independent community project, not an official Keychron firmware release or endorsement.
