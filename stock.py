import streamlit as st
import yfinance as yf
import pandas as pd
from datetime import datetime, date
from io import BytesIO

# --- 页面配置 ---
st.set_page_config(page_title="股票涨跌幅追踪器", layout="wide")

st.title("📈 股票/ETF 涨跌幅追踪面板")
st.markdown("支持 A股、港股、美股/ETF。数据来源：Yahoo Finance")

# --- 初始化 Session State ---
if 'stock_data' not in st.session_state:
    st.session_state.stock_data = pd.DataFrame(columns=[
        "代码", "名称/描述", "开始日期", "结束日期", "期初价格", "期末价格", "涨跌幅(%)"
    ])

# --- 侧边栏：输入查询条件 ---
with st.sidebar:
    st.header("🔍 新增查询")
    
    market_type = st.selectbox("选择市场类型", ["A股 (沪)", "A股 (深)", "港股", "美股/ETF/其他"])
    ticker_input = st.text_input("输入股票代码", value="", placeholder="例如: 600519, 0700, SPY")
    
    ticker_suffix = ""
    if market_type == "A股 (沪)": ticker_suffix = ".SS"
    elif market_type == "A股 (深)": ticker_suffix = ".SZ"
    elif market_type == "港股": ticker_suffix = ".HK"
    
    is_ytd = st.checkbox("📅 年初至今 (YTD)", value=True)
    today = date.today()
    
    if is_ytd:
        start_date = date(today.year, 1, 1)
        end_date = today
    else:
        col1, col2 = st.columns(2)
        with col1:
            start_date = st.date_input("开始日期", value=date(today.year, 1, 1))
        with col2:
            end_date = st.date_input("结束日期", value=today)

    add_btn = st.button("➕ 添加到列表", type="primary")

# --- 核心逻辑函数 ---
def fetch_stock_data(ticker, start, end):
    try:
        # 下载数据 (auto_adjust=False 避免新版 yfinance 报警告)
        df = yf.download(ticker, start=start, end=end, progress=False)
        
        if df.empty:
            return None, "未找到数据，请检查代码或起止日期是否为有效交易日。"
            
# 安全获取期初和期末数据 (兼容 yfinance 最新版的 MultiIndex 格式)
        start_price = float(df['Close'].values.flatten()[0])
        end_price = float(df['Close'].values.flatten()[-1])
        
        # 获取股票名称 (增加严格的容错，防止 yfinance.info 在云端卡死)
        name = ticker
        try:
            ticker_info = yf.Ticker(ticker).get_info() # get_info 比 .info 更稳定些
            name = ticker_info.get('shortName', ticker)
        except Exception:
            pass # 如果被雅虎反爬拦截，静默失败，直接用代码代替名称
            
        change_pct = ((end_price - start_price) / start_price) * 100
        
        return {
            "代码": ticker,
            "名称/描述": name,
            "开始日期": start.strftime("%Y-%m-%d"),
            "结束日期": end.strftime("%Y-%m-%d"),
            "期初价格": round(start_price, 2),
            "期末价格": round(end_price, 2),
            "涨跌幅(%)": round(change_pct, 2)
        }, None
        
    except Exception as e:
        return None, str(e)

# --- 处理添加按钮点击 ---
if add_btn and ticker_input:
    full_ticker = ticker_input.strip().upper()
    if ticker_suffix and not full_ticker.endswith(ticker_suffix):
        full_ticker += ticker_suffix
        
    with st.spinner(f"正在查询 {full_ticker} ..."):
        data, error = fetch_stock_data(full_ticker, start_date, end_date)
        
        if error:
            st.error(f"查询失败: {error}")
        else:
            new_row = pd.DataFrame([data])
            st.session_state.stock_data = pd.concat([st.session_state.stock_data, new_row], ignore_index=True)
            st.success(f"已添加: {full_ticker}")

# --- 主界面：显示数据表 ---
st.divider()
st.subheader("📊 监控列表")

if not st.session_state.stock_data.empty:
    
    # 颜色高亮逻辑 (A股习惯：红涨绿跌)
    def color_rule(val):
        if pd.isna(val):
            return ''
        color = 'red' if val > 0 else 'green' if val < 0 else 'gray'
        return f'color: {color}; font-weight: bold;'
    
    # 将 DataFrame 转换为带有颜色的 Styler 对象
    styled_df = st.session_state.stock_data.style.map(color_rule, subset=['涨跌幅(%)'])
    
    # 使用 data_editor 显示（接受 Styler 对象，但返回普通的 DataFrame）
    edited_df = st.data_editor(
        styled_df,
        num_rows="dynamic", # 允许动态删除行
        use_container_width=True,
        hide_index=True # 隐藏行号，更美观
    )
    
    st.caption("注：选中最左侧单元格并按键盘 `Delete` 键即可删除不需要的记录。")

    # --- 导出功能 ---
    st.divider()
    
    # 将 edited_df (普通 DataFrame) 转换为 Excel
    output = BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        edited_df.to_excel(writer, index=False, sheet_name='追踪数据')
        
    st.download_button(
        label="📥 导出为 Excel",
        data=output.getvalue(),
        file_name=f"股票涨跌幅记录_{datetime.now().strftime('%Y%m%d')}.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )

else:
    st.info("👈 请在左侧侧边栏输入股票代码并添加查询。")

# --- 使用说明 ---
with st.expander("ℹ️ 代码输入指南"):
    st.markdown("""
    * **A股 (沪)**: 输入 `600519` (系统自动加 .SS)
    * **A股 (深)**: 输入 `000001` (系统自动加 .SZ)
    * **港股**: 输入 `0700` (系统自动加 .HK)
    * **美股/ETF**: 直接输入代码，如 `AAPL`, `TSLA`, `SPY`, `QQQ`
    """)
