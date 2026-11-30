# FrameBridge architecture

MCP-native distributed execution runtime for AI agents on Linux.

This page describes the published FrameBridge 0.3.9+fbterm.18 Linux release. FrameBridge connects a hosted ChatGPT conversation to tools running on computers controlled by their owner. It combines an MCP tool interface with a distributed execution runtime, persistent terminals, durable job scheduling and execution evidence. It is an independent community project, not an autonomous language-model agent.

## MCP server, execution runtime, or agent harness?

MCP is the protocol through which an authorized client discovers and calls tools. A complete agent harness ordinarily also manages the model interaction, context, task planning and the loop that chooses and evaluates tool calls. FrameBridge supplies the execution side of that architecture, not the complete cognitive loop. In its tested ChatGPT workflow, the hosted client and model handle the conversation, reasoning, planning and tool selection; FrameBridge validates, routes and executes requested operations and reports their recorded outcomes.

FrameBridge does perform deterministic operational orchestration. Its scheduler decides when an admitted job can claim execution resources. Its transport resolves approved destinations. Its recovery logic examines recorded evidence. These are execution-management decisions, not independent LLM reasoning or a guarantee that the overall task is correct.

The currently documented connection workflow is ChatGPT. The same local CLI is available to a human operator or an authorized assistant with existing shell access. MCP compatibility alone does not establish that every MCP client, agent framework, model or transport has been tested.

## Architecture and execution flow

Hosted model and client → authorized MCP connection → FrameBridge receiver → local executor or enrolled node → recorded result → requesting client.

A standalone installation executes tools on its own machine. A central installation also exposes a fleet entry point; owner-approved nodes receive routed work through the existing enrolled transport. A node does not need its own ChatGPT tunnel. The requested target, resolved target, node identity and receiver hostname are distinct from the hostname of a confirmed execution. LOCAL refers to the current receiver, not a fixed computer name.

The node owns its local execution ledger. The central gateway routes requests and returns responses; it does not turn remote shells into a single shared shell. Confirm the destination and the recorded execution identity before acting on a result. A successful connection, an online node or an accepted request does not prove that a command executed.

## Execution tools and persistent state

FBEXEC runs authorized shell tasks and returns structured execution results. Each independent execution uses a command process; a persistent display or queue does not guarantee that shell variables, current directory or other transient state are shared between independent FBEXEC calls.

FBTERM maintains a terminal runtime and presents recorded job activity. The explicit persistent interactive terminal workflow, including fb tty where supported, allows an operator or authorized agent to return to an existing Bash session. Persistence lasts while that session is available; a restart or loss of the session can destroy its transient shell state.

CUA and CUA-TTY provide graphical and text interaction with supported displays or consoles. Graphical interaction depends on a compatible display and access conditions, notably X11. A shared keyboard, pointer and focus are shared resources; use one controller per shared desktop. Headless execution does not require a graphical desktop.

## Durable job management

Managed FBEXEC uses a per-profile SQLite job registry, execution identities, deadlines and resource claims. The scheduler records a claim before dispatch, limits worker concurrency and prevents conflicting declared resource reservations from being scheduled together. Undeclared legacy execution is treated conservatively with a global write reservation. Resource declarations coordinate cooperating jobs; they are not a filesystem sandbox or automatic discovery of every external side effect.

An exact duplicate job ID is checked against its recorded identity and does not blindly submit another command. The ledger distinguishes queued, in-flight, completed, not started, expired before start and outcome unknown. A recorded exit code describes the command process, not whether a broader objective or an external change succeeded.

## Evidence and recovery

The FBTERM runner records command identity, exit status and output manifests. The adapter checks receipt identity and command hashes, and reports capture and output-integrity information. An output can be partial or unverified. A command's exit status and matching output cannot establish all external effects, and a missing receipt cannot establish that a command never ran.

An unknown outcome may retain a resource reservation and block later work. The existing scheduler can recover an original receipt through its supported verification path; it must not replay an uncertain command. Where original evidence is absent, the supported local, interactive reconciliation procedure requires the profile owner's independent review, a consistent backup and explicit confirmation. It can release the reviewed reservation while preserving the original unknown outcome. It must not manufacture a successful receipt.

The .18 graphical history is informational: it displays recorded jobs, durations where available, details and verified output through a read-only interface. It is not a fleet-wide autonomous repair console. Package maintenance includes a separate admission gate; stopping or replacing an active profile requires its documented maintenance procedure.

## Trust boundaries and limitations

The owner authorizes connections, approved nodes and intended operations. Transport identity, request validation, resource scheduling, profile ownership and receipt checks provide distinct controls. Commands still execute with the effective permissions available on their target computer; FrameBridge is not a general-purpose security sandbox. Additional privileges and changes to the operating system remain subject to local policy and owner authorization.

FrameBridge does not provide a language model, autonomous planning loop, model context manager, semantic verification of arbitrary external effects, or automatic permission to retry failed or unknown work. It does not claim to prevent all conflicts across independent profiles, conversations or applications. It does not independently certify the security or compatibility of every external client. The currently released GUI is not a remote job editing or cancellation interface.

## Source and documentation

Read the [current release and signed distribution guide](https://framebridge.betancourt.one/download/), [versioned command guide](https://framebridge.betancourt.one/docs/) and [release-source record](https://github.com/gerabh1128/framebridge/blob/main/docs/RELEASE-SOURCE-0.3.9%2Bfbterm.18.md) for package and verification details. The released Linux source is identified by commit 6229e11dcee37f9e0981b8fbb53981f851736707. Later documentation can advance independently of the immutable release artifacts.

- [Managed scheduler and resource reservations](https://github.com/gerabh1128/framebridge/blob/6229e11dcee37f9e0981b8fbb53981f851736707/source/expanded/framebridge_expanded/jobs.py)
- [Fleet routing and target identity](https://github.com/gerabh1128/framebridge/blob/6229e11dcee37f9e0981b8fbb53981f851736707/source/expanded/framebridge_expanded/fleet.py)
- [Broker transport](https://github.com/gerabh1128/framebridge/blob/6229e11dcee37f9e0981b8fbb53981f851736707/source/expanded/framebridge_expanded/broker.py)
- [Original runner and execution receipts](https://github.com/gerabh1128/framebridge/blob/6229e11dcee37f9e0981b8fbb53981f851736707/source/sources/original-workstation/fbterm/bin/fbterm-run)
- [Adapter receipt validation](https://github.com/gerabh1128/framebridge/blob/6229e11dcee37f9e0981b8fbb53981f851736707/source/sources/original-workstation/tool-adapter/bin/framebridge_tool_adapter.py)
- [Local owner reconciliation](https://github.com/gerabh1128/framebridge/blob/6229e11dcee37f9e0981b8fbb53981f851736707/source/expanded/framebridge_expanded/job_reconciliation.py)
- [FBTERM viewer](https://github.com/gerabh1128/framebridge/blob/6229e11dcee37f9e0981b8fbb53981f851736707/source/expanded/framebridge_expanded/unified_viewer.py)
- [Maintenance admission gate](https://github.com/gerabh1128/framebridge/blob/6229e11dcee37f9e0981b8fbb53981f851736707/source/expanded/framebridge_expanded/update_control.py)

Use the help and documentation matching the actual installed version. FrameBridge's source and release records describe tested capabilities and their boundaries; an online page alone does not establish the readiness of a particular installation.
