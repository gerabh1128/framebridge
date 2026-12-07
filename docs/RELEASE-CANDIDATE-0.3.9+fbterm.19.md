# FrameBridge 0.3.9+fbterm.19 candidate

This is a Linux candidate for ChatGPT use. It is not the current stable release.
It does not include a local-model connector, local inference, or a Windows installer.

- FBTERM identifies the remote executor and displays the final state and exit code.
- A verified final receipt can reconcile work without replaying it.
- Node reachability and work admission are distinct; unknown is not shown as ready.
- Maintenance preserves the admission pause until explicitly resumed and handles unreachable nodes independently.
- Terminal and desktop results are verified against the intended operation before being reported as success.
- Coordinated update handling preserves the existing APT configuration.

Retain stable .18 unchanged until validation, owner signature, and an explicit publication.
