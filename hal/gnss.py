import quecgnss
import utime
from machine import RTC
from usr.utils.logger import get_logger
from usr.hal.power import (
	GPS_POLLING_INTERVAL,
	acquire_wakelock,
	release_wakelock,
	gnss_power_on,
	gnss_power_off,
)
logger = get_logger('gnss')
GPS_ACQ_POLL_INTERVAL = 1
def init_gnss(config):
	logger.info('Initializing GNSS module...')
	quecgnss.configSet(0, config.GNSS_CONSTELLATION)
	names = {
		0: 'GPS only',
		1: 'GPS+BeiDou',
		2: 'GPS+GLONASS',
		3: 'GPS+GLONASS+Galileo',
		4: 'GPS+BeiDou+GLONASS',
	}
	logger.info('Configured for {}'.format(names.get(config.GNSS_CONSTELLATION, 'Unknown')))
	quecgnss.configSet(2, config.GNSS_AGPS_ENABLE)
	logger.info('AGPS {}'.format('enabled' if config.GNSS_AGPS_ENABLE else 'disabled'))
	quecgnss.configSet(4, config.GNSS_BACKUP_POWER)
	logger.info('Backup power {}'.format('enabled' if config.GNSS_BACKUP_POWER else 'disabled'))
	quecgnss.init()
	logger.info('GNSS module initialized successfully')
def parse_gnrmc(line):
	try:
		if not line.startswith('$'):
			return None
		parts = line.split(',')
		if len(parts) < 10 or not parts[0].endswith('RMC'):
			return None
		if parts[2] != 'A':
			return None
		if not parts[1] or not parts[9]:
			return None
		return {'time': parts[1], 'date': parts[9]}
	except Exception:
		return None
def parse_gga(line):
	parts = line.split(',')
	if len(parts) > 9:
		return {
			'time': parts[1],
			'lat':  parts[2],
			'lat_dir': parts[3],
			'lon':  parts[4],
			'lon_dir': parts[5],
			'fix':  parts[6],
			'sats': parts[7],
			'hdop': parts[8],
			'alt':  parts[9],
		}
	return None
def convert_to_decimal(coord, direction):
	if not coord or len(coord) < 4:
		return None
	try:
		if '.' in coord:
			dot_pos = coord.index('.')
			degrees = int(coord[:dot_pos - 2])
			minutes = float(coord[dot_pos - 2:])
			decimal = degrees + minutes / 60.0
			if direction in ('S', 'W'):
				decimal = -decimal
			return decimal
	except Exception:
		pass
	return None
def get_real_gps_data(config, storage, current_gps_data, timeout=None, force_refresh=False):
	if timeout is None:
		timeout = config.GPS_FIX_TIMEOUT
	if current_gps_data and not force_refresh:
		logger.debug('Using cached GPS data')
		return current_gps_data
	acquire_wakelock('GPS_ACQUISITION')
	try:
		gnss_power_on()
		logger.info('Getting GPS fix (timeout: {}s, acq_poll: {}s)...'.format(
			timeout, GPS_ACQ_POLL_INTERVAL))
		start_time = utime.time()
		gps_date  = None
		gps_time  = None
		candidate = None
		while (utime.time() - start_time) < timeout:
			size, data = quecgnss.read(2048)
			if size > 0:
				for line in data.decode().split('\r\n'):
					if 'RMC' in line and line.startswith('$G'):
						rmc = parse_gnrmc(line)
						if rmc:
							gps_date = rmc['date']
							gps_time = rmc['time'][:6]
					elif line.startswith('$GNGGA') or line.startswith('$GPGGA'):
						gga = parse_gga(line)
						if gga and gga['fix'] != '0':
							lat_dec = convert_to_decimal(gga['lat'], gga['lat_dir'])
							lon_dec = convert_to_decimal(gga['lon'], gga['lon_dir'])
							if lat_dec is not None and lon_dec is not None:
								candidate = {
									'time':      gga['time'],
									'latitude':  lat_dec,
									'longitude': lon_dec,
									'lat_raw':   gga['lat'],
									'lon_raw':   gga['lon'],
									'lat_dir':   gga['lat_dir'],
									'lon_dir':   gga['lon_dir'],
									'satellites': int(gga['sats']),
									'altitude':  float(gga['alt']),
									'fix_quality': int(gga['fix']),
									'speed':     0,
									'course':    0,
									'is_real_time': 0,
								}
				if candidate is not None and gps_date is not None and gps_time is not None:
					candidate['gps_datetime'] = gps_date + gps_time
					logger.info('GPS Fix! {:.6f}, {:.6f} ({} sats) dt={}'.format(
						candidate['latitude'], candidate['longitude'],
						candidate['satellites'], candidate['gps_datetime']))
					if storage:
						if not storage.save_last_location(candidate):
							logger.warn('save_last_location failed — fallback may use stale position')
					return candidate
				if candidate is not None:
					logger.debug('GPS position found, waiting for RMC datetime...')
			utime.sleep(GPS_ACQ_POLL_INTERVAL)
		logger.warn('GPS fix timeout after {}s'.format(timeout))
		return None
	finally:
		gnss_power_off()
		release_wakelock('GPS_ACQUISITION')
def get_tracker_datetime(gps_data=None):
	if gps_data and 'gps_datetime' in gps_data:
		d = gps_data['gps_datetime']
		return d[4:6] + d[2:4] + d[0:2] + d[6:12]
	try:
		t = utime.localtime()
		return ('{:02d}' * 6).format(t[2], t[1], t[0] % 100, t[3], t[4], t[5])
	except Exception:
		pass
	try:
		rtc = RTC()
		t = rtc.datetime()
		return ('{:02d}' * 6).format(t[2], t[1], t[0] % 100, t[4], t[5], t[6])
	except Exception:
		pass
	return '000000000000'
def sync_system_time_from_gps(gps_datetime):
	try:
		try:
			old_t   = utime.localtime()
			old_str = '{:04d}-{:02d}-{:02d} {:02d}:{:02d}:{:02d}'.format(*old_t[:6])
			old_ts  = utime.mktime(old_t)
		except Exception:
			old_str = 'unknown'
			old_ts  = 0
		day    = int(gps_datetime[0:2])
		month  = int(gps_datetime[2:4])
		year   = int('20' + gps_datetime[4:6])
		hour   = int(gps_datetime[6:8])
		minute = int(gps_datetime[8:10])
		second = int(gps_datetime[10:12])
		try:
			import usr.config.settings as _cfg
			min_year = getattr(_cfg, 'GNSS_MIN_VALID_YEAR', 2024)
			max_year = getattr(_cfg, 'GNSS_MAX_VALID_YEAR', 2035)
		except Exception:
			min_year, max_year = 2024, 2035
		if not (min_year <= year <= max_year):
			logger.warn('GPS year {} out of valid range [{}-{}] — skipping RTC sync'.format(
				year, min_year, max_year))
			return old_str, None, False
		rtc = RTC()
		rtc.datetime((year, month, day, 0, hour, minute, second, 0))
		utime.setTimeZone(0)
		new_t   = utime.localtime()
		new_str = '{:04d}-{:02d}-{:02d} {:02d}:{:02d}:{:02d}'.format(*new_t[:6])
		new_ts  = utime.mktime(new_t)
		jump_secs = int(new_ts - old_ts)
		jumped    = jump_secs < 0
		logger.info('System & RTC time synced from GPS')
		logger.info('Time change: {} -> {} (backwards={}, delta={}s)'.format(
			old_str, new_str, jumped, jump_secs))
		return old_str, new_str, jump_secs
	except Exception as e:
		logger.warn('GPS time sync failed: {}'.format(e))
		return None, None, False