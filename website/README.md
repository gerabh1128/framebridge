# FrameBridge website source

The original visual design and renderer are retained. The main workflow is
administration of a home Linux network by one human administrator. Compatible
desktop access is an auxiliary tool.

The canonical source repository is the existing HUB Gitea project
https://framebridge.betancourt.one/git/gerardo/framebridge. CLOUD provides the
existing HTTPS reverse proxy; HUB serves the website, downloads and APT
repository. Do not substitute a static Git mirror or another hosting backend.

Copy release.example.json to release.json for a preparation preview. The example
uses the current command guide version. Fill release.json from the exact verified
release inventory before a public build. The current portable release has one amd64 profile with private CPython 3.13.18 and stable/main APT for Debian 13, Ubuntu 24.04 and Linux Mint 22.x. Historical catalogs retain separate suites. A preparing catalog offers no new download or installation commands.
Use ready only after verifying all DEBs, corresponding source, dependency
source archives, signatures, checksums and the official public fingerprint.
Metadata describes release artifacts; it is not itself evidence that a public
hostname is operational.

Project media is delivered separately. Copy the approved original R4 MP4 and
JPEG into assets under their original filenames. The renderer verifies these
identities before a ready build:

- framebridge-preview-0.3.1-original-r4.mp4:
  b2a8b0b302063edbe05d84fb6dadb7f303a6f0f1b6d79dc151287df4671adc5b
- framebridge-preview-0.3.1-original-r4.jpg:
  2e867d4b6a22f81ecbefa293a88799b9e3c93f02aa7d1090c7f0a0dbfe44dc9f

The homepage features the approved 40-second English film with lowercase
framebridge wordmarks, real WORKSTATION console capture, an illustrative request,
animated diagrams, synthetic narration and the original music. The vertical
1080x1920 player keeps its 9:16 ratio and a bounded width on the homepage. The
homepage versions its stylesheet URL so returning visitors load the matching
portrait layout.
Copy these exact approved assets into the same directory before a ready build:

- framebridge-chatgpt-mcp-en-20261031.mp4:
  83b4b579a8fbadffd0a4bc026c312cf72ba82194ed581f47b55ed0465c69fe82
- framebridge-chatgpt-mcp-en-20261031.jpg:
  21a185c056461c58e064047e9543a8c4384fe736dd6c17b95928bec3d82d5699

The earlier 80-second English 0.3.4 conceptual animation and original 0.3.1
preview remain unchanged and linked below the current film. The conceptual
animations are retained separately from the real console capture. Their
existing assets are also required before a ready build:

- framebridge-preview-0.3.4-en.mp4:
  61fd8eaa38f928ffd2cc9d60d8fa051821fb569fd58583a0d42ad201d2e04563
- framebridge-preview-0.3.4-en.jpg:
  0497c3977bcdc47d0db99bc37a71235671cf3f1b95a31f5b6b020584a5d09974

The approved original 0.3.1 MP4 and JPEG remain unchanged and publicly accessible.
The homepage links to the original clip. The GitHub repository is an additional
public mirror: https://github.com/gerabh1128/framebridge. The canonical Gitea
repository and release catalog remain unchanged.

Run:

    python3 -I -S build_site.py
    python3 -I -S qa_site.py
    python3 -I -S test_release_catalog.py

The generator reads ../source/docs/COMMAND-GUIDE.json and requires its version
to match the release. For 0.3.7, it corrects only the obsolete 0.3.3 release-profile
label in the published Doctor paragraph. This is an explicitly labelled web
documentation erratum: the frozen source export, packaged CLI/MCP guide, DEBs
and corresponding-source archive are not edited or rebuilt. The published JSON
records the original export file digest, original guide digest and documentation
revision, and recalculates the modified topic and export digests. Unexpected
input text or an invalid original digest stops the build for review.

QA checks local links/assets, loopback HTTP, the guarded
ready renderer with a disposable synthetic inventory, and syntax of the applicable APT setup blocks. The test fixtures never sign, publish or install anything.
Perform final HTTPS, Gitea clone and isolated APT verification through the
actual public domain before reporting publication complete.

The website follows the project's GPL-3.0-only license. Third-party materials
retain their own licenses and notices. Support is voluntary.
Set `FRAMEBRIDGE_PAYPAL_DONATION_URL` in the deployment environment to the
public Donate URL created in PayPal. The builder accepts a hosted button ID or
PayPal's shareable link with an opaque recipient ID. Check the recipient and
donation settings in a signed-out browser before deployment. Keep the project
payment URL in deployment configuration and account email addresses out of
the public site.

## Native distribution addendum (29 November 2026)

The .18 website has an additive native download section in addition to the original portable catalog. The [native metadata](https://framebridge.betancourt.one/assets/native-release.json) and independent signed `SHA256SUMS-native` identify the optional Debian 13, Ubuntu 24.04 and Linux Mint 22.x packages. Preserve the existing portable download, source files, stable APT index and PeerPush backlink. For the ready dual-mode release, set native_catalog_file to native-release.json in release.json and retain the reviewed native-release.json. The renderer validates version, exact profile identities, paths, sizes, digests, signing fingerprint and separation from stable APT; a configured catalog that is missing or mismatched stops the build. A preparation preview does not advertise unsigned native downloads. Verify the actual native files and detached signatures against the signed SHA256SUMS-native before deployment; metadata validation does not replace cryptographic verification. Build in a clean directory and run qa_site.py and test_native_catalog.py; preserve the existing portable assets and PeerPush link.

## Public architecture and discovery

The architecture page is rendered from the repository's docs/ARCHITECTURE.md by the restricted, escaped architecture_page.py renderer. Keep that document explicit about the released version, verified capabilities and limits; do not advertise unreleased features. The homepage and command-guide overview link to it. Ready builds add its canonical URL to the sitemap and provide a small optional llms.txt navigation index. This helps readers and automated clients locate public evidence, but does not guarantee indexing or citation. Preparing builds remain noindex and do not publish the navigation index. Run test_architecture_page.py and the existing website QA before deployment. Preserve configured donation links, signed catalogs and all released artifacts.
