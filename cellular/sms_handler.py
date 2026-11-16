_R='FOTA ERROR: {}'
_Q='GT06 disconnect skip: {}'
_P='GT06 disconnected'
_O='pending_events'
_N='Server: {}:{} (IP)'
_M='Server: {}:{} (domain)'
_L='GT06_SERVER_DOMAIN'
_K='\n\nErrors:\n'
_J='{}={} ({})'
_I='{}: {}'
_H=True
_G='error'
_F='debug'
_E=False
_D='\n'
_C='ERROR: {}'
_B='warn'
_A=None
import sms as SMS,utime,modem,usr.config.settings as config
from machine import Timer
from misc import Power
_logger=_A
_tracker_ref=_A
_restart_timer=_A
_powerdown_timer=_A
def log(msg,level='info'):
	A='[SMS] '
	if _logger:B=getattr(_logger,level,_logger.info);B(A+str(msg))
	else:print(A+str(msg))
def check_auth(message,phone_number):
	B=phone_number
	if not config.SMS_ENABLE:return _E,'SMS commands disabled'
	A=message.strip().split(_A,1)
	if len(A)==0:return _E,'Empty message'
	C=A[0]
	if C!=config.SMS_PASSWORD:log('Auth failed from {}'.format(B),_B);return _E,'Authentication failed'
	if config.SMS_ADMIN_PHONE and config.SMS_ADMIN_PHONE.strip():
		if B!=config.SMS_ADMIN_PHONE:log('Unauthorized phone: {}'.format(B),_B);return _E,'Unauthorized phone'
	D=A[1]if len(A)>1 else'';return _H,D
def cmd_setparam(params):
	G=params
	try:
		if not G:return'ERROR: No parameters'
		B=[];C=[]
		for A in G.split(';'):
			A=A.strip()
			if not A or':'not in A:continue
			try:
				H,I=A.split(':',1);D=int(H);J,K=config.set_param(D,I)
				if J:N,L,M=config.get_param(D);B.append(_J.format(D,L,M))
				else:C.append(_I.format(D,K))
			except Exception as F:C.append(_I.format(A,str(F)))
		if B:
			if config.save_config():E='OK: Set {} params\n'.format(len(B))+_D.join(B)
			else:E='ERROR: Save failed\n'+_D.join(B)
		else:E='ERROR: No valid params'
		if C:E+=_K+_D.join(C)
		return E
	except Exception as F:return _C.format(str(F))
def cmd_getparam(params):
	F=params
	try:
		if not F:return'ERROR: No parameter IDs'
		C=[];B=[]
		for A in F.split(','):
			A=A.strip()
			if not A:continue
			try:
				D=int(A);H,I,J=config.get_param(D)
				if H:C.append(_J.format(D,I,J))
				else:B.append('{}: Invalid ID'.format(D))
			except Exception as E:B.append(_I.format(A,str(E)))
		G='CONFIG VALUES:\n'+_D.join(C)if C else'ERROR: No valid IDs'
		if B:G+=_K+_D.join(B)
		return G
	except Exception as E:return _C.format(str(E))
def cmd_getconfig():
	try:
		A=['=== CONFIGURATION ==='];A.append('GPS: {}s interval'.format(config.GPS_REPORT_INTERVAL));B=getattr(config,_L,'').strip()
		if B:A.append(_M.format(B,config.GT06_SERVER_PORT))
		else:A.append(_N.format(config.GT06_SERVER_IP,config.GT06_SERVER_PORT))
		A.append('Buffer: {} points'.format(config.MAX_BUFFER_POINTS));A.append('Alarm events: {} max'.format(getattr(config,'MAX_ALARM_EVENTS',50)));A.append('GNSS: Mode {}'.format(config.GNSS_CONSTELLATION));A.append('SOS: GPIO{}'.format(config.SOS_GPIO_NUM));A.append('SMS SOS: {}'.format('ON'if getattr(config,'SMS_SOS_ENABLE',_H)else'OFF'));return _D.join(A)
	except Exception as C:return _C.format(str(C))
def cmd_getinfo():
	try:
		C=modem.getDevImei();A=['=== DEVICE INFO ==='];A.append('Tracker: GT06 v{} (FOTA)'.format(getattr(config,'FIRMWARE_VERSION','unknown')));A.append('IMEI: {}'.format(C));B=getattr(config,_L,'').strip()
		if B:
			A.append(_M.format(B,config.GT06_SERVER_PORT))
			if config.GT06_SERVER_IP:A.append('Fallback IP: {}'.format(config.GT06_SERVER_IP))
		else:A.append(_N.format(config.GT06_SERVER_IP,config.GT06_SERVER_PORT))
		A.append('Interval: {}s'.format(config.GPS_REPORT_INTERVAL));return _D.join(A)
	except Exception as D:return _C.format(str(D))
def cmd_getstatus():
	try:
		import net;A=['=== TRACKER STATUS ==='];B=net.getState()
		if B!=-1:E=B[1][0];A.append('Network: ONLINE'if E in(1,5)else'Network: OFFLINE')
		else:A.append('Network: UNKNOWN')
		try:from usr.storage.gps_storage import GPSStorage as F;C=F(_logger);D=C.get_buffer_stats();A.append('Buffer: {}/{} pts'.format(D['total_points'],D['max_points']));G=C.get_alarm_stats();A.append('Alarm queue: {} pending'.format(G[_O]))
		except Exception:pass
		return _D.join(A)
	except Exception as H:return _C.format(str(H))
def cmd_getgps():
	N='altitude';M='Alt: {}m';L='satellites';K='Sats: {}';J='lon_dir';I='longitude';H='Lon: {:.6f} {}';G='lat_dir';F='Lat: {:.6f} {}';E='latitude'
	try:
		if _tracker_ref and hasattr(_tracker_ref,'current_gps_data'):
			B=_tracker_ref.current_gps_data
			if B and not B.get('is_fallback',_E):A=['GPS FIX: 1'];A.append(F.format(B.get(E,0),B.get(G,'N')));A.append(H.format(B.get(I,0),B.get(J,'E')));A.append(K.format(B.get(L,0)));A.append(M.format(B.get(N,0)));A.append('Speed: {}km/h'.format(B.get('speed',0)));A.append('Time: {}'.format(B.get('gps_datetime','N/A')));return _D.join(A)
		try:
			from usr.storage.gps_storage import GPSStorage as O;P=O(_logger);C=P.load_last_location()
			if C and C.get(E,0)!=0:A=['GPS FIX: 0 (last known)'];A.append(F.format(C[E],C.get(G,'N')));A.append(H.format(C[I],C.get(J,'E')));A.append(K.format(C.get(L,0)));A.append(M.format(C.get(N,0)));A.append('Saved: {}'.format(C.get('saved_at','unknown')));return _D.join(A)
		except Exception as D:log('Error loading last location: {}'.format(D),_F)
		return'GPS FIX: 0\nNo GPS data available'
	except Exception as D:return _C.format(str(D))
def cmd_smssos(params):
	C='ERROR: Use ON or OFF';A=params
	try:
		if not A:return C
		B=A.strip().upper()
		if B in('ON','1','TRUE','ENABLE'):
			config.SMS_SOS_ENABLE=_H
			if config.save_config():return'OK: SOS SMS alerts ENABLED'
			else:return'OK: SOS SMS alerts ENABLED (not saved)'
		elif B in('OFF','0','FALSE','DISABLE'):
			config.SMS_SOS_ENABLE=_E
			if config.save_config():return'OK: SOS SMS alerts DISABLED'
			else:return'OK: SOS SMS alerts DISABLED (not saved)'
		else:return C
	except Exception as D:return _C.format(str(D))
def cmd_getalarms():
	try:from usr.storage.gps_storage import GPSStorage as C;D=C(_logger);B=D.get_alarm_stats();A=['=== ALARM EVENTS ==='];A.append('Total stored: {}'.format(B['total_events']));A.append('Pending upload: {}'.format(B[_O]));A.append('Max capacity: {}'.format(B['max_events']));return _D.join(A)
	except Exception as E:return _C.format(str(E))
def cmd_clearalarms():
	try:
		from usr.storage.gps_storage import GPSStorage as A;B=A(_logger)
		if B.clear_alarm_events():return'OK: Alarm events cleared'
		else:return'ERROR: Failed to clear alarms'
	except Exception as C:return _C.format(str(C))
def perform_restart(timer):
	try:
		log('Restart sequence started...',_B)
		try:from usr.hal import led_manager as B;B.restart_flash()
		except Exception as A:log('LED restart flash failed: {}'.format(A),_F);utime.sleep(5)
		try:from usr.network.connection import disconnect_from_server as C;C();log(_P,_B)
		except Exception as A:log(_Q.format(A),_F)
		utime.sleep(2);log('Restarting device now...',_B);Power.powerRestart()
	except Exception as A:log('Restart failed: {}'.format(A),_G)
def cmd_restart(delay_str='0'):
	B=delay_str;global _restart_timer
	try:
		A=int(B)if B else 5
		if A<5:A=5
		log('Restart scheduled in {} seconds'.format(A),_B);_restart_timer=Timer(Timer.Timer3);_restart_timer.start(period=A*1000,mode=Timer.ONE_SHOT,callback=perform_restart);return'OK: Device will restart in {}s...'.format(A)
	except Exception as C:return _C.format(str(C))
def perform_powerdown(timer):
	try:
		log('Powerdown sequence started...',_B)
		try:from usr.hal import led_manager as B;B.powerdown_flash()
		except Exception as A:log('LED powerdown flash failed: {}'.format(A),_F);utime.sleep(3)
		try:from usr.network.connection import disconnect_from_server as C;C();log(_P,_B)
		except Exception as A:log(_Q.format(A),_F)
		try:from usr.hal import led_manager as B;B.net_mode_off()
		except Exception as A:log('NET_MODE LED off skip: {}'.format(A),_F)
		utime.sleep(2);log('Powering down device now...',_B);Power.powerDown()
	except Exception as A:log('Powerdown failed: {}'.format(A),_G)
def cmd_powerdown(delay_str='0'):
	B=delay_str;global _powerdown_timer
	try:
		A=int(B)if B else 5
		if A<5:A=5
		log('Powerdown scheduled in {} seconds'.format(A),_B);_powerdown_timer=Timer(Timer.Timer0);_powerdown_timer.start(period=A*1000,mode=Timer.ONE_SHOT,callback=perform_powerdown);return'OK: Device will power down in {}s...'.format(A)
	except Exception as C:return _C.format(str(C))
def cmd_reset():
	try:
		if config.reset_config():return'OK: Reset to factory defaults\nRestart to apply'
		else:return'ERROR: Reset failed'
	except Exception as A:return _C.format(str(A))
def cmd_fotaupdate(params):
	try:from usr.cellular.fota import handle_sms_fotaupdate as A;return A(params)
	except Exception as B:return _R.format(str(B))
def cmd_fotaproject(params):
	try:from usr.cellular.fota import handle_sms_fotaproject as A;return A(params)
	except Exception as B:return _R.format(str(B))
def process_command(message,phone_number):
	D=message;D=D.strip();C=D.split(_A,1)
	if not C:return'ERROR: No command'
	A=C[0].lower();B=C[1]if len(C)>1 else'';log('Command: {} from {}'.format(A,phone_number))
	if A=='setparam':return cmd_setparam(B)
	elif A=='getparam':return cmd_getparam(B)
	elif A=='getconfig':return cmd_getconfig()
	elif A=='getinfo':return cmd_getinfo()
	elif A=='getstatus':return cmd_getstatus()
	elif A=='getgps':return cmd_getgps()
	elif A=='smssos':return cmd_smssos(B)
	elif A=='getalarms':return cmd_getalarms()
	elif A=='clearalarms':return cmd_clearalarms()
	elif A=='restart':return cmd_restart(B)
	elif A=='powerdown':return cmd_powerdown(B)
	elif A=='reset':return cmd_reset()
	elif A=='fotaupdate':return cmd_fotaupdate(B)
	elif A=='fotaproject':return cmd_fotaproject(B)
	else:return'ERROR: Unknown command: {}'.format(A)
def send_reply(phone_number,response):
	C=response;B=phone_number;B=str(B);C=str(C)
	for A in('GSM','UCS2'):
		try:
			D=SMS.sendTextMsg(B,C,A)
			if D==0:log('Sent reply OK ({})'.format(A));return _H
			else:log('sendTextMsg({}) returned -1'.format(A),_B)
		except Exception as E:log('sendTextMsg({}) exception: {}'.format(A,E),_B)
	log('All send attempts failed',_G);return _E
def read_sms_flexible(index):
	C=index
	try:
		A=SMS.searchTextMsg(C)
		if A and A!=-1:return parse_sms_data(A,'1-arg')
	except Exception as B:log('searchTextMsg(index) failed: {}'.format(B),_F)
	try:
		A=SMS.searchTextMsg(C,1)
		if A and A!=-1:return parse_sms_data(A,'2-arg')
	except Exception as B:log('searchTextMsg(index, count) failed: {}'.format(B),_F)
	return _A,_A
def parse_sms_data(msg_data,api_variant):
	A=msg_data
	try:
		if not isinstance(A,(tuple,list)):return _A,_A
		if len(A)==3:return A[0],A[1]
		elif len(A)>=5:return A[2],A[4]
		elif len(A)==2:return A[0],A[1]
		return _A,_A
	except Exception:return _A,_A
def process_sms_message(index):
	A=index
	try:
		B,C=read_sms_flexible(A)
		if not B or not C:log('Failed to read SMS at index {}'.format(A),_B);SMS.deleteMsg(A);return
		log('Received SMS from {}: {}'.format(B,C[:50]));F,D=check_auth(C,B)
		if not F:log('Auth failed: {}'.format(D),_B);SMS.deleteMsg(A);return
		E=process_command(D,B)
		if E:send_reply(B,E)
		SMS.deleteMsg(A);log('Deleted SMS index {}'.format(A))
	except Exception as G:
		log('Error processing SMS: {}'.format(G),_G)
		try:SMS.deleteMsg(A)
		except Exception:pass
def sms_callback(args):
	A=args
	try:
		log('SMS received: slot={}, index={}, storage={}'.format(A[0],A[1],A[2]if len(A)>2 else'?'))
		if A and len(A)>=2:process_sms_message(A[1])
		else:log('Invalid callback args: {}'.format(A),_B)
	except Exception as B:log('Callback error: {}'.format(B),_G)
def init_sms(logger=_A,tracker=_A):
	A='ME';global _logger,_tracker_ref
	try:_logger=logger;_tracker_ref=tracker;SMS.setSaveLoc(A,A,A);SMS.deleteMsg(0,4);B=SMS.getMsgNums();log('Storage cleared. Messages remaining: {}'.format(B));SMS.setCallback(sms_callback);log('SMS handler initialized (v2.3.0 + FOTA)');return _H
	except Exception as C:log('Failed to initialize SMS: {}'.format(C),_G);return _E
