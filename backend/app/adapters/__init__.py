from app.adapters.base import BaseSourceAdapter, FetchResult, NormalizedPost
from app.adapters.registry import get_adapter, list_platforms, register_adapter
# Import concrete adapters to trigger registration
from app.adapters import rss_adapter, truth_social_adapter, x_adapter  # noqa: F401

__all__ = [
    "BaseSourceAdapter",
    "FetchResult",
    "NormalizedPost",
    "get_adapter",
    "list_platforms",
    "register_adapter",
]
