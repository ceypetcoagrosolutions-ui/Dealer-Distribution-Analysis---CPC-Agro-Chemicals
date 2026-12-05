from __future__ import annotations

from copy import deepcopy

import folium
from branca.colormap import LinearColormap
from folium.plugins import Fullscreen, HeatMap, MousePosition
import numpy as np
import pandas as pd
from shapely.geometry import Point, shape

from .analytics import area_metrics


PALETTE = ['#102A43', '#146C78', '#2AA198', '#92D050', '#F4C95D', '#F08045']


def _features_with_metrics(
    geojson: dict,
    metrics: pd.DataFrame,
    key: str,
    label: str,
    metric: str,
    selected: str,
    sales_metrics: pd.DataFrame | None = None,
    district_regions: dict[str, str] | None = None,
) -> dict:
    result = deepcopy(geojson)
    lookup = metrics.set_index('area').to_dict('index') if not metrics.empty else {}
    sales_lookup = sales_metrics.set_index('area').to_dict('index') if sales_metrics is not None and not sales_metrics.empty else {}
    district_regions = district_regions or {}
    if metric in {'sales_net_lkr', 'sales_share_pct'}:
        sales_column = 'net_value_lkr' if metric == 'sales_net_lkr' else 'sales_share_pct'
        values = [float(row.get(sales_column, 0.0) or 0.0) for row in sales_lookup.values()]
    else:
        values = metrics[metric].astype(float).tolist() if metric in metrics else [0.0]
    vmax = max(values) if values else 0.0
    color_map = LinearColormap(PALETTE, vmin=0, vmax=vmax if vmax > 0 else 1)
    color_map.caption = {
        'dealers': 'Number of dealer accounts',
        'share_pct': 'Share of selected dealers (%)',
        'density_per_1000_km2': 'Dealers per 1,000 km2',
        'on_active_list': 'Dealers on field-officer lists',
        'sales_net_lkr': 'Reported sales before tax (LKR)',
        'sales_share_pct': 'Share of matched-area sales (%)',
    }[metric]
    for feature in result['features']:
        props = feature['properties']
        area = props[label]
        row = lookup.get(area, {})
        props['dealer_count'] = int(row.get('dealers', 0))
        props['share_pct'] = float(row.get('share_pct', 0.0))
        props['density'] = float(row.get('density_per_1000_km2', 0.0) or 0.0)
        props['active_list'] = int(row.get('on_active_list', 0))
        props['not_on_list'] = int(row.get('not_on_list', 0))
        props['types'] = int(row.get('types', 0))
        props['rank'] = int(row.get('rank', len(metrics) + 1))
        sales_row = sales_lookup.get(area, {})
        props['sales_status'] = 'Sales row matched' if area in sales_lookup else 'No matching sales row'
        props['sales_net_lkr'] = float(sales_row.get('net_value_lkr', 0.0) or 0.0)
        props['sales_quantity'] = float(sales_row.get('invoiced_qty', 0.0) or 0.0)
        props['sales_share_pct'] = float(sales_row.get('sales_share_pct', 0.0) or 0.0)
        props['sales_reported'] = area in sales_lookup
        if key == 'district':
            props['cpc_territory'] = district_regions.get(area, 'No field-officer coverage recorded')
        sales_column = 'net_value_lkr' if metric == 'sales_net_lkr' else metric
        metric_value = sales_row.get(sales_column, 0.0) if metric in {'sales_net_lkr', 'sales_share_pct'} else row.get(metric, 0.0)
        props['map_color'] = color_map(float(metric_value or 0.0))
        props['is_selected'] = area == selected
    return result, color_map


def build_map(
    level: str,
    metric_label: str,
    dealers: pd.DataFrame,
    district_geojson: dict,
    province_geojson: dict,
    areas_km2: dict[str, float],
    province_selected: str,
    district_selected: str,
    show_heat: bool = False,
    sales_metrics: pd.DataFrame | None = None,
    district_regions: dict[str, str] | None = None,
    sales_season: str | None = None,
) -> folium.Map:
    key = 'district' if level == 'District' else 'province'
    label = 'district_name' if level == 'District' else 'province_name'
    geojson = district_geojson if level == 'District' else province_geojson
    metric = {
        'Dealer count': 'dealers',
        'Share of selected dealers': 'share_pct',
        'Dealers per 1,000 km2': 'density_per_1000_km2',
        'Dealers on field-officer lists': 'on_active_list',
        'Reported sales (LKR millions)': 'sales_net_lkr',
        'Share of matched-area sales': 'sales_share_pct',
    }[metric_label]
    metrics = area_metrics(dealers, district_geojson, province_geojson, areas_km2, level)
    selected = district_selected if level == 'District' and district_selected != 'All districts' else (
        province_selected if level == 'Province' and province_selected != 'All provinces' else ''
    )
    mapped, color_map = _features_with_metrics(
        geojson, metrics, key, label, metric, selected, sales_metrics, district_regions
    )

    m = folium.Map(
        location=[7.88, 80.72],
        zoom_start=7,
        tiles='OpenStreetMap',
        control_scale=True,
        prefer_canvas=True,
        zoom_control=True,
    )
    Fullscreen(position='topright', title='Expand map', title_cancel='Exit full screen').add_to(m)
    MousePosition(position='bottomleft', separator=' | ', prefix='Lat/Lon').add_to(m)

    if level == 'Province':
        tooltip_fields = ['province_name', 'dealer_count', 'share_pct', 'density', 'active_list', 'sales_status', 'sales_net_lkr', 'sales_share_pct', 'sales_quantity', 'rank']
        aliases = ['Province', 'Dealers', 'Share of selected dealers (%)', 'Dealers per 1,000 km2', 'Dealers on field-officer lists', 'Sales data', f'Sales before tax {sales_season or ""} (LKR)', 'Share of matched-area sales (%)', 'Quantity listed by SAP (units may differ)', 'Position by dealer count']

        label_key = 'province_name'
    else:
        tooltip_fields = ['district_name', 'province_name', 'cpc_territory', 'dealer_count', 'share_pct', 'density', 'active_list', 'sales_status', 'sales_net_lkr', 'sales_share_pct', 'sales_quantity', 'rank']
        aliases = ['DISTRICT', 'Province', 'Field-officer area coverage', 'Dealers', 'Share of selected dealers (%)', 'Dealers per 1,000 km2', 'Dealers on field-officer lists', 'Sales data', f'Sales before tax {sales_season or ""} (LKR)', 'Share of matched-area sales (%)', 'Quantity listed by SAP (units may differ)', 'Position by dealer count']
        label_key = 'district_name'

    def style(feature: dict) -> dict:
        chosen = feature['properties'].get('is_selected', False)
        return {
            'fillColor': '#FFC857' if chosen else feature['properties']['map_color'],
            'color': '#F6F8FC' if chosen else '#27445B',
            'weight': 3.0 if chosen else (1.4 if level == 'Province' else 0.75),
            'fillOpacity': 0.88 if chosen else 0.78,
        }

    folium.GeoJson(
        mapped,
        style_function=style,
        highlight_function=lambda _: {'weight': 3.1, 'color': '#FFC857', 'fillOpacity': 0.9},
        tooltip=folium.GeoJsonTooltip(
            fields=tooltip_fields,
            aliases=aliases,
            labels=True,
            localize=True,
            sticky=True,
            class_name='dealer-map-tooltip',
            style=('background-color: #062C3C; color: #F4FAFC; border: 1px solid #42D3BD; border-radius: 9px; padding: 10px 12px; font-size: 13px; font-weight: 600; box-shadow: 0 5px 18px rgba(0,0,0,.32);'),
        ),
        name=f'{level} choropleth',
    ).add_to(m)

    # Draw boundary lines above fills so the provincial and district hierarchy stays visible.
    if level == 'Province':
        folium.GeoJson(
            district_geojson,
            name='District boundaries',
            style_function=lambda _: {'fillColor': 'transparent', 'color': '#6F8796', 'weight': 0.6, 'fillOpacity': 0.0},
            interactive=False,
            control=False,
        ).add_to(m)
    else:
        folium.GeoJson(
            province_geojson,
            name='Province boundaries',
            style_function=lambda _: {'fillColor': 'transparent', 'color': '#0D2238', 'weight': 2.5, 'fillOpacity': 0.0},
            interactive=False,
            control=False,
        ).add_to(m)

    # Recenter on the selected boundary after a map click or sidebar selection.
    selected_feature = None
    if level == 'District' and district_selected != 'All districts':
        selected_feature = next(
            (feature for feature in district_geojson['features']
             if feature['properties']['district_name'] == district_selected),
            None,
        )
    elif province_selected != 'All provinces':
        selected_feature = next(
            (feature for feature in province_geojson['features']
             if feature['properties']['province_name'] == province_selected),
            None,
        )
    if selected_feature:
        min_lon, min_lat, max_lon, max_lat = shape(selected_feature['geometry']).bounds
        m.fit_bounds([[min_lat, min_lon], [max_lat, max_lon]], padding=(24, 24), max_zoom=10)

    if show_heat:
        heat = []
        district_metrics = metrics if level == 'District' else area_metrics(
            dealers, district_geojson, province_geojson, areas_km2, 'District'
        )
        for feature in district_geojson['features']:
            district = feature['properties']['district_name']
            count = int(district_metrics.loc[district_metrics['area'].eq(district), 'dealers'].sum())
            if count <= 0:
                continue
            point = shape(feature['geometry']).representative_point()
            heat.append([point.y, point.x, count])
        if heat:
            HeatMap(heat, name='Dealer density heat layer', radius=28, blur=22, min_opacity=0.16, max_zoom=9).add_to(m)

    folium.LayerControl(collapsed=True, position='topright').add_to(m)
    return m


def area_at_click(lat: float, lon: float, level: str, district_geojson: dict, province_geojson: dict) -> tuple[str | None, str | None]:
    point = Point(lon, lat)
    if level == 'Province':
        for feature in province_geojson['features']:
            if shape(feature['geometry']).covers(point):
                return feature['properties']['province_name'], None
        return None, None
    for feature in district_geojson['features']:
        if shape(feature['geometry']).covers(point):
            return feature['properties']['province_name'], feature['properties']['district_name']
    return None, None
