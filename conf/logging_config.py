# logger_config.py
import logging
import os
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

# 全局日志配置
_global_logger_initialized = False
_global_log_file_path = None

# 需要过滤的第三方库日志
_THIRD_PARTY_LOGGERS = [
    'pika',
    'asyncio',
    'urllib3',
    'requests'
]

def setup_logger(
        logdirname='log',
        logname='pas_optcontrol',
        level=logging.INFO,
        base_log_dir=BASE_DIR,
        split_error=False
):
    global _global_logger_initialized, _global_log_file_path
    
    logdir = os.path.join(base_log_dir, logdirname)
    try:
        os.makedirs(logdir, exist_ok=True)
    except PermissionError:
        print(f"警告：无法创建日志目录 {logdir}，请检查目录权限")
        raise

    log_file_path = os.path.join(logdir, f"{logname}.log")
    error_file_path = os.path.join(logdir, f"{logname}_error.log")
    
    _global_log_file_path = log_file_path

    formatter = logging.Formatter(
        '[%(asctime)s] [%(levelname)s] %(module)s.%(funcName)s: %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )

    root_logger = logging.getLogger()
    root_logger.setLevel(level)

    if not _global_logger_initialized:
        for handler in root_logger.handlers[:]:
            root_logger.removeHandler(handler)

        try:
            file_handler = logging.FileHandler(log_file_path, encoding='utf-8')
            file_handler.setFormatter(formatter)
            root_logger.addHandler(file_handler)
        except PermissionError:
            print(f"警告：无法写入日志文件 {log_file_path}，请检查文件权限")

        if split_error:
            try:
                err_handler = logging.FileHandler(error_file_path, encoding='utf-8')
                err_handler.setLevel(logging.ERROR)
                err_handler.setFormatter(formatter)
                root_logger.addHandler(err_handler)
            except PermissionError:
                print(f"警告：无法写入错误日志文件 {error_file_path}，请检查文件权限")

        console_handler = logging.StreamHandler(stream=sys.stdout)
        console_handler.setFormatter(formatter)
        root_logger.addHandler(console_handler)

        # 禁用第三方库的 INFO 级别日志
        for logger_name in _THIRD_PARTY_LOGGERS:
            third_party_logger = logging.getLogger(logger_name)
            third_party_logger.setLevel(logging.WARNING)
            third_party_logger.propagate = False

        _global_logger_initialized = True

    return logging.getLogger(logdirname)