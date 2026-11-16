_K=False
_J='hdop'
_I='fix'
_H='lon'
_G='lat'
_F='gps_datetime'
_E='sats'
_D='lon_dir'
_C='lat_dir'
_B='time'
_A=None
import quecgnss,utime
from machine import RTC
from usr.utils.logger import get_logger
from usr.hal.power import GPS_POLLING_INTERVAL,acquire_wakelock,release_wakelock,gnss_power_on,gnss_power_off
logger=get_logger('gnss')
GPS_ACQ_POLL_INTERVAL=1
def init_gnss(config):B='disabled';A='enabled';logger.info('Initializing GNSS module...');quecgnss.configSet(0,config.GNSS_CONSTELLATION);names={0:'GPS only',1:'GPS+BeiDou',2:'GPS+GLONASS',3:'GPS+GLONASS+Galileo',4:'GPS+BeiDou+GLONASS'};logger.info('Configured for {}'.format(names.get(config.GNSS_CONSTELLATION,'Unknown')));quecgnss.configSet(2,config.GNSS_AGPS_ENABLE);logger.info('AGPS {}'.format(A if config.GNSS_AGPS_ENABLE else B));quecgnss.configSet(4,config.GNSS_BACKUP_POWER);logger.info('Backup power {}'.format(A if config.GNSS_BACKUP_POWER else B));quecgnss.init();logger.info('GNSS module initialized successfully')
def parse_gnrmc(line):
	try:
		if not line.startswith('$'):return
		parts=line.split(',')
		if len(parts)<10 or not parts[0].endswith('RMC'):return
		if parts[2]!='A':return
		if not parts[1]or not parts[9]:return
		_spd=0.
		try:
			if len(parts)>7 and parts[7]:_spd=float(parts[7])*1.852
		except Exception:_spd=0.
		return{_B:parts[1],'date':parts[9],'speed':_spd}
	except Exception:return
def parse_gga(line):
	parts=line.split(',')
	if len(parts)>9:return{_B:parts[1],_G:parts[2],_C:parts[3],_H:parts[4],_D:parts[5],_I:parts[6],_E:parts[7],_J:parts[8],'alt':parts[9]}
def convert_to_decimal(coord,direction):
	if not coord or len(coord)<4:return
	try:
		if'.'in coord:
			dot_pos=coord.index('.');degrees=int(coord[:dot_pos-2]);minutes=float(coord[dot_pos-2:]);decimal=degrees+minutes/6e1
			if direction in('S','W'):decimal=-decimal
			return decimal
	except Exception:pass
def _validate_gps_datetime(dt,gga_time,rmc_time):
	# Sanity checks before a fix's timestamp is trusted for storage:
	#  #2 structural: dt is DDMMYYHHMMSS with real calendar/clock ranges.
	#  #4 consistency: GGA time (position sentence) vs RMC time (date/time sentence)
	#     must agree within a few seconds. A multi-hour divergence = corrupt time
	#     (the phantom-point failure mode), so the fix is rejected.
	try:
		if not dt or len(dt)!=12 or not dt.isdigit():logger.warn('TIME REJECT: bad datetime structure dt="{}"'.format(dt));return _K
		day=int(dt[0:2]);month=int(dt[2:4]);year=2000+int(dt[4:6]);hour=int(dt[6:8]);minute=int(dt[8:10]);second=int(dt[10:12])
		if not(1<=month<=12 and 1<=day<=31 and hour<=23 and minute<=59 and second<=59):logger.warn('TIME REJECT: out-of-range dt="{}"'.format(dt));return _K
		try:import usr.config.settings as _cfg;min_year=getattr(_cfg,'GNSS_MIN_VALID_YEAR',2024);max_year=getattr(_cfg,'GNSS_MAX_VALID_YEAR',2035);_tol=getattr(_cfg,'GGA_RMC_TIME_TOLERANCE_SECS',15)
		except Exception:min_year,max_year,_tol=2024,2035,15
		if not min_year<=year<=max_year:logger.warn('TIME REJECT: year {} out of [{}-{}]'.format(year,min_year,max_year));return _K
		# #4 GGA vs RMC time compare (both hhmmss). Allow small skew (sentences arrive
		# sequentially), reject large divergence. Handle midnight wrap.
		_gr_diff=-1
		try:
			gt=gga_time[:6] if gga_time else '';rt=rmc_time[:6] if rmc_time else ''
			if gt and rt and len(gt)==6 and len(rt)==6 and gt.isdigit()and rt.isdigit():
				gsec=int(gt[0:2])*3600+int(gt[2:4])*60+int(gt[4:6]);rsec=int(rt[0:2])*3600+int(rt[2:4])*60+int(rt[4:6]);diff=abs(gsec-rsec)
				if diff>43200:diff=86400-diff
				_gr_diff=diff
				if diff>_tol:logger.warn('TIME REJECT: GGA/RMC time mismatch gga={} rmc={} diff={}s (tol={})'.format(gt,rt,diff,_tol));return _K
		except Exception:pass
		logger.debug('TIME OK: dt={} gga={} rmc={} diff={}s (structural+consistency passed)'.format(dt,gga_time[:6]if gga_time else'-',rmc_time[:6]if rmc_time else'-',_gr_diff))
		return True
	except Exception as e:logger.warn('TIME REJECT: validation error {}'.format(e));return _K
def get_real_gps_data(config,storage,current_gps_data,timeout=_A,force_refresh=_K):
	D='satellites';C='longitude';B='latitude';A='GPS_ACQUISITION'
	if timeout is _A:timeout=config.GPS_FIX_TIMEOUT
	if current_gps_data and not force_refresh:logger.debug('Using cached GPS data');return current_gps_data
	acquire_wakelock(A)
	try:
		gnss_power_on();logger.info('Getting GPS fix (timeout: {}s, acq_poll: {}s)...'.format(timeout,GPS_ACQ_POLL_INTERVAL));start_time=utime.time();gps_date=_A;gps_time=_A;gps_speed=0.;candidate=_A
		while utime.time()-start_time<timeout:
			size,data=quecgnss.read(2048)
			if size>0:
				for line in data.decode().split('\r\n'):
					if'RMC'in line and line.startswith('$G'):
						rmc=parse_gnrmc(line)
						if rmc:gps_date=rmc['date'];gps_time=rmc[_B][:6];gps_speed=rmc.get('speed',0.)
					elif line.startswith('$GNGGA')or line.startswith('$GPGGA'):
						gga=parse_gga(line)
						if gga and gga[_I]!='0':
							lat_dec=convert_to_decimal(gga[_G],gga[_C]);lon_dec=convert_to_decimal(gga[_H],gga[_D])
							try:hdop=float(gga[_J])if gga[_J]else 99.9
							except Exception:hdop=99.9
							try:sats=int(gga[_E])if gga[_E]else 0
							except Exception:sats=0
							min_sats=getattr(config,'GNSS_MIN_SATELLITES',4);max_hdop=getattr(config,'GNSS_MAX_HDOP',3.)
							if lat_dec is not _A and lon_dec is not _A and sats>=min_sats and hdop<=max_hdop:candidate={_B:gga[_B],B:lat_dec,C:lon_dec,'lat_raw':gga[_G],'lon_raw':gga[_H],_C:gga[_C],_D:gga[_D],D:int(gga[_E]),'altitude':float(gga['alt']),'fix_quality':int(gga[_I]),'speed':0,'course':0,'is_real_time':0};logger.debug('GGA ACCEPT: sats={} hdop={:.1f} fix={} pos={:.6f},{:.6f}'.format(sats,hdop,gga[_I],lat_dec,lon_dec))
							elif lat_dec is not _A and lon_dec is not _A:logger.debug('GGA REJECT: sats={} hdop={:.1f} (need sats>={} hdop<={:.1f})'.format(sats,hdop,min_sats,max_hdop))
				if candidate is not _A and gps_date is not _A and gps_time is not _A:
					_dt=gps_date+gps_time
					if getattr(config,'TIMESTAMP_VALIDATION_ENABLE',_K)and not _validate_gps_datetime(_dt,candidate.get(_B,''),gps_time):
						logger.warn('GPS fix DROPPED — timestamp failed sanity check, discarding fix and re-acquiring');candidate=_A;gps_date=_A;gps_time=_A
					else:
						candidate[_F]=_dt;candidate['speed']=round(gps_speed,1);logger.info('GPS Fix! {:.6f}, {:.6f} ({} sats) spd={:.1f}km/h dt={}'.format(candidate[B],candidate[C],candidate[D],candidate['speed'],candidate[_F]))
						return candidate
				if candidate is not _A:logger.debug('GPS position found, waiting for RMC datetime...')
			utime.sleep(GPS_ACQ_POLL_INTERVAL)
		logger.warn('GPS fix timeout after {}s'.format(timeout));return
	finally:gnss_power_off();release_wakelock(A)
def get_tracker_datetime(gps_data=_A):
	A='{:02d}'
	if gps_data and _F in gps_data:d=gps_data[_F];return d[4:6]+d[2:4]+d[0:2]+d[6:12]
	try:t=utime.localtime();return(A*6).format(t[2],t[1],t[0]%100,t[3],t[4],t[5])
	except Exception:pass
	try:rtc=RTC();t=rtc.datetime();return(A*6).format(t[2],t[1],t[0]%100,t[4],t[5],t[6])
	except Exception:pass
	return'000000000000'
def sync_system_time_from_gps(gps_datetime):
	A='{:04d}-{:02d}-{:02d} {:02d}:{:02d}:{:02d}'
	try:
		try:old_t=utime.localtime();old_str=A.format(*old_t[:6]);old_ts=utime.mktime(old_t)
		except Exception:old_str='unknown';old_ts=0
		day=int(gps_datetime[0:2]);month=int(gps_datetime[2:4]);year=int('20'+gps_datetime[4:6]);hour=int(gps_datetime[6:8]);minute=int(gps_datetime[8:10]);second=int(gps_datetime[10:12])
		try:import usr.config.settings as _cfg;min_year=getattr(_cfg,'GNSS_MIN_VALID_YEAR',2024);max_year=getattr(_cfg,'GNSS_MAX_VALID_YEAR',2035)
		except Exception:min_year,max_year=2024,2035
		if not min_year<=year<=max_year:logger.warn('GPS year {} out of valid range [{}-{}] — skipping RTC sync'.format(year,min_year,max_year));return old_str,_A,_K
		rtc=RTC();rtc.datetime((year,month,day,0,hour,minute,second,0));utime.setTimeZone(0);new_t=utime.localtime();new_str=A.format(*new_t[:6]);new_ts=utime.mktime(new_t);jump_secs=int(new_ts-old_ts);jumped=jump_secs<0;logger.info('System & RTC time synced from GPS');logger.info('Time change: {} -> {} (backwards={}, delta={}s)'.format(old_str,new_str,jumped,jump_secs));return old_str,new_str,jump_secs
	except Exception as e:logger.warn('GPS time sync failed: {}'.format(e));return _A,_A,_K
