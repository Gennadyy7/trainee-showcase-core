from django.conf import settings

from core.kafka_utils import KafkaManager


def get_kafka_result(message, handler, sending_topic=None, receiving_topic=None, group_id=None):
    """Helper function to handle Kafka message sending and consuming."""
    kafka_manager = KafkaManager()
    request_id = kafka_manager.send_message(
        settings.KAFKA_CORE_TO_AUTH_TOPIC if not sending_topic else sending_topic, message
    )
    result = kafka_manager.consume_messages(
        topics=[settings.KAFKA_AUTH_TO_CORE_TOPIC if not receiving_topic else receiving_topic],
        group_id="temp_group" if not group_id else group_id,
        message_handler=handler,
        expected_request_id=request_id,
    )
    return result
