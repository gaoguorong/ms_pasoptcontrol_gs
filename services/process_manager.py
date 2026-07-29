import subprocess
import time
import psutil
import sys
import os
from fastapi import HTTPException

from conf.logging_config import setup_logger

logger = setup_logger()

class ProcessManager:
    def __init__(self):
        self.processes = {}
    
    def _is_process_running(self, pid):
        try:
            return psutil.pid_exists(pid) and psutil.Process(pid).status() != psutil.STATUS_ZOMBIE
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            return False
    
    def _find_existing_process(self, mode_name):
        for key, proc_info in self.processes.items():
            if key.startswith(mode_name) and self._is_process_running(proc_info['pid']):
                return proc_info
        return None
    
    def start_mode(self, mode_name, appid, tradeid, prd_num):
        if mode_name not in ['single', '4h', '6h', 'auto', 'realtime', 'manual']:
            raise ValueError(f"未知模式: {mode_name}")
        
        existing = self._find_existing_process(mode_name)
        if existing:
            return {
                "status": "running",
                "message": f"{mode_name}模式已在运行",
                "pid": existing['pid'],
                "mode": mode_name,
                "appid": existing['appid'],
                "tradeid": existing['tradeid']
            }
        
        script_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'pas_opt_control_main.py')
        cmd = [
            sys.executable, script_path,
            '-app', str(appid),
            '-mode', mode_name,
            '-trdseq', str(tradeid),
            '-prd_num', str(prd_num)
        ]
        logger.info(f"启动命令: {' '.join(cmd)}")
        try:
            proc = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                cwd=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            )
            
            key = f"{mode_name}_{appid}"
            self.processes[key] = {
                'pid': proc.pid,
                'mode': mode_name,
                'appid': appid,
                'tradeid': tradeid,
                'prd_num': prd_num,
                'start_time': time.time(),
                'process': proc
            }
            logger.info(
                f"启动{mode_name}模式，appid: {appid} tradeid: {tradeid} prd_num: {prd_num}，pid: {proc.pid}"
            )
            return {
                "status": "started",
                "message": f"{mode_name}模式已启动",
                "pid": proc.pid,
                "mode": mode_name,
                "appid": appid,
                "tradeid": tradeid
            }
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"启动{mode_name}模式失败: {str(e)}")
    
    def stop_mode(self, mode_name):
        existing = self._find_existing_process(mode_name)
        if not existing:
            return {"status": "not_found", "message": f"{mode_name}模式未在运行"}
        
        try:
            proc = existing['process']
            proc.terminate()
            proc.wait(timeout=10)
            
            for key in list(self.processes.keys()):
                if key.startswith(mode_name):
                    del self.processes[key]
            logger.info(f"删除{mode_name}模式进程: {existing['pid']}")
            return {"status": "stopped", "message": f"{mode_name}模式已停止", "pid": existing['pid']}
        except subprocess.TimeoutExpired:
            proc.kill()
            return {"status": "killed", "message": f"{mode_name}模式已强制终止", "pid": existing['pid']}
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"停止{mode_name}模式失败: {str(e)}")
    
    def get_status(self):
        status = {}
        for mode_name in ['single', '4h', '6h', 'auto', 'realtime', 'manual']:
            existing = self._find_existing_process(mode_name)
            if existing:
                status[mode_name] = {
                    "status": "running",
                    "pid": existing['pid'],
                    "appid": existing['appid'],
                    "tradeid": existing['tradeid'],
                    "prd_num": existing['prd_num'],
                    "uptime": int(time.time() - existing['start_time'])
                }
            else:
                status[mode_name] = {"status": "stopped"}
        
        return status