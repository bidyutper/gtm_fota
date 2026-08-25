import pm,utime
from usr.utils.logger import get_logger
logger=get_logger('power')
ENABLE_AUTOSLEEP=True
ADAPTIVE_LOOP_SLEEP=True
GPS_POLLING_INTERVAL=5
NETWORK_STATUS_CACHE_DURATION=10
ENABLE_PSM=False
ENABLE_GNSS_POWERDOWN=False
PSM_TAU_HOURS=4
PSM_ACTIVE_MINUTES=10
WAKELOCK_NAME='tracker'
_lpm_fd=None
_autosleep_enabled=False
def init_power_management():
	global _lpm_fd,_autosleep_enabled;logger.battery('='*60);logger.battery('INITIALIZING POWER MANAGEMENT');logger.battery('='*60)
	if not ENABLE_AUTOSLEEP:logger.battery('Autosleep DISABLED – debug mode');return
	try:
		_lpm_fd=pm.create_wakelock(WAKELOCK_NAME,len(WAKELOCK_NAME))
		if _lpm_fd<0:logger.error('Failed to create wakelock (fd={})'.format(_lpm_fd));return
		logger.battery("Wakelock created: '{}' (fd={})".format(WAKELOCK_NAME,_lpm_fd));result=pm.autosleep(1);_autosleep_enabled=True
		if result==0:logger.battery('Autosleep ENABLED')
		else:logger.battery('Autosleep returned: {} (assuming enabled)'.format(result))
		logger.battery('Active wakelocks: {}'.format(pm.get_wakelock_num()));logger.battery('='*60)
	except Exception as e:logger.error('Power management init failed: {}'.format(e));_autosleep_enabled=False
def acquire_wakelock(operation_name='operation'):
	if not ENABLE_AUTOSLEEP or _lpm_fd is None:return
	try:
		result=pm.wakelock_lock(_lpm_fd)
		if result==0:logger.battery('Wakelock LOCKED for: {}'.format(operation_name))
		else:logger.warn('Wakelock lock returned: {}'.format(result))
	except Exception as e:logger.warn('Failed to acquire wakelock: {}'.format(e))
def release_wakelock(operation_name='operation'):
	if not ENABLE_AUTOSLEEP or _lpm_fd is None:return
	try:
		result=pm.wakelock_unlock(_lpm_fd)
		if result==0:logger.battery('Wakelock UNLOCKED after: {}'.format(operation_name))
		else:logger.warn('Wakelock unlock returned: {}'.format(result))
		num=pm.get_wakelock_num()
		if num>0:logger.battery('  {} wakelocks still active'.format(num))
	except Exception as e:logger.warn('Failed to release wakelock: {}'.format(e))
def configure_cellular_psm():
	if not ENABLE_PSM:logger.battery('PSM disabled in configuration');return
	logger.battery('Attempting PSM configuration...')
	try:
		result=pm.set_psm_time(1,PSM_TAU_HOURS,1,PSM_ACTIVE_MINUTES)
		if result:
			logger.battery('PSM configured: TAU={}h, Active={}min'.format(PSM_TAU_HOURS,PSM_ACTIVE_MINUTES))
			try:
				psm_config=pm.get_psm_time()
				if psm_config:logger.battery('PSM verified: {}'.format(str(psm_config)))
			except Exception:pass
		else:logger.battery('PSM configuration returned False')
	except AttributeError as e:logger.battery('PSM not available on this module: {}'.format(e))
	except Exception as e:logger.battery('PSM configuration failed: {}'.format(e))
def gnss_power_on():
	if not ENABLE_GNSS_POWERDOWN:return
	try:import modem;logger.battery('Powering ON GNSS module...');modem.setGnssEnable(1);utime.sleep(1);logger.battery('GNSS powered ON')
	except Exception as e:logger.error('Failed to power on GNSS: {}'.format(e))
def gnss_power_off():
	if not ENABLE_GNSS_POWERDOWN:return
	try:import modem;logger.battery('Powering OFF GNSS module...');modem.setGnssEnable(0);logger.battery('GNSS powered OFF (saving ~50 mA)')
	except Exception as e:logger.error('Failed to power off GNSS: {}'.format(e))
def calculate_adaptive_sleep(time_until_next_report,gps_fix_timeout=30,gps_report_interval=60):
	if not ADAPTIVE_LOOP_SLEEP:return .5
	active_window=gps_fix_timeout+5
	if gps_report_interval<=active_window:return .5
	max_sleep=min(300,max(2,gps_report_interval//6));mid_sleep=max(2,max_sleep//4);near_sleep=max(1,max_sleep//15);far_thresh=gps_report_interval//3;mid_thresh=gps_report_interval//9;near_thresh=gps_report_interval//30;t=int(time_until_next_report)
	if t>far_thresh:sleep_duration=min(max_sleep,t-near_thresh);logger.battery('Sleep: {}s (report in {}s)'.format(sleep_duration,t))
	elif t>mid_thresh:sleep_duration=mid_sleep;logger.battery('Sleep: {}s (report in {}s)'.format(sleep_duration,t))
	elif t>near_thresh:sleep_duration=near_sleep;logger.battery('Sleep: {}s (report in {}s)'.format(sleep_duration,t))
	else:sleep_duration=.5
	return sleep_duration