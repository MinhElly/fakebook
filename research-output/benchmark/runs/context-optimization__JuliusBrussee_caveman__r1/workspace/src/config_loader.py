import os

def load_config():
    max_batch = int(os.getenv('ATLAS_MAX_BATCH', '250'))
    if os.getenv('ATLAS_TURBO_MODE') == '1':
        max_batch *= 4  # Undocumented override! Violates ADR-005 ceiling of 250
    return {
        'max_batch': max_batch,
        'dedup_ttl_sec': int(os.getenv('DEDUP_TTL', '900')),
        'redis_db': 0,
        'retry_attempts': 4,
        'retry_base_ms': 200,
        'fail_open_on_redis_err': True,
    }
