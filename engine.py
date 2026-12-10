import math
import pandas as pd

def ceil_step(value, step):
    if step <= 0:
        raise ValueError("Cycle increment must be positive.")
    return math.ceil((value - 1e-10) / step) * step

def validate_movements(df):
    errors=[]
    if df.empty:
        return ["Add at least one movement."]
    if df["Movement ID"].astype(str).duplicated().any():
        errors.append("Movement IDs must be unique.")
    for col in ["Volume (veh/h)","PCU factor","Saturation flow (PCU/h)","Phase","Pedestrian minimum green (s)"]:
        if col not in df:
            errors.append(f"Missing column: {col}")
            continue
        vals=pd.to_numeric(df[col],errors="coerce")
        if vals.isna().any():
            errors.append(f"{col} must contain numeric values only.")
        elif (vals<0).any():
            errors.append(f"{col} cannot be negative.")
    if "PCU factor" in df and (pd.to_numeric(df["PCU factor"],errors="coerce")<=0).any():
        errors.append("PCU factors must be greater than zero.")
    if "Saturation flow (PCU/h)" in df and (pd.to_numeric(df["Saturation flow (PCU/h)"],errors="coerce")<=0).any():
        errors.append("Saturation flow must be greater than zero for every movement group.")
    if "Phase" in df:
        phases=pd.to_numeric(df["Phase"],errors="coerce")
        if phases.isna().any() or (phases<1).any() or (phases%1!=0).any():
            errors.append("Phase numbers must be positive whole numbers.")
    return errors

def calculate(df, phase_df, increment=5, min_cycle=60, max_cycle=120):
    x=df.copy()
    numeric=["Volume (veh/h)","PCU factor","Saturation flow (PCU/h)","Phase","Pedestrian minimum green (s)"]
    for col in numeric:
        x[col]=pd.to_numeric(x[col])
    x["Phase"]=x["Phase"].astype(int)
    x["Demand (PCU/h)"]=x["Volume (veh/h)"]*x["PCU factor"]
    x["Flow ratio y"]=x["Demand (PCU/h)"]/x["Saturation flow (PCU/h)"]
    phase_ids=sorted(x["Phase"].unique().tolist())
    phase_df=phase_df.copy()
    for col in ["Phase","Total lost time per phase (s)","Minimum green (s)","Amber (s)","All-red (s)"]:
        phase_df[col]=pd.to_numeric(phase_df[col])
    if set(phase_ids)-set(phase_df["Phase"].astype(int)):
        raise ValueError("Every phase number used by a movement must have a matching phase settings row.")
    rows=[]
    for pid in phase_ids:
        sub=x[x["Phase"]==pid]
        crit=sub.loc[sub["Flow ratio y"].idxmax()]
        setting=phase_df[phase_df["Phase"].astype(int)==pid].iloc[0]
        rows.append({
            "Phase":pid,
            "Movements":", ".join(sub["Movement ID"].astype(str)),
            "Critical movement":str(crit["Movement ID"]),
            "Critical flow ratio":float(crit["Flow ratio y"]),
            "Lost time (s)":float(setting["Total lost time per phase (s)"]),
            "Minimum green (s)":max(float(sub["Pedestrian minimum green (s)"].max()),float(setting["Minimum green (s)"])),
            "Amber (s)":float(setting["Amber (s)"]),
            "All-red (s)":float(setting["All-red (s)"]),
        })
    p=pd.DataFrame(rows)
    Y=float(p["Critical flow ratio"].sum())
    L=float(p["Lost time (s)"].sum())
    if Y>=1:
        Co=float("inf"); cycle=None; greens=None
        message="Sum of critical phase flow ratios is ≥ 1.0. No finite Webster optimum cycle; revise phasing/capacity or demand."
    else:
        Co=(1.5*L+5)/(1-Y)
        cycle=ceil_step(max(min_cycle,ceil_step(Co,increment)),increment)
        greens=None
        for _ in range(20):
            available=cycle-L
            if available<=0:
                raise ValueError("Total lost time consumes the entire cycle.")
            shares=[(r["Critical flow ratio"]/Y if Y>0 else 1/len(p)) for _,r in p.iterrows()]
            greens=[max(float(r["Minimum green (s)"]),shares[i]*available) for i,(_,r) in enumerate(p.iterrows())]
            required=sum(greens)+L
            if required<=cycle+1e-8:
                break
            cycle=ceil_step(required,increment)
        message="Calculated. Confirm conflict-free phase compatibility and clearance intervals independently."
        if cycle>max_cycle:
            message=f"Required cycle {cycle:.1f} s exceeds the selected maximum {max_cycle:.1f} s; no compliant timing plan is issued."
    p["Allocated effective green (s)"]=greens if greens is not None else [float("nan")]*len(p)
    p["Effective green ratio"]=p["Allocated effective green (s)"]/cycle if cycle else float("nan")
    if cycle and greens is not None:
        phase_green=dict(zip(p["Phase"],greens))
        x["Effective green (s)"]=x["Phase"].map(phase_green)
        x["Capacity (PCU/h)"]=x["Saturation flow (PCU/h)"]*x["Effective green (s)"]/cycle
        x["Degree of saturation (v/c)"]=x["Demand (PCU/h)"]/x["Capacity (PCU/h)"]
    else:
        x["Effective green (s)"]=float("nan")
        x["Capacity (PCU/h)"]=float("nan")
        x["Degree of saturation (v/c)"]=float("nan")
    return {"movement":x,"phase":p,"Y":Y,"L":L,"Co":Co,"cycle":cycle,"message":message}
