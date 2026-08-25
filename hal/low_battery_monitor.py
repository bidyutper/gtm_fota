import utime
from usr.utils.logger import get_logger
from usr.network.device_status import get_battery_voltage_level
logger=get_logger('low_batt')
_alarm_active=False
_last_alarm_time=0
_on_low_battery_triggered=None
_on_low_battery_cleared=None
def set_low_battery_handlers(on_triggered,on_cleared=None):
	global _on_low_battery_triggered,_on_low_battery_cleared
	_on_low_battery_triggered=on_triggered;_on_low_battery_cleared=on_cleared
	logger.info('Low battery handlers registered')
def check_low_battery(config,force_check=False):
	global _alarm_active,_last_alarm_time
	if not getattr(config,'LOW_BATTERY_ALARM_ENABLE',False):return False,0,0
	alarm_threshold=getattr(config,'LOW_BATTERY_ALARM_VOLTAGE_MV',3400);recovery_threshold=getattr(config,'LOW_BATTERY_RECOVERY_VOLTAGE_MV',3600)
	cooldown=getattr(config,'LOW_BATTERY_ALARM_COOLDOWN',300)
	samples=getattr(config,'LOW_BATTERY_ALARM_SAMPLES',3);sample_delay_ms=getattr(config,'LOW_BATTERY_ALARM_SAMPLE_DELAY_MS',500);readings=[]
	for i in range(samples):
		try:voltage_mv,voltage_level=get_battery_voltage_level(config);readings.append((voltage_mv,voltage_level));utime.sleep_ms(sample_delay_ms) if i<samples-1 else None
		except Exception as e:logger.error('Battery reading failed: {}'.format(e));return False,0,0
	readings.sort(key=lambda x:x[0]);median_mv,median_level=readings[len(readings)//2]
	logger.debug('Battery check: {} mV (level {}/6), threshold {} mV, samples={}'.format(median_mv,median_level,alarm_threshold,samples))
	if median_mv<alarm_threshold:
		if not _alarm_active:
			logger.warn('LOW BATTERY DETECTED: {} mV < {} mV threshold'.format(median_mv,alarm_threshold));_alarm_active=True;_last_alarm_time=utime.time()
			if _on_low_battery_triggered:
				try:_on_low_battery_triggered(median_mv,median_level)
				except Exception as e:logger.error('Low battery callback error: {}'.format(e))
			return True,median_mv,median_level
		else:
			elapsed=utime.time()-_last_alarm_time
			if elapsed>=cooldown:
				logger.warn('LOW BATTERY ALERT (repeat after {}s cooldown): {} mV < {} mV'.format(int(elapsed),median_mv,alarm_threshold));_last_alarm_time=utime.time()
				if _on_low_battery_triggered:
					try:_on_low_battery_triggered(median_mv,median_level)
					except Exception as e:logger.error('Low battery callback error: {}'.format(e))
				return True,median_mv,median_level
			else:
				logger.debug('Low battery alarm in cooldown ({}/{} s)'.format(int(elapsed),cooldown));return False,median_mv,median_level
	elif median_mv>=recovery_threshold and _alarm_active:
		logger.info('Battery recovered: {} mV >= {} mV threshold'.format(median_mv,recovery_threshold));_alarm_active=False
		if _on_low_battery_cleared:
			try:_on_low_battery_cleared(median_mv,median_level)
			except Exception as e:logger.error('Battery recovery callback error: {}'.format(e))
		return False,median_mv,median_level
	return False,median_mv,median_level
def is_alarm_active():return _alarm_active
def reset_alarm_state():global _alarm_active,_last_alarm_time;_alarm_active=False;_last_alarm_time=0;logger.info('Low battery alarm state reset')
def get_alarm_status():return{'active':_alarm_active,'last_alarm_time':_last_alarm_time,'last_alarm_age':utime.time()-_last_alarm_time if _last_alarm_time>0 else None}
def format_status_message(voltage_mv,voltage_level,alarm_threshold):percent=((voltage_mv-3000)/(4200-3000)*100);percent=max(0,min(100,percent));return'Battery: {} mV ({:.0f}%), Level {}/6, Threshold {} mV'.format(voltage_mv,percent,voltage_level,alarm_threshold)
