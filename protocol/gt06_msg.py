import usys,math,ubinascii
from usr.drivers.crc_itu import crc16
from usr.utils.logger import get_logger
from usr.utils.common import str_fill,SerialNo
logger=get_logger(__name__)
_serial_no_obj=SerialNo(start_no=1)
class GT06MsgBase:
	def __init__(self):self.__msg_len='';self.__protocal_no='';self.__msg_no='';self.__crc_code='';self.__start_byte='7878';self.__end_byte='0d0a';self.__content_info={};self.__content_byte='';self.__serial_no_obj=_serial_no_obj;self.__imei='';self.__gps='';self.__lbs='';self.__device_status='';self.__device_cmd=''
	def __init_protocal_no(self,protocal_no):self.__protocal_no=str_fill(hex(protocal_no)[2:],target_len=2)
	def __init_content_byte(self):pass
	def __init_msg_len(self):
		_msg_len=5+int(len(self.__content_byte)/2)
		if _msg_len>255:raise ValueError('Message content bit length is greater than 250!')
		self.__msg_len=str_fill(hex(_msg_len)[2:],target_len=2)
	def __init_msg_no(self):_msg_no=self.__serial_no_obj.get_serial_no();self.__msg_no=str_fill(hex(_msg_no)[2:],target_len=4)
	def __init_crc_code(self):args=self.__msg_len,self.__protocal_no,self.__content_byte,self.__msg_no;_msg_byte_info=('{}'*len(args)).format(*args);_crc_code=crc16(bytearray([int(_msg_byte_info[i:i+2],16)for i in range(0,len(_msg_byte_info),2)]));self.__crc_code=str_fill(hex(_crc_code)[2:],target_len=4)
	def get_msg(self):
		if not self.__protocal_no:return-1,b''
		self.__init_content_byte();self.__init_msg_len();self.__init_msg_no();self.__init_crc_code();args=self.__start_byte,self.__msg_len,self.__protocal_no,self.__content_byte,self.__msg_no,self.__crc_code,self.__end_byte;logger.debug('get_msg args: %s'%str(args));_msg_byte_info=('{}'*len(args)).format(*args);_msg_byte=bytearray([int(_msg_byte_info[i:i+2],16)for i in range(0,len(_msg_byte_info),2)]).decode().encode();return int(self.__msg_no,16),_msg_byte
	def set_gps(self,date_time,satellite_num,latitude,longitude,speed,course,lat_ns,lon_ew,gps_onoff,is_real_time):
		try:date_time_byte=ubinascii.hexlify(bytearray([int(date_time[i:i+2])for i in range(0,len(date_time),2)])).decode();gps_len_byte='c';satellite_num_byte=hex(satellite_num if satellite_num<=15 else 15)[2:];latitude_byte=str_fill(hex(math.trunc(latitude*6*3*10**5))[2:],target_len=8);longitude_byte=str_fill(hex(math.trunc(longitude*6*3*10**5))[2:],target_len=8);speed_byte=str_fill(hex(int(speed))[2:],target_len=2);status_course_args=is_real_time,gps_onoff,lon_ew,lat_ns,str_fill(bin(int(course))[2:],target_len=10);status_course_bit=('{}'*len(status_course_args)).format(*status_course_args);status_course_byte=str_fill(hex(int(status_course_bit,2))[2:],target_len=4);gps_args=date_time_byte,gps_len_byte,satellite_num_byte,latitude_byte,longitude_byte,speed_byte,status_course_byte;logger.debug('set_gps gps_args: %s'%str(gps_args));self.__gps=('{}'*len(gps_args)).format(*gps_args);return True
		except Exception as e:usys.print_exception(e);return False
	def set_lbs(self,mcc,mnc,lac,cell_id):
		try:
			mcc_byte=str_fill(hex(mcc)[2:],target_len=4);mnc_byte=str_fill(hex(mnc)[2:],target_len=2);lac_byte=str_fill(hex(lac)[2:],target_len=4)
			if cell_id>16777215:cell_id=16777215
			cell_id_byte=str_fill(hex(cell_id)[2:],target_len=6);lbs_args=mcc_byte,mnc_byte,lac_byte,cell_id_byte;self.__lbs=('{}'*len(lbs_args)).format(*lbs_args);return True
		except Exception as e:usys.print_exception(e);return False
	def set_device_status(self,defend,charge,alarm,gps,power,voltage_level,gsm_signal):
		try:device_info_bit_args=power,gps,str_fill(bin(alarm)[2:],target_len=3),charge,0,defend;device_info_bit=('{}'*len(device_info_bit_args)).format(*device_info_bit_args);_device_info=str_fill(hex(int(device_info_bit,2))[2:],target_len=2);_voltage_level=str_fill(hex(voltage_level)[2:],target_len=2);_gsm_signal=str_fill(hex(gsm_signal)[2:],target_len=2);additional_alarm=str_fill(hex(int(alarm))[2:],target_len=2);language='02';device_status_args=_device_info,_voltage_level,_gsm_signal,additional_alarm,language;self.__device_status=('{}'*len(device_status_args)).format(*device_status_args);return True
		except Exception as e:usys.print_exception(e);return False
class GT06MsgParse(GT06MsgBase):
	def __init__(self):super().__init__()
	def __parse_msg_len(self):self.__msg_len=self.__msg_byte[4:6]
	def __parse_protocol_no(self):self.__protocal_no=self.__msg_byte[6:8]
	def __parse_content(self):
		self.__content_byte=self.__msg_byte[8:-12]
		if self.__content_byte:_server_flag=int(self.__content_byte[2:10],16);_cmd_data_byte=self.__content_byte[10:];_cmd_data=bytearray([_cmd_data_byte[i:i+2]for i in range(0,len(_cmd_data_byte),2)]).decode();self.__content_info={'server_flag':_server_flag,'cmd_data':_cmd_data}
	def __parse_msg_no(self):self.__msg_no=self.__msg_byte[-12:-8]
	def __parse_crc_code(self):self.__crc_code=self.__msg_byte[-8:-4]
	def __check_crc_code(self):
		_msg_byte_info=self.__msg_byte[4:-8];_crc_code=crc16(bytearray([int(_msg_byte_info[i:i+2],16)for i in range(0,len(_msg_byte_info),2)]))
		if _crc_code==int(self.__crc_code,16):return True
		logger.error('Server CRC[%s] mismatch [%s]'%(int(self.__crc_code,16),_crc_code));return False
	def set_msg(self,msg):
		self.__msg_byte=ubinascii.hexlify(msg).decode();self.__parse_crc_code()
		if self.__check_crc_code():self.__parse_msg_len();self.__parse_protocol_no();self.__parse_content();self.__parse_msg_no();return True
		return False
	def get_msg_info(self):return{'protocol_no':int(self.__protocal_no,16)if self.__protocal_no else-1,'msg_no':int(self.__msg_no,16)if self.__msg_no else-1,'content':self.__content_info}
class T01(GT06MsgBase):
	def __init__(self):super().__init__();self.__init_protocal_no(1)
	def __init_content_byte(self):
		if not self.__imei:raise ValueError('IMEI is not set!')
		self.__content_byte=self.__imei
	def set_imei(self,imei):
		try:self.__imei=str_fill(imei,target_len=16);return True
		except Exception as e:usys.print_exception(e);return False
class T12(GT06MsgBase):
	def __init__(self):super().__init__();self.__init_protocal_no(18)
	def __init_content_byte(self):
		if not self.__gps:raise ValueError('GPS info is not set!')
		self.__content_byte=self.__gps+self.__lbs
class T13(GT06MsgBase):
	def __init__(self):super().__init__();self.__init_protocal_no(19)
	def __init_content_byte(self):
		if not self.__device_status:raise ValueError('Device status is not set!')
		self.__content_byte=self.__device_status
class T15(GT06MsgBase):
	def __init__(self):super().__init__();self.__init_protocal_no(21)
	def __init_content_byte(self):
		if not self.__device_cmd:raise ValueError('Device command not set!')
		self.__content_byte=self.__device_cmd
	def set_device_cmd(self,server_flag,cmd_data):
		try:_server_flag=str_fill(hex(server_flag)[2:],target_len=8);_cmd_data=ubinascii.hexlify(cmd_data).decode();_cmd_len=str_fill(hex(4+int(len(_cmd_data)/2))[2:],target_len=2);cmd_args=_cmd_len,_server_flag,_cmd_data;self.__device_cmd=('{}'*len(cmd_args)).format(*cmd_args);return True
		except Exception as e:usys.print_exception(e);return False
class T16(GT06MsgBase):
	def __init__(self):super().__init__();self.__init_protocal_no(22)
	def __init_content_byte(self):
		if not self.__gps:raise ValueError('GPS info is not set!')
		if not self.__device_status:raise ValueError('Device status is not set!')
		self.__content_byte=self.__gps+str_fill(hex(int(len(self.__lbs)/2))[2:],target_len=2)+self.__lbs+self.__device_status