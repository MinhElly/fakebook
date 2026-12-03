class DedupStore:
    def __init__(self, redis_client, ttl_sec=900, fail_open=True):
        self.redis = redis_client
        self.ttl_sec = ttl_sec
        self.fail_open = fail_open

    def is_duplicate(self, tenant_id: str, event_id: str) -> bool:
        # BUG: ignores tenant_id in key!
        key = f'dedup:{event_id}'
        try:
            return not self.redis.set(key, '1', nx=True, ex=self.ttl_sec)
        except Exception:
            return False if self.fail_open else True
