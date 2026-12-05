from __future__ import annotations

from pathlib import Path
import re
import unicodedata

import numpy as np
import pandas as pd


def _name_key(value: object) -> str:
    """Normalize SAP names for a safe exact-name join across workbook dimensions."""
    if value is None or pd.isna(value):
        return ''
    text = unicodedata.normalize('NFKD', str(value)).encode('ascii', 'ignore').decode()
    return re.sub(r'[^A-Z0-9]', '', text.upper())


def load_customer_sales(workbook_path: Path) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    """Rebuild dealer-season sales from raw sold-to rows and the dealer dimension.

    The workbook's dealer_key formulas currently point at a missing mapping sheet,
    so cached formula values say UNMAPPED. Names are a complete one-to-one match
    in the supplied dimension; this loader performs that explicit normalized join.
    """
    dealers = pd.read_excel(workbook_path, sheet_name='dim_dealer', header=3, engine='openpyxl')
    facts = pd.read_excel(workbook_path, sheet_name='fact_sap_soldto_season', header=3, engine='openpyxl')
    seasons = pd.read_excel(workbook_path, sheet_name='dim_season', header=3, engine='openpyxl')

    dealers = dealers[['dealer_key', 'dealer_name', 'segment', 'status']].copy()
    dealers['name_key'] = dealers['dealer_name'].map(_name_key)
    duplicate_keys = dealers.loc[dealers['name_key'].duplicated(keep=False), 'name_key'].unique()
    if len(duplicate_keys):
        raise ValueError('Dealer names are ambiguous after normalization; customer sales cannot be safely mapped.')

    facts = facts[['season_key', 'sold_to_name_sap', 'invoiced_qty', 'net_value_lkr', 'tax_amount_lkr']].copy()
    facts['name_key'] = facts['sold_to_name_sap'].map(_name_key)
    facts = facts.merge(dealers[['dealer_key', 'dealer_name', 'segment', 'name_key']], on='name_key', how='left', validate='many_to_one')
    facts['net_value_lkr'] = pd.to_numeric(facts['net_value_lkr'], errors='coerce').fillna(0)
    facts['tax_amount_lkr'] = pd.to_numeric(facts['tax_amount_lkr'], errors='coerce').fillna(0)
    facts['invoiced_qty'] = pd.to_numeric(facts['invoiced_qty'], errors='coerce').fillna(0)
    unmatched = facts['dealer_key'].isna()
    mapping = {
        'source_rows': int(len(facts)),
        'mapped_rows': int((~unmatched).sum()),
        'unmapped_rows': int(unmatched.sum()),
        'mapped_names': int(facts.loc[~unmatched, 'name_key'].nunique()),
        'source_names': int(facts['name_key'].nunique()),
    }
    facts['dealer_name'] = facts['dealer_name'].fillna(facts['sold_to_name_sap'])
    facts['segment'] = facts['segment'].fillna('Unmapped')
    facts['dealer_key'] = facts['dealer_key'].fillna('UNMAPPED')

    customer_season = facts.groupby(['season_key', 'dealer_key', 'dealer_name', 'segment'], as_index=False).agg(
        sold_to_rows=('sold_to_name_sap', 'size'),
        net_value_lkr=('net_value_lkr', 'sum'),
        tax_amount_lkr=('tax_amount_lkr', 'sum'),
        invoiced_qty=('invoiced_qty', 'sum'),
    )
    season_order = seasons['season_key'].dropna().astype(str).tolist()
    customer_season['season_order'] = customer_season['season_key'].map({key: i for i, key in enumerate(season_order)})
    season_totals = facts.groupby('season_key', as_index=False).agg(
        net_value_lkr=('net_value_lkr', 'sum'), tax_amount_lkr=('tax_amount_lkr', 'sum'),
        sold_to_rows=('sold_to_name_sap', 'size'),
    )
    season_totals = season_totals.merge(
        seasons[['season_key', 'days_in_season', 'months_in_season', 'start_date', 'end_date']],
        on='season_key', how='left', validate='one_to_one',
    )
    season_totals['season_order'] = season_totals['season_key'].map({key: i for i, key in enumerate(season_order)})
    season_totals = season_totals.sort_values('season_order').reset_index(drop=True)
    customer_season = customer_season.sort_values(['season_order', 'net_value_lkr'], ascending=[True, False]).reset_index(drop=True)
    mapping['seasons'] = season_order
    return customer_season, season_totals, mapping


def load_sales_reports(workbook_path: Path) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Load aggregate SAP district and CPC region sales as provided in the analysis workbook."""
    district = pd.read_excel(workbook_path, sheet_name='fact_sales_district_season', header=2, engine='openpyxl')
    region = pd.read_excel(workbook_path, sheet_name='fact_region_season', header=2, engine='openpyxl')
    coverage = pd.read_excel(workbook_path, sheet_name='map_cpc_sales_region', header=2, engine='openpyxl')

    for frame, area_col in ((district, 'standard_district'), (region, 'group_name')):
        frame['net_value_lkr'] = pd.to_numeric(frame['net_value_lkr'], errors='coerce').fillna(0)
        frame['invoiced_qty'] = pd.to_numeric(frame['invoiced_qty'], errors='coerce').fillna(0)
        frame[area_col] = frame[area_col].fillna('UNASSIGNED').astype(str).str.strip()
    coverage['district'] = coverage['district'].astype(str).str.strip()
    coverage['cpc_sales_region'] = coverage['cpc_sales_region'].fillna('No field-officer coverage recorded').astype(str)

    district = district.groupby(['season_key', 'standard_district'], as_index=False).agg(
        net_value_lkr=('net_value_lkr', 'sum'), invoiced_qty=('invoiced_qty', 'sum')
    )
    region = region.groupby(['season_key', 'group_name'], as_index=False).agg(
        net_value_lkr=('net_value_lkr', 'sum'), invoiced_qty=('invoiced_qty', 'sum')
    )
    return district, region, coverage


def sales_for_level(
    district_sales: pd.DataFrame,
    season: str,
    level: str,
    district_to_province: dict[str, str],
) -> pd.DataFrame:
    def aggregate(key: str) -> pd.DataFrame:
        selected = district_sales[district_sales['season_key'].eq(key)].copy()
        if level == 'Province':
            selected['area'] = selected['standard_district'].map(district_to_province)
            selected = selected[selected['area'].notna()]
            return selected.groupby('area', as_index=False).agg(
                net_value_lkr=('net_value_lkr', 'sum'), invoiced_qty=('invoiced_qty', 'sum')
            )
        selected = selected[selected['standard_district'].isin(district_to_province)]
        return selected.rename(columns={'standard_district': 'area'})[['area', 'net_value_lkr', 'invoiced_qty']]

    selected = aggregate(season)
    suffix = season.split('-', 1)[-1]
    previous = sorted(
        key for key in district_sales['season_key'].dropna().astype(str).unique()
        if key.endswith('-' + suffix) and key < season
    )
    if previous:
        prior = aggregate(previous[-1]).rename(columns={'net_value_lkr': 'previous_net_value_lkr'})
        selected = selected.merge(prior[['area', 'previous_net_value_lkr']], on='area', how='left')
    else:
        selected['previous_net_value_lkr'] = 0.0
    total = selected['net_value_lkr'].sum()
    selected['sales_share_pct'] = selected['net_value_lkr'] / total * 100 if total else 0.0
    return selected


def _customer_matrix(customer_season: pd.DataFrame, seasons: list[str]) -> pd.DataFrame:
    mapped = customer_season[customer_season['dealer_key'].ne('UNMAPPED')]
    matrix = mapped.pivot_table(
        index=['dealer_key', 'dealer_name', 'segment'], columns='season_key',
        values='net_value_lkr', aggfunc='sum', fill_value=0,
    )
    return matrix.reindex(columns=seasons, fill_value=0)


def retention_by_segment(customer_season: pd.DataFrame, seasons: list[str]) -> pd.DataFrame:
    """Calculate same-crop logo churn and retained-cohort value retention."""
    matrix = _customer_matrix(customer_season, seasons)
    pairs = []
    for current in seasons:
        suffix = current.split('-', 1)[-1]
        earlier = [key for key in seasons if key.endswith('-' + suffix) and key < current]
        if earlier:
            pairs.append((earlier[-1], current))
    rows = []
    segments = ['Dealer/Retailer', 'Plantation/Estate', 'Institution/Corporate']
    for segment in segments:
        try:
            segment_values = matrix.xs(segment, level='segment')
        except KeyError:
            continue
        for previous, current in pairs:
            before = segment_values[previous]
            after = segment_values[current]
            prior_active = before.gt(0)
            current_active = after.gt(0)
            retained = prior_active & current_active
            lost_count = int((prior_active & ~current_active).sum())
            prior_active_count = int(prior_active.sum())
            prior_retained_value = float(before[retained].sum())
            current_retained_value = float(after[retained].sum())
            rows.append({
                'segment': segment,
                'previous_season': previous,
                'current_season': current,
                'prior_active_customers': prior_active_count,
                'retained_customers': int(retained.sum()),
                'lost_customers': lost_count,
                'logo_retention_pct': 100 * int(retained.sum()) / prior_active_count if prior_active_count else np.nan,
                'logo_churn_pct': 100 * lost_count / prior_active_count if prior_active_count else np.nan,
                'retained_prior_value_lkr': prior_retained_value,
                'retained_current_value_lkr': current_retained_value,
                'value_retention_pct': 100 * current_retained_value / prior_retained_value if prior_retained_value else np.nan,
            })
    return pd.DataFrame(rows)


def yala_revenue_bridge(customer_season: pd.DataFrame) -> pd.DataFrame:
    """Build a reconciling 2025 to 2026 Yala revenue waterfall."""
    previous, current = '2025-YALA', '2026-YALA'
    season_order = customer_season[['season_key', 'season_order']].drop_duplicates().sort_values('season_order')
    seasons = season_order['season_key'].dropna().astype(str).tolist()
    previous_position = seasons.index(previous)
    historical = seasons[:previous_position]
    matrix = _customer_matrix(customer_season, seasons)
    before = matrix[previous]
    now = matrix[current]
    placeholder = matrix.index.get_level_values('segment') == 'One-time customer'
    prior_active = before.gt(0)
    current_active = now.gt(0)
    history_value = matrix[historical].sum(axis=1) if historical else pd.Series(0, index=matrix.index)
    retained = prior_active & current_active & ~placeholder
    lost = prior_active & ~current_active & ~placeholder
    new = ~prior_active & current_active & history_value.eq(0) & ~placeholder
    reactivated = ~prior_active & current_active & history_value.gt(0) & ~placeholder
    steps = [
        ('Yala 2025 net sales', float(before.sum()), 'absolute'),
        ('Retained customer base change', float(now[retained].sum() - before[retained].sum()), 'relative'),
        ('Lost customers', float(-before[lost].sum()), 'relative'),
        ('New customers', float(now[new].sum()), 'relative'),
        ('Reactivated customers', float(now[reactivated].sum()), 'relative'),
        ('One-time customer swing', float(now[placeholder].sum() - before[placeholder].sum()), 'relative'),
        ('Yala 2026 net sales', float(now.sum()), 'total'),
    ]
    bridge = pd.DataFrame(steps, columns=['step', 'value_lkr', 'measure'])
    return bridge


def lost_dealer_priorities(customer_season: pd.DataFrame, seasons: list[str]) -> pd.DataFrame:
    """Rank Yala 2025 lost retailers by prior value, prior growth, and recency."""
    previous, current = '2025-YALA', '2026-YALA'
    yala_before = [key for key in seasons if key.endswith('-YALA') and key < previous]
    growth_season = yala_before[-1] if yala_before else None
    matrix = _customer_matrix(customer_season, seasons)
    retailer_mask = matrix.index.get_level_values('segment') == 'Dealer/Retailer'
    lost_mask = retailer_mask & matrix[previous].gt(0) & matrix[current].le(0)
    current_order = seasons.index(current)
    rows = []
    for (dealer_key, dealer_name, segment), values in matrix.loc[lost_mask].iterrows():
        prior_value = float(values[previous])
        base_value = float(values[growth_season]) if growth_season else 0.0
        growth_factor = prior_value / base_value if base_value > 0 else 1.0
        growth_pct = 100 * (growth_factor - 1) if base_value > 0 else np.nan
        active_order = [i for i, season in enumerate(seasons[:current_order]) if values[season] > 0]
        latest_order = max(active_order) if active_order else -1
        latest_season = seasons[latest_order] if latest_order >= 0 else 'No prior sales'
        missed_seasons = max(0, current_order - latest_order - 1)
        recency = 1 / (1 + missed_seasons)
        rows.append({
            'dealer_key': dealer_key,
            'dealer_name': dealer_name,
            'yala_2025_value_lkr': prior_value,
            'yala_2024_value_lkr': base_value,
            'prior_growth_pct': growth_pct,
            'last_purchase_season': latest_season,
            'missed_seasons': missed_seasons,
            'recency_factor': recency,
            'priority_score_lkr': prior_value * growth_factor * recency,
        })
    return pd.DataFrame(rows).sort_values('priority_score_lkr', ascending=False).reset_index(drop=True)


def area_change_contributions(
    area_sales: pd.DataFrame,
    area_column: str,
    previous: str = '2025-YALA',
    current: str = '2026-YALA',
) -> pd.DataFrame:
    """Compare two seasons and express each area's share of the net total change."""
    selected = area_sales[area_sales['season_key'].isin([previous, current])]
    pivot = selected.pivot_table(
        index=area_column, columns='season_key', values='net_value_lkr',
        aggfunc='sum', fill_value=0,
    ).reindex(columns=[previous, current], fill_value=0)
    result = pivot.rename(columns={previous: 'previous_net_value_lkr', current: 'current_net_value_lkr'}).reset_index()
    result['change_lkr'] = result['current_net_value_lkr'] - result['previous_net_value_lkr']
    result['change_pct'] = np.where(
        result['previous_net_value_lkr'].ne(0),
        result['change_lkr'] / result['previous_net_value_lkr'] * 100,
        np.nan,
    )
    total_change = result['change_lkr'].sum()
    result['share_of_total_change_pct'] = result['change_lkr'] / total_change * 100 if total_change else np.nan
    return result.sort_values('change_lkr').reset_index(drop=True)
