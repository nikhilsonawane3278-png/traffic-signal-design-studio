import io, math
from datetime import datetime
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

st.set_page_config(page_title='Traffic Signal Design Studio', page_icon='🚦', layout='wide', initial_sidebar_state='expanded')

# Workbook-derived reference data. The original workbook explicitly flags these values for verification.
VEHICLES = [
    'Two-wheeler (motorcycle/scooter)', 'Car / jeep / van', 'Auto-rickshaw (3-wheeler)',
    'Light commercial vehicle (LCV)', 'Bus / truck', 'Agricultural tractor-trailer',
    'Bicycle', 'Cycle-rickshaw', 'Horse-drawn vehicle', 'Hand cart'
]
IRC_LOW = [0.5, 1.0, 1.2, 1.4, 2.2, 4.0, 0.4, 1.5, 1.5, 2.0]
IRC_HIGH = [0.75, 1.0, 2.0, 2.0, 3.7, 5.0, 0.5, 2.0, 2.0, 3.0]
INDO_PCU = [0.4, 1.0, 0.5, 1.1, 1.6, 1.6, 0.3, 1.0, 1.5, 1.5]
IRC_WIDTHS = [3.0, 3.5, 4.0, 4.5, 5.0, 5.5]
IRC_SAT = [1850, 1890, 1950, 2250, 2550, 2990]
APPROACHES = ['North', 'East', 'South', 'West']
DEFAULT_COUNTS = [
    [600, 150, 70, 20, 12, 2, 25, 6, 0, 2],
    [700, 300, 110, 35, 30, 3, 35, 8, 0, 3],
    [500, 140, 60, 18, 10, 2, 22, 5, 0, 2],
    [800, 230, 90, 28, 22, 2, 30, 6, 0, 2],
]

st.markdown('''<style>
:root {--ink:#15243a;--muted:#66758b;--line:#e5ebf2;--blue:#1769aa;}
.block-container{padding-top:1.35rem;padding-bottom:3rem;max-width:1500px}
[data-testid="stSidebar"]{background:#f5f8fc;border-right:1px solid #e4eaf2}
.hero{background:linear-gradient(115deg,#102b46 0%,#164c73 55%,#167c89 100%);padding:26px 30px;border-radius:18px;color:white;margin-bottom:18px}
.hero h1{font-size:30px;font-weight:750;margin:0 0 7px 0;color:white}.hero p{margin:0;color:#dceaf5;font-size:14px}
.kpi{background:white;border:1px solid #e5ebf2;border-radius:14px;padding:16px 18px;box-shadow:0 3px 12px rgba(23,45,75,.04);min-height:108px}
.kpi-label{font-size:12px;color:#718096;font-weight:650;text-transform:uppercase;letter-spacing:.05em}.kpi-value{font-size:28px;font-weight:750;color:#17334f;margin-top:7px}.kpi-sub{font-size:12px;color:#7b8796;margin-top:2px}
.section-title{font-size:19px;font-weight:750;color:#18334e;margin:12px 0 8px 0}
.note{background:#fff8e8;border:1px solid #f2d89b;padding:12px 14px;border-radius:10px;color:#70521a;font-size:13px}
.small-muted{font-size:12px;color:#718096}
div[data-testid="stMetric"]{background:#fff;border:1px solid #e5ebf2;padding:12px 14px;border-radius:12px}
.stTabs [data-baseweb="tab"]{font-weight:650}
</style>''', unsafe_allow_html=True)


def ceil_to(value, increment):
    if increment <= 0: return value
    return math.ceil((value - 1e-10) / increment) * increment

def safe_div(a,b):
    return a/b if abs(b) > 1e-12 else 0.0

def los(delay):
    if delay is None or not math.isfinite(delay): return '—'
    if delay < 15: return 'A'
    if delay < 30: return 'B'
    if delay < 50: return 'C'
    if delay < 80: return 'D'
    if delay < 120: return 'E'
    return 'F'

def interpolate(x, xs, ys):
    if x <= xs[0]: return ys[0]
    if x >= xs[-1]: return ys[-1]
    for i in range(len(xs)-1):
        if xs[i] <= x <= xs[i+1]:
            return ys[i] + (x-xs[i])*(ys[i+1]-ys[i])/(xs[i+1]-xs[i])
    return ys[-1]

def compute(data):
    counts = data['counts']  # 4 x 10, approach-major
    widths, crossings = data['widths'], data['crossings']
    total_veh = [sum(x) for x in counts]
    shares = [[safe_div(counts[a][v], total_veh[a]) for v in range(10)] for a in range(4)]
    irc_factors = [[IRC_LOW[v] if shares[a][v] <= .05 else IRC_HIGH[v] if shares[a][v] >= .10 else IRC_LOW[v] + (IRC_HIGH[v]-IRC_LOW[v])*(shares[a][v]-.05)/.05 for v in range(10)] for a in range(4)]
    q_irc = [sum(counts[a][v]*irc_factors[a][v] for v in range(10)) for a in range(4)]
    q_indo = [sum(counts[a][v]*INDO_PCU[v] for v in range(10)) for a in range(4)]
    s_irc = [525*w if w > 5.5 else interpolate(w, IRC_WIDTHS, IRC_SAT) for w in widths]
    so = [630 if w < 7 else (1140-60*w if w <= 10.5 else 500) for w in widths]
    s_indo = [so[a]*widths[a]*data['fbb'][a]*data['ft'][a] for a in range(4)]
    y_irc = [safe_div(q_irc[a],s_irc[a]) for a in range(4)]
    y_indo = [safe_div(q_indo[a],s_indo[a]) for a in range(4)]
    ped = [data['walk_initial'] + crossings[a]/data['walk_speed'] for a in range(4)]
    amber, allred, startup = data['amber'], data['allred'], data['startup']
    inter = amber + allred
    min_green = data['min_green']
    increment = data['increment']
    L = 4*(startup+allred)

    def build_irc_approx():
        Y=sum(y_irc)
        gov=max([safe_div(ped[a],y_irc[a]) for a in range(4) if y_irc[a] > 0] or [0])
        trial=[max(gov*y_irc[a],min_green) for a in range(4)]
        trial_cycle=sum(trial)+4*inter
        cycle=ceil_to(trial_cycle,increment)
        surplus=cycle-trial_cycle
        greens=[trial[a]+(surplus*safe_div(y_irc[a],Y) if Y else surplus/4) for a in range(4)]
        effective=[g+amber-startup for g in greens]
        capacity=[s_irc[a]*safe_div(effective[a],cycle) for a in range(4)]
        x=[safe_div(q_irc[a],capacity[a]) for a in range(4)]
        return {'name':'IRC:93 Approximate','basis':'Pedestrian clearance + flow-ratio split','Y':Y,'L':L,'computed_cycle':trial_cycle,'cycle':cycle,'green':greens,'amber':[amber]*4,'allred':[allred]*4,'red':[cycle-g-amber for g in greens],'effective':effective,'q':q_irc,'S':s_irc,'capacity':capacity,'X':x,'delay':[None]*4,'avg_delay':None,'LOS':'—','ped':ped,'ped_check':['OK' if greens[a]>=ped[a]-.01 else 'Increase green' for a in range(4)],'flow_ratio':y_irc,'trial_green':trial,'governing_ped_ratio':gov}

    def build_webster(name, q, sat, y, indo=False):
        Y=sum(y)
        Co=(1.5*L+5)/(1-Y) if Y < 1 else float('nan')
        design_cycle=min(max(ceil_to(Co,increment),data['min_cycle']),data['max_cycle']) if math.isfinite(Co) else data['max_cycle']
        effective_available=design_cycle-L
        g=[safe_div(y[a],Y)*effective_available if Y else effective_available/4 for a in range(4)]
        actual=[g[a]-amber+startup for a in range(4)]
        prelim=[max(actual[a],ped[a],min_green) for a in range(4)]
        preliminary_cycle=sum(prelim)+4*inter
        cycle=ceil_to(preliminary_cycle,increment)
        surplus=cycle-preliminary_cycle
        greens=[prelim[a]+(surplus*safe_div(y[a],Y) if Y else surplus/4) for a in range(4)]
        effective=[greens[a]+amber-startup for a in range(4)]
        capacity=[sat[a]*safe_div(effective[a],cycle) for a in range(4)]
        x=[safe_div(q[a],capacity[a]) for a in range(4)]
        lam=[safe_div(effective[a],cycle) for a in range(4)]
        delay=[]
        for a in range(4):
            if indo:
                d1=.5*cycle*(1-lam[a])**2/(1-min(1,x[a])*lam[a]) if (1-min(1,x[a])*lam[a]) else float('inf')
                T=data['T']; k=data['k']; I=data['I']; c=capacity[a]
                rad=(x[a]-1)**2 + (8*k*I*x[a]/(c*T) if c*T else 0)
                d2=900*T*((x[a]-1)+math.sqrt(max(0,rad)))
                delay.append(d1+d2)
            else:
                if x[a] >= 1 or q[a] <= 0: delay.append(float('nan'))
                else:
                    qv=q[a]/3600
                    d=cycle*(1-lam[a])**2/(2*(1-lam[a]*x[a])) + x[a]**2/(2*qv*(1-x[a])) - .65*(cycle/(qv**2))**(1/3)*x[a]**(2+5*lam[a])
                    delay.append(d)
        total_q=sum(q)
        avg=sum((delay[a] if math.isfinite(delay[a]) else 0)*q[a] for a in range(4))/total_q if total_q else 0
        return {'name':name,'basis':'Indo-HCM PCU & adjusted saturation flow' if indo else 'Webster optimum cycle + IRC:93 saturation flow','Y':Y,'L':L,'Co':Co,'design_cycle':design_cycle,'computed_cycle':preliminary_cycle,'cycle':cycle,'green':greens,'amber':[amber]*4,'allred':[allred]*4,'red':[cycle-g-amber for g in greens],'effective':effective,'q':q,'S':sat,'capacity':capacity,'X':x,'delay':delay,'avg_delay':avg,'LOS':los(avg),'ped':ped,'ped_check':['OK' if actual[a]>=ped[a] else 'Ped-governed' for a in range(4)],'flow_ratio':y,'preliminary_green':prelim,'lambda':lam}

    a=build_irc_approx()
    b=build_webster('Webster (IRC:93)',q_irc,s_irc,y_irc,False)
    c=build_webster('Indo-HCM 2017',q_indo,s_indo,y_indo,True)
    return {'total_vehicles':sum(total_veh),'q_irc_total':sum(q_irc),'q_indo_total':sum(q_indo),'methods':[a,b,c], 'approaches':APPROACHES,'total_veh_by_approach':total_veh,'q_irc':q_irc,'q_indo':q_indo,'s_irc':s_irc,'s_indo':s_indo,'y_irc':y_irc,'y_indo':y_indo,'shares':shares,'irc_factors':irc_factors,'ped':ped,'so':so}

# Sidebar project details and engineering inputs
st.sidebar.markdown('## 🚦 Signal Design Studio')
st.sidebar.caption('Indian standards-based signal timing calculator')
name = st.sidebar.text_input('Junction / project name', 'Gandimaisamma')
st.sidebar.markdown('### Signal parameters')
c1,c2=st.sidebar.columns(2)
amber=c1.number_input('Amber (s)',min_value=0.0,value=3.0,step=.5)
allred=c2.number_input('All-red (s)',min_value=0.0,value=2.0,step=.5)
c1,c2=st.sidebar.columns(2)
startup=c1.number_input('Start-up lost (s)',min_value=0.0,value=2.0,step=.5)
min_green=c2.number_input('Minimum green (s)',min_value=0.0,value=10.0,step=1.0)
walk_speed=st.sidebar.number_input('Pedestrian walking speed (m/s)',min_value=.1,value=1.2,step=.1)
walk_initial=st.sidebar.number_input('Initial pedestrian walk (s)',min_value=0.0,value=7.0,step=.5)
increment=st.sidebar.number_input('Cycle rounding increment (s)',min_value=1.0,value=5.0,step=1.0)
c1,c2=st.sidebar.columns(2)
min_cycle=c1.number_input('Minimum cycle (s)',min_value=1.0,value=60.0,step=5.0)
max_cycle=c2.number_input('Maximum cycle (s)',min_value=1.0,value=120.0,step=5.0)
st.sidebar.markdown('### Indo-HCM delay parameters')
T=st.sidebar.number_input('Analysis period T (h)',min_value=.01,value=.25,step=.05,format='%.2f')
k=st.sidebar.number_input('Incremental delay factor k',min_value=0.0,value=.5,step=.1)
I=st.sidebar.number_input('Upstream filtering factor I',min_value=0.0,value=1.0,step=.1)

st.markdown('<div class="hero"><h1>Traffic Signal Design Studio</h1><p>Four-arm, four-phase intersection · IRC:93 · IRC:106 · Indo-HCM 2017 · Live calculation workspace</p></div>',unsafe_allow_html=True)
st.markdown(f"**Project:** {name or 'Untitled junction'} &nbsp; · &nbsp; **Analysis date:** {datetime.now().strftime('%d %b %Y')} &nbsp; · &nbsp; **Configuration:** 4 approaches / 4 phases")

with st.expander('🛣️ Approach geometry & Indo-HCM adjustment factors', expanded=True):
    cols=st.columns(4)
    widths=[]; crossings=[]; fbb=[]; ft=[]
    for i,approach in enumerate(APPROACHES):
        with cols[i]:
            st.markdown(f'**{approach} approach**')
            widths.append(st.number_input('Approach width (m)',min_value=.5,value=[7.0,10.5,7.5,9.0][i],step=.5,key=f'w{i}'))
            crossings.append(st.number_input('Pedestrian crossing (m)',min_value=0.0,value=[7.0,10.5,7.5,9.0][i],step=.5,key=f'd{i}'))
            fbb.append(st.number_input('Bus blockage f_bb',min_value=0.01,value=1.0,step=.05,key=f'bb{i}'))
            ft.append(st.number_input('Turning factor f_t',min_value=0.01,value=1.0,step=.05,key=f'ft{i}'))

st.markdown('<div class="section-title">Classified peak-hour traffic volumes</div>',unsafe_allow_html=True)
st.caption('Enter observed vehicles per hour for each approach. The default figures are the illustrative sample values from your workbook.')
with st.expander('🚗 Edit vehicle counts by approach', expanded=True):
    counts=[[0]*10 for _ in range(4)]
    for vi,vname in enumerate(VEHICLES):
        row=st.columns([2.5,1,1,1,1])
        row[0].markdown(f'**{vname}**')
        for ai,ap in enumerate(APPROACHES):
            counts[ai][vi]=row[ai+1].number_input(f'{ap} veh/h',min_value=0,value=DEFAULT_COUNTS[ai][vi],step=10,key=f'v{vi}_{ai}',label_visibility='collapsed')

input_data={'counts':counts,'widths':widths,'crossings':crossings,'fbb':fbb,'ft':ft,'amber':amber,'allred':allred,'startup':startup,'min_green':min_green,'walk_speed':walk_speed,'walk_initial':walk_initial,'increment':increment,'min_cycle':min_cycle,'max_cycle':max_cycle,'T':T,'k':k,'I':I}
if max_cycle < min_cycle:
    st.error('Maximum cycle length must be greater than or equal to minimum cycle length.')
    st.stop()
if walk_speed <= 0:
    st.error('Pedestrian walking speed must be greater than zero.')
    st.stop()
result=compute(input_data)
methods=result['methods']

# Key performance indicators
st.markdown('<div class="section-title">Intersection overview</div>',unsafe_allow_html=True)
ind=methods[2]; web=methods[1]; approx=methods[0]
kcols=st.columns(5)
metrics=[('TOTAL VEHICLES',f"{result['total_vehicles']:,.0f}",'veh/h across all approaches'),('IRC:93 CYCLE',f"{approx['cycle']:.0f} s",'Approximate method'),('WEBSTER CYCLE',f"{web['cycle']:.0f} s",'Adopted cycle'),('INDO-HCM CYCLE',f"{ind['cycle']:.0f} s",'Adopted cycle'),('INDO-HCM LOS',ind['LOS'],'Flow-weighted control delay')]
for col,(label,value,sub) in zip(kcols,metrics):
    col.markdown(f'<div class="kpi"><div class="kpi-label">{label}</div><div class="kpi-value">{value}</div><div class="kpi-sub">{sub}</div></div>',unsafe_allow_html=True)

# Warnings and checks
warnings=[]
if any(x>=1 for x in web['X']): warnings.append('Webster method: one or more approaches have degree of saturation X ≥ 1.0; delay is not finite under the workbook formula.')
if any(x>=1 for x in approx['X']): warnings.append('IRC:93 Approximate method: one or more approaches have degree of saturation X ≥ 1.0.')
if any(x>=1 for x in ind['X']): warnings.append('Indo-HCM: one or more approaches have degree of saturation X ≥ 1.0.')
if any(x['cycle'] > max_cycle for x in methods): warnings.append('At least one calculated cycle exceeds the selected maximum cycle limit. Review the adopted timing and phasing.')
if any(x['cycle'] < min_cycle for x in methods): warnings.append('At least one calculated cycle is below the selected minimum cycle limit.')
if warnings:
    for w in warnings: st.warning(w)

# Main tabs
tab1,tab2,tab3,tab4,tab5=st.tabs(['📊 Dashboard','🚦 Signal timings','📐 Method calculations','🚘 Traffic & capacity','📚 Standards & assumptions'])
with tab1:
    st.markdown('<div class="section-title">Method comparison</div>',unsafe_allow_html=True)
    comparison=[]
    for m in methods:
        comparison.append({'Method':m['name'],'Calculation basis':m['basis'],'Σy (Y)':m['Y'],'Lost time L (s)':m['L'],'Calculated cycle (s)':m['computed_cycle'],'Adopted cycle (s)':m['cycle'],'Maximum X':max(m['X']),'Avg. delay (s/veh)':m['avg_delay'],'LOS':m['LOS']})
    dfcomp=pd.DataFrame(comparison)
    st.dataframe(dfcomp,hide_index=True,use_container_width=True,column_config={'Σy (Y)':st.column_config.NumberColumn(format='%.3f'),'Maximum X':st.column_config.NumberColumn(format='%.3f'),'Avg. delay (s/veh)':st.column_config.NumberColumn(format='%.2f')})
    c1,c2=st.columns([1.2,1])
    with c1:
        fig=go.Figure()
        for m in methods:
            fig.add_trace(go.Bar(name=m['name'],x=APPROACHES,y=m['green'],text=[f'{v:.1f}s' for v in m['green']],textposition='auto'))
        fig.update_layout(title='Green time by approach',barmode='group',height=350,margin=dict(l=10,r=10,t=55,b=10),yaxis_title='Green time (seconds)',legend=dict(orientation='h',y=-.25))
        st.plotly_chart(fig,use_container_width=True)
    with c2:
        fig2=go.Figure(go.Bar(x=[m['name'] for m in methods],y=[m['cycle'] for m in methods],text=[f"{m['cycle']:.0f}s" for m in methods],textposition='outside',marker_color=['#2e8b75','#2d6fa8','#d08a32']))
        fig2.update_layout(title='Adopted cycle length',height=350,margin=dict(l=10,r=10,t=55,b=10),yaxis_title='Cycle (seconds)',showlegend=False)
        st.plotly_chart(fig2,use_container_width=True)
    st.markdown('<div class="section-title">Approach performance – Indo-HCM 2017</div>',unsafe_allow_html=True)
    perf=pd.DataFrame({'Approach':APPROACHES,'Vehicles (veh/h)':result['total_veh_by_approach'],'Design flow (PCU/h)':result['q_indo'],'Saturation flow (PCU/h)':result['s_indo'],'Capacity (PCU/h)':ind['capacity'],'Degree of saturation X':ind['X'],'Control delay (s/veh)':ind['delay'],'LOS':[los(x) for x in ind['delay']]})
    st.dataframe(perf,hide_index=True,use_container_width=True,column_config={'Degree of saturation X':st.column_config.NumberColumn(format='%.3f'),'Control delay (s/veh)':st.column_config.NumberColumn(format='%.2f')})

with tab2:
    st.markdown('<div class="section-title">Phase-wise signal timing plan</div>',unsafe_allow_html=True)
    selected=st.selectbox('Select calculation method',[m['name'] for m in methods],index=2)
    m=next(x for x in methods if x['name']==selected)
    timing=pd.DataFrame({'Phase':[1,2,3,4],'Approach':APPROACHES,'Green (s)':m['green'],'Amber (s)':m['amber'],'All-red (s)':m['allred'],'Red (s)':m['red'],'Pedestrian min. green (s)':m['ped'],'Pedestrian check':m['ped_check'],'Capacity (PCU/h)':m['capacity'],'X = q/c':m['X']})
    st.dataframe(timing,hide_index=True,use_container_width=True,column_config={'Green (s)':st.column_config.NumberColumn(format='%.2f'),'Red (s)':st.column_config.NumberColumn(format='%.2f'),'X = q/c':st.column_config.NumberColumn(format='%.3f')})
    fig=go.Figure()
    # Sequential phase timeline: each phase contributes green + amber + all-red.
    phase_colors={'Green':'#20a477','Amber':'#f1b744','All-red':'#df6b61'}
    for i,ap in enumerate(APPROACHES):
        for stage,duration in [('Green',m['green'][i]),('Amber',amber),('All-red',allred)]:
            fig.add_trace(go.Bar(name=stage,y=['Full signal cycle'],x=[duration],orientation='h',
                marker_color=phase_colors[stage],showlegend=(i==0),
                customdata=[[f'Phase {i+1} · {ap}',stage]],
                text=[f'{duration:.1f}s' if duration >= 5 else ''],textposition='inside',
                hovertemplate='%{customdata[0]}<br>%{customdata[1]}: %{x:.2f} s<extra></extra>'))
    fig.update_layout(title=f"{m['name']} · sequential phase timing · cycle {m['cycle']:.0f} seconds",barmode='stack',height=220,margin=dict(l=10,r=10,t=55,b=10),xaxis_title='Elapsed time within cycle (seconds)',legend=dict(orientation='h',y=-.35),yaxis=dict(showticklabels=False))
    st.plotly_chart(fig,use_container_width=True)
    st.info(f"Cycle reconciliation: Σ green + amber + all-red = {sum(m['green'])+4*amber+4*allred:.2f} s; adopted cycle = {m['cycle']:.2f} s. Red is the remaining portion of the cycle for each phase.")

with tab3:
    st.markdown('<div class="section-title">Calculation details</div>',unsafe_allow_html=True)
    method_pick=st.selectbox('Calculation method', [m['name'] for m in methods],key='detail_method')
    m=next(x for x in methods if x['name']==method_pick)
    st.markdown(f"**Method:** {m['basis']}")
    st.latex(r"C_o = \frac{1.5L+5}{1-Y}")
    st.write(f"Total lost time L = **{m['L']:.2f} s** · Sum of critical flow ratios Y = **{m['Y']:.4f}** · Calculated cycle = **{m['computed_cycle']:.2f} s** · Adopted cycle = **{m['cycle']:.0f} s**")
    if method_pick=='IRC:93 Approximate':
        st.write(f"Governing pedestrian green-to-flow ratio = **{m['governing_ped_ratio']:.3f}**")
        st.latex(r"G_{trial,i}=\max\left[\left(\max_i\frac{G_{ped,i}}{y_i}\right)y_i,\ G_{min}\right]")
        st.latex(r"G_i=G_{trial,i}+(C-C_{trial})\frac{y_i}{\sum y}")
    else:
        st.latex(r"g_i=\frac{y_i}{Y}(C-L)")
        st.latex(r"G_i=G_{prelim,i}+(C-\sum(G_{prelim}+A+AR))\frac{y_i}{Y}")
    calc=pd.DataFrame({'Approach':APPROACHES,'Design flow q (PCU/h)':m['q'],'Saturation flow S (PCU/h)':m['S'],'Flow ratio y':m['flow_ratio'],'Pedestrian min green (s)':m['ped'],'Final green (s)':m['green'],'Effective green (s)':m['effective'],'Capacity c (PCU/h)':m['capacity'],'Degree of saturation X':m['X'],'Control delay (s/veh)':m['delay'],'LOS':[los(x) for x in m['delay']]})
    st.dataframe(calc,hide_index=True,use_container_width=True,column_config={'Flow ratio y':st.column_config.NumberColumn(format='%.4f'),'Degree of saturation X':st.column_config.NumberColumn(format='%.3f'),'Control delay (s/veh)':st.column_config.NumberColumn(format='%.2f')})
    if method_pick=='Webster (IRC:93)':
        st.latex(r"d=\frac{C(1-\lambda)^2}{2(1-\lambda X)}+\frac{X^2}{2q(1-X)}-0.65\left(\frac{C}{q^2}\right)^{1/3}X^{2+5\lambda}")
    elif method_pick=='Indo-HCM 2017':
        st.latex(r"d=d_1+d_2,\quad d_1=\frac{0.5C(1-\lambda)^2}{1-\min(1,X)\lambda}")
        st.latex(r"d_2=900T\left[(X-1)+\sqrt{(X-1)^2+\frac{8kIX}{cT}}\right]")

with tab4:
    st.markdown('<div class="section-title">Traffic composition and PCU conversion</div>',unsafe_allow_html=True)
    flow_rows=[]
    for a,ap in enumerate(APPROACHES):
        flow_rows.append({'Approach':ap,'Total vehicles/h':result['total_veh_by_approach'][a],'IRC:106 PCU/h':result['q_irc'][a],'Indo-HCM PCU/h':result['q_indo'][a],'IRC:93 saturation flow':result['s_irc'][a],'Indo-HCM saturation flow':result['s_indo'][a]})
    st.dataframe(pd.DataFrame(flow_rows),hide_index=True,use_container_width=True)
    st.markdown('**Vehicle-wise volume inputs**')
    vdf=pd.DataFrame({'Vehicle type':VEHICLES,**{APPROACHES[a]:[counts[a][v] for v in range(10)] for a in range(4)}})
    st.dataframe(vdf,hide_index=True,use_container_width=True)
    st.caption('IRC:106 PCU factors are selected/interpolated using each vehicle class share: ≤5% uses the lower column, ≥10% uses the upper column, and intermediate shares are linearly interpolated. Indo-HCM PCU factors are taken directly from the workbook reference table.')

with tab5:
    st.markdown('<div class="section-title">Standards, methods and assumptions from the workbook</div>',unsafe_allow_html=True)
    refs=pd.DataFrame([
        ['IRC:93-1985','Approximate trial-cycle method; Webster method; saturation flow and pedestrian timing','IRC93 Approx, Webster, Std Tables'],
        ['IRC:106-1990','PCU equivalents by vehicle type and share in traffic','Std Tables, Flow Calc'],
        ['IRC:SP:41-1994','General intersection design context and signal phasing practice','Background'],
        ['IRC:103-2012','Pedestrian walking speed and crossing provisions','Inputs'],
        ['Indo-HCM 2017 (CSIR-CRRI)','Width-based saturation flow, signalised PCU, control delay and LOS','Indo-HCM, Std Tables'],
        ['Webster, F.V. (1958), RRL Technical Paper 39','Optimum cycle and Webster delay formula','Webster'],
        ['HCM-type delay model (as adopted in workbook)','Uniform + incremental delay with T, k and I parameters','Indo-HCM']
    ],columns=['Standard / document','Used for','Workbook location'])
    st.dataframe(refs,hide_index=True,use_container_width=True)
    st.markdown('**Workbook assumptions retained**')
    st.markdown('- Four-arm, four-phase split phasing; one approach is treated as the critical movement of its phase.\n- Lost time per phase = start-up lost time + all-red.\n- Effective green = displayed green + amber − start-up lost time.\n- Pedestrian minimum green = initial walk time + crossing distance / walking speed.')
    st.markdown('**Important verification notice**')
    st.markdown('<div class="note"><b>Engineering review required.</b> Your source workbook explicitly states that the values in its reference tables were entered from built-in knowledge and should be checked against official copies before design use. In particular, verify PCU factors, saturation-flow values, Indo-HCM adjustment factors and LOS thresholds. This application reproduces the workbook assumptions; it is not a substitute for an approved traffic engineering design or statutory review.</div>',unsafe_allow_html=True)

# Exports
st.markdown('---')
st.markdown('<div class="section-title">Export calculation package</div>',unsafe_allow_html=True)
summary=[]
for m in methods:
    for i,ap in enumerate(APPROACHES):
        summary.append({'Project':name,'Method':m['name'],'Phase':i+1,'Approach':ap,'Cycle (s)':m['cycle'],'Green (s)':m['green'][i],'Amber (s)':amber,'All-red (s)':allred,'Red (s)':m['red'][i],'Flow q (PCU/h)':m['q'][i],'Saturation flow S (PCU/h)':m['S'][i],'Capacity (PCU/h)':m['capacity'][i],'Degree of saturation X':m['X'][i],'Control delay (s/veh)':m['delay'][i],'LOS':los(m['delay'][i])})
report_df=pd.DataFrame(summary)
inputs_df=pd.DataFrame([{'Parameter':'Junction name','Value':name},{'Parameter':'Amber (s)','Value':amber},{'Parameter':'All-red (s)','Value':allred},{'Parameter':'Start-up lost time (s)','Value':startup},{'Parameter':'Pedestrian speed (m/s)','Value':walk_speed},{'Parameter':'Initial walk time (s)','Value':walk_initial},{'Parameter':'Cycle increment (s)','Value':increment},{'Parameter':'Minimum cycle (s)','Value':min_cycle},{'Parameter':'Maximum cycle (s)','Value':max_cycle},{'Parameter':'Analysis period T (h)','Value':T},{'Parameter':'Incremental delay factor k','Value':k},{'Parameter':'Upstream filtering factor I','Value':I}])
traffic_export=pd.DataFrame({'Vehicle type':VEHICLES,**{APPROACHES[a]:[counts[a][v] for v in range(10)] for a in range(4)}})
excel_buffer=io.BytesIO()
with pd.ExcelWriter(excel_buffer,engine='openpyxl') as writer:
    pd.DataFrame(comparison).to_excel(writer,index=False,sheet_name='Method Comparison')
    report_df.to_excel(writer,index=False,sheet_name='Phase Timings')
    inputs_df.to_excel(writer,index=False,sheet_name='General Inputs')
    traffic_export.to_excel(writer,index=False,sheet_name='Traffic Volumes')
    pd.DataFrame({'Approach':APPROACHES,'Width (m)':widths,'Crossing (m)':crossings,'f_bb':fbb,'f_t':ft}).to_excel(writer,index=False,sheet_name='Geometry')
st.download_button('⬇️ Download Excel report',data=excel_buffer.getvalue(),file_name='traffic_signal_design_report.xlsx',mime='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',type='primary')
st.download_button('⬇️ Download phase timing CSV',data=report_df.to_csv(index=False).encode('utf-8'),file_name='traffic_signal_phase_timings.csv',mime='text/csv')
st.caption('Calculations run in your browser session on the hosted app server. This public demo does not save entered junction data to a permanent database.')
