# Retrospective

This retrospective captures what I would repeat, what I would change, where the development process degraded, and what I will carry forward into future MCP platform experiments.

The architectural outcome and supporting evidence are summarized in the main [README.md](README.md). This document is about the process behind that outcome.

## What I would repeat

### Design before implementation

Writing down architectural and design decisions before implementing them was valuable.

The project changed direction as evidence accumulated, but the decision records preserved what I believed at the time rather than reconstructing a cleaner story after the outcome was known. That made it easier to distinguish an incorrect decision from a reasonable decision made with incomplete information.

I would continue using lightweight decision records for choices that materially affect security boundaries, identity, lifecycle behavior, or future architectural options.

### Explicit validation criteria

The gated validation process caught failures that informal testing probably would not have.

One network validation failed because `iptables-nft` rendered the expected rule differently than the validator anticipated ([RSR-015](research/RSR-015-iptables-nft-canonical-rule-rendering.md)). That was a defect in how state was being compared rather than in the network policy itself.

A later disclosure test found that the validation harness had leaked its own sentinel through process arguments ([RSR-016](research/RSR-016-c9-validator-argv-disclosure.md)). The validation mechanism itself had become part of the system that needed testing.

Those were useful failures.

I would continue defining acceptance criteria before live validation, particularly for security boundaries and failure behavior.

### Preserve negative results

Not every gate passed.

The dependency-failure test repeatedly produced an upstream protocol termination and was ultimately recorded as not passed rather than continuing to modify the acceptance mechanism until the result became acceptable ([RSR-019](research/RSR-019-c10-dependency-fault-protocol-termination.md)).

The planned upgrade and rollback test also remained incomplete because no appropriate newer upstream release existed. Simulating the upgrade or introducing a known-affected older release would have produced a completed checklist without producing useful evidence ([RSR-021](research/RSR-021-netbox-mcp-c13-release-availability.md)).

I would keep the same rule: an incomplete or negative result is preferable to a validation result created by weakening the question being asked.

### Treat retirement as an engineering change

The transitional runtime was removed through staged, reversible transactions rather than being manually deleted once the replacement worked.

That level of rigor is not necessary for every lab artifact, but the principle carries forward: destructive changes should receive validation and recovery planning proportional to their potential impact.

## What I would change

### Introduce a real service earlier

The generic MCP server was useful for developing the transport, execution, and security boundaries without introducing unnecessary application dependencies.

It was not sufficient to test whether the result was actually becoming a reusable platform.

NetBox introduced service-specific installation, credentials, network policy, lifecycle behavior, validation, and downstream authorization concerns that the synthetic workload could not expose.

In a future platform experiment, I would still begin with a minimal workload to prove the mechanism, but I would introduce a representative real service much earlier.

The transition from "mechanism works" to "platform abstraction works" needs to happen before substantial effort is spent hardening the abstraction.

### Recognize hand-built orchestration sooner

Over time the host accumulated:

* desired-state reconciliation
* drift containment
* immutable workload selection
* workload isolation
* controlled recovery
* transactional installation and retirement
* policy enforcement
* lifecycle management

Building these capabilities was useful. It gave me a much better understanding of why mature orchestration platforms provide the primitives they do.

The mistake was not building them.

The mistake was waiting too long to recognize that their accumulation was itself architectural evidence.

Once adding platform behavior increasingly meant reproducing general orchestration capabilities, I should have explicitly reevaluated whether the single-host implementation was still the right substrate.

### Calibrate validation effort to risk

The project intentionally used a detailed gated process. That was useful for learning and for testing whether the platform could survive more disciplined validation than a typical home-lab build.

Not every gate ultimately justified the same level of ceremony.

Some retired meaningful security or operational risk. Others existed largely because the process had evolved toward increasingly granular checkpoints.

The lesson I carry forward is not to reduce validation. It is to make the amount of validation proportional to the uncertainty and consequence of the change.

A security boundary, privileged transition, destructive operation, or recovery mechanism may justify explicit gated testing.

A low-risk implementation detail may only need focused tests and a reviewable commit.

## Where the process degraded

The strongest signal that the project needed to stop appeared near the end of the NetBox integration.

As the amount of custom platform work increased, so did the friction required to make relatively small amounts of useful progress. I wanted the working NetBox MCP service because another project could immediately use it, and I increasingly found myself shortening or bypassing parts of the process I had established earlier so I could finish that capability and move on.

That was architectural evidence.

A reusable platform should make the next integration easier and more disciplined. This platform had reached the point where its own machinery was making the development process increasingly tempting to work around.

### AI-assisted development amplified the problem

AI was useful throughout the project for research, code generation, validation planning, and documentation.

It was especially effective at producing implementation quickly once a task was well bounded.

The development workflow was not bounded strongly enough.

As the project became more complex, Codex repeatedly expanded scope and introduced additional complexity beyond what I intended. I would constrain the implementation, make corrections, and continue, but the same pattern would eventually reappear.

I take responsibility for that.

I did not establish a sufficiently strong AI development framework at the beginning of the project. I had a more structured course and lab methodology available, but it was designed around a different development workflow and I chose not to adapt it for this project.

Later instructions attempted to improve the process and asked the AI to compare the lab architecture with how similar concerns might be addressed in an enterprise environment. Those additions mostly produced limited value because they were being applied after the development pattern and architecture were already established. The notable exception was the enterprise-orchestrator mapping captured in [DDR-004](decisions/DDR-004-persistent-netbox-workload-boundary.md), which ended up helping frame the decision to change substrates.

The lesson is not that AI-assisted coding was ineffective.

It was simultaneously productive and expensive.

It accelerated implementation while also making an already-thin platform abstraction easier to expand. Without strong constraints, additional implementation capacity did not automatically produce a simpler architecture.

In future work, the AI development framework needs to be established before implementation complexity appears. It should define architectural boundaries, evidence requirements, scope controls, validation expectations, and conditions that require reevaluation rather than continued construction.

## What I carry forward

### Separate successful implementation from successful architecture

The system worked.

That did not make the platform hypothesis correct.

The NetBox service could be retained while development of the surrounding platform was closed. That distinction is important and will remain part of how I evaluate future experiments.

A working implementation is evidence about feasibility. It is not by itself evidence that the architecture should be extended.

### Use the next integration as a platform test

A platform should reduce the marginal cost of the next workload.

If the second real integration still requires substantial custom launcher behavior, policy, lifecycle logic, credential handling, and validation, that is not merely implementation work. It is evidence about the quality of the abstraction.

Future platform experiments should explicitly measure what must be added for the next service rather than focusing only on whether that service can eventually be made to work.

### Treat process friction as evidence

Process friction is not automatically an architecture problem. Some difficult problems simply require careful work.

But when a design intended to provide reuse repeatedly increases the amount of custom work required, and the process surrounding that work becomes something I am motivated to bypass, the friction becomes relevant evidence.

That should trigger architectural reevaluation rather than another implementation milestone.

### Establish the AI development contract early

AI-assisted development works better when the boundaries of acceptable implementation are explicit before code generation begins.

For future architecture labs, I want the development framework to establish at minimum:

* what problem is being tested
* what is outside scope
* which architectural decisions are fixed and which remain hypotheses
* what evidence is required before a claim can be made
* when implementation must stop for architectural review
* what kinds of complexity require explicit approval
* what constitutes completion versus continued extension

The goal is not to prevent AI from proposing alternatives or identifying opportunities.

The goal is to keep implementation speed from silently becoming permission to expand the architecture.

### Change substrate when that produces more information

By the end of this project, adding another MCP server would have produced less useful evidence than changing the underlying architecture.

The surviving requirements now move forward:

* per-client identity
* restricted execution
* verified workload identity
* isolated and immutable workloads
* controlled lifecycle and recovery
* reusable policy enforcement
* meaningful downstream authorization

The next experiment will test those requirements using Kubernetes and a stronger identity model rather than continuing to extend the custom single-host harness.

That is the most important result of the retrospective: the project did not end with a better version of the architecture it started with.

It produced a better question for the architecture that follows.
