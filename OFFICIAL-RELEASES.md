# Official releases and independent variants

FrameBridge is free software under the applicable licenses. Everyone retains the right to make private changes, publish forks and redistribute lawful modified copies. Contributing changes back to this Git is welcome, not an additional license condition.

## What official means

An official FrameBridge release is built from an identified source revision accepted by the project maintainers. It has a version, source archive, installer, checksums and release signatures. The Debian APT repository publishes signed repository metadata. Official distribution starts at https://framebridge.betancourt.one/. The project's Gitea repository is https://framebridge.betancourt.one/git/gerardo/framebridge. Each release record identifies the exact source revision, corresponding-source archive, the package profile, checksums and signatures. The portable release uses a single stable/main amd64 repository for Debian 13, Ubuntu 24.04 and Linux Mint 22.x; earlier releases retain their separate trixie, noble and mint22 suites. Release artifact signatures identify official downloads; individually signed Git tags are not required by this policy.

Maintainers control write access, reviewed branches, release tags and signing operations. Public visitors and agents do not receive release-signing or direct protected-branch write access. External contributors propose changes through review.

Independent builds must not be represented as maintainer-approved or cryptographically signed official releases when they are not. Keep original attribution and clearly identify modifications as required by the applicable license.

## What signing protects

A valid signature authenticates the signed release or repository metadata against the independently trusted public key. SHA-256 detects byte changes; an unsigned checksum fetched through the same compromised channel is not sufficient proof of origin. A signed repository connects its package indexes to the package hashes.

Signing does not encrypt the software, prohibit source modification, or guarantee that a privileged administrator has not modified an installed machine. Keep signing credentials outside source control and web content; publish only the verification material.

## Ordinary agent use

An agent using FrameBridge should treat installed program files as the application, use its documented CLI and MCP tools, and keep task data separate. Routine task execution should not rewrite the application or create an unofficial replacement binary. When the owner explicitly requests development, use a separate checkout and present reviewable changes.

This is operational guidance for reliable use, not a restriction on a recipient's GPL rights or an additional owner-device/phone pairing mechanism.

## Development source

The development source includes the Linux job changes and the role-based component paths for `0.3.9+fbterm.4`. Use the official download catalog to identify the version offered by APT. [Linux job updates](RELEASE-NOTES.md#linux-job-updates)

## Release records

- **Current portable release 0.3.9+fbterm.19.** Signed Linux amd64 for ChatGPT, without local AI integration, available as a [direct GitHub release](https://github.com/gerabh1128/framebridge/releases/tag/v0.3.9%2Bfbterm.19) and from the [signed stable APT origin](https://framebridge.betancourt.one/debian/stable/). The corresponding source is frozen at `d44a30eee2c7662dfaae058f963d1fa1b12d63d1`. Upgrade and rollback from .18 were verified in a Debian 13 VM.

- **0.3.9+fbterm.18: archived portable release and current optional native variants.** Signed Linux amd64; recommended universal DEB and optional native Debian 13, Ubuntu 24.04 and Mint 22.x DEBs (added 29 November 2026); informational persistent FBTERM. [Native variants and signed checksums](https://framebridge.betancourt.one/download/#native-packages). [Release-source record](docs/RELEASE-SOURCE-0.3.9+fbterm.18.md) · [Download and verification](https://framebridge.betancourt.one/download/) · [Signed stable APT origin](https://framebridge.betancourt.one/debian/stable/).

- **Historical release 0.3.9.** Published on 11 November 2026 Eastern Time. The release record identifies the frozen source, the three signed package profiles and the public HTTPS and APT verification evidence. [Official download page](https://framebridge.betancourt.one/download/) · [Release catalog](https://framebridge.betancourt.one/assets/release.json) · [Source-to-artifact record](docs/RELEASE-SOURCE-0.3.9.md) · [Release notes](RELEASE-NOTES.md#039)
- **Historical release 0.3.8.** Publicly promoted on 11 November 2026. Its record identifies the frozen source, signed package profiles and publication evidence. [Source-to-artifact record](docs/RELEASE-SOURCE-0.3.8.md) · [Release notes](RELEASE-NOTES.md#038)
- **Historical: 0.3.7.** Publicly promoted on 9 November 2026. Its record identifies the three signed package profiles, the corresponding source and the verification material. [Source-to-artifact record](docs/RELEASE-SOURCE-0.3.7.md) · [GitHub v0.3.7 source release](https://github.com/gerabh1128/framebridge/releases/tag/v0.3.7) · [Release notes](RELEASE-NOTES.md#037)
- **Historical: 0.3.5.** Its [source-to-artifact record](docs/RELEASE-SOURCE-0.3.5.md), original bytes and signatures remain unchanged. Historical evidence does not certify a later artifact.

See the [reviewed source and release workflow](docs/RELEASE-WORKFLOW.md). A later documentation commit does not redefine the frozen source used for an existing signed package or justify moving an existing release tag.
