from __future__ import annotations

import io

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from shapely.geometry import shape


BG = 'rgba(0,0,0,0)'
TEXT = '#EAF0F7'
MUTED = '#93A8BC'
ACCENT = '#34C6B2'


def _theme(fig, height=340):
    fig.update_layout(
        template='plotly_dark',
        paper_bgcolor=BG,
        plot_bgcolor=BG,
        font=dict(family='Inter, Segoe UI, sans-serif', color=TEXT, size=12),
        height=height,
        margin=dict(l=8, r=18, t=62, b=82),
        legend=dict(orientation='h', yanchor='top', y=-0.22, xanchor='left', x=0, title=None,
                    font=dict(color='#FFFFFF')),
        hoverlabel=dict(bgcolor='#101D2E', bordercolor='#29445B', font=dict(color=TEXT)),
    )
    fig.update_traces(textfont=dict(color='#FFFFFF'))
    fig.update_xaxes(gridcolor='rgba(136,160,183,.12)', zerolinecolor='rgba(136,160,183,.2)',
                     tickfont=dict(color='#FFFFFF'), title_font=dict(color='#FFFFFF'))
    fig.update_yaxes(gridcolor='rgba(136,160,183,.12)', zerolinecolor='rgba(136,160,183,.2)',
                     tickfont=dict(color='#FFFFFF'), title_font=dict(color='#FFFFFF'))
    fig.update_layout(font=dict(family='Inter, Segoe UI, sans-serif', color='#FFFFFF', size=12),
                      title_font=dict(color='#FFFFFF'))
    return fig


def area_bar(area_frame: pd.DataFrame, metric: str, title: str, max_rows: int = 15):
    data=area_frame.sort_values([metric,'area'],ascending=[False,True]).head(max_rows).sort_values(metric,ascending=True)
    fig=px.bar(
        data,
        x=metric,
        y='area',
        orientation='h',
        color=metric,
        color_continuous_scale=['#14334C','#197C83','#38C7B4','#EBC969'],
        hover_data={'area':True,metric:':,.2f' if metric!='dealers' else ':,','share_pct':':.1f','density_per_1000_km2':':.2f'},
    )
    fig.update_layout(title=dict(text=title,font=dict(size=16,color=TEXT)),coloraxis_showscale=False,margin=dict(l=12,r=48,t=48,b=24),uniformtext_minsize=10,uniformtext_mode='hide')
    fig.update_traces(marker_line_width=0,text=data[metric].map(lambda value:f'{value:,.0f}' if metric=='dealers' else f'{value:,.1f}'),textposition='outside',cliponaxis=False)
    x_title='Dealer count' if metric=='dealers' else metric.replace('_',' ').title()
    max_value=float(data[metric].max()) if not data.empty else 0
    fig.update_xaxes(title=x_title,tickformat=',.0f' if metric=='dealers' else ',.1f',range=[0,max_value*1.2 if max_value else 1])
    fig.update_yaxes(title=None,gridcolor='rgba(0,0,0,0)')
    return _theme(fig, max(300, min(540, 28*len(data)+110)))


def category_donut(dealers: pd.DataFrame):
    if dealers.empty:
        data=pd.DataFrame({'dealer_type':['No matching dealers'],'accounts':[0]})
    else:
        data=(dealers.groupby('dealer_type',dropna=False)['account_id'].nunique().rename('accounts').reset_index().rename(columns={'dealer_type':'dealer_type'}))
    fig=px.pie(data,values='accounts',names='dealer_type',hole=.72,color_discrete_sequence=['#34C6B2','#5D8BE4','#E8B75A','#B78AF0','#EA7F79'])
    fig.update_traces(textposition='outside',textinfo='label+percent',marker_line=dict(color='#091320',width=2),hovertemplate='<b>%{label}</b><br>%{value:,.0f} dealers (%{percent})<extra></extra>')
    total=int(dealers['account_id'].nunique()) if not dealers.empty else 0
    fig.update_layout(title=dict(text='Dealer type mix',font=dict(size=15,color=TEXT)),showlegend=False)
    fig.add_annotation(text=f'<b>{total:,}</b><br>dealers',x=0.5,y=0.5,showarrow=False,font=dict(size=16,color=TEXT))
    return _theme(fig, 340)


def district_distribution_histogram(area_frame: pd.DataFrame):
    counts=area_frame['dealers'].astype(int).value_counts().sort_index()
    data=pd.DataFrame({'dealer_count':counts.index,'districts':counts.values})
    fig=px.bar(data,x='dealer_count',y='districts',text='districts',color_discrete_sequence=[ACCENT],title='How many dealers does each district have?')
    fig.update_traces(marker_line_color='#091320',marker_line_width=1,textposition='outside',cliponaxis=False,hovertemplate='%{y} district(s) have %{x} dealer(s)<extra></extra>')
    fig.update_xaxes(title='Dealers in one district',dtick=1,tickformat=',.0f')
    fig.update_yaxes(title='Number of districts',dtick=1)
    fig.update_layout(margin=dict(l=8,r=18,t=48,b=32))
    return _theme(fig,330)


def district_3d_scatter(area_frame: pd.DataFrame, district_geojson: dict):
    """3D geographic view: district representative point, elevated by dealer count."""
    provinces = {
        feature['properties']['district_name']: feature['properties']['province_name']
        for feature in district_geojson['features']
    }
    geometries = {
        feature['properties']['district_name']: shape(feature['geometry'])
        for feature in district_geojson['features']
    }
    data = area_frame.copy()
    data['province'] = data['area'].map(provinces)
    points = data['area'].map(lambda name: geometries[name].representative_point() if name in geometries else None)
    data['longitude'] = points.map(lambda point: point.x if point else None)
    data['latitude'] = points.map(lambda point: point.y if point else None)
    data = data.dropna(subset=['longitude', 'latitude'])

    fig = go.Figure(go.Scatter3d(
        x=data['longitude'],
        y=data['latitude'],
        z=data['dealers'],
        mode='markers',
        customdata=data[['province', 'dealers', 'share_pct', 'density_per_1000_km2']].to_numpy(),
        marker=dict(
            size=(data['dealers'].clip(lower=0) ** 0.5 * 2.3 + 5),
            color=data['dealers'],
            colorscale=[[0, '#18354B'], [0.45, '#28A99C'], [1, '#F4C95D']],
            opacity=0.9,
            line=dict(color='rgba(226,242,250,.65)', width=1),
            colorbar=dict(title=dict(text='Dealers', font=dict(color='#FFFFFF')),
                          tickfont=dict(color='#FFFFFF'), thickness=12),
        ),
        hovertemplate=(
            '<b>%{text}</b><br>Province: %{customdata[0]}'
            '<br>Dealer accounts: %{customdata[1]:,.0f}'
            '<br>Share of selected dealers: %{customdata[2]:.1f}%'
            '<br>Density: %{customdata[3]:.2f} per 1,000 km2'
            '<extra></extra>'
        ),
    ))
    fig.update_layout(
        title=dict(text='District geography and dealer count', font=dict(size=15, color=TEXT)),
        scene=dict(
            xaxis_title='Longitude', yaxis_title='Latitude', zaxis_title='Dealer accounts',
            bgcolor='rgba(0,0,0,0)',
            xaxis=dict(title_font=dict(color='#FFFFFF'), tickfont=dict(color='#FFFFFF'), gridcolor='rgba(136,160,183,.18)', backgroundcolor='rgba(0,0,0,0)'),
            yaxis=dict(title_font=dict(color='#FFFFFF'), tickfont=dict(color='#FFFFFF'), gridcolor='rgba(136,160,183,.18)', backgroundcolor='rgba(0,0,0,0)'),
            zaxis=dict(title_font=dict(color='#FFFFFF'), tickfont=dict(color='#FFFFFF'), gridcolor='rgba(136,160,183,.18)', backgroundcolor='rgba(0,0,0,0)'),
            aspectmode='manual', aspectratio=dict(x=1, y=1.15, z=0.8),
            camera=dict(eye=dict(x=1.55, y=1.55, z=1.1)),
        ),
        paper_bgcolor=BG,
        font=dict(family='Inter, Segoe UI, sans-serif', color=TEXT, size=12),
        height=560,
        margin=dict(l=0, r=0, t=48, b=0),
        hoverlabel=dict(bgcolor='#101D2E', bordercolor='#29445B', font=dict(color=TEXT)),
    )
    return fig


def region_sales_bar(region_sales: pd.DataFrame, season: str):
    data = region_sales[region_sales['season_key'].eq(season)].sort_values('net_value_lkr', ascending=True).copy()
    data['sales_millions'] = data['net_value_lkr'] / 1_000_000
    data['sales_label'] = data['sales_millions'].map(lambda value: f'{value:,.1f}m')
    fig = go.Figure(go.Bar(
        x=data['sales_millions'], y=data['group_name'], orientation='h',
        marker=dict(color=data['sales_millions'],colorscale=[[0,'#18354B'],[0.5,'#28A99C'],[1,'#F4C95D']],line=dict(width=0)),
        text=data['sales_label'],textposition='outside',cliponaxis=False,
        customdata=data[['net_value_lkr','invoiced_qty']].to_numpy(),
        hovertemplate='<b>%{y}</b><br>Sales before tax: LKR %{customdata[0]:,.0f}<br>Quantity listed: %{customdata[1]:,.0f}<extra></extra>',
    ))
    fig.update_layout(title=dict(text=f'Reported sales by CPC group · {season}',font=dict(size=16,color=TEXT)),xaxis_title='Sales before tax (LKR millions)',yaxis_title='CPC sales group',margin=dict(l=12,r=58,t=48,b=35))
    fig.update_xaxes(tickformat=',.0f',rangemode='tozero')
    return _theme(fig, max(300, min(520, 32 * len(data) + 100)))


def segment_sales_bar(segment_sales: pd.DataFrame):
    data = segment_sales.sort_values('net_value_lkr', ascending=True)
    fig = px.bar(
        data, x='net_value_lkr', y='segment', orientation='h',
        color='net_value_lkr', color_continuous_scale=['#18354B','#28A99C','#F4C95D'],
        labels={'net_value_lkr':'Net sales (LKR)','segment':'Customer segment'},
        title='Net sales by customer segment',
    )
    fig.update_layout(coloraxis_showscale=False, xaxis_title='Net sales (LKR)', yaxis_title=None,
                      margin=dict(l=12,r=42,t=48,b=28))
    fig.update_xaxes(tickformat=',.0f',rangemode='tozero')
    fig.update_traces(hovertemplate='<b>%{y}</b><br>Net sales: LKR %{x:,.0f}<extra></extra>')
    return _theme(fig, max(280, min(400, 48*len(data)+100)))


def sales_trend_chart(district_sales: pd.DataFrame, selected_season: str | None = None):
    data = district_sales.groupby('season_key', as_index=False)['net_value_lkr'].sum()
    data['season'] = data['season_key'].map(
        lambda key: f"Maha {key[:-5]}" if key.endswith('-MAHA') else f"Yala {key[:-5]}" if key.endswith('-YALA') else key
    )
    data['sales_millions'] = data['net_value_lkr'] / 1_000_000
    data['sales_label'] = data['sales_millions'].map(lambda value: f'{value:,.0f}m')
    fig = px.line(
        data, x='season', y='sales_millions', markers=True,
        color_discrete_sequence=[ACCENT],
        text='sales_label',
        hover_data={'net_value_lkr': ':,.0f', 'sales_millions': False, 'sales_label': False, 'season_key': False},
        title='Reported sales by season',
    )
    fig.update_traces(
        line=dict(width=3), marker=dict(
            size=[12 if key == selected_season else 8 for key in data['season_key']],
            color=['#F4C95D' if key == selected_season else ACCENT for key in data['season_key']],
        ),
        textposition='top center',
        hovertemplate='<b>%{x}</b><br>Sales before tax: LKR %{customdata[0]:,.0f}<extra></extra>',
    )
    fig.update_layout(yaxis_title='Sales (LKR millions)', xaxis_title=None, showlegend=False,margin=dict(l=12,r=30,t=48,b=45))
    fig.update_xaxes(type='category')
    return _theme(fig, 470)


def run_rate_index_chart(seasons: pd.DataFrame):
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=seasons['season_label'], y=seasons['daily_index'], mode='lines+markers',
        name='Net sales per day index', line=dict(color='#42D3BD', width=3),
        marker=dict(size=9), hovertemplate='%{x}<br>Index: %{y:.1f}<extra></extra>',
    ))
    fig.add_trace(go.Scatter(
        x=seasons['season_label'], y=seasons['trend_index'], mode='lines',
        name='Fitted long-run trend', line=dict(color='#F4C95D', width=2, dash='dash'),
        hovertemplate='%{x}<br>Trend index: %{y:.1f}<extra></extra>',
    ))
    fig.add_hline(y=100, line_color='rgba(200,215,226,.35)', line_dash='dot')
    fig.update_layout(title='Season run-rate index (Maha 2023/24 = 100)',
                      xaxis_title=None, yaxis_title='Index',
                      legend=dict(orientation='h', y=1.12, x=0), margin=dict(l=12,r=18,t=65,b=48))
    fig.update_xaxes(type='category')
    return _theme(fig, 390)


def run_rate_bridge_chart(bridge: pd.DataFrame, previous_label: str, current_label: str):
    data = bridge.sort_values('change_per_day_m')
    colors = ['#F08045' if value < 0 else '#42D3BD' for value in data['change_per_day_m']]
    fig = go.Figure(go.Bar(
        x=data['change_per_day_m'], y=data['segment'], orientation='h',
        marker_color=colors,
        text=data['change_per_day_m'].map(lambda value: f'{value:+.3f}'),
        textposition='outside', cliponaxis=False,
        hovertemplate='<b>%{y}</b><br>Change: %{x:+.3f} LKR M/day<extra></extra>',
    ))
    fig.add_vline(x=0, line_color='rgba(200,215,226,.6)', line_width=1)
    fig.update_layout(title=f'Daily sales change by segment · {previous_label} → {current_label}',
                      xaxis_title='Contribution to change (LKR M/day)', yaxis_title=None,
                      margin=dict(l=12,r=38,t=52,b=38))
    fig.update_xaxes(zeroline=False)
    return _theme(fig, max(300, min(440, 42*len(data)+110)))


def revenue_waterfall_chart(bridge: pd.DataFrame):
    data=bridge.copy()
    data['value_m']=data['value_lkr']/1_000_000
    fig=go.Figure(go.Waterfall(
        x=data['step'], y=data['value_m'], measure=data['measure'],
        text=data['value_m'].map(lambda value:f'{value:+,.1f}' if value < 0 else f'{value:,.1f}'),
        textposition='outside',
        increasing=dict(marker=dict(color='#42D3BD')),
        decreasing=dict(marker=dict(color='#F08045')),
        totals=dict(marker=dict(color='#F4C95D')),
        connector=dict(line=dict(color='rgba(190,210,225,.5)',width=1)),
        hovertemplate='%{x}<br>LKR %{y:+,.1f}m<extra></extra>',
    ))
    fig.update_layout(title='Yala 2025 to Yala 2026 net-sales bridge',yaxis_title='Net sales (LKR millions)',
                      xaxis_title=None,margin=dict(l=12,r=20,t=55,b=75))
    fig.update_xaxes(tickangle=-22)
    return _theme(fig,410)


def retention_rate_chart(retention: pd.DataFrame, metric: str, title: str):
    fig=go.Figure()
    colors={'Dealer/Retailer':'#42D3BD','Plantation/Estate':'#F4C95D','Institution/Corporate':'#E58F72'}
    for segment,rows in retention.groupby('segment'):
        rows=rows.sort_values('period_order')
        fig.add_trace(go.Scatter(
            x=rows['period_label'],y=rows[metric],mode='lines+markers',name=segment,
            line=dict(color=colors.get(segment,'#9AB1C7'),width=2.5),marker=dict(size=8),
            customdata=rows[['retained_customers','prior_active_customers']].to_numpy(),
            hovertemplate='%{x}<br>%{y:.1f}%<br>Retained: %{customdata[0]:,.0f} of %{customdata[1]:,.0f}<extra>%{fullData.name}</extra>',
        ))
    fig.update_layout(
        title=dict(text=title, font=dict(size=16, color=TEXT), x=0, xanchor='left', y=0.98),
        xaxis_title=None,
        yaxis_title='Percent',
    )
    fig.update_yaxes(ticksuffix='%', rangemode='tozero')
    fig.update_xaxes(type='category', tickangle=-18)
    _theme(fig, 410)
    fig.update_layout(
        margin=dict(l=58, r=18, t=72, b=120),
        legend=dict(orientation='h', yanchor='top', y=-0.32, xanchor='left', x=0, title=None,
                    font=dict(color='#FFFFFF')),
    )
    return fig


def area_change_contribution_chart(changes: pd.DataFrame, area_column: str, title: str, declines: int = 10):
    negative=changes[changes['change_lkr']<0].nsmallest(declines,'change_lkr')
    positive=changes[changes['change_lkr']>0].nlargest(5,'change_lkr')
    data=pd.concat([negative,positive]).sort_values('change_lkr')
    colors=['#F08045' if value<0 else '#42D3BD' for value in data['change_lkr']]
    fig=go.Figure(go.Bar(
        x=data['change_lkr']/1_000_000,y=data[area_column],orientation='h',marker_color=colors,
        customdata=data[['change_pct','share_of_total_change_pct']].to_numpy(),
        text=(data['change_lkr']/1_000_000).map(lambda value:f'{value:+.1f}'),textposition='outside',cliponaxis=False,
        hovertemplate='<b>%{y}</b><br>Change: LKR %{x:+,.1f}m<br>Change: %{customdata[0]:+.1f}%<br>Share of net change: %{customdata[1]:+.1f}%<extra></extra>',
    ))
    fig.add_vline(x=0,line_color='rgba(200,215,226,.6)',line_width=1)
    fig.update_layout(title=title,xaxis_title='Change in net sales (LKR millions)',yaxis_title=None,
                      margin=dict(l=12,r=45,t=52,b=38))
    return _theme(fig,max(330,min(560,28*len(data)+110)))


def coverage_scatter(area_frame: pd.DataFrame):
    data=area_frame.copy()
    fig=px.scatter(
        data,x='area_km2',y='dealers',size='dealers',color='province' if 'province' in data.columns else 'dealers',
        hover_name='area',hover_data={'area_km2':':,.0f','dealers':':,','density_per_1000_km2':':.2f','share_pct':':.1f'},
        color_discrete_sequence=['#34C6B2','#6289E8','#E7B85A','#C28AE8','#E88178'],
        title='Geographic scale and dealer count',
    )
    fig.update_xaxes(title='Area (km²)')
    fig.update_yaxes(title='Dealer accounts')
    return _theme(fig,350)


def figure_png(fig) -> bytes:
    buffer=io.BytesIO()
    buffer.write(fig.to_image(format='png',scale=2))
    return buffer.getvalue()
