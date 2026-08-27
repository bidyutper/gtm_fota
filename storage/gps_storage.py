import ujson, uos, utime
LAST_LOCATION_FILE  = '/usr/last_location.json'
GPS_BUFFER_FILE     = '/usr/gps_buffer.dat'
GPS_INDEX_FILE      = '/usr/gps_buffer.idx'
ALARM_EVENT_FILE    = '/usr/alarm_events.json'
MAX_BUFFER_POINTS  = 2000
BATCH_DELETE_SIZE  = 100
COMPACT_HEAD_THRESHOLD = 100
DEFAULT_MAX_ALARM_EVENTS = 50
class GPSStorage:
	def __init__(self, logger):
		self.logger = logger
		self.max_buffer_points  = self._load_max_buffer_points()
		self.max_alarm_events   = self._load_max_alarm_events()
		self._ensure_files_exist()
	def _load_max_buffer_points(self):
		try:
			import usr.config.settings as _cfg
			v = getattr(_cfg, 'MAX_BUFFER_POINTS', MAX_BUFFER_POINTS)
			return int(v) if v else MAX_BUFFER_POINTS
		except Exception:
			return MAX_BUFFER_POINTS
	def _load_max_alarm_events(self):
		try:
			import usr.config.settings as _cfg
			v = getattr(_cfg, 'MAX_ALARM_EVENTS', DEFAULT_MAX_ALARM_EVENTS)
			return int(v) if v else DEFAULT_MAX_ALARM_EVENTS
		except Exception:
			return DEFAULT_MAX_ALARM_EVENTS
	def _ensure_files_exist(self):
		try:
			files = uos.listdir('/usr')
			if 'last_location.json' not in files:
				with open(LAST_LOCATION_FILE, 'w') as f: ujson.dump({}, f)
				self.logger.info('Created last_location.json')
			if 'gps_buffer.dat' not in files:
				with open(GPS_BUFFER_FILE, 'w') as f: pass
				self.logger.info('Created gps_buffer.dat')
				self._write_index({'total_points':0,'max_points':self.max_buffer_points,
								   'oldest_ts':None,'newest_ts':None,'file_size_bytes':0,'head':0})
				self.logger.info('Reset gps_buffer.idx (fresh dat file)')
			if 'gps_buffer.idx' not in files:
				self._write_index({'total_points':0,'max_points':self.max_buffer_points,
								   'oldest_ts':None,'newest_ts':None,'file_size_bytes':0,
								   'head':0})
				self.logger.info('Created gps_buffer.idx')
			else:
				try:
					idx = self._read_index()
					if idx.get('max_points') != self.max_buffer_points:
						self.logger.info('Reconciling idx max_points: %s -> %s' % (
							idx.get('max_points'), self.max_buffer_points))
						idx['max_points'] = self.max_buffer_points
						self._write_index(idx)
				except Exception as _e:
					self.logger.warn('max_points reconcile skipped: %s' % _e)
			if 'alarm_events.json' not in files:
				with open(ALARM_EVENT_FILE, 'w') as f: ujson.dump([], f)
				self.logger.info('Created alarm_events.json')
			self._maybe_compact()
		except Exception as e:
			self.logger.error('Error ensuring files: %s' % e)
	def _maybe_compact(self):
		try:
			idx = self._read_index()
			head = idx.get('head', 0)
			if head >= COMPACT_HEAD_THRESHOLD:
				self.logger.info('Auto-compact triggered (head=%d >= %d)' % (
					head, COMPACT_HEAD_THRESHOLD))
				self._compact_buffer()
		except Exception as e:
			self.logger.error('_maybe_compact failed: %s' % e)
	def save_last_location(self, gps_data):
		try:
			gps_dt = gps_data.get('gps_datetime', '')
			location = {
				'gps_datetime': gps_dt,
				'timestamp':    gps_dt,
				'latitude':     gps_data.get('latitude', 0),
				'longitude':    gps_data.get('longitude', 0),
				'satellites':   gps_data.get('satellites', 0),
				'altitude':     gps_data.get('altitude', 0),
				'speed':        gps_data.get('speed', 0),
				'course':       gps_data.get('course', 0),
				'lat_dir':      gps_data.get('lat_dir', 'N'),
				'lon_dir':      gps_data.get('lon_dir', 'E'),
				'fix_quality':  gps_data.get('fix_quality', 0),
				'saved_at': gps_dt if (gps_dt and len(gps_dt) == 12) else self._get_timestamp(),
			}
			with open(LAST_LOCATION_FILE, 'w') as f: ujson.dump(location, f)
			self.logger.debug('Last location saved: %.6f, %.6f' % (
				location['latitude'], location['longitude']))
			return True
		except Exception as e:
			self.logger.error('Failed to save last location: %s' % e)
			return False
	def load_last_location(self):
		try:
			with open(LAST_LOCATION_FILE, 'r') as f: data = ujson.load(f)
			if data and 'latitude' in data:
				self.logger.info('Loaded last location: %.6f, %.6f (saved: %s)' % (
					data['latitude'], data['longitude'], data.get('saved_at', 'unknown')))
				return data
			self.logger.warn('Last location file is empty')
			return None
		except Exception as e:
			self.logger.warn('Could not load last location: %s' % e)
			return None
	def _read_index(self):
		try:
			with open(GPS_INDEX_FILE, 'r') as f: return ujson.load(f)
		except:
			return {'total_points':0,'max_points':self.max_buffer_points,
					'oldest_ts':None,'newest_ts':None,'file_size_bytes':0,'head':0}
	def _write_index(self, idx):
		try:
			with open(GPS_INDEX_FILE, 'w') as f: ujson.dump(idx, f)
		except Exception as e:
			self.logger.error('Failed to write index: %s' % e)
	def _format_gps_to_csv(self, gps_data):
		lat_ns = 1 if gps_data.get('lat_dir', 'N') == 'N' else 0
		lon_ew = 0 if gps_data.get('lon_dir', 'E') == 'E' else 1
		ts     = gps_data.get('gps_datetime', '')
		if len(ts) != 12 or not ts.isdigit():
			if ts: self.logger.warn('Invalid gps_datetime "%s", using clock' % ts)
			ts = self._get_timestamp()
		return '{},{:.6f},{:.6f},{},{:.2f},{},{:.1f},{},{},{},{},{},{}'.format(
			ts,
			abs(gps_data.get('latitude', 0)),
			abs(gps_data.get('longitude', 0)),
			gps_data.get('satellites', 0),
			gps_data.get('speed', 0),
			gps_data.get('course', 0),
			gps_data.get('altitude', 0),
			lat_ns, lon_ew,
			1,
			gps_data.get('is_real_time', 0),
			gps_data.get('voltage_level', 0),
			gps_data.get('gsm_signal', 0),
		)
	def _parse_csv_line(self, line):
		try:
			parts = line.strip().split(',')
			if len(parts) not in (11, 13): return None
			ts = parts[0]
			if len(ts) != 12 or not ts.isdigit(): return None
			lat_ns_int = int(parts[7]); lon_ew_int = int(parts[8])
			return {
				'gps_datetime': ts,
				'latitude':     float(parts[1]),
				'longitude':    float(parts[2]),
				'satellites':   int(parts[3]),
				'speed':        float(parts[4]),
				'course':       int(parts[5]),
				'altitude':     float(parts[6]),
				'lat_ns':  lat_ns_int,  'lon_ew':  lon_ew_int,
				'lat_dir': 'N' if lat_ns_int == 1 else 'S',
				'lon_dir': 'E' if lon_ew_int == 0 else 'W',
				'gps_onoff':     int(parts[9]),
				'is_real_time':  int(parts[10]),
				'voltage_level': int(parts[11]) if len(parts) == 13 else 0,
				'gsm_signal':    int(parts[12]) if len(parts) == 13 else 0,
			}
		except Exception as e:
			self.logger.error('Failed to parse CSV: %s' % e)
			return None
	def _timestamp_to_epoch(self, ts):
		try:
			if not ts or len(ts) != 12 or not ts.isdigit(): return None
			d=int(ts[0:2]); mo=int(ts[2:4]); y=int(ts[4:6])
			h=int(ts[6:8]); mi=int(ts[8:10]); s=int(ts[10:12])
			return utime.mktime((2000+y, mo, d, h, mi, s, 0, 0))
		except:
			return None
	def _is_future_timestamp(self, ts, tolerance_secs=300):
		try:
			ep = self._timestamp_to_epoch(ts)
			if ep is None: return False
			return ep > utime.time() + tolerance_secs
		except:
			return False
	def _has_duplicate_timestamp(self, ts):
		try:
			with open(GPS_BUFFER_FILE, 'r') as f: lines = f.readlines()
			tail = lines[-10:] if len(lines) > 10 else lines
			for line in tail:
				if line.strip().split(',')[0] == ts: return True
			return False
		except:
			return False
	def _remove_oldest_points(self, count=BATCH_DELETE_SIZE):
		try:
			with open(GPS_BUFFER_FILE, 'r') as f: lines = f.readlines()
			remaining = lines[count:]
			with open(GPS_BUFFER_FILE, 'w') as f:
				for l in remaining: f.write(l)
			return len(remaining)
		except Exception as e:
			self.logger.error('Failed to remove oldest: %s' % e)
			return -1
	def store_gps_point(self, gps_data):
		try:
			ts = gps_data.get('gps_datetime', '')
			# Point 1 fix: a point with no real GPS timestamp must NOT enter historical
			# storage. Previously _format_gps_to_csv would substitute the current clock,
			# which baked a wrong RTC value into the buffer (phantom out-of-sequence point).
			# Drop it instead — one missing point in the trail is invisible; a clock-stamped
			# ghost point is a visible glitch.
			if len(ts) != 12 or not ts.isdigit():
				self.logger.warn('Dropped point with missing/invalid gps_datetime (ts="%s") — no real GPS time, not storing' % ts)
				return False
			try:
				import usr.config.settings as _cfg
				tolerance = getattr(_cfg, 'FUTURE_TIMESTAMP_TOLERANCE_SECS', 300)
			except:
				tolerance = 300
			if self._is_future_timestamp(ts, tolerance):
				self.logger.warn('Rejected future-stamped point (ts=%s)' % ts)
				return False
			if ts and self._has_duplicate_timestamp(ts):
				self.logger.warn('Duplicate ts %s skipped' % ts)
				return False
			idx = self._read_index()
			if idx['total_points'] >= idx['max_points']:
				self.logger.warn('Buffer full, compacting consumed lines')
				if not self._compact_buffer():
					self.logger.warn('Compact failed, evicting oldest %d' % BATCH_DELETE_SIZE)
					remaining = self._remove_oldest_points(BATCH_DELETE_SIZE)
					if remaining >= 0: idx['total_points'] = remaining
					else: return False
				else:
					idx = self._read_index()
					if idx['total_points'] >= idx['max_points']:
						remaining = self._remove_oldest_points(BATCH_DELETE_SIZE)
						if remaining >= 0: idx['total_points'] = remaining
						else: return False
			line = self._format_gps_to_csv(gps_data)
			with open(GPS_BUFFER_FILE, 'a') as f: f.write(line + '\n')
			idx['total_points'] += 1
			idx['newest_ts'] = gps_data.get('gps_datetime', self._get_timestamp())
			if idx['oldest_ts'] is None: idx['oldest_ts'] = idx['newest_ts']
			try: idx['file_size_bytes'] = uos.stat(GPS_BUFFER_FILE)[6]
			except: pass
			self._write_index(idx)
			self.logger.info('Stored GPS point #%d (%d/%d)' % (
				idx['total_points'], idx['total_points'], idx['max_points']))
			return True
		except Exception as e:
			self.logger.error('Failed to store GPS point: %s' % e)
			return False
	def get_buffer_stats(self):
		idx = self._read_index()
		return {
			'total_points': idx['total_points'],
			'max_points':   idx['max_points'],
			'utilization':  (idx['total_points']*100.0/idx['max_points']
							 if idx['max_points'] > 0 else 0),
			'oldest_timestamp': idx['oldest_ts'],
			'newest_timestamp': idx['newest_ts'],
			'file_size_kb':     idx.get('file_size_bytes', 0) / 1024.0,
		}
	def has_stored_points(self):
		return self._read_index()['total_points'] > 0
	def read_stored_points(self, batch_size=10):
		try:
			idx = self._read_index()
			if idx['total_points'] == 0: return [], 0
			head = idx.get('head', 0)
			points = []; lines_read = 0
			with open(GPS_BUFFER_FILE, 'r') as f:
				for i, line in enumerate(f):
					if i < head: continue
					if lines_read >= batch_size: break
					lines_read += 1
					gps_data = self._parse_csv_line(line)
					if gps_data: points.append(gps_data)
					else: self.logger.warn('Corrupt buffer entry skipped')
			self.logger.debug('Read %d points from buffer' % len(points))
			return points, lines_read
		except Exception as e:
			self.logger.error('Failed to read stored points: %s' % e)
			return [], 0
	def remove_uploaded_points(self, count):
		try:
			idx = self._read_index()
			head = idx.get('head', 0)
			new_head = head + count
			idx['head'] = new_head
			idx['total_points'] = max(0, idx['total_points'] - count)
			if idx['total_points'] == 0:
				idx['oldest_ts'] = idx['newest_ts'] = None
			else:
				try:
					with open(GPS_BUFFER_FILE, 'r') as f:
						for i, line in enumerate(f):
							if i == new_head:
								fp = self._parse_csv_line(line)
								if fp: idx['oldest_ts'] = fp['gps_datetime']
								break
				except Exception:
					pass
			self._write_index(idx)
			self.logger.info('Removed %d uploaded points (head->%d), %d remaining' % (
				count, new_head, idx['total_points']))
			self._maybe_compact()
			return True
		except Exception as e:
			self.logger.error('Failed to remove uploaded points: %s' % e)
			return False
	def _compact_buffer(self):
		try:
			idx = self._read_index()
			head = idx.get('head', 0)
			if head == 0: return True
			with open(GPS_BUFFER_FILE, 'r') as f: lines = f.readlines()
			remaining = lines[head:]
			with open(GPS_BUFFER_FILE, 'w') as f:
				for l in remaining: f.write(l)
			idx['head'] = 0
			idx['total_points'] = len(remaining)
			try: idx['file_size_bytes'] = uos.stat(GPS_BUFFER_FILE)[6]
			except: idx['file_size_bytes'] = 0
			self._write_index(idx)
			self.logger.info('Compacted buffer: dropped %d lines, %d remain' % (
				head, len(remaining)))
			return True
		except Exception as e:
			self.logger.error('Compact failed (%s) — head pointer kept' % e)
			return False
	def remove_tail_point_within_window(self, live_fix_ts, window_secs=60):
		try:
			with open(GPS_BUFFER_FILE, 'r') as f: lines = f.readlines()
			if not lines: return False
			tail_ts = lines[-1].strip().split(',')[0]
			live_ep = self._timestamp_to_epoch(live_fix_ts)
			tail_ep = self._timestamp_to_epoch(tail_ts)
			if not live_ep or not tail_ep: return False
			if abs(live_ep - tail_ep) > window_secs: return False
			remaining = lines[:-1]
			with open(GPS_BUFFER_FILE, 'w') as f:
				for l in remaining: f.write(l)
			idx = self._read_index()
			idx['total_points'] = max(0, idx['total_points'] - 1)
			if idx['total_points'] == 0:
				idx['oldest_ts'] = idx['newest_ts'] = None
			elif remaining:
				np = self._parse_csv_line(remaining[-1])
				if np: idx['newest_ts'] = np['gps_datetime']
			try: idx['file_size_bytes'] = uos.stat(GPS_BUFFER_FILE)[6]
			except: pass
			self._write_index(idx)
			self.logger.info('Removed same-cycle fallback (tail=%s live=%s delta=%ds)' % (
				tail_ts, live_fix_ts, int(abs(live_ep - tail_ep))))
			return True
		except Exception as e:
			self.logger.error('remove_tail_point_within_window failed: %s' % e)
			return False
	def clear_buffer(self):
		try:
			with open(GPS_BUFFER_FILE, 'w') as f: pass
			self._write_index({'total_points':0,'max_points':self.max_buffer_points,
							   'oldest_ts':None,'newest_ts':None,'file_size_bytes':0,'head':0})
			self.logger.warn('GPS buffer cleared')
			return True
		except Exception as e:
			self.logger.error('Failed to clear buffer: %s' % e)
			return False
	def _load_alarm_events(self):
		try:
			with open(ALARM_EVENT_FILE, 'r') as f: return ujson.load(f)
		except:
			return []
	def store_alarm_event(self, event):
		try:
			events = self._load_alarm_events()
			if len(events) >= self.max_alarm_events:
				events = events[-(self.max_alarm_events - 1):]
			events.append(event)
			with open(ALARM_EVENT_FILE, 'w') as f: ujson.dump(events, f)
			self.logger.warn('SOS alarm stored locally (event #{})'.format(len(events)))
			return True
		except Exception as e:
			self.logger.error('Failed to store alarm: %s' % e)
			return False
	def get_pending_alarm_events(self):
		events = self._load_alarm_events()
		return [e for e in events if not e.get('gprs_sent', False)]
	def mark_alarm_sent(self, stored_at_epoch, sms_sent=False):
		try:
			events = self._load_alarm_events()
			for e in events:
				if e.get('stored_at') == stored_at_epoch:
					e['gprs_sent'] = True
					e['sms_sent']  = sms_sent if sms_sent else e.get('sms_sent', False)
			events = [e for e in events if not e.get('gprs_sent', False)]
			with open(ALARM_EVENT_FILE, 'w') as f: ujson.dump(events, f)
			self.logger.info('Marked alarm event as sent (stored_at=%d)' % stored_at_epoch)
			return True
		except Exception as e:
			self.logger.error('Failed to mark alarm sent: %s' % e)
			return False
	def get_alarm_stats(self):
		try:
			events  = self._load_alarm_events()
			pending = [e for e in events if not e.get('gprs_sent', False)]
			return {
				'total_events':  len(events),
				'pending_events': len(pending),
				'max_events':    self.max_alarm_events,
			}
		except:
			return {'total_events': 0, 'pending_events': 0, 'max_events': self.max_alarm_events}
	def clear_alarm_events(self):
		try:
			with open(ALARM_EVENT_FILE, 'w') as f: ujson.dump([], f)
			self.logger.warn('Alarm events cleared')
			return True
		except Exception as e:
			self.logger.error('Failed to clear alarm events: %s' % e)
			return False
	def _get_timestamp(self):
		try:
			t = utime.localtime()
			return '{:02d}{:02d}{:02d}{:02d}{:02d}{:02d}'.format(
				t[2], t[1], t[0]%100, t[3], t[4], t[5])
		except:
			return '000000000000'
	def get_storage_info(self):
		info = {'last_location': None, 'buffer_stats': None,
				'alarm_stats': None, 'files_exist': {}}
		try:
			files = uos.listdir('/usr')
			info['files_exist'] = {
				'last_location': 'last_location.json' in files,
				'buffer_data':   'gps_buffer.dat'     in files,
				'buffer_index':  'gps_buffer.idx'     in files,
				'alarm_events':  'alarm_events.json'  in files,
			}
			info['last_location'] = self.load_last_location()
			info['buffer_stats']  = self.get_buffer_stats()
			info['alarm_stats']   = self.get_alarm_stats()
		except Exception as e:
			self.logger.error('Error getting storage info: %s' % e)
		return info
