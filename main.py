import streamlit as st
import yfinance as yf
import pandas as pd
import plotly.express as px
import requests  # 차단 우회를 위한 라이브러리 추가
from datetime import datetime, timedelta

# --- 페이지 설정 ---
st.set_page_config(
    page_title="한/미 주요 주식 수익률 비교기",
    page_icon="📈",
    layout="wide"
)

st.title("📈 한/미 주요 주식 수익률 비교 대시보드")
st.markdown("yfinance 데이터를 활용해 한국과 미국 주요 주식 및 지수의 **누적 수익률**을 한눈에 비교합니다.")

# --- 사이드바 설정 ---
st.sidebar.header("🔍 설정")

# 비교할 주식 선택
ticker_dict = {
    "삼성전자 (KR)": "005930.KS",
    "SK하이닉스 (KR)": "000660.KS",
    "코스피 지수 (KR)": "^KS11",
    "애플 (US)": "AAPL",
    "마이크로소프트 (US)": "MSFT",
    "엔비디아 (US)": "NVDA",
    "테슬라 (US)": "TSLA",
    "S&P 500 (US)": "^GSPC"
}

selected_names = st.sidebar.multiselect(
    "비교할 종목을 선택하세요 (다중 선택 가능)",
    options=list(ticker_dict.keys()),
    default=["삼성전자 (KR)", "코스피 지수 (KR)", "애플 (US)", "S&P 500 (US)"]
)

# 기간 선택
today = datetime.today()
one_year_ago = today - timedelta(days=365)

start_date = st.sidebar.date_input("시작일", one_year_ago)
end_date = st.sidebar.date_input("종료일", today)

if start_date >= end_date:
    st.error("시작일은 종료일보다 빨라야 합니다.")
    st.stop()

# --- 데이터 로드 함수 (차단 우회 로직 반영) ---
@st.cache_data(ttl=3600)  # 1시간 동안 캐시 유지
def load_data(names, start, end):
    if not names:
        return pd.DataFrame()
        
    # 1. 야후 파이낸스 차단을 우회하기 위해 일반 브라우저 헤더(User-Agent)를 설정한 세션 생성
    session = requests.Session()
    session.headers.update({
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
    })
    
    # 선택된 종목들의 티커 리스트 생성
    tickers = [ticker_dict[name] for name in names]
    
    # 2. 개별 루프 대신 yf.download를 사용해 단 한 번의 요청으로 모든 데이터를 가져옴 (핵심!)
    df = yf.download(tickers, start=start, end=end, session=session)
    
    combined_df = pd.DataFrame()
    
    if not df.empty:
        # 날짜 포맷을 timezone-naive로 통일
        df.index = df.index.tz_localize(None)
        
        # 선택한 종목이 1개일 때와 여러 개일 때 yf.download가 반환하는 DataFrame 구조가 다름을 처리
        if len(tickers) == 1:
            name = names[0]
            if 'Close' in df.columns:
                combined_df[name] = df['Close']
        else:
            for name in names:
                ticker = ticker_dict[name]
                if 'Close' in df.columns and ticker in df['Close'].columns:
                    combined_df[name] = df['Close'][ticker]
                    
    return combined_df

# --- 데이터 처리 및 시각화 ---
if selected_names:
    with st.spinner("야후 파이낸스에서 데이터를 안전하게 가져오는 중..."):
        raw_data = load_data(selected_names, start_date, end_date)
        
    if not raw_data.empty:
        # 결측치 처리 (휴장일 보간)
        raw_data = raw_data.interpolate(method='linear').bfill().ffill()
        
        # 누적 수익률 계산
        return_data = (raw_data / raw_data.iloc[0] - 1) * 100
        
        # --- 주요 지표(Metrics) 표시 ---
        st.subheader("📌 선택 종목 현재 정보 (기간 내 총 수익률)")
        cols = st.columns(len(selected_names))
        
        for i, name in enumerate(selected_names):
            if name in raw_data.columns:
                current_price = raw_data[name].iloc[-1]
                total_return = return_data[name].iloc[-1]
                
                unit = "원" if "(KR)" in name else "$"
                
                cols[i].metric(
                    label=name,
                    value=f"{current_price:,.0f}{unit}" if unit == "원" else f"{current_price:,.2f}{unit}",
                    delta=f"{total_return:+.2f}%"
                )
        
        st.write("---")
        
        # --- 차트 시각화 ---
        st.subheader("📊 기간 내 누적 수익률 (%) 추이")
        
        fig = px.line(
            return_data,
            x=return_data.index,
            y=return_data.columns,
            labels={"value": "누적 수익률 (%)", "Date": "날짜", "variable": "종목명"},
            title=f"선택 기간 수익률 비교 ({start_date} ~ {end_date})"
        )
        
        fig.update_layout(
            hovermode="x unified",
            legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
            margin=dict(l=20, r=20, t=60, b=20)
        )
        
        st.plotly_chart(fig, use_container_width=True)
        
        # --- 데이터 테이블 확인 ---
        with st.expander("📄 원본 데이터 보기 (종가 기준)"):
            st.dataframe(raw_data.sort_index(ascending=False), use_container_width=True)
            
    else:
        st.sidebar.error("데이터를 가져오지 못했습니다. 잠시 후 다시 시도하거나 기간을 변경해 주세요.")
else:
    st.info("사이드바에서 비교할 종목을 한 개 이상 선택해 주세요.")
