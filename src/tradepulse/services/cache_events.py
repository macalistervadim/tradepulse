from tradepulse.worker.tasks import invalidate_asset_cache


def schedule_asset_cache_invalidation(asset_id: int) -> None:
    """Ставит задачу инвалидации кэша в очередь Celery."""
    invalidate_asset_cache.delay(asset_id)
