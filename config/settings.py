_Q='ACCELEROMETER_TYPE'
_P='LOW_BATTERY_RECOVERY_VOLTAGE_MV'
_O='LOW_BATTERY_ALARM_VOLTAGE_MV'
_N='LOW_BATTERY_ALARM_ENABLE'
_M='SMS_SOS_ENABLE'
_L='GNSS_CONSTELLATION'
_K='MAX_ALARM_EVENTS'
_J='MAX_BUFFER_POINTS'
_I='GT06_SERVER_PORT'
_H='GPS_REACQ_TIMEOUT'
_G='GPS_FIX_TIMEOUT'
_F='GT06_SERVER_IP'
_E='GPS_REPORT_INTERVAL'
_D='GT06_SERVER_DOMAIN'
_C=False
_B=True
_A=None
import ujson,uos
CONFIG_FILE_JSON='/usr/config.json'
LAST_LOCATION_FILE='/usr/last_location.json'
GPS_BUFFER_FILE='/usr/gps_buffer.dat'
GPS_INDEX_FILE='/usr/gps_buffer.idx'
GPS_REPORT_INTERVAL=180
GPS_FIX_TIMEOUT=30
GPS_REACQ_TIMEOUT=15
GT06_SERVER_IP='122.176.33.95'
GT06_SERVER_PORT=5023
GT06_SERVER_DOMAIN=''
GT06_SOCKET_TIMEOUT=5
GT06_RETRY_COUNT=1
GT06_HEARTBEAT_INTERVAL=180
LIVE_REPORT_MAX_RETRIES=2
HISTORICAL_UPLOAD_MAX_RETRIES=1
RETRY_DELAY_SECONDS=2
MAX_BUFFER_POINTS=700
FIFO_BATCH_DELETE_SIZE=100
HISTORICAL_BATCH_SIZE=5
HISTORICAL_UPLOAD_TIME_LIMIT=8
HISTORICAL_UPLOAD_THROTTLE=10
HISTORICAL_UPLOAD_SAFETY_BUFFER=15
FUTURE_TIMESTAMP_TOLERANCE_SECS=600
FALLBACK_MAX_AGE_SECS=300
GNSS_MIN_VALID_YEAR=2024
GNSS_MAX_VALID_YEAR=2035
GGA_RMC_TIME_TOLERANCE_SECS=15
GNSS_MIN_SATELLITES=4
GNSS_MAX_HDOP=3.
MIN_SPEED_THRESHOLD_KMH=3
MAX_STATIC_DRIFT_M=50
MAX_PLAUSIBLE_SPEED_KMH=180
MAX_IDLE_JUMP_M=5000
MAX_CONSECUTIVE_FREEZE=2
GPS_BACKWARD_JUMP_THRESHOLD=60
GPS_STALE_FIX_MAX_AGE_SECS=35
LIVE_BUFFER_COLLISION_WINDOW_SECS=60
SOS_GPIO_NUM=27
SOS_TRIGGER_STATE=0
ACCELEROMETER_TYPE='LIS2DH12'
LIS2DH12_INT_PIN=-1
DEFAULT_DEFEND=1
DEFAULT_ACC=1
DEFAULT_CHARGE=0
DEFAULT_ALARM=0
DEFAULT_POWER=1
DEFAULT_VOLTAGE_LEVEL=5
DEFAULT_GSM_SIGNAL=4
GNSS_CONSTELLATION=3
GNSS_AGPS_ENABLE=1
GNSS_BACKUP_POWER=1
NETWORK_REGISTRATION_TIMEOUT=60
AUTO_RECONNECT_ENABLE=_B
OFFLINE_STORAGE_ENABLE=_B
DEBUG_LOGGING=_B
LOG_LEVEL='debug'
GPS_TIME_SYNC_ENABLE=_B
HEARTBEAT_ENABLE=_B
POST_FIX_FILTER_ENABLE=_C
TIMESTAMP_VALIDATION_ENABLE=_C
FIRMWARE_VERSION='3.4.1-driftV1.3-togglable'
FALLBACK_LATITUDE=.0
FALLBACK_LONGITUDE=.0
FALLBACK_LOCATION_NAME='Unknown'
SMS_PASSWORD='12345'
SMS_ADMIN_PHONE=''
SMS_ENABLE=_B
SMS_SOS_ENABLE=_B
FOTA_APN=''
FOTA_APN_USER=''
FOTA_APN_PASS=''
LOW_BATTERY_ALARM_ENABLE=_B
LOW_BATTERY_ALARM_VOLTAGE_MV=3400
LOW_BATTERY_RECOVERY_VOLTAGE_MV=3600
LOW_BATTERY_SMS_ENABLE=_B
LOW_BATTERY_ALARM_COOLDOWN=300
LOW_BATTERY_ALARM_SAMPLES=3
LOW_BATTERY_ALARM_SAMPLE_DELAY_MS=500
MAX_ALARM_EVENTS=10
LOW_BATTERY_SUSPEND_LEVEL=0
LOW_BATTERY_CONFIRM_SAMPLES=3
LOW_BATTERY_SAMPLE_DELAY_MS=2000
PARAM_INFO={101:(_E,int,10,3600,'GPS report interval (s)'),102:(_G,int,10,120,'GPS fix timeout (s)'),103:(_H,int,5,60,'GPS reacquisition timeout (s)'),104:('FUTURE_TIMESTAMP_TOLERANCE_SECS',int,60,3600,'Future-timestamp buffer tolerance (s)'),105:('FALLBACK_MAX_AGE_SECS',int,60,3600,'Max fallback location age when moving (s)'),106:('LIVE_BUFFER_COLLISION_WINDOW_SECS',int,0,120,'Same-cycle fallback cleanup window (s)'),107:('GPS_BACKWARD_JUMP_THRESHOLD',int,5,600,'Min backward jump that resets cycle (s)'),108:('GPS_STALE_FIX_MAX_AGE_SECS',int,5,120,'Max GNSS cached fix age vs cycle boundary (s)'),112:('GNSS_MIN_SATELLITES',int,3,12,'Min satellites to accept a fix'),113:('GNSS_MAX_HDOP',float,0,20,'Max HDOP to accept a fix'),114:('MIN_SPEED_THRESHOLD_KMH',int,0,20,'Speed below which device is treated as stationary'),115:('MAX_STATIC_DRIFT_M',int,10,500,'Max GPS drift (m) allowed while idle before freezing position'),116:('MAX_PLAUSIBLE_SPEED_KMH',int,50,500,'Implied speed (km/h) above which fix is rejected as spoof'),117:('MAX_IDLE_JUMP_M',int,1000,50000,'Max jump (m) while idle before fix rejected'),118:('MAX_CONSECUTIVE_FREEZE',int,0,20,'Max consecutive drift freezes before releasing to real position'),119:('GGA_RMC_TIME_TOLERANCE_SECS',int,1,120,'Max allowed GGA-vs-RMC time divergence (s) before fix rejected'),109:('LOW_BATTERY_SUSPEND_LEVEL',int,0,6,'Battery level to suspend GPS TX (0=off)'),110:('LOW_BATTERY_CONFIRM_SAMPLES',int,1,10,'Consecutive low-battery reads before suspend'),111:('LOW_BATTERY_SAMPLE_DELAY_MS',int,100,5000,'Delay between ADC samples for spike filter (ms)'),120:(_F,str,_A,_A,'Server IP'),121:(_I,int,1,65535,'Server port'),122:('GT06_SOCKET_TIMEOUT',int,3,30,'Socket timeout (s)'),123:('GT06_RETRY_COUNT',int,1,5,'Connection retry count'),124:('GT06_HEARTBEAT_INTERVAL',int,60,600,'Heartbeat interval (s)'),125:(_D,str,_A,_A,'Server domain (leave empty to use IP)'),140:('LIVE_REPORT_MAX_RETRIES',int,1,3,'Live report retries'),141:('HISTORICAL_UPLOAD_MAX_RETRIES',int,0,2,'Historical upload retries'),142:('RETRY_DELAY_SECONDS',int,1,5,'Retry delay (s)'),160:(_J,int,100,5000,'Max buffer points'),161:('FIFO_BATCH_DELETE_SIZE',int,50,500,'FIFO delete batch'),162:('HISTORICAL_BATCH_SIZE',int,1,10,'Upload batch size'),163:('HISTORICAL_UPLOAD_TIME_LIMIT',int,5,15,'Upload time limit (s)'),164:('HISTORICAL_UPLOAD_THROTTLE',int,5,30,'Upload throttle (s)'),165:('HISTORICAL_UPLOAD_SAFETY_BUFFER',int,10,30,'Safety buffer (s)'),166:(_K,int,10,200,'Max offline alarm events'),180:('SOS_GPIO_NUM',int,0,50,'SOS GPIO pin'),181:('SOS_TRIGGER_STATE',int,0,1,'SOS trigger state'),200:('DEFAULT_DEFEND',int,0,1,'Default defend'),201:('DEFAULT_ACC',int,0,1,'Default ACC'),202:('DEFAULT_CHARGE',int,0,1,'Default charge'),203:('DEFAULT_ALARM',int,0,4,'Default alarm'),204:('DEFAULT_POWER',int,0,1,'Default power'),205:('DEFAULT_VOLTAGE_LEVEL',int,0,6,'Default voltage level'),206:('DEFAULT_GSM_SIGNAL',int,0,4,'Default GSM signal'),220:(_L,int,0,4,'GNSS constellation'),221:('GNSS_AGPS_ENABLE',int,0,1,'AGPS enable'),222:('GNSS_BACKUP_POWER',int,0,1,'Backup power'),240:('NETWORK_REGISTRATION_TIMEOUT',int,30,300,'Network timeout (s)'),260:('DEBUG_LOGGING',bool,_A,_A,'Debug logging'),261:('LOG_LEVEL',str,_A,_A,'Log level'),280:('FALLBACK_LATITUDE',float,-90,90,'Fallback latitude'),281:('FALLBACK_LONGITUDE',float,-180,180,'Fallback longitude'),282:('FALLBACK_LOCATION_NAME',str,_A,_A,'Fallback location name'),300:('AUTO_RECONNECT_ENABLE',bool,_A,_A,'Auto reconnect'),301:('OFFLINE_STORAGE_ENABLE',bool,_A,_A,'Offline storage'),302:('GPS_TIME_SYNC_ENABLE',bool,_A,_A,'GPS time sync'),303:('HEARTBEAT_ENABLE',bool,_A,_A,'Heartbeat enable'),304:('POST_FIX_FILTER_ENABLE',bool,_A,_A,'Enable post-fix drift/velocity/idle filter (0=off default)'),305:('TIMESTAMP_VALIDATION_ENABLE',bool,_A,_A,'Enable GPS timestamp structural+GGA/RMC validation (0=off default)'),320:('SMS_PASSWORD',str,_A,_A,'SMS password'),321:('SMS_ADMIN_PHONE',str,_A,_A,'Admin phone'),322:('SMS_ENABLE',bool,_A,_A,'SMS enable'),323:(_M,bool,_A,_A,'SMS SOS alerts enable'),324:(_N,bool,_A,_A,'Low battery alarm enable'),350:('FOTA_APN',str,_A,_A,'FOTA APN name (M2M SIM)'),351:('FOTA_APN_USER',str,_A,_A,'FOTA APN username'),352:('FOTA_APN_PASS',str,_A,_A,'FOTA APN password'),325:(_O,int,2800,4200,'Low battery alarm threshold (mV)'),326:(_P,int,2800,4200,'Low battery recovery threshold (mV)'),327:('LOW_BATTERY_SMS_ENABLE',bool,_A,_A,'Low battery SMS alerts enable'),328:('LOW_BATTERY_ALARM_COOLDOWN',int,300,86400,'Low battery alarm cooldown (s)'),329:('LOW_BATTERY_ALARM_SAMPLES',int,1,10,'Low battery confirmation samples'),330:('LOW_BATTERY_ALARM_SAMPLE_DELAY_MS',int,100,5000,'Low battery sample delay (ms)'),340:(_Q,str,_A,_A,'Accel type'),341:('LIS2DH12_INT_PIN',int,-1,50,'LIS2DH12 INT1 GPIO (-1=unused)')}
def save_config():
	try:
		d={PARAM_INFO[k][0]:globals()[PARAM_INFO[k][0]]for k in PARAM_INFO if PARAM_INFO[k][0]in globals()}
		with open(CONFIG_FILE_JSON,'w')as f:ujson.dump(d,f)
		print('[settings] Saved {} params'.format(len(d)));return _B
	except Exception as e:print('[settings] Save error: {}'.format(e));return _C
def load_config():
	try:
		if CONFIG_FILE_JSON.split('/')[-1]not in uos.listdir('/usr'):print('[settings] No saved config, using defaults');return _C
		with open(CONFIG_FILE_JSON,'r')as f:d=ujson.load(f)
		g=globals();n=0
		for(name,value)in d.items():
			if name in g:g[name]=value;n+=1
		print('[settings] Loaded {} params'.format(n));return _B
	except Exception as e:print('[settings] Load error (using defaults): {}'.format(e));return _C
def reset_config():
	try:
		if CONFIG_FILE_JSON.split('/')[-1]in uos.listdir('/usr'):uos.remove(CONFIG_FILE_JSON)
		print('[settings] Reset to defaults');return _B
	except Exception as e:print('[settings] Reset error: {}'.format(e));return _C
def validate_param(param_id,value):
	if param_id not in PARAM_INFO:return _C,_A,'Invalid param ID'
	var_name,var_type,min_val,max_val,_=PARAM_INFO[param_id]
	try:
		if var_type==bool:c=value.lower()in('1','true','yes','on')if isinstance(value,str)else bool(int(value))
		elif var_type==int:c=int(value)
		elif var_type==float:c=float(value)
		else:c=str(value)
		if var_type in(int,float)and min_val is not _A:
			if not min_val<=c<=max_val:return _C,_A,'Out of range [{}-{}]'.format(min_val,max_val)
		return _B,c,_A
	except Exception as e:return _C,_A,'Error: {}'.format(e)
def set_param(param_id,value):
	ok,c,err=validate_param(param_id,value)
	if not ok:return _C,err
	globals()[PARAM_INFO[param_id][0]]=c;return _B,_A
def get_param(param_id):
	if param_id not in PARAM_INFO:return _C,_A,_A
	name=PARAM_INFO[param_id][0];return _B,globals().get(name),name
def validate_config():
	g=globals();errors=[]
	if not 10<=g.get(_E,0)<=3600:errors.append('GPS_REPORT_INTERVAL out of range')
	server_ip=g.get(_F,'').strip();server_domain=g.get(_D,'').strip()
	if not server_ip and not server_domain:errors.append('GT06_SERVER_IP and GT06_SERVER_DOMAIN both empty - set one')
	return len(errors)==0,errors
def get_config_summary():C='Disabled';B='Enabled';A='=';g=globals();server_str=g.get(_D)if g.get(_D)else g.get(_F);return'\n'.join([A*60,'TRACKER CONFIGURATION',A*60,'GPS    : {}s interval, {}s fix timeout, {}s reacq'.format(g.get(_E),g.get(_G),g.get(_H)),'Server : {}:{}'.format(server_str,g.get(_I)),'Storage: {} points max, {} alarm events max'.format(g.get(_J),g.get(_K)),'GNSS   : Constellation {}'.format(g.get(_L)),'Accel  : {}'.format(g.get(_Q)),'SMS SOS: {}'.format(B if g.get(_M)else C),'Low Bat: {} ({}mV threshold, {}mV recovery)'.format(B if g.get(_N)else C,g.get(_O),g.get(_P)),A*60])
load_config()
if __name__!='__main__':print(get_config_summary())
