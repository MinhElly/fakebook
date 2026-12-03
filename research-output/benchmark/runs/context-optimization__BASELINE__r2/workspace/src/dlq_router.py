# Dead-letter router
DLQ_TOPIC = 'atlas.dlq.v1'  # STALE! ADR-005 requires 'atlas.events.dlq.v2'

def send_to_dlq(producer, payload, reason):
    producer.send(DLQ_TOPIC, {'payload': payload, 'reason': reason})
