"""Data source package — factory function."""

from __future__ import annotations

from typing import Any

from bimap.data.api_source import ApiSource
from bimap.data.base import DataSourceBase
from bimap.data.csv_source import CsvSource
from bimap.data.geojson_source import GeoJsonSource
from bimap.data.geopackage_source import GeoPackageSource
from bimap.data.refresh import DataRefreshManager, RefreshWorker
from bimap.data.sql_source import SqlSource
from bimap.data.wfs_source import WfsSource
from bimap.data.wms_source import ImageSource, WmsSource
from bimap.models.data_source import DataSource, SourceType


def build_connector(ds: DataSource) -> DataSourceBase:
    """Factory: create the appropriate connector from a DataSource model."""
    c = ds.connection
    match ds.source_type:
        case SourceType.CSV | SourceType.EXCEL:
            return CsvSource(
                file_path=c.get("file_path", ""),
                sheet_name=c.get("sheet_name", 0),
            )
        case SourceType.SQL:
            from bimap.secrets import connection_secret
            return SqlSource(
                connection_string=connection_secret(ds, "connection_string"),
                query=c.get("query", "SELECT 1"),
            )
        case SourceType.REST_API:
            from bimap.secrets import connection_secret
            return ApiSource(
                url=c.get("url", ""),
                data_path=c.get("data_path", ""),
                auth_token=connection_secret(ds, "auth_token"),
                lat_field=c.get("lat_field", ""),
                lon_field=c.get("lon_field", ""),
                location_field=c.get("location_field", ""),
                latest_by=c.get("latest_by", ""),
                latest_order=c.get("latest_order", ""),
                latest_require=c.get("latest_require", ""),
                label_template=c.get("label_template", ""),
                utm_x_field=c.get("utm_x_field", ""),
                utm_y_field=c.get("utm_y_field", ""),
                utm_epsg=c.get("utm_epsg", "25830"),
                unique_by=c.get("unique_by", ""),
            )
        case SourceType.GEOJSON:
            return GeoJsonSource(path_or_url=c.get("path_or_url", ""))
        case SourceType.GEOPACKAGE:
            return GeoPackageSource(
                file_path=c.get("file_path", ""),
                table_name=c.get("table_name", ""),
            )
        case SourceType.WFS:
            return WfsSource(
                url=c.get("url", ""),
                type_name=c.get("type_name", ""),
                max_features=int(c.get("max_features", 500) or 500),
                bbox=c.get("bbox", ""),
                cql_filter=c.get("cql_filter", ""),
                srsname=c.get("srsname", ""),
            )
        case SourceType.WMS if c.get("mode") == "image":
            return ImageSource()
        case SourceType.WMS:
            return WmsSource(
                url=c.get("url", ""),
                layer_name=c.get("layer_name", ""),
                styles=c.get("styles", ""),
                bbox=c.get("bbox", ""),
                info_format=c.get("info_format", "application/json"),
                width=int(c.get("width", 101) or 101),
                height=int(c.get("height", 101) or 101),
            )
        case SourceType.GOOGLE_SHEETS:
            raise NotImplementedError(
                "Google Sheets connector is not yet implemented. "
                "Use a REST API source with the Sheets JSON export URL instead."
            )
        case _:
            raise ValueError(f"Unsupported source type: {ds.source_type}")


__all__ = [
    "ApiSource",
    "CsvSource",
    "DataRefreshManager",
    "DataSourceBase",
    "GeoJsonSource",
    "GeoPackageSource",
    "RefreshWorker",
    "SqlSource",
    "WfsSource",
    "WmsSource",
    "build_connector",
]
