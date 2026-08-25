import ujson, uos
CONFIG_FILE_JSON    = '/usr/config.json'
LAST_LOCATION_FILE  = '/usr/last_location.json'
GPS_BUFFER_FILE     = '/usr/gps_buffer.dat'
GPS_INDEX_FILE      = '/usr/gps_buffer.idx'
GPS_REPORT_INTERVAL  = 180
GPS_FIX_TIMEOUT      = 30
GPS_REACQ_TIMEOUT    = 15
GT06_SERVER_IP          = '122.176.33.95'
GT06_SERVER_PORT        = 5023
GT06_SERVER_DOMAIN      = ''
GT06_SOCKET_TIMEOUT     = 5
GT06_RETRY_COUNT        = 1
GT06_HEARTBEAT_INTERVAL = 180
LIVE_REPORT_MAX_RETRIES       = 2
HISTORICAL_UPLOAD_MAX_RETRIES = 1
RETRY_DELAY_SECONDS           = 2
MAX_BUFFER_POINTS               = 700
FIFO_BATCH_DELETE_SIZE          = 100
HISTORICAL_BATCH_SIZE           = 5
HISTORICAL_UPLOAD_TIME_LIMIT    = 8
HISTORICAL_UPLOAD_THROTTLE      = 10
HISTORICAL_UPLOAD_SAFETY_BUFFER = 15
FUTURE_TIMESTAMP_TOLERANCE_SECS = 600
FALLBACK_MAX_AGE_SECS = 300
GNSS_MIN_VALID_YEAR = 2024
GNSS_MAX_VALID_YEAR = 2035
GPS_BACKWARD_JUMP_THRESHOLD = 60
GPS_STALE_FIX_MAX_AGE_SECS = 35
LIVE_BUFFER_COLLISION_WINDOW_SECS = 60
SOS_GPIO_NUM       = 27
SOS_TRIGGER_STATE  = 0
ACCELEROMETER_TYPE = 'LIS2DH12'
LIS2DH12_INT_PIN   = -1
DEFAULT_DEFEND        = 1
DEFAULT_ACC           = 1
DEFAULT_CHARGE        = 0
DEFAULT_ALARM         = 0
DEFAULT_POWER         = 1
DEFAULT_VOLTAGE_LEVEL = 5
DEFAULT_GSM_SIGNAL    = 4
GNSS_CONSTELLATION = 3
GNSS_AGPS_ENABLE   = 1
GNSS_BACKUP_POWER  = 1
NETWORK_REGISTRATION_TIMEOUT = 60
AUTO_RECONNECT_ENABLE  = True
OFFLINE_STORAGE_ENABLE = True
DEBUG_LOGGING          = True
LOG_LEVEL              = 'debug'
GPS_TIME_SYNC_ENABLE   = True
HEARTBEAT_ENABLE       = True
FALLBACK_LATITUDE      = 0.0
FALLBACK_LONGITUDE     = 0.0
FALLBACK_LOCATION_NAME = 'Unknown'
SMS_PASSWORD    = '12345'
SMS_ADMIN_PHONE = ''
SMS_ENABLE          = True
SMS_SOS_ENABLE      = True
FOTA_APN            = ''
FOTA_APN_USER       = ''
FOTA_APN_PASS       = ''
LOW_BATTERY_ALARM_ENABLE=True
LOW_BATTERY_ALARM_VOLTAGE_MV=3400
LOW_BATTERY_RECOVERY_VOLTAGE_MV=3600
LOW_BATTERY_SMS_ENABLE=True
LOW_BATTERY_ALARM_COOLDOWN=300
LOW_BATTERY_ALARM_SAMPLES=3
LOW_BATTERY_ALARM_SAMPLE_DELAY_MS=500
MAX_ALARM_EVENTS    = 10
LOW_BATTERY_SUSPEND_LEVEL   = 0
LOW_BATTERY_CONFIRM_SAMPLES = 3
LOW_BATTERY_SAMPLE_DELAY_MS = 2000
PARAM_INFO = {
    101: ('GPS_REPORT_INTERVAL',             int,   10,    3600,  'GPS report interval (s)'),
    102: ('GPS_FIX_TIMEOUT',                 int,   10,    120,   'GPS fix timeout (s)'),
    103: ('GPS_REACQ_TIMEOUT',               int,   5,     60,    'GPS reacquisition timeout (s)'),
    104: ('FUTURE_TIMESTAMP_TOLERANCE_SECS', int,   60,    3600,  'Future-timestamp buffer tolerance (s)'),
    105: ('FALLBACK_MAX_AGE_SECS',           int,   60,    3600,  'Max fallback location age when moving (s)'),
    106: ('LIVE_BUFFER_COLLISION_WINDOW_SECS',int,  0,     120,   'Same-cycle fallback cleanup window (s)'),
    107: ('GPS_BACKWARD_JUMP_THRESHOLD',     int,   5,     600,   'Min backward jump that resets cycle (s)'),
    108: ('GPS_STALE_FIX_MAX_AGE_SECS',     int,   5,     120,   'Max GNSS cached fix age vs cycle boundary (s)'),
    109: ('LOW_BATTERY_SUSPEND_LEVEL',       int,   0,     6,     'Battery level to suspend GPS TX (0=off)'),
    110: ('LOW_BATTERY_CONFIRM_SAMPLES',     int,   1,     10,    'Consecutive low-battery reads before suspend'),
    111: ('LOW_BATTERY_SAMPLE_DELAY_MS',     int,   100,   5000,  'Delay between ADC samples for spike filter (ms)'),
    120: ('GT06_SERVER_IP',                  str,   None,  None,  'Server IP'),
    121: ('GT06_SERVER_PORT',                int,   1,     65535, 'Server port'),
    122: ('GT06_SOCKET_TIMEOUT',             int,   3,     30,    'Socket timeout (s)'),
    123: ('GT06_RETRY_COUNT',                int,   1,     5,     'Connection retry count'),
    124: ('GT06_HEARTBEAT_INTERVAL',         int,   60,    600,   'Heartbeat interval (s)'),
    125: ('GT06_SERVER_DOMAIN',              str,   None,  None,  'Server domain (leave empty to use IP)'),
    140: ('LIVE_REPORT_MAX_RETRIES',         int,   1,     3,     'Live report retries'),
    141: ('HISTORICAL_UPLOAD_MAX_RETRIES',   int,   0,     2,     'Historical upload retries'),
    142: ('RETRY_DELAY_SECONDS',             int,   1,     5,     'Retry delay (s)'),
    160: ('MAX_BUFFER_POINTS',               int,   100,   5000,  'Max buffer points'),
    161: ('FIFO_BATCH_DELETE_SIZE',          int,   50,    500,   'FIFO delete batch'),
    162: ('HISTORICAL_BATCH_SIZE',           int,   1,     10,    'Upload batch size'),
    163: ('HISTORICAL_UPLOAD_TIME_LIMIT',    int,   5,     15,    'Upload time limit (s)'),
    164: ('HISTORICAL_UPLOAD_THROTTLE',      int,   5,     30,    'Upload throttle (s)'),
    165: ('HISTORICAL_UPLOAD_SAFETY_BUFFER', int,   10,    30,    'Safety buffer (s)'),
    166: ('MAX_ALARM_EVENTS',               int,   10,    200,   'Max offline alarm events'),
    180: ('SOS_GPIO_NUM',                    int,   0,     50,    'SOS GPIO pin'),
    181: ('SOS_TRIGGER_STATE',               int,   0,     1,     'SOS trigger state'),
    200: ('DEFAULT_DEFEND',                  int,   0,     1,     'Default defend'),
    201: ('DEFAULT_ACC',                     int,   0,     1,     'Default ACC'),
    202: ('DEFAULT_CHARGE',                  int,   0,     1,     'Default charge'),
    203: ('DEFAULT_ALARM',                   int,   0,     4,     'Default alarm'),
    204: ('DEFAULT_POWER',                   int,   0,     1,     'Default power'),
    205: ('DEFAULT_VOLTAGE_LEVEL',           int,   0,     6,     'Default voltage level'),
    206: ('DEFAULT_GSM_SIGNAL',              int,   0,     4,     'Default GSM signal'),
    220: ('GNSS_CONSTELLATION',              int,   0,     4,     'GNSS constellation'),
    221: ('GNSS_AGPS_ENABLE',                int,   0,     1,     'AGPS enable'),
    222: ('GNSS_BACKUP_POWER',               int,   0,     1,     'Backup power'),
    240: ('NETWORK_REGISTRATION_TIMEOUT',    int,   30,    300,   'Network timeout (s)'),
    260: ('DEBUG_LOGGING',                   bool,  None,  None,  'Debug logging'),
    261: ('LOG_LEVEL',                       str,   None,  None,  'Log level'),
    280: ('FALLBACK_LATITUDE',               float, -90,   90,    'Fallback latitude'),
    281: ('FALLBACK_LONGITUDE',              float, -180,  180,   'Fallback longitude'),
    282: ('FALLBACK_LOCATION_NAME',          str,   None,  None,  'Fallback location name'),
    300: ('AUTO_RECONNECT_ENABLE',           bool,  None,  None,  'Auto reconnect'),
    301: ('OFFLINE_STORAGE_ENABLE',          bool,  None,  None,  'Offline storage'),
    302: ('GPS_TIME_SYNC_ENABLE',            bool,  None,  None,  'GPS time sync'),
    303: ('HEARTBEAT_ENABLE',                bool,  None,  None,  'Heartbeat enable'),
    320: ('SMS_PASSWORD',                    str,   None,  None,  'SMS password'),
    321: ('SMS_ADMIN_PHONE',                 str,   None,  None,  'Admin phone'),
    322: ('SMS_ENABLE',                      bool,  None,  None,  'SMS enable'),
    323: ('SMS_SOS_ENABLE',                 bool,  None,  None,  'SMS SOS alerts enable'),
    324: ('LOW_BATTERY_ALARM_ENABLE',       bool,  None,  None,  'Low battery alarm enable'),
    350: ('FOTA_APN',                       str,   None,  None,  'FOTA APN name (M2M SIM)'),
    351: ('FOTA_APN_USER',                  str,   None,  None,  'FOTA APN username'),
    352: ('FOTA_APN_PASS',                  str,   None,  None,  'FOTA APN password'),
    325: ('LOW_BATTERY_ALARM_VOLTAGE_MV',   int,   2800,  4200,  'Low battery alarm threshold (mV)'),
    326: ('LOW_BATTERY_RECOVERY_VOLTAGE_MV',int,   2800,  4200,  'Low battery recovery threshold (mV)'),
    327: ('LOW_BATTERY_SMS_ENABLE',         bool,  None,  None,  'Low battery SMS alerts enable'),
    328: ('LOW_BATTERY_ALARM_COOLDOWN',     int,   300,   86400, 'Low battery alarm cooldown (s)'),
    329: ('LOW_BATTERY_ALARM_SAMPLES',      int,   1,     10,    'Low battery confirmation samples'),
    330: ('LOW_BATTERY_ALARM_SAMPLE_DELAY_MS',int, 100,   5000,  'Low battery sample delay (ms)'),
    340: ('ACCELEROMETER_TYPE',              str,   None,  None,  'Accel type'),
    341: ('LIS2DH12_INT_PIN',                int,   -1,    50,    'LIS2DH12 INT1 GPIO (-1=unused)'),
}
def save_config():
    try:
        d = {PARAM_INFO[k][0]: globals()[PARAM_INFO[k][0]]
             for k in PARAM_INFO if PARAM_INFO[k][0] in globals()}
        with open(CONFIG_FILE_JSON, 'w') as f: ujson.dump(d, f)
        print('[settings] Saved {} params'.format(len(d)))
        return True
    except Exception as e:
        print('[settings] Save error: {}'.format(e))
        return False
def load_config():
    try:
        if CONFIG_FILE_JSON.split('/')[-1] not in uos.listdir('/usr'):
            print('[settings] No saved config, using defaults')
            return False
        with open(CONFIG_FILE_JSON, 'r') as f: d = ujson.load(f)
        g = globals(); n = 0
        for name, value in d.items():
            if name in g: g[name] = value; n += 1
        print('[settings] Loaded {} params'.format(n))
        return True
    except Exception as e:
        print('[settings] Load error (using defaults): {}'.format(e))
        return False
def reset_config():
    try:
        if CONFIG_FILE_JSON.split('/')[-1] in uos.listdir('/usr'):
            uos.remove(CONFIG_FILE_JSON)
        print('[settings] Reset to defaults')
        return True
    except Exception as e:
        print('[settings] Reset error: {}'.format(e))
        return False
def validate_param(param_id, value):
    if param_id not in PARAM_INFO:
        return False, None, 'Invalid param ID'
    var_name, var_type, min_val, max_val, _ = PARAM_INFO[param_id]
    try:
        if var_type == bool:
            c = (value.lower() in ('1','true','yes','on')
                 if isinstance(value, str) else bool(int(value)))
        elif var_type == int:   c = int(value)
        elif var_type == float: c = float(value)
        else:                   c = str(value)
        if var_type in (int, float) and min_val is not None:
            if not min_val <= c <= max_val:
                return False, None, 'Out of range [{}-{}]'.format(min_val, max_val)
        return True, c, None
    except Exception as e:
        return False, None, 'Error: {}'.format(e)
def set_param(param_id, value):
    ok, c, err = validate_param(param_id, value)
    if not ok: return False, err
    globals()[PARAM_INFO[param_id][0]] = c
    return True, None
def get_param(param_id):
    if param_id not in PARAM_INFO: return False, None, None
    name = PARAM_INFO[param_id][0]
    return True, globals().get(name), name
def validate_config():
    g = globals(); errors = []
    if not 10 <= g.get('GPS_REPORT_INTERVAL', 0) <= 3600:
        errors.append('GPS_REPORT_INTERVAL out of range')
    server_ip = g.get('GT06_SERVER_IP', '').strip()
    server_domain = g.get('GT06_SERVER_DOMAIN', '').strip()
    if not server_ip and not server_domain:
        errors.append('GT06_SERVER_IP and GT06_SERVER_DOMAIN both empty - set one')
    return len(errors) == 0, errors
def get_config_summary():
    g = globals()
    server_str = g.get('GT06_SERVER_DOMAIN') if g.get('GT06_SERVER_DOMAIN') else g.get('GT06_SERVER_IP')
    return '\n'.join([
        '=' * 60, 'TRACKER CONFIGURATION', '=' * 60,
        'GPS    : {}s interval, {}s fix timeout, {}s reacq'.format(
            g.get('GPS_REPORT_INTERVAL'), g.get('GPS_FIX_TIMEOUT'), g.get('GPS_REACQ_TIMEOUT')),
        'Server : {}:{}'.format(server_str, g.get('GT06_SERVER_PORT')),
        'Storage: {} points max, {} alarm events max'.format(
            g.get('MAX_BUFFER_POINTS'), g.get('MAX_ALARM_EVENTS')),
        'GNSS   : Constellation {}'.format(g.get('GNSS_CONSTELLATION')),
        'Accel  : {}'.format(g.get('ACCELEROMETER_TYPE')),
        'SMS SOS: {}'.format('Enabled' if g.get('SMS_SOS_ENABLE') else 'Disabled'),
        'Low Bat: {} ({}mV threshold, {}mV recovery)'.format('Enabled' if g.get('LOW_BATTERY_ALARM_ENABLE') else 'Disabled',g.get('LOW_BATTERY_ALARM_VOLTAGE_MV'),g.get('LOW_BATTERY_RECOVERY_VOLTAGE_MV')),
        '=' * 60,
    ])
load_config()
if __name__ != '__main__':
    print(get_config_summary())