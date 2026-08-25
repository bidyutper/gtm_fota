import utime
from usr.utils.logger import get_logger
import usr.config.settings as config
from usr.hal.gnss import (
	init_gnss, get_real_gps_data, sync_system_time_from_gps, get_tracker_datetime,
)
from usr.hal.accelerometer import init_accelerometer
from usr.hal.sos import init_sos_gpio, set_alarm_handlers
from usr.hal.power import (
	init_power_management, configure_cellular_psm,
	acquire_wakelock, release_wakelock, calculate_adaptive_sleep,
)
from usr.network.connection import (
	init_gt06, connect_to_server, disconnect_from_server,
	check_data_service_cached, check_idle_disconnect, get_gt06,
	is_server_cooldown_active,
	reset_server_cooldown,
)
from usr.network.reporter import (
	send_live_location, upload_stored_points, send_sos_alarm, clear_sos_alarm,
	send_low_battery_alarm, clear_low_battery_alarm,
)
from usr.network.device_status import (
	set_gt06_device_status, wait_for_network,
	get_battery_voltage_level, get_battery_level_stable, get_gsm_signal_strength,
)
from usr.storage.gps_storage import GPSStorage
from usr.tracker import state
from usr.cellular import sms_handler as _sms_handler
from usr.hal import low_battery_monitor
logger = get_logger('loop')
def create_fallback_location_data(use_last_location=True, forced_ts=None):
	timestamp = forced_ts if forced_ts else get_tracker_datetime(None)
	if use_last_location:
		storage  = state.gps_storage if hasattr(state, 'gps_storage') else None
		last_loc = storage.load_last_location() if storage else None
		if last_loc:
			stale = _is_last_location_stale(last_loc)
			if stale:
				activity_tracker = state.get_activity_tracker()
				is_moving = (activity_tracker is not None and
							 not activity_tracker.is_idle())
				if is_moving:
					logger.warn(
						'last_location is stale and device is moving — '
						'using zero coords to avoid ghost position')
					return create_fallback_location_data(
						use_last_location=False, forced_ts=forced_ts)
			logger.mpu('Using last stored location: {:.6f}, {:.6f}'.format(
				last_loc['latitude'], last_loc['longitude']))
			last_loc['gps_datetime'] = timestamp
			last_loc['is_fallback']  = True
			last_loc['fallback_type'] = 'last_location'
			return last_loc
		else:
			logger.warn('No last location, using config fallback')
			return {
				'gps_datetime': timestamp,
				'latitude':     config.FALLBACK_LATITUDE,
				'longitude':    config.FALLBACK_LONGITUDE,
				'satellites': 0, 'altitude': 0, 'speed': 0, 'course': 0,
				'lat_dir': 'N', 'lon_dir': 'E', 'fix_quality': 0,
				'is_fallback': True, 'fallback_type': 'config_default',
			}
	else:
		logger.mpu('Using zero coordinates (moving without GPS)')
		return {
			'gps_datetime': timestamp,
			'latitude': 0.0, 'longitude': 0.0,
			'satellites': 0, 'altitude': 0, 'speed': 0, 'course': 0,
			'lat_dir': 'N', 'lon_dir': 'E', 'fix_quality': 0,
			'is_fallback': True, 'fallback_type': 'zero_coords_moving',
		}
def _is_last_location_stale(last_loc):
	try:
		saved_at = last_loc.get('saved_at', '')
		if not saved_at or len(saved_at) != 12 or not saved_at.isdigit():
			return False
		day    = int(saved_at[0:2])
		month  = int(saved_at[2:4])
		year   = 2000 + int(saved_at[4:6])
		hour   = int(saved_at[6:8])
		minute = int(saved_at[8:10])
		second = int(saved_at[10:12])
		saved_epoch = utime.mktime((year, month, day, hour, minute, second, 0, 0))
		age_secs    = utime.time() - saved_epoch
		max_age     = getattr(config, 'FALLBACK_MAX_AGE_SECS', 300)
		if age_secs > max_age:
			logger.warn('last_location is {}s old (max {})'.format(age_secs, max_age))
			return True
		return False
	except Exception:
		return False
def startup_registration():
	logger.battery('=' * 60)
	logger.battery('STARTUP REGISTRATION')
	logger.battery('=' * 60)
	try:
		if not connect_to_server():
			logger.error('Startup registration failed – cannot connect')
			return False
		logger.battery('Device registered with server')
		gt06_obj = get_gt06()
		try:
			_, real_voltage_level = get_battery_voltage_level(config)
			_, real_gsm_signal = get_gsm_signal_strength(config)
			from usr.hal import led_manager
			real_charge_state = led_manager.get_charge_state()
			logger.battery('Read real values: Battery={}/6, Signal={}/4, Charge={}'.format(
				real_voltage_level, real_gsm_signal, real_charge_state))
		except Exception as e:
			logger.warn('Failed to read real values, using defaults: {}'.format(e))
			real_voltage_level = config.DEFAULT_VOLTAGE_LEVEL
			real_gsm_signal = config.DEFAULT_GSM_SIGNAL
			real_charge_state = config.DEFAULT_CHARGE
		device_status = {
			'defend':        config.DEFAULT_DEFEND,
			'charge':        real_charge_state,
			'alarm':         config.DEFAULT_ALARM,
			'gps':           0,
			'power':         config.DEFAULT_POWER,
			'voltage_level': real_voltage_level,
			'gsm_signal':    real_gsm_signal,
		}
		gt06_obj.set_device_status(**device_status)
		gt06_obj.report_device_status()
		logger.battery('Initial status sent: Battery={}/6, Signal={}/4, Charge={}'.format(
			real_voltage_level, real_gsm_signal, real_charge_state))
		utime.sleep(2)
		disconnect_from_server()
		logger.battery('=' * 60)
		logger.battery('STARTUP REGISTRATION COMPLETE')
		logger.battery('=' * 60)
		return True
	except Exception as e:
		logger.error('Startup registration error: {}'.format(e))
		try:
			disconnect_from_server()
		except Exception:
			pass
		return False
def gt06_interval_tracking(interval=None):
	if interval is None:
		interval = config.GPS_REPORT_INTERVAL
	gps_storage      = state.gps_storage
	activity_tracker = state.activity_tracker
	last_report_time    = 0
	last_history_upload = 0
	_cycle_fallback_stored = False
	_LOW_BAT_LEVEL    = getattr(config, 'LOW_BATTERY_SUSPEND_LEVEL',   0)
	_LOW_BAT_CONFIRMS = getattr(config, 'LOW_BATTERY_CONFIRM_SAMPLES', 3)
	_low_bat_count    = 0
	_battery_suspended = False
	logger.info('GT06 Enhanced Tracker Running (v3.4.0 SOS Persist)')
	logger.info('Interval: {}s | Max Buffer: {} pts'.format(interval, config.MAX_BUFFER_POINTS))
	logger.battery('BATTERY OPTIMIZATION ACTIVE – connect-on-demand')
	if activity_tracker:
		logger.mpu('ACCELEROMETER ACTIVE ({})'.format(
			getattr(config, 'ACCELEROMETER_TYPE', 'MPU6050')))
	stats = gps_storage.get_buffer_stats()
	logger.info('Buffer: {}/{} pts ({:.1f}% full)'.format(
		stats['total_points'], stats['max_points'], stats['utilization']))
	while True:
		try:
			utime.setTimeZone(0)
			is_online = check_data_service_cached()
			if not state.get_time_synced():
				cur = state.get_gps()
				if cur and 'gps_datetime' in cur and not cur.get('is_fallback', False):
					_, _, jump_secs = sync_system_time_from_gps(cur['gps_datetime'])
					state.set_time_synced(True)
					state.set_clock_uncertain(False)
					_threshold = getattr(config, 'GPS_BACKWARD_JUMP_THRESHOLD', 60)
					if jump_secs is not None and jump_secs < -_threshold:
						logger.warn('Time jumped backwards by {}s (>{}) — resetting cycle'.format(
							abs(jump_secs), _threshold))
						last_report_time    = 0
						last_history_upload = 0
						reset_server_cooldown()
					elif jump_secs is not None and jump_secs < 0:
						logger.info('Minor backward drift {}s — no cycle reset'.format(
							abs(jump_secs)))
			now = utime.time()
			if now - last_report_time >= interval:
				logger.info('--- Live GPS Report Cycle ---')
				_, _batt_level = get_battery_level_stable(config)
				if _batt_level <= _LOW_BAT_LEVEL:
					_low_bat_count += 1
					if _low_bat_count >= _LOW_BAT_CONFIRMS:
						if not _battery_suspended:
							logger.warn(
								'LOW BATTERY: level={}/6 confirmed {} consecutive cycles – '
								'suspending GPS TX to protect device'.format(
									_batt_level, _low_bat_count))
							_battery_suspended = True
						else:
							logger.battery(
								'Battery still critical (level={}/6) – GPS TX suspended'.format(
									_batt_level))
					else:
						logger.warn(
							'LOW BATTERY WARNING: level={}/6 ({}/{} confirms to suspend)'.format(
								_batt_level, _low_bat_count, _LOW_BAT_CONFIRMS))
				else:
					if _battery_suspended:
						logger.battery(
							'Battery recovered: level={}/6 – resuming GPS TX'.format(_batt_level))
					_battery_suspended = False
					_low_bat_count     = 0
				if getattr(config,'LOW_BATTERY_ALARM_ENABLE',False):
					try:
						is_alarm,batt_mv,batt_level=low_battery_monitor.check_low_battery(config)
						if is_alarm:logger.battery('Low battery alarm active: {}mV (Level {}/6)'.format(batt_mv,batt_level))
					except Exception as e:logger.error('Low battery check error: {}'.format(e))
				if _battery_suspended:
					logger.battery('GPS TX skipped (battery suspended) – next check in {}s'.format(interval))
					last_report_time = now
				else:
					prev_gps     = state.get_gps()
					had_real_fix = prev_gps and not prev_gps.get('is_fallback', False)
					cycle_boundary_ts = get_tracker_datetime(None)
					logger.debug('Cycle boundary ts: {}'.format(cycle_boundary_ts))
					timeout = (getattr(config, 'GPS_REACQ_TIMEOUT', 15)
							   if had_real_fix else config.GPS_FIX_TIMEOUT)
					gps_data = get_real_gps_data(
						config, gps_storage, prev_gps,
						timeout=timeout, force_refresh=True,
					)
					if gps_data and not gps_data.get('is_fallback', False):
						_stale_max = getattr(config, 'GPS_STALE_FIX_MAX_AGE_SECS', 35)
						if _stale_max > 0:
							_fix_ts = gps_data.get('gps_datetime', '')
							_f_ep   = gps_storage._timestamp_to_epoch(_fix_ts) if _fix_ts else None
							_b_ep   = gps_storage._timestamp_to_epoch(cycle_boundary_ts) if cycle_boundary_ts else None
							if _f_ep and _b_ep:
								_fix_age = int(_b_ep - _f_ep)
								if _fix_age > _stale_max:
									logger.warn(
										'Stale GNSS fix: age={}s > {}s — '
										'keeping coords, correcting timestamp to boundary {}'.format(
											_fix_age, _stale_max, cycle_boundary_ts))
									gps_data['gps_datetime'] = cycle_boundary_ts
					_cycle_fallback_stored = False
					if gps_data:
						state.set_gps(gps_data)
						if is_online:
							logger.info('Sending live location...')
							acquire_wakelock('LIVE_TX')
							try:
								success = send_live_location(
									config, gps_data, gps_storage, state.get_gps())
							finally:
								release_wakelock('LIVE_TX')
							if not success:
								logger.warn('Live send failed, storing to buffer')
								_store_gps_with_status(gps_data, gps_storage)
								_log_buffer(gps_storage)
							else:
								if _cycle_fallback_stored:
									removed = gps_storage.remove_tail_point_within_window(
										gps_data.get('gps_datetime', ''),
										window_secs=getattr(
											config,
											'LIVE_BUFFER_COLLISION_WINDOW_SECS', 60))
									if removed:
										logger.info(
											'Retroactively removed same-cycle fallback '
											'from buffer — real GPS fix already sent live')
									_cycle_fallback_stored = False
						else:
							logger.warn('Offline – storing GPS point')
							_store_gps_with_status(gps_data, gps_storage)
							_log_buffer(gps_storage)
					else:
						logger.warn('No GPS fix for this cycle')
						if activity_tracker:
							activity_tracker.update()
							is_idle = activity_tracker.is_idle()
							logger.mpu('Accelerometer: {} (g={:.3f})'.format(
								activity_tracker.get_state_name(), activity_tracker.last_g))
							if is_idle:
								logger.mpu('Device IDLE – sending last stored location')
								gps_data = create_fallback_location_data(
									use_last_location=True,
									forced_ts=cycle_boundary_ts)
							else:
								logger.mpu('Device MOVING – sending zero coordinates')
								gps_data = create_fallback_location_data(
									use_last_location=False,
									forced_ts=cycle_boundary_ts)
						else:
							logger.warn('Accelerometer unavailable – sending zero coordinates')
							gps_data = create_fallback_location_data(
								use_last_location=False,
								forced_ts=cycle_boundary_ts)
						if gps_data:
							state.set_gps(gps_data)
							if is_online:
								logger.info('Sending fallback location...')
								acquire_wakelock('FALLBACK_TX')
								try:
									success = send_live_location(
										config, gps_data, gps_storage, state.get_gps())
								finally:
									release_wakelock('FALLBACK_TX')
								if not success:
									if state.get_clock_uncertain():
										logger.warn(
											'Clock uncertain — skipping buffer store of '
											'fallback point to prevent ghost-timestamp entry')
									else:
										logger.warn('Send failed, storing fallback to buffer')
										_store_gps_with_status(gps_data, gps_storage)
										_log_buffer(gps_storage)
										_cycle_fallback_stored = True
							else:
								if state.get_clock_uncertain():
									logger.warn(
										'Clock uncertain — skipping offline buffer store '
										'of fallback point')
								else:
									logger.warn('Offline – storing fallback location')
									_store_gps_with_status(gps_data, gps_storage)
									_log_buffer(gps_storage)
									_cycle_fallback_stored = True
					last_report_time = now
			if (not _battery_suspended
					and is_online
					and not is_server_cooldown_active()):
				_pending = gps_storage.get_pending_alarm_events()
				if _pending:
					logger.warn('Standalone alarm drain: {} pending SOS event(s)'.format(
						len(_pending)))
					acquire_wakelock('ALARM_DRAIN')
					try:
						from usr.network.reporter import drain_alarm_queue
						from usr.network.connection import connect_to_server, disconnect_from_server
						if connect_to_server():
							drain_alarm_queue(config, gps_storage)
							disconnect_from_server()
						else:
							logger.warn('Alarm drain: cannot connect, will retry next cycle')
					except Exception as _e:
						logger.error('Alarm drain error: {}'.format(_e))
					finally:
						release_wakelock('ALARM_DRAIN')
			if (not _battery_suspended
					and is_online
					and gps_storage.has_stored_points()
					and not is_server_cooldown_active()):
				time_until_next = interval - (now - last_report_time)
				if time_until_next > config.HISTORICAL_UPLOAD_SAFETY_BUFFER:
					if now - last_history_upload >= config.HISTORICAL_UPLOAD_THROTTLE:
						logger.info('--- Historical Data Upload ---')
						acquire_wakelock('HISTORICAL_UPLOAD')
						try:
							uploaded = upload_stored_points(config, gps_storage)
						finally:
							release_wakelock('HISTORICAL_UPLOAD')
						last_history_upload = now
						if uploaded > 0:
							stats = gps_storage.get_buffer_stats()
							logger.info('Remaining buffer: {} points'.format(stats['total_points']))
			check_idle_disconnect(idle_timeout=30)
			time_until_next = interval - (now - last_report_time)
			sleep_s = calculate_adaptive_sleep(
				time_until_next,
				gps_fix_timeout=config.GPS_FIX_TIMEOUT,
				gps_report_interval=interval,
			)
			utime.sleep(sleep_s)
		except Exception as e:
			logger.error('Runtime error: {}'.format(e))
			try:
				disconnect_from_server()
			except Exception:
				pass
			utime.sleep(5)
def _store_gps_with_status(gps_data, gps_storage):
	try:
		_, voltage_level = get_battery_voltage_level(config)
		_, gsm_signal    = get_gsm_signal_strength(config)
		gps_data['voltage_level'] = voltage_level
		gps_data['gsm_signal']    = gsm_signal
		logger.battery('Stamping store: battery={}/6  signal={}/4'.format(
			voltage_level, gsm_signal))
	except Exception as e:
		logger.warn('Device status stamp failed ({}), using defaults'.format(e))
		gps_data.setdefault('voltage_level', config.DEFAULT_VOLTAGE_LEVEL)
		gps_data.setdefault('gsm_signal',    config.DEFAULT_GSM_SIGNAL)
	return gps_storage.store_gps_point(gps_data)
def _log_buffer(gps_storage):
	stats = gps_storage.get_buffer_stats()
	logger.info('Buffer: {}/{} pts ({:.1f}% full)'.format(
		stats['total_points'], stats['max_points'], stats['utilization']))
def start_tracker():
	logger.info('=' * 60)
	logger.info('GT06 TRACKER v3.4.0 FOTA READY')
	logger.info('=' * 60)
	init_power_management()
	configure_cellular_psm()
	from usr.hal import led_manager
	led_manager.init_leds()
	if hasattr(config, 'get_config_summary'):
		print(config.get_config_summary())
	is_valid, errors = config.validate_config()
	if not is_valid:
		for err in errors:
			logger.error('Config error: {}'.format(err))
		logger.warn('Continuing with invalid config — tracker may not work correctly!')
	logger.info('Initializing GPS storage manager...')
	gps_storage = GPSStorage(logger)
	state.gps_storage = gps_storage
	storage_info = gps_storage.get_storage_info()
	logger.info('Storage initialized:')
	logger.info('  last_location.json : {}'.format(storage_info['files_exist']['last_location']))
	logger.info('  gps_buffer.dat     : {}'.format(storage_info['files_exist']['buffer_data']))
	logger.info('  gps_buffer.idx     : {}'.format(storage_info['files_exist']['buffer_index']))
	if storage_info['buffer_stats']:
		logger.info('  Stored points      : {}'.format(storage_info['buffer_stats']['total_points']))
	if storage_info.get('alarm_stats'):
		_as = storage_info['alarm_stats']
		if _as['pending_events'] > 0:
			logger.warn('  Pending SOS alarms : {}/{} (will drain on next connect)'.format(
				_as['pending_events'], _as['max_events']))
		else:
			logger.info('  Pending SOS alarms : 0/{}'.format(_as['max_events']))
	init_gnss(config)
	utime.sleep(2)
	init_sos_gpio(config)
	set_alarm_handlers(
		on_triggered=lambda storage: send_sos_alarm(config, state.get_gps(), storage),
		on_released=lambda:          clear_sos_alarm(config, state.get_gps()),
		storage=gps_storage,
	)
	if getattr(config,'LOW_BATTERY_ALARM_ENABLE',False):
		logger.info('Low battery alarm ENABLED (threshold={}mV, recovery={}mV, cooldown=300s)'.format(getattr(config,'LOW_BATTERY_ALARM_VOLTAGE_MV',3400),getattr(config,'LOW_BATTERY_RECOVERY_VOLTAGE_MV',3600)))
		def on_low_batt_trigger(voltage_mv,voltage_level):
			logger.warn('LOW BATTERY ALARM: {}mV (Level {}/6)'.format(voltage_mv,voltage_level))
			try:from usr.hal import led_manager as _lm;_lm.low_battery_periodic_start()
			except Exception as e:logger.warn('Low battery LED periodic start failed: {}'.format(e))
			try:
				success=send_low_battery_alarm(config,state.get_gps(),voltage_mv,gps_storage)
				if success:logger.warn('Low battery alarm sent (code 3)')
				else:logger.error('Low battery alarm send failed')
			except Exception as e:logger.error('Low battery alarm error: {}'.format(e))
		def on_low_batt_clear(voltage_mv,voltage_level):
			logger.info('Battery recovered: {}mV (Level {}/6)'.format(voltage_mv,voltage_level))
			try:from usr.hal import led_manager as _lm;_lm.low_battery_periodic_stop()
			except Exception as e:logger.warn('Low battery LED periodic stop failed: {}'.format(e))
			try:clear_low_battery_alarm(config,state.get_gps());logger.info('Low battery alarm cleared')
			except Exception as e:logger.error('Low battery clear error: {}'.format(e))
		low_battery_monitor.set_low_battery_handlers(on_triggered=on_low_batt_trigger,on_cleared=on_low_batt_clear)
	else:logger.info('Low battery alarm DISABLED')
	logger.info('=' * 60)
	sensor, tracker = init_accelerometer(config)
	state.set_activity_tracker(sensor, tracker)
	logger.info('=' * 60)
	utime.sleep(1)
	if not wait_for_network(config):
		logger.error('Network unavailable, continuing anyway...')
	utime.setTimeZone(0)
	_t = utime.localtime()
	logger.info('System clock UTC: {:04d}-{:02d}-{:02d} {:02d}:{:02d}:{:02d}'.format(
		_t[0], _t[1], _t[2], _t[3], _t[4], _t[5]))
	min_year = getattr(config, 'GNSS_MIN_VALID_YEAR', 2024)
	if _t[0] < min_year:
		logger.warn(
			'System clock year {} < {} — RTC may have reset to epoch. '
			'Setting clock_uncertain=True until GPS sync.'.format(_t[0], min_year))
		state.set_clock_uncertain(True)
	else:
		state.set_clock_uncertain(False)
	logger.info('Initializing SMS handler...')
	_sms_handler.init_sms(logger, state.tracker_state)
	logger.battery('Initializing GT06 in battery-saving mode...')
	gt06_obj = init_gt06(config)
	set_gt06_device_status(gt06_obj, config, None)
	logger.battery('GT06 ready (will connect on-demand)')
	utime.sleep(1)
	startup_registration()
	logger.info('=' * 60)
	logger.info('ENTERING TRACKING MODE')
	logger.info('=' * 60)
	gt06_interval_tracking()