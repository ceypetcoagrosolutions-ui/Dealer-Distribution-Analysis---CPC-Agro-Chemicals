from __future__ import annotations

from datetime import datetime
from io import BytesIO
from pathlib import Path

import numpy as np
import pandas as pd
import streamlit as st
from streamlit_folium import st_folium

from src.analytics import area_metrics, business_insights, distribution_statistics, executive_metrics, filter_dealers, management_summary
from src.charts import area_bar, category_donut, district_3d_scatter, district_distribution_histogram, figure_png, region_sales_bar, sales_trend_chart, segment_sales_bar, run_rate_index_chart, run_rate_bridge_chart, revenue_waterfall_chart, retention_rate_chart, area_change_contribution_chart
from src.data import load_boundaries, load_dealers
from src.map_view import PALETTE, area_at_click, build_map
from src.sales import area_change_contributions, load_customer_sales, load_sales_reports, lost_dealer_priorities, retention_by_segment, sales_for_level, yala_revenue_bridge

ROOT = Path(__file__).resolve().parent
MASTER_PATH = ROOT / 'Dealer_Analysis_2026_v1.xlsx'
SALES_PATH = ROOT / 'CPC_Agro_Dealer_Distribution_Analysis.xlsx'
BOUNDARY_PATH = ROOT / 'data' / 'boundaries'
ROSTER_PATH = ROOT / 'Field officers active dealer list'

st.set_page_config(page_title='Sri Lanka Dealer & Sales Overview', page_icon='📍', layout='wide', initial_sidebar_state='expanded')


def add_css(presentation: bool) -> None:
    sidebar_css = '.stSidebar{display:none!important}.block-container{max-width:1600px;padding-top:1.4rem}' if presentation else ''
    st.markdown(f"""
    <style>
      @import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=Manrope:wght@500;600;700;800&display=swap');
      :root {{ --ink:#eaf0f7; --muted:#9aadc0; --panel:#073448; --panel2:#0a3b50; --line:rgba(89,194,194,.2); --mint:#42d3bd; --gold:#f4c95d; }}
      html,body,[class*="css"] {{font-family:'DM Sans','Segoe UI',sans-serif;}}
      .stApp {{background:radial-gradient(circle at 74% 0%,rgba(13,112,126,.24),transparent 34%),linear-gradient(150deg,#04141e 0%,#062332 52%,#041923 100%);color:var(--ink);}}
      .block-container {{max-width:1680px;padding:1.35rem 2rem 3rem;}}
      .stSidebar {{background:linear-gradient(180deg,#082c3b,#061e2b);border-right:1px solid var(--line);}}
      h1,h2,h3 {{font-family:'Manrope','DM Sans',sans-serif!important;letter-spacing:-.035em;color:var(--ink)!important;}}
      h1 {{font-size:2.5rem!important;}} h2 {{font-size:1.65rem!important;}}
      p,li {{color:#c3d0dc;}}
      [data-testid="stMetric"] {{background:linear-gradient(145deg,rgba(20,39,60,.92),rgba(12,27,43,.96));border:1px solid var(--line);border-radius:16px;padding:17px 18px 14px;box-shadow:0 10px 30px rgba(0,0,0,.16);min-height:115px;}}
      [data-testid="stMetricLabel"] {{color:var(--muted)!important;font-size:.78rem!important;text-transform:uppercase;letter-spacing:.09em;}}
      [data-testid="stMetricValue"] {{color:var(--ink)!important;font-family:'Manrope',sans-serif;font-size:1.6rem!important;font-weight:800;}}
      [data-testid="stVerticalBlockBorderWrapper"] {{border-color:var(--line)!important;background:rgba(14,29,46,.68);border-radius:18px;}}
      .hero {{padding:24px 28px;border-radius:22px;border:1px solid rgba(66,211,189,.22);background:linear-gradient(115deg,rgba(5,63,83,.96),rgba(7,39,54,.88));box-shadow:0 18px 46px rgba(0,0,0,.22);margin-bottom:20px;}}
      .eyebrow,.section-kicker {{color:var(--mint);text-transform:uppercase;letter-spacing:.16em;font-size:.72rem;font-weight:700;margin-bottom:8px;}}
      .hero-title {{font-family:'Manrope',sans-serif;font-size:2.12rem;font-weight:800;letter-spacing:-.05em;color:#f6f9fc;line-height:1.12;}}
      .hero-sub {{color:#a9bacb;margin-top:10px;font-size:.98rem;}}
      .source-chip {{display:inline-block;border:1px solid rgba(150,179,205,.22);background:rgba(5,17,29,.35);color:#afc2d4;padding:6px 10px;border-radius:99px;font-size:.75rem;margin:12px 7px 0 0;}}
      .section-note {{color:var(--muted);font-size:.88rem;margin-top:-7px;}}
      .callout {{border-left:3px solid var(--mint);background:rgba(22,51,69,.46);border-radius:0 12px 12px 0;padding:12px 15px;color:#d4e0eb;margin:7px 0;}}
      .caveat {{border:1px solid rgba(244,201,93,.28);background:rgba(110,77,20,.16);color:#e8d9ad;border-radius:13px;padding:13px 15px;font-size:.88rem;}}
      .stButton>button,.stDownloadButton>button {{border-radius:10px;border:1px solid rgba(107,201,190,.35);background:linear-gradient(120deg,#143c4a,#144c56);color:#efffff;font-weight:600;}}
      .stButton>button:hover,.stDownloadButton>button:hover {{border-color:var(--mint);color:#fff;box-shadow:0 0 0 2px rgba(66,211,189,.12);}}
      div[data-baseweb="select"]>div,div[data-baseweb="input"]>div {{background:#102035;border-color:var(--line);}}
      .stTabs [data-baseweb="tab-list"] {{gap:7px;}} .stTabs [data-baseweb="tab"] {{background:rgba(20,39,60,.55);border-radius:10px 10px 0 0;color:#b8c7d5;}}
      .stTabs [aria-selected="true"] {{color:var(--mint)!important;}}
      div[role="radiogroup"] {{gap:8px;}}
      div[role="radiogroup"] label {{background:rgba(12,57,72,.72);border:1px solid rgba(66,211,189,.25);border-radius:10px;padding:5px 13px;}}
      div[role="radiogroup"] label:has(input:checked) {{background:linear-gradient(120deg,#087c79,#0b9f91);border-color:#49ddc7;}}
      [data-testid="stMetric"] {{background:linear-gradient(145deg,#07384b,#082a3c);border-color:rgba(55,194,184,.28);}}
      footer {{visibility:hidden;}}
      {sidebar_css}
      @media(max-width:900px) {{.block-container{{padding-left:1rem;padding-right:1rem}}.hero-title{{font-size:1.7rem}}}}
    </style>
    """, unsafe_allow_html=True)


@st.cache_data(show_spinner='Loading Sri Lanka boundary files…')
def cached_boundaries(folder: str):
    return load_boundaries(Path(folder))


@st.cache_data(show_spinner='Cleaning dealer master and field officer rosters…')
def cached_dealers(master_path: str, master_mtime: float, roster_folder: str, roster_signature: tuple, district_geojson: dict):
    return load_dealers(Path(master_path), Path(roster_folder), district_geojson)


@st.cache_data(show_spinner='Loading seasonal district and region sales...')
def cached_sales(path: str, modified: float):
    return load_sales_reports(Path(path))


@st.cache_data(show_spinner='Mapping SAP sold-to rows to dealer records...')
def cached_customer_sales(path: str, modified: float):
    return load_customer_sales(Path(path))


def reset_filters() -> None:
    values = {
        'filter_province':'All provinces','filter_district':'All districts','filter_types':[],'filter_roster':[],
        'map_level':'District','map_metric':'Dealer count','show_heat':False,'presentation_mode':False,
        'province_widget':'All provinces','district_widget':'All districts','types_widget':[],'roster_widget':[],
        'map_level_widget':'District','map_metric_widget':'Dealer count','heat_widget':False,'presentation_mode_widget':False,
        'sales_season':latest_sales_season,
    }
    st.session_state.update(values)


def district_province_map(district_geojson: dict) -> dict[str, str]:
    return {f['properties']['district_name']:f['properties']['province_name'] for f in district_geojson['features']}


def season_title(season_key: str) -> str:
    if season_key.endswith('-MAHA'):
        return f"Maha {season_key.removesuffix('-MAHA')}"
    if season_key.endswith('-YALA'):
        return f"Yala {season_key.removesuffix('-YALA')}"
    return season_key


def xlsx_bytes(frame: pd.DataFrame) -> bytes:
    buffer=BytesIO()
    with pd.ExcelWriter(buffer,engine='openpyxl') as writer:
        frame.to_excel(writer,index=False,sheet_name='Filtered Dealers')
    return buffer.getvalue()


def styled_section(eyebrow: str,title: str,note: str|None=None) -> None:
    st.markdown(f'<div class="section-kicker">{eyebrow}</div><h2>{title}</h2>',unsafe_allow_html=True)
    if note:
        st.markdown(f'<div class="section-note">{note}</div>',unsafe_allow_html=True)


def map_scale_html(metric_label: str, values: list[float]) -> str:
    maximum=max((float(value) for value in values if pd.notna(value)),default=0.0)
    if metric_label=='Reported sales (LKR millions)':
        low,high='LKR 0m',f'LKR {maximum/1_000_000:,.1f}m'
        caption='Reported sales before tax'
    elif metric_label=='Share of matched-area sales':
        low,high='0%',f'{maximum:.1f}%'
        caption='Share of matched-area sales'
    elif metric_label=='Share of selected dealers':
        low,high='0%',f'{maximum:.1f}%'
        caption='Share of selected dealers'
    elif metric_label=='Dealers per 1,000 km2':
        low,high='0',f'{maximum:.2f}'
        caption='Dealers per 1,000 km²'
    else:
        low,high='0',f'{maximum:,.0f}'
        caption='Dealers on field-officer lists' if metric_label=='Dealers on field-officer lists' else 'Dealer accounts'
    stops=', '.join(f'{color} {i*100/(len(PALETTE)-1):.0f}%' for i,color in enumerate(PALETTE))
    return f'''<div style="margin-top:8px;padding:10px 13px;border:1px solid rgba(89,194,194,.2);border-radius:12px;background:rgba(14,29,46,.68);">
      <div style="font-size:.78rem;color:#c3d0dc;margin-bottom:6px">Map color scale · {caption}</div>
      <div style="height:10px;border-radius:8px;background:linear-gradient(90deg,{stops})"></div>
      <div style="display:flex;justify-content:space-between;font-size:.75rem;color:#9aadc0;margin-top:4px"><span>{low}</span><span>{high}</span></div>
    </div>'''


def contribution_table(frame: pd.DataFrame, area_column: str) -> pd.DataFrame:
    view=frame[[area_column,'previous_net_value_lkr','current_net_value_lkr','change_lkr','change_pct','share_of_total_change_pct']].copy()
    view=view.rename(columns={
        area_column:'Area','previous_net_value_lkr':'Yala 2025 (LKR M)',
        'current_net_value_lkr':'Yala 2026 (LKR M)','change_lkr':'Change (LKR M)',
        'change_pct':'Change (%)','share_of_total_change_pct':'Share of net change (%)',
    })
    for column in ['Yala 2025 (LKR M)','Yala 2026 (LKR M)','Change (LKR M)']:
        view[column]=view[column]/1_000_000
    return view


if not MASTER_PATH.exists():
    st.error(f'Dealer master not found: {MASTER_PATH.name}. Place Dealer_Analysis_2026_v1.xlsx beside app.py.')
    st.stop()
if not SALES_PATH.exists():
    st.error(f'Analysis workbook not found: {SALES_PATH.name}. Place it beside app.py to show sales analysis.')
    st.stop()
if not (BOUNDARY_PATH/'districts.geojson').exists() or not (BOUNDARY_PATH/'provinces.geojson').exists():
    st.error('Boundary files are missing. Restore data/boundaries/districts.geojson and provinces.geojson.')
    st.stop()

district_geo,province_geo,area_km2=cached_boundaries(str(BOUNDARY_PATH))
roster_signature=tuple(sorted((p.name,p.stat().st_mtime) for p in ROSTER_PATH.glob('*.xlsx') if not p.name.startswith('~$'))) if ROSTER_PATH.exists() else ()
dealers,data_meta=cached_dealers(str(MASTER_PATH),MASTER_PATH.stat().st_mtime,str(ROSTER_PATH),roster_signature,district_geo)
district_sales,region_sales,coverage_rows=cached_sales(str(SALES_PATH),SALES_PATH.stat().st_mtime)
customer_sales,customer_season_totals,sales_mapping=cached_customer_sales(str(SALES_PATH),SALES_PATH.stat().st_mtime)
revenue_bridge=yala_revenue_bridge(customer_sales)
retention_analysis=retention_by_segment(customer_sales,sales_mapping['seasons'])
retention_analysis['period_order']=retention_analysis['current_season'].map({key:i for i,key in enumerate(sales_mapping['seasons'])})
retention_analysis['period_label']=retention_analysis.apply(
    lambda row: f"{season_title(row['previous_season']).replace('Maha ', 'Maha ').replace('Yala ', 'Yala ')} → {season_title(row['current_season']).split(' ', 1)[-1]}",
    axis=1,
)
lost_priorities=lost_dealer_priorities(customer_sales,sales_mapping['seasons'])
lost_priorities.insert(0,'priority_rank',range(1,len(lost_priorities)+1))
region_change=area_change_contributions(region_sales,'group_name')
district_change=area_change_contributions(district_sales,'standard_district')
region_names={'CEN':'Central','EAS':'Eastern','NOC':'North Central','NOR':'Northern','NOW':'North Western','SAB':'Sabaragamuwa','SOU':'Southern','UVA':'Uva','WES':'Western','UNASSIGNED':'Unassigned'}
region_change['region_label']=region_change['group_name'].map(region_names).fillna(region_change['group_name'])
season_run_rates=customer_season_totals.sort_values('season_order').copy()
season_run_rates['net_per_day_lkr']=season_run_rates['net_value_lkr']/season_run_rates['days_in_season']
season_run_rates['net_per_month_lkr']=season_run_rates['net_value_lkr']/season_run_rates['months_in_season']
season_run_rates['daily_index']=season_run_rates['net_per_day_lkr']/season_run_rates['net_per_day_lkr'].iloc[0]*100
season_run_rates['monthly_index']=season_run_rates['net_per_month_lkr']/season_run_rates['net_per_month_lkr'].iloc[0]*100
season_run_rates['season_label']=season_run_rates['season_key'].map(season_title)
season_midpoints=pd.to_datetime(season_run_rates['start_date'])+(pd.to_datetime(season_run_rates['end_date'])-pd.to_datetime(season_run_rates['start_date']))/2
season_years=(season_midpoints-season_midpoints.min()).dt.total_seconds()/(365.2425*24*60*60)
trend_slope,trend_intercept=np.polyfit(season_years,np.log(season_run_rates['net_per_day_lkr']),1)
season_run_rates['trend_index']=np.exp(trend_intercept+trend_slope*season_years)/season_run_rates['net_per_day_lkr'].iloc[0]*100
trend_fit=np.exp(trend_intercept+trend_slope*season_years)
trend_r_squared=1-((np.log(season_run_rates['net_per_day_lkr'])-np.log(trend_fit))**2).sum()/((np.log(season_run_rates['net_per_day_lkr'])-np.log(season_run_rates['net_per_day_lkr']).mean())**2).sum()
run_rate_cagr_pct=(np.exp(trend_slope)-1)*100
source_date=datetime.fromtimestamp(MASTER_PATH.stat().st_mtime).strftime('%d %b %Y')
provinces=sorted(f['properties']['province_name'] for f in province_geo['features'])
district_to_province=district_province_map(district_geo)
sales_seasons=sorted(district_sales['season_key'].dropna().unique().tolist())
latest_sales_season=sales_seasons[-1] if sales_seasons else 'No sales data'
territory_by_district=dict(zip(coverage_rows['district'],coverage_rows['cpc_sales_region']))
districts=sorted(district_to_province)
types=sorted(dealers['dealer_type'].dropna().unique().tolist())
roster_options=sorted(dealers['roster_status'].dropna().unique().tolist())
defaults={'filter_province':'All provinces','filter_district':'All districts','filter_types':types,'filter_roster':roster_options,'map_level':'District','map_metric':'Dealer count','show_heat':False,'presentation_mode':False,'sales_season':latest_sales_season}
for key,value in defaults.items():
    if key not in st.session_state: st.session_state[key]=value

# Synchronize widget state before any main-page output; the map can also set these keys.
for widget_key,filter_key in [('province_widget','filter_province'),('district_widget','filter_district'),('types_widget','filter_types'),('roster_widget','filter_roster'),('map_level_widget','map_level'),('map_metric_widget','map_metric'),('heat_widget','show_heat'),('presentation_mode_widget','presentation_mode')]:
    if widget_key in st.session_state: st.session_state[filter_key]=st.session_state[widget_key]
map_choices=['Dealer count','Share of selected dealers','Dealers per 1,000 km2','Dealers on field-officer lists','Reported sales (LKR millions)','Share of matched-area sales']
if st.session_state['map_metric'] not in map_choices:
    st.session_state['map_metric']='Dealer count'
    st.session_state['map_metric_widget']='Dealer count'
presentation=bool(st.session_state['presentation_mode'])
add_css(presentation)

province_filter=st.session_state['filter_province']
district_filter=st.session_state['filter_district']
category_filtered=filter_dealers(dealers,'All provinces','All districts',st.session_state['filter_types'],st.session_state['filter_roster'])
filtered=filter_dealers(dealers,province_filter,district_filter,st.session_state['filter_types'],st.session_state['filter_roster'])
district_all=area_metrics(category_filtered,district_geo,province_geo,area_km2,'District')
province_all=area_metrics(category_filtered,district_geo,province_geo,area_km2,'Province')
if district_filter!='All districts':
    selected_province=district_to_province[district_filter]
    district_scope=district_all[district_all['area'].map(district_to_province).eq(selected_province)].copy()
    province_scope=province_all[province_all['area'].eq(district_to_province[district_filter])].copy()
    scope_label=selected_province
elif province_filter!='All provinces':
    district_scope=district_all[district_all['area'].map(district_to_province).eq(province_filter)].copy()
    province_scope=province_all[province_all['area'].eq(province_filter)].copy()
    scope_label=province_filter
else:
    district_scope=district_all.copy(); province_scope=province_all.copy(); scope_label='Sri Lanka'
metrics=executive_metrics(filtered,district_scope,province_scope)
stats=distribution_statistics(district_scope)
findings,_=business_insights(district_scope,stats,scope_label)

st.markdown(f"""
<div class="hero">
  <div class="eyebrow">CPC Agro · Sri Lanka</div>
  <div class="hero-title">Dealer & Sales Overview</div>
  <div class="hero-sub">See where dealers are located, compare areas, and explore reported sales. Hover over the map for details; use the filters on the left to focus your view.</div>
  <span class="source-chip">Dealer list updated {source_date}</span>
  <span class="source-chip">{metrics['total_dealers']} dealers in this view</span>
  <span class="source-chip">25 districts</span>
</div>
""",unsafe_allow_html=True)

st.markdown('### Choose a season')
st.radio('Sales season',sales_seasons,key='sales_season',format_func=season_title,horizontal=True,label_visibility='collapsed')
st.markdown('<div class="section-kicker">At a glance</div><h2>Dealers and sales in one view</h2>',unsafe_allow_html=True)
report_season=district_sales[district_sales['season_key'].eq(st.session_state['sales_season'])]
season_sales_total=report_season['net_value_lkr'].sum()
season_unassigned_sales=report_season.loc[~report_season['standard_district'].isin(district_to_province), 'net_value_lkr'].sum()
k1,k2,k3,k4=st.columns(4)
k1.metric('Dealers',f"{metrics['total_dealers']:,}",help='Each dealer account is counted once, even if it appears more than once in the source list.')
k2.metric('Districts with dealers',f"{metrics['covered_districts']} of {metrics['district_count']}",help='A district is counted when at least one dealer is assigned to it.')
k3.metric('Provinces with dealers',f"{metrics['covered_provinces']} of {metrics['province_count']}",help='A province is counted when at least one dealer has a district assigned there.')
k4.metric('Reported sales',f"LKR {season_sales_total/1_000_000:,.1f}m",help='Total sales before tax in the selected season. Includes sales without a matched district.')
k5,k6,k7,k8=st.columns(4)
k5.metric('Most dealers in one district',f"{metrics['highest_area']} · {metrics['highest_count']:,}")
k6.metric('Average dealers per district',f"{metrics['average_per_district']:.1f}",help='The average includes districts with no dealers recorded.')
k7.metric('On field officers’ lists',f"{metrics['roster_listed']:,}",help='These dealers appear on the supplied field officer lists.')
k8.metric('Dealers with a known district',f"{metrics['location_coverage_pct']:.1f}%",help='The share of dealers that can be shown on the map.')
unmapped=metrics['total_dealers']-metrics['located_dealers']
if unmapped:
    st.markdown(f"<div class='caveat'><b>About the map:</b> {unmapped} dealer(s) have a missing or unclear district. They are included in the dealer total but cannot be shown on the map.</div>",unsafe_allow_html=True)

# Dealer-level analysis is rebuilt from sold-to rows. The source workbook's mapping
# formulas point to a missing sheet, so src.sales joins the actual SAP name fields.
selected_customer_sales=customer_sales[customer_sales['season_key'].eq(st.session_state['sales_season'])].copy()
season_index=sales_seasons.index(st.session_state['sales_season']) if st.session_state['sales_season'] in sales_seasons else -1
selected_suffix=st.session_state['sales_season'].split('-',1)[-1]
previous_comparable=next((key for key in reversed(sales_seasons[:season_index]) if key.endswith('-'+selected_suffix)),None)
prior_customer_sales=customer_sales[customer_sales['season_key'].eq(previous_comparable)] if previous_comparable else customer_sales.iloc[0:0]
current_net=selected_customer_sales['net_value_lkr'].sum()
prior_net=prior_customer_sales['net_value_lkr'].sum()
current_active=set(selected_customer_sales.loc[selected_customer_sales['net_value_lkr'].gt(0)&selected_customer_sales['dealer_key'].ne('UNMAPPED'),'dealer_key'])
prior_active=set(prior_customer_sales.loc[prior_customer_sales['net_value_lkr'].gt(0)&prior_customer_sales['dealer_key'].ne('UNMAPPED'),'dealer_key'])
earlier_active=set(customer_sales.loc[(customer_sales['season_order'] < (customer_sales.loc[customer_sales['season_key'].eq(previous_comparable),'season_order'].min() if previous_comparable else -1)) & customer_sales['net_value_lkr'].gt(0) & customer_sales['dealer_key'].ne('UNMAPPED'),'dealer_key'])
customer_status_counts={
    'New':len(current_active-prior_active-earlier_active),
    'Retained':len(current_active&prior_active),
    'Reactivated':len((current_active-prior_active)&earlier_active),
    'Lost':len(prior_active-current_active),
    'Dormant':len(earlier_active-prior_active-current_active),
    'Inactive':max(0,sales_mapping['mapped_names']-len(current_active|prior_active|earlier_active)),
}
customer_sales_change=(current_net/prior_net-1)*100 if prior_net else None
st.markdown('')
styled_section('Dealer sales analysis',f"{season_title(st.session_state['sales_season'])} customer performance",'Dealer sales are mapped from SAP sold-to names to the workbook dealer dimension using normalized exact-name matching. Quantity is summed as reported; mixed units are not directly comparable.')
if sales_mapping['unmapped_rows']:
    st.markdown(f"<div class='caveat'>{sales_mapping['unmapped_rows']:,} of {sales_mapping['source_rows']:,} sold-to rows did not match a dealer name. They remain visible as unmapped sales rows.</div>",unsafe_allow_html=True)
else:
    st.caption(f"Name mapping matched {sales_mapping['mapped_names']:,} of {sales_mapping['source_names']:,} sold-to names across {sales_mapping['source_rows']:,} source rows.")
cs1,cs2,cs3,cs4=st.columns(4)
cs1.metric('Customers with sales',f'{len(current_active):,}')
cs2.metric('Net sales',f'LKR {current_net/1_000_000:,.1f}m')
cs3.metric('Net sales vs comparable season',f'{customer_sales_change:+.1f}%' if customer_sales_change is not None else 'No comparison',help=f'Compared with {season_title(previous_comparable)}.' if previous_comparable else 'No earlier season of the same type is available.')
cs4.metric('Retained customers',f"{customer_status_counts['Retained']:,}",help=f"Customer had sales in both {season_title(previous_comparable) if previous_comparable else 'the prior comparable season'} and the selected season.")
cs_left,cs_right=st.columns([1,1.2])
with cs_left:
    st.markdown('#### Highest net sales by customer')
    top_customers=selected_customer_sales.sort_values('net_value_lkr',ascending=False).head(15)[['dealer_name','segment','net_value_lkr','sold_to_rows']].rename(columns={'dealer_name':'Customer','segment':'Segment','net_value_lkr':'Net sales (LKR)','sold_to_rows':'Sold-to rows'})
    st.dataframe(top_customers,use_container_width=True,hide_index=True,height=380)
with cs_right:
    segment_sales=selected_customer_sales.groupby('segment',as_index=False)['net_value_lkr'].sum().sort_values('net_value_lkr',ascending=False)
    st.markdown('#### Net sales by customer segment')
    st.plotly_chart(segment_sales_bar(segment_sales),use_container_width=True,key='segment_sales_chart',config={'displaylogo':False})
    st.markdown('#### Customer status')
    status_display=pd.DataFrame({'Customer status':list(customer_status_counts),'Customers':list(customer_status_counts.values())})
    st.dataframe(status_display,use_container_width=True,hide_index=True)

st.markdown('')
styled_section('Season normalization','Per-day, per-month and indexed sales','Season totals are divided by the durations recorded in dim_season. Both indices use Maha 2023/24 as the 100-point baseline.')
selected_rate=season_run_rates[season_run_rates['season_key'].eq(st.session_state['sales_season'])].iloc[0]
rr1,rr2,rr3,rr4=st.columns(4)
rr1.metric('Net sales per day',f"LKR {selected_rate['net_per_day_lkr']/1_000_000:,.2f}m")
rr2.metric('Net sales per month',f"LKR {selected_rate['net_per_month_lkr']/1_000_000:,.2f}m")
rr3.metric('Daily run-rate index',f"{selected_rate['daily_index']:.1f}",help='Maha 2023/24 equals 100.')
rr4.metric('Annualized trend in daily sales',f'{run_rate_cagr_pct:+.1f}%',help=f'Log-linear trend across six season midpoints; R-squared = {trend_r_squared:.2f}. Descriptive, not a forecast.')
trend_left,trend_right=st.columns([1.2,1])
with trend_left:
    st.plotly_chart(run_rate_index_chart(season_run_rates),use_container_width=True,key='season_run_rate_index',config={'displaylogo':False})
with trend_right:
    rate_table=season_run_rates[['season_label','days_in_season','months_in_season','net_value_lkr','net_per_day_lkr','net_per_month_lkr','daily_index','monthly_index']].rename(columns={
        'season_label':'Season','days_in_season':'Days','months_in_season':'Months','net_value_lkr':'Net sales (LKR)',
        'net_per_day_lkr':'Per day (LKR)','net_per_month_lkr':'Per month (LKR)',
        'daily_index':'Daily index','monthly_index':'Monthly index',
    }).copy()
    st.dataframe(rate_table.style.format({'Net sales (LKR)':'{:,.0f}','Per day (LKR)':'{:,.0f}','Per month (LKR)':'{:,.0f}','Daily index':'{:.1f}','Monthly index':'{:.1f}'}),use_container_width=True,hide_index=True,height=390)
mha_rates=season_run_rates[season_run_rates['season_key'].str.endswith('-MAHA')]['net_per_day_lkr'].tolist()
yala_rates=season_run_rates[season_run_rates['season_key'].str.endswith('-YALA')]['net_per_day_lkr'].tolist()
mha_yoy=[(mha_rates[i]/mha_rates[i-1]-1)*100 for i in range(1,len(mha_rates))]
yala_yoy=[(yala_rates[i]/yala_rates[i-1]-1)*100 for i in range(1,len(yala_rates))]
trend_caveat='The arithmetic normalization is based on source net sales and season duration. Six seasonal aggregates do not support a statistical confidence interval; the fitted trend and CAGR are descriptive. '
if len(mha_yoy)>=2 and len(yala_yoy)>=2:
    trend_caveat+=f"Same-season daily declines narrowed from {mha_yoy[-2]:.1f}% to {mha_yoy[-1]:.1f}% for Maha and {yala_yoy[-2]:.1f}% to {yala_yoy[-1]:.1f}% for Yala, but two year-over-year comparisons per crop are not enough to confirm durable stabilization and may reflect base effects. Yala 2026 remains {yala_yoy[-1]:.1f}% below Yala 2025 per day."
else:
    trend_caveat+='Same-season comparisons are too few to determine whether the decline is stabilizing.'
st.caption(trend_caveat)

season_keys=season_run_rates['season_key'].tolist()
selected_order=season_keys.index(st.session_state['sales_season']) if st.session_state['sales_season'] in season_keys else -1
if selected_order>0:
    prior_bridge_season=season_keys[selected_order-1]
    segment_season_values=customer_sales.groupby(['season_key','segment'],as_index=False)['net_value_lkr'].sum()
    segment_season_values=segment_season_values.merge(season_run_rates[['season_key','days_in_season']],on='season_key',how='left')
    segment_season_values['per_day_m']=segment_season_values['net_value_lkr']/segment_season_values['days_in_season']/1_000_000
    segment_pivot=segment_season_values.pivot(index='segment',columns='season_key',values='per_day_m').fillna(0)
    for bridge_key in [prior_bridge_season,st.session_state['sales_season']]:
        if bridge_key not in segment_pivot.columns: segment_pivot[bridge_key]=0.0
    bridge=pd.DataFrame({
        'segment':segment_pivot.index,
        'previous_per_day_m':segment_pivot[prior_bridge_season].values,
        'current_per_day_m':segment_pivot[st.session_state['sales_season']].values,
    })
    bridge['change_per_day_m']=bridge['current_per_day_m']-bridge['previous_per_day_m']
    bridge_total_change=bridge['change_per_day_m'].sum()
    dealer_bridge_change=bridge.loc[bridge['segment'].eq('Dealer/Retailer'),'change_per_day_m'].sum()
    nondealer_bridge_change=bridge_total_change-dealer_bridge_change
    st.markdown(f"#### Run-rate bridge · {season_title(prior_bridge_season)} to {season_title(st.session_state['sales_season'])}")
    st.caption(f"Dealer/retailer contribution: LKR {dealer_bridge_change:+,.3f}m/day; all non-dealer segments combined: LKR {nondealer_bridge_change:+,.3f}m/day; net change: LKR {bridge_total_change:+,.3f}m/day. Segment values include Unclassified and Internal records.")
    bridge_left,bridge_right=st.columns([1,1.1])
    with bridge_left:
        st.plotly_chart(run_rate_bridge_chart(bridge,season_title(prior_bridge_season),season_title(st.session_state['sales_season'])),use_container_width=True,key='season_run_rate_bridge',config={'displaylogo':False})
    with bridge_right:
        bridge_display=bridge.rename(columns={'segment':'Segment','previous_per_day_m':f'{season_title(prior_bridge_season)} (LKR M/day)','current_per_day_m':f'{season_title(st.session_state["sales_season"])} (LKR M/day)','change_per_day_m':'Contribution to change (LKR M/day)'})
        st.dataframe(bridge_display.style.format({f'{season_title(prior_bridge_season)} (LKR M/day)':'{:.3f}',f'{season_title(st.session_state["sales_season"])} (LKR M/day)':'{:.3f}','Contribution to change (LKR M/day)':'{:+.3f}'}),use_container_width=True,hide_index=True)

st.markdown('')
styled_section('Retention and recovery','Revenue movement, retention and win-back priorities','Yala 2025 to Yala 2026 customer movements and geographic sales changes. District and region values are SAP aggregates, not dealer-level allocations.')
st.markdown('#### Revenue bridge · Yala 2025 to Yala 2026')
st.caption('The retained-customer base change excludes the one-time placeholder account, shown separately. The waterfall reconciles to the reported net-sales totals.')
st.plotly_chart(revenue_waterfall_chart(revenue_bridge),use_container_width=True,key='yala_revenue_waterfall',config={'displaylogo':False})

st.markdown('#### Logo churn and retained-customer value by segment')
st.caption('Logo churn = prior active customers who stopped buying ÷ prior active customers. Value retention = current sales from retained customers ÷ prior sales from those same retained customers. Comparisons are same-crop year over year.')
ret1,ret2=st.columns(2)
with ret1:
    st.plotly_chart(retention_rate_chart(retention_analysis,'logo_churn_pct','Logo churn by segment'),use_container_width=True,key='segment_logo_churn',config={'displaylogo':False})
with ret2:
    st.plotly_chart(retention_rate_chart(retention_analysis,'value_retention_pct','Retained-cohort value retention by segment'),use_container_width=True,key='segment_value_retention',config={'displaylogo':False})
retention_display=retention_analysis[['segment','period_label','prior_active_customers','retained_customers','lost_customers','logo_churn_pct','logo_retention_pct','value_retention_pct']].rename(columns={
    'segment':'Segment','period_label':'Same-crop comparison','prior_active_customers':'Prior active','retained_customers':'Retained','lost_customers':'Lost',
    'logo_churn_pct':'Logo churn (%)','logo_retention_pct':'Logo retention (%)','value_retention_pct':'Retained-cohort value retention (%)',
})
st.dataframe(retention_display.style.format({'Logo churn (%)':'{:.1f}','Logo retention (%)':'{:.1f}','Retained-cohort value retention (%)':'{:.1f}'}),use_container_width=True,hide_index=True)

st.markdown('#### Win-back priorities · 31 lost dealer/retailers')
st.caption('Priority score = Yala 2025 sales × prior same-crop sales growth factor × recency factor. Growth factor is Yala 2025 ÷ Yala 2024; it is set to 1.0 when no Yala 2024 sales exist. Recency is 1 ÷ (1 + intervening seasons without sales). This ranks review priority, not predicted recovery or servicing cost.')
priority_display=lost_priorities[['priority_rank','dealer_name','yala_2025_value_lkr','prior_growth_pct','last_purchase_season','recency_factor','priority_score_lkr']].rename(columns={
    'priority_rank':'Rank','dealer_name':'Dealer/retailer','yala_2025_value_lkr':'Yala 2025 sales (LKR)',
    'prior_growth_pct':'Yala 2025 growth vs Yala 2024 (%)','last_purchase_season':'Last purchase season',
    'recency_factor':'Recency factor','priority_score_lkr':'Priority score (LKR)',
})
st.dataframe(priority_display.style.format({'Yala 2025 sales (LKR)':'{:,.0f}','Yala 2025 growth vs Yala 2024 (%)':'{:+.1f}','Recency factor':'{:.2f}','Priority score (LKR)':'{:,.0f}'}),use_container_width=True,hide_index=True,height=440)

st.markdown('#### Region and district contribution to change')
st.caption('Contribution = area change ÷ total net-sales change. Positive shares add to the national decline; negative shares show areas that offset it. The district report includes the unassigned sales row.')
region_tab,district_tab=st.tabs(['CPC regions','Sales districts'])
with region_tab:
    st.plotly_chart(area_change_contribution_chart(region_change,'region_label','Contribution to net-sales decline by region'),use_container_width=True,key='region_change_contribution',config={'displaylogo':False})
    region_display=contribution_table(region_change,'region_label')
    st.dataframe(region_display.style.format({'Yala 2025 (LKR M)':'{:,.1f}','Yala 2026 (LKR M)':'{:,.1f}','Change (LKR M)':'{:+,.1f}','Change (%)':'{:+.1f}','Share of net change (%)':'{:+.1f}'}),use_container_width=True,hide_index=True,height=390)
with district_tab:
    st.plotly_chart(area_change_contribution_chart(district_change,'standard_district','Largest district contributions to net-sales decline'),use_container_width=True,key='district_change_contribution',config={'displaylogo':False})
    district_display=contribution_table(district_change,'standard_district')
    st.dataframe(district_display.style.format({'Yala 2025 (LKR M)':'{:,.1f}','Yala 2026 (LKR M)':'{:,.1f}','Change (LKR M)':'{:+,.1f}','Change (%)':'{:+.1f}','Share of net change (%)':'{:+.1f}'}),use_container_width=True,hide_index=True,height=520)

st.markdown('')
styled_section('Main view','Sales trend and dealer map','The yellow point marks the selected season. Dealer counts follow your filters; reported sales show the full sales report. Click a map area to focus the analysis below.')
trend_col,map_col=st.columns([1.15,1])
with trend_col:
    st.plotly_chart(sales_trend_chart(district_sales,st.session_state['sales_season']),use_container_width=True,key='sales_trend_chart',config={'displaylogo':False})
with map_col:
    st.caption('Hover to see dealer and sales details. Click a district or province to select it.')
    map_sales=sales_for_level(district_sales,st.session_state['sales_season'],st.session_state['map_level'],district_to_province)
    fmap=build_map(level=st.session_state['map_level'],metric_label=st.session_state['map_metric'],dealers=category_filtered,district_geojson=district_geo,province_geojson=province_geo,areas_km2=area_km2,province_selected=province_filter,district_selected=district_filter,show_heat=bool(st.session_state['show_heat']),sales_metrics=map_sales,district_regions=territory_by_district,sales_season=st.session_state['sales_season'])
    map_key=f"map_{st.session_state['map_level']}_{province_filter.replace(' ','_')}_{district_filter.replace(' ','_')}"
    map_state=st_folium(fmap,key=map_key,height=500,use_container_width=True,returned_objects=['last_clicked'])
    if st.session_state['map_metric']=='Reported sales (LKR millions)':
        scale_values=map_sales['net_value_lkr'].tolist()
    elif st.session_state['map_metric']=='Share of matched-area sales':
        scale_values=map_sales['sales_share_pct'].tolist()
    else:
        map_area_values=area_metrics(category_filtered,district_geo,province_geo,area_km2,st.session_state['map_level'])
        scale_column={
            'Dealer count':'dealers',
            'Share of selected dealers':'share_pct',
            'Dealers per 1,000 km2':'density_per_1000_km2',
            'Dealers on field-officer lists':'on_active_list',
        }[st.session_state['map_metric']]
        scale_values=map_area_values[scale_column].tolist()
    st.markdown(map_scale_html(st.session_state['map_metric'],scale_values),unsafe_allow_html=True)

sales_left,sales_right=st.columns([1.4,1])
with sales_left:
    st.markdown(f"#### Sales by CPC report group · {season_title(st.session_state['sales_season'])}")
    st.caption('Values are in Sri Lankan rupees (LKR), before tax. Hover over a bar for its exact value.')
    st.plotly_chart(region_sales_bar(region_sales,st.session_state['sales_season']),use_container_width=True,key='sales_region_chart',config={'displaylogo':False})
with sales_right:
    st.markdown("<div class='caveat'>These are the sales groups shown in the source report. The source does not say which districts they cover, so these totals are not placed on the map. Map sales come from a separate district sales report.</div>",unsafe_allow_html=True)
    st.metric('Sales without a matching district',f"LKR {season_unassigned_sales:,.0f}",help='This amount is in the source report but is not attached to a known district, so it is not shown on the map.')

clicked=(map_state or {}).get('last_clicked') or {}
if clicked.get('lat') is not None and clicked.get('lng') is not None:
    picked_province,picked_district=area_at_click(float(clicked['lat']),float(clicked['lng']),st.session_state['map_level'],district_geo,province_geo)
    if picked_province:
        next_district=picked_district or 'All districts'
        if st.session_state['filter_province']!=picked_province or st.session_state['filter_district']!=next_district:
            # These widget keys are created below, so map clicks can update them before instantiation.
            st.session_state['filter_province']=picked_province
            st.session_state['filter_district']=next_district
            st.session_state['province_widget']=picked_province
            st.session_state['district_widget']=next_district
            st.rerun()

# Controls live in the sidebar; map selection runs before these widgets are instantiated.
with st.sidebar:
    st.markdown('## Choose what to see')
    st.caption('These choices update the map and analysis below.')
    st.button('Reset filters',on_click=reset_filters,use_container_width=True)
    for key,value in {'presentation_mode_widget':False,'map_level_widget':'District','map_metric_widget':'Dealer count','heat_widget':False,'province_widget':'All provinces','district_widget':'All districts','types_widget':types,'roster_widget':roster_options}.items():
        if key not in st.session_state: st.session_state[key]=value
    st.toggle('Hide filters for presentation',key='presentation_mode_widget')
    st.divider()
    st.radio('Map level',['Province','District'],horizontal=True,key='map_level_widget')
    st.selectbox('Color the map by',map_choices,key='map_metric_widget',help='Choose dealer coverage or SAP district sales. Sales share is calculated over districts with a matched sales row.')
    st.checkbox('Show dealer concentration glow',key='heat_widget',help='Adds a glow around areas with more dealers.')
    st.divider()
    st.selectbox('Province',['All provinces']+provinces,key='province_widget')
    valid_districts=['All districts']+[d for d in districts if st.session_state['province_widget']=='All provinces' or district_to_province[d]==st.session_state['province_widget']]
    if st.session_state['district_widget'] not in valid_districts: st.session_state['district_widget']='All districts'
    st.selectbox('District',valid_districts,key='district_widget')
    st.multiselect('Dealer type',types,key='types_widget')
    st.multiselect('Field officer list',roster_options,key='roster_widget',help='List presence does not mean an account is officially active or inactive.')
    st.divider()
    with st.expander('About the information'):
        st.write(f"The dealer list has {data_meta['source_rows']:,} rows for {data_meta['unique_accounts']:,} dealer accounts. Repeated accounts are counted once.")
        st.write(f"{data_meta['conflicting_district_accounts']} account(s) have conflicting district names. They remain in the total but are left off the map until clarified.")
        st.write(f"A dealer type is not recorded for {data_meta['type_missing_accounts']} accounts. The geographic dealer master does not provide status or registration dates.")
    st.write(f"The new analysis workbook has {sales_mapping['source_rows']:,} sold-to rows. The app rebuilds dealer links from exact normalized SAP names because the workbook's cached mapping formulas refer to a missing sheet.")
    st.write('Customer-level sales are not assigned to districts: the new workbook has no populated customer district keys. District sales are shown as separate SAP area totals; the dealer distribution map uses the separate geographic dealer master.')

# Widget values are synchronized at the top of the next run. Current output is calculated from
# the same widget state now, so filter changes render across all lower-page elements immediately.
province_filter=st.session_state['province_widget']
district_filter=st.session_state['district_widget']
type_filter=st.session_state['types_widget']
roster_filter=st.session_state['roster_widget']
category_filtered=filter_dealers(dealers,'All provinces','All districts',type_filter,roster_filter)
filtered=filter_dealers(dealers,province_filter,district_filter,type_filter,roster_filter)
district_all=area_metrics(category_filtered,district_geo,province_geo,area_km2,'District')
province_all=area_metrics(category_filtered,district_geo,province_geo,area_km2,'Province')
if district_filter!='All districts':
    selected_province=district_to_province[district_filter]
    district_scope=district_all[district_all['area'].map(district_to_province).eq(selected_province)].copy()
    province_scope=province_all[province_all['area'].eq(district_to_province[district_filter])].copy()
    scope_label=selected_province
elif province_filter!='All provinces':
    district_scope=district_all[district_all['area'].map(district_to_province).eq(province_filter)].copy()
    province_scope=province_all[province_all['area'].eq(province_filter)].copy()
    scope_label=province_filter
else:
    district_scope=district_all.copy(); province_scope=province_all.copy(); scope_label='Sri Lanka'
metrics=executive_metrics(filtered,district_scope,province_scope)
stats=distribution_statistics(district_scope)
findings,_=business_insights(district_scope,stats,scope_label)

focus=f'District: {district_filter}' if district_filter!='All districts' else (f'Province: {province_filter}' if province_filter!='All provinces' else 'Sri Lanka')
styled_section('Selected area',focus,'This section shows the area you selected. Dealer locations are shown by district because exact dealer map coordinates are not in the source.')
selected_season_district_sales=district_sales[district_sales['season_key'].eq(st.session_state['sales_season'])]
if district_filter!='All districts':
    selected_sales_rows=selected_season_district_sales[selected_season_district_sales['standard_district'].eq(district_filter)]
elif province_filter!='All provinces':
    selected_sales_rows=selected_season_district_sales[
        selected_season_district_sales['standard_district'].map(district_to_province).eq(province_filter)
    ]
else:
    selected_sales_rows=selected_season_district_sales.iloc[0:0]
selected_area_sales=selected_sales_rows['net_value_lkr'].sum() if not selected_sales_rows.empty else None
if district_filter!='All districts':
    row=district_all[district_all['area'].eq(district_filter)].iloc[0]
    d1,d2,d3,d4,d5=st.columns(5)
    d1.metric('Dealer accounts',f"{int(row['dealers']):,}")
    d2.metric('Share of selected dealers',f"{row['share_pct']:.1f}%",help='The percentage of dealers in the current dealer filters that are in this district.')
    d3.metric('Dealers per 1,000 km²',f"{row['density_per_1000_km2']:.2f}",help='This compares dealer count with district land area. It is not a population measure.')
    d4.metric('District position by dealer count',f"#{int(row['rank'])} of {len(district_all)}")
    d5.metric(f"Reported sales · {season_title(st.session_state['sales_season'])}",f"LKR {selected_area_sales/1_000_000:,.1f}m" if selected_area_sales is not None else 'No matched row',help='SAP district sales total before tax. This is an area aggregate, not sales assigned to individual dealers.')
    selected_records=filtered[filtered['district'].eq(district_filter)]
elif province_filter!='All provinces':
    row=province_scope.iloc[0]
    d1,d2,d3,d4,d5=st.columns(5)
    d1.metric('Dealer accounts',f"{int(row['dealers']):,}")
    d2.metric('Share of selected dealers',f"{row['share_pct']:.1f}%")
    d3.metric('Districts with dealers',f"{int((district_scope['dealers']>0).sum())} of {len(district_scope)}")
    d4.metric('Province position by dealer count',f"#{int(row['rank'])} of {len(province_all)}")
    d5.metric(f"Reported sales · {season_title(st.session_state['sales_season'])}",f"LKR {selected_area_sales/1_000_000:,.1f}m" if selected_area_sales is not None else 'No matched rows',help='Sum of SAP district sales totals assigned to this province. This is not a customer-level allocation.')
    selected_records=filtered[filtered['province'].eq(province_filter)]
else:
    st.markdown('<div class="callout">Showing all of Sri Lanka. Click a province or district on the map to focus on it.</div>',unsafe_allow_html=True)
    selected_records=filtered

left,right=st.columns([1.35,1])
with left:
    st.markdown('#### Compare districts')
    st.caption('Each bar or dot represents one district. More dealers means a longer bar or a higher dot. Dots mark district centers, not dealer addresses.')
    chart_2d,chart_3d=st.tabs(['Simple chart','3D view'])
    with chart_2d:
        st.plotly_chart(area_bar(district_scope,'dealers','Dealer accounts by district'),use_container_width=True,key='district_rank_chart')
    with chart_3d:
        st.plotly_chart(district_3d_scatter(district_scope,district_geo),use_container_width=True,key='district_3d_chart',config={'scrollZoom':True,'displaylogo':False})
with right:
    st.markdown('#### Dealer types')
    st.plotly_chart(category_donut(selected_records),use_container_width=True,key='type_mix_chart')

st.markdown('')
styled_section('Compare areas','Which provinces have more dealers?','Use these charts to compare the selected areas. Areas with no dealers are included.')
c1,c2=st.columns([1.2,1])
with c1:
    st.plotly_chart(area_bar(province_scope,'dealers','Dealers by province',max_rows=9),use_container_width=True,key='province_chart')
with c2:
    st.plotly_chart(district_distribution_histogram(district_scope),use_container_width=True,key='distribution_hist')

st.markdown('')
styled_section('Dealer count summary','Are dealers spread evenly?','These figures summarize the dealer counts across districts in the current view. Empty districts count as zero.')
s1,s2,s3=st.columns(3)
s1.metric('Average district count',f"{stats['mean']:.2f}",help='Total dealer count divided by the number of districts in view.')
s2.metric('Middle district count',f"{stats['median']:.2f}",help='Half the districts have this many dealers or fewer, and half have this many or more.')
s3.metric('Typical difference from average',f"{stats['std']:.2f}",help='A rough measure of how much district counts vary. A larger number means counts are less similar.')
s4,s5,s6=st.columns(3)
s4.metric('Fewest to most',f"{stats['min']} to {stats['max']} dealers")
s5.metric('Count pattern',f"{stats['skewness']:.2f}",help='Shows whether a few districts have much higher counts than most. Near zero means a more balanced pattern.')
s6.metric('How uneven are counts?',f"{stats['cv']:.2f}",help='A simple comparison of variation against the average. Larger values mean dealers are more concentrated in a few districts.')
with st.expander('Explain these numbers'):
    st.write('**Average:** all dealer counts added together and divided by the number of districts.')
    st.write('**Middle count:** the midpoint. Half the districts have fewer dealers and half have more.')
    st.write('**Typical difference:** roughly how much district counts differ from the average. A bigger value means district counts are less alike.')
    st.write('**Count pattern:** shows whether a few districts have much higher counts than most. Near zero means the counts are more balanced.')
    st.write('**Unevenness:** compares differences between districts with the average. A bigger value means dealers are concentrated in fewer districts.')
if stats['outliers']:
    st.caption('Districts with unusually high or low counts: '+', '.join(stats['outliers'])+'. These are flags for review, not confirmed errors.')

st.markdown('')
styled_section('What stands out','Findings','These observations describe the supplied lists and sales aggregates.')
for finding in findings: st.markdown(f"<div class='callout'>{finding}</div>",unsafe_allow_html=True)

st.markdown('')
styled_section('Dealer list','View the dealers in this selection','Each account is listed once. Where the source has different names or addresses for an account, those details are kept together for review.')
show_columns=['account_id','dealer_name','dealer_type','roster_status','field_officers','province','district','address','source_rows','data_issue']
display=filtered[show_columns].rename(columns={'account_id':'Account number','dealer_name':'Dealer','dealer_type':'Dealer type','roster_status':'On officer list?','field_officers':'Field officer','province':'Province','district':'District','address':'Dealer address','source_rows':'Source entries','data_issue':'Notes to check'})
st.dataframe(display,use_container_width=True,hide_index=True,height=360)

st.markdown('')
styled_section('Downloads','Save or share this view','Files below follow the filters you selected.')
export_a,export_b,export_c,export_d=st.columns(4)
with export_a:
    st.download_button('Download dealer list (CSV)',filtered[show_columns].to_csv(index=False).encode('utf-8-sig'),'dealer_distribution_filtered.csv','text/csv',use_container_width=True)
with export_b:
    st.download_button('Download dealer list (Excel)',xlsx_bytes(filtered[show_columns]),'dealer_distribution_filtered.xlsx','application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',use_container_width=True)
with export_c:
    try:
        chart_png=figure_png(area_bar(district_scope,'dealers','Dealer accounts by district'))
        st.download_button('Download district chart (PNG)',chart_png,'district_distribution.png','image/png',use_container_width=True)
    except Exception:
        st.info('PNG export requires Kaleido and its browser runtime. The Plotly camera control is available in-chart.')
with export_d:
    brief=management_summary(filtered,metrics,stats,district_scope,scope_label)
    st.download_button('Download written summary',brief.encode('utf-8'),'management_brief.md','text/markdown',use_container_width=True)

