---
name: property-tests-and-fuzzing
description: Use when a change touches a parser, protocol, serializer, state machine or any code with invariants: write property-based tests and a fuzz target, language-agnostic.
metadata:
  pattern: pipeline
  version: "1.0.0"
---
# Property tests and fuzzing (v1.0.0)

## When
Use when a change touches a parser, protocol, serializer, decoder, state machine, or any code whose correctness is an invariant over many inputs. Example tests check the cases someone wrote; properties and fuzzing check generated cases, including ones nobody thought of.
Not for: a change with no input space or invariant (a doc edit, a constant), or UI layout checks.

## Steps
1. **State the properties in plain words first.** List the invariants (what must always hold), then any of:
   - round trip: decode(encode(x)) == x, or parse(print(x)) == x;
   - oracle: the result matches a simpler, trusted implementation or a known table;
   - metamorphic: a known change to the input changes the output in a known way (reorder, duplicate, scale);
   - never crashes, hangs, reads out of bounds, or leaks on any input.
2. **Pick the tools for the language.** A property-testing library, for example Hypothesis (Python), fast-check (TypeScript/JavaScript) or proptest (Rust); and a coverage-guided fuzzer, for example Atheris (Python), Jazzer.js (JavaScript), cargo-fuzz (Rust) or libFuzzer (C/C++). Use what the repo already has before adding a dependency.
3. **Write the property tests.** Keep generators small and realistic, and leave shrinking on so a failure reduces to a minimal case. Assert the property, not one example output.
4. **Write the fuzz target.** It takes raw bytes, feeds them to the code under test, and lets a crash, hang or failed assertion count as a finding. Seed the corpus from real inputs (saved samples, fixtures, captured frames).
5. **Prove each property can fail.** Plant a bug that breaks the property (remove a bounds check, swap a field order), confirm the property test or fuzzer catches it, then remove the planted bug.
6. **Save every failing case.** Turn each minimal failing input into a fixed regression test that runs with the normal suite.
7. **Bound the time.** Give the fuzz run in CI a fixed time or iteration limit. Run long fuzzing on a schedule or on demand, off the pull-request path.

## Checks
- Every property is written in plain words and maps to one test.
- Each property was seen to fail on a planted bug.
- Shrinking is on, and the corpus includes real inputs.
- Every failing case found is saved as a regression test.
- The CI fuzz run has a time bound; long fuzzing is not on the pull-request path.
- A property test or fuzz run that did not run is reported as not run, never as passed.

## Done when
The properties are stated, each fails on a planted bug and passes on the change, every failing case found is saved as a regression test, the CI fuzz time is bounded, and the results (with seeds or corpus path) are reported.
