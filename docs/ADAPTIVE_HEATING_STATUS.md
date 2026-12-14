# Adaptive heating implementation and verification

Base: `main` at `e5a5e130aa0067d67ee31a92134b2cc2c21e94da`.
Branch: `feature/adaptive-heating`. The 1.1.0b8 package is a read-only shadow beta, not an active-control or stable release. Config entry version, domain, HACS minimum and existing preset/unique IDs are preserved.

## Implemented behavior

- Off by default. Off does not load/save adaptive data, attach its collection listener, train, or make any new API call. Existing Cosa polling remains 15 seconds.
- Learning consumes successful raw coordinator updates. Unknown heating/connectivity remains unknown. Optimistic climate state is never a training input. Null/nonfinite/conflicting values are rejected; valid zero calibration/hysteresis values survive.
- Five-minute bins use time-weighted observed heat requests; gaps over 45 seconds break continuity and coverage below 80% is discarded. No claim about physical burner operation or energy use.
- Per-entry/account/endpoint hashed Store namespace, versioned numerical records, 30/60/90 day retention, 25,920 window and 8 MB payload bounds. Fits, decoding and serialization run in the executor. Writes batch at five minutes and flush on unload/shutdown. Corrupt data restarts observation safely. No historical control intent is replayed.
- Standard-library ridge RC fit with nonnegative physical coefficients, finite checks, time-ordered holdout, persistence comparison and optional 15/30/60 minute inertia. Fits are bounded to four weeks and at most hourly. Calibration/firmware/hysteresis changes invalidate the model.
- Readiness requires sample days, heating cycles, outdoor diversity, held-out 30/60 minute error limits and at least 20 scenario-matched prospective outcomes per horizon. Observed future requests used in holdout are not confused with prospective validation. Extrapolation or deteriorating prospective errors reduces readiness.
- Candidate `time`/`timestamp` fields support epoch seconds/milliseconds or timezone-aware ISO. Hourly points are sorted/deduplicated, interpolated only across gaps <=90 minutes, never extrapolated. Conflicting duplicates invalidate the series. A repeated forecast retains its first receipt time; retrieval does not prove the provider production time. Units/timestamp semantics remain **physically unverified**.
- Conditional 15/30/60/120 minute predictions assume the current request continues. ETA assumes continuous heating, stops at six hours and may be unknown. Forecast temperatures are stored as a Cosa forecast proxy at observation time, never retroactively relabeled as measured weather.
- Local weekly plan editor validates weekday/time/profile and duplicate transitions. HA's configured timezone is used, nonexistent DST wall times are skipped and repeated hours run once. An accepted local plan does not modify Cosa's native schedule.
- Latest-start preheat preview simulates waiting with heat off then continuous heat, using future hourly temperatures. It reports unreachable targets and a 180-minute maximum preview. It is a conditional scenario, not an exact prediction of Cosa's native switching.
- Measured post-off rise supports one-step hysteresis recommendations after enough completed episodes and model readiness. No negative tolerance or automatic permanent writes. MPC compares 13 bounded on-then-off scenarios with comfort and heat-request-time costs; it is not measured energy optimization.
- Habit suggestions require >=3 distinct matching weekdays in 28 days, explicitly attributed successful HA profile requests followed by matching raw read-back. AI, native schedule and external unknown changes are excluded. Suggestions are never applied to the weekly program automatically.
- Options, mode select, diagnostic/status/prediction sensors, always-false control readiness binary sensor, local recalculation, armed single-use local reset, TR/EN adaptive translations and allowlisted diagnostics.
- Existing API payloads and service routing remain unchanged. The adaptive gateway has no API object and denies every write, retry, restore and replay. Existing global Cosa services are never used by adaptive code.
- Existing 0.0 hysteresis companion values are preserved. Existing climate feature flags work on both tested HA versions. API payload/response logging was removed to avoid echoing identifiers or unexpected secrets.
- Two-version test workflow, lint/import checks and inspected runtime ZIP builder. Release asset upload uses `gh release upload` with job-scoped contents permission; release publication remains an explicit owner action.

## Scope that remains blocked or limited

| Area | Actual status | Evidence needed |
|---|---|---|
| Active preheat/early-stop/hysteresis writes | Unavailable, all commands denied | Physical, target-limited temporary override and independent rollback, supported heating/window schemas and firmware-specific limits |
| Native weekly schedule read/write | Unknown, not invented from `setSchedule` constant | Authorized anonymized response/request contract and device verification |
| Cosa report bootstrap | Provisional seed from observed sparse layout; separate unknown regime; never control-ready | Longer request periods and physical continuity/configuration still unverified |
| Legacy Recorder bootstrap | Optional bounded coverage inspection, not thermal training | Raw trusted regime, availability and request provenance; existing binary entities default missing data to false and targets can be optimistic |
| Forecast provider production freshness | Unknown; receipt and hourly coverage checked | Real anonymized Cosa forecast with documented time/unit semantics |
| Habit acceptance | Suggestions can be transcribed/edited in the approved local plan | Dedicated accept/reject/edit recommendation wizard is a future UI enhancement |
| Prediction uncertainty / house guarantees | No calibrated numeric interval or savings percentage | Real prospective distribution, broader beta observations and home-specific calibration |
| Real beta acceptance | Not performed | Owner-supervised shadow period and physical test evidence |
| HACS upgrade/downgrade on installed HA | Owner HA upgraded through b5; restart and initial report model confirmed. b6 upgrade being validated; downgrade remains untested | Separate downgrade test on an HA backup |

These boundaries are not represented as completed acceptance criteria. Local HA browser diagnostics were inspected in the owner’s authenticated session; no credentials were extracted. Automated HTTP tests use synthetic sessions. No real Cosa command, firmware experiment, existing release/tag overwrite or stable publication occurred.

## Test reproduction

Use an isolated environment for each matrix row:

```sh
uv pip install --python .venv/bin/python --exclude-newer 2025-12-15T00:00:00Z \
  -c tests/constraints.txt 'homeassistant==2024.1.0' pytest pytest-asyncio pytest-cov ruff
python -m pytest -q --cov=custom_components/cosa/adaptive --cov-report=term-missing
ruff check custom_components/cosa tests scripts
python -m compileall -q custom_components/cosa
python scripts/build_release.py --check
git diff --check
```

Matrix: HA 2024.1.0 / Python 3.12 and HA 2025.12.0 / Python 3.13. `pycares<5` is test-only compatibility for the old aiodns typed API. It does not modify integration requirements. Executor timing tests measure this development machine, not a low-resource HA appliance.

## Owner shadow validation (no active control)

1. Back up HA. Review this branch and the original specification. Keep current stable tag available for rollback.
2. Install the reviewed branch on a test HA instance, verify existing climate, preset, number and service entities before enabling learning.
3. Select **learning**, verify collecting/status diagnostics and that automatic API writes remains zero. Compare raw measured temperatures and request transitions with Store summaries.
4. Observe normal heating/cooling cycles and Cosa hourly forecasts. Collect an anonymized fixture without account, token, endpoint/place IDs or location.
5. Enable a local comfort plan and optional previews. Compare forecasts/ETA with actual subsequent observations for about two weeks or until adequate coverage; do not treat a fixed number of days as readiness.
6. Test window/unknown state, OFF/frozen, user changes, restart/reload, internet interruption and corrupted adaptive storage. Normal Cosa behavior must continue.
7. To delete only this model, arm the reset in options and press the reset button. Recorder, existing thermostat settings and automations must remain intact.
8. To roll back, select off, install the prior stable version and restart HA. The adaptive Store can remain unused; it does not alter legacy configuration. No automatic override requires restoration in this shadow implementation.

Active capability testing needs a separate reviewed implementation and explicit owner authorization. Verify read-back and cloud/device expiry while HA and internet are offline before enabling any automatic write. Do not use turbo or ventilation as a surrogate for a verified target-limited override.


## 1.1.0b4 report bootstrap update

The owner's real diagnostics confirmed `time`, `temperature`, `outsideTemperature`,
`targetTemperature`, `combiStateOn` and `pairLost`, with one-second old/new boiler
transition pairs. The earlier diagnostic outdoor count was wrong because it omitted
`outsideTemperature`; this is corrected. Report values remain local; tests use
synthetic data with that layout.

The new importer creates provisional five-minute windows with explicit interpolation
and matching-endpoint persistence assumptions. It does not prove event completeness,
past calibration, physical burner operation or model accuracy. A report seed always
has ready=false and is fitted separately from the current live regime. A current
live fit takes precedence. UTC overlap dedup prioritizes live data. The 90-day local
retention is not a claim that the Cosa API can return 90 days in one request.

Historical intervals require bounded room/weather brackets, two valid paired boiler
endpoints, stable known targets and plausible slopes. No extrapolation before/after
the final boiler/weather point, no unknown pairLost defaults, no missing outdoor
replacement. Reset/configuration cutoffs are persisted. Derived report windows do
not enter observed daily heat-request totals or hysteresis episode recommendations.


## 1.1.0b5/b6 initial model and continuous validation

The owner’s HA was upgraded to b5 through HACS and restarted. Runtime diagnostics
confirmed a provisional rate-baseline model seeded from 251 reconstructed report
windows, with 31 live windows at inspection, ready=false and automatic_api_writes=0.
The model does not identify house heat loss. Longer report request parameters and
physical rollback remain unverified. Retrospective scores change as the rolling
report changes and must not be advertised as prospective accuracy.

b6 enables all adaptive sensor defaults and migrates only integration-disabled
adaptive sensor registry entries. User-disabled and unrelated entries are preserved.
The feature mode remains off by default. Collection never depends on sensor state.
Completed prospective outcomes are retained for seven days / 400 records, with
strict allowlisting. Old schema-1 stores without this optional field still load;
invalid validation records are discarded without erasing thermal windows. Pending
predictions are not restored. Reset and known configuration changes clear evidence.

Published-forecast MAE includes changed heating scenarios; conditional readiness
uses the matched non-persistence subset only. Attributes include sample and matched
counts, signed bias, empirical P90 and persistence baseline. Model family is the
current live regime, source and kind; coefficients are recorded at each prediction.
No calibrated numerical confidence interval is claimed; overlapping five-minute
origins are not independent samples. Reload retains completed evidence, with new
predictions waiting for fresh observations. Active commands remain unavailable.
