_R='LOW_BATTERY_ALARM_ENABLE'
_Q='utilization'
_P='max_points'
_O='Buffer: {}/{} pts ({:.1f}% full)'
_N='last_location'
_M='gsm_signal'
_L='voltage_level'
_K='course'
_J='total_points'
_I='speed'
_H='is_fallback'
_G='longitude'
_F='gps_datetime'
_E='latitude'
_D='='
_C=None
_B=True
_A=False
import utime,math
from usr.utils.logger import get_logger
import usr.config.settings as config
from usr.hal.gnss import init_gnss,get_real_gps_data,sync_system_time_from_gps,get_tracker_datetime
from usr.hal.accelerometer import init_accelerometer
from usr.hal.sos import init_sos_gpio,set_alarm_handlers
from usr.hal.power import init_power_management,configure_cellular_psm,acquire_wakelock,release_wakelock,calculate_adaptive_sleep
from usr.network.connection import init_gt06,connect_to_server,disconnect_from_server,check_data_service_cached,check_idle_disconnect,get_gt06,is_server_cooldown_active,reset_server_cooldown
from usr.network.reporter import send_live_location,upload_stored_points,send_sos_alarm,clear_sos_alarm,send_low_battery_alarm,clear_low_battery_alarm
from usr.network.device_status import set_gt06_device_status,wait_for_network,get_battery_voltage_level,get_battery_level_stable,get_gsm_signal_strength
from usr.storage.gps_storage import GPSStorage
from usr.tracker import state
from usr.cellular import sms_handler as _sms_handler
from usr.hal import low_battery_monitor
logger=get_logger('loop')
def create_fallback_location_data(use_last_location=_B,forced_ts=_C):
	F='fix_quality';E='lon_dir';D='lat_dir';C='altitude';B='satellites';A='fallback_type';timestamp=forced_ts if forced_ts else get_tracker_datetime(_C)
	if use_last_location:
		storage=state.gps_storage if hasattr(state,'gps_storage')else _C;last_loc=storage.load_last_location()if storage else _C
		if last_loc:
			stale=_is_last_location_stale(last_loc)
			if stale:
				activity_tracker=state.get_activity_tracker();is_moving=activity_tracker is not _C and not activity_tracker.is_idle()
				if is_moving:logger.warn('last_location is stale and device is moving — using zero coords to avoid ghost position');return create_fallback_location_data(use_last_location=_A,forced_ts=forced_ts)
			logger.mpu('Using last stored location: {:.6f}, {:.6f}'.format(last_loc[_E],last_loc[_G]));last_loc[_F]=timestamp;last_loc[_H]=_B;last_loc[A]=_N;return last_loc
		else:logger.warn('No last location, using config fallback');return{_F:timestamp,_E:config.FALLBACK_LATITUDE,_G:config.FALLBACK_LONGITUDE,B:0,C:0,_I:0,_K:0,D:'N',E:'E',F:0,_H:_B,A:'config_default'}
	else:logger.mpu('Using zero coordinates (moving without GPS)');return{_F:timestamp,_E:.0,_G:.0,B:0,C:0,_I:0,_K:0,D:'N',E:'E',F:0,_H:_B,A:'zero_coords_moving'}
def _is_last_location_stale(last_loc):
	try:
		saved_at=last_loc.get('saved_at','')
		if not saved_at or len(saved_at)!=12 or not saved_at.isdigit():return _A
		day=int(saved_at[0:2]);month=int(saved_at[2:4]);year=2000+int(saved_at[4:6]);hour=int(saved_at[6:8]);minute=int(saved_at[8:10]);second=int(saved_at[10:12]);saved_epoch=utime.mktime((year,month,day,hour,minute,second,0,0));age_secs=utime.time()-saved_epoch;max_age=getattr(config,'FALLBACK_MAX_AGE_SECS',300)
		if age_secs>max_age:logger.warn('last_location is {}s old (max {})'.format(age_secs,max_age));return _B
		return _A
	except Exception:return _A
def startup_registration():
	logger.battery(_D*60);logger.battery('STARTUP REGISTRATION');logger.battery(_D*60)
	try:
		if not connect_to_server():logger.error('Startup registration failed – cannot connect');return _A
		logger.battery('Device registered with server');gt06_obj=get_gt06()
		try:_,real_voltage_level=get_battery_voltage_level(config);_,real_gsm_signal=get_gsm_signal_strength(config);from usr.hal import led_manager;real_charge_state=led_manager.get_charge_state();logger.battery('Read real values: Battery={}/6, Signal={}/4, Charge={}'.format(real_voltage_level,real_gsm_signal,real_charge_state))
		except Exception as e:logger.warn('Failed to read real values, using defaults: {}'.format(e));real_voltage_level=config.DEFAULT_VOLTAGE_LEVEL;real_gsm_signal=config.DEFAULT_GSM_SIGNAL;real_charge_state=config.DEFAULT_CHARGE
		device_status={'defend':config.DEFAULT_DEFEND,'charge':real_charge_state,'alarm':config.DEFAULT_ALARM,'gps':0,'power':config.DEFAULT_POWER,_L:real_voltage_level,_M:real_gsm_signal};gt06_obj.set_device_status(**device_status);gt06_obj.report_device_status();logger.battery('Initial status sent: Battery={}/6, Signal={}/4, Charge={}'.format(real_voltage_level,real_gsm_signal,real_charge_state));utime.sleep(2);disconnect_from_server();logger.battery(_D*60);logger.battery('STARTUP REGISTRATION COMPLETE');logger.battery(_D*60);return _B
	except Exception as e:
		logger.error('Startup registration error: {}'.format(e))
		try:disconnect_from_server()
		except Exception:pass
		return _A
def gt06_interval_tracking(interval=_C):
	D='HISTORICAL_UPLOAD';C='ALARM_DRAIN';B='FALLBACK_TX';A='LIVE_TX'
	if interval is _C:interval=config.GPS_REPORT_INTERVAL
	gps_storage=state.gps_storage;activity_tracker=state.activity_tracker;last_report_time=0;last_history_upload=0;_cycle_fallback_stored=_A;_LOW_BAT_LEVEL=getattr(config,'LOW_BATTERY_SUSPEND_LEVEL',0);_LOW_BAT_CONFIRMS=getattr(config,'LOW_BATTERY_CONFIRM_SAMPLES',3);_low_bat_count=0;_battery_suspended=_A;logger.info('GT06 Enhanced Tracker Running (v{} SOS Persist)'.format(getattr(config,'FIRMWARE_VERSION','unknown')));logger.info('Interval: {}s | Max Buffer: {} pts'.format(interval,config.MAX_BUFFER_POINTS));logger.battery('BATTERY OPTIMIZATION ACTIVE – connect-on-demand')
	if activity_tracker:logger.mpu('ACCELEROMETER ACTIVE ({})'.format(getattr(config,'ACCELEROMETER_TYPE','MPU6050')))
	stats=gps_storage.get_buffer_stats();logger.info(_O.format(stats[_J],stats[_P],stats[_Q]));_freeze_count=0
	while _B:
		try:
			utime.setTimeZone(0);is_online=check_data_service_cached()
			if not state.get_time_synced():
				cur=state.get_gps()
				if cur and _F in cur and not cur.get(_H,_A):
					_,_,jump_secs=sync_system_time_from_gps(cur[_F]);state.set_time_synced(_B);state.set_clock_uncertain(_A);_threshold=getattr(config,'GPS_BACKWARD_JUMP_THRESHOLD',60)
					if jump_secs is not _C and jump_secs<-_threshold:logger.warn('Time jumped backwards by {}s (>{}) — resetting cycle'.format(abs(jump_secs),_threshold));last_report_time=0;last_history_upload=0;reset_server_cooldown()
					elif jump_secs is not _C and jump_secs<0:logger.info('Minor backward drift {}s — no cycle reset'.format(abs(jump_secs)))
			now=utime.time()
			if now-last_report_time>=interval:
				logger.info('--- Live GPS Report Cycle ---');_,_batt_level=get_battery_level_stable(config)
				if _batt_level<=_LOW_BAT_LEVEL:
					_low_bat_count+=1
					if _low_bat_count>=_LOW_BAT_CONFIRMS:
						if not _battery_suspended:logger.warn('LOW BATTERY: level={}/6 confirmed {} consecutive cycles – suspending GPS TX to protect device'.format(_batt_level,_low_bat_count));_battery_suspended=_B
						else:logger.battery('Battery still critical (level={}/6) – GPS TX suspended'.format(_batt_level))
					else:logger.warn('LOW BATTERY WARNING: level={}/6 ({}/{} confirms to suspend)'.format(_batt_level,_low_bat_count,_LOW_BAT_CONFIRMS))
				else:
					if _battery_suspended:logger.battery('Battery recovered: level={}/6 – resuming GPS TX'.format(_batt_level))
					_battery_suspended=_A;_low_bat_count=0
				if getattr(config,_R,_A):
					try:
						is_alarm,batt_mv,batt_level=low_battery_monitor.check_low_battery(config)
						if is_alarm:logger.battery('Low battery alarm active: {}mV (Level {}/6)'.format(batt_mv,batt_level))
					except Exception as e:logger.error('Low battery check error: {}'.format(e))
				if _battery_suspended:logger.battery('GPS TX skipped (battery suspended) – next check in {}s'.format(interval));last_report_time=now
				else:
					prev_gps=state.get_gps();had_real_fix=prev_gps and not prev_gps.get(_H,_A);cycle_boundary_ts=get_tracker_datetime(_C);logger.debug('Cycle boundary ts: {}'.format(cycle_boundary_ts));timeout=getattr(config,'GPS_REACQ_TIMEOUT',15)if had_real_fix else config.GPS_FIX_TIMEOUT;_pre_last=gps_storage.load_last_location();gps_data=get_real_gps_data(config,gps_storage,prev_gps,timeout=timeout,force_refresh=_B)
					if gps_data and not gps_data.get(_H,_A)and activity_tracker and getattr(config,'POST_FIX_FILTER_ENABLE',_A):
						activity_tracker.update();is_idle=activity_tracker.is_idle();speed=gps_data.get(_I,0)or 0;min_speed=getattr(config,'MIN_SPEED_THRESHOLD_KMH',3);_va_rejected=_A
						if _pre_last:
							try:
								_vl_lat=float(_pre_last[_E]);_vl_lon=float(_pre_last[_G]);_vdlat=abs(gps_data[_E]-_vl_lat);_vdlon=abs(gps_data[_G]-_vl_lon);_vcos=math.cos(math.radians(_vl_lat))
								if _vcos<.01:_vcos=.01
								_vdist=((_vdlat*11132e1)**2+(_vdlon*11132e1*_vcos)**2)**.5;_vsaved=_pre_last.get('saved_at','')
								if _vsaved and len(_vsaved)==12 and _vsaved.isdigit():
									try:_vep=utime.mktime((2000+int(_vsaved[4:6]),int(_vsaved[2:4]),int(_vsaved[0:2]),int(_vsaved[6:8]),int(_vsaved[8:10]),int(_vsaved[10:12]),0,0));_velapsed=max(int(utime.time()-_vep),1)
									except Exception:_velapsed=interval
								else:_velapsed=interval
								_vkmh=(_vdist/1e3)/(_velapsed/36e2);_vmax=getattr(config,'MAX_PLAUSIBLE_SPEED_KMH',180)
								if _vkmh>_vmax:logger.warn('VELOCITY GATE REJECT: {:.0f} km/h implied ({:.0f}m in {}s)'.format(_vkmh,_vdist,_velapsed));gps_data[_E]=_vl_lat;gps_data[_G]=_vl_lon;gps_data[_I]=0;gps_data[_K]=0;_va_rejected=_B
								elif _vdist>getattr(config,'MAX_IDLE_JUMP_M',5000)and is_idle:logger.warn('IDLE JUMP GATE REJECT: {:.0f}m jump while idle ({:.0f} km/h)'.format(_vdist,_vkmh));gps_data[_E]=_vl_lat;gps_data[_G]=_vl_lon;gps_data[_I]=0;gps_data[_K]=0;_va_rejected=_B
							except Exception as _ve:logger.warn('Velocity gate skipped: {}'.format(_ve))

						if is_idle and speed<min_speed and _pre_last and not _va_rejected:
							try:
								_pl_lat=float(_pre_last[_E]);_pl_lon=float(_pre_last[_G]);dlat=abs(gps_data[_E]-_pl_lat);dlon=abs(gps_data[_G]-_pl_lon);m_per_deg_lat=11132e1;cos_lat=math.cos(math.radians(_pl_lat))
								if cos_lat<.01:cos_lat=.01
								m_per_deg_lon=11132e1*cos_lat;dist_m=((dlat*m_per_deg_lat)**2+(dlon*m_per_deg_lon)**2)**.5;max_drift=getattr(config,'MAX_STATIC_DRIFT_M',50);_max_freeze=getattr(config,'MAX_CONSECUTIVE_FREEZE',2)
								logger.debug('DRIFT CHECK: dist={:.1f}m max={}m idle={} speed={} freeze={}/{}'.format(dist_m,max_drift,is_idle,speed,_freeze_count,_max_freeze))
								if dist_m>max_drift and _freeze_count<_max_freeze:_freeze_count+=1;logger.mpu('Static drift suppressed ({}/{}): {:.0f}m jump while idle - freezing to last accepted'.format(_freeze_count,_max_freeze,dist_m));gps_data[_E]=_pl_lat;gps_data[_G]=_pl_lon;gps_data[_I]=0;gps_data[_K]=0
								elif dist_m>max_drift:logger.mpu('Drift {:.0f}m persisted {} cycles - real movement, releasing to actual position'.format(dist_m,_freeze_count));_freeze_count=0
								else:_freeze_count=0
							except Exception as _drift_err:logger.warn('Drift check skipped — bad last location data: {}'.format(_drift_err))
					if gps_data and not gps_data.get(_H,_A):
						_stale_max=getattr(config,'GPS_STALE_FIX_MAX_AGE_SECS',35)
						if _stale_max>0:
							_fix_ts=gps_data.get(_F,'');_f_ep=gps_storage._timestamp_to_epoch(_fix_ts)if _fix_ts else _C;_b_ep=gps_storage._timestamp_to_epoch(cycle_boundary_ts)if cycle_boundary_ts else _C
							if _f_ep and _b_ep:
								_fix_age=int(_b_ep-_f_ep)
								if _fix_age>_stale_max:logger.warn('Stale GNSS fix: age={}s > {}s — keeping coords, correcting timestamp to boundary {}'.format(_fix_age,_stale_max,cycle_boundary_ts));gps_data[_F]=cycle_boundary_ts
					_cycle_fallback_stored=_A
					if gps_data:
						if not gps_data.get(_H,_A):
							if not gps_storage.save_last_location(gps_data):logger.warn('save_last_location failed — fallback may use stale position')
						state.set_gps(gps_data)
						if is_online:
							logger.info('Sending live location...');acquire_wakelock(A)
							try:success=send_live_location(config,gps_data,gps_storage,state.get_gps())
							finally:release_wakelock(A)
							if not success:logger.warn('Live send failed, storing to buffer');_store_gps_with_status(gps_data,gps_storage);_log_buffer(gps_storage)
							elif _cycle_fallback_stored:
								removed=gps_storage.remove_tail_point_within_window(gps_data.get(_F,''),window_secs=getattr(config,'LIVE_BUFFER_COLLISION_WINDOW_SECS',60))
								if removed:logger.info('Retroactively removed same-cycle fallback from buffer — real GPS fix already sent live')
								_cycle_fallback_stored=_A
						else:logger.warn('Offline – storing GPS point');_store_gps_with_status(gps_data,gps_storage);_log_buffer(gps_storage)
					else:
						logger.warn('No GPS fix for this cycle')
						if activity_tracker:
							activity_tracker.update();is_idle=activity_tracker.is_idle();logger.mpu('Accelerometer: {} (g={:.3f})'.format(activity_tracker.get_state_name(),activity_tracker.last_g))
							if is_idle:logger.mpu('Device IDLE – sending last stored location');gps_data=create_fallback_location_data(use_last_location=_B,forced_ts=cycle_boundary_ts)
							else:logger.mpu('Device MOVING – sending zero coordinates');gps_data=create_fallback_location_data(use_last_location=_A,forced_ts=cycle_boundary_ts)
						else:logger.warn('Accelerometer unavailable – sending zero coordinates');gps_data=create_fallback_location_data(use_last_location=_A,forced_ts=cycle_boundary_ts)
						if gps_data:
							if not gps_data.get(_H,_A):
								if not gps_storage.save_last_location(gps_data):logger.warn('save_last_location failed â fallback may use stale position')
							state.set_gps(gps_data)
							if is_online:
								logger.info('Sending fallback location...');acquire_wakelock(B)
								try:success=send_live_location(config,gps_data,gps_storage,state.get_gps())
								finally:release_wakelock(B)
								if not success:
									if state.get_clock_uncertain():logger.warn('Clock uncertain — skipping buffer store of fallback point to prevent ghost-timestamp entry')
									else:logger.warn('Send failed, storing fallback to buffer');_store_gps_with_status(gps_data,gps_storage);_log_buffer(gps_storage);_cycle_fallback_stored=_B
							elif state.get_clock_uncertain():logger.warn('Clock uncertain — skipping offline buffer store of fallback point')
							else:logger.warn('Offline – storing fallback location');_store_gps_with_status(gps_data,gps_storage);_log_buffer(gps_storage);_cycle_fallback_stored=_B
					last_report_time=now
			if not _battery_suspended and is_online and not is_server_cooldown_active():
				_pending=gps_storage.get_pending_alarm_events()
				if _pending:
					logger.warn('Standalone alarm drain: {} pending SOS event(s)'.format(len(_pending)));acquire_wakelock(C)
					try:
						from usr.network.reporter import drain_alarm_queue;from usr.network.connection import connect_to_server,disconnect_from_server
						if connect_to_server():drain_alarm_queue(config,gps_storage);disconnect_from_server()
						else:logger.warn('Alarm drain: cannot connect, will retry next cycle')
					except Exception as _e:logger.error('Alarm drain error: {}'.format(_e))
					finally:release_wakelock(C)
			if not _battery_suspended and is_online and gps_storage.has_stored_points()and not is_server_cooldown_active():
				time_until_next=interval-(now-last_report_time)
				if time_until_next>config.HISTORICAL_UPLOAD_SAFETY_BUFFER:
					if now-last_history_upload>=config.HISTORICAL_UPLOAD_THROTTLE:
						logger.info('--- Historical Data Upload ---');acquire_wakelock(D)
						try:uploaded=upload_stored_points(config,gps_storage)
						finally:release_wakelock(D)
						last_history_upload=now
						if uploaded>0:stats=gps_storage.get_buffer_stats();logger.info('Remaining buffer: {} points'.format(stats[_J]))
			check_idle_disconnect(idle_timeout=30);time_until_next=interval-(now-last_report_time);sleep_s=calculate_adaptive_sleep(time_until_next,gps_fix_timeout=config.GPS_FIX_TIMEOUT,gps_report_interval=interval);utime.sleep(sleep_s)
		except Exception as e:
			logger.error('Runtime error: {}'.format(e))
			try:disconnect_from_server()
			except Exception:pass
			utime.sleep(5)
def _store_gps_with_status(gps_data,gps_storage):
	try:_,voltage_level=get_battery_voltage_level(config);_,gsm_signal=get_gsm_signal_strength(config);gps_data[_L]=voltage_level;gps_data[_M]=gsm_signal;logger.battery('Stamping store: battery={}/6  signal={}/4'.format(voltage_level,gsm_signal))
	except Exception as e:logger.warn('Device status stamp failed ({}), using defaults'.format(e));gps_data.setdefault(_L,config.DEFAULT_VOLTAGE_LEVEL);gps_data.setdefault(_M,config.DEFAULT_GSM_SIGNAL)
	return gps_storage.store_gps_point(gps_data)
def _log_buffer(gps_storage):stats=gps_storage.get_buffer_stats();logger.info(_O.format(stats[_J],stats[_P],stats[_Q]))
def start_tracker():
	E='max_events';D='pending_events';C='alarm_stats';B='buffer_stats';A='files_exist';logger.info(_D*60);logger.info('GT06 TRACKER v{} FOTA READY'.format(getattr(config,'FIRMWARE_VERSION','unknown')));logger.info(_D*60);init_power_management();configure_cellular_psm();from usr.hal import led_manager;led_manager.init_leds()
	if hasattr(config,'get_config_summary'):print(config.get_config_summary())
	is_valid,errors=config.validate_config()
	if not is_valid:
		for err in errors:logger.error('Config error: {}'.format(err))
		logger.warn('Continuing with invalid config — tracker may not work correctly!')
	logger.info('Initializing GPS storage manager...');gps_storage=GPSStorage(logger);state.gps_storage=gps_storage;storage_info=gps_storage.get_storage_info();logger.info('Storage initialized:');logger.info('  last_location.json : {}'.format(storage_info[A][_N]));logger.info('  gps_buffer.dat     : {}'.format(storage_info[A]['buffer_data']));logger.info('  gps_buffer.idx     : {}'.format(storage_info[A]['buffer_index']))
	if storage_info[B]:logger.info('  Stored points      : {}'.format(storage_info[B][_J]))
	if storage_info.get(C):
		_as=storage_info[C]
		if _as[D]>0:logger.warn('  Pending SOS alarms : {}/{} (will drain on next connect)'.format(_as[D],_as[E]))
		else:logger.info('  Pending SOS alarms : 0/{}'.format(_as[E]))
	init_gnss(config);utime.sleep(2);init_sos_gpio(config);set_alarm_handlers(on_triggered=lambda storage:send_sos_alarm(config,state.get_gps(),storage),on_released=lambda:clear_sos_alarm(config,state.get_gps()),storage=gps_storage)
	if getattr(config,_R,_A):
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
	logger.info(_D*60);sensor,tracker=init_accelerometer(config);state.set_activity_tracker(sensor,tracker);logger.info(_D*60);utime.sleep(1)
	if not wait_for_network(config):logger.error('Network unavailable, continuing anyway...')
	utime.setTimeZone(0);_t=utime.localtime();logger.info('System clock UTC: {:04d}-{:02d}-{:02d} {:02d}:{:02d}:{:02d}'.format(_t[0],_t[1],_t[2],_t[3],_t[4],_t[5]));min_year=getattr(config,'GNSS_MIN_VALID_YEAR',2024)
	if _t[0]<min_year:logger.warn('System clock year {} < {} — RTC may have reset to epoch. Setting clock_uncertain=True until GPS sync.'.format(_t[0],min_year));state.set_clock_uncertain(_B)
	else:state.set_clock_uncertain(_A)
	logger.info('Initializing SMS handler...');_sms_handler.init_sms(logger,state.tracker_state);logger.battery('Initializing GT06 in battery-saving mode...');gt06_obj=init_gt06(config);set_gt06_device_status(gt06_obj,config,_C);logger.battery('GT06 ready (will connect on-demand)');utime.sleep(1);startup_registration();logger.info(_D*60);logger.info('ENTERING TRACKING MODE');logger.info(_D*60);gt06_interval_tracking()
