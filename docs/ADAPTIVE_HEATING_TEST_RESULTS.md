## 1.1.0b4 — report bootstrap verification

74 tests pass on HA 2024.1.0 / Python 3.12 and HA 2025.12.0 / Python 3.13.
Adaptive statement coverage: 91%. Ruff, compileall and checked 38-file runtime ZIP pass.
New synthetic sparse-report tests include a provisional initial model, timezone-aware
UTC alignment, interpolation limits, paired boiler transitions, missing weather,
invalid pairing, gaps, live-priority dedup, persistence and reset/restart isolation.
The real owner's report established field names and sparse event layout; its outdoor
values were removed by the old exporter, so the owner's actual fitted coefficients
cannot yet be certified from that exported file. HA must run the new importer against
its cached raw report and return a new diagnostic to verify the live beta outcome.
No extra cloud requests or device writes. Unknown historical configuration and event
continuity remain explicit hypotheses. Report fits never authorize active control.

---

# Adaptive shadow verification — 2026-12-12

Base commit: `e5a5e130aa0067d67ee31a92134b2cc2c21e94da`.

| Environment | Command | Result |
|---|---|---|
| macOS arm64, Python 3.12.16, HA 2024.1.0 | `python -m pytest -q --cov=custom_components/cosa/adaptive --cov-report=term-missing` | 51 passed, adaptive statement coverage 89% |
| macOS arm64, Python 3.13.18, HA 2025.12.0 | `python -m pytest -q` | 51 passed |
| Ruff | `ruff check custom_components/cosa tests scripts` | passed |
| Imports/syntax | `python -m compileall -q custom_components/cosa` | passed |
| Packaging | `python scripts/build_release.py --check` | passed, 36 runtime files |
| Whitespace | `git diff --check` | passed |

No skips in these suites. All HTTP sessions are synthetic. Lifecycle tests use actual HA classes with mocked API, platform forwarding and ConfigEntries manager. They do not substitute for installed-HA/HACS upgrade tests, browser UI verification or a physical thermostat test.

Coverage includes deterministic synthetic RC/inertia learning, chronological holdout, cold/warm and changing hourly weather, finite/unknown/unreachable results, DST/midnight, observed post-off peaks, command denial, old payloads and preset IDs, zero hysteresis, off/no collection, Store roundtrip/corruption/namespace isolation, retention and 90-day payload bounds, batched writes, reset isolation, listener cleanup, confirmed preference attribution, prospective model status/drift and no fictitious measurement on recalculation.

A 25,920-row (90-day) synthetic Store payload stays below 8 MB, prunes correctly to 30 days and serializes/decodes within the five-second test bound on this development machine. Low-resource appliance profiling remains a beta task.

Unverified: physical API/firmware capabilities, schedule/report timestamp and runtime semantics, forecast production-time semantics, independent expiry/rollback, device restart/offline safety, house-specific prospective accuracy and HACS installed upgrade/downgrade. Active writes remain structurally unavailable. This report records the pre-publication checks for the 1.1.0b1 shadow beta; no active-control or stable release is implied.

CI workflow runs the same checks on Ubuntu for both HA/Python combinations. Remote CI status must be read from the PR; local test success is not represented as remote CI completion.
