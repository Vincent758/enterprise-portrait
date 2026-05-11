import streamlit as st
import pandas as pd
import numpy as np
from utils import run_full_analysis

# ==========================================
# 1. 页面基础配置
# ==========================================
st.set_page_config(page_title="企业画像系统", layout="wide", page_icon="📊")

# 自定义CSS以匹配截图风格
st.markdown("""
    <style>
    /* 侧边栏样式优化 */
    [data-testid="stSidebar"] {
        background-color: #f0f2f6;
        border-right: 1px solid #e0e0e0;
    }
    .sidebar-header {
        font-size: 20px;
        font-weight: bold;
        margin-bottom: 20px;
        color: #262730;
        padding: 10px;
    }
    /* 评分卡片样式 */
    .score-card {
        background: linear-gradient(135deg, #ffffff 0%, #f0f8ff 100%);
        border-radius: 15px;
        padding: 20px;
        text-align: center;
        border: 1px solid #e0e0e0;
        box-shadow: 0 4px 6px rgba(0,0,0,0.05);
        margin-bottom: 10px;
    }
    .score-value {
        font-size: 32px;
        font-weight: bold;
        color: #0056b3;
    }
    .score-label {
        font-size: 14px;
        color: #555;
    }
    /* 指标卡片 */
    .metric-card {
        background-color: white;
        border-radius: 10px;
        padding: 20px;
        box-shadow: 0 2px 5px rgba(0,0,0,0.05);
        border: 1px solid #f0f0f0;
    }
    </style>
""", unsafe_allow_html=True)

# ==========================================
# 2. 侧边栏：导航与上传
# ==========================================
with st.sidebar:
    st.markdown('<div class="sidebar-header">企业画像系统</div>', unsafe_allow_html=True)

    # 导航菜单
    st.markdown("#### 导航")
    page = st.radio(
        "跳转到:",
        [
            "首页：总览",
            "第二页：经营规模分析",
            "第三页：财务状况分析",
            "第四页：供应链分析",
            "第五页：税务合规分析",
            "第六页：创新能力分析"
        ],
        label_visibility="collapsed",
        index=0
    )

    st.markdown("---")

    # 数据上传 (仅显示在首页，但放在侧边栏全局可见也可，这里按需求放在侧边栏)
    st.markdown("#### 数据上传")
    uploaded_file = st.file_uploader("上传综合数据文件 (Excel)", type=['xlsx'], label_visibility="collapsed")

    st.markdown("---")
    st.caption("数据更新时间: 2026-04-16")

# ==========================================
# 3. 数据处理逻辑
# ==========================================
@st.cache_data
def load_and_process_data(file):
    """读取Excel并运行分析"""
    try:
        # 默认读取特定名称的Sheet，不再让用户选择
        # 这里假设用户上传的Excel Sheet名与业务逻辑强相关
        sheets_to_read = [
            '下游开票汇总信息', '上游开票汇总信息', '财务指标信息',
            '专利信息', '企业标签', '欠税信息', '违法行为信息', '开票汇总信息','基本信息'
        ]

        # 读取所有存在的Sheet
        all_sheets = pd.read_excel(file, sheet_name=None)

        # 提取需要的Sheet，如果不存在则返回空DataFrame
        data_map = {}
        for sheet in sheets_to_read:
            if sheet in all_sheets:
                data_map[sheet] = all_sheets[sheet]
            else:
                data_map[sheet] = pd.DataFrame()

        # 运行核心分析函数
        results = run_full_analysis(
            kp_df=data_map['开票汇总信息'],
            downstream_df=data_map['下游开票汇总信息'],
            upstream_df=data_map['上游开票汇总信息'],
            finance_df=data_map['财务指标信息'],
            patent_df=data_map['专利信息'],
            tags_df=data_map['企业标签'],
            arrears_df=data_map['欠税信息'],
            violations_df=data_map['违法行为信息'],
            basic_info_df=data_map['基本信息']
        )
        return results
    except Exception as e:
        st.error(f"数据处理出错: {e}")
        return None

# ==========================================
# 4. 页面渲染逻辑
# ==========================================

# 初始化 Session State
if 'analysis_results' not in st.session_state:
    st.session_state.analysis_results = None

# 如果上传了文件，进行处理
if uploaded_file is not None:
    with st.spinner('正在分析企业数据...'):
        results = load_and_process_data(uploaded_file)
        st.session_state.analysis_results = results

# --- 页面 1: 首页总览 ---
if page == "首页：总览":
    # st.title("📊 企业综合画像总览")
    if st.session_state.analysis_results:
        res = st.session_state.analysis_results
        enterprise_name = res.get('enterprise_name', '企业')
        st.title(f"📊 {enterprise_name}·综合画像总览")

    # if st.session_state.analysis_results:
    #     res = st.session_state.analysis_results

        # 顶部：综合评分 (模拟截图3)
        # st.markdown("### 企业综合评分")
        col_score, col_bars = st.columns([1, 2])

        with col_score:
            st.markdown(f"### 企业综合评分： {res.get('total_score', 0)}分")
            st.markdown(f"### 企业评级： {res.get('rating', '')}")

        with col_bars:
            # 获取分项得分
            sub_scores = res.get('scores', {})

            # 定义维度的顺序和中文名
            dimensions = [
                "经营规模与成长",
                "经营稳定性与质量",
                "财务健康度",
                "税务与合规信用",
                "创新与产业潜力"
            ]

            # 循环绘制进度条
            for dim in dimensions:
                score_val = sub_scores.get(dim, 0)
                # 使用 st.progress 绘制蓝色进度条
                st.progress(score_val / 100)
                # 在进度条下方或旁边显示文字（Streamlit 原生 progress 不支持直接加文字在条上，通常写在下面）
                # 为了模仿截图效果，我们可以用 markdown 微调，或者直接利用 progress 的特性
                # 这里为了代码简洁，直接显示进度条，文字可以通过 caption 辅助，或者使用自定义组件
                # 下面这行是为了让文字紧贴进度条（模拟截图效果）
                st.markdown(f"<div style='margin-top: -18px; margin-left: 10px; font-size: 12px; color: gray;'>{dim}: {score_val}分</div>", unsafe_allow_html=True)
        
        if res.get('summary_text'):
            st.markdown("### 核心结论")
            st.info(res['summary_text'])

        # # 关键指标概览
        # st.subheader("核心指标速览")
        # c1, c2, c3, c4 = st.columns(4)
        # c1.metric("营收规模 (近12月)", f"¥{res.get('finance', {}).get('营业收入', 0):,}万元")
        # c2.metric("净利润率", f"{res.get('finance', {}).get('净利率', 0):.1f}%")
        # c3.metric("纳税信用等级", res.get('tax_compliance', {}).get('纳税信用等级', 'A级'))
        # c4.metric("研发费用占比", f"{res.get('innovation', {}).get('研发费用营收比', 0):.1f}%")

    else:
        st.info("👈 请在左侧侧边栏上传 Excel 数据文件以开始分析。")
        st.markdown("""
        #### 系统功能说明
        - **经营规模**：分析开票趋势、客户增长与活跃度。
        - **财务状况**：评估盈利能力、偿债风险与现金流结构。
        - **供应链**：透视上下游生态健康度与客户依赖风险。
        - **税务合规**：监控欠税、违法记录及信用评级。
        - **创新能力**：统计专利成果与研发投入强度。
        """)

# # --- 页面 2: 经营规模分析 ---
# elif page == "第二页：经营规模分析":
#     st.title("📈 经营规模：持续增长，趋势向好")

#     if st.session_state.analysis_results:
#         res = st.session_state.analysis_results
#         kpze = res.get('kpze', {})
#         kpkh = res.get('kpkh', {})
#         yjkp = res.get('yjkp', {})
#         hydzb = res.get('hydzb', {})

#         c1, c2 = st.columns(2)

#         with c1:
#             st.markdown("#### 开票总额")
#             type = kpze.get('统计类型', '未知')
            
#             if type == '成熟期 (>24月)':
#                 value = kpze.get('年同比增长率', 0)
#                 result = f"{value/100:.2%}" if value is not None else "0%"
#                 st.info(f"""
#                 - **近24个月累计**：{kpze.get('近24个月总额', 0):,.2f} 万元
#                 - **近12个月**：{kpze.get('近12个月总额', 0):,.2f} 万元
#                 - **同比增长**：{result}
#                 """)
#             elif type == '成长期 (13-24月)':
#                 value = kpze.get('年同比增长率', 0)
#                 result = f"{value/100:.2%}" if value is not None else "0%"
#                 n_months = kpze.get('n_months', 0)
#                 cur_month = n_months - 12
#                 st.info(f"""
#                 - **近{n_months}个月累计**：{kpze.get(f'近{n_months}个月总额', 0):,.2f} 万元  
#                 - **近{cur_month}个月**：{kpze.get(f'近年{cur_month}个月总额', 0):,.2f} 万元    
#                 - **同比增长**：{result}
#                 """)
#             elif type == '起步期 (<12月)':
#                 st.info(f"""
#                 - **累计总金额**：{kpkh.get('累计总金额', 0):,.2f} 万元    
#                 - **环比增长**：{kpkh.get('环比增长率几何均值', 0):.1f}%
#                 """)

#             st.markdown("#### 月均开票")
#             value = yjkp.get('月均同比增长率', 0)
#             result = f"{value/100:.2%}" if value is not None else "0%"
#             st.success(f"""
#             - **近24月均值**：{yjkp.get('月均_近24月', 0):,.2f} 万元
#             - **近12月均值**：{yjkp.get('月均_近12月', 0):,.2f} 万元
#             - **增长趋势**：{result}
#             """)

#         with c2:
#             st.markdown("#### 开票客户")
#             value = kpkh.get('新增客户占比', 0)
#             result = f"{value/100:.2%}" if value is not None else "0%"
#             st.warning(f"""
#                 - **客户总数**：{kpkh.get('总数', 0)} 家
#                 - **近12月新增**：{kpkh.get('近12个月新增', 0)} 家
#                 - **新增客户占比**：{result}
#             """)

#             st.markdown("#### 活跃度指标")
#             st.error(f"""
#             - **月均交易次数**：{hydzb.get('月均交易次数', 0)} 天
#             - **无交易月数**：{hydzb.get('缺失月份数量', 0)} 天
#             - **收入变异系数**：{hydzb.get('收入变异系数', 0):.2f}
#             """)
#     else:
#         st.warning("请先上传文件")
    
# --- 页面 2: 经营规模分析 ---
elif page == "第二页：经营规模分析":
    st.title("📈 经营规模分析")

    if st.session_state.analysis_results:
        res = st.session_state.analysis_results
        kpze = res.get('kpze', {})
        kpkh = res.get('kpkh', {})
        yjkp = res.get('yjkp', {})
        hydzb = res.get('hydzb', {})

        c1, c2 = st.columns(2)

        with c1:
            st.markdown("#### 开票总额")
            type = kpze.get('统计类型', '未知')
            
            if type == '成熟期 (>24月)':
                value = kpze.get('年同比增长率', 0)
                result = f"{value/100:.2%}" if value is not None else "0%"
                st.markdown(f"""
                <div style='background-color: #f0f2f6; padding: 15px; border-radius: 10px; margin-bottom: 20px;'>
                    <p style='color: #666; margin-bottom: 5px;'>近24个月累计</p>
                    <p style='font-size: 28px; font-weight: bold; color: #0056b3; margin: 0;'>{kpze.get('近24个月总额', 0):,.2f} 万元</p>
                    <p style='color: #666; margin-top: 10px; margin-bottom: 5px;'>近12个月</p>
                    <p style='font-size: 28px; font-weight: bold; color: #0056b3; margin: 0;'>{kpze.get('近12个月总额', 0):,.2f} 万元</p>
                    <p style='color: #666; margin-top: 10px; margin-bottom: 5px;'>同比增长</p>
                    <p style='font-size: 28px; font-weight: bold; color: {'green' if value > 0 else 'red'}; margin: 0;'>{result}</p>
                </div>
                """, unsafe_allow_html=True)
            elif type == '成长期 (13-24月)':
                value = kpze.get('年同比增长率', 0)
                result = f"{value/100:.2%}" if value is not None else "0%"
                n_months = kpze.get('n_months', 0)
                cur_month = n_months - 12
                st.markdown(f"""
                <div style='background-color: #f0f2f6; padding: 15px; border-radius: 10px; margin-bottom: 20px;'>
                    <p style='color: #666; margin-bottom: 5px;'>近{n_months}个月累计</p>
                    <p style='font-size: 28px; font-weight: bold; color: #0056b3; margin: 0;'>{kpze.get(f'近{n_months}个月总额', 0):,.2f} 万元</p>
                    <p style='color: #666; margin-top: 10px; margin-bottom: 5px;'>近{cur_month}个月</p>
                    <p style='font-size: 28px; font-weight: bold; color: #0056b3; margin: 0;'>{kpze.get(f'近年{cur_month}个月总额', 0):,.2f} 万元</p>
                    <p style='color: #666; margin-top: 10px; margin-bottom: 5px;'>同比增长</p>
                    <p style='font-size: 28px; font-weight: bold; color: {'green' if value > 0 else 'red'}; margin: 0;'>{result}</p>
                </div>
                """, unsafe_allow_html=True)
            elif type == '起步期 (<12月)':
                st.markdown(f"""
                <div style='background-color: #f0f2f6; padding: 15px; border-radius: 10px; margin-bottom: 20px;'>
                    <p style='color: #666; margin-bottom: 5px;'>累计总金额</p>
                    <p style='font-size: 28px; font-weight: bold; color: #0056b3; margin: 0;'>{kpkh.get('累计总金额', 0):,.2f} 万元</p>
                    <p style='color: #666; margin-top: 10px; margin-bottom: 5px;'>环比增长</p>
                    <p style='font-size: 28px; font-weight: bold; color: {'green' if kpkh.get('环比增长率几何均值', 0) > 0 else 'red'}; margin: 0;'>{kpkh.get('环比增长率几何均值', 0):.1f}%</p>
                </div>
                """, unsafe_allow_html=True)

            st.markdown("#### 月均开票")
            value = yjkp.get('月均同比增长率', 0)
            result = f"{value/100:.2%}" if value is not None else "0%"
            st.markdown(f"""
            <div style='background-color: #e8f5e9; padding: 15px; border-radius: 10px; margin-bottom: 20px;'>
                <p style='color: #666; margin-bottom: 5px;'>近24月均值</p>
                <p style='font-size: 28px; font-weight: bold; color: #2e7d32; margin: 0;'>{yjkp.get('月均_近24月', 0):,.2f} 万元</p>
                <p style='color: #666; margin-top: 10px; margin-bottom: 5px;'>近12月均值</p>
                <p style='font-size: 28px; font-weight: bold; color: #2e7d32; margin: 0;'>{yjkp.get('月均_近12月', 0):,.2f} 万元</p>
                <p style='color: #666; margin-top: 10px; margin-bottom: 5px;'>增长趋势</p>
                <p style='font-size: 28px; font-weight: bold; color: {'green' if value > 0 else 'red'}; margin: 0;'>{result}</p>
            </div>
            """, unsafe_allow_html=True)

        with c2:
            st.markdown("#### 开票客户")
            value = kpkh.get('新增客户占比', 0)
            result = f"{value/100:.2%}" if value is not None else "0%"
            st.markdown(f"""
            <div style='background-color: #fff3e0; padding: 15px; border-radius: 10px; margin-bottom: 20px;'>
                <p style='color: #666; margin-bottom: 5px;'>客户总数</p>
                <p style='font-size: 28px; font-weight: bold; color: #e65100; margin: 0;'>{kpkh.get('总数', 0)} 家</p>
                <p style='color: #666; margin-top: 10px; margin-bottom: 5px;'>近12月新增</p>
                <p style='font-size: 28px; font-weight: bold; color: #e65100; margin: 0;'>{kpkh.get('近12个月新增', 0)} 家</p>
                <p style='color: #666; margin-top: 10px; margin-bottom: 5px;'>新增客户占比</p>
                <p style='font-size: 28px; font-weight: bold; color: { 'green' if value > 0 else 'red'}; margin: 0;'>{result}</p>
            </div>
            """, unsafe_allow_html=True)

            st.markdown("#### 活跃度指标")
            st.markdown(f"""
            <div style='background-color: #e8eaf6; padding: 15px; border-radius: 10px; margin-bottom: 20px;'>
                <p style='color: #666; margin-bottom: 5px;'>月均交易次数</p>
                <p style='font-size: 28px; font-weight: bold; color: #283593; margin: 0;'>{hydzb.get('月均交易次数', 0)} 次</p>
                <p style='color: #666; margin-top: 10px; margin-bottom: 5px;'>无交易月数</p>
                <p style='font-size: 28px; font-weight: bold; color: { 'green' if hydzb.get('缺失月份数量', 0) == 0 else 'red'}; margin: 0;'>{hydzb.get('缺失月份数量', 0)} 个月</p>
                <p style='color: #666; margin-top: 10px; margin-bottom: 5px;'>收入变异系数</p>
                <p style='font-size: 28px; font-weight: bold; color: #283593; margin: 0;'>{hydzb.get('收入变异系数', 0):.2f}</p>
            </div>
            """, unsafe_allow_html=True)
    else:
        st.warning("请先上传文件")



# --- 页面 3: 财务状况分析 ---
elif page == "第三页：财务状况分析":
    st.title("💰 财务状况分析")

    if st.session_state.analysis_results:
        fin = st.session_state.analysis_results.get('finance_data', {})

        # 盈利能力
        with st.expander("盈利能力", expanded=True):
            c1, c2, c3 = st.columns(3)
            c1.metric("营业收入", f"{fin.get('营业收入', 0):.2f}万元 (+{fin.get('营收增长率', 0):.0f}%)")
            c2.metric("净利润", f"{fin.get('净利润', 0):.2f}万元 (+{fin.get('净利润增长率', 0):.0f}%)")
            c3.metric("毛利率", f"{fin.get('毛利率', 0):.3f}%")

        # 偿债与营运
        with st.expander("偿债与营运能力", expanded=True):
            c1, c2, c3 = st.columns(3)
            c1.metric("资产负债率", f"{fin.get('资产负债率', 0):.1f}%")
            c2.metric("流动比率", f"{fin.get('流动比率', 0):.2f}")
            c3.metric("应收账款周转", f"{fin.get('应收账款周转率', 0):.1f}次")

        # 现金流
        with st.expander("现金流结构", expanded=True):
            c1, c2, c3 = st.columns(3)
            c1.metric("经营活动现金流", f"{fin.get('经营活动现金流', 0):,}万元")
            c2.metric("投资活动现金流", f"{fin.get('投资活动现金流', 0):,}万元")
            c3.metric("筹资活动现金流", f"{fin.get('筹资活动现金流', 0):,}万元")
    else:
        st.warning("请先上传文件")

# # --- 页面 4: 供应链分析 ---
# elif page == "第四页：供应链分析":
#     st.title("🔗 供应链分析：客户分散，粘性良好")

#     if st.session_state.analysis_results:
#         supply = st.session_state.analysis_results.get('supply_data', {})
#         customer_eco = supply.get('客户生态', {})
#         supplier_eco = supply.get('供应商生态', {})

#         c1, c2 = st.columns(2)

#         with c1:
#             st.subheader("客户生态")
#             st.markdown(f"""
#             - **大客户依赖度**：{float(customer_eco.get('大客户依赖度', '0').replace('%', '')):.1f}
#             - **客户集中度(Top5)**：{float(customer_eco.get('客户集中度', 0)):.1f}%
#             - **客户流失率**：{float(customer_eco.get('客户流失率', '0').replace('%', '')):.1f}%
#             """)

#         with c2:
#             st.subheader("供应商生态")
#             st.markdown(f"""
#             - **供应商集中度(Top3)**：{float(supplier_eco.get('供应商集中度', '0').replace('%', '')):.1f}%
#             - **上游行业多样性**：{float(supplier_eco.get('上游行业多样性个数', '0'))} 个大类
#             """)
#     else:
#         st.warning("请先上传文件")

# --- 页面 4: 供应链分析 ---
elif page == "第四页：供应链分析":
    st.title("🔗 供应链分析")

    if st.session_state.analysis_results:
        supply = st.session_state.analysis_results.get('supply_data', {})
        customer_eco = supply.get('客户生态', {})
        supplier_eco = supply.get('供应商生态', {})

        c1, c2 = st.columns(2)

        with c1:
            st.markdown("#### 客户生态")
            
            # 获取大客户依赖度（可能是字符串如 "45.5%" 或数字）
            customer_dep = customer_eco.get('大客户依赖度', '0')
            if isinstance(customer_dep, str):
                customer_dep_num = float(customer_dep.replace('%', ''))
                customer_dep_display = customer_dep
            else:
                customer_dep_num = float(customer_dep)
                customer_dep_display = f"{customer_dep:.1f}%"
            
            # 获取客户集中度
            concentration = customer_eco.get('客户集中度', 0)
            if isinstance(concentration, str):
                concentration_num = float(concentration.replace('%', ''))
                concentration_display = concentration
            else:
                concentration_num = float(concentration)
                concentration_display = f"{concentration:.1f}%"
            
            # 获取客户流失率
            churn_rate = customer_eco.get('客户流失率', '0')
            if isinstance(churn_rate, str):
                churn_rate_num = float(churn_rate.replace('%', ''))
                churn_rate_display = churn_rate
            else:
                churn_rate_num = float(churn_rate)
                churn_rate_display = f"{churn_rate:.1f}%"
            
            st.markdown(f"""
            <div style='background-color: #e3f2fd; padding: 20px; border-radius: 10px; margin-bottom: 20px;'>
                <p style='color: #666; margin-bottom: 8px; font-size: 14px;'>大客户依赖度</p>
                <p style='font-size: 32px; font-weight: bold; color: {'#d32f2f' if customer_dep_num > 30 else '#2e7d32'}; margin: 0;'>{customer_dep_display}</p>
                <hr style='margin: 15px 0;'>
                <p style='color: #666; margin-bottom: 8px; font-size: 14px;'>客户集中度 (Top5)</p>
                <p style='font-size: 32px; font-weight: bold; color: {'#d32f2f' if concentration_num > 50 else '#2e7d32'}; margin: 0;'>{concentration_display}</p>
                <hr style='margin: 15px 0;'>
                <p style='color: #666; margin-bottom: 8px; font-size: 14px;'>客户流失率</p>
                <p style='font-size: 32px; font-weight: bold; color: {'#d32f2f' if churn_rate_num > 20 else '#2e7d32'}; margin: 0;'>{churn_rate_display}</p>
            </div>
            """, unsafe_allow_html=True)

        with c2:
            st.markdown("#### 供应商生态")
            
            # 获取供应商集中度
            supplier_dep = supplier_eco.get('供应商集中度', '0')
            if isinstance(supplier_dep, str):
                supplier_dep_num = float(supplier_dep.replace('%', ''))
                supplier_dep_display = supplier_dep
            else:
                supplier_dep_num = float(supplier_dep)
                supplier_dep_display = f"{supplier_dep:.1f}%"
            
            # 获取上游行业多样性
            diversity = supplier_eco.get('上游行业多样性个数', '0')
            if isinstance(diversity, str):
                try:
                    diversity_num = int(diversity)
                except:
                    diversity_num = 0
            else:
                diversity_num = int(diversity)
            
            # 获取供应商稳定性
            stability = supplier_eco.get('供应商稳定性', '数据不足')
            
            st.markdown(f"""
            <div style='background-color: #f3e5f5; padding: 20px; border-radius: 10px; margin-bottom: 20px;'>
                <p style='color: #666; margin-bottom: 8px; font-size: 14px;'>供应商集中度 (Top5)</p>
                <p style='font-size: 32px; font-weight: bold; color: {'#d32f2f' if supplier_dep_num > 50 else '#2e7d32'}; margin: 0;'>{supplier_dep_display}</p>
                <hr style='margin: 15px 0;'>
                <p style='color: #666; margin-bottom: 8px; font-size: 14px;'>上游行业多样性</p>
                <p style='font-size: 32px; font-weight: bold; color: '#2e7d32'; margin: 0;'>{diversity_num} 个大类</p>
                <hr style='margin: 15px 0;'>
                <p style='color: #666; margin-bottom: 8px; font-size: 14px;'>供应商稳定性</p>
                <p style='font-size: 20px; font-weight: bold; color: '#1565c0'; margin: 0;'>{stability}</p>
            </div>
            """, unsafe_allow_html=True)
    else:
        st.warning("请先上传文件")

# --- 页面 5: 税务合规分析 ---
elif page == "第五页：税务合规分析":
    st.title("⚖️ 税务合规分析")

    if st.session_state.analysis_results:
        tax = st.session_state.analysis_results.get('tax_data', {})

        c1, c2 = st.columns([1, 2])

        with c1:
            st.markdown("### 纳税人信用等级")
            # st.markdown(f"<h1 style='color:#0056b3; text-align:center;'>{tax.get('纳税信用等级', 'A级')}</h1>", unsafe_allow_html=True)
            st.info( f"{tax.get('纳税人信用等级', '暂无')}")
            st.markdown("### 欠税余额")
            st.info(f"{tax.get('欠税余额', 0)}元")

        with c2:
            st.markdown("#### 风险评估与违法行为")
            violations = tax.get('违法行为记录', [])
            if violations:
                for v in violations:
                    st.warning(f"记录: {v.get('违规名称', '无')} - 状态: {v.get('当前状态', '已处理')}")
            else:
                st.success("近三年无重大违法行为记录")

            st.markdown("#### 税务信用评价")
            st.success(f"- 红冲金额占比: {float(tax.get('红冲金额占比', '0').replace('%', '')):.1f}%")
            st.success(f"- 作废金额占比: {float(tax.get('作废金额占比', '0').replace('%', '')):.1f}%")

    else:
        st.warning("请先上传文件")

elif page == "第六页：创新能力分析":  # 中文冒号
    
    # 1. 强制显示标题，看代码是否进入这里
    st.title("🧠 创新能力分析") 
    
    # 2. 调试：查看数据是否存在
    results = st.session_state.get('analysis_results')
    # st.write("原始数据:", results) # 如果页面乱，可以暂时注释掉这行

    if not results:
        st.warning("⚠️ 尚未生成分析结果，请先上传文件并点击分析。")
        st.stop()

    # 3. 获取数据
    inno = results.get('inno_data', {})
    
    if not inno:
        st.info("ℹ️ 创新能力数据为空")
        st.stop()

    # --- 正常显示逻辑 ---
    c1, c2 = st.columns(2)

    with c1:
        st.subheader("📜 知识产权清单")
        patents = inno.get('知识产权清单', {})
        
        if isinstance(patents, str):
            st.info(patents)
        else:
            st.markdown(f"""
            - **发明专利**: {patents.get('发明专利', 0)} 件
            - **实用新型**: {patents.get('实用新型专利', 0)} 件
            - **外观设计**: {patents.get('外观设计专利', 0)} 件
            - **软件著作权**: {patents.get('软件著作权', 0)} 件
            """)

    with c2:
        st.subheader("📊 研发投入与政策")
        
        # 注意：根据截图，'研发费用' 和 '政策标签' 可能在 '研发投入与政策' 这个子字典里
        # 或者是直接在 inno 这一层。
        
        # 尝试直接从 inno 取（如果结构是平铺的）
        rd_cost = inno.get('研发费用', 0)
        rd_ratio_str = inno.get('研发费用营收比', '0.0%')
        tags = inno.get('可享政策', []) # 注意键名是 '可享政策' 不是 '政策标签'

        # 如果上面取不到，尝试从子字典取（如果结构是嵌套的）
        if rd_cost == 0 and isinstance(inno.get('研发投入与政策'), dict):
            sub_data = inno.get('研发投入与政策')
            rd_cost = sub_data.get('研发费用', 0)
            rd_ratio_str = sub_data.get('研发费用营收比', '0.0%')

        # 处理百分比
        try:
            rd_ratio_val = float(str(rd_ratio_str).replace('%', ''))
        except:
            rd_ratio_val = 0.0

        st.metric("研发费用", f"{rd_cost} 万元")
        st.progress(min(int(rd_ratio_val), 100))
        st.caption(f"研发费用营收比: {rd_ratio_val:.1f}%")

        st.markdown("#### 可享政策")
        if isinstance(tags, list) and tags:
            for tag in tags:
                st.success(f"- {tag}")
        elif isinstance(tags, str):
            st.info(tags)
        else:
            st.write("暂无政策标签")