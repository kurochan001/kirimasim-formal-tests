# Approved open-source tools and uses for kirimasim-formal-tests

[日本語](OPEN_SOURCE_TOOLS.ja.md) · [README](../README.md) · [AI policy](../AI_POLICY.md)

The specification and a separately written Python model determine expected results. Agreement between the two checkers is insufficient by itself.

The table distinguishes minimum requirements (≥), pinned versions and examples of tested configurations. Use each tool only for the purpose shown.

| Tool | Approved use | Conditions and limits | Evidence |
| --- | --- | --- | --- |
| Python ≥ 3.12 | Derive expected verdicts and cycles from the design specification. | Keep the model independent of both checking implementations. Explain changes to expectations separately. | [README](../README.md) · [AI policy](../AI_POLICY.md) |
| kirimasim-formal, kirimasim-formal-native | Check the same designs and properties at the same depth. | Record both revisions and assumptions. Separate unsupported cases from failed assertions. | [Run guide](running.md) · [Results](results.md) |
| kirimasim | Replay applicable counterexamples on faulty and correct designs. | Keep the witness and compare the failure cycle with the model. | [README](../README.md) |
| Cargo, CMake, Ninja, unittest, kirimasim-regress, openpyxl | Build the checkers, run unit tests and exercise plan integration. | Use the regression workflow’s pins and report integration checks separately. | [regression.yml](../.github/workflows/regression.yml) |

## Other uses and source access

For an unlisted tool or a different use, [ask the maintainers](https://github.com/kurochan001/kirimasim-formal-tests/issues/new/choose) first. Include the name, version, purpose and proposed evidence. Prior use in CI does not qualify a result as an expected value.

Running a tool grants no permission to inspect or port its source. Keep GPL or LGPL source out of implementation sessions. Follow the [commercial EDA restrictions and approval process](../AI_POLICY.md).
