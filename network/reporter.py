import net
import utime
from usr.utils.logger import get_logger
from usr.hal.gnss import get_tracker_datetime
from usr.hal.power import acquire_wakelock, release_wakelock
from usr.network.connection import (
	connect_to_server,
	disconnect_from_server,
	get_gt06,
	touch_connection,
	is_server_cooldown_active,
)
from usr.network.device_status import set_gt06_device_status, build_device_status
logger = get_logger('reporter')
def _get_system_time_gt06():
	try:
		t = utime.localtime()
		return ('{:02d}' * 6).format(t[0] % 100, t[1], t[2], t[3], t[4], t[5])
	except:
		return '000000000000'
def build_location_args(config, gps_data, storage):
	if gps_data is None:
		logger.warn('No current GPS, trying last known location')
		gps_data = storage.load_last_location() if storage else None
	if gps_data is None:
		logger.warn('Using hardcoded fallback location')
		date_time      = get_tracker_datetime(None)
		satellite_num  = 0
		latitude       = config.FALLBACK_LATITUDE
		longitude      = config.FALLBACK_LONGITUDE
		speed          = 0
		course         = 0
		lat_ns         = 1
		lon_ew         = 0
		gps_onoff      = 0
		is_real_time   = 0
	else:
		date_time      = get_tracker_datetime(gps_data)
		satellite_num  = min(gps_data.get('satellites', 0), 15)
		latitude       = abs(gps_data.get('latitude', 0))
		longitude      = abs(gps_data.get('longitude', 0))
		speed          = gps_data.get('speed', 0)
		course         = gps_data.get('course', 0)
		if 'lat_dir' in gps_data:
			lat_ns = 1 if gps_data['lat_dir'] == 'N' else 0
			lon_ew = 0 if gps_data['lon_dir'] == 'E' else 1
		else:
			lat_ns = gps_data.get('lat_ns', 1)
			lon_ew = gps_data.get('lon_ew', 0)
		fix_quality    = gps_data.get('fix_quality', 1)
		fallback_type  = gps_data.get('fallback_type', '')
		if fix_quality == 0 or fallback_type == 'zero_coords_moving':
			gps_onoff = 0
		else:
			gps_onoff = 1
		is_real_time = gps_data.get('is_real_time', 0)
		if gps_data.get('is_fallback'):
			logger.mpu('Building location with fallback: {} (gps_onoff={})'.format(
				fallback_type, gps_onoff))
		else:
			logger.debug('GPS data: {:.6f}, {:.6f}'.format(latitude, longitude))
	mcc     = net.getServingMcc()
	mnc     = net.getServingMnc()
	lac     = net.getServingLac()
	cell_id = net.getServingCi()
	return [
		date_time, satellite_num, latitude, longitude,
		speed, course, lat_ns, lon_ew, gps_onoff, is_real_time,
		mcc, mnc, lac, cell_id,
	]
def send_live_location(config, gps_data, storage, current_gps_data, max_retries=None):
	if is_server_cooldown_active():
		logger.warn('Server cooldown active – skipping live send')
		return False
	if max_retries is None:
		max_retries = config.LIVE_REPORT_MAX_RETRIES
	gt06_obj    = get_gt06()
	retry_count = 0
	while retry_count <= max_retries:
		try:
			if not connect_to_server():
				logger.warn('Failed to connect, attempt {}/{}'.format(
					retry_count + 1, max_retries + 1))
				retry_count += 1
				if retry_count <= max_retries:
					utime.sleep(config.RETRY_DELAY_SECONDS)
				continue
			set_gt06_device_status(gt06_obj, config, current_gps_data, log_detail=True)
			location_args = build_location_args(config, gps_data, storage)
			location_args.append(True)
			result = gt06_obj.report_location(*location_args)
			if result:
				if retry_count > 0:
					logger.info('Live location sent (retry #{})'.format(retry_count))
				else:
					logger.info('Live location sent successfully')
				touch_connection()
				utime.sleep(1)
				disconnect_from_server()
				return True
			else:
				logger.warn('Server ACK failed (attempt {}/{})'.format(
					retry_count + 1, max_retries + 1))
				retry_count += 1
				if retry_count <= max_retries:
					utime.sleep(config.RETRY_DELAY_SECONDS)
				else:
					logger.error('ACK failed after {} attempts'.format(max_retries + 1))
					disconnect_from_server()
					return False
		except OSError as e:
			error_code  = e.args[0] if e.args else 0
			retry_count += 1
			if error_code in (104, 107):
				logger.warn('Socket error {} on attempt {}/{}, will reconnect'.format(
					error_code, retry_count, max_retries + 1))
			else:
				logger.warn('Socket error {} attempt {}/{}: {}'.format(
					error_code, retry_count, max_retries + 1, e))
			disconnect_from_server()
			if retry_count <= max_retries:
				utime.sleep(config.RETRY_DELAY_SECONDS)
			else:
				logger.error('Failed to send live location after {} attempts'.format(max_retries + 1))
				return False
		except Exception as e:
			retry_count += 1
			if retry_count <= max_retries:
				logger.warn('Send failed (attempt {}/{}): {}'.format(
					retry_count, max_retries + 1, e))
				disconnect_from_server()
				utime.sleep(config.RETRY_DELAY_SECONDS)
			else:
				logger.error('Failed to send live location after {} attempts: {}'.format(
					max_retries + 1, e))
				disconnect_from_server()
				return False
	return False
def send_historical_point(config, gps_data, storage, max_retries=None):
	if max_retries is None:
		max_retries = config.HISTORICAL_UPLOAD_MAX_RETRIES
	gt06_obj      = get_gt06()
	retry_count   = 0
	voltage_level = gps_data.get('voltage_level', config.DEFAULT_VOLTAGE_LEVEL)
	gsm_signal    = gps_data.get('gsm_signal',    config.DEFAULT_GSM_SIGNAL)
	status = build_device_status(
		config, gps_data,
		alarm_code=None,
		voltage_level=voltage_level,
		gsm_signal=gsm_signal,
	)
	gt06_obj.set_device_status(**status)
	while retry_count <= max_retries:
		try:
			if gt06_obj.status() != 0:
				logger.debug('Historical: not connected, skipping point')
				return False
			location_args = build_location_args(config, gps_data, storage)
			location_args.append(True)
			result = gt06_obj.report_location(*location_args)
			if result:
				if retry_count > 0:
					logger.debug('Historical ACK received (retry: {})'.format(retry_count))
				else:
					logger.debug('Historical ACK received')
				touch_connection()
				return True
			else:
				logger.debug('Historical: no ACK (attempt {})'.format(retry_count + 1))
				retry_count += 1
				if retry_count <= max_retries:
					utime.sleep(0.5)
				else:
					logger.warn('Historical point failed after {} attempts (no ACK)'.format(
						max_retries + 1))
					return False
		except OSError as e:
			error_code = e.args[0] if e.args else 0
			if error_code in (104, 107):
				logger.debug('Historical: socket disconnected ({}), stopping batch'.format(error_code))
				return False
			retry_count += 1
			if retry_count <= max_retries:
				utime.sleep(0.5)
			else:
				return False
		except Exception as e:
			retry_count += 1
			if retry_count <= max_retries:
				utime.sleep(0.5)
			else:
				logger.warn('Historical point failed after {} attempts: {}'.format(
					max_retries + 1, e))
				return False
	return False
def drain_alarm_queue(config, storage):
	pending = storage.get_pending_alarm_events()
	if not pending:
		return 0
	logger.warn('=== DRAINING ALARM QUEUE ({} events) ==='.format(len(pending)))
	gt06_obj = get_gt06()
	success_count = 0
	mcc     = net.getServingMcc()
	mnc     = net.getServingMnc()
	lac     = net.getServingLac()
	cell_id = net.getServingCi()
	for event in pending:
		try:
			alarm_code=2 if event.get('type')=='LOW_BATTERY' else 1
			status = build_device_status(
				config, None,
				alarm_code=alarm_code,
				voltage_level=event.get('voltage_level', config.DEFAULT_VOLTAGE_LEVEL),
				gsm_signal=event.get('gsm_signal',    config.DEFAULT_GSM_SIGNAL),
			)
			gt06_obj.set_device_status(**status)
			location_result = gt06_obj.report_location(
				event['date_time'],
				min(event['satellites'], 15),
				abs(event['latitude']),
				abs(event['longitude']),
				int(event.get('speed', 0)),
				event.get('course', 0),
				event['lat_ns'],
				event['lon_ew'],
				1,
				0,
				mcc, mnc, lac, cell_id,
				True,
			)
			if not location_result:
				logger.warn('Failed to replay SOS location (0x16 with alarm), will retry next cycle')
				break
			success_count += 1
			logger.warn('Replayed SOS @ {} (#{})'.format(event['date_time'], success_count))
			storage.mark_alarm_sent(event['stored_at'], sms_sent=event.get('sms_sent', False))
			touch_connection()
			utime.sleep(0.8)
		except Exception as e:
			logger.error('Alarm replay error: {}'.format(e))
			break
	logger.warn('=== ALARM QUEUE DRAIN COMPLETE: {}/{} sent ==='.format(
		success_count, len(pending)))
	return success_count
def upload_stored_points(config, storage, batch_size=None, max_time=None):
	if batch_size is None:
		batch_size = config.HISTORICAL_BATCH_SIZE
	if max_time is None:
		max_time = config.HISTORICAL_UPLOAD_TIME_LIMIT
	if not storage.has_stored_points():
		return 0
	logger.info('Uploading stored GPS points...')
	if not connect_to_server():
		logger.warn('Cannot connect for historical upload')
		return 0
	alarm_count = drain_alarm_queue(config, storage)
	if alarm_count > 0:
		logger.warn('Drained {} alarm events before GPS history'.format(alarm_count))
	start_time = utime.time()
	points, lines_read = storage.read_stored_points(batch_size)
	success_count = 0
	if not points:
		if lines_read > 0:
			logger.warn('All {} lines in batch were corrupt, evicting from buffer'.format(lines_read))
			storage.remove_uploaded_points(lines_read)
		else:
			logger.warn('No valid points to upload')
		disconnect_from_server()
		return 0
	for i, point in enumerate(points):
		if utime.time() - start_time > max_time:
			logger.warn('Upload time limit reached ({}s), stopping batch'.format(max_time))
			break
		if send_historical_point(config, point, storage):
			success_count += 1
		else:
			gt06_obj = get_gt06()
			if gt06_obj.status() == 0:
				logger.warn('Bad point #{} skipped (connection OK, discarding)'.format(i + 1))
				success_count += 1
			else:
				logger.warn('Failed to send point #{}, connection lost, stopping batch'.format(i + 1))
				break
		utime.sleep(0.5)
	disconnect_from_server()
	if success_count > 0:
		to_remove = lines_read if success_count == len(points) else success_count
		if not storage.remove_uploaded_points(to_remove):
			logger.error(
				'remove_uploaded_points({}) FAILED — same {} point(s) may be '
				're-uploaded next cycle'.format(to_remove, to_remove))
		else:
			logger.info('Uploaded {} historical points'.format(success_count))
	return success_count
def send_sos_alarm(config, current_gps_data, storage=None):
	gt06_obj = get_gt06()
	if connect_to_server():
		set_gt06_device_status(gt06_obj, config, current_gps_data, alarm_code=1)
		mcc     = net.getServingMcc()
		mnc     = net.getServingMnc()
		lac     = net.getServingLac()
		cell_id = net.getServingCi()
		if current_gps_data and current_gps_data.get('latitude') and current_gps_data.get('longitude'):
			location_result = gt06_obj.report_location(
				get_tracker_datetime(current_gps_data),
				min(current_gps_data.get('satellites', 0), 15),
				abs(current_gps_data.get('latitude', 0)),
				abs(current_gps_data.get('longitude', 0)),
				int(current_gps_data.get('speed', 0)),
				current_gps_data.get('course', 0),
				1 if current_gps_data.get('lat_dir') == 'N' else 0,
				0 if current_gps_data.get('lon_dir') == 'E' else 1,
				1,
				1,
				mcc, mnc, lac, cell_id,
				True,
			)
			if location_result:
				logger.warn('SOS alarm sent to server (0x16 with GPS+alarm)')
			else:
				logger.error('SOS alarm send failed')
		else:
			last_location = storage.load_last_location() if storage else None
			if last_location and last_location.get('latitude') and last_location.get('longitude'):
				location_result = gt06_obj.report_location(
					_get_system_time_gt06(),
					0,
					abs(last_location.get('latitude', 0)),
					abs(last_location.get('longitude', 0)),
					0,
					0,
					1 if last_location.get('lat_dir', 'N') == 'N' else 0,
					0 if last_location.get('lon_dir', 'E') == 'E' else 1,
					0,
					0,
					mcc, mnc, lac, cell_id,
					True,
				)
				if location_result:
					logger.warn('SOS alarm sent to server (0x16 with system time+last location+LBS+alarm)')
				else:
					logger.error('SOS alarm send failed')
			else:
				location_result = gt06_obj.report_location(
					_get_system_time_gt06(),
					0,
					config.FALLBACK_LATITUDE,
					config.FALLBACK_LONGITUDE,
					0,
					0,
					1,
					0,
					0,
					0,
					mcc, mnc, lac, cell_id,
					True,
				)
				if location_result:
					logger.warn('SOS alarm sent to server (0x16 with system time+fallback coords+LBS+alarm)')
				else:
					logger.error('SOS alarm send failed')
		touch_connection()
		utime.sleep(2)
		try:
			sms_enabled = getattr(config, 'SMS_SOS_ENABLE', True)
		except:
			sms_enabled = True
		if sms_enabled:
			_send_sos_sms(config, current_gps_data)
		disconnect_from_server()
	else:
		logger.error('SOS send FAILED – no server connection')
		if storage:
			_store_sos_event(config, current_gps_data, storage)
def _store_sos_event(config, gps_data, storage):
	try:
		from usr.network.device_status import get_battery_voltage_level, get_gsm_signal_strength
		_, voltage_level = get_battery_voltage_level(config)
		_, gsm_signal    = get_gsm_signal_strength(config)
	except Exception:
		voltage_level = config.DEFAULT_VOLTAGE_LEVEL
		gsm_signal    = config.DEFAULT_GSM_SIGNAL
	try:
		alarm_event = {
			'type':          'SOS',
			'date_time':     _get_system_time_gt06(),
			'latitude':      gps_data.get('latitude', 0)  if gps_data else 0,
			'longitude':     gps_data.get('longitude', 0) if gps_data else 0,
			'lat_dir':       gps_data.get('lat_dir', 'N') if gps_data else 'N',
			'lon_dir':       gps_data.get('lon_dir', 'E') if gps_data else 'E',
			'satellites':    gps_data.get('satellites', 0) if gps_data else 0,
			'speed':         gps_data.get('speed', 0)      if gps_data else 0,
			'course':        gps_data.get('course', 0)     if gps_data else 0,
			'lat_ns':        1 if (gps_data and gps_data.get('lat_dir') == 'N') else 0,
			'lon_ew':        0 if (gps_data and gps_data.get('lon_dir') == 'E') else 1,
			'stored_at':     utime.time(),
			'sms_sent':      False,
			'gprs_sent':     False,
			'voltage_level': voltage_level,
			'gsm_signal':    gsm_signal,
		}
		storage.store_alarm_event(alarm_event)
	except Exception as e:
		logger.error('Failed to store SOS event: {}'.format(e))
def _send_sos_sms(config, gps_data):
	try:
		admin_phone = getattr(config, 'SMS_ADMIN_PHONE', '')
		if not admin_phone or not admin_phone.strip():
			logger.info('No SMS admin phone configured, skipping SMS')
			return
		import sms as SMS
		lat     = gps_data.get('latitude', 0)  if gps_data else 0
		lon     = gps_data.get('longitude', 0) if gps_data else 0
		lat_dir = gps_data.get('lat_dir', 'N') if gps_data else 'N'
		lon_dir = gps_data.get('lon_dir', 'E') if gps_data else 'E'
		msg = 'SOS ALERT!\nLat: {:.6f} {}\nLon: {:.6f} {}\nMap: https://maps.google.com/?q={:.6f},{:.6f}'.format(
			abs(lat), lat_dir, abs(lon), lon_dir, lat, lon)
		result = SMS.sendTextMsg(admin_phone, msg, 'GSM')
		if result == 0:
			logger.warn('SOS SMS sent to {}'.format(admin_phone))
		else:
			logger.error('SOS SMS failed (code: {})'.format(result))
	except Exception as e:
		logger.error('SOS SMS exception: {}'.format(e))
def clear_sos_alarm(config, current_gps_data):
	gt06_obj = get_gt06()
	if connect_to_server():
		set_gt06_device_status(gt06_obj, config, current_gps_data)
		mcc     = net.getServingMcc()
		mnc     = net.getServingMnc()
		lac     = net.getServingLac()
		cell_id = net.getServingCi()
		if current_gps_data and current_gps_data.get('latitude') and current_gps_data.get('longitude'):
			gt06_obj.report_location(
				get_tracker_datetime(current_gps_data),
				min(current_gps_data.get('satellites', 0), 15),
				abs(current_gps_data.get('latitude', 0)),
				abs(current_gps_data.get('longitude', 0)),
				int(current_gps_data.get('speed', 0)),
				current_gps_data.get('course', 0),
				1 if current_gps_data.get('lat_dir') == 'N' else 0,
				0 if current_gps_data.get('lon_dir') == 'E' else 1,
				1,
				1,
				mcc, mnc, lac, cell_id,
				True,
			)
			logger.info('SOS alarm cleared (0x16 with GPS+status)')
		else:
			try:
				from usr.storage.gps_storage import GPSStorage
				storage = GPSStorage()
				last_location = storage.load_last_location()
			except:
				last_location = None
			if last_location and last_location.get('latitude') and last_location.get('longitude'):
				gt06_obj.report_location(
					_get_system_time_gt06(),
					0,
					abs(last_location.get('latitude', 0)),
					abs(last_location.get('longitude', 0)),
					0,
					0,
					1 if last_location.get('lat_dir', 'N') == 'N' else 0,
					0 if last_location.get('lon_dir', 'E') == 'E' else 1,
					0,
					0,
					mcc, mnc, lac, cell_id,
					True,
				)
				logger.info('SOS alarm cleared (0x16 with system time+last location+LBS+status)')
			else:
				gt06_obj.report_location(
					_get_system_time_gt06(),
					0,
					config.FALLBACK_LATITUDE,
					config.FALLBACK_LONGITUDE,
					0,
					0,
					1,
					0,
					0,
					0,
					mcc, mnc, lac, cell_id,
					True,
				)
				logger.info('SOS alarm cleared (0x16 with system time+fallback coords+LBS+status)')
		utime.sleep(2)
def send_low_battery_alarm(config,current_gps_data,voltage_mv,storage=None):
	gt06_obj=get_gt06()
	if not connect_to_server():
		logger.error('Low battery alarm send FAILED – no server connection')
		return False
	try:
		set_gt06_device_status(gt06_obj,config,current_gps_data,alarm_code=2)
		mcc=net.getServingMcc();mnc=net.getServingMnc();lac=net.getServingLac();cell_id=net.getServingCi()
		if current_gps_data and current_gps_data.get('latitude')and current_gps_data.get('longitude'):
			location_result=gt06_obj.report_location(get_tracker_datetime(current_gps_data),min(current_gps_data.get('satellites',0),15),abs(current_gps_data.get('latitude',0)),abs(current_gps_data.get('longitude',0)),int(current_gps_data.get('speed',0)),current_gps_data.get('course',0),1 if current_gps_data.get('lat_dir')=='N'else 0,0 if current_gps_data.get('lon_dir')=='E'else 1,1,1,mcc,mnc,lac,cell_id,True)
			if location_result:logger.warn('Low battery alarm sent to server (0x16 with GPS+alarm, {}mV)'.format(voltage_mv))
			else:logger.error('Low battery alarm send failed');return False
		else:
			last_location=storage.load_last_location()if storage else None
			if last_location and last_location.get('latitude')and last_location.get('longitude'):
				location_result=gt06_obj.report_location(_get_system_time_gt06(),0,abs(last_location.get('latitude',0)),abs(last_location.get('longitude',0)),0,0,1 if last_location.get('lat_dir','N')=='N'else 0,0 if last_location.get('lon_dir','E')=='E'else 1,0,0,mcc,mnc,lac,cell_id,True)
				if location_result:logger.warn('Low battery alarm sent (0x16 with last GPS+LBS+alarm, {}mV)'.format(voltage_mv))
				else:logger.error('Low battery alarm send failed');return False
			else:
				location_result=gt06_obj.report_location(_get_system_time_gt06(),0,config.FALLBACK_LATITUDE,config.FALLBACK_LONGITUDE,0,0,1,0,0,0,mcc,mnc,lac,cell_id,True)
				if location_result:logger.warn('Low battery alarm sent (0x16 with fallback+LBS+alarm, {}mV)'.format(voltage_mv))
				else:logger.error('Low battery alarm send failed');return False
		touch_connection();utime.sleep(2)
		if getattr(config,'LOW_BATTERY_SMS_ENABLE',False):_send_low_battery_sms(config,current_gps_data,voltage_mv)
		disconnect_from_server();return True
	except Exception as e:logger.error('Low battery alarm exception: {}'.format(e));disconnect_from_server();return False
def clear_low_battery_alarm(config,current_gps_data):
	gt06_obj=get_gt06()
	if not connect_to_server():logger.warn('Cannot clear low battery alarm – no server connection');return False
	try:
		set_gt06_device_status(gt06_obj,config,current_gps_data,alarm_code=0)
		mcc=net.getServingMcc();mnc=net.getServingMnc();lac=net.getServingLac();cell_id=net.getServingCi()
		if current_gps_data and current_gps_data.get('latitude')and current_gps_data.get('longitude'):
			gt06_obj.report_location(get_tracker_datetime(current_gps_data),min(current_gps_data.get('satellites',0),15),abs(current_gps_data.get('latitude',0)),abs(current_gps_data.get('longitude',0)),int(current_gps_data.get('speed',0)),current_gps_data.get('course',0),1 if current_gps_data.get('lat_dir')=='N'else 0,0 if current_gps_data.get('lon_dir')=='E'else 1,1,1,mcc,mnc,lac,cell_id,True)
			logger.info('Low battery alarm cleared (0x16 with GPS+normal status)')
		utime.sleep(2);disconnect_from_server();return True
	except Exception as e:logger.error('Clear low battery alarm exception: {}'.format(e));disconnect_from_server();return False
def _send_low_battery_sms(config,gps_data,voltage_mv):
	try:
		admin_phone=getattr(config,'SMS_ADMIN_PHONE','')
		if not admin_phone or not admin_phone.strip():logger.info('No SMS admin phone configured, skipping SMS');return
		import sms as SMS
		percent=((voltage_mv-3000)/(4200-3000)*100);percent=max(0,min(100,percent))
		if gps_data:
			lat=gps_data.get('latitude',0);lon=gps_data.get('longitude',0);lat_dir=gps_data.get('lat_dir','N');lon_dir=gps_data.get('lon_dir','E')
			msg='LOW BATTERY ALERT!\nBattery: {} mV ({:.0f}%)\nLat: {:.6f} {}\nLon: {:.6f} {}\nMap: https://maps.google.com/?q={:.6f},{:.6f}'.format(voltage_mv,percent,abs(lat),lat_dir,abs(lon),lon_dir,lat,lon)
		else:msg='LOW BATTERY ALERT!\nBattery: {} mV ({:.0f}%)\nLocation: Unavailable'.format(voltage_mv,percent)
		result=SMS.sendTextMsg(admin_phone,msg,'GSM')
		if result==0:logger.warn('Low battery SMS sent to {}'.format(admin_phone))
		else:logger.error('Low battery SMS failed (code: {})'.format(result))
	except Exception as e:logger.error('Low battery SMS exception: {}'.format(e))