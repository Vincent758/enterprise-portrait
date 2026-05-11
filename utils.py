import pandas as pd
import ast
import numpy as np
import re    
import io


def load_data_from_upload(uploaded_file, sheet_name=0):
    """
    Streamlit 专用的文件加载函数
    :param uploaded_file: st.file_uploader 返回的对象
    :param sheet_name: Excel 的 sheet 名称或索引
    :return: Pandas DataFrame
    """
    if uploaded_file is None:
        return None
        
    try:
        # Streamlit 上传的文件对象可以直接被 pandas 读取，无需保存到磁盘
        if uploaded_file.name.endswith('.csv'):
            df = pd.read_csv(uploaded_file)
        else:
            # 默认为 Excel
            df = pd.read_excel(uploaded_file, sheet_name=sheet_name)
        
        # 简单的清洗：去除全空行
        df.dropna(how='all', inplace=True)
        return df
    except Exception as e:
        print(f"文件读取错误: {e}")
        return None

##开票总额，使用子表“下游开票汇总信息”
def calculate_kp_metrics_fixed(downstream_df):
    """
    修正版：修复了年份提取逻辑，确保严格自然年对比
    """
    if downstream_df is None or downstream_df.empty:
        return {"统计类型": "无下游数据", "近24个月总额": 0, "年同比增长率": 0}

    try:
        # 确保列名存在，防止报错
        amount_col = '开票金额（不含税）'
        date_col = '开票月份'
        
        if amount_col not in downstream_df.columns or date_col not in downstream_df.columns:
             return {"统计类型": "列名缺失", "近24个月总额": 0, "年同比增长率": 0}
        # --- 1. 数据预处理 ---
        downstream_df['开票金额（不含税）'] = pd.to_numeric(downstream_df['开票金额（不含税）'], errors='coerce')
        # downstream_df['开票金额（不含税）'] = downstream_df['开票金额（不含税）'] / 10000
        data = downstream_df.groupby('开票月份')['开票金额（不含税）'].sum().reset_index()
        
        # 转换时间格式并排序
        data['date_obj'] = pd.to_datetime(data['开票月份'], format='%Y%m')
        data = data.sort_values('date_obj').reset_index(drop=True)
        
        # 提取年份和月份
        data['year'] = data['date_obj'].dt.year
        data['month'] = data['date_obj'].dt.month
        
        n_months = len(data)
        amount_col = '开票金额（不含税）'
        result = {}

        # ==========================================
        # 情况一：大于24个月 (保持原逻辑)
        # ==========================================
        if n_months > 24:
            recent_24 = data.tail(24)[amount_col].sum()
            # 注意：这里假设数据是连续的。如果数据有断档，建议也用严格自然年逻辑
            prev_12 = data.iloc[-36:-24][amount_col].sum()
            
            yoy = (recent_24 - prev_12) / prev_12 * 100 if prev_12 != 0 else np.nan
            
            result = {
                "统计类型": "成熟期 (>24月)",
                "近24个月总额": recent_24 / 10000,
                "近12个月总额": prev_12 / 10000,
                "年同比增长率": yoy
            }

        # ==========================================
        # 情况二：13 到 24 个月 (已修复：严格自然年对比)
        # ==========================================
        elif 13 <= n_months <= 24:
            # 获取所有存在的年份，降序排列 (例如 [2025, 2024])
            available_years = sorted(data['year'].unique(), reverse=True)
            
            # 【关键修复】确保提取的是单个整数，而不是列表
            current_year = int(available_years[0])
            previous_year = int(available_years[1])
            
            # 找出这两年各自有哪些月份有数据
            months_this_year = set(data[data['year'] == current_year]['month'])
            months_last_year = set(data[data['year'] == previous_year]['month'])
            
            # 【核心】取交集：只对比双方都有的月份 (例如：都有1-8月)
            common_months = sorted(list(months_this_year & months_last_year))
            
            if not common_months:
                # 理论上13-24个月的数据不会出现这种情况，除非数据跳跃极大
                yoy = np.nan
                prev_amount = 0
                curr_amount = data[data['year'] == current_year][amount_col].sum()
            else:
                # 计算今年共有月份的总额
                curr_amount = data[(data['year'] == current_year) & (data['month'].isin(common_months))][amount_col].sum()
                # 计算去年共有月份的总额
                prev_amount = data[(data['year'] == previous_year) & (data['month'].isin(common_months))][amount_col].sum()
                
                yoy = (curr_amount - prev_amount) / prev_amount * 100 if prev_amount != 0 else np.inf

            # 计算累计总金额 (所有月份)
            total_all = data[amount_col].sum()

            first_12 = data.head(12)[amount_col].sum()

            cur_month = n_months - 12
            result = {
                "统计类型": "成长期 (13-24月)",
                'n_months': n_months,
                f"近{n_months}个月总额": total_all / 10000,
                "对比月份数": len(common_months),
                f"近年{cur_month}个月总额": curr_amount / 10000,
                f"去年{cur_month}个月总额": prev_amount / 10000,
                f"近12个月总额": first_12 / 10000,
                f"年同比增长率": yoy
            }

        # ==========================================
        # 情况三：小于 12 个月 (保持原逻辑)
        # ==========================================
        else:
            total_all = data[amount_col].sum()
            
            first_val = data.iloc[0][amount_col]
            last_val = data.iloc[-1][amount_col]
            
            if n_months <= 1:
                geo_mean_growth = 0
            elif first_val == 0:
                geo_mean_growth = np.inf
            else:
                intervals = n_months - 1
                geo_mean_growth = (last_val / first_val) ** (1 / intervals) - 1
                
            result = {
                "统计类型": "起步期 (<12月)",
                "累计总金额": total_all / 10000,
                "环比增长率几何均值": geo_mean_growth
            }

        return result
    except Exception as e:
        print(f"KP指标计算错误: {e}")
        return {"统计类型": "计算异常", "近24个月总额": 0, "年同比增长率": 0}


##开票客户 使用子表“下游开票汇总信息”
def get_customer_profile(downstream_df):
    if downstream_df is None or downstream_df.empty:
        return {'总数': 0,
            '近12个月新增': 0,
            '新增客户占比': 0}
    try:
        data = downstream_df.copy()
        data = data.sort_values(by=['开票月份'])
        data['date_obj'] = pd.to_datetime(data['开票月份'], format='%Y%m')
        max_date = data['date_obj'].max()
        recent_12_months = max_date - pd.DateOffset(months=11)
        
        total_customer = data['购方名称'].nunique()

        customers = list(data['购方名称'].unique())
        customer_recent_12_months = data[data['date_obj'] >= recent_12_months]['购方名称'].unique()
        customer_new = [i for i in customer_recent_12_months if i not in customers]
        customer_new_count = len(customer_new)
        customer_new_ratio = customer_new_count / total_customer

        result = {
            '总数': total_customer,
            '近12个月新增': customer_new_count,
            '新增客户占比': customer_new_ratio
        }
    
        return result
    except Exception as e:
        print(f"客户分析计算错误: {e}")
        return {'总数': 0,
            '近12个月新增': 0,
            '新增客户占比': 0}


##月均开票 使用子表“下游开票汇总信息”
def calculate_kp_metrics_complete(downstream_df):
        
    if downstream_df is None or downstream_df.empty:
        return {"月均_近12月": 0,
        "月均_近24月": 0,
        "月均同比增长率": 0}
    # --- 1. 数据预处理 ---
    # 先按月份聚合，防止同一个月有多条记录
    downstream_df['开票金额（不含税）'] = pd.to_numeric(downstream_df['开票金额（不含税）'], errors='coerce')
    # downstream_df['开票金额（不含税）'] = downstream_df['开票金额（不含税）'] / 10000
    data = downstream_df.groupby('开票月份')['开票金额（不含税）'].sum().reset_index()
    
    # 转换时间格式并排序
    data['date_obj'] = pd.to_datetime(data['开票月份'], format='%Y%m')
    data = data.sort_values('date_obj').reset_index(drop=True)
    
    # 提取年份和月份
    data['year'] = data['date_obj'].dt.year
    data['month'] = data['date_obj'].dt.month
    
    n_months = len(data)
    amount_col = '开票金额（不含税）'

    # ==========================================
    # 月均开票计算 (适用于所有情况)
    # ==========================================
    # 逻辑：
    # 近12月均值 = 最后12个月总和 / 12
    # 近24月均值 = 最后24个月总和 / 24 (如果不足24个月，则用实际月份数计算平均值作为参考)
    
    # 1. 计算近12个月数据
    if n_months >= 12:
        recent_12_data = data.tail(12)
        sum_12 = recent_12_data[amount_col].sum()
        mean_12 = sum_12 / 12
    else:
        # 数据不足12个月，用现有数据计算
        sum_12 = data[amount_col].sum()
        mean_12 = sum_12 / n_months if n_months > 0 else 0
        
    # 2. 计算近24个月数据
    if n_months >= 24:
        recent_24_data = data.tail(24)
        sum_24 = recent_24_data[amount_col].sum()
        mean_24 = sum_24 / 24
    else:
        # 数据不足24个月，用现有所有数据计算均值作为“近24月均值”的替代
        sum_24 = data[amount_col].sum()
        mean_24 = sum_24 / n_months if n_months > 0 else 0

    # 3. 计算月均增长
    if mean_24 != 0:
        mean_growth_rate = (mean_12 - mean_24) / mean_24
    else:
        mean_growth_rate = np.inf

    # 将月均数据存入结果 (无论处于哪个阶段都计算)
    result = {
        "月均_近12月": mean_12 / 10000,
        "月均_近24月": mean_24 / 10000,
        "月均同比增长率": mean_growth_rate
    }
    
    return result


##活跃度指标 使用子表“下游开票汇总信息”
def calculate_activate_metrics(downstream_df):
    """
    计算活跃度指标
    """
    if downstream_df is None or downstream_df.empty:
        return {'月均交易次数': 0,
        '缺失月份数量': 0,
        '收入变异系数': 0}
    
    downstream_df['交易次数'] = pd.to_numeric(downstream_df['交易次数'], errors='coerce')
    da = downstream_df.groupby('开票期间')['交易次数'].sum().reset_index()
    monthly_active_count = da['交易次数'].mean()

    da['开票期间'] = pd.to_datetime(da['开票期间']).dt.to_period('M')
    da.set_index('开票期间', inplace=True)

    # 3. 生成“标准时间轴”
    # 从数据的最早月份开始，到最晚月份结束，频率为'MS'(Month Start)
    start_date = da.index.min()
    end_date = da.index.max()
    all_months = pd.period_range(start=start_date, end=end_date, freq='M')

    # 4. 重新索引 (Reindex)
    # 这一步是关键：它会强制 da 按照 all_months 排列，不存在的月份会出现 NaN
    da_full = da.reindex(all_months)

    # 5. 检查是否有缺失
    missing_months = da_full[da_full['交易次数'].isna()]

    # 6. 输出结果
    if missing_months.empty:
        missing_months_count = 0
    else:
        missing_months_count = len(missing_months)
    
    downstream_df['开票金额（不含税）'] = pd.to_numeric(downstream_df['开票金额（不含税）'], errors='coerce')
    data = downstream_df.groupby('开票月份')['开票金额（不含税）'].sum().reset_index()
    
    # 转换时间格式并排序
    data['date_obj'] = pd.to_datetime(data['开票月份'], format='%Y%m')
    data = data.sort_values('date_obj').reset_index(drop=True)

    cv = data.tail(12)['开票金额（不含税）'].std() / data.tail(12)['开票金额（不含税）'].mean()

    result = {
        '月均交易次数': monthly_active_count,
        '缺失月份数量': missing_months_count,
        '收入变异系数': cv
    }
   
    return result

def analyze_scale_metrics(metrics, res_dict):
    """
    根据计算出的指标生成经营规模分析总结。
    """
    kpze = res_dict.get('kpze', 0)
    type = kpze.get('统计类型', '未知')
    if type == '成熟期 (>24月)' or type == '成长期 (13-24月)':
        total_12 = metrics.get('近12个月总额', 0)
        growth_rate = metrics.get('年同比增长率', 0)
    else:
        total_12 = metrics.get('累计总金额', 0)
        growth_rate = metrics.get('环比增长率几何均值', 0)
    # # 提取关键指标
    # total_24 = metrics.get('近24个月总额', 0)
    # growth_rate = metrics.get('同比增长率', 0) if '同比增长率' in metrics else metrics.get('年同比增长率', 0)
    # new_customers = metrics.get('近12个月新增', 0)
    
    # 简单的分析逻辑
    growth_text = "高速增长" if growth_rate > 20 else "稳健增长" if growth_rate > 0 else "有所下滑"
    trend_text = "持续扩张" if total_12 > 0 else "起步阶段"
    
    summary = f"企业经营规模处于{trend_text}态势，近12个月开票总额达{total_12:,.2f}元，"
    summary += f"年同比增长率为{growth_rate/100:.2%}，表现为{growth_text}。"
    
    return summary


##财务状况 使用子表“财务指标信息”
def calculate_finance(finance_df):

    if finance_df is None or finance_df.empty:
        return {}
    
    finance_df['所属期起'] = pd.to_datetime(finance_df['所属期起'], errors='coerce')
    finance_df['所属期至'] = pd.to_datetime(finance_df['所属期至'], errors='coerce')
    
    condition = (finance_df['所属期起'].dt.month == 1) & (finance_df['所属期起'].dt.day == 1) & \
            (finance_df['所属期至'].dt.month == 12) & (finance_df['所属期至'].dt.day == 31)

    # 3. 执行筛选
    data = finance_df[condition]
    data = data.sort_values(by='所属期至',ascending = False)
    if len(data) == 0:
        return {} # 或者返回一个全为0或None的字典
    # data['营业收入'] = data['营业收入'] / 10000
    # data['净利润'] = data['净利润'] / 10000
    # data['营业成本'] = data['营业成本'] / 10000


    if len(data) == 1:
        operating_revenue = data.iloc[0]['营业收入'] / 10000
        net_profit = data.iloc[0]['净利润'] / 10000
        gross_profit_margin = (data.iloc[0]['营业收入'] - data.iloc[0]['营业成本']) / data.iloc[0]['营业收入'] * 100
        net_profit_margin = net_profit / operating_revenue * 100
        opening_net_assets = data.iloc[0]['实收资本（或股本）'] + data.iloc[0]['所有者权益（或股东权益）合计'] - data.iloc[0]['未分配利润']
        closing_net_assets = data.iloc[0]['所有者权益（或股东权益）合计']
        average_net_assets = (opening_net_assets + closing_net_assets) / 2
        roe = net_profit / average_net_assets * 100

        debt_to_asset_ratio = data.iloc[0]['负债合计'] / data.iloc[0]['资产合计'] * 100
        current_ratio = data.iloc[0]['流动资产合计'] / data.iloc[0]['流动负债合计']
        accounts_receivable_turnover_ratio = operating_revenue / data.iloc[0]['应收账款'] if data.iloc[0]['应收账款'] != 0 else 0
        inventory_turnover_ratio = operating_revenue / data.iloc[0]['存货'] if data.iloc[0]['存货'] != 0 else 0

        cfo = data.iloc[0]['经营活动产生的现金流量净额小计'] / 10000
        cfi = data.iloc[0]['投资活动产生的现金流量净额小计'] / 10000
        cff = data.iloc[0]['筹资活动产生的现金流量净额小计'] / 10000

        result_dict = {
            '营业收入': operating_revenue,
            '营业收入同比增长':0,
            '净利润': net_profit,
            '净利润同比增长':0,
            '毛利率': gross_profit_margin,
            '净利率': net_profit_margin,
            'ROE': roe,
            '资产负债率': debt_to_asset_ratio,
            '流动比率': current_ratio,
            '应收账款周转': accounts_receivable_turnover_ratio,
            '存货周转': inventory_turnover_ratio,
            '经营活动': cfo,
            '投资活动': cfi,
            '筹资活动': cff,
        }

        return result_dict
    
    elif len(data) >= 2:
        operating_revenue = data.iloc[0]['营业收入'] / 10000
        operating_revenue_increase_ratio = (data.iloc[1]['营业收入'] - data.iloc[0]['营业收入']) / data.iloc[0]['营业收入']
        net_profit = data.iloc[0]['净利润'] / 10000
        net_profit_increase_ratio = (data.iloc[1]['净利润'] - data.iloc[0]['净利润']) / data.iloc[0]['净利润']
        gross_profit_margin = (data.iloc[0]['营业收入'] - data.iloc[0]['营业成本']) / data.iloc[0]['营业收入'] * 100
        net_profit_margin = net_profit / operating_revenue * 100
        opening_net_assets = data.iloc[0]['实收资本（或股本）'] + data.iloc[0]['所有者权益（或股东权益）合计'] - data.iloc[0]['未分配利润']
        closing_net_assets = data.iloc[0]['所有者权益（或股东权益）合计']
        average_net_assets = (opening_net_assets + closing_net_assets) / 2
        roe = net_profit / average_net_assets * 100

        debt_to_asset_ratio = data.iloc[0]['负债合计'] / data.iloc[0]['资产合计'] * 100
        current_ratio = data.iloc[0]['流动资产合计'] / data.iloc[0]['流动负债合计']
        accounts_receivable_turnover_ratio = operating_revenue / data.iloc[0]['应收账款'] if data.iloc[0]['应收账款'] != 0 else 0
        inventory_turnover_ratio = operating_revenue / data.iloc[0]['存货'] if data.iloc[0]['存货'] != 0 else 0

        cfo = data.iloc[0]['经营活动产生的现金流量净额小计'] / 10000
        cfi = data.iloc[0]['投资活动产生的现金流量净额小计'] / 10000
        cff = data.iloc[0]['筹资活动产生的现金流量净额小计'] / 10000

        result_dict = {
            '营业收入': operating_revenue,
            '营业收入同比增长':operating_revenue_increase_ratio,
            '净利润': net_profit,
            '净利润同比增长':net_profit_increase_ratio,
            '毛利率': gross_profit_margin,
            '净利率': net_profit_margin,
            'ROE': roe,
            '资产负债率': debt_to_asset_ratio,
            '流动比率': current_ratio,
            '应收账款周转': accounts_receivable_turnover_ratio,
            '存货周转': inventory_turnover_ratio,
            '经营活动': cfo,
            '投资活动': cfi,
            '筹资活动': cff,
        }

def analyze_finance_metrics(res_dict):
    """
    根据财务指标生成财务状况分析总结。
    """
    finance_dict = res_dict.get('finance_data', {})
    if not finance_dict:
        return "暂无财务数据可供分析。"
        
    profit_margin = finance_dict.get('净利率', 0)
    roe = finance_dict.get('ROE', 0)
    debt_ratio = finance_dict.get('资产负债率', 0)
    cfo = finance_dict.get('经营活动', 0)

    # 分析逻辑
    profit_text = "盈利能力强劲" if profit_margin > 15 else "盈利能力稳定" if profit_margin > 5 else "盈利能力承压"
    roe_text = "股东回报高" if roe > 20 else "股东回报良好" if roe > 10 else "股东回报一般"
    cash_text = "现金流充裕" if cfo > 0 else "存在资金占用压力"
    
    summary = f"财务状况显示企业{profit_text}（净利率{profit_margin:.1f}%），{roe_text}（ROE {roe:.1f}%）。"
    summary += f" 经营活动现金流为{cfo:,.2f}元，{cash_text}。"
    
    return summary

# --- 3. 供应链分析 (对应第4页) ---
def calculate_supply_chain(upstream_df, downstream_df):
    """
    计算供应链指标。
    :param upstream_df: 供应链数据 - 上游开票汇总信息 (DataFrame)
    :param downstream_df: 供应链数据 - 下游开票汇总信息 (DataFrame)
    """
    result = { "客户生态": {}, "供应商生态": {} }

    # --- 客户生态 (下游开票汇总信息) ---
    if downstream_df is not None and not downstream_df.empty:
        downstream_df['开票金额（不含税）'] = pd.to_numeric(downstream_df['开票金额（不含税）'], errors='coerce')
        # 1. 大客户依赖度 (前三大客户占比)
        # 假设列名：'购方名称', '开票金额（不含税）'
        try:
            total_sales = downstream_df['开票金额（不含税）'].sum()
            top3_sales = downstream_df.groupby('购方名称')['开票金额（不含税）'].sum().nlargest(1).sum()
            concentration = (top3_sales / total_sales * 100) if total_sales > 0 else 0
            result["客户生态"]["大客户依赖度"] = f"{concentration:.1f}%"
        except Exception as e:
            result["客户生态"]["大客户依赖度"] = "计算错误"

        # 2. 客户流失率 (近12个月无交易视为流失)
        try:
            downstream_df['date_obj'] = pd.to_datetime(downstream_df['开票月份'], format='%Y%m', errors='coerce')
            max_date = downstream_df['date_obj'].max()
            recent_12m = max_date - pd.DateOffset(months=12)
            
            # 近12个月有交易的客户
            active_recent = set(downstream_df[downstream_df['date_obj'] >= recent_12m]['购方名称'])
            # 历史所有客户
            all_customers = set(downstream_df['购方名称'])
            
            # 流失客户 = 历史客户 - 近期活跃客户
            lost = all_customers - active_recent
            churn_rate = (len(lost) / len(all_customers)) * 100 if all_customers else 0
            result["客户生态"]["客户流失率"] = f"{churn_rate:.1f}%"
        except:
            result["客户生态"]["客户流失率"] = "计算错误"

        # 3. 近12月新增客户
        try:
            # 简单逻辑：近12个月出现的客户总数
            recent_customers = downstream_df[downstream_df['date_obj'] >= recent_12m]['购方名称'].nunique()
            result["客户生态"]["近12月新增客户"] = recent_customers
        except:
            result["客户生态"]["近12月新增客户"] = 0

        # 4. 客户粘性指数 (交易频次的标准差/均值，越低越稳定)
        try:
            # 按客户和月份分组
            monthly_freq = downstream_df.groupby(['购方名称', downstream_df['date_obj'].dt.to_period('M')]).size()
            avg_freq = monthly_freq.groupby('购方名称').mean()
            # 变异系数
            stickiness = avg_freq.std() / avg_freq.mean() if avg_freq.mean() > 0 else 999
            result["客户生态"]["客户粘性指数"] = f"{stickiness:.2f}"
        except:
            result["客户生态"]["客户粘性指数"] = "计算错误"
        
        # 5. 客户集中度 (修改为：前五大客户销售额占比之和)
        # 逻辑：计算销售额排名前5的客户，其销售额总和占公司总销售额的比例。
        try:
            # 1. 计算每个客户的总销售额
            sales_by_cust = downstream_df.groupby('购方名称')['开票金额（不含税）'].sum()
            
            # 2. 计算公司总销售额
            total_sales = sales_by_cust.sum()
            
            if total_sales > 0:
                # 3. 对销售额进行降序排序，并取前5名
                top_5_sales = sales_by_cust.sort_values(ascending=False).head(5).sum()
                
                # 4. 计算占比 (结果为 0 到 1 之间的小数，例如 0.45)
                concentration_ratio = top_5_sales / total_sales
                
                # 【关键点】：直接存入纯数字，方便后续格式化
                # 如果你想存百分数数值（如45.0），请乘以100；
                # 如果你想存比率（如0.45），则直接存入。
                # 根据你之前的截图 (45%)，建议乘以 100 存储：
                result["客户生态"]["客户集中度"] = concentration_ratio * 100
                
            else:
                result["客户生态"]["客户集中度"] = 0.0
        
        except Exception as e:
            # 发生错误时存入 0.0，防止程序崩溃
            result["客户生态"]["客户集中度"] = 0.0
                    
    else:
        result["客户生态"] = {"数据状态": "下游数据为空，无法计算"}

    # --- 供应商生态 (上游开票汇总信息) ---
    if upstream_df is not None and not upstream_df.empty:
        upstream_df['开票金额（不含税）'] = pd.to_numeric(upstream_df['开票金额（不含税）'], errors='coerce')
        # 1. 供应商集中度 (前五大供应商采购占比)
        try:
            total_pur = upstream_df['开票金额（不含税）'].sum()
            top5_pur = upstream_df.groupby('销方名称')['开票金额（不含税）'].sum().nlargest(5).sum()
            sup_concen = (top5_pur / total_pur * 100) if total_pur > 0 else 0
            result["供应商生态"]["供应商集中度"] = f"{sup_concen:.1f}%"
        except:
            result["供应商生态"]["供应商集中度"] = "计算错误"

        # 2. 供应商稳定性 (供应商数量变化率)
        try:
            upstream_df['date_obj'] = pd.to_datetime(upstream_df['开票月份'], format='%Y%m', errors='coerce')
            monthly_cnt = upstream_df.groupby(upstream_df['date_obj'].dt.to_period('M'))['销方名称'].nunique()
            if len(monthly_cnt) > 1:
                # 计算月度变动率的标准差，越小越稳定
                stability_score = monthly_cnt.pct_change().std()
                result["供应商生态"]["供应商稳定性"] = f"波动系数{stability_score:.2f}"
            else:
                result["供应商生态"]["供应商稳定性"] = "数据不足"
        except:
            result["供应商生态"]["供应商稳定性"] = "计算错误"
        
        # 3. 上游行业多样性个数
        # 逻辑：统计供应商涉及的不同行业分类的数量，数量越多说明供应链来源越多元化
        try:
            # 假设上游数据中包含行业分类的列名为 '销方行业' 或 '行业分类'
            # 请根据你实际的数据列名修改下方的列名
            industry_col = '销方行业代码' 
            
            if industry_col in upstream_df.columns:
                # 计算去重后的行业数量
                diversity_count = upstream_df[industry_col].nunique()
                result["供应商生态"]["上游行业多样性个数"] = diversity_count
            else:
                result["供应商生态"]["上游行业多样性个数"] = "无行业数据"
        except Exception as e:
            result["供应商生态"]["上游行业多样性个数"] = "计算错误"
            
    else:
        result["供应商生态"] = {"数据状态": "上游数据为空，无法计算"}


    return result

def analyze_supply_chain_metrics(res_dict):
    """
    生成供应链分析总结。
    """
    supply_dict = res_dict.get('supply_data', {})
    # 简单的规则判断
    customer_dep = supply_dict.get("客户生态", {}).get("大客户依赖度", "0%")
    supplier_dep = supply_dict.get("供应商生态", {}).get("供应商集中度", "0%")
    
    # 提取数字
    cust_num = float(re.sub(r'[^0-9.]', '', customer_dep))
    supp_num = float(re.sub(r'[^0-9.]', '', supplier_dep))
    
    summary = "供应链结构健康。"
    if cust_num < 20:
        summary += " 客户分布分散，对单一客户依赖度低。"
    else:
        summary += f" 注意：前三大客户贡献了{cust_num}%的销售额，存在一定的大客户依赖风险。"
        
    if supp_num < 50:
        summary += " 供应商来源多元化，采购渠道稳定。"
    else:
        summary += f" 供应商集中度较高（前5名占比{supp_num}%），需关注供应链中断风险。"
        
    return summary

# --- 4. 税务合规 (对应第5页) ---
def calculate_tax_compliance(basic_info_df, arrears_df, violations_df, kp_summary_df):
    """
    计算税务合规指标 (精细化子表控制)。
    """
    result = {}

    # 1. 纳税人信用等级 (基本信息)
    if basic_info_df is not None and not basic_info_df.empty:
        result['纳税人信用等级'] = basic_info_df.iloc[0].get('纳税人信用等级', '无数据')
    else:
        result['纳税人信用等级'] = '基本信息缺失'

    # 2. 欠税余额 (欠税信息)
    # 若子表为空，显示无此信息
    if arrears_df is None or arrears_df.empty:
        result['欠税余额'] = "无欠税信息表"
    else:
        try:
            # 假设列名是 '欠税金额' 或 '金额'
            amount_col = '欠税金额' if '欠税金额' in arrears_df.columns else arrears_df.columns[-1]
            total_arrears = arrears_df[amount_col].sum()
            result['欠税余额'] = f"{total_arrears:,.2f} 元"
        except:
            result['欠税余额'] = "求和计算错误"

    # 3. 风险评估 - 违法行为记录
    if violations_df is None or violations_df.empty:
        result['违规记录数量'] = "无违法信息表"
        result['最新违规状态'] = "N/A"
    else:
        try:
            violation_count = len(violations_df)
            # 尝试获取最新一条的处理状态
            latest_status = violations_df.iloc[-1].get('处理结果', '待处理') 
            result['违规记录数量'] = f"{violation_count} 条"
            result['最新违规状态'] = latest_status
        except:
            result['违规记录数量'] = "读取异常"

    # 4. 风险评价 - 税务信用 (基于开票汇总信息)
    if kp_summary_df is None or kp_summary_df.empty:
        result['红冲金额占比'] = "无开票汇总表"
        result['作废金额占比'] = "无开票汇总表"
    else:
        try:
            # --- 关键修正：根据 Excel 实际列名和逻辑计算 ---

            # 1. 获取列名（根据截图2，列名可能包含空格或括号）
            col_amt_net = '开票金额（不含税）(广东、上海、四川可能为空)' # 列 H
            col_amt_void_gross = '废票金额（含税）' # 列 D
            col_amt_void_net = '废票金额（不含税）' # 截图中未显示此列，假设为空或不存在

            # 2. 数据清洗：确保金额列是数字，且处理空值
            # 将红冲的负数转为正数用于计算“规模”，但在计算占比时要区分正负
            kp_summary_df[col_amt_net] = pd.to_numeric(kp_summary_df[col_amt_net], errors='coerce').fillna(0)

            # 3. 计算总开票规模（分母）
            # 注意：截图显示红冲金额为负数。计算“总规模”时通常指业务发生的总流水，应取绝对值
            total_amt_abs = kp_summary_df[col_amt_net].abs().sum()

            if total_amt_abs == 0:
                result['红冲金额占比'] = "0.00%"
                result['作废金额占比'] = "0.00%"
            else:
                # 4. 计算红冲金额（分子）
                # 逻辑：筛选出金额小于0的行，取其绝对值求和
                red_amt = kp_summary_df[kp_summary_df[col_amt_net] < 0][col_amt_net].abs().sum()
                red_ratio = (red_amt / total_amt_abs) * 100
                result['红冲金额占比'] = f"{red_ratio:.2f}%"

                # 5. 计算作废金额（分子）
                # 逻辑：截图有专门的“废票金额（含税）”列。
                # 为了严谨，如果存在不含税废票列则用不含税，否则用含税列（会略微高估占比，但比0好）
                void_amt = 0

                # 尝试查找不含税废票列（如果Excel里有但截图没截到）
                if '废票金额（不含税）' in kp_summary_df.columns:
                    void_amt = kp_summary_df['废票金额（不含税）'].sum()
                elif col_amt_void_gross in kp_summary_df.columns:
                    # 如果没有不含税列，使用含税列，但最好做一个简单的税率折算（假设平均税率13%或根据数据推算）
                    # 这里为了简单直接用含税金额，或者你可以尝试用 (废票含税 / 开票含税) * 开票不含税 来估算
                    gross_void = pd.to_numeric(kp_summary_df[col_amt_void_gross], errors='coerce').fillna(0).sum()

                    # 估算逻辑：(废票含税 / 总开票含税) * 总开票不含税
                    # 这样能保证分子分母口径一致
                    col_amt_gross = '开票金额（含税）' # 列 I
                    if col_amt_gross in kp_summary_df.columns:
                        total_amt_gross = kp_summary_df[col_amt_gross].sum()
                        if total_amt_gross > 0:
                            # 估算不含税的废票金额
                            void_amt = (gross_void / total_amt_gross) * total_amt_abs

                void_ratio = (void_amt / total_amt_abs) * 100
                result['作废金额占比'] = f"{void_ratio:.2f}%"

        except Exception as e:
            print(f"计算风险指标出错: {e}")
            result['红冲金额占比'] = "计算错误"
            result['作废金额占比'] = "计算错误"

    return result

def analyze_tax_metrics(res_dict):
    """
    生成税务合规分析总结。
    """
    tax_dict = res_dict.get('tax_data', {})
    credit_level = tax_dict.get('纳税人信用等级', '无')
    arrears = tax_dict.get('欠税余额', '无')
    violations = tax_dict.get('违规记录数量', '0')
    
    summary = f"税务信用评级为{credit_level}级。"
    
    if "无欠税" in arrears or "0" in arrears:
        summary += " 无欠税余额，"
    else:
        summary += f" 存在欠税余额{arrears}，"
        
    if "无违规" in violations:
        summary += "且无行政处罚记录，税务合规性极佳。"
    else:
        summary += f"近期存在{violations}的税务违规记录，需关注合规风险。"
        
    return summary

# --- 5. 创新能力 (对应第6页) ---
def calculate_innovation(patent_df, finance_df, tags_df):
    """
    计算创新指标
    数据源：
    - 专利数据 -> 专利信息
    - 财务数据 -> 财务指标信息 (用于算研发占比)
    - 标签数据 -> 企业标签
    """
    result = {"知识产权清单": {}, "研发投入与政策": {}}
    
    # --- A. 知识产权 (基于 专利信息) ---
    if patent_df is not None and not patent_df.empty:
        try:
            # 模糊查找类型列
            type_col = None
            for col in patent_df.columns:
                if '类型' in col or '类别' in col:
                    type_col = col
                    break
            
            if type_col:
                result["知识产权清单"]["发明专利"] = len(patent_df[patent_df[type_col] == '发明'])
                result["知识产权清单"]["实用新型"] = len(patent_df[patent_df[type_col] == '实用新型'])
                result["知识产权清单"]["软著"] = len(patent_df[patent_df[type_col] == '软件著作权'])
            else:
                result["知识产权清单"]["总数"] = len(patent_df)
        except:
            result["知识产权清单"] = "解析失败"
    else:
        result["知识产权清单"] = "无专利数据"
    
    # --- B. 研发投入 (基于 财务指标信息) ---
    # 逻辑：从财务表中找“研发费用”列
    rd_ratio_val = 0
    if finance_df is not None and not finance_df.empty:
        try:
            revenue = finance_df.iloc[0].get('营业收入', 0)
            rd_expense = 0
            
            # 查找研发费用列
            for col in finance_df.columns:
                if '研发' in str(col):
                    rd_expense = finance_df.iloc[0][col]
                    break
            
            if revenue > 0:
                rd_ratio_val = (rd_expense / revenue) * 100
            
            result["研发投入与政策"]["研发费用营收比"] = f"{rd_ratio_val:.2f}%"
            result["研发投入与政策"]["研发费用"] = rd_expense # 存数值供评分用
        except:
            result["研发投入与政策"]["研发费用营收比"] = "计算失败"
    else:
        result["研发投入与政策"]["研发费用营收比"] = "无财务数据"

    # --- C. 政策标签 (基于 企业标签) ---
    if tags_df is not None and not tags_df.empty:
        try:
            # 1. 明确指定列名
            target_col = 'tags_name_list'

            # 检查列是否存在
            if target_col in tags_df.columns:
                all_tags = []

                # 2. 遍历该列，处理嵌套列表结构
                # 截图1显示数据格式为 [['标签A', '标签B'], ['标签C']]
                for item in tags_df[target_col].dropna():
                    if isinstance(item, list):
                        # 如果是列表，将其展平并添加到总列表中
                        # 同时去除空白字符
                        all_tags.extend([str(tag).strip() for tag in item if str(tag).strip()])
                    elif isinstance(item, str):
                        # 防止数据不统一，如果是字符串直接添加
                        all_tags.append(item.strip())

                # 3. 去重（保持原始顺序）
                unique_tags = list(dict.fromkeys(all_tags))

                # 4. 取前5个标签并用逗号连接
                if unique_tags:
                    result["可享政策"] = ", ".join(unique_tags[:5])
                else:
                    result["可享政策"] = "无有效标签"
            else:
                result["可享政策"] = f"列名错误: 找不到 {target_col}"

        except Exception as e:
            result["可享政策"] = f"解析错误: {str(e)}"
    else:
        result["可享政策"] = "无标签数据"
    
    return result

def analyze_innovation_metrics(res_dict):
    """
    生成创新能力分析总结。
    """
    inno_dict = res_dict.get('inno_data', {})
    # 尝试从字典中获取研发费用营收比
    rd_ratio_str = "0%"
    rd_section = inno_dict.get("研发投入与政策", {})
    
    # 优先尝试获取我们刚刚存入的数值
    if isinstance(rd_section, dict):
        # 先尝试获取我们存入的原始数值
        rd_ratio_val = rd_section.get("研发费用")
        if isinstance(rd_ratio_val, (int, float)):
            rd_ratio = rd_ratio_val
        else:
            # 如果没有原始数值，则从字符串中提取
            rd_ratio_str = rd_section.get("研发费用营收比", "0%")
            rd_ratio = float(re.sub(r'[^0-9.]', '', rd_ratio_str))
    else:
        rd_ratio = 0.0

    # 计算知识产权总数
    ip_count = 0
    ip_dict = inno_dict.get("知识产权清单", {})
    if isinstance(ip_dict, dict):
        for k, v in ip_dict.items():
            if isinstance(v, int):
                ip_count += v

    # 生成总结
    if rd_ratio > 0.2:
        summary = f"企业具备较强创新能力，研发投入占比达{rd_ratio:.1f}%, "
    elif rd_ratio > 0.1:
        summary = f"企业具备一般创新能力，研发投入占比达{rd_ratio:.1f}%, "
    else:
        summary = f"企业创新能力体现不足，研发投入占比达{rd_ratio:.1f}%, "

    summary += f"拥有各类知识产权合计{ip_count}项。"
    
    return summary

# # --- 6. 综合评分 (对应第1页) ---
# def calculate_overall_score(scale_metrics, finance_dict, supply_dict, tax_dict, inno_dict):
#     """
#     计算五大维度的评分和综合评级。
#     """
#     scores = {
#         "经营规模与成长": 0,
#         "经营稳定性与质量": 0,
#         "财务健康度": 0,
#         "税务与合规信用": 0,
#         "创新与产业潜力": 0
#     }
    
#     # 1. 经营规模与成长 (30%权重)
#     growth_rate = scale_metrics.get('同比增长率', 0) if '同比增长率' in scale_metrics else scale_metrics.get('年同比增长率', 0)
#     total_24 = scale_metrics.get('近24个月总额', 0)
#     score = 60 # 基础分
#     if growth_rate > 0.2: 
#         score += 25 
#     elif growth_rate > 0.1: 
#         score += 20 
#     elif growth_rate > 0: 
#         score += 10 
#     elif growth_rate > -0.1: 
#         score += 5  # 微弱负增长，给点面子分
#     else: 
#         score -= 10 # 严重负增长，扣分
#     scores["经营规模与成长"] = min(score, 100)
    
#     # 2. 经营稳定性与质量 (20%权重)
#     # 基于活跃度指标 (假设从 scale_metrics 获取)
#     # 这里简化
#     scores["经营稳定性与质量"] = 80
    
#     # 3. 财务健康度 (20%权重)
#     profit_margin = finance_dict.get('净利率', 0)
#     debt_ratio = finance_dict.get('资产负债率', 100)
#     if profit_margin > 10 and debt_ratio < 60:
#         scores["财务健康度"] = 90
#     elif profit_margin > 5 and debt_ratio < 70:
#         scores["财务健康度"] = 75
#     else:
#         scores["财务健康度"] = 60
    
#     # 4. 税务与合规信用 (20%权重)
#     credit_level = tax_dict.get('纳税人信用等级', 'C')
#     violation_count = tax_dict.get('违规记录数量', '0 条')
#     if 'A' in credit_level and '无' in violation_count:
#         scores["税务与合规信用"] = 95
#     elif 'B' in credit_level:
#         scores["税务与合规信用"] = 80
#     else:
#         scores["税务与合规信用"] = 60
    
#     red_ratio_str = tax_dict.get('红冲金额占比', '0%')
#     red_ratio_val = float(re.sub(r'[^0-9.]', '', red_ratio_str))

#     # ... (信用等级判断) ...
#     if red_ratio_val > 5: # 红冲过高，直接降级
#         scores["税务与合规信用"] = max(scores["税务与合规信用"] - 20, 60)
    
#     # 5. 创新与产业潜力 (10%权重)
#     # 从 inno_dict 中提取研发投入占比
#     rd_ratio = 0.0
#     rd_section = inno_dict.get("研发投入与政策", {})
    
#     if isinstance(rd_section, dict):
#         # 优先获取存储的数值
#         rd_ratio_val = rd_section.get("_rd_ratio_value")
#         if isinstance(rd_ratio_val, (int, float)):
#             rd_ratio = rd_ratio_val
#         else:
#             # 如果没有数值，则尝试从字符串中提取
#             rd_ratio_str = rd_section.get("研发费用营收比", "0%")
#             rd_ratio = float(re.sub(r'[^0-9.]', '', rd_ratio_str))

#     if rd_ratio > 5:
#         scores["创新与产业潜力"] = 90
#     elif rd_ratio > 3:
#         scores["创新与产业潜力"] = 75
#     else:
#         scores["创新与产业潜力"] = 60
    
#     # 综合总分
#     final_score = (
#         scores["经营规模与成长"] * 0.3 +
#         scores["经营稳定性与质量"] * 0.2 +
#         scores["财务健康度"] * 0.2 +
#         scores["税务与合规信用"] * 0.2 +
#         scores["创新与产业潜力"] * 0.1
#     )
    
#     # 评级逻辑
#     if final_score >= 85:
#         rating = "A级"
#     elif final_score >= 70:
#         rating = "B级"
#     else:
#         rating = "C级"
    
#     return {
#         "scores": scores,
#         "final_score": final_score,
#         "rating": rating
#     }

def calculate_overall_score(scale_metrics, finance_dict, supply_dict, tax_dict, inno_dict):
    """
    计算五大维度的评分和综合评级。
    """
    scores = {
        "经营规模与成长": 0,
        "经营稳定性与质量": 0,
        "财务健康度": 0,
        "税务与合规信用": 0,
        "创新与产业潜力": 0
    }
    
    # 辅助函数：安全转换为浮点数
    def safe_float(value, default=0):
        if value is None or value == '':
            return default
        try:
            return float(value)
        except:
            return default
    
    # 1. 经营规模与成长 (30%权重)
    growth_rate = scale_metrics.get('同比增长率', 0) if '同比增长率' in scale_metrics else scale_metrics.get('年同比增长率', 0)
    growth_rate = safe_float(growth_rate)
    total_24 = safe_float(scale_metrics.get('近24个月总额', 0))
    
    score = 60  # 基础分
    if growth_rate > 0.2: 
        score += 25 
    elif growth_rate > 0.1: 
        score += 20 
    elif growth_rate > 0: 
        score += 10 
    elif growth_rate > -0.1: 
        score += 5
    else: 
        score -= 10
    scores["经营规模与成长"] = min(max(score, 0), 100)  # 限制在0-100之间
    
    # 2. 经营稳定性与质量 (20%权重)
    # 基于活跃度指标，默认给75分
    scores["经营稳定性与质量"] = 75
    
    # 3. 财务健康度 (20%权重)
    if finance_dict and isinstance(finance_dict, dict):
        profit_margin = safe_float(finance_dict.get('净利率', 0))
        debt_ratio = safe_float(finance_dict.get('资产负债率', 100))
        if profit_margin > 10 and debt_ratio < 60:
            scores["财务健康度"] = 90
        elif profit_margin > 5 and debt_ratio < 70:
            scores["财务健康度"] = 75
        else:
            scores["财务健康度"] = 60
    else:
        scores["财务健康度"] = 50  # 无财务数据时给基础分
    
    # 4. 税务与合规信用 (20%权重)
    if tax_dict and isinstance(tax_dict, dict):
        credit_level = tax_dict.get('纳税人信用等级', 'C')
        violation_count = tax_dict.get('违规记录数量', '0 条')
        
        if 'A' in str(credit_level) and ('无' in str(violation_count) or '0' in str(violation_count)):
            scores["税务与合规信用"] = 95
        elif 'B' in str(credit_level):
            scores["税务与合规信用"] = 80
        else:
            scores["税务与合规信用"] = 60
        
        # 红冲金额占比检查
        red_ratio_str = tax_dict.get('红冲金额占比', '0%')
        try:
            red_ratio_val = float(str(red_ratio_str).replace('%', ''))
            if red_ratio_val > 5:
                scores["税务与合规信用"] = max(scores["税务与合规信用"] - 20, 50)
        except:
            pass
    else:
        scores["税务与合规信用"] = 60
    
    # 5. 创新与产业潜力 (10%权重)
    if inno_dict and isinstance(inno_dict, dict):
        rd_ratio = 0.0
        rd_section = inno_dict.get("研发投入与政策", {})
        
        if isinstance(rd_section, dict):
            rd_ratio_val = rd_section.get("_rd_ratio_value")
            if rd_ratio_val is not None:
                rd_ratio = safe_float(rd_ratio_val)
            else:
                rd_ratio_str = rd_section.get("研发费用营收比", "0%")
                try:
                    rd_ratio = float(str(rd_ratio_str).replace('%', ''))
                except:
                    rd_ratio = 0
        
        if rd_ratio > 5:
            scores["创新与产业潜力"] = 90
        elif rd_ratio > 3:
            scores["创新与产业潜力"] = 75
        else:
            scores["创新与产业潜力"] = 60
    else:
        scores["创新与产业潜力"] = 50
    
    # 综合总分
    final_score = (
        scores["经营规模与成长"] * 0.3 +
        scores["经营稳定性与质量"] * 0.2 +
        scores["财务健康度"] * 0.2 +
        scores["税务与合规信用"] * 0.2 +
        scores["创新与产业潜力"] * 0.1
    )
    
    # 评级逻辑
    if final_score >= 85:
        rating = "A级"
    elif final_score >= 70:
        rating = "B级"
    elif final_score >= 60:
        rating = "C级"
    else:
        rating = "D级"
    
    return {
        "scores": scores,
        "final_score": final_score,
        "rating": rating
    }


# ==========================================
# ⚙️ 核心逻辑：总控分析函数
# ==========================================

def run_full_analysis(kp_df, finance_df=None, upstream_df=None, downstream_df=None, patent_df=None, basic_info_df=None, arrears_df=None, violations_df=None, tags_df=None):
    """
    全维度企业经营分析主控函数 (已加入综合评分)
    """
    
    # 初始化结果字典
    result = {
        "summary_text": "",
        "kpze": {},
        "kpkh": {},
        "yjkp": {},
        "hydzb": {},
        "charts_data": {},
        "details": [],
        "scores": {},
        "total_score": 0,
        "rating": "未知",
        "enterprise_name": ""
    }
    # --- 0. 获取企业名称 ---
    if basic_info_df is not None and not basic_info_df.empty:
        try:
            if '纳税人名称' in basic_info_df.columns:
                result["enterprise_name"] = basic_info_df.iloc[0]['纳税人名称']
            else:
                result["enterprise_name"] = "企业"
        except Exception as e:
            print(f"获取企业名称出错: {e}")
            result["enterprise_name"] = "企业"
    else:
        result["enterprise_name"] = "企业"

    # --- 1. 准备各模块指标数据 ---

    # A. 规模指标 (开票总额) - 来源于 calculate_kp_metrics_fixed
    scale_metrics = {}
    if not downstream_df.empty:
        try:
            scale_metrics = calculate_kp_metrics_fixed(downstream_df)
            # 写入结果，供前端显示
            result["kpze"] = scale_metrics
        except Exception as e:
            print(f"计算规模指标出错: {e}")

    # B. 客户指标 - 来源于 get_customer_profile
    customer_metrics = {}
    if not downstream_df.empty:
        try:
            customer_metrics = get_customer_profile(downstream_df)
            result["kpkh"] = customer_metrics
        except Exception as e:
            print(f"计算客户指标出错: {e}")

    # C. 月均开票 - 来源于 calculate_kp_metrics_complete
    monthly_metrics = {}
    if not downstream_df.empty:
        try:
            monthly_metrics = calculate_kp_metrics_complete(downstream_df)
            result["yjkp"] = monthly_metrics
        except Exception as e:
            print(f"计算月均指标出错: {e}")

    # D. 活跃度指标 - 来源于 calculate_activate_metrics
    activate_metrics = {}
    if not downstream_df.empty:
        try:
            activate_metrics = calculate_activate_metrics(downstream_df)
            result["hydzb"] = activate_metrics
        except Exception as e:
            print(f"计算活跃度指标出错: {e}")

    # E. 财务指标 (截图2) - 来源于 calculate_finance
    finance_dict = {}
    if finance_df is not None and not finance_df.empty:
        try:
            finance_dict = calculate_finance(finance_df)
            # 将财务数据写入 result，方便前端取值
            result["finance_data"] = finance_dict
        except Exception as e:
            print(f"计算财务指标出错: {e}")

    # F. 供应链指标 (截图3) - 来源于 calculate_supply_chain
    supply_dict = {}
    if upstream_df is not None and downstream_df is not None:
        try:
            supply_dict = calculate_supply_chain(upstream_df, downstream_df)
            result["supply_data"] = supply_dict
        except Exception as e:
            print(f"计算供应链指标出错: {e}")

    # G. 税务指标 (截图4) - 来源于 calculate_tax_compliance
    tax_dict = {}
    try:
        tax_dict = calculate_tax_compliance(basic_info_df, arrears_df, violations_df, kp_df)
        result["tax_data"] = tax_dict
    except Exception as e:
        print(f"计算税务指标出错: {e}")

    # H. 创新指标 (截图5) - 来源于 calculate_innovation
    inno_dict = {}
    if patent_df is not None:
        try:
            inno_dict = calculate_innovation(patent_df, finance_df, tags_df)
            result["inno_data"] = inno_dict
        except Exception as e:
            print(f"计算创新指标出错: {e}")

    # --- 2. 调用综合评分函数 (截图6) ---
    try:
        score_result = calculate_overall_score(
            scale_metrics,
            finance_dict,
            supply_dict,
            tax_dict,
            inno_dict
        )
        result["scores"] = score_result.get("scores", {})
        result["total_score"] = round(score_result.get("final_score", 0), 1)
        result["rating"] = score_result.get("rating", "未知")
    except Exception as e:
        print(f"综合评分计算错误: {e}")
    
        # --- 4. 生成各维度分析总结文本 ---
    summary_parts = []
    
    # 经营规模分析总结
    try:
        scale_summary = analyze_scale_metrics(scale_metrics, result)
        summary_parts.append(f"【经营规模】{scale_summary}")
    except Exception as e:
        print(f"生成规模总结出错: {e}")
    
    # 财务状况分析总结
    try:
        finance_summary = analyze_finance_metrics(result)
        summary_parts.append(f"【财务状况】{finance_summary}")
    except Exception as e:
        print(f"生成财务总结出错: {e}")
    
    # 供应链分析总结
    try:
        supply_summary = analyze_supply_chain_metrics(result)
        summary_parts.append(f"【供应链】{supply_summary}")
    except Exception as e:
        print(f"生成供应链总结出错: {e}")
    
    # 税务合规分析总结
    try:
        tax_summary = analyze_tax_metrics(result)
        summary_parts.append(f"【税务合规】{tax_summary}")
    except Exception as e:
        print(f"生成税务总结出错: {e}")
    
    # 创新能力分析总结
    try:
        inno_summary = analyze_innovation_metrics(result)
        summary_parts.append(f"【创新能力】{inno_summary}")
    except Exception as e:
        print(f"生成创新总结出错: {e}")
    
    # 合并所有总结文本
    result["summary_text"] = "\n\n".join(summary_parts)

    # # --- 3. 准备图表数据 ---
    # if not kp_df.empty:
    #     try:
    #         # 动态获取金额列名，防止硬编码错误
    #         amount_col = '开票金额（不含税）'
    #         if amount_col not in kp_df.columns:
    #             amount_col = kp_df.columns[3] # 如果找不到，尝试取第4列（通常是金额）

    #         chart_df = kp_df.groupby('开票月份')[amount_col].sum().reset_index()
    #         chart_df.columns = ['月份', '金额']
    #         result["charts_data"]["sales_trend"] = chart_df
    #     except Exception as e:
    #         print(f"准备图表数据出错: {e}")

    return result