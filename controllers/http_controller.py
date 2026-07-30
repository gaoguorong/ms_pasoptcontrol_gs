from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel
from datetime import datetime
from conf.logging_config import setup_logger

logger = setup_logger()

def trans_time(time_ori: str):

    string_tradeid = datetime.strptime(time_ori, "%Y-%m-%d %H:%M:%S").strftime("%Y%m%d%H%M%S")
    string_tradeid += "06"
    return string_tradeid

class MessageSendRequest(BaseModel):
    topic: str
    message: str

class ControlRequest(BaseModel):
    appid: int
    tradeid: str
    prd_num: int = 16
    topic: str = "MSG_PAS_AI"

class ModeStartRequest(BaseModel):
    appid: int
    tradeid: str
    prd_num: int = 16

class HTTPController:
    def __init__(self, message_bus_service, process_manager, database_service):
        self.message_bus_service = message_bus_service
        self.process_manager = process_manager
        self.database_service = database_service
    
    def register_routes(self, app: FastAPI):
        @app.get("/")
        async def root():
            return {"message": "PAS OptControl Message Bus API"}
        
        @app.post("/api/message/send")
        async def send_message(request: MessageSendRequest):
            return self.message_bus_service.send(request.topic, request.message)
        
        @app.post("/api/control/{ctrltype}")
        async def control(ctrltype: int, request: ControlRequest):
            return self.message_bus_service.send_control(ctrltype, request.appid, request.tradeid, request.prd_num, request.topic)
        
        @app.post("/api/data-prepare")
        async def run_data_prepare(request: ControlRequest):
            str_tradeid = trans_time(request.tradeid)
            logger.info(f"转换后的tradeid: {str_tradeid}")
            return self.message_bus_service.send_control(201, request.appid, str_tradeid, request.prd_num, request.topic)
        
        @app.post("/api/scenario-generation")
        async def run_scenario_generation(request: ControlRequest):
            str_tradeid = trans_time(request.tradeid)
            logger.info(f"转换后的tradeid: {str_tradeid}")
            return self.message_bus_service.send_control(202, request.appid, str_tradeid, request.prd_num, request.topic)
        
        @app.post("/api/balance-analysis")
        async def run_balance_analysis(request: ControlRequest):
            str_tradeid = trans_time(request.tradeid)
            logger.info(f"转换后的tradeid: {str_tradeid}")
            return self.message_bus_service.send_control(203, request.appid, str_tradeid, request.prd_num, request.topic)
        
        @app.post("/api/multi-scn-simulation")
        async def run_multi_scn_simulation(request: ControlRequest):
            str_tradeid = trans_time(request.tradeid)
            logger.info(f"转换后的tradeid: {str_tradeid}")
            return self.message_bus_service.send_control(204, request.appid, request.tradeid, request.prd_num, request.topic)
        
        @app.post("/api/optimization")
        async def run_optimization(request: ControlRequest):
            str_tradeid = trans_time(request.tradeid)
            logger.info(f"转换后的tradeid: {str_tradeid}")
            return self.message_bus_service.send_control(205, request.appid, request.tradeid, request.prd_num, request.topic)
        
        @app.post("/api/security-check")
        async def run_security_check(request: ControlRequest):
            return self.message_bus_service.send_control(206, request.appid, request.tradeid, request.prd_num, request.topic)
        
        @app.post("/api/mode/{mode_name}")
        async def start_mode(mode_name: str, request: ModeStartRequest):
            str_tradeid = trans_time(request.tradeid)
            logger.info(f"转换后的tradeid: {str_tradeid}")
            return self.process_manager.start_mode(mode_name, request.appid, str_tradeid, request.prd_num)
        
        @app.delete("/api/mode/{mode_name}")
        async def stop_mode(mode_name: str):
            return self.process_manager.stop_mode(mode_name)

        @app.get("/api/data_export")
        async def export_data(format: str = "csv"):
            logger.info(f"开始导出 LAS_BALANCE_FORM, 格式: {format}")
            return self.database_service.export_las_balance_form(fmt=format)

        @app.get("/api/status")
        async def get_status():
            return self.process_manager.get_status()
        
        @app.get("/api/health")
        async def health():
            return {"status": "healthy"}
        
        @app.get("/api/ctrltypes")
        async def get_ctrltypes():
            return {
                "201": "数据准备",
                "202": "场景生成+场景推演+平衡分析",
                "203": "平衡分析预警",
                "204": "多场景推演",
                "205": "随机优化计算",
                "206": "安全校核"
            }
        
        @app.get("/api/mode-guide")
        async def get_mode_guide():
            return {
                "modes": {
                    "4h": "4小时循环运行模式",
                    "6h": "6小时循环运行模式",
                    "auto": "自动循环运行模式",
                    "single": "单轮全流程执行",
                    "realtime": "实时运行模式",
                    "manual": "手动模式（通过消息总线接收ctrl_type触发）"
                },
                "usage": {
                    "启动模式": "POST /api/mode/{mode_name} {appid, tradeid, prd_num}",
                    "停止模式": "DELETE /api/mode/{mode_name}",
                    "查询状态": "GET /api/status",
                    "触发单步骤": "POST /api/control/{ctrltype} {appid, tradeid, prd_num}（需先启动manual模式）",
                    "快捷接口": "/api/data-prepare, /api/optimization, /api/security-check 等"
                },
                "notes": {
                    "manual": "启动后监听消息总线，接收ctrl_type 201-206触发各步骤",
                    "single": "独立进程，启动后执行完整一轮后退出",
                    "4h/6h/auto/realtime": "独立进程，启动后循环执行",
                    "进程管理": "同一模式同一appid只能运行一个实例，防止冲突"
                }
            }