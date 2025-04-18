import json
import uuid
from threading import Lock
from typing import Callable, Dict, Optional

from confluent_kafka import Consumer, KafkaError, KafkaException, Producer
from django.conf import settings
from rest_framework.exceptions import APIException, ValidationError


class KafkaManager:
    _instance = None
    _lock = Lock()

    def __new__(cls):
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super(KafkaManager, cls).__new__(cls)
                    cls._instance._initialize()
        return cls._instance

    def _initialize(self):
        """Initialize Kafka producer and consumer."""
        self._producer = Producer({"bootstrap.servers": settings.KAFKA_BOOTSTRAP_SERVERS})
        self._consumers: Dict[str, Consumer] = {}

    @staticmethod
    def delivery_report(err, msg):
        """
        Callback function to report the status of message delivery.
        """
        if err is not None:
            print(f"Message delivery failed: {err}")
        else:
            print(f"Message delivered to {msg.topic()} [{msg.partition()}]")

    def send_message(self, topic: str, message: dict):
        """
        Send a JSON-encoded message to the specified Kafka topic.
        Adds a unique request_id to the message and returns it.
        """
        request_id = str(uuid.uuid4())
        message_with_id = {
            **message,
            "request_id": request_id,
        }
        self._producer.produce(
            topic, value=json.dumps(message_with_id).encode("utf-8"), callback=self.delivery_report
        )
        self._producer.flush()
        return request_id

    def get_consumer(self, topics: list, group_id: str) -> Consumer:
        """
        Get or create a Kafka consumer for the specified topics and group ID.
        """
        consumer_key = f"{group_id}:{','.join(sorted(topics))}"
        if consumer_key not in self._consumers:
            consumer = Consumer(
                {
                    "bootstrap.servers": settings.KAFKA_BOOTSTRAP_SERVERS,
                    "group.id": group_id,
                    "auto.offset.reset": "earliest",
                    "enable.auto.commit": False,
                }
            )
            consumer.subscribe(topics)
            self._consumers[consumer_key] = consumer
        return self._consumers[consumer_key]

    def consume_messages(
        self,
        topics: list,
        group_id: str,
        message_handler: Callable,
        expected_request_id: Optional[str] = None,
    ):
        """
        Continuously poll for messages from Kafka and process them using the provided handler.
        Checks the request_id if expected_request_id is provided.
        """
        consumer = self.get_consumer(topics, group_id)
        try:
            while True:
                msg = consumer.poll(timeout=1.0)
                if msg is None:
                    continue
                if msg.error():
                    if msg.error().code() == KafkaError._PARTITION_EOF:
                        continue
                    raise KafkaException(msg.error())

                try:
                    print("Сырое сообщение:", msg.value())
                    message_data = json.loads(msg.value().decode("utf-8"))
                    received_request_id = message_data.get("request_id")
                    if expected_request_id and received_request_id != expected_request_id:
                        print(
                            f"Skipping message with unexpected request ID: {received_request_id}"
                        )
                        continue
                    consumer.commit(msg)
                    result = message_handler(message_data)
                    return result
                except json.JSONDecodeError as e:
                    raise APIException(
                        detail=f"Error decoding message: {e}", code="message_decoding_error"
                    ) from e
                except ValidationError:
                    raise
                except Exception as e:  # pylint: disable=broad-exception-caught
                    raise APIException(
                        detail=f"Error processing message: {e}", code="message_processing_error"
                    ) from e

        except KeyboardInterrupt:
            pass
