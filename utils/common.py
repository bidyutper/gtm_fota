import ure
import usys
import usocket
import _thread
from usr.utils.logger import get_logger
logger = get_logger(__name__)
_socket_lock = _thread.allocate_lock()
_serial_no_lock = _thread.allocate_lock()
def option_lock(thread_lock):
	def function_lock(func):
		def wrapperd_fun(*args, **kwargs):
			with thread_lock:
				return func(*args, **kwargs)
		return wrapperd_fun
	return function_lock
def str_fill(source, rl='l', target_len=0, fill_field='0'):
	if len(source) >= target_len or target_len <= 0:
		return source
	if rl not in ('r', 'l'):
		return source
	if not isinstance(fill_field, str) or len(fill_field) == 0:
		return source
	fill_info = fill_field * (target_len - len(source))
	return fill_info + source if rl == 'l' else source + fill_info
class Singleton:
	_instance_lock = _thread.allocate_lock()
	def __init__(self, *args, **kwargs):
		pass
	def __new__(cls, *args, **kwargs):
		if not hasattr(cls, '_instance'):
			Singleton.instance_dict = {}
		if str(cls) not in Singleton.instance_dict.keys():
			with Singleton._instance_lock:
				_instance = super().__new__(cls)
				Singleton.instance_dict[str(cls)] = _instance
		return Singleton.instance_dict[str(cls)]
class SerialNo(Singleton):
	def __init__(self, start_no=0):
		self.__start_no = start_no
		self.__num = 65535
		self.__init_iter_serial_no()
	def __init_iter_serial_no(self):
		self.__iter_serial_no = iter(range(self.__start_no, self.__num))
	@option_lock(_serial_no_lock)
	def get_serial_no(self):
		try:
			return next(self.__iter_serial_no)
		except StopIteration:
			self.__init_iter_serial_no()
			return self.get_serial_no()
class SocketBase(Singleton):
	def __init__(self, ip=None, port=None, domain=None, method='TCP'):
		print('[INIT] SocketBase.__init__ called: ip={}, port={}, domain={}, method={}'.format(ip, port, domain, method))
		self.__ip = ip
		self.__port = port
		self.__domain = domain
		self.__addr = None
		self.__method = method
		self.__socket = None
		self.__socket_args = []
		self.__timeout = 30
		self.__init_addr()
		self.__init_socket()
	def __init_addr(self):
		if self.__domain is not None and self.__domain:
			if self.__port is None:
				self.__port = 8883 if self.__domain.startswith('https://') else 1883
			self._needs_dns_resolve = True
			self.__ip = None
			print('[INIT] Domain mode: domain={}, needs_dns_resolve=True'.format(self.__domain))
		else:
			self._needs_dns_resolve = False
			print('[INIT] IP mode: ip={}, needs_dns_resolve=False'.format(self.__ip))
		if self.__ip:
			self.__addr = (self.__ip, self.__port)
		else:
			self.__addr = None
	def __init_socket(self):
		if self.__ip is None:
			self.__socket_args = None
			return
		if self.__check_ipv4():
			socket_af = usocket.AF_INET
		elif self.__check_ipv6():
			socket_af = usocket.AF_INET6
		else:
			raise ValueError('Args ip %s is illegal!' % self.__ip)
		if self.__method == 'TCP':
			socket_type = usocket.SOCK_STREAM
			socket_proto = usocket.IPPROTO_TCP
		elif self.__method == 'UDP':
			socket_type = usocket.SOCK_DGRAM
			socket_proto = usocket.IPPROTO_UDP
		else:
			raise ValueError('Args method is TCP or UDP, not %s' % self.__method)
		self.__socket_args = (socket_af, socket_type, socket_proto)
	def __check_ipv4(self):
		if self.__ip is None:
			return False
		ipv4_item = r'(25[0-5]|2[0-4]\d|[01]?\d\d?)'
		ipv4_regex = r'^{item}\.{item}\.{item}\.{item}$'.format(item=ipv4_item)
		if self.__ip.find(':') == -1:
			ipv4_re = ure.search(ipv4_regex, self.__ip)
			if ipv4_re and ipv4_re.group(0) == self.__ip:
				return True
		return False
	def __check_ipv6(self):
		if self.__ip is None:
			return False
		ipv6_code = '[0-9a-fA-F]'
		ipv6_item = '{}|{}|{}|{}'.format(*[ipv6_code * i for i in range(1, 5)])
		if self.__ip.startswith('::') or ure.search(ipv6_item + ':', self.__ip):
			return True
		return False
	def __resolve_dns(self):
		if not self.__domain:
			return False
		try:
			print('[DNS] Resolving domain: {}:{}'.format(self.__domain, self.__port))
			addr_info = usocket.getaddrinfo(self.__domain, self.__port)
			if not addr_info or len(addr_info) == 0:
				print('[DNS] ERROR: No results returned for {}'.format(self.__domain))
				raise ValueError('DNS resolution returned no results')
			self.__ip = addr_info[0][-1][0]
			self.__addr = (self.__ip, self.__port)
			self._needs_dns_resolve = False
			print('[DNS] Resolved {} to {}'.format(self.__domain, self.__ip))
			self.__init_socket()
			print('[DNS] Socket initialized for {}:{}'.format(self.__ip, self.__port))
			return True
		except Exception as e:
			print('[DNS] ERROR resolving {}: {}'.format(self.__domain, str(e)))
			usys.print_exception(e)
			error_msg = str(e)
			if 'list index' in error_msg or 'no results' in error_msg:
				return False
			else:
				return False
	@option_lock(_socket_lock)
	def __connect(self):
		try:
			has_attr = hasattr(self, '_needs_dns_resolve')
			needs_resolve = getattr(self, '_needs_dns_resolve', None)
			print('[CONNECT] DEBUG: hasattr={}, needs_resolve={}'.format(has_attr, needs_resolve))
			print('[CONNECT] DEBUG: domain={}, ip={}'.format(self.__domain, self.__ip))
			if hasattr(self, '_needs_dns_resolve') and self._needs_dns_resolve:
				print('[CONNECT] DNS resolution needed, resolving...')
				if not self.__resolve_dns():
					print('[CONNECT] ERROR: DNS resolution failed')
					raise ValueError('DNS resolution failed for domain: {}'.format(self.__domain))
			else:
				print('[CONNECT] DNS resolution NOT needed or flag not set')
			if not self.__socket_args:
				print('[CONNECT] ERROR: Socket args not initialized after DNS resolution')
				return False
			print('[CONNECT] Creating socket...')
			self.__socket = usocket.socket(*self.__socket_args)
			if self.__method == 'TCP':
				print('[CONNECT] Connecting to {}:{}...'.format(self.__addr[0], self.__addr[1]))
				self.__socket.connect(self.__addr)
			print('[CONNECT] Connected successfully!')
			return True
		except Exception as e:
			print('[CONNECT] ERROR: {}'.format(str(e)))
			usys.print_exception(e)
			try:
				if self.__socket is not None:
					self.__socket.close()
			except Exception:
				pass
			self.__socket = None
			return False
	@option_lock(_socket_lock)
	def __disconnect(self):
		if self.__socket is not None:
			try:
				self.__socket.close()
				self.__socket = None
				return True
			except Exception as e:
				usys.print_exception(e)
				return False
		return True
	@option_lock(_socket_lock)
	def __send(self, data):
		if self.__socket is not None:
			try:
				if self.__method == 'TCP':
					if self.__socket.write(data) == len(data):
						return True
				elif self.__method == 'UDP':
					if self.__socket.sendto(data, self.__addr) == len(data):
						return True
			except Exception as e:
				usys.print_exception(e)
		return False
	def __read(self, bufsize=1024):
		data = b''
		if self.__socket is not None:
			try:
				while True:
					self.__socket.settimeout(0.5 if data else self.__timeout)
					read_data = self.__socket.recv(bufsize)
					if read_data:
						data += read_data
					else:
						break
			except Exception as e:
				if e.args[0] != 110:
					usys.print_exception(e)
					logger.error('%s read failed. error: %s' % (self.__method, str(e)))
		return data
	def _downlink_thread_start(self): pass
	def _downlink_thread_stop(self): pass
	def _heart_beat_timer_start(self): pass
	def _heart_beat_timer_stop(self): pass
	def status(self):
		_status = -1
		if self.__socket is not None:
			try:
				if self.__method == 'TCP':
					s = self.__socket.getsocketsta()
					if s in range(4): _status = 1
					elif s == 4: _status = 0
					elif s in range(5, 11): _status = 2
				elif self.__method == 'UDP':
					_status = 0
			except Exception as e:
				usys.print_exception(e)
		return _status
	def connect(self):
		if self.__connect():
			self._downlink_thread_start()
			return True
		return False
	def disconnect(self):
		if self.__disconnect():
			self._downlink_thread_stop()
			self._heart_beat_timer_stop()
			return True
		return False