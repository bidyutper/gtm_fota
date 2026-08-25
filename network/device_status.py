import net,utime
from misc import Power
from usr.utils.logger import get_logger
logger=get_logger('status')
def _mv_to_level(mv):
	if mv<3000:return 0
	elif mv<3200:return 1
	elif mv<3400:return 2
	elif mv<3700:return 3
	elif mv<3900:return 4
	elif mv<4100:return 5
	else:return 6
def get_battery_voltage_level(config):
	try:
		mv=Power.getVbatt();level=_mv_to_level(mv)
		logger.battery('Battery: {} mV -> Level {}'.format(mv,level));return mv,level
	except Exception as e:logger.warn('Battery read failed: {} (fallback {})'.format(e,config.DEFAULT_VOLTAGE_LEVEL));return 3700,config.DEFAULT_VOLTAGE_LEVEL
def get_battery_level_stable(config,samples=None,delay_ms=None):
	if samples is None:samples=getattr(config,'LOW_BATTERY_CONFIRM_SAMPLES',3)
	if delay_ms is None:delay_ms=getattr(config,'LOW_BATTERY_SAMPLE_DELAY_MS',200)
	if samples<=1:return get_battery_voltage_level(config)
	readings=[]
	try:
		for i in range(samples):
			mv=Power.getVbatt();readings.append(mv)
			if i<samples-1:utime.sleep_ms(delay_ms)
		readings.sort();median_mv=readings[len(readings)//2];median_level=_mv_to_level(median_mv)
		logger.battery('Battery stable read ({} samples): {} mV -> Level {} [raw={}]'.format(samples,median_mv,median_level,readings))
		return median_mv,median_level
	except Exception as e:
		logger.warn('Stable battery read failed ({}), single-sample fallback'.format(e))
		return get_battery_voltage_level(config)
def get_gsm_signal_strength(config):
	try:
		csq=net.csqQueryPoll()
		if csq==-1 or csq==99:logger.warn('Signal query failed (CSQ={}), fallback'.format(csq));return 0,config.DEFAULT_GSM_SIGNAL
		if csq<=6:signal=0
		elif csq<=12:signal=1
		elif csq<=18:signal=2
		elif csq<=24:signal=3
		else:signal=4
		logger.debug('Signal: CSQ {} -> Level {}'.format(csq,signal));return csq,signal
	except Exception as e:logger.warn('Signal read failed: {} (fallback {})'.format(e,config.DEFAULT_GSM_SIGNAL));return 0,config.DEFAULT_GSM_SIGNAL
def wait_for_network(config):
	from usr.hal import led_manager;timeout=config.NETWORK_REGISTRATION_TIMEOUT;logger.info('Waiting for network registration...');led_manager.net_reg_start();slow_triggered=False;start=utime.time()
	while utime.time()-start<timeout:
		elapsed=utime.time()-start
		if not slow_triggered and elapsed>=led_manager.NET_FAST_SECS:led_manager.net_reg_slow();slow_triggered=True
		try:
			state_result=net.getState()
			if state_result==-1:logger.warn('net.getState() failed, retrying...');utime.sleep(2);continue
			voice_state=state_result[0][0];data_state=state_result[1][0]
			if data_state in(1,5)or voice_state in(1,5):logger.info('Network REGISTERED (voice={}, data={})'.format(voice_state,data_state));led_manager.net_reg_done();return True
			logger.debug('Waiting... (voice={}, data={})'.format(voice_state,data_state))
		except Exception as e:logger.warn('wait_for_network error: {}'.format(e))
		utime.sleep(2)
	logger.error('Network registration TIMEOUT');led_manager.net_reg_done();return False
def build_device_status(config,current_gps_data,alarm_code=None,voltage_level=None,gsm_signal=None):
	if voltage_level is None:_,voltage_level=get_battery_voltage_level(config)
	if gsm_signal is None:_,gsm_signal=get_gsm_signal_strength(config)
	from usr.hal import led_manager as _led_mgr;return{'defend':config.DEFAULT_DEFEND,'charge':_led_mgr.get_charge_state(),'alarm':alarm_code if alarm_code is not None else config.DEFAULT_ALARM,'gps': 1 if (current_gps_data and not current_gps_data.get('is_fallback', False)) else 0,'power':config.DEFAULT_POWER,'voltage_level':voltage_level,'gsm_signal':gsm_signal}
def set_gt06_device_status(gt06_obj,config,current_gps_data,alarm_code=None,log_detail=False):
	battery_mv,voltage_level=get_battery_voltage_level(config);csq,gsm_signal=get_gsm_signal_strength(config)
	if log_detail:logger.info('Device Status Update:');logger.info('   Battery: {} mV -> Level {}/6'.format(battery_mv,voltage_level));logger.info('   Signal: CSQ {} -> Level {}/4'.format(csq,gsm_signal));logger.info('   GPS: {}'.format('FIXED' if (current_gps_data and not current_gps_data.get('is_fallback', False)) else 'NO FIX'))
	status=build_device_status(config,current_gps_data,alarm_code,voltage_level,gsm_signal);gt06_obj.set_device_status(**status)
	if log_detail:logger.debug('Device status updated for transmission')