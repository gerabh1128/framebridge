# FrameBridge 0.3.9+fbterm.18 portable corresponding source

One amd64 binary with a pinned private CPython runtime for Debian 13, Ubuntu 24.04 and Mint 22.x. Source assembly alone does not certify installation, signature or publication.

Retain the separate runtime source bundle, the two pinned upstream runtime binary inputs, the historical dependency source assets and this archive's matching manifest. See source/docs/APT-BOOTSTRAP-CANDIDATE.md and source/packaging/portable-release-inputs.json.

Build offline with:

    python3 source/packaging/build_expanded.py --target debian13-amd64-py313 --public-release --source-manifest ../SOURCE-ARCHIVE-MANIFEST.json --privacy-policy /path/outside/repository/private-identifiers.json --bundled-runtime /path/install.tar.gz /path/full.tar.zst --apt-bootstrap-mode stable --apt-bootstrap-key source/packaging/portable-archive-keyring.gpg --runtime-source-bundle /path/FrameBridge-CPython-3.13.18-20261110-runtime-sources.tar

The builder never signs, publishes or starts services. Original FrameBridge code is GPLv3-only. Third-party license notices and source availability are retained. See LICENSE and LICENSING.md.

## Optional native corresponding source — distribution addendum

The portable source described above remains unchanged. For the signed native DEBs, download [the distinct native source archive and manifest](https://framebridge.betancourt.one/download/#native-packages). The native package's embedded notice uses the original offline-builder name FrameBridge-0.3.9+fbterm.18-source.tar.gz with SHA-256 c0ecd1d1f530231103e16fb95770d654254b8e4f53fb55e36f2f893e7ba857e7. That digest identifies the public file FrameBridge-0.3.9+fbterm.18-native-source.tar.gz, not the portable archive.

Verify SHA256SUMS-native, its signature and the individual detached signatures with the established archive key. In a new directory, copy the verified native archive and manifest under the original names FrameBridge-0.3.9+fbterm.18-source.tar.gz and SOURCE-ARCHIVE-MANIFEST.json. The native source contains both cp312 and cp313 vendor inputs. Do not use the bundled-runtime or stable APT bootstrap options for the native build. Consult the source archive's own reconstruction instructions and [release-source record](docs/RELEASE-SOURCE-0.3.9+fbterm.18.md) for the exact profiles and provenance. Never replace existing portable artifacts or mix same-version variants in stable APT.
