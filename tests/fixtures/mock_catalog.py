"""Mock catalog + assembly backend for StageWeaver.

Re-exported from the production module `stage_weaver.core.services.mock_data`
so tests and the runtime UI share the same Mock implementation.
"""

from __future__ import annotations

from stage_weaver.core.services.mock_data import (
    AssetCatalogReader,
    MockAssetCatalogReader,
    MockAssemblyService,
)

__all__ = ["AssetCatalogReader", "MockAssetCatalogReader", "MockAssemblyService"]
