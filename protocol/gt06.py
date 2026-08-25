import usys,utime,_thread,osTimer
from misc import Power
from usr.utils.logger import get_logger
from usr.utils.common import SocketBase
from usr.protocol.gt06_msg import GT06MsgParse,T01,T12,T13,T15,T16
logger=get_logger(__name__)
class GT06(SocketBase):
	def __init__(self,ip=None,port=None,domain=None,timeout=5,retry_count=3,life_time=180):super().__init__(ip=ip,port=port,domain=domain,method='TCP');self.__timeout=timeout;self.__retry_count=retry_count;self.__life_time=life_time;self.__response_res={};self.__read_thread=None;self.__heart_beat_timer=osTimer();self.__heart_beat_is_running=False;self.__power_restart_timer=osTimer();self.__callback=None;self.__device_status=0,0,0,0,0,0,0
	def __get_packet_from_message(self,message):
		msgs=list(bytearray(message));start_indexs=[];end_indexs=[];first_index=0
		for(index,item)in enumerate(msgs):
			if index+1<len(msgs):
				if item==120 and msgs[index+1]==120:start_indexs.append(index)
				elif item==13 and msgs[index+1]==10:end_indexs.append(index+1)
				if start_indexs and not end_indexs:first_index=0
				elif not start_indexs and end_indexs:first_index=1
		if first_index==1:end_indexs.pop(0)
		packets=[]
		for(index,item)in enumerate(start_indexs):
			if index<len(end_indexs):packets.append(bytearray(msgs[index:end_indexs[index]+1]))
		if len(start_indexs)>len(end_indexs):message=bytearray(msgs[start_indexs[-1]:]).decode().encode()
		else:message=b''
		return packets,message
	def __read_response(self):
		message=b''
		while True:
			try:
				if self.status()not in(0,1):logger.error('Connection status is %s'%self.status());break
				new_msg=self.__read()
				if new_msg:message+=new_msg
				else:message=new_msg
				if message:
					self._heart_beat_timer_stop();packets,message=self.__get_packet_from_message(message)
					for msg in packets:
						logger.debug('__read_response: %s'%msg);gt_msg_parse=GT06MsgParse()
						if gt_msg_parse.set_msg(msg):
							msg_info=gt_msg_parse.get_msg_info();logger.debug('msg_info: %s'%msg_info)
							if msg_info['protocol_no']==128:
								if self.__callback:_thread.start_new_thread(self.__callback,(msg_info,))
								else:raise OSError('callback function not set!')
							else:self.__response_res[msg_info['protocol_no']]={msg_info['msg_no']:msg_info}
			except Exception as e:usys.print_exception(e)
	def __get_response(self,protocol_no,msg_no):
		response_res=False;count=0
		while count<self.__timeout*10:
			if self.status()!=0:break
			if self.__response_res.get(protocol_no)is not None:
				if self.__response_res[protocol_no].get(msg_no)is not None:
					response_res=self.__response_res[protocol_no].pop(msg_no)
					if self.__response_res.get(protocol_no)is not None:self.__response_res.pop(protocol_no)
					break
				elif self.__response_res[protocol_no].get(protocol_no)is not None:
					response_res=self.__response_res[protocol_no].pop(protocol_no)
					if self.__response_res.get(protocol_no)is not None:self.__response_res.pop(protocol_no)
					break
			utime.sleep_ms(100);count+=1
		return response_res
	def __heart_beat(self,args):
		if self.status()==0:self.report_device_status()
		else:self._heart_beat_timer_stop()
	def __power_restart(self,args):Power.powerRestart()
	def __format_gps_lbs(self,date_time,satellite_num,latitude,longitude,speed,course,lat_ns,lon_ew,gps_onoff,is_real_time,mcc,mnc,lac,cell_id):
		try:
			if len(date_time)!=12:raise ValueError('date_time format error.')
			if not 0<=satellite_num<=15:raise ValueError('satellite_num range [0,15]')
			if not 0<=speed<=255:raise ValueError('speed range [0,255]')
			if lat_ns not in(0,1):raise ValueError('lat_ns not in (0,1)')
			if lon_ew not in(0,1):raise ValueError('lon_ew not in (0,1)')
			if gps_onoff not in(0,1):raise ValueError('gps_onoff not in (0,1)')
			if is_real_time not in(0,1):raise ValueError('is_real_time not in (0,1)')
			_gps=date_time,satellite_num,latitude,longitude,speed,course,lat_ns,lon_ew,gps_onoff,is_real_time;_lbs=mcc,mnc,lac,cell_id;return _gps,_lbs
		except Exception as e:usys.print_exception(e);return()
	def _downlink_thread_start(self):self.__read_thread=_thread.start_new_thread(self.__read_response,())
	def _downlink_thread_stop(self):
		if self.__read_thread is not None:_thread.stop_thread(self.__read_thread);self.__read_thread=None
	def _heart_beat_timer_start(self):self.__heart_beat_timer.start(self.__life_time*1000,1,self.__heart_beat);self.__heart_beat_is_running=True
	def _heart_beat_timer_stop(self):self.__heart_beat_timer.stop();self.__heart_beat_is_running=False
	def _power_restart_timer_start(self):self.__power_restart_timer.start(12*10**5,0,self.__power_restart)
	def _power_restart_timer_stop(self):self.__power_restart_timer.stop()
	def connect(self):
		try_num=0;conn_res=False
		while True:
			conn_res=super().connect()
			if conn_res:self._heart_beat_timer_stop();break
			else:
				try_num+=1
				if try_num>self.__retry_count:self._power_restart_timer_start();break
		return conn_res
	def send(self,data,protocol_no,msg_no):
		send_res=self.__send(data);logger.debug('__send res: %s'%send_res)
		if protocol_no is not None:resp_res=self.__get_response(protocol_no,msg_no);logger.debug('__get_response res: %s'%resp_res);resp_res=True if resp_res else False
		else:resp_res=send_res
		return resp_res
	def set_callback(self,callback):
		if callable(callback):self.__callback=callback;return True
		return False
	def set_device_status(self,defend=0,charge=0,alarm=0,gps=0,power=0,voltage_level=0,gsm_signal=0):
		try:
			if defend not in(0,1):raise ValueError('defend not in (0,1)')
			if charge not in(0,1):raise ValueError('charge not in (0,1)')
			if alarm not in(0,1,2,3,4):raise ValueError('alarm not in (0-4)')
			if gps not in(0,1):raise ValueError('gps not in (0,1)')
			if power not in(0,1):raise ValueError('power not in (0,1)')
			if voltage_level not in range(7):raise ValueError('voltage_level not in (0-6)')
			if gsm_signal not in range(5):raise ValueError('gsm_signal not in (0-4)')
			self.__device_status=defend,charge,alarm,gps,power,voltage_level,gsm_signal;return True
		except Exception as e:usys.print_exception(e);return False
	def login(self,imei):
		up_msg_obj=T01();up_msg_obj.set_imei(imei);msg_no,data=up_msg_obj.get_msg();logger.debug('login data: %s'%data);send_res=self.send(data,1,msg_no);logger.debug('login send res: %s'%send_res)
		if send_res:self._heart_beat_timer_stop();self._heart_beat_timer_start()
		return send_res
	def report_location(self,date_time,satellite_num,latitude,longitude,speed,course,lat_ns,lon_ew,gps_onoff,is_real_time,mcc,mnc,lac,cell_id,include_device_status=False):
		_gps_lbs=self.__format_gps_lbs(date_time,satellite_num,latitude,longitude,speed,course,lat_ns,lon_ew,gps_onoff,is_real_time,mcc,mnc,lac,cell_id)
		if _gps_lbs:
			_gps,_lbs=_gps_lbs
			if include_device_status:up_msg_obj=T16();up_msg_obj.set_device_status(*self.__device_status)
			else:up_msg_obj=T12()
			up_msg_obj.set_gps(*_gps);up_msg_obj.set_lbs(*_lbs);msg_no,data=up_msg_obj.get_msg();logger.debug('report_location data: %s'%data)
			if include_device_status:send_res=self.send(data,22,msg_no)
			else:send_res=self.send(data,18,msg_no)
			logger.debug('report_location send res: %s'%send_res);return send_res
		return False
	def report_device_status(self):
		if self.__device_status:up_msg_obj=T13();up_msg_obj.set_device_status(*self.__device_status);msg_no,data=up_msg_obj.get_msg();logger.debug('report_device_status data: %s'%data);send_res=self.send(data,19,msg_no);logger.debug('report_device_status send res: %s'%send_res);return send_res
		return False
	def report_device_cmd(self,server_flag,cmd_data):up_msg_obj=T15();up_msg_obj.set_device_cmd(server_flag,cmd_data);msg_no,data=up_msg_obj.get_msg();logger.debug('report_device_cmd data: %s'%data);send_res=self.send(data,None,msg_no);logger.debug('report_device_cmd send res: %s'%send_res);return send_res