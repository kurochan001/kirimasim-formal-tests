# Documentation guide

[日本語](README.ja.md) · [README](../README.md) · [Getting started](getting-started.md)

Start with [your first counterexample](getting-started.md). Fill in three rows for an interrupt circuit and check your prediction with Python. Then [read the edge detector waveform](regression.md) to see how one extra sample reveals a bug.

## Find a task

| Goal | Where to look |
|---|---|
| Understand a term or verdict | [Glossary](glossary.md) · [FAQ](faq.md) |
| Set up the tools and run a check | [Related repositories and file formats](related-repositories.md) · [Run instructions](../README.md#use-prebuilt-tools) |
| Check measurements and revisions | [Results and reproduction](results.md) · [Initial validation](validation.md) |
| Implement checker output | [Shared specification 0.2](spec.md) · [Proposal for 0.3](spec-0.3.md) |
| Add a test | [Developer handoff](../HANDOFF.md) · [Review notes from December 14, 2026](notes/claude-code-handoff-2026-12-14.md) |

## Explore the designs

| Topic | What you can learn |
|---|---|
| [Extended regression](regression.md) | Read counterexamples for an interrupt, buffer, register and edge detector |
| [FIFO](fifo.md) · [Bus](bus.md) · [Read bursts](burst.md) | Check data order, independent acceptance and response timing |
| [Reset](reset.md) · [Depth limit](bounds.md) · [Conflicting assumptions](prefix.md) | Find the first and last observable samples and a counterexample on a legal prefix |
| [Vectors](vectors.md) · [State machines](machines.md) · [Hierarchical labels](hierarchy.md) | Check bit widths, transitions and properties with identical local names |
| [Induction](induction.md) · [IC3](ic3.md) · [Vacuity](vacuity.md) | Try optional experiments with unbounded proofs and the reachability of their premises |
