# FrameBridge 0.3.9+fbterm.19 — signed portable source and package record

Public stable release: 2026-12-08. One universal amd64 package; native .18 remains a distinct optional release.

[GitHub release](https://github.com/gerabh1128/framebridge/releases/tag/v0.3.9%2Bfbterm.19) · [Official installation](https://framebridge.betancourt.one/download/) · [Native .18 source record](RELEASE-SOURCE-0.3.9+fbterm.18.md)

The official release signing fingerprint is 69D0E9D83699F96AB986B06F3C24F85D892A517E. Verify the current SHA256SUMS and its signature; the signed source manifest records the source archive identity and the two historical dependency archives. The retained runtime source inventory and separate dependency signatures are listed in the official catalog.

| Asset | Size (bytes) | SHA-256 |
|---|---:|---|
| [FrameBridge-.19.patch](https://github.com/gerabh1128/framebridge/releases/download/v0.3.9%2Bfbterm.19/FrameBridge-.19.patch) | 241377 | 908778c0c964fa320f83cb1471c8f983bade253a05fa2e1f20547648dfb4c64f |
| [FrameBridge-0.3.9+fbterm.19-linux-amd64-cp313.deb](https://github.com/gerabh1128/framebridge/releases/download/v0.3.9%2Bfbterm.19/FrameBridge-0.3.9%2Bfbterm.19-linux-amd64-cp313.deb) | 75288816 | 90fe068241e00edc8fef7541bf43f7121741b22130167627aa3e62272106cea5 |
| [FrameBridge-0.3.9+fbterm.19-linux-amd64-cp313.deb.sig](https://github.com/gerabh1128/framebridge/releases/download/v0.3.9%2Bfbterm.19/FrameBridge-0.3.9%2Bfbterm.19-linux-amd64-cp313.deb.sig) | 119 | 2ee651b3be42c65c9cdf7d7ceafe598ed4fc737f42c36697e48be59665a52088 |
| [FrameBridge-0.3.9+fbterm.19-source.tar.gz](https://github.com/gerabh1128/framebridge/releases/download/v0.3.9%2Bfbterm.19/FrameBridge-0.3.9%2Bfbterm.19-source.tar.gz) | 18874507 | c9622e6add810df0d9ccf7ee23fdedf96b4f5f1735c791a8314852f337890781 |
| [FrameBridge-0.3.9+fbterm.19-source.tar.gz.sig](https://github.com/gerabh1128/framebridge/releases/download/v0.3.9%2Bfbterm.19/FrameBridge-0.3.9%2Bfbterm.19-source.tar.gz.sig) | 119 | 3bea38fcb11f54c230cac8e774b76114ff06738b2e54305e03d9800b2b854779 |
| [SHA256SUMS](https://github.com/gerabh1128/framebridge/releases/download/v0.3.9%2Bfbterm.19/SHA256SUMS) | 488 | 45ebd249463d8994ba9d311bf3103e82c0d37540f998c12bb83e9edbf4848dd3 |
| [SHA256SUMS.sig](https://github.com/gerabh1128/framebridge/releases/download/v0.3.9%2Bfbterm.19/SHA256SUMS.sig) | 118 | cd7bd15725d57b1d7bade9345341a03ccfcba904555cf38f29a5b3833331e4f9 |
| [SOURCE-ARCHIVE-MANIFEST.json](https://github.com/gerabh1128/framebridge/releases/download/v0.3.9%2Bfbterm.19/SOURCE-ARCHIVE-MANIFEST.json) | 300876 | 96612e40c51fb10937696ca8e8fce3b5a187ab4b42bc700a9d6802da78839c19 |
| [VALIDACION.txt](https://github.com/gerabh1128/framebridge/releases/download/v0.3.9%2Bfbterm.19/VALIDACION.txt) | 660 | 7fdd6513633cec0d45c733a78f7b918aedfc7da4ac2a74724e400da8fcfe0689 |

For the offline builder use the matching .19 archive with SOURCE-ARCHIVE-MANIFEST.json; do not substitute a native .18 archive. See the signed VALIDACION.txt for candidate-era test evidence: byte-identical clean source rebuild, 107 tests, Debian 13 upgrade and rollback; no new Ubuntu or Mint lifecycle certification. The candidate report predates signing and publication.
