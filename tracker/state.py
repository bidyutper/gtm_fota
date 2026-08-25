class TrackerState:
	def __init__(self):
		self.current_gps_data = None
tracker_state           = TrackerState()
current_gps_data        = None
time_synced             = False
clock_uncertain         = False
data_service_available  = False
last_data_service_state = False
mpu_sensor              = None
activity_tracker        = None
gps_storage             = None
def get_gps():        return current_gps_data
def set_gps(data):
	global current_gps_data
	current_gps_data = data
	tracker_state.current_gps_data = data
def get_time_synced():    return time_synced
def set_time_synced(val):
	global time_synced; time_synced = val
def get_clock_uncertain():    return clock_uncertain
def set_clock_uncertain(val):
	global clock_uncertain; clock_uncertain = val
def get_activity_tracker(): return activity_tracker
def set_activity_tracker(sensor, tracker):
	global mpu_sensor, activity_tracker
	mpu_sensor = sensor; activity_tracker = tracker