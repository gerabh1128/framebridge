# FrameBridge

> **Upgrade safety:** stop affected FrameBridge profiles before updating the package. The new maintenance gate refuses active-profile replacement; it does not stop or replay jobs automatically. See [cold package maintenance](docs/PACKAGE-MAINTENANCE.md). The [Original FBTERM viewer](docs/FBTERM-VIEWER.md) supports profile-isolated titles and explicit pause/resume.


**MCP-native distributed execution runtime for AI agents on Linux.**

Administer your Linux network from a connected conversation.

Use a central gateway and enrolled nodes to administer Linux computers you control. Run commands and return to persistent Bash terminals; an existing X11 desktop adds optional graphical tools. ChatGPT remains hosted; FrameBridge runs the tools on your Linux computers.

FrameBridge provides deterministic job scheduling, resource reservations, durable execution evidence and approved-node routing. It is the execution layer of an AI-agent architecture, not a standalone autonomous agent harness: ChatGPT retains the model context, reasoning and tool-selection loop. Independent FBEXEC calls do not share arbitrary Bash state; use the explicit persistent terminal workflow when session state is needed. [Read the architecture and its boundaries](docs/ARCHITECTURE.md) · [Public architecture guide](https://framebridge.betancourt.one/docs/architecture/).

## Linux distribution

**Latest direct download: FrameBridge 0.3.9+fbterm.19 — signed portable Linux amd64 DEB for ChatGPT, without local AI integration.**

**Signed stable APT also supplies 0.3.9+fbterm.19. Optional native packages remain at 0.3.9+fbterm.18.**

[**Download .19 on GitHub**](https://github.com/gerabh1128/framebridge/releases/tag/v0.3.9%2Bfbterm.19) · [Official installation and verification guide](https://framebridge.betancourt.one/download/) · [FrameBridge on PeerPush](https://peerpush.com/p/framebridge-nrns)

| Supported Linux distribution | Architecture | Recommended installer | Optional native installer |
| --- | --- | --- | --- |
| Debian 13 | amd64 | Universal DEB | [Native DEB](https://framebridge.betancourt.one/downloads/fbterm18/FrameBridge-0.3.9+fbterm.18-debian13-amd64-py313.deb) |
| Ubuntu 24.04 | amd64 | Universal DEB | [Native DEB](https://framebridge.betancourt.one/downloads/fbterm18/FrameBridge-0.3.9+fbterm.18-ubuntu24.04-amd64-py312.deb) |
| Linux Mint 22.x | amd64 | Universal DEB | [Native DEB](https://framebridge.betancourt.one/downloads/fbterm18/FrameBridge-0.3.9+fbterm.18-mint22-amd64-py312.deb) |

The portable .19 DEB contains a private CPython 3.13.18 runtime and does not replace system Python. [Download the .19 DEB](https://github.com/gerabh1128/framebridge/releases/download/v0.3.9%2Bfbterm.19/FrameBridge-0.3.9%2Bfbterm.19-linux-amd64-cp313.deb) and verify it using the checksums and detached signatures on [its GitHub release](https://github.com/gerabh1128/framebridge/releases/tag/v0.3.9%2Bfbterm.19). Upgrade and rollback from .18 were verified in an isolated Debian 13 VM. The permanent signed APT channel also distributes the portable .19 with the same independently trusted archive key.

The exact .19 portable package passed isolated Debian 13 upgrade and rollback testing; Ubuntu and Mint lifecycle tests were not rerun. See the [.19 signed source record](docs/RELEASE-SOURCE-0.3.9+fbterm.19.md).

The exact .18 package passed native Linux Mint 22.3 X11 tests and was installed and checked on Debian 13. Equivalent new Ubuntu graphical certification is not claimed. See the [release-source record](docs/RELEASE-SOURCE-0.3.9+fbterm.18.md).

### Optional native packages (.18)

The native DEBs use system Python 3.13 on Debian 13 and system Python 3.12 on Ubuntu 24.04 and Linux Mint 22.x. Verify the matching package and detached signature using the [native installation and verification guide](https://framebridge.betancourt.one/download/#native-packages), [signed native checksums](https://framebridge.betancourt.one/downloads/fbterm18/SHA256SUMS-native) and [checksum signature](https://framebridge.betancourt.one/downloads/fbterm18/SHA256SUMS-native.asc). The native and universal variants share the same package name/version/architecture; select only one, use cold maintenance before switching, and do not mix native variants into the stable portable APT index. These are .18 packages; the .19 direct download is portable only.

Native cold installation, reboot, busy replacement refusal, cold reinstall, signed .15 rollback, .18 recovery and verified local FBTERM execution passed on the three supported distributions. Mint 22.3 X11 also passed the real GTK menu test. No fresh graphical Debian/Ubuntu certification or external ChatGPT connection test is claimed. See the release-source record for distinct corresponding-source identities.

The persistent FBTERM job history is informational only. Inspect exact job details, recorded duration, exit code and verified output; ask the authorized administrator in the conversation to investigate. Do not replay an unknown outcome. Prepare local maintenance before changing packages, and verify the actual outcome afterwards.

## Start here

Start on the Linux computer you want to connect, with a person at its terminal or an assistant already given shell access there. Your ChatGPT account and manual browser approval complete the connection. No phone pairing is required.

| Step | What you do | What to check |
| --- | --- | --- |
| **1. Install** | Verify the selected amd64 package and release record, then install it with APT. | The package manager resolves dependencies for that computer. |
| **2. Connect** | Run `fb connect` in your normal terminal and enter the requested connection details there. Complete browser sign-in and approval yourself. | The command reports the real connection result and returns to the prompt. |
| **3. Verify** | Run `fb status`, `fb doctor`, then `fb console`. In ChatGPT, ask the connected FrameBridge help tool for a small terminal task. | Confirm the selected machine and the result of the task. |

### 1. Install the matching package

The recommended universal amd64 DEB contains the fixed CPython 3.13.18 runtime. System Python is retained for GTK/GI and system maintenance. Supported release targets are Debian 13, Ubuntu 24.04 and Mint 22.x; other releases, architectures and native Wayland control are not certified by this assembly.

Obtain the published DEB and detached signature through the [official download page](https://framebridge.betancourt.one/download/) or the [.19 GitHub release](https://github.com/gerabh1128/framebridge/releases/tag/v0.3.9%2Bfbterm.19). Independently verify the archive fingerprint, signature and hash before installation.

~~~bash
sudo apt install ./FrameBridge-0.3.9+fbterm.19-linux-amd64-cp313.deb
~~~

The verified universal DEB installs the scoped deb822 APT source and its public key. The permanent URI is https://framebridge.betancourt.one/debian/stable/ (stable/main). Do not activate it until the signed catalog and index are available. Preserve or disable old sources explicitly; this package never silently removes them. APT update refreshes indexes; the system updater or apt upgrade installs available upgrades.

Before an upgrade, prepare new-job admission from the tray or local owner CLI, review all existing and unconfirmed work and detached effects, back up affected profiles, stop the relevant services normally, and use the system updater outside FBEXEC. Restart and verify the intended profiles, then resume accepting jobs. The cold guard remains mandatory. No unattended automatic stop/restart or automatic replay is provided.

For an optional native package, use the exact native filename and its separate verification instructions at [Native packages](https://framebridge.betancourt.one/download/#native-packages). Do not use the portable hash to verify a native DEB.

### 2. Connect from your terminal

~~~bash
fb connect
~~~

First connection needs no separate setup or start command. Have your tunnel ID and MCP server access key ready from the manual connection setup described in `fb help`. Enter them in the hidden local prompts and complete browser approval yourself. The key is not an OpenAI API key; the optional account label does not authenticate you.

The managed connection saves an encrypted credential locally, prepares startup, reports progress and returns to the prompt without requiring a reboot. Repeating `fb connect` resumes valid saved settings. Read the guide before replacing them with `fb connect --replace`.

### 3. Verify and use it

~~~bash
fb status
fb doctor
fb console
~~~

Start with a harmless terminal task, such as reporting the hostname and current directory. Status distinguishes local tools, connection and startup policy. Doctor diagnoses prerequisites; it does not repair or connect.

The console works in a Linux TTY or desktop terminal. A local X11 session adds graphical CUA. Terminal text, real screen captures and explicitly selected virtual displays are identified separately. A VM test does not prove the owner's physical desktop or Wayland.

### Optional virtual desktop

Text mode and an existing X11 desktop work without a virtual desktop. For an explicitly selected virtual display, install its optional tools yourself:

~~~bash
sudo apt install xvfb openbox xauth
~~~

Openbox can register itself as the generic window manager when installed. Review that desktop choice when opting in. Normal FrameBridge installation does not request Xvfb or Openbox; `xauth` remains a shared X11 dependency. `fb doctor` reports virtual-display availability separately. Read `fb help commands` for the explicit virtual mode.

**Tried FrameBridge on Linux?** What worked for you? Where did you get stuck? Even one sentence helps. [Share your first impression on GitHub →](https://github.com/gerabh1128/framebridge/discussions/5)

## Use it with an assistant

Give a coding assistant that already has shell access the [FrameBridge agent-start workflow](docs/FRAMEBRIDGE-AGENT-START.md). The same CLI is available for people and scripts:

~~~bash
fb --json status
fb help commands --json
~~~

JSON output is versioned and never prompts. `INTERACTION_REQUIRED` gives an action for the owner's normal terminal. The agent workflow helps an existing shell-based assistant install and diagnose FrameBridge; it does not claim every AI client is a tested replacement for ChatGPT.

For remote work, identify the receiver and execution target separately. `LOCAL` means the current FrameBridge receiver, not a fixed WORKSTATION destination or the computer displaying the conversation. Read the enrolled-node inventory and use a confirmed alias or ID when selecting another computer. Legacy connectors can have different defaults; verify routing before replacing one with another.

`fb` and `framebridge` are names for the same program. Read `fb help` for the English guide and `fb help compatibility` for legacy commands.

## Pause, stop or remove

| Intended result | Command | What remains |
| --- | --- | --- |
| Pause the ChatGPT connection until the next explicit connect, including after restart | `fb disconnect` | Local tools and saved material. |
| Stop the current managed stack | `fb service stop` | Future startup policy and saved material. |
| Disable future managed startup | `fb service boot disable` | Current execution and saved material. |
| Remove the package without removing its dependencies automatically | `sudo dpkg --remove framebridge-original-expanded` | User-profile data can remain. |

Removal stops package-owned managed processes and revokes administrative helper grants. Reinstalling requires an interactive `fb connect` to reprovision what is needed. Removal/purge may retain profiles; forgetting saved connection material is a separate action in `fb help commands`.

These controls undo specific operations, not a whole computer snapshot. Bash state persists between calls while the session lives, not across reboots. Changing its sudo mode recreates Bash and loses its shell state.

## Source, licensing and contributions

Original FrameBridge material is **GNU GPL version 3 only (`GPL-3.0-only`)**. Third-party material keeps its own licenses and notices. Read [LICENSING.md](LICENSING.md), [COPYRIGHT.md](COPYRIGHT.md) and [LICENSE-STATUS.md](LICENSE-STATUS.md).

Versioned source archives include the FrameBridge implementation, builders, tests and legal records. The shared Python/Rust dependency source asset and the tunnel client's dependency sources retain their reviewed historical 0.3.1 filenames. Exact sizes, hashes, scope and upstream provenance are recorded in `licensing/third-party`. The retained tunnel executable is not presented as independently rebuilt from an identified upstream source revision. Building FrameBridge does not claim an independent rebuild of every embedded native component.

Use `python3 source/packaging/build_expanded.py --help` for package build profiles and `python3 source/packaging/archive_sources.py --help` for source archiving. Building does not install, start, sign or publish the product.

Read [CONTRIBUTING.md](CONTRIBUTING.md) to propose a change and [SECURITY.md](SECURITY.md) for security reports. Use [project issues](https://framebridge.betancourt.one/git/gerardo/framebridge/issues) for non-sensitive bug reports and installation questions. Useful compatibility reports name the exact distribution, version, Python version, package profile and tests actually performed. Independent copies retain their applicable software freedoms; they must not be presented as maintainer-approved releases.

The [claims and evidence boundaries](docs/CLAIMS-AND-LIMITS.md) distinguish package installation, connection and operation results. The [operations roadmap](docs/OPERATIONS-ROADMAP.md) describes proposed follow-up work and acceptance checks; it is not a list of features already delivered.

Project home: https://framebridge.betancourt.one/

For the exact 0.3.9 source, check the frozen commit and archive identity in the release record. Use its corresponding-source archive and verify the detached signature with the independently trusted release key. The repositories can contain later documentation or development. [Canonical Git repository](https://framebridge.betancourt.one/git/gerardo/framebridge) · [GitHub mirror](https://github.com/gerabh1128/framebridge) · [0.3.9 source-to-artifact record](docs/RELEASE-SOURCE-0.3.9.md) · [Official releases](OFFICIAL-RELEASES.md) · [Official download page](https://framebridge.betancourt.one/download/)

Programming: **ChatGPT**.  
Original concept and project coordination: **Gerardo Betancourt**.

FrameBridge is an independent community project; no OpenAI endorsement is claimed. Demonstration animations are conceptual illustrations, not recordings of tool execution. Use one controller at a time for a shared graphical desktop. Independent FBEXEC tasks observed on different work targets are not an isolation guarantee.
