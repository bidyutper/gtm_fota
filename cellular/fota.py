_E='file_name'
_D='FOTA ERROR: '
_C=True
_B=None
_A=False
import utime,ujson
from machine import Timer
from misc import Power
from usr.utils.logger import get_logger
logger=get_logger('fota')
FOTA_RESTART_DELAY_S=20
def _ensure_datacall():
	"""Activate PDP context so request module can resolve DNS & connect."""
	try:
		import dataCall
	except ImportError:
		logger.warn('FOTA: dataCall module not available, assuming PDP active')
		return _C,''
	try:
		info=dataCall.getInfo(1,0)
		logger.debug('FOTA: dataCall.getInfo(1,0) = {}'.format(info))
		if info!=-1 and info[2][0]==1:
			logger.info('FOTA: PDP ctx 1 already active, IP={}'.format(info[2][2]))
			return _C,''
		logger.info('FOTA: PDP ctx 1 not active, activating...')
		apn=''
		apn_user=''
		apn_pass=''
		try:
			import usr.config.settings as _cfg
			apn=getattr(_cfg,'FOTA_APN','').strip()
			apn_user=getattr(_cfg,'FOTA_APN_USER','').strip()
			apn_pass=getattr(_cfg,'FOTA_APN_PASS','').strip()
		except Exception as e:
			logger.warn('FOTA: Could not read APN from settings: {}'.format(e))
		if apn:
			logger.info('FOTA: Using APN={} user={}'.format(apn,apn_user if apn_user else '(none)'))
		else:
			logger.info('FOTA: No APN configured, using SIM default')
		ret=dataCall.start(1,0,apn,apn_user,apn_pass,0)
		logger.debug('FOTA: dataCall.start returned {}'.format(ret))
		if ret==0:
			utime.sleep(2)
			info2=dataCall.getInfo(1,0)
			logger.debug('FOTA: Post-activate getInfo = {}'.format(info2))
			if info2!=-1 and info2[2][0]==1:
				logger.info('FOTA: PDP activated OK, IP={}'.format(info2[2][2]))
			else:
				logger.warn('FOTA: dataCall.start OK but PDP still not active')
				return _A,'PDP not active after dataCall.start'
			return _C,''
		return _A,'dataCall.start failed (ret={})'.format(ret)
	except Exception as e:
		logger.error('FOTA: _ensure_datacall exception: {} {}'.format(type(e).__name__,e))
		return _A,'dataCall error: {}'.format(e)
_ALLOWED_PREFIX='/usr/'
_restart_timer=_B
def _validate_url(url):
	if not url.startswith('http://')and not url.startswith('https://'):return _A,'URL must start with http:// or https://'
	return _C,''
def _validate_dest(dest_path):
	if not dest_path.startswith(_ALLOWED_PREFIX):return _A,'dest must start with /usr/'
	return _C,''
def _do_restart(timer):
	try:
		logger.warn('FOTA: Restarting to apply update...')
		try:from usr.hal import led_manager as B;B.restart_flash()
		except Exception as A:logger.warn('FOTA: LED flash failed: {}'.format(A));utime.sleep(5)
		Power.powerRestart()
	except Exception as A:logger.error('FOTA: Restart failed: {}'.format(A))
def _schedule_restart(delay_s):
	A=delay_s;global _restart_timer;A=max(A,10)
	if _restart_timer is not _B:
		try:_restart_timer.stop()
		except Exception:pass
	_restart_timer=Timer(Timer.Timer1);_restart_timer.start(period=A*1000,mode=Timer.ONE_SHOT,callback=_do_restart);logger.warn('FOTA: Restart in {}s'.format(A))
def _make_fota():
	try:import app_fota as A;return A.new(),_B
	except ImportError:return _B,'app_fota not available on this firmware'
def _apply(fota_obj,download_list,restart_delay_s):
	C=download_list;B=fota_obj;logger.info('FOTA: Downloading {} file(s)...'.format(len(C)))
	try:D=B.bulk_download(C)
	except Exception as A:return _A,'FOTA ERROR: bulk_download exception: {}'.format(A)
	if D:E=[A.get(_E,'?')for A in D];return _A,'FOTA ERROR: Failed files: {}'.format(', '.join(E))
	try:B.set_update_flag()
	except Exception as A:return _A,'FOTA ERROR: set_update_flag failed: {}'.format(A)
	_schedule_restart(restart_delay_s);return _C,_B
def start_update(url,dest_path,restart_delay_s=FOTA_RESTART_DELAY_S):
	E=restart_delay_s;D=url;C=dest_path;B,A=_validate_url(D)
	if not B:return _A,_D+A
	B,A=_validate_dest(C)
	if not B:return _A,_D+A
	B,A=_ensure_datacall()
	if not B:return _A,_D+'PDP activation failed: '+A
	G,A=_make_fota()
	if A:return _A,_D+A
	H=C.split('/')[-1];logger.info('FOTA: Downloading {} -> {}'.format(D,C));B,A=_apply(G,[{'url':D,_E:C}],E)
	if not B:return _A,A
	F='FOTA OK: {} staged. Restarting in {}s.'.format(H,max(E,10));logger.warn(F);return _C,F
def start_project_update(manifest_url,restart_delay_s=FOTA_RESTART_DELAY_S):
	I=restart_delay_s;E=manifest_url;F,A=_validate_url(E)
	if not F:return _A,_D+A
	F,A=_ensure_datacall()
	if not F:return _A,_D+'PDP activation failed: '+A
	logger.info('FOTA: Fetching manifest: {}'.format(E))
	try:
		try:
			from usocket import getaddrinfo
			host=E.split('://')[1].split('/')[0].split(':')[0]
			logger.debug('FOTA: Resolving DNS for {}...'.format(host))
			addr=getaddrinfo(host,80)
			logger.info('FOTA: DNS resolved {} -> {}'.format(host,addr[0][-1]))
		except Exception as dns_err:
			logger.error('FOTA: DNS resolve failed for {}: {} {}'.format(host,type(dns_err).__name__,dns_err))
		import request as P
		logger.debug('FOTA: Sending GET {}  timeout=30'.format(E))
		B=P.get(E,timeout=30)
		logger.debug('FOTA: HTTP status={}'.format(B.status_code))
		if B.status_code!=200:B.close();return _A,'FOTA ERROR: Manifest HTTP {}'.format(B.status_code)
		J=''
		for Q in B.text:J+=Q
		B.close()
		logger.debug('FOTA: Manifest body len={}'.format(len(J)))
		G=ujson.loads(J)
	except Exception as H:
		logger.error('FOTA: Manifest fetch exception type={} msg={}'.format(type(H).__name__,H))
		return _A,'FOTA ERROR: Manifest fetch failed: {}'.format(H)
	try:
		R=G.get('base_url','').rstrip('/');K=G.get('version','?');L=G.get('files',[])
		if not L:return _A,'FOTA ERROR: Manifest has no files'
	except Exception as H:return _A,'FOTA ERROR: Manifest parse failed: {}'.format(H)
	C=[]
	for M in L:
		N=M.get('src','');D=M.get('dest','')
		if not D.startswith(_ALLOWED_PREFIX):return _A,'FOTA ERROR: Bad dest path: {}'.format(D)
		S='{}/{}'.format(R,N);C.append({'url':S,_E:D});logger.info('FOTA: Queued {} -> {}'.format(N,D))
	logger.warn('FOTA: Project v{} - {} files queued'.format(K,len(C)));T,A=_make_fota()
	if A:return _A,_D+A
	F,A=_apply(T,C,I)
	if not F:return _A,A
	O='FOTA OK: v{} - {} files staged. Restarting in {}s.'.format(K,len(C),max(I,10));logger.warn(O);return _C,O
def handle_sms_fotaupdate(params):
	A=params.strip().split(_B,1)
	if len(A)<2:return'ERROR: fotaupdate <url> <dest_path>'
	C,B=start_update(A[0].strip(),A[1].strip());return B
def handle_sms_fotaproject(params):
	A=params.strip()
	if not A:return'ERROR: fotaproject <manifest_url>'
	C,B=start_project_update(A);return B