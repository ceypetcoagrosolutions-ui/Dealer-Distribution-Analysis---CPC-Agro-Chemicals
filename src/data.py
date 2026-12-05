from __future__ import annotations

from collections import defaultdict
from pathlib import Path
import re
import unicodedata

import numpy as np
import pandas as pd
from pyproj import Geod
from shapely.geometry import shape


DISTRICT_ALIASES = {
    "N' ELIYA": 'Nuwara Eliya',
    'NUWARAELIYA': 'Nuwara Eliya',
    'HAMBAONTHOTA': 'Hambantota',
    'HAMBANTHOTA': 'Hambantota',
    'HAMBANTOTA': 'Hambantota',
    'RATHNAPURA': 'Ratnapura',
    'RATNAPURA': 'Ratnapura',
    'VAUNIYA': 'Vavuniya',
    'VAVUNIYA': 'Vavuniya',
    'KILLINOCHCHI': 'Kilinochchi',
    'KILINOCHCHI': 'Kilinochchi',
    'BATTICALOA': 'Batticaloa',
    'MULLAITIVU': 'Mullaitivu',
    'MATHALE': 'Matale',
    'PUTHTHALAM': 'Puttalam',
}


def _key(value: object) -> str:
    value = unicodedata.normalize('NFKD', str(value or '')).encode('ascii', 'ignore').decode()
    return re.sub(r'[^A-Z0-9]', '', value.upper())


def _account(value: object) -> str | None:
    if value is None or pd.isna(value):
        return None
    if isinstance(value, (int, np.integer)):
        return str(int(value))
    if isinstance(value, (float, np.floating)) and float(value).is_integer():
        return str(int(value))
    text = str(value).strip()
    return text if text else None


def _district_lookup(district_geojson: dict) -> tuple[dict[str, str], dict[str, str]]:
    canonical: dict[str, str] = {}
    province_by_district: dict[str, str] = {}
    for feature in district_geojson['features']:
        props = feature['properties']
        district = props['district_name']
        province = props['province_name']
        canonical[_key(district)] = district
        province_by_district[district] = province
    for alias, official in DISTRICT_ALIASES.items():
        if _key(official) in canonical:
            canonical[_key(alias)] = canonical[_key(official)]
    return canonical, province_by_district


def _normalize_district(raw: object, lookup: dict[str, str]) -> str | None:
    if raw is None or pd.isna(raw) or not str(raw).strip():
        return None
    token = _key(raw)
    return lookup.get(token)


def _normalize_type(value: object) -> str:
    if value is None or pd.isna(value) or not str(value).strip():
        return 'Not recorded'
    clean = ' '.join(str(value).split()).strip().title()
    if clean.casefold() in {'consumer', 'reseller'}:
        return clean.title()
    return clean


def _load_roster(folder: Path, known_accounts: set[str]) -> tuple[dict[str, set[str]], bool, list[str]]:
    """Read account-number columns from the supplied field officer workbooks."""
    assignments: dict[str, set[str]] = defaultdict(set)
    paths = sorted(folder.glob('*.xlsx')) if folder.exists() else []
    paths = [p for p in paths if not p.name.startswith('~$')]
    errors: list[str] = []
    labels = {
        'Maliyadda': 'M.G.S.W. Maliyadda',
        'Samarakoon': 'M.C. Samarakoon',
        'Rathnayake': 'V.K. Rathnayake',
        'Thalgaspitiya': 'I.N.K. Thalgaspitiya',
    }
    for path in paths:
        try:
            xls = pd.ExcelFile(path, engine='openpyxl')
            for sheet in xls.sheet_names:
                sample = pd.read_excel(xls, sheet_name=sheet, header=None, nrows=4)
                sheet_text = ' '.join(str(x) for x in sample.to_numpy().ravel() if pd.notna(x))
                person = next((name for name in labels if name.casefold() in f'{path.name} {sheet_text}'.casefold()), None)
                if not person:
                    continue
                # Some combined officer workbooks have a separate second roster sheet.
                if 'Maliyedda' in path.name and 'Samarakoon' in sheet_text:
                    person = 'Samarakoon'
                raw = pd.read_excel(xls, sheet_name=sheet, header=None)
                header_row = None
                account_col = None
                for ridx in range(min(len(raw), 12)):
                    for cidx, value in enumerate(raw.iloc[ridx].tolist()):
                        text = str(value or '').casefold().replace(' ', '')
                        if 'acc' in text and ('no' in text or 'number' in text):
                            header_row, account_col = ridx, cidx
                            break
                    if account_col is not None:
                        break
                if account_col is None or header_row is None:
                    continue
                for value in raw.iloc[header_row + 1:, account_col].tolist():
                    acc = _account(value)
                    if acc and acc in known_accounts:
                        assignments[acc].add(labels[person])
        except Exception as exc:  # Preserve the dashboard if an optional roster file is unreadable.
            errors.append(f'{path.name}: {exc}')
    return assignments, bool(paths), errors


def load_dealers(master_path: Path, roster_folder: Path, district_geojson: dict) -> tuple[pd.DataFrame, dict]:
    """Load and de-duplicate the 2026 dealer master, preserving data quality flags."""
    raw = pd.read_excel(master_path, sheet_name='Dealer Master', header=1, engine='openpyxl')
    raw.columns = [str(c).strip() for c in raw.columns]
    required = {'Acc No', 'Dealer Name', 'Dealer Type', 'District', 'Dealer Address'}
    missing = required - set(raw.columns)
    if missing:
        raise ValueError(f'Dealer Master is missing expected columns: {", ".join(sorted(missing))}')

    district_lookup, province_by_district = _district_lookup(district_geojson)
    raw['account_id'] = raw['Acc No'].map(_account)
    raw = raw[raw['account_id'].notna()].copy()
    raw['district_clean'] = raw['District'].map(lambda x: _normalize_district(x, district_lookup))
    raw['dealer_type_clean'] = raw['Dealer Type'].map(_normalize_type)
    groups = raw.groupby('account_id', sort=False, dropna=False)
    roster, roster_available, roster_errors = _load_roster(roster_folder, set(raw['account_id']))

    dealers = []
    duplicate_accounts = 0
    conflicting_district_accounts = 0
    missing_district_accounts = 0
    type_missing_accounts = 0
    for acc, rows in groups:
        issues: list[str] = []
        if len(rows) > 1:
            duplicate_accounts += 1
            issues.append(f'{len(rows)} source rows share this account number')

        districts = sorted(set(rows['district_clean'].dropna().tolist()))
        raw_districts = sorted(set(' '.join(str(x).split()) for x in rows['District'].dropna().tolist() if str(x).strip()))
        if len(districts) == 1:
            district = districts[0]
        elif len(districts) > 1:
            district = None
            conflicting_district_accounts += 1
            issues.append('Conflicting districts across duplicate account rows')
        else:
            district = None
            missing_district_accounts += 1
            if raw_districts:
                issues.append('District name not matched to an official boundary')
            else:
                issues.append('District not recorded')

        types = sorted(set(rows['dealer_type_clean'].tolist()) - {'Not recorded'})
        if len(types) == 1:
            dealer_type = types[0]
        elif len(types) > 1:
            dealer_type = 'Conflicting source types'
            issues.append('Conflicting dealer types across duplicate account rows')
        else:
            dealer_type = 'Not recorded'
            type_missing_accounts += 1

        names = list(dict.fromkeys(' '.join(str(x).split()) for x in rows['Dealer Name'].dropna().tolist() if str(x).strip()))
        addresses = list(dict.fromkeys(' '.join(str(x).split()) for x in rows['Dealer Address'].dropna().tolist() if str(x).strip()))
        province = province_by_district.get(district) if district else None
        if len(names) > 1:
            issues.append('Multiple dealer names share this account number')
        officers = sorted(roster.get(acc, set()))
        roster_status = 'On supplied active list' if officers else ('Not on supplied active lists' if roster_available else 'Roster unavailable')
        dealers.append({
            'account_id': acc,
            'dealer_name': ' / '.join(names) if names else f'Account {acc}',
            'dealer_type': dealer_type,
            'dealer_status_source': None,
            'roster_status': roster_status,
            'field_officers': ', '.join(officers) if officers else 'Not listed',
            'district': district,
            'province': province,
            'address': ' | '.join(addresses),
            'source_rows': len(rows),
            'data_issue': '; '.join(issues),
            'is_geocoded': district is not None,
        })
    df = pd.DataFrame(dealers)
    metadata = {
        'source_rows': int(len(raw)),
        'unique_accounts': int(df['account_id'].nunique()),
        'duplicate_account_groups': duplicate_accounts,
        'conflicting_district_accounts': conflicting_district_accounts,
        'missing_or_unmatched_district_accounts': missing_district_accounts,
        'type_missing_accounts': type_missing_accounts,
        'roster_accounts': int(df['roster_status'].eq('On supplied active list').sum()),
        'roster_available': roster_available,
        'roster_errors': roster_errors,
        'source_status_populated': bool(raw.get('Dealer Status', pd.Series(dtype=object)).notna().any()),
        'source_date_populated': bool(raw.get('Dealer Registration Date', pd.Series(dtype=object)).notna().any()),
    }
    return df, metadata


def load_boundaries(boundary_folder: Path) -> tuple[dict, dict, dict[str, float]]:
    import json

    with (boundary_folder / 'districts.geojson').open(encoding='utf-8') as f:
        districts = json.load(f)
    with (boundary_folder / 'provinces.geojson').open(encoding='utf-8') as f:
        provinces = json.load(f)
    geod = Geod(ellps='WGS84')
    district_areas: dict[str, float] = {}
    for feature in districts['features']:
        geom = shape(feature['geometry'])
        area, _ = geod.geometry_area_perimeter(geom)
        district_areas[feature['properties']['district_name']] = abs(area) / 1_000_000
    province_areas: dict[str, float] = {}
    for feature in provinces['features']:
        geom = shape(feature['geometry'])
        area, _ = geod.geometry_area_perimeter(geom)
        province_areas[feature['properties']['province_name']] = abs(area) / 1_000_000
    return districts, provinces, {**{f'district::{k}': v for k, v in district_areas.items()}, **{f'province::{k}': v for k, v in province_areas.items()}}
