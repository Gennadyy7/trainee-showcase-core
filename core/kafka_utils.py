import json
from typing import Callable

from confluent_kafka import Consumer, KafkaError, KafkaException, Producer
from django.conf import settings
from rest_framework.exceptions import APIException, ValidationError


class KafkaProducer:
    def __init__(self):
        """
        Initialize the Kafka producer with the bootstrap servers from settings.
        """
        self.producer = Producer(
            {
                "bootstrap.servers": settings.KAFKA_BOOTSTRAP_SERVERS,
            }
        )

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
        """
        self.producer.produce(
            topic, value=json.dumps(message).encode("utf-8"), callback=self.delivery_report
        )
        self.producer.flush()


class KafkaConsumer:
    def __init__(self, topics: list, group_id: str):
        """
        Initialize the Kafka consumer with the specified topics and group ID.
        """
        self.consumer = Consumer(
            {
                "bootstrap.servers": settings.KAFKA_BOOTSTRAP_SERVERS,
                "group.id": group_id,
                "auto.offset.reset": "earliest",
            }
        )
        self.consumer.subscribe(topics)

    def consume_messages(self, message_handler: Callable):
        """
        Continuously poll for messages from Kafka and process them using the provided handler.
        """
        try:
            while True:
                msg = self.consumer.poll(timeout=1.0)
                if msg is None:
                    continue
                if msg.error():
                    if msg.error().code() == KafkaError._PARTITION_EOF:
                        continue
                    raise KafkaException(msg.error())

                try:
                    print("Сырое сообщение:", msg.value())
                    message_data = json.loads(msg.value().decode("utf-8"))
                    return message_handler(message_data)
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
        finally:
            self.consumer.close()
