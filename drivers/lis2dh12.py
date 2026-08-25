import utime
import math
from machine import I2C
from machine import ExtInt
LIS2DH12_OUT_X_L=0x28;LIS2DH12_OUT_X_H=0x29;LIS2DH12_OUT_Y_L=0x2A;LIS2DH12_OUT_Y_H=0x2B
LIS2DH12_OUT_Z_L=0x2C;LIS2DH12_OUT_Z_H=0x2D;LIS2DH12_FIFO_CTRL_REG=0x2E
LIS2DH12_CTRL_REG1=0x20;LIS2DH12_CTRL_REG2=0x21;LIS2DH12_CTRL_REG3=0x22
LIS2DH12_CTRL_REG4=0x23;LIS2DH12_CTRL_REG5=0x24;LIS2DH12_CTRL_REG6=0x25
LIS2DH12_REFERENCE_REG=0x26;LIS2DH12_STATUS_REG=0x27;LIS2DH12_STATUS_REG_AUX=0x07
LIS2DH12_INT1_CFG=0x30;LIS2DH12_INT1_SRC=0x31;LIS2DH12_INT1_THS=0x32;LIS2DH12_INT1_DURATION=0x33
LIS2DH12_INT2_CFG=0x34;LIS2DH12_INT2_SRC=0x35;LIS2DH12_INT2_THS=0x36;LIS2DH12_INT2_DURATION=0x37
LIS2DH12_WHO_AM_I=0x0F;LIS2DH12_CLICK_CFG=0x38;LIS2DH12_CLICK_SRC=0x39;LIS2DH12_CLICK_THS=0x3A
LIS2DH12_TIME_LIMIT=0x3B;LIS2DH12_TIME_LATENCY=0x3C;LIS2DH12_TIME_WINDOW=0x3D
_OUT_X_L_BURST=LIS2DH12_OUT_X_L|0x80
STANDARD_GRAVITY=9.806
XYZ_SINGLE_CLICK_INT=0x15;XYZ_DOUBLE_CLICK_INT=0x2A;POSI_CHANGE_RECOGNIZE=0xFF
X_POSI_CHANGE_RECOGNIZE=0x83;Y_POSI_CHANGE_RECOGNIZE=0x8C;Z_POSI_CHANGE_RECOGNIZE=0xB0
MOVE_RECOGNIZE=0x7F;X_MOVE_RECOGNIZE=0x03;Y_MOVE_RECOGNIZE=0x0C;Z_MOVE_RECOGNIZE=0x30
FF_RECOGNIZE=0x95;X_SINGLE_CLICK_INT=0x01;Y_SINGLE_CLICK_INT=0x04;Z_SINGLE_CLICK_INT=0x10
X_DOUBLE_CLICK_INT=0x02;Y_DOUBLE_CLICK_INT=0x08;Z_DOUBLE_CLICK_INT=0x20
class lis2dh12(object):
 def __init__(self,i2c_dev,int_pin=None,slave_address=0x18):
  self._address=slave_address;self._i2c_dev=i2c_dev;self._int_pin=int_pin;self._extint=None;self._sensor_init()
 def _read_data(self,regaddr,datalen):
  r_data=bytearray(datalen);reg_addres=bytearray([regaddr])
  ret=self._i2c_dev.read(self._address,reg_addres,1,r_data,datalen,1)
  if ret!=0:
   print("[LIS2DH12] READ FAIL @ reg 0x{:02X} (ret={})".format(regaddr,ret));return None
  return list(r_data)
 def _write_data(self,regaddr,data):
  self._i2c_dev.write(self._address,bytearray([regaddr]),1,bytearray([data]),1)
 def sensor_reset(self):
  self._write_data(LIS2DH12_CTRL_REG5,0x80);utime.sleep_ms(10)
  for _ in range(200):
   r_data=self._read_data(LIS2DH12_WHO_AM_I,1)
   if r_data and r_data[0]==0x33:
	print("[LIS2DH12] Sensor reboot OK (WHO_AM_I=0x33)");return True
   utime.sleep_ms(5)
  print("[LIS2DH12] ERROR: Sensor reset timeout");return False
 def _sensor_init(self):
  self.sensor_reset()
  self._write_data(LIS2DH12_CTRL_REG1,0x77);utime.sleep_ms(20)
  self._write_data(LIS2DH12_CTRL_REG4,0x88);self._write_data(LIS2DH12_CLICK_CFG,0x00)
  self._write_data(LIS2DH12_INT1_CFG,0x00);self._write_data(LIS2DH12_INT2_CFG,0x00)
 def int_enable(self,int_type,int_ths=0x12,time_limit=0x18,time_latency=0x12,time_window=0x55,duration=0x03):
  if int_type in(XYZ_SINGLE_CLICK_INT,X_SINGLE_CLICK_INT,Y_SINGLE_CLICK_INT,Z_SINGLE_CLICK_INT):
   self._write_data(LIS2DH12_CTRL_REG2,0x07);self._write_data(LIS2DH12_CTRL_REG3,0x80)
   self._write_data(LIS2DH12_CTRL_REG5,0x08);self._write_data(LIS2DH12_CLICK_CFG,int_type)
   self._write_data(LIS2DH12_CLICK_THS,int_ths);self._write_data(LIS2DH12_TIME_LIMIT,time_limit)
  elif int_type in(XYZ_DOUBLE_CLICK_INT,X_DOUBLE_CLICK_INT,Y_DOUBLE_CLICK_INT,Z_DOUBLE_CLICK_INT):
   self._write_data(LIS2DH12_CTRL_REG2,0x07);self._write_data(LIS2DH12_CTRL_REG3,0x80)
   self._write_data(LIS2DH12_CTRL_REG5,0x08);self._write_data(LIS2DH12_CLICK_CFG,int_type)
   self._write_data(LIS2DH12_CLICK_THS,int_ths);self._write_data(LIS2DH12_TIME_LIMIT,time_limit)
   self._write_data(LIS2DH12_TIME_LATENCY,time_latency);self._write_data(LIS2DH12_TIME_WINDOW,time_window)
  elif int_type in(MOVE_RECOGNIZE,X_MOVE_RECOGNIZE,Y_MOVE_RECOGNIZE,Z_MOVE_RECOGNIZE,
				   POSI_CHANGE_RECOGNIZE,X_POSI_CHANGE_RECOGNIZE,Y_POSI_CHANGE_RECOGNIZE,
				   Z_POSI_CHANGE_RECOGNIZE,FF_RECOGNIZE):
   self._write_data(LIS2DH12_CTRL_REG2,0x00);self._write_data(LIS2DH12_CTRL_REG3,0x40)
   self._write_data(LIS2DH12_CTRL_REG5,0x08);self._write_data(LIS2DH12_INT1_CFG,int_type)
   self._write_data(LIS2DH12_INT1_THS,int_ths);self._write_data(LIS2DH12_INT1_DURATION,duration)
 def set_int_callback(self,cb):
  if self._int_pin is not None:
   self._extint=ExtInt(self._int_pin,ExtInt.IRQ_FALLING,ExtInt.PULL_PU,cb)
 def start_sensor(self):
  self._write_data(LIS2DH12_CTRL_REG1,0x77);utime.sleep_ms(20)
 def set_mode(self,mode):
  if mode==0:
   self._write_data(LIS2DH12_CTRL_REG1,0x77);self._write_data(LIS2DH12_CTRL_REG4,0x88)
  elif mode==1:
   self._write_data(LIS2DH12_CTRL_REG1,0x57);self._write_data(LIS2DH12_CTRL_REG4,0x80)
  elif mode==2:
   self._write_data(LIS2DH12_CTRL_REG1,0x8F);self._write_data(LIS2DH12_CTRL_REG4,0x80)
  utime.sleep_ms(20)
 def process_xyz(self):
  data=self._read_data(_OUT_X_L_BURST,6)
  if data is None or len(data)<6:return None
  return data
 @property
 def _full_scale(self):
  ctl4=self._read_data(LIS2DH12_CTRL_REG4,1)
  return((ctl4[0]>>4)&0x03)if ctl4 else 0
 @property
 def _acceleration(self):
  ctl4=self._read_data(LIS2DH12_CTRL_REG4,1)
  if ctl4 is None:return(0.0,0.0,0.0)
  ctl4_val=ctl4[0];hr=(ctl4_val>>3)&0x01;accel_range=(ctl4_val>>4)&0x03
  dividers={0:16000,1:8000,2:4000,3:1333}
  divider=dividers.get(accel_range,16000)
  lim={3:16,2:8,1:4,0:2}.get(accel_range,2)
  raw=self.process_xyz()
  if raw is None:return(0.0,0.0,0.0)
  big_endian=ctl4_val&0x40
  if big_endian:
   x=raw[0]*256+raw[1];y=raw[2]*256+raw[3];z=raw[4]*256+raw[5]
  else:
   x=raw[1]*256+raw[0];y=raw[3]*256+raw[2];z=raw[5]*256+raw[4]
  x=x/divider;y=y/divider;z=z/divider
  x=x if x<=lim else x-lim*2
  y=y if y<=lim else y-lim*2
  z=z if z<=lim else z-lim*2
  return(x,y,z)
 @property
 def read_acceleration(self):
  t0=utime.ticks_ms()
  while utime.ticks_diff(utime.ticks_ms(),t0)<500:
   status=self._read_data(LIS2DH12_STATUS_REG,1)
   if status and status[0]&0x08:return self._acceleration
  print("[LIS2DH12] WARN: read_acceleration timeout");return(0.0,0.0,0.0)
 def g_force(self):
  x,y,z=self.read_acceleration;return math.sqrt(x*x+y*y+z*z)
 def int_processing_data(self):
  acc=self.read_acceleration
  int_src=self._read_data(LIS2DH12_INT1_SRC,1)
  return(acc,int_src[0]if int_src else 0x00)