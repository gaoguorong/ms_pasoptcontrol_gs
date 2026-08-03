import time
import re

def string_to_time_t(time_str, format_str):
    time_tuple = time.strptime(time_str, format_str)
    return time.mktime(time_tuple)

def timmer_loop(tradeid):
    str_trade = str(tradeid)
    str_target_time = str_trade[:-2]
    target_time = string_to_time_t(str_target_time, "%Y%m%d%H%M%S")
    current_time = time.time()
    
    sleep_time = target_time - current_time
    if sleep_time > 0:
        print(f"Waiting for {sleep_time} seconds until trade time...")
        time.sleep(sleep_time)

def timmer_loop_realtime(tradeid):
    timmer_loop(tradeid)

def get_rt_tradeid(tradeid):
    current_time = time.strftime("%Y%m%d%H%M%S")
    return int(f"{current_time}06")

def check_trade_seq_status(fname):
    try:
        with open(fname, 'r', encoding='utf-8') as f:
            content = f.read()
            status_match = re.search(r'trade_seq_status\s*=\s*(\d+)', content)
            if status_match:
                return int(status_match.group(1))
    except Exception as e:
        print(f"Error reading trade seq status file: {e}")
    
    return 0

def check_module_status(fname, modulename):
    try:
        with open(fname, 'r', encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                fields = line.split(',')
                if len(fields) >= 4 and fields[1].strip() == modulename:
                    return int(fields[3].strip())
    except Exception as e:
        print(f"Error reading module status file: {e}")
    
    return 0

def get_cur_trd_seq(fname):
    try:
        with open(fname, 'r', encoding='utf-8') as f:
            content = f.read()
            trd_seq_match = re.search(r'cur_trade_seq\s*=\s*(\d+)', content)
            if trd_seq_match:
                return int(trd_seq_match.group(1))
    except Exception as e:
        print(f"Error reading current trade seq: {e}")
    
    return 0