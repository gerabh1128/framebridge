# FrameBridge 0.3.9+fbterm.18: release-source record

Released 25 November 2026. The exact corresponding-source archive was frozen, built and tested before this repository synchronization. The imported source commit is `6229e11dcee37f9e0981b8fbb53981f851736707` (tree `e2b3566a222b738cf854b0eba691ac7bec5be4a5`); all 1,497 archived file hashes were verified against its Git blobs. This is a source import, not a claim that the entire Git tree is identical to the source tarball. Earlier history and website-only files are retained.

- Signed portable Linux amd64 DEB: 75,233,872 bytes, SHA-256 `8d462384089417c1435074828ad29a536bac77a6824ea076b5bdfc184aae6ec4`.
- Corresponding-source tarball: SHA-256 `a2efa42ccc0d7523514e5e1b3b449c305265089eae5be688e9575b2995b0abcf`.
- Public archive signing fingerprint: `69D0E9D83699F96AB986B06F3C24F85D892A517E`.
- [Signed downloads](https://framebridge.betancourt.one/downloads/fbterm18/SHA256SUMS) and [signature](https://framebridge.betancourt.one/downloads/fbterm18/SHA256SUMS.asc).
- [Permanent signed APT origin](https://framebridge.betancourt.one/debian/stable/) (stable/main, amd64).
- Exact package acceptance: 140 focused tests passed, one skipped; 11 guide tests passed. Native Mint 22.3 X11: real GTK informational menu, verified output, no new execution from inspection, preserved job history, automatic viewer reopening and minimization. The exact release was also installed and checked on a Debian 13 system. No fresh equivalent Ubuntu graphical certification is claimed.

The viewer is informational: job details, recorded duration, verified output and copy ID. Existing receipts and internal execution safeguards are retained. No review automation or automatic retry is introduced. Follow the cold-maintenance guide for upgrades.

Later catalog/documentation commits are not part of the already signed source archive. Historical releases remain immutable.

## Native package addendum — 29 November 2026

The same frozen release-source commit supplies three optional native amd64 DEBs. They are separately signed direct-download variants, not replacements for the universal DEB or the stable APT package. The existing tag and the portable source archive are unchanged.

| Profile | Bytes | SHA-256 |
| --- | ---: | --- |
| Debian 13 / system Python 3.13 | 13,493,204 | `a990dd43ba874b5da1880aa38f113a4dc5888f0392fa8aa08fb150e20db299e1` |
| Ubuntu 24.04 / system Python 3.12 | 13,495,084 | `d4789e52a4918d0a1098fe9c1195ac4c6548e035b91ea8da80aea0988bce1a82` |
| Linux Mint 22.x / system Python 3.12 | 13,495,036 | `eac5ba0b15cf7150a84545264f8dbb1a34328cf8008dc7a563a631441a39ec4f` |

The native corresponding-source archive is `FrameBridge-0.3.9+fbterm.18-native-source.tar.gz` (27,849,057 bytes, SHA-256 `c0ecd1d1f530231103e16fb95770d654254b8e4f53fb55e36f2f893e7ba857e7`). Its manifest is `FrameBridge-0.3.9+fbterm.18-native-source-manifest.json` (SHA-256 `75bd105664901ee56d1438cbe908ae39fa035ea4332d60c0d7cae0149f108d1a`). To build offline, copy these verified bytes to the original names `FrameBridge-0.3.9+fbterm.18-source.tar.gz` and `SOURCE-ARCHIVE-MANIFEST.json` in a new directory. Do not replace the portable corresponding-source files. Both ABIs (cp312 and cp313) are included in the native source archive.

The three DEBs, native source, source manifest and `SHA256SUMS-native` have valid detached signatures under the established archive signing identity. [Native download guide](https://framebridge.betancourt.one/download/#native-packages) · [Native checksums](https://framebridge.betancourt.one/downloads/fbterm18/SHA256SUMS-native) · [Signature](https://framebridge.betancourt.one/downloads/fbterm18/SHA256SUMS-native.asc) · [Native release metadata](https://framebridge.betancourt.one/assets/native-release.json).

Exact native package validation: cold upgrade/install, reboot, busy replacement refusal, cold reinstall, signed .15 downgrade, controlled unpack/configure recovery and local FBTERM receipts passed in Debian 13, Ubuntu 24.04 and Mint 22.3 test VMs. Mint X11 passed the informational GTK widget menu test. Debian and Ubuntu graphical certification and external ChatGPT connection were not repeated. The universal and native variants share one package identity; do not publish the native variants in the stable portable APT index.
