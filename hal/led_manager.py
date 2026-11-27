import utime,_thread
from machine import Pin,Timer
from misc import USB
from usr.drivers.led_driver import LED
from usr.utils.logger import get_logger
logger=get_logger('leds')
GREEN_GPIO_NUM=42
RED_GPIO_NUM=26
NET_MODE_GPIO=14
NET_FAST_ON=100
NET_FAST_OFF=100
NET_SLOW_ON=500
NET_SLOW_OFF=500
NET_FAST_SECS=20
SOS_ON=500
SOS_OFF=500
RESTART_ON=100
RESTART_OFF=100
RESTART_SECS=5
POWERDOWN_ON=500
POWERDOWN_OFF=500
POWERDOWN_SECS=3
LOW_BATT_ON=300
LOW_BATT_OFF=300
CHARGE_DURATION_MS=8000
CHARGE_POLL_MS=2000
_PRIO_IDLE=1
_PRIO_CHARGE=2
_PRIO_ACTIVE=3
_PRIO_RESTART=4
_green_led=None
_red_led=None
_usb=None
_charge_state=0
_state_lock=_thread.allocate_lock()
_green_priority=_PRIO_IDLE
_red_priority=_PRIO_IDLE
_red_owner=''
_initialized=False
_low_batt_timer=None
_low_batt_active=False
LOW_BATT_BURST_MS=10000
LOW_BATT_CYCLE_MS=60000
def init_leds():
	global _green_led,_red_led,_usb,_charge_state,_initialized
	if _initialized:return
	try:_green_led=LED();_green_led.add_gpio(Pin(Pin.GPIO42,Pin.OUT,Pin.PULL_DISABLE,0));logger.info('Green LED  initialized (GPIO{})'.format(GREEN_GPIO_NUM));_red_led=LED();_red_led.add_gpio(Pin(Pin.GPIO26,Pin.OUT,Pin.PULL_DISABLE,0));logger.info('Red LED    initialized (GPIO{})'.format(RED_GPIO_NUM));_green_led.off();_red_led.off();_usb=USB();ret=_usb.setCallback(_usb_callback);logger.info('Charging monitor USB callback registered (ret={})'.format(ret));cur=_usb.getStatus();charge_at_boot=1 if cur==1 else 0;_charge_state=charge_at_boot;logger.info('Charging monitor started (USB at boot={})'.format(charge_at_boot));_charging_on() if cur==1 else None;_initialized=True
	except Exception as e:logger.error('LED init failed: {}'.format(e))
def _ready():return _initialized and _green_led is not None and _red_led is not None
def net_mode_off():
	try:net_pin=Pin(Pin.GPIO14,Pin.OUT,Pin.PULL_DISABLE,0);net_pin.write(0);logger.info('NET_MODE LED: GPIO14 driven LOW (override)')
	except Exception as e:logger.warn('NET_MODE LED off failed: {}'.format(e))
def net_reg_start():
	global _green_priority
	if not _ready():return
	with _state_lock:
		if _green_priority<=_PRIO_ACTIVE:_green_priority=_PRIO_ACTIVE;_green_led.start_flicker(NET_FAST_ON,NET_FAST_OFF);logger.info('Green LED: network reg fast blink')
def net_reg_slow():
	global _green_priority
	if not _ready():return
	with _state_lock:
		if _green_priority==_PRIO_ACTIVE:_green_led.start_flicker(NET_SLOW_ON,NET_SLOW_OFF);logger.info('Green LED: network reg slow blink')
def net_reg_done():
	global _green_priority
	if not _ready():return
	with _state_lock:
		if _green_priority==_PRIO_ACTIVE:_green_priority=_PRIO_IDLE;_green_led.stop_flicker();logger.info('Green LED: network reg done, off')
def _charging_on():
	global _green_priority
	if not _ready():return
	with _state_lock:
		if _green_priority>=_PRIO_ACTIVE:logger.debug('Charging indicator skipped (higher priority active)');return
		_green_priority=_PRIO_CHARGE;_green_led.stop_flicker();_green_led.on();logger.info('Green LED: charging indicator ON (USB detected, will turn off in {}ms)'.format(CHARGE_DURATION_MS))
	utime.sleep_ms(CHARGE_DURATION_MS)
	with _state_lock:
		if _green_priority==_PRIO_CHARGE:_green_priority=_PRIO_IDLE;_green_led.off();logger.info('Green LED: charging indicator OFF')
def get_charge_state():
	global _charge_state
	try:
		if _usb is not None:
			live=_usb.getStatus();_charge_state=1 if live==1 else 0
	except Exception as e:logger.warn('USB getStatus poll failed, using cached charge state: {}'.format(e))
	return _charge_state
def _usb_callback(conn_status):
	global _charge_state,_green_priority
	_charge_state=1 if conn_status==1 else 0
	logger.debug('USB charge state: {}'.format('CONNECTED' if conn_status==1 else 'DISCONNECTED'))
	if conn_status==1:logger.info('USB charge detected — triggering green LED indicator');_charging_on()
	else:
		with _state_lock:
			if _green_priority==_PRIO_CHARGE:_green_priority=_PRIO_IDLE;_green_led.stop_flicker();logger.info('Green LED: charging indicator OFF (USB removed)')
def sos_on():
	global _red_priority,_red_owner
	if not _ready():return
	with _state_lock:
		if _red_priority<_PRIO_RESTART:_red_priority=_PRIO_ACTIVE;_red_owner='sos';_red_led.start_flicker(SOS_ON,SOS_OFF);logger.warn('Red LED: SOS blink ON')
def sos_off():
	global _red_priority,_red_owner
	if not _ready():return
	with _state_lock:
		if _red_priority==_PRIO_ACTIVE and _red_owner=='sos':_red_owner='';_red_priority=_PRIO_IDLE;_red_led.stop_flicker();logger.info('Red LED: SOS cleared, off')
def restart_flash():
	global _green_priority,_red_priority
	if not _ready():utime.sleep(RESTART_SECS);return
	cycles=RESTART_SECS*1000//(RESTART_ON+RESTART_OFF)
	with _state_lock:_green_priority=_PRIO_RESTART;_red_priority=_PRIO_RESTART;_green_led.stop_flicker();_red_led.stop_flicker()
	logger.warn('Both LEDs: restart flash START ({} cycles)'.format(cycles));_green_led.start_flicker(RESTART_ON,RESTART_OFF,cycles);_red_led.start_flicker(RESTART_ON,RESTART_OFF,cycles);utime.sleep_ms(cycles*(RESTART_ON+RESTART_OFF)+200)
	with _state_lock:_green_priority=_PRIO_IDLE;_red_priority=_PRIO_IDLE;_green_led.stop_flicker();_red_led.stop_flicker()
	logger.warn('Both LEDs: restart flash END')
def low_battery_alert_start():
	global _red_priority,_red_owner
	if not _ready():return
	with _state_lock:
		if _red_priority<_PRIO_ACTIVE:_red_priority=_PRIO_ACTIVE;_red_owner='low_batt';_red_led.start_flicker(LOW_BATT_ON,LOW_BATT_OFF);logger.warn('Red LED: low battery alert blink ON')
def low_battery_alert_stop():
	global _red_priority,_red_owner
	if not _ready():return
	with _state_lock:
		if _red_owner=='low_batt':_red_owner='';_red_priority=_PRIO_IDLE;_red_led.stop_flicker();logger.info('Red LED: low battery alert blink OFF')
def powerdown_flash():
	global _green_priority,_red_priority
	if not _ready():utime.sleep(POWERDOWN_SECS);return
	cycles=POWERDOWN_SECS*1000//(POWERDOWN_ON+POWERDOWN_OFF)
	with _state_lock:_red_priority=_PRIO_RESTART;_green_priority=_PRIO_RESTART;_red_led.stop_flicker();_green_led.stop_flicker();_green_led.off()
	logger.warn('Red LED: powerdown flash START ({} cycles)'.format(cycles));_red_led.start_flicker(POWERDOWN_ON,POWERDOWN_OFF,cycles);utime.sleep_ms(cycles*(POWERDOWN_ON+POWERDOWN_OFF)+200)
	with _state_lock:_red_priority=_PRIO_IDLE;_green_priority=_PRIO_IDLE;_red_led.stop_flicker();_red_led.off()
	logger.warn('Red LED: powerdown flash END')
def _low_batt_burst(timer):
	global _low_batt_active
	if not _ready()or not _low_batt_active:return
	if _charge_state==1:logger.debug('Low batt burst skipped (charging)');return
	with _state_lock:
		if _red_priority>=_PRIO_ACTIVE and _red_owner!='low_batt':logger.debug('Low batt burst skipped (higher priority)');return
	low_battery_alert_start()
	utime.sleep_ms(LOW_BATT_BURST_MS)
	low_battery_alert_stop()
def low_battery_periodic_start():
	global _low_batt_timer,_low_batt_active
	_low_batt_active=True
	if _low_batt_timer is not None:
		try:_low_batt_timer.stop()
		except Exception:pass
	_low_batt_timer=Timer(Timer.Timer2);_low_batt_timer.start(period=LOW_BATT_CYCLE_MS,mode=Timer.PERIODIC,callback=_low_batt_burst);logger.warn('Low battery periodic blink started ({}s burst / {}s cycle)'.format(LOW_BATT_BURST_MS//1000,LOW_BATT_CYCLE_MS//1000))
	_low_batt_burst(None)
def low_battery_periodic_stop():
	global _low_batt_timer,_low_batt_active
	_low_batt_active=False
	if _low_batt_timer is not None:
		try:_low_batt_timer.stop()
		except Exception:pass
		_low_batt_timer=None
	low_battery_alert_stop();logger.info('Low battery periodic blink stopped')
