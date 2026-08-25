import utime, _thread
from machine import Pin
from usr.utils.logger import get_logger
from usr.hal.power import acquire_wakelock, release_wakelock
from usr.hal import led_manager as _led
logger = get_logger('sos')
_sos_pin             = None
_last_sos_state      = 1
_sos_thread_running  = False
_on_sos_triggered    = None
_on_sos_released     = None
_storage_ref         = None
SOS_DEBOUNCE_COUNT = 3
def set_alarm_handlers(on_triggered, on_released=None, storage=None):
	global _on_sos_triggered, _on_sos_released, _storage_ref
	_on_sos_triggered = on_triggered
	_on_sos_released  = on_released
	_storage_ref      = storage
def init_sos_gpio(config):
	global _sos_pin, _last_sos_state, _sos_thread_running
	_sos_pin = Pin(config.SOS_GPIO_NUM, Pin.IN, Pin.PULL_PU)
	utime.sleep_ms(50)
	_last_sos_state     = _sos_pin.read()
	_sos_thread_running = True
	_thread.start_new_thread(_sos_monitor_thread, (config,))
	logger.info('SOS GPIO{} initialized (PULL-UP), initial state: {}'.format(
		config.SOS_GPIO_NUM, _last_sos_state))
	logger.info('SOS monitor thread started (poll: 50ms, debounce: {} reads = {}ms)'.format(
		SOS_DEBOUNCE_COUNT, SOS_DEBOUNCE_COUNT * 50))
def _sos_monitor_thread(config):
	global _last_sos_state, _sos_thread_running
	debounce_count  = 0
	candidate_state = _last_sos_state
	logger.info('SOS thread running')
	while _sos_thread_running:
		try:
			if _sos_pin is None:
				utime.sleep_ms(50)
				continue
			current = _sos_pin.read()
			if current != candidate_state:
				candidate_state = current
				debounce_count  = 1
			elif debounce_count < SOS_DEBOUNCE_COUNT:
				debounce_count += 1
			if debounce_count >= SOS_DEBOUNCE_COUNT and candidate_state != _last_sos_state:
				confirmed_state = candidate_state
				_last_sos_state = confirmed_state
				if confirmed_state == config.SOS_TRIGGER_STATE:
					logger.warn('SOS TRIGGERED (GPIO{}, debounced)'.format(config.SOS_GPIO_NUM))
					_led.sos_on()
					acquire_wakelock('SOS_ALARM')
					try:
						if _on_sos_triggered:
							_on_sos_triggered(_storage_ref)
					finally:
						release_wakelock('SOS_ALARM')
				else:
					logger.info('SOS released (GPIO{})'.format(config.SOS_GPIO_NUM))
					_led.sos_off()
					acquire_wakelock('SOS_CLEAR')
					try:
						if _on_sos_released:
							_on_sos_released()
					finally:
						release_wakelock('SOS_CLEAR')
		except Exception as e:
			logger.error('SOS thread error: {}'.format(e))
		utime.sleep_ms(50)
	logger.warn('SOS monitor thread stopped')
def stop_sos_thread():
	global _sos_thread_running
	_sos_thread_running = False