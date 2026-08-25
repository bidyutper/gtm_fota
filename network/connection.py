import net
import modem
import utime
from usr.utils.logger import get_logger
from usr.hal.power import NETWORK_STATUS_CACHE_DURATION
logger = get_logger('conn')
_gt06_obj = None
_last_connection_time = 0
_connection_active = False
_last_network_check = 0
_cached_network_state = False
_data_service_available = False
_last_data_service_state = False
_server_failed_until = 0
def mark_server_unreachable(cooldown_seconds):
	global _server_failed_until
	_server_failed_until = utime.time() + cooldown_seconds
	logger.warn('Server unreachable – cooldown {}s (retry after {})'.format(
		cooldown_seconds,
		utime.strftime('%H:%M:%S', utime.localtime(_server_failed_until))
		if hasattr(utime, 'strftime') else str(_server_failed_until)
	))
def is_server_cooldown_active():
	return utime.time() < _server_failed_until
def reset_server_cooldown():
	global _server_failed_until
	if _server_failed_until > 0:
		logger.info('Server cooldown reset after RTC backwards jump')
	_server_failed_until = 0
def _server_command_callback(args):
	logger.debug('Server command: %s' % str(args))
def init_gt06(config):
	global _gt06_obj
	from usr.protocol.gt06 import GT06
	server_domain = getattr(config, 'GT06_SERVER_DOMAIN', '').strip()
	server_ip = getattr(config, 'GT06_SERVER_IP', '').strip()
	if server_domain:
		_gt06_obj = GT06(
			domain=server_domain,
			port=config.GT06_SERVER_PORT,
			timeout=config.GT06_SOCKET_TIMEOUT,
			retry_count=config.GT06_RETRY_COUNT,
			life_time=config.GT06_HEARTBEAT_INTERVAL,
		)
		_gt06_obj.set_callback(_server_command_callback)
		logger.info('GT06 initialized (domain: {}:{})'.format(
			server_domain, config.GT06_SERVER_PORT))
	elif server_ip:
		_gt06_obj = GT06(
			ip=server_ip,
			port=config.GT06_SERVER_PORT,
			timeout=config.GT06_SOCKET_TIMEOUT,
			retry_count=config.GT06_RETRY_COUNT,
			life_time=config.GT06_HEARTBEAT_INTERVAL,
		)
		_gt06_obj.set_callback(_server_command_callback)
		logger.info('GT06 initialized (IP: {}:{})'.format(
			server_ip, config.GT06_SERVER_PORT))
	else:
		raise ValueError('No server IP or domain configured')
	return _gt06_obj
def get_gt06():
	return _gt06_obj
def set_gt06_callback(callback):
	if _gt06_obj and callable(callback):
		_gt06_obj.set_callback(callback)
		logger.debug('GT06 server callback registered')
def connect_to_server(cooldown_seconds=None):
	global _last_connection_time, _connection_active, _server_failed_until
	if is_server_cooldown_active():
		remaining = int(_server_failed_until - utime.time())
		logger.battery('Server cooldown active ({}s remaining) – skipping connect'.format(remaining))
		return False
	try:
		if _gt06_obj and _gt06_obj.status() == 0:
			logger.battery('Already connected, reusing connection')
			_last_connection_time = utime.time()
			_connection_active = True
			return True
		logger.battery('Connecting to GT06 server...')
		if _gt06_obj and _gt06_obj.status() != 0:
			try:
				_gt06_obj.disconnect()
			except Exception:
				pass
			utime.sleep(1)
		if _gt06_obj.connect():
			logger.battery('GT06 socket connected')
			imei = modem.getDevImei()
			if _gt06_obj.login(imei):
				logger.battery('GT06 login successful')
				_last_connection_time = utime.time()
				_connection_active = True
				_server_failed_until = 0
				utime.sleep(1)
				return True
			else:
				logger.error('GT06 login failed')
				_set_cooldown(cooldown_seconds)
				return False
		else:
			logger.error('GT06 connection failed')
			_set_cooldown(cooldown_seconds)
			return False
	except Exception as e:
		logger.error('Error connecting to server: {}'.format(e))
		_set_cooldown(cooldown_seconds)
		return False
def _set_cooldown(cooldown_seconds):
	if cooldown_seconds is None:
		try:
			import usr.config.settings as _cfg
			cooldown_seconds = _cfg.GPS_REPORT_INTERVAL
		except Exception:
			cooldown_seconds = 120
	mark_server_unreachable(cooldown_seconds)
def disconnect_from_server():
	global _connection_active
	try:
		if _gt06_obj and _gt06_obj.status() == 0:
			logger.battery('Disconnecting from server...')
			_gt06_obj.disconnect()
			_connection_active = False
			logger.battery('Disconnected (battery saving)')
			return True
		else:
			_connection_active = False
			return True
	except Exception as e:
		logger.error('Error disconnecting: {}'.format(e))
		_connection_active = False
		return False
def check_idle_disconnect(idle_timeout=30):
	global _last_connection_time, _connection_active
	if not _connection_active:
		return
	if _gt06_obj and _gt06_obj.status() == 0:
		idle_time = utime.time() - _last_connection_time
		if idle_time > idle_timeout:
			logger.battery('Connection idle {}s, disconnecting...'.format(idle_time))
			disconnect_from_server()
def touch_connection():
	global _last_connection_time
	_last_connection_time = utime.time()
def check_data_service_cached(force_check=False):
	global _last_network_check, _cached_network_state
	now = utime.time()
	if not force_check and (now - _last_network_check) < NETWORK_STATUS_CACHE_DURATION:
		return _cached_network_state
	try:
		state_result = net.getState()
		if state_result == -1:
			_cached_network_state = False
		else:
			voice_state = state_result[0][0]
			data_state = state_result[1][0]
			_cached_network_state = data_state in (1, 5) or voice_state in (1, 5)
		_last_network_check = now
		return _cached_network_state
	except Exception as e:
		logger.error('Error checking network: {}'.format(e))
		_cached_network_state = False
		_last_network_check = now
		return False
def check_data_service():
	global _data_service_available, _last_data_service_state
	try:
		state_result = net.getState()
		if state_result == -1:
			logger.error('Network state query failed')
			_data_service_available = False
			return False
		voice_state = state_result[0][0]
		data_state = state_result[1][0]
		is_registered = data_state in (1, 5) or voice_state in (1, 5)
		_data_service_available = is_registered
		if _data_service_available != _last_data_service_state:
			if _data_service_available:
				logger.info('Data service ONLINE (data={}, voice={})'.format(data_state, voice_state))
			else:
				logger.warn('Data service OFFLINE (data={}, voice={})'.format(data_state, voice_state))
			_last_data_service_state = _data_service_available
		return _data_service_available
	except Exception as e:
		logger.error('Error checking data service: {}'.format(e))
		_data_service_available = False
		return False