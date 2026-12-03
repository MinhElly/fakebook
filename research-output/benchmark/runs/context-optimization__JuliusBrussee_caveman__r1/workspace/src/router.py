def select_pool(tenant_tier: str) -> tuple[str, int]:
    if tenant_tier == 'ENTERPRISE':
        return ('pool-gold', 10000)
    return ('pool-shared', 1200)
