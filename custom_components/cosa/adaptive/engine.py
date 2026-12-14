"""Entry-local shadow engine. No credentials, API calls, or control callbacks."""
from __future__ import annotations

import asyncio
from dataclasses import asdict, replace
from datetime import datetime, timezone
import logging
from statistics import mean
import time
from zoneinfo import ZoneInfo

from homeassistant.const import EVENT_HOMEASSISTANT_STOP

from .collector import Collector
from .comfort import Comfort
from .regulation import compare, coast
from .command_gateway import CommandGateway
from .forecast import Forecast, number
from .habits import suggestions
from .history import bootstrap
from .normalize import normalize
from .optimizer import preheat, mpc_preview
from .recommendations import hysteresis_suggestion
from .predictor import simulate, choose_baseline_predictions
from .safety import capabilities, control_blockers, ReturnObserver
from .schedule import next_transition, parse_plan
from .storage import AdaptiveStorage, MAX_WINDOWS
from .thermal_model import advance, estimate_heat_state
from .validation import family, summarize, MAX_RECORDS, MAX_AGE, LIMITS, MIN_MATCHES
from .report_history import reconstruct, merge, fit_initial, is_report

_LOGGER = logging.getLogger(__name__)


class AdaptiveEngine:
    def __init__(self, hass, entry, coordinator):
        self.hass, self.entry, self.coordinator = hass, entry, coordinator
        self.mode = entry.options.get('adaptive_mode', 'off')
        if self.mode not in ('off', 'learning'):
            self.mode = 'off'
        self.retention = entry.options.get('adaptive_retention', 90)
        if self.retention not in (30, 60, 90):
            self.retention = 90
        self.storage = AdaptiveStorage(hass, entry)
        self.collector = Collector()
        self.comfort = Comfort(entry.options.get('adaptive_comfort_tolerance', .2))
        self.gateway = CommandGateway()
        self.return_observer = ReturnObserver()
        self.windows, self.events, self.predictions = [], [], []
        self.outcomes = {30: [], 60: []}
        self.validation_records = []
        self.validation_summary = {}
        self._validation_revision = 0
        self.model = self.sample = self.forecast = None
        self.metrics = {'adaptive_status': 'disabled', 'adaptive_last_decision': 'disabled'}
        self.plan = {}
        self.recommendation = {}
        self.preview = self.comparison = self.coasting = None
        self.history = {'reason': 'disabled', 'imported_windows': 0}
        self.recorder_history = {'reason': 'disabled', 'rows': 0}
        self.model_source = None
        self.prediction_basis = {}
        self._last_report_import = 0
        self._report_reset_after = 0
        self._remove_listener = self._remove_stop = None
        self._task = self._bootstrap_task = None
        self._closed = False
        self._last_fit = 0
        self._last_prediction = 0
        self._forecast_rows = None
        self._pending_preference = None
        self.manual_sequence = 0
        self._q = 0.0
        self._segment = 0
        self._loaded_regime = None
        self._persisted_key = None
        self._cached_payload = {"schema": 1, "windows": [], "events": [], "predictions": []}

    async def start(self):
        if self.mode == 'off':
            return
        self.windows, self.events, self.predictions = await self.storage.load(time.time(), self.retention)
        self.comfort.restore(self.storage.comfort_data, time.time())
        self.validation_records = self.storage.validation_records
        self._report_reset_after = self.storage.history_reset_after
        live = [row for row in self.windows if not is_report(row)]
        if live:
            self._loaded_regime = live[-1].regime[:5]
        if live and len(live[-1].regime) == 6:
            self._segment = live[-1].regime[-1]
        self.metrics['adaptive_status'] = 'collecting'
        self._remove_listener = self.coordinator.async_add_listener(self.updated)
        self._remove_stop = self.hass.bus.async_listen_once(EVENT_HOMEASSISTANT_STOP, self._stop_event)
        self.updated()
        if self.entry.options.get('adaptive_history', False):
            self._bootstrap_task = self.hass.async_create_task(self._bootstrap())

    async def _bootstrap(self):
        self.recorder_history = await bootstrap(self.hass, self.entry)

    async def _stop_event(self, event):
        await self.stop()

    def updated(self):
        if self._closed or self.mode == 'off':
            return
        if not self.coordinator.last_update_success:
            self.validation_summary = {}
            self.prediction_basis = {}
            self.metrics = {'adaptive_status': 'unavailable', 'adaptive_last_decision': 'data_unavailable'}
            self.plan = {}
            self.preview = self.comparison = self.coasting = None
            self.recommendation = {}
            self.return_observer.gap()
            self.comfort.previous = None
            self.collector.reset()
            for prediction in self.predictions:
                prediction['scenario_valid'] = False
                prediction['continuity'] = False
            return
        # Consume every successful poll, even while a bounded fit runs in executor.
        now = time.time()
        data = self.coordinator.data or {}
        raw_forecast = data.get('forecast') or {}
        rows = raw_forecast.get('hourly') if isinstance(raw_forecast, dict) else None
        if self.forecast is None or rows != self._forecast_rows:
            self.forecast = Forecast(raw_forecast, now)
            # Keep an independent snapshot to detect in-place mutations.
            self._forecast_rows = [dict(row) if isinstance(row, dict) else row for row in rows[:192]] if isinstance(rows, list) else None
        previous = self.sample
        sample = normalize(data, now, self.forecast)
        last_regime = previous.regime[:5] if previous else self._loaded_regime
        changed = last_regime is not None and sample.regime != last_regime
        if changed:
            self._segment = now
        sample = replace(sample, regime=sample.regime + (self._segment,))
        self.sample = sample
        self.return_observer.observe(sample, data.get("endpoint") or {})
        if changed:
            self._q = 0.
            self.model = None
            self.model_source = None
            # A known configuration change invalidates historical seeds as well.
            self.windows = [row for row in self.windows if not is_report(row)]
            self._report_reset_after = now
            self.storage.history_reset_after = now
            self.outcomes = {30: [], 60: []}
            self.validation_records = []
            self._validation_revision += 1
            self.predictions = []
            self.plan = {}
            self._last_fit = 0
            self.gateway.invalidate()
        if previous and (sample.profile, sample.mode, sample.target) != (previous.profile, previous.mode, previous.target):
            self.gateway.invalidate()
            self.plan = {}
            self.events.append({'timestamp': now, 'profile': sample.profile,
                                'source': 'external_unknown', 'confirmed': False})
        if self._pending_preference:
            pref = self._pending_preference
            if now - pref['timestamp'] > 90:
                self._pending_preference = None
            elif sample.mode == 'manual' and sample.profile == pref['profile'] and sample.connected is True:
                if self.entry.options.get('adaptive_habits', False):
                    self.events.append({**pref, 'source': 'user_ha', 'confirmed': True})
                self._pending_preference = None
        for prediction in self.predictions:
            if prediction.get('evaluated'):
                continue
            if not sample.usable or (previous and now - previous.timestamp > 45):
                prediction['continuity'] = False
            if previous and (previous.heat, previous.mode, previous.profile, previous.target) != (
                    sample.heat, sample.mode, sample.profile, sample.target):
                prediction['scenario_valid'] = False
            difference = now - prediction['due']
            if difference > 45:
                prediction['evaluated'] = True
            elif difference >= 0 and sample.usable and prediction['continuity']:
                self.validation_records.append({
                    'issued': prediction['issued'], 'observed': now,
                    'horizon': prediction['horizon'],
                    'error': prediction['value'] - sample.indoor,
                    'candidate_error': prediction['candidate'] - sample.indoor,
                    'baseline_error': abs(sample.indoor - prediction['baseline']),
                    'scenario_matched': prediction['scenario_valid'],
                    'family': prediction['family'], 'coefficients': prediction['coefficients'],
                    'basis': prediction['basis'],
                })
                self._validation_revision += 1
                prediction['evaluated'] = True
        self.validation_records = [r for r in self.validation_records[-MAX_RECORDS:]
                                   if r['observed'] >= now - MAX_AGE]
        self.comfort.observe(sample)
        self.windows.extend(self.collector.push(sample))
        cutoff = now - self.retention * 86400
        self.windows = [row for row in self.windows[-MAX_WINDOWS:] if row.timestamp >= cutoff]
        self.events = [event for event in self.events[-1000:] if event['timestamp'] >= cutoff]
        self.predictions = self.predictions[-512:]
        if self.model and previous and 0 < now - previous.timestamp <= 45 and sample.heat is not None:
            _, self._q = advance(self.model, sample.indoor if sample.indoor is not None else 20, sample.outdoor if sample.outdoor is not None else 0,
                                  sample.heat, (now - previous.timestamp)/3600, self._q)
        self._publish(now)
        if self._task is None or self._task.done():
            self._task = self.hass.async_create_task(self._analyze())

    async def _analyze(self):
        try:
            now = time.time()
            retry = 300 if self.history.get('reason') == 'report_missing' else 1800
            if now - self._last_report_import >= retry:
                self._last_report_import = now
                data = self.coordinator.data or {}
                imported, report_info = await self.hass.async_add_executor_job(
                    reconstruct, data.get('reports'), now, self.retention)
                if self._closed:
                    return
                imported = [row for row in imported if row.timestamp > self._report_reset_after]
                self.windows = merge(self.windows, imported, now, self.retention)
                report_info['imported_windows'] = sum(is_report(row) for row in self.windows)
                self.history = report_info
            if self.windows and now - self._last_fit >= 3600:
                self._last_fit = now
                generation = self.gateway.generation
                # Until a new bin closes, the last live row can still be from the old settings.
                eligible = [row for row in self.windows if is_report(row) or row.regime == self.sample.regime]
                model, source = await self.hass.async_add_executor_job(fit_initial, eligible, now)
                if not self._closed and generation == self.gateway.generation:
                    if model is not None and (self.model is None or self.model.tau != model.tau):
                        self._q = estimate_heat_state(model, eligible)
                    self.model = model
                    self.model_source = source
                    self.history['seed_fit'] = {
                        'cosa_report_provisional': 'fitted', 'live': 'live_preferred',
                    }.get(source, 'insufficient_or_unphysical_fit')
                elif not self._closed:
                    self._last_fit = 0
            if not self._closed:
                self._publish(time.time())
                key = (int(now // 300), self._validation_revision, self._report_reset_after, len(self.windows), self.windows[0].timestamp if self.windows else None,
                       self.windows[-1].timestamp if self.windows else None,
                       len(self.events), self.events[-1]['timestamp'] if self.events else None)
                if key != self._persisted_key:
                    self._cached_payload = await self.hass.async_add_executor_job(
                        self.storage.payload, list(self.windows), list(self.events), [], list(self.validation_records), self.comfort.snapshot())
                    if not self._closed:
                        self._persisted_key = key
                        self.storage.schedule(lambda: self._cached_payload)
                # Notify entities through their own engine listener mechanism is unnecessary:
                # next coordinator poll publishes updated model metrics (<=15 seconds).
        except asyncio.CancelledError:
            raise
        except Exception:
            self.metrics['adaptive_status'] = 'degraded'
            self.metrics['adaptive_last_decision'] = 'analysis_failed'
            _LOGGER.warning('COSA adaptive analysis failed; observer remains read-only')

    def _publish(self, now):
        sample, model = self.sample, self.model
        self.preview = self.comparison = self.coasting = None
        self.recommendation = {}
        self.metrics = {'adaptive_status': 'collecting',
                        'adaptive_valid_samples': sum(not is_report(row) for row in self.windows),
                        'adaptive_history_samples': sum(is_report(row) for row in self.windows),
                        'adaptive_learning_days': len({int(row.timestamp // 86400) for row in self.windows}),
                        'adaptive_last_decision': 'model_not_ready',
                        'adaptive_model_quality': 'low',
                        'adaptive_validation_samples_30m': 0, 'adaptive_validation_samples_60m': 0}
        self.plan = {}
        self.prediction_basis = {}
        self.validation_summary = {}
        report = self.comfort.report(now)
        self.metrics['adaptive_observed_24h'] = report['observed_minutes']
        self.metrics['adaptive_comfort_24h'] = report['in_band_percent']
        self.metrics['adaptive_request_24h'] = report['request_minutes']
        if self.forecast:
            self.metrics['adaptive_forecast_age'] = max(0., (now - self.forecast.received) / 60)
        local = datetime.fromtimestamp(now, ZoneInfo(self.hass.config.time_zone))
        midnight = local.replace(hour=0, minute=0, second=0, microsecond=0).timestamp()
        today = [row for row in self.windows[-600:] if row.timestamp > midnight and not is_report(row)]
        self.metrics['adaptive_today_heat_request'] = sum(row.heat * row.coverage / 12 for row in today)
        self.metrics['adaptive_cycles_today'] = sum(a.heat < .2 and b.heat > .8 and b.timestamp - a.timestamp == 300
                                                   for a, b in zip(today, today[1:]))
        if not self.coordinator.last_update_success or sample is None or not sample.usable:
            self.metrics['adaptive_status'] = 'unavailable'
            self.metrics['adaptive_last_decision'] = 'data_unavailable'
            return
        if self.storage.reason:
            self.metrics['adaptive_last_decision'] = self.storage.reason
        if model is None:
            return
        self.validation_summary, self.outcomes = summarize(
            self.validation_records, family(sample, model, self.model_source), now)
        for horizon in (30, 60):
            self.metrics[f'adaptive_validation_samples_{horizon}m'] = self.validation_summary[horizon]['samples']
        weak = [h for h, s in self.validation_summary.items()
                if s['comparison'] == 'persistence']
        recent_ok = all(s['comparison'] == 'model' and s['comparison_mae'] <= LIMITS[h]
                        for h, s in self.validation_summary.items())
        prospective = all(len(self.outcomes[h]) >= MIN_MATCHES and mean(e for e, _ in self.outcomes[h]) <= limit
                          and mean(e for e, _ in self.outcomes[h]) < mean(b for _, b in self.outcomes[h])
                          for h, limit in LIMITS.items())
        extrapolating = not model.outdoor_min <= sample.outdoor <= model.outdoor_max
        ready = model.ready and prospective and recent_ok and not extrapolating
        self.metrics.update({'adaptive_status': 'ready' if ready else 'validating',
                             'adaptive_model_quality': 'medium' if ready else 'low',
                             'adaptive_heat_loss': model.a if model.kind == 'rc' else None,
                             'adaptive_model_kind': model.kind,
                             'adaptive_response_delay': model.tau * 60,
                             'adaptive_heating_rate': model.a * (sample.outdoor - sample.indoor) + model.b + model.c,
                             'adaptive_cooling_rate': model.a * (sample.outdoor - sample.indoor) + model.c,
                             'adaptive_mae_30m': self.validation_summary[30]['mae'],
                             'adaptive_mae_60m': self.validation_summary[60]['mae']})
        if (extrapolating or weak or any(s['comparison_samples'] >= MIN_MATCHES
                                        and s['comparison_mae'] > LIMITS[h]
                                        for h, s in self.validation_summary.items())
                or (all(len(self.outcomes[h]) >= MIN_MATCHES for h in LIMITS) and not prospective)):
            self.metrics['adaptive_status'] = 'degraded'
        values, _ = simulate(model, self.forecast, now, sample.indoor, float(sample.heat), 120, q=self._q)
        candidates = values.copy()
        values, self.prediction_basis = choose_baseline_predictions(model, values, sample.indoor, self.validation_summary)
        for horizon in (15, 30, 60, 120):
            self.metrics[f'adaptive_prediction_{horizon}m'] = values.get(horizon)
        _, eta = simulate(model, self.forecast, now, sample.indoor, 1.0, 360, sample.target, self._q)
        if (model.kind == 'rate_baseline' or self.metrics['adaptive_status'] == 'degraded') and eta != 0:
            eta = None
        self.metrics['adaptive_time_to_target'] = eta
        if self.entry.options.get('adaptive_hysteresis', False):
            self.recommendation = hysteresis_suggestion(sample, [row for row in self.windows[-2016:] if not is_report(row)], self.events, ready)
            self.metrics['adaptive_inertia'] = self.recommendation.get('observed_inertia')
            self.metrics['adaptive_hysteresis_suggestion'] = self.recommendation['reason']
        tolerance = self.entry.options.get('adaptive_comfort_tolerance', .2)
        early = self.entry.options.get('adaptive_early_stop', False)
        self.comparison = compare(model, self.forecast, now, sample, self._q, tolerance)
        if early and ready and sample.target is not None and model.kind == 'rc':
            self.preview = mpc_preview(model, self.forecast, now, sample.indoor, sample.target,
                                       tolerance, self.entry.options.get('adaptive_strategy', 'balanced'), self._q)
            if self.preview is None:
                self.preview = {'control_allowed': False, 'reason': 'no_valid_comfort_preview'}
        if now - self._last_prediction >= 300:
            self._last_prediction = now
            for horizon in (30, 60):
                if horizon in values:
                    self.predictions.append({'issued': now, 'due': now + horizon * 60, 'value': values[horizon], 'candidate': candidates[horizon],
                                             'family': family(sample, model, self.model_source),
                                             'coefficients': [model.a, model.b, model.c, model.tau],
                                             'basis': self.prediction_basis[horizon], 'continuity': True,
                                             'baseline': sample.indoor, 'horizon': horizon,
                                             'scenario_valid': True, 'evaluated': False})
        self.metrics['adaptive_last_decision'] = 'active_control_unavailable' if ready else 'model_not_ready'
        anticipate = self.entry.options.get('adaptive_preheat', False)
        if (anticipate or early) and model.kind == 'rc':
            plan = parse_plan(self.entry.options.get('adaptive_plan', ''))
            transition = next_transition(plan, now, self.hass.config.time_zone)
            if transition:
                comfort, profile = transition
                target = number(self.coordinator.data.get('endpoint', {}).get(profile + 'Temperature'), 5, 32)
                if target is not None and early and ready:
                    self.coasting = coast(model, self.forecast, now, sample, self._q, comfort, target, tolerance)
                    if self.coasting:
                        self.metrics['adaptive_coast_start'] = datetime.fromtimestamp(self.coasting['stop'], timezone.utc)
                if target is not None and anticipate and ready:
                    self.plan = preheat(model, self.forecast, now, sample.indoor, sample.target,
                                        comfort, target, self.entry.options.get('adaptive_max_preheat', 180), self._q, tolerance)
                    self.metrics['adaptive_next_comfort'] = datetime.fromtimestamp(comfort, timezone.utc)
                    if 'start' in self.plan:
                        self.metrics['adaptive_next_preheat'] = datetime.fromtimestamp(self.plan['start'], timezone.utc)
                    self.metrics['adaptive_last_decision'] = self.plan['reason']
        if weak:
            self.metrics['adaptive_last_decision'] = 'fallback_both' if len(weak) == 2 else f'fallback_{weak[0]}'
        elif self.metrics['adaptive_status'] == 'degraded':
            self.metrics['adaptive_last_decision'] = 'outside_range' if extrapolating else 'forecast_error'
        if self.storage.reason:
            self.metrics['adaptive_last_decision'] = self.storage.reason
        self.metrics['adaptive_habit_suggestion'] = len(suggestions(self.events, self.hass.config.time_zone, now)) if self.entry.options.get('adaptive_habits') else None

    def manual_requested(self):
        self.manual_sequence += 1
        if self.return_observer.pending:
            self.return_observer.gap()
        self.gateway.invalidate()
        self._pending_preference = None
        self.plan = {}
        self.preview = self.comparison = self.coasting = None
        for key in ('adaptive_next_preheat', 'adaptive_coast_start', 'adaptive_next_comfort'):
            self.metrics.pop(key, None)

    def manual_confirmable(self, profile):
        if self.mode != 'off' and profile in ('home', 'sleep', 'away', 'custom'):
            self._pending_preference = {'timestamp': time.time(), 'profile': profile}

    async def _payload(self):
        return await self.hass.async_add_executor_job(self.storage.payload, list(self.windows), list(self.events), [], list(self.validation_records), self.comfort.snapshot())

    async def recalculate(self):
        """Analyze existing measurements; a button press is not a new observation."""
        if self.mode == 'off' or self._closed:
            return
        if self._task and not self._task.done():
            await self._task
        self._last_fit = 0
        self._task = self.hass.async_create_task(self._analyze())
        await self._task

    async def reset(self):
        self.manual_requested()
        self.comfort = Comfort(self.comfort.tolerance)
        self.return_observer = ReturnObserver()
        if self._task and not self._task.done():
            self._task.cancel()
            await asyncio.gather(self._task, return_exceptions=True)
        self.windows, self.events, self.predictions = [], [], []
        self.outcomes = {30: [], 60: []}
        self.validation_records = []
        self.validation_summary = {}
        self._validation_revision += 1
        self.model = None
        self._q = 0.
        self.collector.reset()
        self._last_fit = 0
        self._loaded_regime = None
        self._report_reset_after = time.time()
        self.storage.history_reset_after = self._report_reset_after
        self._last_report_import = 0
        self.model_source = None
        self.history = {'reason': 'reset', 'imported_windows': 0}
        self.storage.reason = None
        if self.mode != 'off':
            await self.storage.save(await self._payload())
            self.updated()
        else:
            await self.storage.save(await self._payload())

    async def stop(self):
        if self._closed:
            return
        self._closed = True
        for remove in (self._remove_listener, self._remove_stop):
            if remove:
                remove()
        tasks = [task for task in (self._task, self._bootstrap_task) if task and not task.done()]
        for task in tasks:
            task.cancel()
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)
        if self.mode != 'off':
            try:
                await self.storage.save(await self._payload())
            except Exception:
                _LOGGER.warning('COSA adaptive storage could not be saved')

    def diagnostics(self):
        return {'mode': self.mode, 'metrics': {k: v.isoformat() if isinstance(v, datetime) else v for k, v in self.metrics.items()},
                'comfort_24h': self.comfort.report(time.time()),
                'timer_readback': self.return_observer.status,
                'capabilities': capabilities(), 'blockers': control_blockers(self.sample),
                'history': self.history, 'recorder_history': self.recorder_history, 'model_source': self.model_source, 'model': asdict(self.model) if self.model else None,
                'prospective_counts': {str(h): data['samples'] for h, data in self.validation_summary.items()},
                'prospective_validation': self.validation_summary,
                'validation_storage': self.storage.validation_reason or 'ok',
                'automatic_api_writes': 0, 'recommendation': self.recommendation,
                'regulation_preview': self.comparison, 'coast_preview': self.coasting,
                'mpc_preview': self.preview, 'plan': self.plan,
                'prediction_basis': self.prediction_basis,
                'habit_suggestions': suggestions(self.events, self.hass.config.time_zone, time.time())
                if self.entry.options.get('adaptive_habits') else []}
