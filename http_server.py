import argparse

from fastapi import FastAPI
import uvicorn
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from message_bus import MessageBus, MessageBusConfig
from services import ProcessManager, MessageBusService, DatabaseService
from controllers import HTTPController
from fastapi.middleware.cors import CORSMiddleware


def create_app(message_bus):
    app = FastAPI(title="PAS OptControl Message Bus API", version="1.0.0")

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"]
    )

    message_bus_service = MessageBusService(message_bus)
    process_manager = ProcessManager()
    database_service = DatabaseService()
    controller = HTTPController(message_bus_service, process_manager, database_service)
    controller.register_routes(app)
    return app


def run_server(message_bus, host: str = "0.0.0.0", port: int = 8000):
    app = create_app(message_bus)
    uvicorn.run(app, host=host, port=port)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="PAS OptControl HTTP Server")
    parser.add_argument("--host", type=str, default="0.0.0.0", help="HTTP server host")
    parser.add_argument("--port", type=int, default=8000, help="HTTP server port")
    args = parser.parse_args()

    host = args.host
    port = args.port

    config = MessageBusConfig.from_env()
    mb = MessageBus(
        host=config['mq_host'],
        port=config['mq_port'],
        username=config['mq_username'],
        password=config['mq_password'],
        virtual_host=config['mq_virtual_host'],
        exchange_name=config['mq_exchange']
    )
    mb.connect()
    run_server(mb, host, port)