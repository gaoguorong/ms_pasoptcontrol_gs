from fastapi import HTTPException

class MessageBusService:
    def __init__(self, message_bus):
        self.message_bus = message_bus
    
    def send(self, topic: str, message: str):
        try:
            self.message_bus.send_message(topic, message)
            return {"status": "success", "message": "消息已发送", "topic": topic, "payload": message}
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"发送消息失败: {str(e)}")
    
    def send_control(self, ctrltype: int, appid: int, tradeid: str, prd_num: int = 16, topic: str = "MSG_PAS_AI"):
        message = f"{appid}#{ctrltype}#{tradeid}#{prd_num}"
        print(f"send message: {message}")
        return self.send(topic, message)