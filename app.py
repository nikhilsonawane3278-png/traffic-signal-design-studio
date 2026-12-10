from __future__ import annotations
import io, math
from datetime import date
import pandas as pd
import plotly.express as px
import streamlit as st

st.set_page_config(page_title="Traffic Signal Design Studio", page_icon="🚦", layout="wide")

# ----------------------------- Design data -----------------------------
DEFAULT_MOVEMENTS = pd.DataFrame([
    # ID, Approach, Movement, veh/h, PCU/veh, Sat flow PCU/h, Phase, Ped clearance s
    ["M01","North","Through",520,1.00,1800,1,0],
    ["M02","North","Left",70,0.75,900,1,0],
    ["M03","North","Right",110,1.00,900,3,0],
    ["M04","South","Through",480,1.00,1800,1,0],
    ["M05","South","Left",65,0.75,900,1,0],
    ["M06","South","Right",95,1.00,900,3,0],
    ["M07","East","Through",430,1.00,1800,2,0],
    ["M08","East","Left",55,0.75,900,2,0],
    ["M09","East","Right",90,1.00,900,4,0],
    ["M10","West","Through",410,1.00,1800,2,0],
    ["M11","West","Left",60,0.75,900,2,0],
    ["M12","West","Right",85,1.00,900,4,0],
], columns=["Movement ID","Approach","Movement","Volume (veh/h)","PCU factor","Saturation flow (PCU/h)","Phase","Pedestrian minimum green (s)"])

st.markdown("""
<style>
.block-container{max-width:1500px;padding-top:1.4rem;padding-bottom:3rem}
.hero{padding:26px 30px;border-radius:18px;color:white;background:linear-gradient(115deg,#102b46,#164c73 58%,#167c89);margin-bottom:18px}
.hero h1{font-size:30px;margin:0 0 6px}.hero p{margin:0;color:#e1edf5}
.kpi{border:1px solid #dfe7ef;border-radius:14px;padding:15px;background:white}
.kpi small{color:#65758b;font-weight:700}.kpi strong{display:block;font-size:27px;color:#16344e;margin-top:5px}
.warning{padding:12px;border-radius:10px;background:#fff6df;border:1px solid #f0d48c;color:#76510c}
</style>
""", unsafe_allow_html=True)

from engine import calculate, validate_movements

# ----------------------------- Sidebar -----------------------------
st.sidebar.title("🚦 Design workspace")
project_name=st.sidebar.text_input("Project / junction name","Untitled intersection")
st.sidebar.caption("Scenario-based analysis · fixed-time isolated signal")
st.sidebar.subheader("Cycle constraints")
increment=st.sidebar.number_input("Cycle rounding increment (s)",min_value=1.0,max_value=10.0,value=5.0,step=1.0)
min_cycle=st.sidebar.number_input("Minimum cycle (s)",min_value=10.0,max_value=300.0,value=60.0,step=5.0)
max_cycle=st.sidebar.number_input("Maximum cycle (s)",min_value=10.0,max_value=300.0,value=120.0,step=5.0)
st.sidebar.subheader("Engineering basis")
sat_basis=st.sidebar.selectbox("Saturation-flow data source",["Field measured / engineer-entered","IRC:93 width-based estimate (movement group width required)","Indo-HCM model output entered by engineer"])
st.sidebar.caption("This build does not silently invent Indo-HCM factors. Enter values from the manual or field study and record their source.")

st.markdown('<div class="hero"><h1>Traffic Signal Design Studio</h1><p>Custom movement groups · custom phase plan · IRC:93 timing framework · Indo-HCM capacity inputs</p></div>',unsafe_allow_html=True)
st.info("Engineering review build. Outputs are preliminary analytical results, not a certified signal design or controller timing plan.")

# ----------------------------- Intersection data -----------------------------
left,right=st.columns([1.2,1])
with left:
    st.subheader("1 · Movement-group demand")
    st.caption("One row per lane group / movement group. Enter classified traffic converted to PCU/h using a documented factor. Pre-filled volumes, PCU factors and saturation flows are demonstration placeholders only; replace them with site-specific verified inputs.")
    if "movement_df" not in st.session_state:
        st.session_state.movement_df=DEFAULT_MOVEMENTS.copy()
    movement_df=st.data_editor(st.session_state.movement_df,num_rows="dynamic",use_container_width=True,key="movement_editor",
        column_config={
            "Movement ID":st.column_config.TextColumn(required=True),
            "Approach":st.column_config.SelectboxColumn(options=["North","South","East","West","North-East","South-East","South-West","North-West","Other"],required=True),
            "Movement":st.column_config.SelectboxColumn(options=["Through","Left","Right","U-turn","Pedestrian","Other"],required=True),
            "Volume (veh/h)":st.column_config.NumberColumn(min_value=0,step=10,required=True),
            "PCU factor":st.column_config.NumberColumn(min_value=0.01,step=0.05,required=True),
            "Saturation flow (PCU/h)":st.column_config.NumberColumn(min_value=1,step=50,required=True),
            "Phase":st.column_config.NumberColumn(min_value=1,step=1,required=True),
            "Pedestrian minimum green (s)":st.column_config.NumberColumn(min_value=0,step=1,required=True),
        })
with right:
    st.subheader("2 · Custom phase settings")
    st.caption("Create one row per phase. Assign each movement group to a phase in the table on the left.")
    if "phase_df" not in st.session_state:
        st.session_state.phase_df=pd.DataFrame([
            [1,4,16,3,0],[2,4,16,3,0],[3,4,16,3,0],[4,4,16,3,0]
        ],columns=["Phase","Total lost time per phase (s)","Minimum green (s)","Amber (s)","All-red (s)"])
    phase_df=st.data_editor(st.session_state.phase_df,num_rows="dynamic",use_container_width=True,key="phase_editor",
        column_config={
            "Phase":st.column_config.NumberColumn(min_value=1,step=1,required=True),
            "Total lost time per phase (s)":st.column_config.NumberColumn(min_value=0,step=0.5,required=True),
            "Minimum green (s)":st.column_config.NumberColumn(min_value=0,step=1,required=True),
            "Amber (s)":st.column_config.NumberColumn(min_value=0,step=0.5,required=True),
            "All-red (s)":st.column_config.NumberColumn(min_value=0,step=0.5,required=True),
        })
    st.markdown("**Phase safety checklist**")
    st.checkbox("I have checked that movements assigned to the same phase are mutually compatible.",key="conflict_confirm")
    st.checkbox("I have checked pedestrian crossings and protected pedestrian intervals.",key="ped_confirm")
    st.checkbox("I have checked amber and all-red intervals using approach speed and clearance geometry.",key="clearance_confirm")
    st.markdown("**Known conflicting movement pairs (optional but strongly recommended)**")
    conflict_text=st.text_area("One pair per line, comma-separated movement IDs",placeholder="M01,M09\\nM03,M07",help="Enter movement pairs that must never receive green together. The app checks that each pair is assigned to different phases. This is not a substitute for a full conflict study.")

# ----------------------------- Run calculations -----------------------------
st.divider()
errors=validate_movements(movement_df)
if phase_df.empty: errors.append("Add at least one phase settings row.")
if "Phase" in phase_df and phase_df["Phase"].duplicated().any(): errors.append("Phase settings must contain unique phase numbers.")
if not phase_df.empty:
    for col in ["Phase","Total lost time per phase (s)","Minimum green (s)","Amber (s)","All-red (s)"]:
        if col not in phase_df or pd.to_numeric(phase_df[col],errors="coerce").isna().any():
            errors.append(f"Phase settings: {col} must be numeric.")
if max_cycle<min_cycle: errors.append("Maximum cycle must be greater than or equal to minimum cycle.")
try:
    result=calculate(movement_df,phase_df,increment,min_cycle,max_cycle) if not errors else None
except Exception as e:
    errors.append(str(e)); result=None
if not errors and conflict_text.strip():
    phase_map=dict(zip(movement_df["Movement ID"].astype(str),pd.to_numeric(movement_df["Phase"]).astype(int)))
    for line_no,line in enumerate(conflict_text.splitlines(),start=1):
        if not line.strip(): continue
        pair=[part.strip() for part in line.split(",")]
        if len(pair)!=2 or pair[0] not in phase_map or pair[1] not in phase_map:
            errors.append(f"Conflict line {line_no}: enter two existing Movement IDs separated by a comma.")
        elif phase_map[pair[0]]==phase_map[pair[1]]:
            errors.append(f"Conflict: {pair[0]} and {pair[1]} are assigned to the same phase.")
if errors:
    for e in errors: st.error(e)
else:
    r=result
    feasible=(r["cycle"] is not None and r["cycle"]<=max_cycle and r["cycle"]>=min_cycle and r["Y"]<1)
    if not feasible:
        st.error(r["message"])
    else:
        st.success(r["message"])
    k1,k2,k3,k4=st.columns(4)
    kpis=[("MOVEMENT GROUPS",len(movement_df)),("PHASES",len(r["phase"])),("Σ CRITICAL FLOW RATIOS",f'{r["Y"]:.3f}'),("WEBSTER OPTIMUM CYCLE",f'{r["Co"]:.1f} s' if math.isfinite(r["Co"]) else "Not finite")]
    for col,(label,val) in zip([k1,k2,k3,k4],kpis):
        col.markdown(f'<div class="kpi"><small>{label}</small><strong>{val}</strong></div>',unsafe_allow_html=True)
    if feasible:
        st.subheader("3 · Phase timing allocation")
        st.dataframe(r["phase"],hide_index=True,use_container_width=True)
        st.subheader("4 · Movement-group capacity check")
        st.dataframe(r["movement"][["Movement ID","Approach","Movement","Volume (veh/h)","PCU factor","Demand (PCU/h)","Saturation flow (PCU/h)","Phase","Effective green (s)","Capacity (PCU/h)","Degree of saturation (v/c)"]],hide_index=True,use_container_width=True)
        fig=px.bar(r["phase"],x="Phase",y="Allocated effective green (s)",color="Phase",title="Effective green allocation by phase",text_auto=".1f")
        st.plotly_chart(fig,use_container_width=True)
        x_max=float(r["movement"]["Degree of saturation (v/c)"].max())
        if x_max>=1:
            st.error(f"Capacity warning: maximum movement-group v/c = {x_max:.2f}. Demand exceeds or equals calculated capacity for at least one group.")
        else:
            st.info(f"Maximum movement-group v/c = {x_max:.2f}. This is a capacity screening result, not a delay/LOS assessment.")
    else:
        st.warning("A timing plan is not issued because the cycle is infeasible or exceeds the selected constraint. Revise demand, saturation flow, phasing or constraints.")
        st.dataframe(r["phase"],hide_index=True,use_container_width=True)

# ----------------------------- Method notes & exports -----------------------------
with st.expander("Methodology, limitations and standards traceability",expanded=True):
    st.markdown("""
**IRC:93-1985 timing framework**
- Webster optimum cycle: `Co = (1.5 L + 5) / (1 − Y)`.
- `Y` is the sum of critical movement-group flow ratios, one critical group per phase.
- IRC:93 describes cycle rounding to the next 5-second multiple, preferably not exceeding 120 seconds, and a minimum vehicular phase of 16 seconds in Appendix 3.
- The user must enter phase lost time and clearance values from the actual controller/engineering design. The software does not infer amber/all-red from geometry.

**Indo-HCM 2017 use**
- Chapter 6 is scoped primarily to fixed-time isolated signal-controlled intersections.
- It requires geometric, traffic and control characteristics, and provides adjustments for bus blockage, standing right-turn blockage and initial surge.
- The application accepts engineer-entered or field-measured movement-group saturation flow and PCU factors. It does not claim to reproduce every Indo-HCM model equation or LOS model in this release.

**Important**
- The same-phase movement compatibility, lane-group saturation flow, PCU factors, pedestrian intervals, amber and all-red intervals must be checked by a qualified traffic engineer.
- No signal warrant assessment, conflict matrix, queue model, delay, LOS, coordination, actuated control or controller-ready intergreen design is certified by this application.
- Do not use the output as a final construction / controller timing schedule without independent review and field validation.
""")
    st.markdown("**Reference documents**")
    st.markdown("- IRC:93-1985, *Guidelines on Design and Installation of Road Traffic Signals*, Section 22 and Appendices 2–3.")
    st.markdown("- CSIR-CRRI, *Indian Highway Capacity Manual (Indo-HCM)*, December 2017, Chapter 6.")
    st.markdown("- IRC:106-1990 may be relevant to urban road capacity context; do not assume its road-link PCU factors automatically apply to signalised movement groups.")

if result is not None:
    csv=result["movement"].to_csv(index=False).encode("utf-8")
    st.download_button("Download movement capacity CSV",csv,file_name="movement_capacity_check.csv",mime="text/csv")
    buf=io.BytesIO()
    with pd.ExcelWriter(buf,engine="openpyxl") as writer:
        result["phase"].to_excel(writer,index=False,sheet_name="Phase Timing")
        result["movement"].to_excel(writer,index=False,sheet_name="Movement Capacity")
        pd.DataFrame({"Parameter":["Project","Σ critical flow ratios Y","Total phase lost time L (s)","Webster optimum cycle Co (s)","Selected max cycle (s)","Saturation flow data basis"],
                      "Value":[project_name,result["Y"],result["L"],result["Co"],max_cycle,sat_basis]}).to_excel(writer,index=False,sheet_name="Design Summary")
    st.download_button("Download engineering workbook",buf.getvalue(),file_name="traffic_signal_design_studio_v2.xlsx",mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
st.caption(f"Project: {project_name} · Prepared {date.today().isoformat()} · Traffic Signal Design Studio v2")
