import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import numpy as np
import io
 
st.set_page_config(page_title="기온 분석 및 이상기온 대시보드", layout="wide")

st.title("🌡️ 기온 분석 및 이상기온 모니터링 대시보드")
 
# 1. 데이터 로드
@st.cache_data(ttl=600)
def load_data():
    sheet_id = "13HrIz6OytYDykXeXzXJ02I6XbaKin1YaKBoO2kBd6Bs"
    url = f"https://docs.google.com/spreadsheets/d/{sheet_id}/export?format=csv&gid=0"
    df = pd.read_csv(url)
    
    if '공급량(M3)' in df.columns:
        df['공급량(M3)'] = pd.to_numeric(df['공급량(M3)'].astype(str).str.replace(',', ''), errors='coerce')
        
    df['일자'] = pd.to_datetime(df['일자'])
    df['연도'] = df['일자'].dt.year
    df['월'] = df['일자'].dt.month
    df['일'] = df['일자'].dt.day
    return df
 
df = load_data()
 
max_year = int(df['연도'].max())
target_year = max_year

# 평균기온 실적이 있는 가장 최근 일자의 월을 기본 선택 월로 사용
_valid_dates = df.dropna(subset=['평균기온(℃)'])['일자']
latest_month = int(_valid_dates.max().month) if not _valid_dates.empty else 1
 
# 2. 통합 컨트롤 UI
st.subheader("🗓️ 전체 분석 월 선택")
selected_month = st.selectbox("", list(range(1, 13)), index=latest_month - 1, format_func=lambda x: f"{x}월")
 
st.markdown("---")
 
monthly_avg = df[df['월'] == selected_month].groupby('연도')['평균기온(℃)'].mean().reset_index()
 
if '공급량(M3)' in df.columns:
    supply_data = df[df['월'] == selected_month].groupby('연도')['공급량(M3)'].sum().reset_index()
else:
    supply_data = pd.DataFrame({'연도': monthly_avg['연도'], '공급량(M3)': 0})
 
def get_supply(yr):
    val = supply_data[supply_data['연도'] == yr]['공급량(M3)'].values
    return val[0] if len(val) > 0 and not pd.isna(val[0]) else 0
 
valid_supplies = [get_supply(y) for y in monthly_avg['연도'] if get_supply(y) > 0]
max_s, min_s = (max(valid_supplies), min(valid_supplies)) if valid_supplies else (1, 0)
 
def scale_size(v):
    if v == 0 or max_s == min_s: return 15
    return 15 + ((v - min_s) / (max_s - min_s)) * 35 
 
# ---------------------------------------------------------
# 3. 최상단: 월 평균기온 현황 요약 표
# ---------------------------------------------------------
st.header(f"📋 {selected_month}월 평균기온 현황 요약")
 
if target_year in monthly_avg['연도'].values and len(monthly_avg[monthly_avg['연도'] < target_year]) >= 7:
    past_7_years = monthly_avg[(monthly_avg['연도'] >= target_year - 7) & (monthly_avg['연도'] < target_year)].copy()
    past_7_years_list = past_7_years['연도'].tolist()
    
    curr_val = round(monthly_avg[monthly_avg['연도'] == target_year]['평균기온(℃)'].values[0], 1)
    mean_7yr = past_7_years['평균기온(℃)'].mean()
    
    max_idx = past_7_years['평균기온(℃)'].idxmax()
    min_idx = past_7_years['평균기온(℃)'].idxmin()
    past_5_years = past_7_years.drop(index=[max_idx, min_idx])
    
    mean_5yr = round(past_5_years['평균기온(℃)'].mean(), 1)
    std_5yr = np.sqrt(np.sum((past_5_years['평균기온(℃)'] - mean_5yr)**2) / 5)
    is_abnormal = abs(curr_val - mean_5yr) > std_5yr
 
    past_7_temps = [round(monthly_avg[monthly_avg['연도'] == yr]['평균기온(℃)'].values[0], 1) for yr in past_7_years_list]
    max_t, min_t = max(past_7_temps), min(past_7_temps)
 
    table_data = {'구분': ['월 평균', '판정 결과', '5년 평균 :', '표준 편차 :']}
    
    if is_abnormal:
        abnormal_type = "(이상고온)" if curr_val > mean_5yr else "(이상저온)"
        target_str = f"{curr_val} {abnormal_type}"
        judgment_str = f"🚨 이상 {abnormal_type}"
    else:
        target_str = f"{curr_val}"
        judgment_str = "✅ 정상"
    
    for i, yr in enumerate(past_7_years_list):
        t = past_7_temps[i]
        if i == 0:
            table_data[str(yr)] = [f"{t}", '', f"{mean_5yr:.1f}℃", f"{std_5yr:.4f}"]
        else:
            table_data[str(yr)] = [f"{t}", '', '', '']
 
    table_data['7년 평균'] = [f"{mean_7yr:.1f}", '', '', '']
    table_data[str(target_year)] = [target_str, judgment_str, '', '']
 
    df_table = pd.DataFrame(table_data)
 
    def apply_highlight(x):
        df_style = pd.DataFrame('', index=x.index, columns=x.columns)
        
        for col in x.columns:
            if col in ['구분', '7년 평균']:
                continue
                
            val_str = x.loc[0, col]
            try:
                val = float(str(val_str).split()[0])
                
                is_anomaly_val = abs(val - mean_5yr) > std_5yr
                bg_color = '#ffebee' if (is_anomaly_val and val > mean_5yr) else ('#e3f2fd' if (is_anomaly_val and val < mean_5yr) else '')
                
                text_color = 'black'
                font_weight = 'normal'
                
                if col in [str(y) for y in past_7_years_list]:
                    if val == max_t:
                        text_color = '#d32f2f' 
                        font_weight = 'bold'
                    elif val == min_t:
                        text_color = '#1976d2' 
                        font_weight = 'bold'
                elif col == str(target_year):
                    if is_abnormal:
                        font_weight = 'bold'
 
                style_str = f'color: {text_color}; font-weight: {font_weight};'
                if bg_color:
                    style_str += f' background-color: {bg_color};'
                
                df_style.loc[0, col] = style_str
            except Exception:
                pass
 
        if is_abnormal:
            col_idx = x.columns.get_loc(str(target_year))
            text_color = '#d32f2f' if curr_val > mean_5yr else '#1976d2'
            df_style.iloc[1, col_idx] = f'color: {text_color}; font-weight: bold;'
            
        return df_style
 
    styled_table = df_table.style.apply(apply_highlight, axis=None)
    st.dataframe(styled_table, hide_index=True, use_container_width=True)
 
    st.caption("※ **이상기온 판단 기준**: 과거 7년 중 최고·최저 기온을 제외한 5년 평균 기온과의 차이 절대값이 5년 표준편차보다 큰 경우")
 
else:
    st.info("데이터가 충분하지 않습니다.")
 
st.markdown("---")
 
# ---------------------------------------------------------
# 4. 이상기온 판별 상세
# ---------------------------------------------------------
st.header(f"🚨 {selected_month}월 이상기온 판별 상세 (한국가스공사 기준)")
 
if is_abnormal:
    st.error(f"🚨 **주의:** {target_year}년 {selected_month}월은 가스공사 기준 **'이상기온'**으로 판별되었습니다! (도시가스 실적 변동에 유의하세요)", icon="🚨")
else:
    st.success(f"✅ {target_year}년 {selected_month}월은 가스공사 기준 **'정상 기온'** 범위 내에 있습니다.", icon="✅")
 
st.write("")
 
m_col1, m_col2, m_col3, m_col4 = st.columns(4)
m_col1.metric("최근 7년 평균", f"{mean_7yr:.1f}℃")
m_col2.metric("5년 평균 (최대/최소 제외)", f"{mean_5yr:.1f}℃")
m_col3.metric("5년 표준편차", f"{std_5yr:.2f}")
 
status_text = "이상기온 발생!" if is_abnormal else "정상 범위"
status_color = "inverse" if is_abnormal else "normal"
m_col4.metric(f"기준 연도({target_year}) 평균", f"{curr_val:.1f}℃", delta=status_text, delta_color=status_color)
 
fig_abnormal = go.Figure()
lower_bound = mean_5yr - std_5yr
upper_bound = mean_5yr + std_5yr
 
fig_abnormal.add_vrect(
    x0=lower_bound, x1=upper_bound,
    fillcolor="#00BFFF", opacity=0.1, layer="below", 
    line_width=1, line_dash="solid", line_color="#00BFFF",
)
 
fig_abnormal.add_annotation(x=lower_bound, y=0.9, text=f"<b>하한: {lower_bound:.2f}℃</b>", showarrow=False,
font=dict(color="#00BFFF", size=13), xanchor="right", yanchor="top")
fig_abnormal.add_annotation(x=upper_bound, y=0.9, text=f"<b>상한: {upper_bound:.2f}℃</b>", showarrow=False,
font=dict(color="#00BFFF", size=13), xanchor="left", yanchor="top")
 
fig_abnormal.add_vline(x=mean_5yr, line=dict(color="#2ca02c", width=2, dash="dash"),
annotation_text=f"5년 평균 ({mean_5yr:.1f}℃)", annotation_position="bottom right",
annotation_font=dict(color="#2ca02c"))
 
sizes_7yr, texts_7yr, x_vals = [], [], []
for _, row in past_7_years.iterrows():
    y = int(row['연도'])
    if y == target_year - 1: continue 
    s = get_supply(y)
    sizes_7yr.append(scale_size(s))
    texts_7yr.append(f"<b>{y}년</b><br>평균기온: {row['평균기온(℃)']:.1f}℃<br>공급량: {s:,.0f} M3")
    x_vals.append(row['평균기온(℃)'])
 
fig_abnormal.add_trace(go.Scatter(
    x=x_vals, y=[0]*len(x_vals), mode="markers", name="과거 7년",
    marker=dict(size=sizes_7yr, color="rgba(128, 128, 128, 0.5)", line=dict(color="gray", width=1)),
    hoverinfo="text", text=texts_7yr
))
 
y1_year = target_year - 1
if y1_year in past_7_years['연도'].values:
    y1_val = past_7_years[past_7_years['연도'] == y1_year]['평균기온(℃)'].values[0]
    y1_s = get_supply(y1_year)
    fig_abnormal.add_trace(go.Scatter(
        x=[y1_val], y=[0], mode="markers+text", name=f"작년({y1_year}년)",
        marker=dict(size=scale_size(y1_s), color="#9467bd", symbol="diamond", line=dict(color="white", width=2)),
        text=[f"<b>{y1_year}년 ({y1_val:.1f}℃)</b>"], textposition="top center", textfont=dict(size=13, color="#9467bd"),
        hoverinfo="text", hovertext=f"<b>{y1_year}년</b><br>평균기온: {y1_val:.1f}℃<br>공급량: {y1_s:,.0f} M3"
    ))
 
curr_s = get_supply(target_year)
fig_abnormal.add_trace(go.Scatter(
    x=[curr_val], y=[0], mode="markers+text", name=f"{target_year}년",
    marker=dict(size=scale_size(curr_s), color="#FF8C00", symbol="circle", line=dict(color="white", width=2)),
    text=[f"<b>{target_year}년 ({curr_val}℃)</b>"], textposition="bottom center", textfont=dict(size=15, color="#FF8C00"),
    hoverinfo="text", hovertext=f"<b>{target_year}년</b><br>평균기온: {curr_val:.1f}℃<br>공급량: {curr_s:,.0f} M3"
))
 
fig_abnormal.update_layout(
    height=320, 
    yaxis=dict(showticklabels=False, range=[-1.3, 1.3], showgrid=False, zeroline=False), 
    xaxis=dict(title="평균기온(℃)", gridcolor="#f0f0f0", showline=True, linecolor='lightgray'),
    showlegend=False, margin=dict(l=40, r=40, t=20, b=40), plot_bgcolor="white"
)
st.plotly_chart(fig_abnormal, use_container_width=True)
 
st.markdown("---")
 
# ---------------------------------------------------------
# 5. 일별 평균기온 매트릭스
# ---------------------------------------------------------
st.header("📊 상세 일별 기온 매트릭스")
 
min_year_val = int(df['연도'].min())
selected_years = st.slider("기온 매트릭스 연도 범위 설정", min_year_val, max_year, (min_year_val, max_year))
 
filtered_df = df[(df['월'] == selected_month) & 
                 (df['연도'] >= selected_years[0]) & 
                 (df['연도'] <= selected_years[1])]
 
pivot_df = filtered_df.pivot(index='일', columns='연도', values='평균기온(℃)')
pivot_df = pivot_df.reindex(list(range(1, 32)))
 
# 일자별 평균 (선택한 연도 범위의 같은 날짜 평균) - 평균 행을 붙이기 전에 계산
day_avg = pivot_df.mean(axis=1)

# 연도별 월평균 (맨 아래 행)
avg_series = filtered_df.groupby('연도')['평균기온(℃)'].mean()
pivot_df.loc['평균'] = avg_series 
 
pivot_df.index = pivot_df.index.astype(str)
pivot_df.columns = pivot_df.columns.astype(str)

# 맨 오른쪽 '평균' 열 추가 (우측 하단 칸은 선택 범위 전체 평균)
pivot_df['평균'] = day_avg.tolist() + [filtered_df['평균기온(℃)'].mean()]
 
fig_heatmap = px.imshow(
    pivot_df,
    labels=dict(x="연도", y="일", color="평균기온(℃)"),
    x=pivot_df.columns,
    y=pivot_df.index,
    color_continuous_scale='RdBu_r',
    aspect="auto",
    text_auto='.1f'  
)
 
fig_heatmap.update_layout(
    height=1000, 
    margin=dict(l=40, r=40, t=80, b=40),
    yaxis=dict(
        type='category',
        tickmode='linear',
        dtick=1,
        autorange='reversed'
    ),
    xaxis=dict(
        type='category', 
        tickmode='linear', 
        dtick=1, 
        side='top'
    )
)
fig_heatmap.update_traces(textfont=dict(size=14))
# 평균 행/열 구분선
fig_heatmap.add_vline(x=len(pivot_df.columns) - 1.5, line_width=3, line_color="black")
fig_heatmap.add_hline(y=len(pivot_df.index) - 1.5, line_width=3, line_color="black")
 
st.plotly_chart(fig_heatmap, use_container_width=True)
 
# =====================================================================
# 6. 통합 시나리오 예측 매트릭스 및 엑셀 다운로드
# =====================================================================
st.markdown("---")
 
if st.toggle("📈 평균기온 10년 분석 및 미실적 월 예측 활성화"):
    st.header("🔮 연도별 월별 평균기온 및 시나리오 예측 매트릭스")
    
    monthly_all = df.groupby(['연도', '월'])['평균기온(℃)'].mean().reset_index()
    pivot_all = monthly_all.pivot(index='연도', columns='월', values='평균기온(℃)')
    
    for m in range(1, 13):
        if m not in pivot_all.columns:
            pivot_all[m] = np.nan
    pivot_all = pivot_all[list(range(1, 13))]
    
    start_year = target_year - 9
    recent_10_years = list(range(start_year, target_year + 1))
    
    for y in recent_10_years:
        if y not in pivot_all.index:
            pivot_all.loc[y] = [np.nan] * 12
            
    pivot_10yr = pivot_all.loc[recent_10_years].copy().sort_index()
    
    pred_data = {
        '[예측] ① 3년 평균': [''] * 12,
        '[예측] ② 이상기온 제외': [''] * 12,
        '[예측] ③ Max, Min, 이상기온 제외 평균': [''] * 12,
        '[예측] ④ 선형추세': [''] * 12
    }
    
    for m in range(1, 13):
        # 이상기온 판단 기준: 과거 7년(target_year-7 ~ target_year-1) 중 max/min 제외 5년
        past_7_m = pivot_all.loc[target_year-7:target_year-1, m].dropna()
        if len(past_7_m) >= 7:
            max_idx_7 = past_7_m.idxmax()
            min_idx_7 = past_7_m.idxmin()
            past_5_m = past_7_m.drop(index=[max_idx_7, min_idx_7])
            mean_5yr_m = past_5_m.mean()
            std_5yr_m = np.sqrt(np.sum((past_5_m - mean_5yr_m)**2) / 5)
        else:
            mean_5yr_m = past_7_m.mean() if len(past_7_m) > 0 else 0
            std_5yr_m = past_7_m.std(ddof=0) if len(past_7_m) > 0 else 0

        # ✅ 핵심 수정: target_year 포함하여 현재 연도까지의 실적 데이터 사용
        hist_data = pivot_all.loc[start_year:target_year, m].dropna()

        if len(hist_data) >= 3:
            # ① 최신 3년 평균 (target_year 포함한 최근 3개 실적 연도)
            mean_3y = hist_data.iloc[-3:].mean()
            
            # ② 이상기온 제외 평균
            if std_5yr_m > 0:
                hist_normal = hist_data[abs(hist_data - mean_5yr_m) <= std_5yr_m]
                mean_normal = hist_normal.mean() if len(hist_normal) > 0 else hist_data.mean()
            else:
                mean_normal = hist_data.mean()

            # ③ Max, Min, 이상기온 제외 평균
            hist_step1 = hist_data.drop(index=[hist_data.idxmax(), hist_data.idxmin()], errors='ignore')
            
            if std_5yr_m > 0:
                hist_step2 = hist_step1[abs(hist_step1 - mean_5yr_m) <= std_5yr_m]
            else:
                hist_step2 = hist_step1
                
            mean_ex_maxmin = hist_step2.mean() if len(hist_step2) > 0 else hist_data.mean()
            
            # ④ 선형추세: target_year까지 포함하되, target_year+1을 예측
            x = hist_data.index.values
            y_vals = hist_data.values
            z = np.polyfit(x, y_vals, 1)
            p = np.poly1d(z)
            trend_val = p(target_year + 1)  # 다음 연도 예측값
            
            pred_data['[예측] ① 3년 평균'][m-1] = f"{mean_3y:.1f}"
            pred_data['[예측] ② 이상기온 제외'][m-1] = f"{mean_normal:.1f}"
            pred_data['[예측] ③ Max, Min, 이상기온 제외 평균'][m-1] = f"{mean_ex_maxmin:.1f}"
            pred_data['[예측] ④ 선형추세'][m-1] = f"{trend_val:.1f}"
    
    pred_df = pd.DataFrame(pred_data).T
    pred_df.columns = list(range(1, 13))
    
    combined_df = pd.concat([pivot_10yr, pred_df])
    combined_df = combined_df.reset_index()
    combined_df.rename(columns={'index': '구분'}, inplace=True)
 
    def apply_matrix_style(df_input):
        style_df = pd.DataFrame('', index=df_input.index, columns=df_input.columns)
        
        for idx in df_input.index:
            gubun_val = str(df_input.loc[idx, '구분'])
            if '[예측]' in gubun_val:
                style_df.loc[idx, :] = 'background-color: #f8f9fa; font-weight: bold; color: #444444; text-align: center;'
                style_df.loc[idx, '구분'] = 'background-color: #f8f9fa; font-weight: bold; color: #444444; text-align: left; white-space: nowrap;'
            else:
                style_df.loc[idx, '구분'] = 'text-align: left; font-weight: bold; white-space: nowrap;'

        hist_indices = [
            idx for idx in df_input.index
            if '[예측]' not in str(df_input.loc[idx, '구분'])
        ]

        for m in range(1, 13):
            past_7_col = []
            for idx in hist_indices:
                yr_val = df_input.loc[idx, '구분']
                try:
                    yr = int(str(yr_val))
                    if target_year - 7 <= yr <= target_year - 1:
                        cell_val = df_input.loc[idx, m]
                        if pd.notna(cell_val) and cell_val != "" and cell_val != "None":
                            past_7_col.append(float(cell_val))
                except (ValueError, TypeError):
                    pass

            mean_val, std_val = 0.0, 0.0
            if len(past_7_col) >= 3:
                s = pd.Series(past_7_col)
                max_idx_s = s.idxmax()
                min_idx_s = s.idxmin()
                s5 = s.drop(index=[max_idx_s, min_idx_s]) if max_idx_s != min_idx_s else s.drop(index=max_idx_s)
                if len(s5) > 0:
                    mean_val = s5.mean()
                    std_val = np.sqrt(np.sum((s5 - mean_val) ** 2) / len(s5))

            for idx in hist_indices:
                cell_val = df_input.loc[idx, m]
                if cell_val is None or (isinstance(cell_val, float) and np.isnan(cell_val)):
                    style_df.loc[idx, m] = 'text-align: center; color: #aaaaaa;'
                    continue
                cell_str = str(cell_val).strip()
                if cell_str == '' or cell_str.lower() == 'none' or cell_str.lower() == 'nan':
                    style_df.loc[idx, m] = 'text-align: center; color: #aaaaaa;'
                    continue
                try:
                    val_f = float(cell_str)
                    if std_val > 0 and abs(val_f - mean_val) > std_val:
                        if val_f > mean_val:
                            style_df.loc[idx, m] = 'background-color: #ffebee; color: black; text-align: center;'
                        else:
                            style_df.loc[idx, m] = 'background-color: #e3f2fd; color: black; text-align: center;'
                    else:
                        style_df.loc[idx, m] = 'text-align: center;'
                except (ValueError, TypeError):
                    style_df.loc[idx, m] = 'text-align: center;'

        return style_df
 
    def custom_format(x):
        if x is None: return ""
        if isinstance(x, float) and np.isnan(x): return ""
        s = str(x).strip()
        if s.lower() in ('none', 'nan', ''): return ""
        if isinstance(x, (int, float)): return f"{x:.1f}"
        return s
 
    styled_pivot = combined_df.style.format(custom_format, subset=list(range(1, 13))) \
                                   .apply(apply_matrix_style, axis=None)
                               
    st.dataframe(
        styled_pivot, 
        use_container_width=True, 
        hide_index=True, 
        height=(len(combined_df) + 1) * 35 + 3,
        column_config={
            "구분": st.column_config.Column(width=220)
        }
    )
 
    st.write("") 

    # 표 바로 아래: 월별 평균기온 그래프 (x축 1~12월, y축 기온)
    st.subheader("📉 월별 평균기온 그래프")
    st.caption("기본은 최근 5년입니다. 다른 연도는 아래에서 추가하고, 범례를 클릭하면 선을 켜고 끌 수 있습니다.")

    year_options = sorted((int(y) for y in pivot_all.index), reverse=True)
    graph_years = st.multiselect(
        "그래프에 표시할 연도",
        options=year_options,
        default=[y for y in year_options if target_year - 4 <= y <= target_year],
        format_func=lambda y: f"{y}년",
        key="graph_years"
    )

    # 그래프용 실적: 말일까지 기온 데이터가 있는 월만 사용 (진행 중인 월은 제외)
    last_valid_date = _valid_dates.max().normalize()
    actual_all = pivot_all.astype(float).sort_index()
    for yr in actual_all.index:
        for m in range(1, 13):
            month_end = pd.Timestamp(year=int(yr), month=m, day=1) + pd.offsets.MonthEnd(0)
            if month_end > last_valid_date:
                actual_all.loc[yr, m] = np.nan
    actual_10yr = actual_all.reindex(recent_10_years)

    month_labels = [f"{m}월" for m in range(1, 13)]
    # 색상: 기준연도=블루, 전년도=회색, 그 이전=파스텔, 대표 예측(③)=앰버 점선
    C_MAIN, C_PREV = '#1A73E8', '#8F959C'
    C_AXIS, C_GRID = '#80868B', 'rgba(148,163,184,0.20)'
    pastel = ['#B7D9BE', '#EDB9C6', '#C6BEEB', '#AFC8EE', '#EBD49B', '#B5D3DE', '#D9C3B0']
    pred_style = {'①': ('#34A853', 'dash'), '②': ('#A142F4', 'dashdot'),
                  '③': ('#F5A800', 'dot'), '④': ('#00ACC1', 'longdash')}
    fig_month = go.Figure()

    # 과거 연도 (오래된 연도부터 그려서 최근 연도가 위에 오도록)
    for yr in sorted(y for y in graph_years if y != target_year):
        is_prev = yr == target_year - 1
        fig_month.add_trace(go.Scatter(
            x=month_labels,
            y=actual_all.loc[yr],
            mode="lines",
            name=f"{yr}년 실적",
            legendrank=10 + (target_year - yr),
            line=dict(color=C_PREV if is_prev else pastel[(target_year - 2 - yr) % len(pastel)],
                      width=2.4 if is_prev else 1.7, shape="spline", smoothing=0.6),
            hovertemplate="%{y:.1f}℃"
        ))

    # 예측 시나리오 (처음에는 ③만 표시)
    for i, name in enumerate(pred_df.index):
        mark = next(k for k in pred_style if k in name)
        color, dash = pred_style[mark]
        fig_month.add_trace(go.Scatter(
            x=month_labels,
            y=pd.to_numeric(pred_df.loc[name], errors='coerce'),
            mode="lines",
            name=name,
            legendrank=2 + i,
            line=dict(color=color, width=2.6, dash=dash, shape="spline", smoothing=0.6),
            visible=True if mark == '③' else 'legendonly',
            hovertemplate="%{y:.1f}℃"
        ))

    # 기준연도: 굵은 파란 선 + 옅은 면 채움
    if target_year in graph_years:
        current = actual_all.loc[target_year]
        shown = actual_all.loc[graph_years].stack()
        floor = (shown.min() if len(shown) else 0) - 2
        fig_month.add_trace(go.Scatter(
            x=month_labels, y=[floor if pd.notna(v) else None for v in current],
            mode="lines", line=dict(width=0), legendgroup="target",
            showlegend=False, hoverinfo="skip"
        ))
        fig_month.add_trace(go.Scatter(
            x=month_labels,
            y=current,
            mode="lines+markers+text",
            name=f"{target_year}년 실적",
            legendgroup="target",
            legendrank=1,
            line=dict(color=C_MAIN, width=3.6, shape="spline", smoothing=0.6),
            marker=dict(size=9, color=C_MAIN, line=dict(color="white", width=1.5)),
            fill="tonexty", fillcolor="rgba(26,115,232,0.08)",
            text=[f"<b>{v:.1f}</b>" if pd.notna(v) else "" for v in current],
            textposition="top center",
            textfont=dict(size=12, color=C_MAIN),
            hovertemplate="%{y:.1f}℃"
        ))

    fig_month.update_layout(
        height=600,
        hovermode="x unified",
        xaxis=dict(type="category", categoryorder="array", categoryarray=month_labels,
                   showgrid=False, zeroline=False, range=[-0.3, 11.3], automargin=True,
                   tickfont=dict(color=C_AXIS)),
        yaxis=dict(title=dict(text="평균기온 (℃)", font=dict(color=C_AXIS)), gridcolor=C_GRID,
                   zeroline=False, automargin=True, tickfont=dict(color=C_AXIS)),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        margin=dict(l=10, r=10, t=60, b=30),
        plot_bgcolor="white"
    )
    st.plotly_chart(fig_month, use_container_width=True)
    
    # 엑셀 파일 다운로드
    try:
        buffer = io.BytesIO()
        with pd.ExcelWriter(buffer, engine='openpyxl') as writer:
            combined_df.to_excel(writer, index=False, sheet_name='기온예측매트릭스')
            
        st.download_button(
            label="📥 엑셀 파일 다운로드 (.xlsx)",
            data=buffer.getvalue(),
            file_name=f"{target_year}년_기온예측_시나리오.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )
    except ImportError:
        csv_data = combined_df.to_csv(index=False, encoding='utf-8-sig')
        st.download_button(
            label="📥 엑셀(CSV) 파일 다운로드",
            data=csv_data,
            file_name=f"{target_year}년_기온예측_시나리오.csv",
            mime="text/csv"
        )

    # 다중 선택 지원 동적 꺾은선 그래프
    st.markdown("---")
    st.subheader("📈 연도별 실적 및 예측 시나리오 비교")

    col1, col2 = st.columns(2)

    with col1:
        year_list = [str(x) for x in combined_df['구분'] if str(x).isdigit()]
        year_list.sort(reverse=True)
        
        selected_year = st.selectbox(
            "최신 실적 연도 선택",
            options=year_list,
            index=0 
        )

    with col2:
        pred_list = [
            "[예측] ① 3년 평균",
            "[예측] ② 이상기온 제외",
            "[예측] ③ Max, Min, 이상기온 제외 평균", 
            "[예측] ④ 선형추세"
        ]
        selected_preds = st.multiselect(
            "예측 시나리오 선택 (다중 선택 가능)",
            options=pred_list,
            default=["[예측] ③ Max, Min, 이상기온 제외 평균"]
        )

    # 실적선은 말일까지 데이터가 있는 월까지만 표시
    df_year = actual_10yr.loc[[int(selected_year)]].T
    df_year.columns = [selected_year]

    if selected_preds:
        df_preds = combined_df[combined_df['구분'].isin(selected_preds)].drop(columns=['구분']).T
        df_preds.columns = selected_preds
        df_plot = pd.concat([df_year, df_preds], axis=1)
        y_cols = [selected_year] + selected_preds
    else:
        df_plot = df_year.copy()
        y_cols = [selected_year]

    df_plot.index.name = '월'
    df_plot.reset_index(inplace=True)

    for col in y_cols:
        df_plot[col] = pd.to_numeric(df_plot[col], errors='coerce')

    df_plot['월'] = df_plot['월'].astype(str) + "월"

    fig_line = px.line(
        df_plot,
        x='월',
        y=y_cols,
        markers=True,
        title=f"{selected_year}년 실적 및 예측 시나리오 다중 비교",
        labels={'value': '평균기온 (℃)', 'variable': '구분'}
    )
    
    fig_line.update_layout(
        xaxis=dict(
            categoryorder='array',
            categoryarray=[f"{i}월" for i in range(1, 13)]
        ),
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="right",
            x=1
        )
    )
    fig_line.update_traces(connectgaps=False) 

    st.plotly_chart(fig_line, use_container_width=True)
