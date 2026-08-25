import utime
class ColorLogger:
	CYAN='\x1b[36m';GREEN='\x1b[92m';YELLOW='\x1b[93m';RED='\x1b[91m';BOLD_RED='\x1b[1m\x1b[91m';MAGENTA='\x1b[95m';BLUE='\x1b[94m';RESET='\x1b[0m'
	def __init__(self,name):self.name=name
	def _log(self,level,color,msg):
		try:t=utime.localtime();ts='[{:04d}-{:02d}-{:02d} {:02d}:{:02d}:{:02d}]'.format(t[0],t[1],t[2],t[3],t[4],t[5])
		except Exception:ts='[NO-TIME]'
		print('{}{} [{}] [{}] {}{}'.format(color,ts,self.name,level,msg,self.RESET))
	def debug(self,msg):self._log('debug',self.CYAN,msg)
	def info(self,msg):self._log('info',self.GREEN,msg)
	def warn(self,msg):self._log('warn',self.YELLOW,msg)
	def error(self,msg):self._log('error',self.RED,msg)
	def critical(self,msg):self._log('CRITICAL',self.BOLD_RED,msg)
	def battery(self,msg):self._log('battery',self.MAGENTA,msg)
	def mpu(self,msg):self._log('mpu',self.BLUE,msg)
def get_logger(name='tracker'):return ColorLogger(name)