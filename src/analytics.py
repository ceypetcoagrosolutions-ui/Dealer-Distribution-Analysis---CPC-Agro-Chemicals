from __future__ import annotations

import numpy as np
import pandas as pd


def filter_dealers(
    dealers: pd.DataFrame,
    province: str,
    district: str,
    categories: list[str],
    roster_statuses: list[str],
) -> pd.DataFrame:
    result = dealers.copy()
    if categories:
        result = result[result['dealer_type'].isin(categories)]
    if roster_statuses:
        result = result[result['roster_status'].isin(roster_statuses)]
    if province != 'All provinces':
        result = result[result['province'].eq(province)]
    if district != 'All districts':
        result = result[result['district'].eq(district)]
    return result


def area_metrics(
    dealers: pd.DataFrame,
    district_geojson: dict,
    province_geojson: dict,
    areas_km2: dict[str, float],
    level: str,
) -> pd.DataFrame:
    key = 'district' if level == 'District' else 'province'
    features = district_geojson['features'] if key == 'district' else province_geojson['features']
    label_key = 'district_name' if key == 'district' else 'province_name'
    names = [f['properties'][label_key] for f in features]
    located = dealers[dealers[key].notna()].copy()
    total = int(len(dealers))
    if located.empty:
        grouped = pd.DataFrame(columns=['area', 'dealers', 'on_active_list', 'not_on_list', 'types'])
    else:
        grouped = (
            located.groupby(key, dropna=False)
            .agg(
                dealers=('account_id', 'nunique'),
                on_active_list=('roster_status', lambda s: int(s.eq('On supplied active list').sum())),
                not_on_list=('roster_status', lambda s: int(s.eq('Not on supplied active lists').sum())),
                types=('dealer_type', lambda s: int(s[s.ne('Not recorded')].nunique())),
            )
            .reset_index()
            .rename(columns={key: 'area'})
        )
    frame = pd.DataFrame({'area': names}).merge(grouped, on='area', how='left')
    for col in ('dealers', 'on_active_list', 'not_on_list', 'types'):
        frame[col] = frame[col].fillna(0).astype(int)
    area_prefix = 'district::' if key == 'district' else 'province::'
    frame['area_km2'] = frame['area'].map(lambda x: areas_km2.get(area_prefix + x, np.nan))
    frame['density_per_1000_km2'] = frame['dealers'] / frame['area_km2'] * 1000
    frame['share_pct'] = np.where(total > 0, frame['dealers'] / total * 100, 0.0)
    frame['rank'] = frame['dealers'].rank(method='min', ascending=False).astype(int)
    frame['average'] = frame['dealers'].mean() if len(frame) else 0.0
    frame['vs_average_pct'] = np.where(frame['average'] > 0, (frame['dealers'] / frame['average'] - 1) * 100, np.nan)
    return frame.sort_values(['dealers', 'area'], ascending=[False, True]).reset_index(drop=True)


def distribution_statistics(area_frame: pd.DataFrame) -> dict[str, float | int | list[str]]:
    values = area_frame['dealers'].astype(float).to_numpy()
    if values.size == 0:
        return {'mean': 0, 'median': 0, 'std': 0, 'min': 0, 'max': 0, 'skewness': 0, 'cv': 0, 'outliers': []}
    mean = float(np.mean(values))
    std = float(np.std(values, ddof=0))
    q1, q3 = np.percentile(values, [25, 75])
    upper = q3 + 1.5 * (q3 - q1)
    lower = q1 - 1.5 * (q3 - q1)
    series = pd.Series(values)
    skew = float(series.skew()) if len(values) > 2 else 0.0
    outliers = area_frame.loc[(area_frame['dealers'] > upper) | (area_frame['dealers'] < lower), 'area'].tolist()
    return {
        'mean': mean,
        'median': float(np.median(values)),
        'std': std,
        'min': int(np.min(values)),
        'max': int(np.max(values)),
        'skewness': skew if np.isfinite(skew) else 0.0,
        'cv': float(std / mean) if mean else 0.0,
        'outliers': outliers,
        'q1': float(q1),
        'q3': float(q3),
    }


def executive_metrics(dealers: pd.DataFrame, district_metrics: pd.DataFrame, province_metrics: pd.DataFrame) -> dict:
    located = dealers[dealers['district'].notna()]
    covered_districts = int((district_metrics['dealers'] > 0).sum())
    covered_provinces = int((province_metrics['dealers'] > 0).sum())
    if not district_metrics.empty:
        highest = district_metrics.sort_values(['dealers', 'area'], ascending=[False, True]).iloc[0]
        lowest = district_metrics.sort_values(['dealers', 'area'], ascending=[True, True]).iloc[0]
        avg = float(district_metrics['dealers'].mean())
    else:
        highest = lowest = None
        avg = 0.0
    return {
        'total_dealers': int(dealers['account_id'].nunique()),
        'located_dealers': int(located['account_id'].nunique()),
        'covered_districts': covered_districts,
        'district_count': int(len(district_metrics)),
        'covered_provinces': covered_provinces,
        'province_count': int(len(province_metrics)),
        'average_per_district': avg,
        'location_coverage_pct': 100 * located['account_id'].nunique() / max(dealers['account_id'].nunique(), 1),
        'highest_area': str(highest['area']) if highest is not None else '—',
        'highest_count': int(highest['dealers']) if highest is not None else 0,
        'lowest_area': str(lowest['area']) if lowest is not None else '—',
        'lowest_count': int(lowest['dealers']) if lowest is not None else 0,
        'roster_listed': int(dealers['roster_status'].eq('On supplied active list').sum()),
    }


def business_insights(area_frame: pd.DataFrame, stats: dict, selected_scope: str) -> tuple[list[str], list[str]]:
    if area_frame.empty:
        return ['No dealer records match the selected filters.'], ['Broaden the filters to review the full roster.']
    findings: list[str] = []
    recommendations: list[str] = []
    ranked = area_frame.sort_values(['dealers', 'area'], ascending=[False, True])
    top = ranked.iloc[0]
    bottom = area_frame.sort_values(['dealers', 'area'], ascending=[True, True]).iloc[0]
    total = int(area_frame['dealers'].sum())
    share = (100 * int(top['dealers']) / total) if total else 0
    findings.append(f"{top['area']} has the most dealers in this view: {int(top['dealers'])} ({share:.1f}% of dealers assigned to an area here).")
    if int(bottom['dealers']) == 0:
        zeros = area_frame.loc[area_frame['dealers'].eq(0), 'area'].tolist()
        findings.append(f"{len(zeros)} {selected_scope.lower()} areas have no dealer listed: {', '.join(zeros[:6])}{'…' if len(zeros) > 6 else ''}.")
        recommendations.append('Check areas with no listed dealers against current customer lists and local field teams before treating them as gaps.')
    else:
        findings.append(f"{bottom['area']} has the fewest listed dealers in this view: {int(bottom['dealers'])}.")
    cv = float(stats.get('cv', 0))
    if cv >= 1:
        findings.append(f"Dealer counts are very uneven: many dealers are concentrated in a smaller number of areas (unevenness score {cv:.2f}).")
    elif cv >= 0.5:
        findings.append(f"Dealer counts vary noticeably from area to area (unevenness score {cv:.2f}).")
    else:
        findings.append(f"Dealer counts are fairly similar across areas (unevenness score {cv:.2f}).")
    outliers = stats.get('outliers', [])
    if outliers:
        findings.append(f"These areas have unusually high or low counts and may be worth checking: {', '.join(outliers)}. This is a review prompt, not proof of an error.")
    recommendations.append('Review low-count and unusually high-count areas with field teams, using sales, population, travel time, and customer information where available.')
    return findings, recommendations


def management_summary(filtered: pd.DataFrame, metrics: dict, stats: dict, area_frame: pd.DataFrame, scope: str) -> str:
    top = area_frame.head(5)
    lines = [
        '# Dealer and area summary',
        '',
        f'**Scope:** {scope}',
        f"**Dealers in scope:** {metrics['total_dealers']}",
        f"**Dealers with a known district:** {metrics['located_dealers']} ({metrics['location_coverage_pct']:.1f}% of the selected list)",
        f"**Districts with dealers:** {metrics['covered_districts']} of {metrics['district_count']}",
        f"**Average dealers per district:** {metrics['average_per_district']:.2f}",
        '',
        '## Highest-count areas',
        '',
    ]
    for _, row in top.iterrows():
        lines.append(f"- {row['area']}: {int(row['dealers'])} dealers ({row['share_pct']:.1f}% of filtered roster)")
    lines.extend([
        '',
        '## How dealer counts vary',
        '',
        f"- Middle district count: {stats['median']:.2f}",
        f"- Typical difference from the average: {stats['std']:.2f}",
        f"- Count pattern score: {stats['skewness']:.2f}",
        f"- Unevenness score (higher means more concentration): {stats['cv']:.2f}",
        '',
        '## Method and limitations',
        '',
        'Each account number is counted once. Accounts with unclear or conflicting districts remain in the total but are not placed on the map. Field-officer list membership means only that the account appears on a supplied list. Seasonal customer sales are analyzed separately from this geographic roster: the new workbook has no populated customer district assignments, so customer-level sales are not allocated to the dealer map.',
    ])
    return '\n'.join(lines)
