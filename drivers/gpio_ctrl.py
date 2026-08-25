import utime,_thread,usys as sys
from machine import Pin
_FLICKER_STACK_SIZE=2048
class GPIOCtrl:
	def __init__(self):self.__gpios=[];self.__on_period=5;self.__off_period=5;self.__count=0;self.__thread_id=None;self.__flicker_stop=0;self.__onoff_lock=_thread.allocate_lock()
	def __write(self,val):
		with self.__onoff_lock:
			res=[]
			for i in self.__gpios:
				if i.get_dir()!=1:i.set_dir(Pin.OUT)
				res.append(i.write(val))
			res=tuple(set(res));return True if len(res)==1 and res[0]==0 else False
	def __flicker_running(self,on_period,off_period,count):
		count=count*2;runc=count
		while True:
			if self.__flicker_stop==1:break
			if self.state==0:self.on();utime.sleep_ms(on_period)
			else:self.off();utime.sleep_ms(off_period)
			if count>0:
				runc-=1
				if runc==0:break
			if self.__flicker_stop==1:break
	@property
	def state(self):states=tuple(set([i.read()for i in self.__gpios]));return 1 if len(states)==1 and states[0]==1 else 0
	def add_gpio(self,gpio):
		if isinstance(gpio,Pin):
			if gpio not in self.__gpios:self.__gpios.append(gpio)
			return True
		return False
	def get_gpio(self):return self.__gpios
	def on(self):return self.__write(1)
	def off(self):return self.__write(0)
	def start_flicker(self,on_period,off_period,count=0):
		self.__on_period=on_period;self.__off_period=off_period;self.__count=count*2
		if self.__count>=0 and self.__on_period>=5 and self.__off_period>=5:
			self.stop_flicker();self.__flicker_stop=0
			try:_prev_stack=_thread.stack_size(_FLICKER_STACK_SIZE);self.__thread_id=_thread.start_new_thread(self.__flicker_running,(on_period,off_period,count));_thread.stack_size(_prev_stack)
			except Exception as e:sys.print_exception(e)
		return False
	def stop_flicker(self):
		self.__flicker_stop=1;cooperative_wait_ms=min(self.__on_period+self.__off_period+20,220);utime.sleep_ms(cooperative_wait_ms)
		if self.__thread_id is not None:
			try:
				if _thread.threadIsRunning(self.__thread_id):_thread.stop_thread(self.__thread_id)
			except Exception as e:sys.print_exception(e)
		self.__thread_id=None;return self.off()