import math,utime
from machine import I2C
from usr.utils.logger import get_logger
logger=get_logger('accel')
TH_STATIONARY_MIN=.85
TH_STATIONARY_MAX=1.15
TH_ACTIVE=1.2
STABLE_COUNT=5
MOTION_BASELINE_G=1.0
MOTION_DEV_G=.20
MOTION_STABLE_COUNT=3
class LIS2DH12Wrapper:
	DEFAULT_ADDRESS=24;_WHO_AM_I_REG=15;_WHO_AM_I_VAL=51;_PROBE_RETRIES=5;_PROBE_DELAY=10
	def __init__(self,i2c,int_pin=None,address=None):
		addr=address if address is not None else self.DEFAULT_ADDRESS;chip_id=self._probe(i2c,addr)
		if chip_id!=self._WHO_AM_I_VAL:raise OSError('LIS2DH12 not found at 0x{:02X} (WHO_AM_I=0x{:02X}, expected 0x{:02X})'.format(addr,chip_id,self._WHO_AM_I_VAL))
		from usr.drivers.lis2dh12 import lis2dh12;self._sensor=lis2dh12(i2c,int_pin,slave_address=addr);print('[LIS2DH12Wrapper] Initialized address=0x{:02X} int_pin={}'.format(addr,int_pin))
	def _probe(self,i2c,addr):
		reg=bytearray([self._WHO_AM_I_REG]);buf=bytearray(1)
		for _ in range(self._PROBE_RETRIES):
			try:
				if i2c.read(addr,reg,1,buf,1,0)==0:return buf[0]
			except Exception:pass
			utime.sleep_ms(self._PROBE_DELAY)
		return 0
	def read_accel(self):return self._sensor.read_acceleration
	def read_temp(self):return .0
	def g_force(self):ax,ay,az=self.read_accel();return math.sqrt(ax*ax+ay*ay+az*az)
class ActivityTracker:
	STATE_IDLE=0;STATE_MOVING=1
	def __init__(self,sensor):self.sensor=sensor;self.current_state=self.STATE_IDLE;self.state_counter=0;self.last_g=.0;self.last_temp=.0
	def update(self):
		self.last_g=self.sensor.g_force()
		if abs(self.last_g-MOTION_BASELINE_G)>=MOTION_DEV_G:new_state=self.STATE_MOVING
		else:new_state=self.STATE_IDLE
		if new_state==self.current_state:self.state_counter=0
		else:
			self.state_counter+=1
			if self.state_counter>=MOTION_STABLE_COUNT:self.current_state=new_state;self.state_counter=0
		return self.current_state
	def is_idle(self):return self.current_state==self.STATE_IDLE
	def is_moving(self):return self.current_state==self.STATE_MOVING
	def get_state_name(self):return'IDLE'if self.current_state==self.STATE_IDLE else'MOVING'
def create_sensor(i2c,accel_type='MPU6050',int_pin=None):
	if accel_type=='LIS2DH12':return LIS2DH12Wrapper(i2c,int_pin=int_pin)
	from usr.drivers.mpu6050 import MPU6050;return MPU6050(i2c)
def init_accelerometer(config):
	accel_type=getattr(config,'ACCELEROMETER_TYPE','MPU6050');int_pin_num=getattr(config,'LIS2DH12_INT_PIN',-1);int_pin=int_pin_num if int_pin_num>=0 else None
	try:logger.mpu('Initializing {} accelerometer...'.format(accel_type));i2c=I2C(I2C.I2C0,I2C.STANDARD_MODE);sensor=create_sensor(i2c,accel_type=accel_type,int_pin=int_pin);tracker=ActivityTracker(sensor);tracker.update();logger.mpu('OK {} : {} (g={:.3f})'.format(accel_type,tracker.get_state_name(),tracker.last_g));return sensor,tracker
	except Exception as e:logger.error('Failed to initialize {}: {}'.format(accel_type,e));logger.warn('Continuing without accelerometer (GPS-only mode)');return None,None
