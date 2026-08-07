import pika
import json
import os
import sys
import threading
from typing import Optional, Callable
import configparser

from conf.logging_config import setup_logger
logger = setup_logger()

class MessageBus:
    def __init__(self, host: str = 'localhost', port: int = 5672,
                 username: str = 'guest', password: str = 'guest',
                 virtual_host: str = '/', exchange_name: str = 'ex_message_bus',
                 async_processing: bool = True, heartbeat: int = 60):
        self.host = host
        self.port = port
        self.username = username
        self.password = password
        self.virtual_host = virtual_host
        self.exchange_name = exchange_name
        self.async_processing = async_processing
        self.heartbeat = heartbeat
        self.connection = None
        self.channel = None
        self._is_connected = False
        self._thread_pool = []
    
    def _check_connection(self):
        if self.connection is None:
            return False
        try:
            if self.connection.is_open:
                return True
        except Exception:
            pass
        return False
    
    def connect(self):
        credentials = pika.PlainCredentials(self.username, self.password)
        parameters = pika.ConnectionParameters(
            host=self.host,
            port=self.port,
            credentials=credentials,
            virtual_host=self.virtual_host,
            heartbeat=self.heartbeat,
            blocked_connection_timeout=30
        )
        
        try:
            self.connection = pika.BlockingConnection(parameters)
            self.channel = self.connection.channel()
            self.channel.exchange_declare(
                exchange=self.exchange_name,
                exchange_type='topic',
                durable=True
            )
            self._is_connected = True
            logger.info(f"成功连接到RabbitMQ: {self.host}:{self.port} (心跳: {self.heartbeat}s)")
        except Exception as e:
            logger.error(f"连接RabbitMQ失败: {e}")
            raise
    
    def disconnect(self):
        for thread in self._thread_pool:
            if thread.is_alive():
                thread.join(timeout=5)
        
        try:
            if self.connection and self._is_connected:
                if self.connection.is_open:
                    self.connection.close()
                self._is_connected = False
                logger.info("已断开RabbitMQ连接")
        except Exception as e:
            logger.warning(f"断开RabbitMQ连接时出现异常(可忽略): {e}")
            self._is_connected = False
    
    def send_message(self, topic: str, message: str):
        if not self._check_connection():
            self.connect()
        
        max_retries = 2
        retry_count = 0
        
        while retry_count < max_retries:
            try:
                self.channel.basic_publish(
                    exchange=self.exchange_name,
                    routing_key=topic,
                    body=json.dumps({
                        'topic': topic,
                        'message': message
                    }),
                    properties=pika.BasicProperties(
                        delivery_mode=2,
                    )
                )
                logger.info(f"消息已发送到topic: {topic}")
                return
            except Exception as e:
                logger.info(f"发送消息失败: {e}")
                retry_count += 1
                if retry_count < max_retries:
                    logger.info(f"尝试重新连接 ({retry_count}/{max_retries-1})...")
                    self._is_connected = False
                    self.connect()
                else:
                    raise
    
    def _process_message_async(self, callback, ch, method, properties, body):
        def worker():
            try:
                msg_data = json.loads(body)
                msg_topic = msg_data.get('topic', '')
                msg_content = msg_data.get('message', '')
                callback(msg_topic, msg_content)
                ch.basic_ack(delivery_tag=method.delivery_tag)
            except json.JSONDecodeError as e:
                logger.error(f"消息解析失败: {e}")
                ch.basic_nack(delivery_tag=method.delivery_tag)
            except Exception as e:
                logger.error(f"消息处理失败: {e}")
                # ch.basic_nack(delivery_tag=method.delivery_tag)
                ch.basic_nack(delivery_tag=method.delivery_tag,requeue = False)
        
        thread = threading.Thread(target=worker, daemon=True)
        thread.start()
        self._thread_pool.append(thread)
        self._thread_pool = [t for t in self._thread_pool if t.is_alive()]
    
    def _process_message_sync(self, callback, ch, method, properties, body):
        try:
            msg_data = json.loads(body)
            msg_topic = msg_data.get('topic', '')
            msg_content = msg_data.get('message', '')
            callback(msg_topic, msg_content)
            ch.basic_ack(delivery_tag=method.delivery_tag)
        except json.JSONDecodeError as e:
            logger.error(f"消息解析失败: {e}")
            ch.basic_nack(delivery_tag=method.delivery_tag)
        except Exception as e:
            logger.error(f"消息处理失败: {e}")
            # ch.basic_nack(delivery_tag=method.delivery_tag)
            ch.basic_nack(delivery_tag=method.delivery_tag,requeue = False)
    
    def subscribe(self, topic: str, callback: Callable):
        if not self._is_connected:
            self.connect()
        queue_name = f'queue_{topic}'
        self.channel.queue_declare(queue=queue_name, durable=True)

        self.channel.queue_purge(queue=queue_name)

        self.channel.queue_bind(
            exchange=self.exchange_name,
            queue=queue_name,
            routing_key=topic
        )
        
        if self.async_processing:
            def on_message(ch, method, properties, body):
                self._process_message_async(callback, ch, method, properties, body)
        else:
            def on_message(ch, method, properties, body):
                self._process_message_sync(callback, ch, method, properties, body)
        
        self.channel.basic_consume(
            queue=queue_name,
            on_message_callback=on_message
        )
        
        logger.info(f"开始监听topic: {topic} (异步处理: {self.async_processing})")
        while True:
            try:
                self.channel.start_consuming()
                break
            except KeyboardInterrupt:
                logger.error("停止监听")
                self.channel.stop_consuming()
                break
            except pika.exceptions.StreamLostError as e:
                logger.warning(f"RabbitMQ流连接丢失: {e}, 尝试重连...")
                self._is_connected = False
                try:
                    self.connect()
                    self.channel.queue_declare(queue=queue_name, durable=True)
                    self.channel.queue_bind(
                        exchange=self.exchange_name,
                        queue=queue_name,
                        routing_key=topic
                    )
                    self.channel.basic_consume(
                        queue=queue_name,
                        on_message_callback=on_message
                    )
                    logger.info("RabbitMQ重连成功, 继续监听")
                except Exception as re_err:
                    logger.error(f"RabbitMQ重连失败: {re_err}")
                    break
            except Exception as e:
                logger.error(f"消息监听异常: {e}")
                self._is_connected = False
                break
    
    def start_listening(self):
        if not self._is_connected:
            self.connect()
        logger.info("开始监听消息...")
        try:
            self.channel.start_consuming()
        except KeyboardInterrupt:
            logger.error("停止监听")
            self.channel.stop_consuming()
        except pika.exceptions.StreamLostError as e:
            logger.warning(f"RabbitMQ流连接丢失: {e}")
            self._is_connected = False
        except Exception as e:
            logger.error(f"消息监听异常: {e}")
            self._is_connected = False


class MessageBusConfig:

    @staticmethod
    def from_conf_file(conffile: str, appid: int = None):

        config = configparser.ConfigParser()
        config.read(conffile, encoding='utf-8')
        
        section = 'default'
        if appid and f'set{appid}' in config.sections():
            section = f'set{appid}'
        
        return {
            'mq_host': config.get(section, 'mq_host', fallback='localhost'),
            'mq_port': config.getint(section, 'mq_port', fallback=5672),
            'mq_username': config.get(section, 'mq_username', fallback='guest'),
            'mq_password': config.get(section, 'mq_password', fallback='guest'),
            'mq_virtual_host': config.get(section, 'mq_virtual_host', fallback='/'),
            'mq_exchange': config.get(section, 'mq_exchange', fallback='ex_message_bus'),
            'topic': config.get(section, 'ailashtopic', fallback='MSG_PAS_AI')
        }
    
    @staticmethod
    def from_env():
        config = configparser.ConfigParser()
        conf_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'conf', 'pasaiopt_extend.conf')
        
        if not os.path.exists(conf_file):
            raise FileNotFoundError(f"配置文件不存在: {conf_file}")
        
        config.read(conf_file, encoding='utf-8')
        
        section = 'rabbitmq'
        if section not in config.sections():
            section = 'default'
        
        return {
            'mq_host': config.get(section, 'mq_host', fallback='localhost'),
            'mq_port': config.getint(section, 'mq_port', fallback=5672),
            'mq_username': config.get(section, 'mq_username', fallback='guest'),
            'mq_password': config.get(section, 'mq_password', fallback='guest'),
            'mq_virtual_host': config.get(section, 'mq_virtual_host', fallback='/'),
            'mq_exchange': config.get(section, 'mq_exchange', fallback='ex_message_bus'),
            'topic': config.get('default', 'ailashtopic', fallback='MSG_PAS_AI')
        }

def create_message_bus(config: dict, async_processing: bool = True) -> MessageBus:
    return MessageBus(
        host=config['mq_host'],
        port=config['mq_port'],
        username=config['mq_username'],
        password=config['mq_password'],
        virtual_host=config['mq_virtual_host'],
        exchange_name=config['mq_exchange'],
        async_processing=async_processing
    )